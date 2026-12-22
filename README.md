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

It works end to end on a company's own data: download the template, fill in outlets, distributors and (optionally)
monthly sales, upload it, read the data check, explore the analysis and download an action plan in Excel with a
journey plan for every booker. A synthetic Lahore-style city is included as a demo: real neighbourhood names, but every
outlet, distributor and sale is made up.

## How it is used today, and what changes

In most Pakistani FMCG sales teams the Territory Sales Officer builds the permanent journey plan in Excel, the ASM
reviews KPIs weekly, beats are drawn from local knowledge and redrawn only after a big event. Coverage gaps and cost per
case rarely sit on the same page. This planner puts them together and makes a redesign take minutes instead of days.

## What it finds on the synthetic city

| Question | Answer from the planner |
|----------|-------------------------|
| Coverage | Numeric distribution is 54%. Shahdara (about 800 outlets) has no distributor within reach. |
| Distributors | Canal Distributors is loading stock (68 stock days); Johar Enterprises covers only 42% of its territory; Model Town Agencies fills 79% of orders; Ravi Traders is healthy. These are the profiles planted in the data. |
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

The dashboard opens on the demo city. Choose **My data** in the sidebar to upload your own.

## Use it with your own data

1. **Get the template.** Sidebar: *Download input template*, or `python -m rtm template my_data.xlsx`. The *Read me*
   sheet explains every column. Only `outlets` (code, latitude, longitude, plus class or potential) and
   `distributors` (code, warehouse location) are required. `monthly` sales, today's bookers and beats are optional.
   Common header names such as *Shop ID*, *Latitude* or *DSR ID* are recognised.
2. **Upload it.** Sidebar: *My data*. One workbook or several CSV files.
3. **Read the data check.** Every problem is listed with its row count and examples. Errors (a missing column, too
   few usable outlets) stop the analysis. Warnings say what was set aside or repaired, such as swapped
   latitude/longitude, outlets at 0,0, duplicate codes or unknown distributor codes. Notes say what the planner
   filled in, such as classes from potential or booker counts from today's beats.
4. **Explore.** Coverage gaps, scorecard, bookers and beats, scenarios and impact, all on your data. Adjust the
   assumptions in the sidebar and save them as a `.json` file to reuse.
5. **Download the action plan.** *Action plan* tab. The workbook has these sheets:

| Sheet | Contents |
|-------|----------|
| Summary | Today vs the chosen plan, and every decision in one line |
| Distributor actions | Scorecard with issues, reasons and the suggested action |
| Journey plan | Distributor, booker, day, fortnight week, stop number, outlet, location; new outlets marked |
| Booker days | Calls, km and minutes of every beat day, flagged if over time |
| Outlets to add | New outlets with their booker, first visit day and expected sales |
| White space | Areas that need a new distributor |
| Scenarios | All options side by side |
| Assumptions | Every planning number used |
| Data checks | The import report |

The same flow runs without the dashboard:

```bash
python -m rtm check my_data.xlsx                     # data check only
python -m rtm plan my_data.xlsx --out plan.xlsx      # check, plan and write the action plan
python -m rtm plan my_data.xlsx --scenario replan --assumptions rtm_assumptions.json
python -m rtm demo-data demo_input.xlsx              # the demo city as a filled example
```

Uploaded data is processed on the machine running the planner and is not stored.

## Dashboard

| Tab | For | Shows |
|-----|-----|-------|
| Overview | Head of Sales | Headline KPIs, coverage by area, what needs a decision |
| Coverage gaps | RSM | Map of uncovered outlets, areas ranked by sales per booker-minute, white space |
| Distributor scorecard | RSM | Last-quarter scorecard with flags and actions, monthly trends against limits |
| Bookers and beats | ASM / TSO | Bookers needed per distributor, one booker's day today vs redrawn on a map |
| Scenarios | Head of Distribution | Today vs three options on the same measures; new-distributor viability |
| Impact | Finance | Rupee effect measured on the city and the brief's worked example |
| Action plan | ASM / TSO | Build and download the action plan workbook, with a preview of the journey plan |
| Data check | Everyone | The import report and the cleaned tables, downloadable as CSV |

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

36 tests cover every functional requirement. They include a check that the scorecard catches each planted
distributor problem, a deliberately messy upload that must be repaired and reported, the action plan workbook, the
command line, and a smoke test of the whole dashboard. CI runs lint and tests on Python 3.11 to 3.13.

## Limits

- Synthetic data only. Potential scores and costs are assumptions a company would replace with its own sales history.
- Distances are straight-line distances times a road factor, not a road network.
- One city, one company per run. No live DMS or ERP connection: data comes in as a file export.

## Project layout

```
rtm/            planning engine (config, schema, ingest, generate, coverage, scorecard, sizing, routing,
                economics, planner, impact, export, templates, command line)
sql/            scorecard SQL views
app/            Streamlit dashboard
tests/          pytest suite, one docstring per requirement verified
docs/           project plan, requirements, design, test plan, assumptions
```
