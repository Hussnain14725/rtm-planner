# Contributing

## Workflow

1. Open or pick a GitHub issue. Requirement changes use the `change-request` label (see `docs/01-project-plan.md`).
2. Branch from `main`: `feature/<short-name>`, `fix/<short-name>` or `docs/<short-name>`.
3. Commit in small steps with messages in the imperative ("Add stock-days flag"). Reference the issue and requirement
   IDs where relevant.
4. Open a pull request using the template. CI must be green before merge. Squash-merge into `main`.

## Definition of done

- `ruff check .` passes.
- `pytest` passes; new behaviour has a test whose docstring names the requirement it verifies.
- `docs/04-test-plan.md` traceability matrix updated if a requirement or test changed.
- `CHANGELOG.md` updated under "Unreleased".
- New planning numbers go in `rtm/config.py` and `docs/assumptions.md`, never as constants in code.

## Local setup

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
ruff check . && pytest
```
