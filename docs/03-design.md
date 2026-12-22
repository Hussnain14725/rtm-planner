# Design description

| | |
|---|---|
| Document | RTM-SDD |
| Version | 1.2, 23 December 2026 |
| Structure | Views and decisions in the spirit of ISO/IEC/IEEE 42010 (architecture description), kept short |

## 1. Context

End-to-end flow (0.2.0):

```
 template.xlsx ──▶ company fills it ──▶ upload / CLI ──▶ ingest: read, match headers, check, repair, report
                                                              │ errors stop here (Data check)
                                                              ▼
                               planner: baseline, scenarios ──▶ dashboard ──▶ action plan workbook (.xlsx)
```

```
 Synthetic data (CSV)          Planning engine (Python package rtm)            Dashboard (Streamlit)
 ┌──────────────────┐   ┌──────────────────────────────────────────────┐   ┌────────────────────┐
 │ areas            │──▶│ coverage   numeric distribution, hotspots    │──▶│ Overview           │
 │ distributors     │   │ scorecard  SQL views in DuckDB + flags       │   │ Coverage gaps      │
 │ outlets          │   │ sizing     workload model, beats, sizing     │   │ Distributor score  │
 │ monthly sales    │   │ routing    OR-Tools open-path solver         │   │ Bookers and beats  │
 └──────────────────┘   │ economics  distributor P&L and ROI           │   │ Scenarios          │
        ▲               │ planner    baseline + scenarios              │   │ Impact             │
        │               │ impact     rupee levers                      │   │ Data               │
  rtm/generate.py       └──────────────────────────────────────────────┘   └────────────────────┘
                                  ▲ all numbers from rtm/config.py
```

## 2. Modules

| Module | Responsibility | Requirements |
|--------|----------------|--------------|
| `rtm/config.py` | All assumptions as frozen dataclasses | NFR-03 |
| `rtm/profiles.py` | Industry profiles: words, default assumptions, demo; visit-policy text | FR-22, FR-23 |
| `rtm/generate.py` | Synthetic demo regions (beverage city, fertilizer district) with planted distributor profiles | FR-01, FR-24, NFR-07 |
| `rtm/geo.py` | Haversine distances, grid cells, local projection | FR-03, FR-07 |
| `rtm/coverage.py` | Numeric distribution, outlet and cell opportunities, white space | FR-02, FR-03 |
| `sql/scorecard.sql`, `rtm/scorecard.py` | Scorecard views, flags, suggested actions | FR-04, FR-05 |
| `rtm/routing.py` | Visit order inside a beat (OR-Tools, 2-opt fallback) | FR-07 |
| `rtm/sizing.py` | Balanced clustering, beat design, plan evaluation, booker sizing | FR-06, FR-07, FR-08 |
| `rtm/economics.py` | Distributor P&L, ROI, cost per case | FR-04, FR-11 |
| `rtm/planner.py` | Baseline and the three scenarios, comparison tables | FR-08 to FR-12 |
| `rtm/impact.py` | Measured levers and the brief's worked example | FR-13 |
| `rtm/schema.py` | Input data contract: tables, columns, aliases, examples | FR-16 |
| `rtm/ingest.py` | Read workbook or CSVs, check, repair, report; fill optional data | FR-16, FR-17, FR-18 |
| `rtm/templates.py` | Input template and demo-input workbooks | FR-16 |
| `rtm/export.py` | Action plan workbook, journey plan | FR-19 |
| `rtm/__main__.py` | Command line | FR-21 |
| `app/streamlit_app.py` | Dashboard: data, assumptions (save/load), analysis, action plan | FR-14, FR-15, FR-20, NFR-06 |

## 3. Data model

| Table | Grain | Key columns |
|-------|-------|-------------|
| `areas` | one row per neighbourhood | area, lat, lon, income_tier, distributor_id |
| `distributors` | one row per distributor | distributor_id, name, wh_lat, wh_lon, bookers, profile |
| `outlets` | one row per shop | outlet_id, area, lat, lon, outlet_type, outlet_class, weekly_potential_rs, covered, distributor_id, territory_distributor, booker_id, beat_day |
| `monthly` | distributor x month | booked, delivered and primary cases, opening and closing stock, secondary value, bookers, vans |

`territory_distributor` is the distributor whose territory the outlet sits in; `distributor_id` is who serves it today
(empty if uncovered).

## 4. Key algorithms

**Coverage priority.** For an uncovered outlet, expected weekly sales = potential x win share; added workload = visits
x (service time + ride from its nearest neighbour) + a share of the ride from the warehouse. Priority is rupees per
booker-minute. Areas more than 6 km from every warehouse with no territory owner need a new distributor.

**Beat design.** Balanced k-means splits a distributor's outlets into one patch per booker (equal weekly workload),
each patch into three zones, and each zone into a Monday/Thursday, Tuesday/Friday or Wednesday/Saturday pair. Customers
visited twice a week sit on both days of their pair; the rest are split between the two days.

**Visit cycle.** The cycle is as long as the least frequent class: 1, 2 or 4 weeks. A customer visited fortnightly or
every four weeks gets a week slot. Slots are dealt out in angular order around each rep-day, carrying the remainder
from one rep-day to the next, so each week of the cycle has about the same calls and each week's route still sweeps
the whole patch.

**Routing.** Each beat day is an open path from the warehouse (morning briefing) through all its shops, solved with
OR-Tools (path-cheapest-arc plus local search; guided local search optional). A dummy end node makes the path open.

**Sizing.** Start from a workload estimate, add bookers until 95% of beat days fit both the working day and the call
cap, then remove bookers while that still holds.

**Distributor economics.** Income = margin + incentive on secondary sales + company share of booker pay. Costs =
booker pay, fuel, vans, warehouse, overheads. ROI = annual profit / (stock at cost + cash in transit).

## 5. Design decisions

| ID | Decision | Reason | Alternative rejected |
|----|----------|--------|----------------------|
| DD-01 | DuckDB with plain SQL views for the scorecard | Same SQL would run on PostgreSQL; no server to install for a reviewer | PostgreSQL + PostGIS (planned for a later release if real data arrives) |
| DD-02 | Straight-line distance x road factor | No routing server or map data download needed; good enough for comparing plans | OSRM road network |
| DD-03 | Balanced k-means then routing, not one big vehicle-routing model | Explainable to a sales manager, fast, and matches how TSOs think (patch, then day) | Single VRP with time windows for all outlets |
| DD-04 | Parallel processes only where the OS can fork; serial otherwise | Spawn would re-run the dashboard script on Windows and macOS | Threads (slower: native libraries compete for cores) |
| DD-05 | Streamlit dashboard | One language, quick to review, runs locally | Power BI (needs a licence and cannot run the optimiser) |
| DD-06 | All assumptions in one frozen config | Traceable to the assumptions register; scenarios are copies with changes | Constants spread across modules |
| DD-07 | The demo city goes through the same import checks as uploaded data | One code path, so the demo proves the import too | Separate loader for demo data |
| DD-08 | Repair-and-report rather than reject on row-level problems; reject only when more than 20% of outlets are unusable | Real exports are messy; a manager should get a plan and a to-do list, not a refusal | Strict rejection of any bad row |
| DD-09 | Excel as the output format | It is what TSOs and ASMs already use for the PJP | PDF report (not editable), database export |
| DD-10 | One method with industry profiles (words + default assumptions), not a fork per industry | FMCG and fertilizer differ in numbers and vocabulary, not in the planning problem; one code path stays tested | Separate apps per industry; a free-text glossary |
| DD-11 | Input column names stay fixed (`outlet_id`, `booker_id`, `*_cases`), with industry aliases (`dealer_code`, `so_id`, `*_bags`) | One data contract for every industry; files from any DMS or ERP still match | Renaming columns per industry |
