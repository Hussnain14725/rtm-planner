# Test plan and report

| | |
|---|---|
| Document | RTM-STP |
| Version | 1.2, 23 December 2026 |
| Structure | Content of ISO/IEC/IEEE 29119-3 test plan and test completion report, combined and trimmed |

## 1. Scope

All functional and non-functional requirements in `docs/02-requirements.md` for release 0.1.0.

## 2. Approach

| Level | What | Tool |
|-------|------|------|
| Static | Lint (pyflakes, pycodestyle, bugbear, import order, pyupgrade rules) | ruff |
| Unit | Geometry, routing optimality on small cases, balanced clustering, P&L arithmetic, brief worked example | pytest |
| Integration | Baseline and scenarios on the full synthetic city; planted distributor profiles must be flagged | pytest |
| System | Dashboard runs end to end without an exception | pytest + Streamlit AppTest (marked `slow`) |
| Review | Visual check of every dashboard tab against NFR-06 | manual, screenshots |

A deliberately messy upload (renamed headers, swapped and missing coordinates, duplicate codes, blank classes and
potential, unknown distributor codes, day names, one distributor without beats, no monthly sales) checks the import.

Planted defects act as a test oracle: the generator gives each distributor a known problem, and the scorecard must find
exactly those problems (and none on the healthy distributor).

**Entry criteria:** code lints clean. **Exit criteria:** all tests pass; every FR and NFR has at least one passing test
or a recorded review.

## 3. Environment

Python 3.11 to 3.13 on Ubuntu (CI) and a 4-core Linux container (development). CI runs on every push and pull request
(`.github/workflows/ci.yml`).

## 4. Traceability matrix

| Requirement | Verified by |
|-------------|-------------|
| FR-01 | `test_generate.py::test_same_seed_same_data`, `::test_city_shape`, `::test_monthly_consistency` |
| FR-02 | `test_coverage.py::test_numeric_distribution_adds_up` |
| FR-03 | `test_coverage.py::test_cells_ranked_by_value_per_minute`, `::test_white_space_is_shahdara` |
| FR-04 | `test_scorecard.py::test_kpis_present` |
| FR-05 | `test_scorecard.py::test_planted_profiles_are_caught`, `::test_every_flag_has_a_reason_and_action` |
| FR-06 | `test_sizing.py::test_sizing_finds_smallest_feasible` |
| FR-07 | `test_sizing.py::test_visit_frequencies`, `test_industries.py::test_fertilizer_plan_and_workbook`, `::test_balanced_kmeans_balances_weight`, `test_routing.py::*` |
| FR-08 | `test_sizing.py::test_current_plan_measured` |
| FR-09 | `test_scenarios.py::test_replan_keeps_outlets_and_needs_no_more_bookers` |
| FR-10 | `test_scenarios.py::test_same_team_covers_more` |
| FR-11 | `test_scenarios.py::test_new_distributor_reports_viability`, `test_economics_impact.py::test_pnl_by_hand` |
| FR-12 | `test_scenarios.py::test_compare_table` |
| FR-13 | `test_economics_impact.py::test_brief_worked_example_matches_the_brief` |
| FR-14 | `test_app.py::test_app_runs_without_errors` |
| FR-15 | Review: Data check tab download button |
| FR-16 | `test_ingest.py::test_reads_workbook_and_csv`, `::test_template_has_every_column` |
| FR-17 | `test_ingest.py::test_clean_data_passes_without_warnings`, `::test_messy_data_is_repaired_and_reported`, `::test_blocking_errors` (4 cases) |
| FR-18 | `test_ingest.py::test_messy_data_still_plans` |
| FR-19 | `test_export.py::test_workbook_sheets_and_journey_plan` |
| FR-20 | `test_export.py::test_assumptions_round_trip` |
| FR-21 | `test_export.py::test_cli_end_to_end`, `test_industries.py::test_cli_industry` |
| FR-22 | `test_industries.py::test_profiles_are_complete`, `::test_fertilizer_plan_and_workbook`, `::test_cli_industry`, `test_app.py::test_app_fertilizer_profile` |
| FR-23 | `test_sizing.py::test_monthly_visit_cycle`, `::test_visit_policy_rejects_unsupported_frequency`, `test_industries.py::test_fertilizer_plan_and_workbook` |
| FR-24 | `test_industries.py::test_fertilizer_scorecard_catches_planted_problems`, `::test_fertilizer_white_space` |
| NFR-01 | `test_scenarios.py::test_scenario_speed`, `test_app.py::test_app_runs_without_errors` (under 120 s) |
| NFR-02 | `test_generate.py::test_same_seed_same_data` |
| NFR-03 | Review: `rtm/config.py` against `docs/assumptions.md`; synthetic-data notice on every page |
| NFR-04 | CI lint step; this matrix |
| NFR-05 | CI matrix (Python 3.11, 3.12, 3.13); fork-or-serial fallback in `planner.parallel_map` |
| NFR-06 | Review: screenshots of each tab |
| NFR-07 | `test_generate.py::test_no_real_company_names` |

## 5. Results for release 0.3.0 (23 December 2026)

| Item | Result |
|------|--------|
| Lint | Pass, 0 findings |
| Automated tests | 44 passed, 0 failed (about 65 s on 4 cores) |
| Dashboard review | All eight tabs render for both industry profiles (words, visit note and cycle week picker checked on the fertilizer demo), with the demo city and with an uploaded messy workbook (swapped and missing coordinates, duplicates, unknown codes, no monthly sales, one distributor without beats); action plan downloaded from the browser |
| Known limitations | Routing quality in fast mode is within 5% of optimal on small beats (guided local search reaches optimal); distances are not road distances |
