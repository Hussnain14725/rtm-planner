"""Command line.

    python -m rtm template  my_template.xlsx            empty input workbook with instructions
    python -m rtm demo-data demo_input.xlsx             a synthetic demo region as a filled example
    python -m rtm check     my_data.xlsx                import checks only
    python -m rtm plan      my_data.xlsx --out plan.xlsx [--scenario more|replan] [--assumptions a.json]

Every command except template takes --industry fmcg|fertilizer|generic (default fmcg), which sets the
default assumptions, the demo region and the words used in the action plan. A saved assumptions file
replaces the industry's assumptions but keeps its words.

my_data can be an .xlsx workbook (sheets outlets, distributors, monthly) or a folder of CSVs.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from .config import Assumptions
from .profiles import PROFILES
from .profiles import get as get_profile


def _report(report) -> None:
    df = report.to_frame()
    print(f"Checks: {report.n('error')} errors, {report.n('warning')} warnings, {report.n('info')} notes")
    for r in df.itertuples():
        extra = f" [{r.rows} rows]" if r.rows else ""
        ex = f" e.g. {r.examples}" if r.examples else ""
        print(f"  {r.level.upper():8} {r.table}.{r.check}: {r.message}{extra}{ex}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m rtm", description="Route-to-market planner")
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("template", help="write an empty input workbook")
    t.add_argument("out")
    d = sub.add_parser("demo-data", help="write the synthetic city as an input workbook")
    d.add_argument("out")
    c = sub.add_parser("check", help="check input data")
    c.add_argument("input")
    p = sub.add_parser("plan", help="check data, run the planner and write the action plan")
    p.add_argument("input")
    p.add_argument("--out", default="action_plan.xlsx")
    p.add_argument("--scenario", choices=["more", "replan"], default="more",
                   help="more = same team, more outlets (default); replan = same outlets, redrawn beats")
    p.add_argument("--assumptions", help="JSON file saved from the dashboard")
    for sp in (d, c, p):
        sp.add_argument("--industry", choices=list(PROFILES), default="fmcg",
                        help="sets default assumptions, the demo region and the words used (default fmcg)")
    args = ap.parse_args(argv)

    if args.cmd == "template":
        from .templates import template_workbook
        Path(args.out).write_bytes(template_workbook())
        print(f"Wrote {args.out}")
        return 0
    if args.cmd == "demo-data":
        from .generate import generate, to_input_tables
        from .templates import tables_workbook
        Path(args.out).write_bytes(tables_workbook(to_input_tables(generate(industry=args.industry))))
        print(f"Wrote {args.out}")
        return 0

    from .ingest import prepare, read_tables
    prof = get_profile(args.industry)
    a = prof.assumptions
    if getattr(args, "assumptions", None):
        a = Assumptions.from_dict(json.loads(Path(args.assumptions).read_text()))
    data, report = prepare(read_tables(args.input), a)
    _report(report)
    if not report.ok:
        print("Fix the errors above and run again.")
        return 1
    if args.cmd == "check":
        return 0

    from . import planner
    from .export import action_plan_workbook
    t0 = time.time()
    b = planner.run_baseline(data, a)
    replan = planner.scenario_replan(b)
    results = [b.current, replan]
    chosen = replan
    if args.scenario == "more":
        chosen = planner.scenario_same_bookers_more_outlets(b)
        results.append(chosen)
    Path(args.out).write_bytes(action_plan_workbook(b, chosen, results, report, terms=prof.terms))
    s, n = b.current.summary, chosen.summary
    print(f"Planned in {time.time() - t0:.0f} s. {chosen.name}: {prof.terms.outlets} {s['active_outlets']:,} -> "
          f"{n['active_outlets']:,}, {prof.terms.reps} {s['bookers']} -> {n['bookers']}.")
    print(f"Wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
