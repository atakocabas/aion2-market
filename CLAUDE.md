# aion2-market: notes for Claude

Windows-only Python app (Npcap capture, local dashboard in `src/aion2market/web/`, Cloudflare worker
in `cloud/`). Venv: `.venv\Scripts\python`. User-facing text and README are Turkish.

## Verification (every change)

Use the `verify-change` skill. The short form: `.venv\Scripts\python scripts\verify.py` must print
`ALL PASSED`; dashboard changes are also checked in the browser preview `dashboard`.

## Releasing a version

1. Bump `__version__` in `src/aion2market/__init__.py` (the only place it lives), commit "Sürümü X.Y.Z yap".
2. PR to `main`, merge once CI is green, then `git tag vX.Y.Z` on `main` and push the tag
   (`release.yml` builds the exe and installer, ~2 min).
3. Once that run succeeds, always install it on the user's computer:
   `.venv\Scripts\python scripts\install_release.py` (silent per-user install, restarts the app if it was running).

## Loops

Loops repeat work until a stop condition is met. Pick the simplest one that fits; most work here is
a normal prompt plus `verify-change`.

| Loop | Use here for | How |
|---|---|---|
| Turn-based | features, fixes, exploring | a prompt; `verify-change` is the check |
| Goal-based | work with a measurable finish line | `/goal ... stop after N tries` |
| Time-based | waiting on something outside the repo (CI, PR review) | `/loop <interval> ...` locally, `/schedule` in the cloud |
| Proactive | recurring, well-defined streams | `/schedule` + `/goal` + `verify-change` |

Ready-made prompts for this project:

```
/goal make `.venv\Scripts\python scripts\verify.py` print ALL PASSED without deleting or skipping tests, stop after 5 tries
/goal add tests until every public function in src/aion2market/store.py is covered, verify with scripts\verify.py, stop after 8 tries
/loop 15m check the open PR for this branch: fix failing CI and address review comments; stop when it is merged or closed
/schedule every weekday 09:00: run scripts\verify.py on main and open an issue if anything fails
```

Code written in a loop gets checked by a second loop: run `/code-review` (fresh context) before a
PR, and when a result misses the bar, fix the skill/script/this file so later runs benefit.

### Keeping token usage down

- Deterministic work goes in scripts. `scripts/verify.py` replaces running and reading three
  tools by hand; add a script instead of re-deriving the same steps every iteration.
- Every `/goal` names a concrete exit (a command's output, a count) and a turn cap.
- Match `/loop` intervals to how fast the watched thing changes: CI takes ~5 min on
  windows-latest, so 10-15m for a PR, never 1m. Stop the loop as soon as its condition is met.
- Use `--fast -k <keyword>` while iterating; the full run only at the end.
- Smaller/faster models for routine routines (triage, CI re-checks); the most capable model only for
  design and judgment calls. Lower effort for mechanical loops.
- Pilot a large run (many files, many agents) on a small slice first.
- Check cost with `/usage`, `/goal` (no args: turns and tokens so far) and `/workflows`.
