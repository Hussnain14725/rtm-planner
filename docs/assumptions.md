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

## Synthetic data

- Area names and rough centres are real Lahore neighbourhoods. Outlets, distributors, sales and stock are generated
  (`rtm/generate.py`, seed 7). No company data is used.
- Five distributors carry planted profiles (healthy, stock loader, under-covering, poor service, low density) and
  Shahdara has no distributor. The tests check the planner finds each of them.
- "Today's" beats are made deliberately untidy (overlapping, unbalanced) to resemble hand-drawn plans. The size of any
  before/after gain depends on that choice and must not be quoted as a real result.
