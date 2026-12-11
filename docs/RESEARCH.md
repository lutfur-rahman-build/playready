# Research — where every rule comes from

Rules verified: **2026-12-11**. Play policy changes; if a rule here
disagrees with the linked Google page, Google wins — open an issue.

| Rule | Value used | Source |
|---|---|---|
| Target API floor | API 36 for phone/tablet apps (from 2026-08-31) | https://developer.android.com/google/play/requirements/target-sdk |
| Closed test (new personal accounts) | 12+ testers opted in, 14 continuous days, then apply for production | https://support.google.com/googleplay/android-developer/answer/14151465 |
| Tester buffer advice | Recruit 16–18 so one opt-out does not break the streak; engagement + feedback→update trail matter, not just headcount | Community reports + rejection letters, 2026; consistent with Google's stated reasons (fewer than 12 testers, insufficient engagement) |
| Store listing limits | Title 30, short description 80, full description 4000 chars; Play icon 512×512; feature graphic 1024×500 | https://support.google.com/googleplay/android-developer/answer/9859152 |
| Data Safety | Declare collection/sharing per SDK + permission reality | https://support.google.com/googleplay/android-developer/answer/10787469 |
| Privacy policy | Required, hosted at a public URL, must match Data Safety | https://support.google.com/googleplay/android-developer/answer/9859455 |
| 16 KB page size | Native `.so` PT_LOAD alignment ≥ 16384 | https://developer.android.com/guide/practices/page-sizes |
| Sensitive permissions | SMS/call-log/background-location/all-files-access need declaration forms and restricted use cases | https://support.google.com/googleplay/android-developer/answer/16558241 |

## Why this repo exists (gap analysis, Dec 2026)

- GitHub trending in 2026 is dominated by AI-agent skills and creator
  generators; generic AI-shorts generators and SKILL.md validators are
  crowded (multiple shipped Oct–Dec 2026).
- Existing Play-publishing help is mostly checklist-style `SKILL.md`
  files an agent eyeballs. PlayReady is the deterministic counterpart:
  a local scanner that reads the actual project/bundle, scores it,
  and generates the missing artifacts.
- First real test case: CodeCalc (`com.genzapps.codecalc`), whose
  pre-launch audit (wrapper, API 36, icons, privacy/Data Safety,
  12-tester test) is exactly the pain this tool automates.
  See `examples/codecalc-report/REPORT.md`.
