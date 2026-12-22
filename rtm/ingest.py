"""Read a company's own data, check it, and turn it into the planner's tables.

Problems are reported, never silently fixed:
  error    the plan cannot be built until it is fixed (missing column, no outlets left, ...)
  warning  the row or value was set aside or repaired, and the report says how
  info     something the planner filled in for you (e.g. outlet classes from potential)

Usage:
    raw = read_tables("my_data.xlsx")          # or a folder of CSVs, or {"outlets": df, ...}
    data, report = prepare(raw)
    if report.ok: ...
"""
from __future__ import annotations

import io
import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from .config import DEFAULT, Assumptions
from .geo import haversine_km
from .schema import DAY_NAMES, PK_LAT, PK_LON, REQUIRED_TABLES, TABLES, Column

MAX_BAD_ROW_SHARE = 0.20      # more than this share of outlets unusable -> error
FAR_WAREHOUSE_KM = 40.0       # a distributor's outlets this far from its warehouse look wrong


# ------------------------------------------------------------------ report
@dataclass
class Issue:
    level: str          # error / warning / info
    table: str
    check: str
    message: str
    rows: int = 0
    examples: str = ""


@dataclass
class Report:
    issues: list[Issue] = field(default_factory=list)
    counts: dict = field(default_factory=dict)

    def add(self, level, table, check, message, rows=0, examples=None):
        ex = ""
        if examples is not None and len(examples):
            ex = ", ".join(str(x) for x in list(examples)[:5])
        self.issues.append(Issue(level, table, check, message, int(rows), ex))

    @property
    def ok(self) -> bool:
        return not any(i.level == "error" for i in self.issues)

    def n(self, level: str) -> int:
        return sum(i.level == level for i in self.issues)

    def to_frame(self) -> pd.DataFrame:
        order = {"error": 0, "warning": 1, "info": 2}
        df = pd.DataFrame([i.__dict__ for i in self.issues],
                          columns=["level", "table", "check", "message", "rows", "examples"])
        return df.sort_values("level", key=lambda s: s.map(order), kind="stable").reset_index(drop=True)


# ------------------------------------------------------------------ reading
def _norm(h: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(h).strip().lower()).strip("_")


def read_tables(source) -> dict[str, pd.DataFrame]:
    """Read an .xlsx workbook (one sheet per table), a folder of CSVs, or a dict of DataFrames / file bytes.

    Sheet and file names are matched loosely: 'Outlets', 'outlets.csv', 'OUTLET LIST' all match outlets.
    """
    frames: dict[str, pd.DataFrame] = {}
    if isinstance(source, dict):
        for name, v in source.items():
            if isinstance(v, pd.DataFrame):
                frames[name] = v
            else:
                frames.update(_read_bytes(name, v))
    else:
        p = Path(source)
        if p.is_dir():
            for f in sorted(p.iterdir()):
                if f.suffix.lower() in (".csv", ".xlsx", ".xls"):
                    frames.update(_read_bytes(f.name, f.read_bytes()))
        else:
            frames.update(_read_bytes(p.name, p.read_bytes()))
    out = {}
    for name, df in frames.items():
        key = _match_table(name)
        if key and key not in out:
            out[key] = df
    return out


def _read_bytes(name: str, data: bytes) -> dict[str, pd.DataFrame]:
    if name.lower().endswith((".xlsx", ".xls")):
        sheets = pd.read_excel(io.BytesIO(data), sheet_name=None, dtype=str)
        return dict(sheets.items())
    return {name: pd.read_csv(io.BytesIO(data), dtype=str, encoding_errors="replace")}


def _match_table(name: str) -> str | None:
    n = _norm(Path(name).stem)
    for key in TABLES:
        if n == key or n.startswith(key[:-1]) or key[:-1] in n:
            return key
    if "sales" in n or "primary" in n or "secondary" in n:
        return "monthly"
    return None


def _rename(df: pd.DataFrame, cols: list[Column]) -> pd.DataFrame:
    lookup = {}
    for c in cols:
        for alias in (c.name, *c.aliases):
            lookup.setdefault(_norm(alias), c.name)
    renamed, used = {}, set()
    for h in df.columns:
        target = lookup.get(_norm(h))
        if target and target not in used:
            renamed[h] = target
            used.add(target)
    df = df.rename(columns=renamed)
    return df[[c for c in df.columns if c in used]]


def _blank(s: pd.Series) -> pd.Series:
    return s.isna() | (s.astype(str).str.strip() == "") | (s.astype(str).str.lower().isin(["nan", "none", "null"]))


def _clean_text(s: pd.Series) -> pd.Series:
    out = s.astype("string").str.strip()
    return out.mask(_blank(s))


def _to_num(s: pd.Series) -> pd.Series:
    out = pd.to_numeric(s.astype("string").str.replace(",", "", regex=False).str.strip(), errors="coerce")
    return out.astype("float64")


# ------------------------------------------------------------------ main entry
def prepare(raw: dict[str, pd.DataFrame], a: Assumptions = DEFAULT) -> tuple[dict | None, Report]:
    """Check and convert raw tables. Returns (data, report); data is None when there are errors."""
    r = Report()
    for t in REQUIRED_TABLES:
        if t not in raw or raw[t] is None:
            r.add("error", t, "table present", f"No '{t}' table found. Add a sheet or CSV named '{t}'.")
        elif raw[t].dropna(how="all").empty:
            r.add("error", t, "table present", f"The '{t}' sheet has no rows. Fill it below the header row.")
    if not r.ok:
        return None, r

    tables = {}
    for t, cols in TABLES.items():
        if t not in raw or raw[t] is None or raw[t].empty:
            continue
        df = _rename(raw[t].copy(), cols)
        missing = [c.name for c in cols if c.required and c.name not in df.columns]
        if missing:
            r.add("error", t, "required columns",
                  f"Missing required column(s): {', '.join(missing)}. Headers found: {', '.join(map(str, raw[t].columns))}.")
        tables[t] = df
    if not r.ok:
        return None, r

    dists = _prepare_distributors(tables["distributors"], r)
    outlets = _prepare_outlets(tables["outlets"], dists, r, a)
    monthly = _prepare_monthly(tables.get("monthly"), dists, r) if "monthly" in tables else None
    if "monthly" not in tables:
        r.add("info", "monthly", "table present",
              "No monthly sales table: the scorecard will show coverage only, without fill rate, stock or ROI history.")
    if outlets is None or dists is None or not r.ok:
        return None, r
    dists = _fill_bookers(dists, outlets, r, a)
    _check_geography(outlets, dists, r)
    areas = (outlets.groupby("area")
             .agg(lat=("lat", "mean"), lon=("lon", "mean"), outlets=("outlet_id", "size"))
             .reset_index())
    areas["distributor_id"] = areas.area.map(
        outlets.dropna(subset=["territory_distributor"]).groupby("area").territory_distributor
        .agg(lambda s: s.mode().iat[0] if len(s.mode()) else None))
    r.counts = dict(outlets=len(outlets), covered=int(outlets.covered.sum()), distributors=len(dists),
                    months=0 if monthly is None else int(monthly.month.nunique()),
                    areas=int(outlets.area.nunique()),
                    has_current_beats=bool(outlets.beat_day.notna().any()))
    data = {"areas": areas, "distributors": dists, "outlets": outlets}
    if monthly is not None:
        data["monthly"] = monthly
    return data, r


# ------------------------------------------------------------------ distributors
def _prepare_distributors(df: pd.DataFrame, r: Report) -> pd.DataFrame | None:
    t = "distributors"
    df = df.copy()
    df["distributor_id"] = _clean_text(df["distributor_id"])
    bad = df.distributor_id.isna()
    if bad.any():
        r.add("warning", t, "distributor_id", "Rows without a distributor code were skipped.", bad.sum())
        df = df[~bad]
    dup = df.distributor_id.duplicated(keep="first")
    if dup.any():
        r.add("error", t, "unique distributor_id", "Distributor codes must be unique.", dup.sum(),
              df.distributor_id[dup].unique())
    for c in ("wh_lat", "wh_lon"):
        df[c] = _to_num(df[c])
    nocoord = df.wh_lat.isna() | df.wh_lon.isna()
    if nocoord.any():
        r.add("error", t, "warehouse location", "Every distributor needs a warehouse latitude and longitude.",
              nocoord.sum(), df.distributor_id[nocoord])
    df = _swap_if_reversed(df, "wh_lat", "wh_lon", t, r, df.distributor_id)
    if "name" not in df.columns:
        df["name"] = df.distributor_id
    df["name"] = _clean_text(df["name"]).fillna(df.distributor_id)
    if "bookers" in df.columns:
        df["bookers"] = _to_num(df["bookers"])
        neg = df.bookers < 0
        if neg.any():
            r.add("warning", t, "bookers", "Negative booker counts were ignored.", neg.sum(), df.distributor_id[neg])
            df.loc[neg, "bookers"] = np.nan
    else:
        df["bookers"] = np.nan
    if df.empty:
        r.add("error", t, "rows", "The distributors table has no usable rows.")
        return None
    return df[["distributor_id", "name", "wh_lat", "wh_lon", "bookers"]].reset_index(drop=True)


# ------------------------------------------------------------------ outlets
def _prepare_outlets(df: pd.DataFrame, dists: pd.DataFrame | None, r: Report, a: Assumptions) -> pd.DataFrame | None:
    t = "outlets"
    n0 = len(df)
    df = df.copy()
    df["outlet_id"] = _clean_text(df["outlet_id"])
    drop = df.outlet_id.isna()
    if drop.any():
        r.add("warning", t, "outlet_id", "Rows without an outlet code were skipped.", drop.sum())
    dup = df.outlet_id.duplicated(keep="first") & ~drop
    if dup.any():
        r.add("warning", t, "unique outlet_id", "Duplicate outlet codes: the first row of each was kept.", dup.sum(),
              df.outlet_id[dup].unique())
    df = df[~drop & ~dup]

    for c in ("lat", "lon"):
        df[c] = _to_num(df[c])
    df = _swap_if_reversed(df, "lat", "lon", t, r, df.outlet_id, report_outside=False)
    nocoord = df.lat.isna() | df.lon.isna() | ~df.lat.between(-90, 90) | ~df.lon.between(-180, 180)
    if nocoord.any():
        r.add("warning", t, "coordinates", "Outlets with missing or impossible coordinates were set aside "
              "(they cannot be put on a beat). Geocode them and load again.", nocoord.sum(), df.outlet_id[nocoord])
    df = df[~nocoord]
    outside = ~(df.lat.between(*PK_LAT) & df.lon.between(*PK_LON))
    if outside.any():
        r.add("warning", t, "coordinates", "Points outside Pakistan. Check they are right.", outside.sum(),
              df.outlet_id[outside])
    zero = (df.lat.abs() < 1e-6) & (df.lon.abs() < 1e-6)
    if zero.any():
        r.add("warning", t, "coordinates", "Outlets at 0,0 (a missing GPS fix) were set aside.", zero.sum(),
              df.outlet_id[zero])
        df = df[~zero]
    stacked = df.duplicated(subset=["lat", "lon"], keep=False)
    if stacked.sum() > max(10, 0.05 * len(df)):
        r.add("warning", t, "coordinates", "Many outlets share exactly the same point. They were probably placed at "
              "an area centre during geocoding, so beats there will look shorter than they are.", stacked.sum())

    if len(df) == 0 or (n0 - len(df)) > MAX_BAD_ROW_SHARE * n0:
        r.add("error", t, "usable rows", f"Only {len(df):,} of {n0:,} outlets are usable. Fix the issues above first.")
        return None

    # text columns
    for c in ("area", "outlet_type", "distributor_id", "territory_distributor", "booker_id"):
        df[c] = _clean_text(df[c]) if c in df.columns else pd.Series(pd.NA, index=df.index, dtype="string")
    if df.area.isna().all():
        r.add("info", t, "area", "No area column: outlets were grouped into areas by a 2 km grid.")
        df["area"] = _grid_area(df)
    elif df.area.isna().any():
        r.add("info", t, "area", "Outlets without an area were labelled 'Unassigned'.", df.area.isna().sum())
        df["area"] = df.area.fillna("Unassigned")
    df["outlet_type"] = df.outlet_type.fillna("Unspecified")

    # distributors referenced must exist
    known = set(dists.distributor_id) if dists is not None else set()
    for c in ("distributor_id", "territory_distributor"):
        unknown = df[c].notna() & ~df[c].isin(known)
        if unknown.any():
            r.add("warning", t, c, f"{c} codes not in the distributors table were cleared "
                  "(those outlets are treated as uncovered or unassigned).", unknown.sum(), df.loc[unknown, c].unique())
            df.loc[unknown, c] = pd.NA

    # potential and class
    df["weekly_potential_rs"] = _to_num(df["weekly_potential_rs"]) if "weekly_potential_rs" in df.columns else np.nan
    neg = df.weekly_potential_rs < 0
    if neg.any():
        r.add("warning", t, "weekly_potential_rs", "Negative potential was ignored.", neg.sum(), df.outlet_id[neg])
        df.loc[neg, "weekly_potential_rs"] = np.nan
    if "outlet_class" in df.columns:
        cls = _clean_text(df.outlet_class).str.upper().str[:1]
        bad = cls.notna() & ~cls.isin(["A", "B", "C"])
        if bad.any():
            r.add("warning", t, "outlet_class", "Classes other than A, B or C were cleared.", bad.sum(),
                  df.outlet_id[bad])
            cls[bad] = pd.NA
        df["outlet_class"] = cls
    else:
        df["outlet_class"] = pd.Series(pd.NA, index=df.index, dtype="string")
    _fill_class_and_potential(df, r)
    if df.outlet_class.isna().any():
        r.add("error", t, "outlet_class", "Every outlet needs either an outlet_class or a weekly_potential_rs.",
              df.outlet_class.isna().sum(), df.outlet_id[df.outlet_class.isna()])
        return None

    # coverage and territory
    df["covered"] = df.distributor_id.notna()
    no_terr = df.territory_distributor.isna()
    df.loc[no_terr & df.covered, "territory_distributor"] = df.loc[no_terr & df.covered, "distributor_id"]
    _infer_territory(df, r)

    # today's beats
    df["beat_day"] = _parse_day(df["beat_day"], r) if "beat_day" in df.columns else np.nan
    _check_beats(df, r)

    cols = ["outlet_id", "area", "lat", "lon", "outlet_type", "weekly_potential_rs", "outlet_class", "covered",
            "distributor_id", "territory_distributor", "booker_id", "beat_day"]
    df = df[cols].reset_index(drop=True)
    for c in ("area", "outlet_type", "outlet_class", "outlet_id"):
        df[c] = df[c].astype(str)
    for c in ("distributor_id", "territory_distributor", "booker_id"):
        df[c] = df[c].astype(object).where(df[c].notna(), None)
    return df


def _fill_class_and_potential(df: pd.DataFrame, r: Report) -> None:
    pot, cls = df.weekly_potential_rs, df.outlet_class
    if cls.isna().any() and pot.notna().sum() >= 20:
        q85, q50 = pot.quantile([0.85, 0.50])
        derived = np.where(pot >= q85, "A", np.where(pot >= q50, "B", "C"))
        fill = cls.isna() & pot.notna()
        df.loc[fill, "outlet_class"] = derived[fill.to_numpy()]
        r.add("info", "outlets", "outlet_class", "Outlet classes were set from potential: top 15% A, next 35% B, rest C.",
              fill.sum())
    if pot.isna().any():
        known = df.dropna(subset=["weekly_potential_rs"])
        med = known.groupby("outlet_class").weekly_potential_rs.median() if len(known) >= 20 else pd.Series(dtype=float)
        default = {"A": 10_000.0, "B": 4_000.0, "C": 1_500.0}
        fill = pot.isna() & df.outlet_class.notna()
        df.loc[fill, "weekly_potential_rs"] = [med.get(c, default[c]) for c in df.loc[fill, "outlet_class"]]
        if fill.any():
            src = "the median of outlets of the same class" if len(med) else "class defaults A 10,000 / B 4,000 / C 1,500 (assumption)"
            r.add("warning" if not len(med) else "info", "outlets", "weekly_potential_rs",
                  f"Missing potential was filled with {src}. Coverage priorities depend on it.", fill.sum())


def _infer_territory(df: pd.DataFrame, r: Report) -> None:
    """Uncovered outlets with no territory get the distributor that serves most covered outlets in their area,
    unless that area has none (then they stay unassigned: white space)."""
    owner = df[df.covered].groupby("area").distributor_id.agg(lambda s: s.mode().iat[0])
    # an area is someone's territory only if a meaningful share of it is served
    share = df.groupby("area").covered.mean()
    owner = owner[share.reindex(owner.index) >= 0.10]
    miss = df.territory_distributor.isna()
    fill = miss & df.area.isin(owner.index)
    if fill.any():
        df.loc[fill, "territory_distributor"] = df.loc[fill, "area"].map(owner)
        r.add("info", "outlets", "territory_distributor",
              "Uncovered outlets were placed in the territory of the distributor that serves most of their area.",
              fill.sum())


def _parse_day(s: pd.Series, r: Report) -> pd.Series:
    txt = s.astype("string").str.strip().str.lower()
    num = pd.to_numeric(txt, errors="coerce")
    named = txt.map(lambda x: DAY_NAMES.get(x) if isinstance(x, str) else None)
    out = num.where(num.notna(), named.astype("Float64"))
    bad = txt.notna() & (txt != "") & ~(out.isin([1, 2, 3, 4, 5, 6]))
    if bad.any():
        r.add("warning", "outlets", "beat_day", "Beat days must be 1-6 or Mon-Sat; others were cleared.", bad.sum())
        out[bad] = np.nan
    return out.astype(float)


def _check_beats(df: pd.DataFrame, r: Report) -> None:
    has = df.booker_id.notna() & df.beat_day.notna()
    partial = df.covered & (df.booker_id.notna() ^ df.beat_day.notna())
    if partial.any():
        r.add("warning", "outlets", "today's beats", "Some outlets have a booker but no day, or a day but no booker. "
              "Their beat was cleared.", partial.sum())
        df.loc[partial, ["booker_id", "beat_day"]] = [None, np.nan]
    uncovered_with_beat = ~df.covered & has
    if uncovered_with_beat.any():
        r.add("warning", "outlets", "today's beats", "Outlets with a booker but no serving distributor: the beat was "
              "cleared.", uncovered_with_beat.sum())
        df.loc[uncovered_with_beat, ["booker_id", "beat_day"]] = [None, np.nan]
    for did, g in df[df.covered].groupby("distributor_id"):
        share = g.beat_day.notna().mean()
        if 0 < share < 0.9:
            r.add("warning", "outlets", "today's beats",
                  f"{did}: only {share:.0%} of covered outlets have today's beat. Today's plan for {did} will be "
                  "replaced by the planner's own beats for comparison.", (g.beat_day.isna()).sum())
            df.loc[g.index, ["booker_id", "beat_day"]] = [None, np.nan]
    if not df.beat_day.notna().any():
        r.add("info", "outlets", "today's beats", "No current beats given: 'today' uses the planner's beats for each "
              "distributor's current team, so savings from redrawing beats are not measured.")


def _swap_if_reversed(df, latc, lonc, t, r, ids, report_outside=True):
    """In Pakistan latitude < longitude; a reversed pair is a common export mistake."""
    rev = df[latc].between(*PK_LON) & df[lonc].between(*PK_LAT)
    if rev.any():
        df = df.copy()
        a_, b_ = df.loc[rev, latc].to_numpy(copy=True), df.loc[rev, lonc].to_numpy(copy=True)
        df.loc[rev, latc], df.loc[rev, lonc] = b_, a_
        r.add("warning", t, "coordinates", "Latitude and longitude looked swapped and were exchanged.", rev.sum(),
              ids[rev])
    outside = ~(df[latc].between(*PK_LAT) & df[lonc].between(*PK_LON)) & df[latc].notna()
    if report_outside and outside.any():
        r.add("warning", t, "coordinates", "Points outside Pakistan. Check they are right.", outside.sum(), ids[outside])
    return df


def _grid_area(df: pd.DataFrame) -> pd.Series:
    g = 0.018
    return ("Zone " + (np.floor(df.lat / g)).astype(int).astype(str) + "-" +
            (np.floor(df.lon / g)).astype(int).astype(str))


# ------------------------------------------------------------------ monthly
def _prepare_monthly(df: pd.DataFrame, dists: pd.DataFrame | None, r: Report) -> pd.DataFrame | None:
    t = "monthly"
    df = df.copy()
    df["distributor_id"] = _clean_text(df.distributor_id)
    period = pd.to_datetime(df.month.astype("string").str.strip(), errors="coerce", format="mixed")
    bad = period.isna()
    if bad.any():
        r.add("warning", t, "month", "Rows with an unreadable month were skipped (use YYYY-MM).", bad.sum())
    df["month"] = period.dt.to_period("M").astype(str)
    df = df[~bad]
    num = ["booked_cases", "delivered_cases", "primary_cases", "closing_stock_cases", "opening_stock_cases",
           "secondary_value_rs", "bookers", "vans"]
    for c in num:
        df[c] = _to_num(df[c]) if c in df.columns else np.nan
    req = ["booked_cases", "delivered_cases", "primary_cases", "closing_stock_cases"]
    missing = df[req].isna().any(axis=1) | (df[req] < 0).any(axis=1)
    if missing.any():
        r.add("warning", t, "values", "Rows with missing or negative case counts were skipped.", missing.sum())
        df = df[~missing]
    unknown = ~df.distributor_id.isin(set(dists.distributor_id)) if dists is not None else df.distributor_id.isna()
    if unknown.any():
        r.add("warning", t, "distributor_id", "Rows for distributors not in the distributors table were skipped.",
              unknown.sum(), df.distributor_id[unknown].unique())
        df = df[~unknown]
    dup = df.duplicated(subset=["distributor_id", "month"], keep="last")
    if dup.any():
        r.add("warning", t, "duplicates", "Repeated distributor-months: the last row was kept.", dup.sum())
        df = df[~dup]
    over = df.delivered_cases > df.booked_cases
    if over.any():
        r.add("warning", t, "fill rate", "Delivered more than booked in some months (fill rate above 100%). "
              "Check that both columns use the same unit.", over.sum())
    if df.empty:
        r.add("warning", t, "rows", "No usable monthly rows: the scorecard will show coverage only.")
        return None
    df = df.sort_values(["distributor_id", "month"])
    prev_close = df.groupby("distributor_id").closing_stock_cases.shift(1)
    df["opening_stock_cases"] = df.opening_stock_cases.fillna(prev_close).fillna(df.closing_stock_cases)
    months = df.groupby("distributor_id").month.nunique()
    short = months[months < 6]
    if len(short):
        r.add("warning", t, "history", "Fewer than 6 months for some distributors: the quarter-on-quarter trend "
              "is not available for them.", len(short), short.index)
    return df.reset_index(drop=True)


# ------------------------------------------------------------------ cross-table
def _fill_bookers(dists: pd.DataFrame, outlets: pd.DataFrame, r: Report, a: Assumptions) -> pd.DataFrame:
    from .sizing import first_estimate
    dists = dists.copy()
    counted = outlets.dropna(subset=["booker_id"]).groupby("distributor_id").booker_id.nunique()
    for i, row in dists.iterrows():
        if pd.notna(row.bookers):
            continue
        did = row.distributor_id
        if did in counted.index:
            dists.at[i, "bookers"] = counted[did]
            r.add("info", "distributors", "bookers", f"{did}: booker count taken from today's beats ({counted[did]}).")
        else:
            served = outlets[outlets.distributor_id == did]
            n = first_estimate(served, a) if len(served) else 0
            dists.at[i, "bookers"] = n
            r.add("warning", "distributors", "bookers",
                  f"{did}: no booker count given, so {n} was estimated from its outlets' workload.")
    dists["bookers"] = dists.bookers.astype(int)
    served = outlets[outlets.covered].groupby("distributor_id").size()
    idle = dists[~dists.distributor_id.isin(served.index)]
    if len(idle):
        r.add("warning", "distributors", "outlets served", "Distributors serving no outlets in the outlets table. "
              "They stay on the scorecard but get no beats.", len(idle), idle.distributor_id)
    return dists


def _check_geography(outlets: pd.DataFrame, dists: pd.DataFrame, r: Report) -> None:
    wh = dists.set_index("distributor_id")
    cov = outlets[outlets.covered]
    if cov.empty:
        r.add("warning", "outlets", "coverage", "No outlet has a serving distributor: everything will show as "
              "uncovered and 'today' has no plan to compare against.")
        return
    km = haversine_km(cov.lat.to_numpy(), cov.lon.to_numpy(),
                      wh.loc[cov.distributor_id, "wh_lat"].to_numpy(), wh.loc[cov.distributor_id, "wh_lon"].to_numpy())
    far = km > FAR_WAREHOUSE_KM
    if far.any():
        r.add("warning", "outlets", "distance to warehouse",
              f"Outlets more than {FAR_WAREHOUSE_KM:.0f} km from their distributor's warehouse. Check the "
              "coordinates or the distributor code.", far.sum(), cov.outlet_id[far])
