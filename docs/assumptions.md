# Assumptions register

Every planning number lives in `rtm/config.py`. This register gives each one its basis so a reviewer can replace it with
company data. **Assumption** means a placeholder chosen to be plausible, not a sourced fact. Sources were opened on
20 December 2026.

| ID | Parameter | Default | Basis |
|----|-----------|---------|-------|
| AS-01 | Visits per week, class A / B / C | 2 / 1 / 0.5 | Common FMCG practice (twice weekly for key outlets, fortnightly for small ones). Assumption. |
| AS-02 | Minutes in shop per call, A / B / C | 15 / 10 / 7 | Assumption |
| AS-03 | Working days | 6 a week, 26 a month | Punjab minimum wage notification basis ([ProPakistani](https://propakistani.pk/2025/09/10/punjab-increases-minimum-wage-to-rs-40000/)) |
| AS-04 | Working day | 480 min, of which 60 fixed (briefing, ride out) | Assumption |
| AS-05 | Maximum calls per booker per day | 30 | Urban general trade benchmark 22 to 30 ([Rework](https://resources.rework.com/libraries/fmcg-distribution-growth/fmcg-field-sales-economics)) |
| AS-06 | Motorbike speed between shops | 18 km/h | Assumption |
| AS-07 | Road distance / straight-line distance | 1.35 | Assumption, typical urban circuity factor |
| AS-08 | Booker pay | Rs 45,000 a month + fuel | Ads show Rs 40,000 to 50,000 plus fuel ([Indeed Pakistan](https://pk.indeed.com/q-order-booker-jobs.html)) |
| AS-09 | Motorbike fuel economy | 45 km per litre | Assumption |
| AS-10 | Petrol | Rs 311 a litre | 4 December 2026 rate ([Gari.pk](https://www.gari.pk/news/petrol-price-in-pakistan-today-december-4-2026-5788/)) |
| AS-11 | Strike rate | 70% | Urban benchmark 65 to 80% (Rework) |
| AS-12 | Average trade price per case | Rs 2,400 | Assumption |
| AS-13 | Distributor gross margin + company incentive | 5.5% + 2% | Assumption. Rework's 12 to 18% benchmark counts all trade spend ([Rework](https://resources.rework.com/libraries/fmcg-distribution-growth/distributor-management-roi)) |
| AS-14 | Delivery van | Rs 120,000 a month, 80 cases a day | Assumption |
| AS-15 | Warehouse running cost | Rs 250,000 a month | Assumption |
| AS-16 | Other overheads | 1% of sales | Assumption |
| AS-17 | Company share of booker pay | 50% | TSO job ads mention distributor salesman salary subsidies ([TSO ad](https://pepsicojobs.com/main/jobs/369747?lang=en-us)); the share is an assumption |
| AS-18 | Cash in transit | 5 days of sales | Assumption (most principals sell to distributors on advance, so stock and cash are the investment) |
| AS-19 | Minimum distributor ROI | 25% a year | Assumption. ICAP's FMCG guideline names distributor ROI as the basis for negotiating with distributors ([ICAP](https://www.icap.org.pk/paib/pdf/guidelines/fmcgsector.pdf)) |
| AS-20 | Scorecard flags | fill rate < 85%, primary > secondary by 20%, stock > 21 days, ND < 60%, cost per case > 1.25 x median | Practitioner thresholds (Rework); ND and cost thresholds are assumptions |
| AS-21 | Share of an uncovered outlet's potential we can win | 60% | Assumption |
| AS-22 | Distance beyond which an area needs its own distributor | 6 km from every warehouse | Assumption |
| AS-23 | Impact example gains | beats 20% shorter, 8% fewer; reach +15% | Low end of vendor reports ([Locus](https://locus.sh/blogs/beat-plan-for-fmcg/), [BeatRoute](https://beatroute.io/case-studies/perfetti-case-study-india)) |

## Industry profiles

The table above is the **Beverages and FMCG** profile (`rtm/profiles.py`, key `fmcg`). The other profiles change only
the values below; everything else is inherited. All of them are assumptions unless a source is given, and all can be
replaced in a saved assumptions file.

### Fertilizer and agri inputs (`fertilizer`)

| ID | Parameter | Default | Basis |
|----|-----------|---------|-------|
| AS-F01 | Visits per week, class A / B / C | 1 / 0.5 / 0.25 (weekly, fortnightly, every four weeks) | Dealers stock for a season and order less often than shops. Assumption |
| AS-F02 | Minutes per visit, A / B / C | 45 / 30 / 20 | Visits cover stock, credit, farmer meetings and demand for the coming sowing. Assumption |
| AS-F03 | Fixed minutes a day | 45 | Assumption |
| AS-F04 | Calls a day cap | 8 | Sales officers drive between towns. Assumption |
| AS-F05 | Travel | 35 km/h, road factor 1.3, car at 14 km/l | Rural roads between towns. Assumption |
| AS-F06 | Sales officer pay | Rs 150,000 a month, paid fully by the company | Fertilizer companies hire territory sales officers directly (job ads on company career sites, December 2026); the amount is an assumption |
| AS-F07 | Strike rate | 60% | Assumption |
| AS-F08 | Price per bag | Rs 6,000 blended | Urea Rs 4,525 (prilled) and Rs 4,749 (granular) a bag after the June 2026 rise ([ProPakistani, 2 June 2026](https://propakistani.pk/2026/06/02/fauji-fertilizer-company-raises-urea-price-by-rs-125-per-bag/)); DAP about Rs 16,000 a bag ([Express Tribune, May 2026](https://tribune.com.pk/story/2610476/dap-prices-surge-to-rs16000bag)). The blend assumes most volume is urea |
| AS-F09 | Distributor margin / incentive | 2% / 1% | Fertilizer dealer margins are thin and largely fixed per bag. Assumption |
| AS-F10 | Delivery | Rs 250,000 a month per truck, 300 bags a day | Assumption |
| AS-F11 | Warehouse and overheads | Rs 400,000 a month; 0.5% of sales | Assumption |
| AS-F12 | Cash in transit | 3 days | Assumption |
| AS-F13 | Coverage grid / win share | 0.05 degrees (about 5 km) / 50% | Dealers are spread across a district, not a city. Assumption |
| AS-F14 | New-distributor distance / outlet sanity distance | 25 km / 90 km | Assumption |
| AS-F15 | Low-coverage flag | numeric distribution below 40% | Rural dealer universes include many small shops a company does not aim to serve. Assumption |
| AS-F16 | Potential when only the class is given, A / B / C | Rs 250,000 / 80,000 / 30,000 a week | Assumption |

### Other distributor or dealer network (`generic`)

Weekly visits for A and B, fortnightly for C; 25 / 15 / 10 minutes per visit; 15 calls a day; 22 km/h; rep pay
Rs 70,000 a month; 0.01 degree grid. Every other value is the FMCG default. These are middle-of-the-road
assumptions for cement, paint, pharma, tobacco and similar networks, meant to be replaced.

## Synthetic data


- Beverage demo: area names and rough centres are real Lahore neighbourhoods. Fertilizer demo: real town names and
  rough centres around Sahiwal, Okara and Pakpattan. Customers, distributors, sales and stock are generated
  (`rtm/generate.py`, seed 7). No company data is used.
- Five distributors carry planted profiles (healthy, stock loader, under-covering, poor service, low density) and
  one area has no distributor (Shahdara in the city, Pakpattan in the district). The tests check the planner finds
  each of them in both demos.
- "Today's" beats are made deliberately untidy (overlapping, unbalanced) to resemble hand-drawn plans. The size of any
  before/after gain depends on that choice and must not be quoted as a real result.
