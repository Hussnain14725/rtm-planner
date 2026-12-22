# Route-to-market planner

A decision tool for sales and distribution managers in any company whose field team visits retailers or dealers that
are supplied by distributors or depots: beverages and FMCG, fertilizer and agri inputs, and others such as cement,
paint, pharma or tobacco. It answers four questions a Head of Sales, regional manager or area manager faces every
quarter:

1. **Where should we extend coverage next?** Uncovered customers ranked by the sales a rep's time can win there, and
   areas no warehouse can reach.
2. **Which distributors should we grow, fix or replace?** A scorecard of numeric distribution, fill rate,
   primary-over-secondary gap, stock days, cost per case or bag and distributor ROI, with flags, reasons and a
   suggested action.
3. **How many reps and routes does a territory need?** A workload model plus a route optimiser builds the visit plan
   and finds the smallest team whose days fit.
4. **What happens if we change the setup?** Redraw the plan, keep the team and add customers, or appoint a new
   distributor, compared side by side before anyone acts.

It works end to end on a company's own data: download the template, fill in customers, distributors and (optionally)
monthly sales, upload it, read the data check, explore the analysis and download an action plan in Excel with a
visit plan for every rep.

## Industries

Pick the industry at the top of the sidebar (or `--industry` on the command line). It sets the words on every screen
and in the action plan, the visit rules, travel and cost defaults, and the demo. Every value stays editable, and the
method is the same for all of them.

| Industry | Customer / rep / unit | Visits (A / B / C) | Travel | Demo |
|----------|-----------------------|--------------------|--------|------|
| Beverages and FMCG | outlet / order booker / case | twice a week / weekly / fortnightly | motorbike in a city, up to 30 calls a day | Lahore-style city, 9,100 outlets, 5 distributors |
| Fertilizer and agri inputs | dealer / sales officer / bag | weekly / fortnightly / every four weeks | car between towns, up to 8 calls a day | Sahiwal, Okara and Pakpattan-style district, 1,300 dealers, 5 distributors |
| Other distributor or dealer network | customer / sales rep / unit | weekly / weekly / fortnightly | middle-of-the-road defaults | the FMCG city with neutral words |

Both demos use real place names, but every customer, distributor and sale is made up. The defaults and their sources
are in `docs/assumptions.md`.

## How it is used today, and what changes

In most Pakistani sales teams the field manager (a Territory Sales Officer in FMCG, a sales officer or area manager in
fertilizer) builds the visit plan in Excel, the area manager reviews KPIs weekly, routes are drawn from local
knowledge and redrawn only after a big event. Coverage gaps and cost to serve rarely sit on the same page. This
planner puts them together and makes a redesign take minutes instead of days.

## What it finds on the demos

| Question | Beverage city | Fertilizer district |
|----------|---------------|---------------------|
| Coverage | Numeric distribution 54%. Shahdara (about 800 outlets) has no distributor within reach. | Numeric distribution 44%. Pakpattan (about 140 dealers) has no distributor within reach. |
| Distributors | One is loading stock (68 stock days), one covers only 42% of its territory, one fills 79% of orders, one is healthy. | One is loading stock (53 stock days), one covers only 34% of its territory, one fills 81% of orders, one is healthy. |
| Team size | Today's 4,935 outlets need 36 order bookers with redrawn beats, against 45 today. | Today's 572 dealers need 10 sales officers with redrawn tours, against 14 today. |
| Same team, more customers | 45 bookers can cover about 7,300 outlets (80%). | 14 sales officers can cover about 1,050 dealers (81%). |
| New distributor | A standalone distributor in Shahdara would earn about 0% ROI, well below the 25% a distributor needs. | A distributor in Pakpattan would earn about 20% ROI, just under the 25% line. |

These are the problems planted in the synthetic data, so finding them shows the checks work. The before/after gains
depend on how untidy the synthetic "today" plan is. They show what the planner measures, not a result to quote.

## Run it

```bash
git clone https://github.com/Hussnain14725/rtm-planner.git
cd rtm-planner
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app/streamlit_app.py
```

The dashboard opens on the beverage demo. Choose the industry at the top of the sidebar, and **My data** to upload your own.

## Use it with your own data

1. **Get the template.** Sidebar: *Download input template*, or `python -m rtm template my_data.xlsx`. The *Read me*
   sheet explains every column. Only `outlets` (one row per shop, dealer or customer: code, latitude, longitude, plus class or potential) and
   `distributors` (code, warehouse location) are required. `monthly` sales, today's bookers and beats are optional.
   Common header names such as *Shop ID*, *Dealer code*, *Latitude*, *DSR ID* or *SO ID* are recognised.
2. **Upload it.** Sidebar: *My data*. One workbook or several CSV files.
3. **Read the data check.** Every problem is listed with its row count and examples. Errors (a missing column, too
   few usable outlets) stop the analysis. Warnings say what was set aside or repaired, such as swapped
   latitude/longitude, outlets at 0,0, duplicate codes or unknown distributor codes. Notes say what the planner
   filled in, such as classes from potential or rep counts from today's visit plan.
4. **Explore.** Coverage gaps, scorecard, reps and routes, scenarios and impact, all on your data. Adjust the
   assumptions in the sidebar and save them as a `.json` file to reuse.
5. **Download the action plan.** *Action plan* tab. The workbook has these sheets (named in the industry's words):

| Sheet | Contents |
|-------|----------|
| Summary | Today vs the chosen plan, and every decision in one line |
| Distributor actions | Scorecard with issues, reasons and the suggested action |
| Journey plan | Distributor, rep, day, week of the cycle, stop number, customer, location; new customers marked |
| Rep days (e.g. *Order booker days*) | Calls, km and minutes of every day, flagged if over time |
| Customers to add (e.g. *Dealers to add*) | New customers with their rep, first visit day and expected sales |
| White space | Areas that need a new distributor |
| Scenarios | All options side by side |
| Assumptions | Every planning number used |
| Data checks | The import report |

The same flow runs without the dashboard:

```bash
python -m rtm check my_data.xlsx                     # data check only
python -m rtm plan my_data.xlsx --out plan.xlsx      # check, plan and write the action plan
python -m rtm plan my_data.xlsx --scenario replan --assumptions rtm_assumptions.json
python -m rtm demo-data demo_input.xlsx              # the beverage demo as a filled example
python -m rtm plan dealers.xlsx --industry fertilizer # fertilizer defaults and words
```

Uploaded data is processed on the machine running the planner and is not stored.

## Dashboard

| Tab | For | Shows |
|-----|-----|-------|
| Overview | Head of Sales | Headline KPIs, coverage by area, what needs a decision |
| Coverage gaps | Regional manager | Map of uncovered customers, areas ranked by sales per rep-minute, white space |
| Distributor scorecard | Regional manager | Last-quarter scorecard with flags and actions, monthly trends against limits |
| Reps and routes (e.g. *Order bookers and beats*) | Area manager | Reps needed per distributor, one rep's day today vs redrawn on a map |
| Scenarios | Head of Distribution | Today vs three options on the same measures; new-distributor viability |
| Impact | Finance | Rupee effect measured on the data (plus the brief's worked example for FMCG) |
| Action plan | Area manager | Build and download the action plan workbook, with a preview of the journey plan |
| Data check | Everyone | The import report and the cleaned tables, downloadable as CSV |

Every main assumption (strike rate, call cap, visit frequency per class, rep pay, petrol, win share) can be changed in
the sidebar; the rest through a saved assumptions file.

## How it works

| Step | Method |
|------|--------|
| Coverage priority | Expected sales of an uncovered customer divided by the rep minutes it adds (service time, ride from its nearest neighbour, share of the ride out) |
| Scorecard | SQL views (DuckDB) over monthly primary, secondary and stock data; thresholds in `rtm/config.py` |
| Visit plan | Balanced k-means: one patch per rep, three zones per patch, each zone worked on a paired day (Mon/Thu, Tue/Fri, Wed/Sat). Customers visited fortnightly or every four weeks get a week slot, spread so every week carries the same load |
| Routing | OR-Tools open path from the warehouse through every stop of the day |
| Sizing | Smallest team for which 95% of days fit the working day and the call cap |
| Distributor ROI | Annual profit (margin + incentive + rep subsidy - costs) over stock and cash tied up |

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

44 tests cover every functional requirement. They include checks that the scorecard catches each planted
distributor problem in both demos, visit cycles from twice a week to every four weeks, a deliberately messy upload that must be repaired and reported, the action plan workbook, the
command line, and a smoke test of the whole dashboard. CI runs lint and tests on Python 3.11 to 3.13.

## Limits

- Synthetic data only. Potential scores and costs are assumptions a company would replace with its own sales history.
- Distances are straight-line distances times a road factor, not a road network.
- One region, one company per run. No live DMS or ERP connection: data comes in as a file export.

## Project layout

```
rtm/            planning engine (config, schema, ingest, generate, coverage, scorecard, sizing, routing,
                economics, planner, impact, export, templates, profiles, command line)
sql/            scorecard SQL views
app/            Streamlit dashboard
tests/          pytest suite, one docstring per requirement verified
docs/           project plan, requirements, design, test plan, assumptions
```
