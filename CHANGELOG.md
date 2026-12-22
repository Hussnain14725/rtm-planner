# Changelog

All notable changes are recorded here. The format follows Keep a Changelog and the project uses Semantic Versioning.

## [0.2.0] - 2026-12-22

End to end: a company's own data in, an action plan out.

### Added
- Input data contract (`rtm/schema.py`) and template workbook with a *Read me* sheet (FR-16).
- Import from one Excel workbook or CSV files, with loose sheet and header matching (FR-16).
- Data check: errors, warnings and notes with row counts and examples; repairs for swapped coordinates, 0,0 points,
  duplicates, unknown codes, day names, blank classes or potential (FR-17).
- Planning without optional data: no monthly sales, no current beats, no booker counts (FR-18).
- Action plan workbook: summary, distributor actions, journey plan, booker days, outlets to add, white space,
  scenarios, assumptions, data checks (FR-19).
- Save and load assumptions as JSON (FR-20).
- Command line: `python -m rtm template | demo-data | check | plan` (FR-21).
- Dashboard: data source choice and upload, Data check and Action plan tabs; maps fit any city.

### Changed
- The demo city now goes through the same import checks as uploaded data.
- Scorecard SQL tolerates distributors with no history or fewer than six months.
- Demo data regenerated with the current van capacity assumption, so distributor ROI figures are lower than in 0.1.0.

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
