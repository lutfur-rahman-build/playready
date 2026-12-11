# PlayReady v0.1.0 — Is your Android app ready for Google Play?

First public release of PlayReady, a local zero-dependency checker
that scores your Android project or AAB/APK against Google Play
rules before you upload.

Highlights:
- Blocker-first report: target SDK floor, permissions, privacy,
  Data Safety SDK detection, store assets, listing lengths,
  16 KB alignment, signing presence
- `fixpack` drafts: privacy policy, Data Safety, store listing
- `testplan`: 12-tester / 14-day closed-test tracker + daily tasks
- Agent Skill for Claude Code / Codex / Cursor
- No API key, no upload, MIT license

Try it: `python3 playready.py demo`
