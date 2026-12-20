# Changelog

All notable changes are recorded here. The format follows Keep a Changelog and the project uses Semantic Versioning.

## [0.1.0] - 2026-12-20

### Added
- Synthetic Lahore-style city: 9,100 outlets in 14 areas, five distributors with planted profiles, 12 months of
  primary, secondary and stock data (FR-01).
- Coverage gaps: numeric distribution by area, hotspots ranked by sales per booker-minute, white space needing a new
  distributor (FR-02, FR-03).
- Distributor scorecard in SQL (DuckDB) with flags, reasons and suggested actions (FR-04, FR-05).
- Booker sizing, beat design (A twice weekly on paired days, B weekly, C fortnightly) and OR-Tools routing (FR-06 to
  FR-08).
- Scenarios: redraw beats, same team with more outlets, new distributor in an area; side-by-side comparison (FR-09 to
  FR-12).
- Rupee impact: measured on the synthetic city and the brief's worked example (FR-13).
- Streamlit dashboard with editable assumptions and CSV download (FR-14, FR-15).
- Requirements, design, test plan, project plan, assumptions register; CI with lint and tests.
