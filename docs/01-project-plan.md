# Project management plan

| | |
|---|---|
| Document | RTM-PMP |
| Version | 1.2, 23 December 2026 |
| Structure | Subject groups of ISO 21502:2020 (project, programme and portfolio management guidance): scope, schedule, quality, risk, change, communication |

## 1. Charter

**Goal.** A working route-to-market planner that shows how a sales organisation with a field team and distributors (FMCG,
fertilizer and similar) can decide coverage, distributor action and field headcount from data, with every number traceable to an assumption.

**Success criteria.** All Must requirements met and tested; planted distributor problems found; dashboard runs locally
from a fresh clone in one command; reviewers from FMCG and fertilizer sales can follow every figure.

**Out of scope.** Real company data, live integrations, hosted deployment.

## 2. Work breakdown and schedule

| WBS | Work package | Output | Status |
|-----|--------------|--------|--------|
| 1 | Brief and peer review | Project brief (Claude Doc) | Done |
| 2 | Requirements | `docs/02-requirements.md` | Done, v1.0 |
| 3 | Design | `docs/03-design.md` | Done, v1.0 |
| 4.1 | Synthetic data | `rtm/generate.py` | Done |
| 4.2 | Coverage module | `rtm/coverage.py` | Done |
| 4.3 | Scorecard | `sql/scorecard.sql`, `rtm/scorecard.py` | Done |
| 4.4 | Sizing and routing | `rtm/sizing.py`, `rtm/routing.py` | Done |
| 4.5 | Scenarios and impact | `rtm/planner.py`, `rtm/impact.py` | Done |
| 5 | Dashboard | `app/streamlit_app.py` | Done |
| 6 | Verification | `tests/`, `docs/04-test-plan.md`, CI | Done |
| 7 | Release 0.1.0 | Tag, changelog | Done |
| 8 | Release 0.2.0: end to end | Template, import checks, action plan export, CLI, saved assumptions | Done |
| 9 | Release 0.3.0: any sales-team industry | Industry profiles, flexible visit cycles, fertilizer demo district (change request CR-01) | Done |
| 10 | Reviewer feedback round | Answers to the brief's questions from FMCG and fertilizer sales people; assumptions replaced | Next |
| 11 | Release 0.4.0 | Changes from feedback; optional OpenStreetMap outlet layer, road distances, PostgreSQL | Planned |

## 3. Quality management

- Definition of done: code linted, tests added or updated and passing, requirement IDs cited in test docstrings,
  changelog entry, docs updated if behaviour changed.
- Every change goes through a pull request with CI green (see `CONTRIBUTING.md`).
- Versioning follows Semantic Versioning; changes are recorded in `CHANGELOG.md`.

## 4. Risk register

| ID | Risk | Likelihood | Impact | Response | Owner |
|----|------|------------|--------|----------|-------|
| R-01 | Synthetic data does not match how a real territory looks, so outputs mislead | Medium | High | Label all outputs as synthetic; assumptions register; reviewer round (WBS 9) | Developer |
| R-02 | Before/after gains are quoted as real results | Medium | High | Warning on the Impact tab and in README; test plan states it | Developer |
| R-03 | Planning assumptions differ by company and industry (visit policy, rep pay, margins) | High | Medium | All in one config; industry profiles (FR-22); editable in the sidebar and in saved files | Developer |
| R-04 | Straight-line distances understate real travel | Medium | Medium | Road factor 1.35; OSRM road network as a later option (DD-02) | Developer |
| R-05 | Slow on reviewers' Windows laptops (no fork) | Medium | Low | Serial fallback gives the same answer; results cached after first run | Developer |
| R-06 | Company names or data appear by mistake | Low | High | Test NFR-07; synthetic data only in the repository; uploaded data stays on the user's machine | Developer |
| R-07 | Real exports have poor coordinates or codes, so plans look wrong | High | High | Import checks with repair and report (FR-17); Data check tab lists what to fix | Developer |
| R-08 | Fertilizer defaults are less grounded than FMCG ones (fewer public sources) | High | Medium | Each marked as an assumption (AS-F01 to AS-F16); fertilizer reviewers in WBS 10 | Developer |

## 5. Change control

Requirement changes are raised as GitHub issues labelled `change-request`, assessed for impact on requirements, design,
tests and schedule, and accepted or rejected in the issue. Accepted changes update the SRS version and the traceability
matrix in the same pull request.

| CR | Date | Change | Impact | Decision |
|----|------|--------|--------|----------|
| CR-01 | 23 Dec 2026 | Make the planner generic for beverages, fertilizer and other companies with field sales teams, instead of one beverage company | SRS 1.2 (FR-22 to FR-24, SN-06), design DD-10 and DD-11, new tests, assumptions register fertilizer section | Accepted, release 0.3.0 |

## 6. Communication

| What | Audience | When |
|------|----------|------|
| Project brief and review questions | FMCG and fertilizer sales and distribution reviewers | Before WBS 8 |
| Release notes (`CHANGELOG.md`) | Reviewers, recruiters | Each release |
| README with screenshots | Anyone opening the repository | Each release |
