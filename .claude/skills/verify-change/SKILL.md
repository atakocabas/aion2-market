---
name: verify-change
description: Verify a code change in aion2-market before reporting it done. Use after every edit to src/, tests/, cloud/ or src/aion2market/web/, and as the check step inside /goal, /loop and /schedule runs. Runs the deterministic CI checks via scripts/verify.py and, for dashboard UI changes, checks the page in the browser.
---

# Verify a change

Never report a change complete because the edit succeeded. A change is done only when every step
below that applies has passed. If a step fails: fix the cause, then rerun from step 1.

## 1. Deterministic checks (always)

```
.venv\Scripts\python scripts\verify.py
```

- Runs ruff, mypy and pytest exactly like `.github/workflows/ci.yml`; prints one line per step and
  output only for failing steps. Do not re-run the tools by hand or reason through them yourself.
- While iterating on one area use `--fast -k <keyword>` (skips mypy, filters tests); run the full
  command once before declaring done.
- Touched `cloud/`? Add `--cloud`.
- New behaviour gets a test in `tests/`. A fix for a bug gets a test that failed before the fix.

## 2. Dashboard UI (only when src/aion2market/web/* or dashboard.py changed)

1. `preview_start` with name `dashboard` (from `.claude/launch.json`, port 8770).
2. Open the page the change affects, interact with it (click, filter, open the item detail) and
   take a screenshot after the change. Check both TR and EN if visible text changed (i18n.js).
3. `read_console_messages` with `onlyErrors: true`: zero new errors or warnings.
4. Check the layout at 375px wide (`resize_window` preset mobile), then reset to `desktop`.

## 3. Report

State which steps ran and their result (for example `ruff/mypy/pytest pass, 169 tests; dashboard
checked, no console errors`). Say plainly which steps were skipped and why.
