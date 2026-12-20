# Route-to-market planner

A decision tool for FMCG sales and distribution managers. It answers four questions a Head of Sales, RSM or ASM faces
every quarter:

1. **Where should we extend coverage next?** Uncovered outlets ranked by the sales a booker's time can win there, and
   areas no warehouse can reach.
2. **Which distributors should we grow, fix or replace?** A scorecard of numeric distribution, fill rate,
   primary-over-secondary gap, stock days, cost per case and distributor ROI, with flags, reasons and a suggested action.
3. **How many order bookers and beats does a territory need?** A workload model plus a route optimiser builds the beats
   (A outlets twice a week, B weekly, C fortnightly) and finds the smallest team whose days fit.
4. **What happens if we change the setup?** Redraw beats, keep the team and add outlets, or appoint a new distributor,
   compared side by side before anyone acts.

It runs on a synthetic Lahore-style city: real neighbourhood names, but every outlet, distributor and sale is made up.
The outputs show the method, not a real market answer.

## How it is used today, and what changes

In most Pakistani FMCG sales teams the Territory Sales Officer builds the permanent journey plan in Excel, the ASM
reviews KPIs weekly, beats are drawn from local knowledge and redrawn only after a big event. Coverage gaps and cost per
case rarely sit on the same page. This planner puts them together and makes a redesign take minutes instead of days.

## What it finds on the synthetic city

| Question | Answer from the planner |
|----------|-------------------------|
| Coverage | Numeric distribution is 54%. Shahdara (about 800 outlets) has no distributor within reach. |
| Distributors | Canal Distributors is loading stock (68 stock days, ROI 11%); Johar Enterprises covers only 42% of its territory; Model Town Agencies fills 79% of orders; Ravi Traders is healthy. These are the profiles planted in the data. |
| Bookers | Today's 4,935 outlets need 36 bookers with redrawn beats, against 45 today. |
| Same team, more outlets | The same 45 bookers can cover about 7,300 outlets (numeric distribution 80%). |
| New distributor | A standalone distributor in Shahdara would earn about 0% ROI, well below the 25% a distributor needs. The planner points to a sub-distributor arrangement or a higher incentive instead. |

The before/after gains depend on how untidy the synthetic "today" plan is. They show what the planner measures, not a
result to quote. See `docs/assumptions.md`.

## Run it

```bash
git clone https://github.com/Hussnain14725/rtm-planner.git
cd rtm-planner
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app/streamlit_app.py
```

The synthetic data is generated on first run (fixed seed). To regenerate it: `python -m rtm.generate`.

## Dashboard

| Tab | For | Shows |
|-----|-----|-------|
| Overview | Head of Sales | Headline KPIs, coverage by area, what needs a decision |
| Coverage gaps | RSM | Map of uncovered outlets, areas ranked by sales per booker-minute, white space |
| Distributor scorecard | RSM | Last-quarter scorecard with flags and actions, monthly trends against limits |
| Bookers and beats | ASM / TSO | Bookers needed per distributor, one booker's day today vs redrawn on a map |
| Scenarios | Head of Distribution | Today vs three options on the same measures; new-distributor viability |
| Impact | Finance | Rupee effect measured on the city and the brief's worked example |
| Data | Reviewer | All tables, downloadable as CSV |

Every main assumption (strike rate, call cap, visit policy, booker pay, petrol, win share) can be changed in the
sidebar.

## How it works

| Step | Method |
|------|--------|
| Coverage priority | Expected sales of an uncovered outlet divided by the booker minutes it adds (service time, ride from its nearest neighbour, share of the ride out) |
| Scorecard | SQL views (DuckDB) over monthly primary, secondary and stock data; thresholds in `rtm/config.py` |
| Beats | Balanced k-means: one patch per booker, three zones per patch, each zone worked on a paired day (Mon/Thu, Tue/Fri, Wed/Sat) |
| Routing | OR-Tools open path from the warehouse through every shop of the day |
| Sizing | Smallest booker count for which 95% of beat days fit the working day and the call cap |
| Distributor ROI | Annual profit (margin + incentive + booker subsidy - costs) over stock and cash tied up |

Details: `docs/03-design.md`.

## Project documents

The project follows the structure of ISO standards for requirements, design, testing and project management, scaled to
a one-person project. It is not certified.

| Document | Based on |
|----------|----------|
| [Project management plan](docs/01-project-plan.md): scope, WBS, risk register, change control | ISO 21502 |
| [Requirements](docs/02-requirements.md): stakeholder needs, FR and NFR with IDs | ISO/IEC/IEEE 29148, ISO/IEC 25010 |
| [Design](docs/03-design.md): modules, data model, algorithms, design decisions | ISO/IEC/IEEE 42010 |
| [Test plan and report](docs/04-test-plan.md): approach, traceability matrix, results | ISO/IEC/IEEE 29119-3 |
| [Assumptions register](docs/assumptions.md): every number and its source | |
| [Changelog](CHANGELOG.md), [Contributing](CONTRIBUTING.md) | Semantic Versioning, Keep a Changelog |

## Tests

```bash
pip install -r requirements-dev.txt
ruff check .
pytest
```

24 tests cover every functional requirement, including a check that the scorecard catches each planted distributor
problem and a smoke test of the whole dashboard. CI runs lint and tests on Python 3.11 to 3.13.

## Limits

- Synthetic data only. Potential scores and costs are assumptions a company would replace with its own sales history.
- Distances are straight-line distances times a road factor, not a road network.
- One city, one company. No live DMS or ERP connection.

## Project layout

```
rtm/            planning engine (config, generate, coverage, scorecard, sizing, routing, economics, planner, impact)
sql/            scorecard SQL views
app/            Streamlit dashboard
tests/          pytest suite, one docstring per requirement verified
docs/           project plan, requirements, design, test plan, assumptions
```
