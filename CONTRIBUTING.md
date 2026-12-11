# Contributing to PlayReady

Thanks for helping Android developers ship without rejection walls.

## Good first contributions
- **New Play rule** — add it to `rules/play_rules.json` + the check in
  `playready.py`, with a Google source link and verified date.
- **New SDK fingerprint** — add the dependency substring and its Data
  Safety implication to `rules/sdk_fingerprints.json`.
- **Bug report** — include the command, your project shape (no
  secrets!), and the report output.

## Rules
- Zero dependencies. Python 3.10+ standard library only.
- A check that cannot run reports SKIP, never PASS.
- Every Play rule needs a source link + verified date.
- Never read keystores, passwords, or tokens.
- Run `python3 tests/test_playready.py` before opening a PR.
