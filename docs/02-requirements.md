# Software requirements specification

| | |
|---|---|
| Document | RTM-SRS |
| Version | 1.0, 20 December 2026 |
| Status | Baselined for release 0.1.0 |
| Structure | Follows the content of ISO/IEC/IEEE 29148:2018 (stakeholder and system requirements), trimmed for a single-developer project |

## 1. Purpose and scope

The route-to-market planner helps sales and distribution managers of a fast-moving consumer goods (FMCG) company decide
where to extend outlet coverage, which distributors to grow, fix or replace, and how many order bookers and beats a
territory needs. It runs on synthetic data for one city and is a demonstration of method, not a production system.

Out of scope for 0.1.0: live DMS or ERP integration, user accounts, multi-city data, real road networks.

## 2. Stakeholders and their needs

| ID | Stakeholder | Need |
|----|-------------|------|
| SN-01 | Head of Sales / Regional Sales Manager | Know where to expand coverage next and what it is worth |
| SN-02 | Regional Sales Manager | Know which distributors to grow, fix or replace, and why |
| SN-03 | Area / Territory Sales Manager | Know how many order bookers and beats a territory needs |
| SN-04 | Head of Distribution | Test a new distributor or redrawn territory before committing |
| SN-05 | Finance / commercial reviewer | See the rupee effect and every assumption behind it |

## 3. Functional requirements

| ID | Requirement | Need | Priority |
|----|-------------|------|----------|
| FR-01 | The system shall generate a reproducible synthetic city (outlets, distributors, 12 months of sales and stock) from a seed. | all | Must |
| FR-02 | The system shall compute numeric distribution (covered / universe) by area and by distributor. | SN-01 | Must |
| FR-03 | The system shall rank uncovered outlets and areas by expected sales per added booker-minute and flag areas too far from every warehouse as needing a new distributor. | SN-01 | Must |
| FR-04 | The system shall compute a distributor scorecard: numeric distribution, fill rate, primary-over-secondary gap, stock days, cost per case and distributor ROI for the last quarter, with change from the previous quarter. | SN-02 | Must |
| FR-05 | The system shall flag distributors against configurable thresholds, give the reason for each flag and suggest an action (grow, fix, replace or split, watch). | SN-02 | Must |
| FR-06 | The system shall size the order bookers a distributor needs as the smallest count whose routed beats fit the working day and the daily call cap for 95% of beat days. | SN-03 | Must |
| FR-07 | The system shall build beats per booker and day with class A outlets visited twice a week on paired days, class B weekly and class C fortnightly, and route each beat from the warehouse. | SN-03 | Must |
| FR-08 | The system shall measure today's plan (calls, km, minutes per beat day) for comparison. | SN-03 | Must |
| FR-09 | The system shall provide a scenario that redraws beats for today's outlets and right-sizes bookers. | SN-03, SN-04 | Must |
| FR-10 | The system shall provide a scenario that keeps today's bookers and adds the best uncovered outlets that still fit. | SN-01, SN-04 | Must |
| FR-11 | The system shall provide a scenario that appoints a distributor for a chosen area and reports its bookers, sales, profit and ROI. | SN-04 | Must |
| FR-12 | The system shall show scenarios side by side on the same measures. | SN-04 | Must |
| FR-13 | The system shall show the rupee impact both as measured on the synthetic city and as the brief's worked example with editable inputs. | SN-05 | Should |
| FR-14 | The system shall provide a dashboard where the main assumptions can be changed and all outputs update. | all | Must |
| FR-15 | The system shall let the user download the data tables as CSV. | SN-05 | Could |

## 4. Non-functional requirements

| ID | Requirement | Quality characteristic (ISO/IEC 25010) |
|----|-------------|-----------------------------------------|
| NFR-01 | On a 4-core laptop, the first dashboard load shall finish within 2 minutes and a beat redraw scenario within 30 seconds. | Performance efficiency |
| NFR-02 | The same seed and assumptions shall give the same outputs. | Reliability |
| NFR-03 | Every assumption shall live in one configuration module, with its basis in the assumptions register, and the UI shall state that data is synthetic. | Usability (transparency) |
| NFR-04 | Code shall pass the linter with no errors, and each functional requirement shall have at least one automated test. | Maintainability |
| NFR-05 | The system shall run on Windows, macOS and Linux with Python 3.11 or later. | Portability |
| NFR-06 | The UI shall be plain and professional: one accent colour, no gradients or decoration, status always shown in words and not by colour alone. | Usability |
| NFR-07 | The system shall use no real company data and no real company names for distributors. | Security / compliance |

## 5. Constraints and assumptions

- Data is synthetic (see `docs/assumptions.md`). Distances are straight-line distances times a road factor, not a road
  network.
- Planning numbers are assumptions until replaced with a company's own figures.

## 6. Verification

Each requirement is verified by the tests listed in the traceability matrix in `docs/04-test-plan.md`.
