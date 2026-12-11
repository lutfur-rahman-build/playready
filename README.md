# PlayReady — Google Play Readiness Checker for Android Apps

[![CI](https://github.com/lutfur-rahman-build/playready/actions/workflows/ci.yml/badge.svg)](https://github.com/lutfur-rahman-build/playready/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![No API key](https://img.shields.io/badge/API%20key-none-brightgreen.svg)](#honesty-rules)

![PlayReady — Is your Android app ready for Google Play?](docs/assets/social-preview.png)

**PlayReady is a free, open-source Google Play pre-submission checker
for Android developers.** Before you upload your AAB to Play Console,
PlayReady scans your Android project (or `.aab`/`.apk`) locally and
tells you exactly what will get your app rejected: target SDK below
the Play floor, sensitive permissions without declarations, missing
privacy policy, Data Safety mismatches, wrong store-listing asset
sizes, unsigned or 16 KB-misaligned native libraries — scored, in
order, with the fix for each blocker.

It also generates a **privacy policy + Data Safety draft** from your
actual SDKs/permissions and a **12-tester, 14-day closed-test plan**
for new personal developer accounts.

No API. No API key. No upload. Zero dependencies (Python 3.10+).
Your project never leaves your machine.

```bash
git clone https://github.com/lutfur-rahman-build/playready.git
cd playready
python3 playready.py check ./my-android-app
python3 playready.py fixpack ./my-android-app   # privacy/Data Safety drafts
python3 playready.py testplan                   # 14-day closed-test plan
python3 playready.py demo                       # see it catch a broken app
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
git clone https://github.com/lutfur-rahman-build/playready.git && cd playready
python3 playready.py demo
python3 tests/test_playready.py
```


## FAQ — common Google Play rejection questions

**Why was my app rejected / why can't I upload my AAB?**
Common causes PlayReady checks locally: targetSdk below the current
Play floor (API 36), placeholder `com.example` application ID,
debuggable release build, missing Gradle wrapper, unsigned bundle,
and native libraries without 16 KB page-size alignment.

**How do I pass the 12-tester, 14-day closed test?**
New personal accounts need 12+ testers opted in for 14 continuous
days, real engagement, and a feedback→update trail. Recruit 16–18
testers as buffer. `playready testplan` generates the tracker, daily
tester tasks, feedback log, and production-access answer builder.

**What should my Data Safety form say if I use AdMob / Firebase?**
It must match the SDKs and permissions actually in your app.
`playready fixpack` detects common SDKs (AdMob, Firebase Analytics,
Crashlytics, Play Billing, …) and drafts Data Safety answers plus a
privacy policy for you to review.

**Does PlayReady need an API key or my Play Console login?**
No. It reads local files only, works offline, and never asks for
keystores, passwords, or tokens.

**Can my AI coding agent use it?**
Yes — `skills/playready/SKILL.md` follows the Agent Skills format
for Claude Code, Codex, Cursor, and similar tools.

## Roadmap

- [ ] Decode binary AAB/APK manifest values (targetSdk from bundle)
- [ ] Version-catalog (`libs.versions.toml`) SDK resolution depth
- [ ] `--check-url` for the hosted privacy policy (plain HTTP, no key)
- [ ] PyPI package (`pipx install playready`)
- [ ] More SDK fingerprints (contributions welcome — see rules/)

## License

MIT. Use it, fork it, ship your app.
