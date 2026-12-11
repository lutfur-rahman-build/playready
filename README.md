# PlayReady

**Your app works. Is it publishable?**

PlayReady checks your Android project (or `.aab`/`.apk`) against Google
Play's rules *before* you upload — and tells you exactly what will get
you rejected, in order, with the fix for each one.

No API. No API key. No upload. No dependencies. Your project never
leaves your machine.

```bash
python3 playready.py check ./my-android-app
```

```
PlayReady 0.1.0 — ./my-android-app (project)
Score: 50/100   Verdict: NOT READY (1 blocker, 7 warning)

✗ BLOCKER Privacy policy
           no privacy policy file in project
           → Run `playready fixpack` for a draft from your SDKs/permissions...
! WARN    Play icon 512x512
           no 512x512 image found in project
✓ PASS    Target SDK
           36 (Play floor: 36)
- SKIP    Closed-test testers
           tester count/engagement lives in Play Console, not in files
```

Fix the blockers, run it again, repeat until **READY TO UPLOAD**.
That loop is the whole tool.

## Why

Building an app is easy now — AI will even write it for you. Publishing
is where solo developers lose weeks:

- target API floor moved (API 36) and old projects won't upload
- new personal accounts need **12+ testers for 14 continuous days**,
  and applications get rejected for low engagement or no
  feedback→update trail
- privacy policy / Data Safety answers that don't match the SDKs and
  permissions actually in the app
- wrong icon / feature-graphic / screenshot sizes, missing Gradle
  wrapper, placeholder `com.example` package names, debuggable
  release builds, 16 KB page-size failures in native libraries

PlayReady was built from a real app's real pre-launch audit
(see `examples/codecalc-report/`), not a toy example.

## Commands

| Command | What it does |
|---|---|
| `playready check <project>` | Scan Gradle, manifest, assets, listing copy. Score + PASS/WARN/BLOCKER/SKIP report. |
| `playready check <app.aab\|app.apk>` | Bundle checks: format, permissions, ABI/64-bit, 16 KB `.so` alignment, signing presence, size. |
| `playready fixpack <project>` | Check + generate `privacy-policy.md`, `data-safety.md`, `store-listing.md` drafts from your actual SDKs/permissions. |
| `playready testplan` | 14-day closed-test tracker, daily tester tasks, feedback log, production-access answer builder. |
| `playready demo` | Run on a deliberately broken sample app. |

Useful flags: `--json` (for agents/CI), `--report REPORT.md`.
Exit codes: `0` ready, `2` blockers found, `1` error — drop it into CI
as a pre-upload gate.

## Use it from your AI agent

`skills/playready/SKILL.md` follows the Agent Skills format. Install
the skill and tell Claude Code / Codex / Cursor: *"Check my app with
PlayReady and fix the blockers."* The agent runs the CLI, reads the
JSON report, and applies safe fixes with your approval.

## Honesty rules

- Every rule carries a Google source link and a verified date
  (`docs/RESEARCH.md`, `rules/play_rules.json`). Policy changes;
  check the source.
- A check that cannot run reports **SKIP**, never PASS. Tester
  engagement lives in Play Console, not in your files — PlayReady
  says so instead of guessing.
- It never reads keystores, passwords, or tokens. Signing is
  presence-only.
- Generated privacy/Data Safety files are **drafts** for you to
  review, labelled as such.
- No fake testers, no engagement farming. The test plan is for real
  testers doing real tasks — which is also what passes review.

## Requirements

Python 3.10+. That's it. Clone and run:

```bash
git clone <this-repo> && cd playready
python3 playready.py demo
python3 tests/test_playready.py
```

## Roadmap

- [ ] Decode binary AAB/APK manifest values (targetSdk from bundle)
- [ ] Version-catalog (`libs.versions.toml`) SDK resolution depth
- [ ] `--check-url` for the hosted privacy policy (plain HTTP, no key)
- [ ] PyPI package (`pipx install playready`)
- [ ] More SDK fingerprints (contributions welcome — see rules/)

## License

MIT. Use it, fork it, ship your app.
