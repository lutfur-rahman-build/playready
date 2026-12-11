# Launch plan

Goal: first 100 real users, not vanity stars. Every post leads with a
real report screenshot/output, not hype.

## Before posting
- [ ] README demo output matches current version
- [ ] `python3 playready.py demo` works from a fresh clone
- [ ] Tests green in CI
- [ ] Repo topics: android, google-play, kotlin, indie-dev,
      agent-skills, claude-code, release-tools
- [ ] Social preview image: terminal report, "NOT READY (2 blockers)"

## Posts (one per day, reply to every comment)
1. r/androiddev — "I kept hitting Play rejection walls, so I built a
   local checker" + CodeCalc report. Ask: which check is missing?
2. Indie Hackers / Hacker News (Show HN) — the 12-tester pain angle.
3. X / Threads — 60s screen recording: broken app → report → fix →
   READY. Tag indie Android builders.
4. Bangladesh/India dev groups (Facebook/Discord) — Roman Bangla +
   English version; this audience feels the tester rule hardest.
5. YouTube Short (LR's channel) — "Play Store-e reject khawar agei
   jano" demo, link in description.

## Feedback loop
- Every "missing check" comment becomes a GitHub issue labelled
  `rule-request` with its Google source link.
- Ship one rule update per week for the first month; bump
  RULES_VERIFIED each time.
