# GitHub SEO checklist — target 100/100

Audit 2026-12-12. Live repo before this pack: ~58/100
(no topics, no homepage, no release, no social preview, README
without badges/FAQ/keyword title).

## Copy-paste metadata (repo page -> About -> gear icon)

Description (keyword-first, under 160 chars):
```
Google Play readiness checker for Android apps: score, rejection blockers, privacy/Data Safety drafts, 12-tester closed-test plan. No API key.
```

Website:
```
https://lutfur-rahman-build.github.io/playready/
```
(Enable first: Settings -> Pages -> Deploy from branch -> main -> /docs)

Topics (20 max, all of these):
```
android google-play play-console android-development kotlin
google-play-console app-publishing closed-testing data-safety
privacy-policy aab android-studio indie-dev developer-tools
cli python agent-skills claude-code codex cursor
```

## Score rubric

| Area | Points | How |
|---|---|---|
| Repo name + description keywords | 15 | `playready` + description above |
| Topics | 15 | 20 topics above (GitHub search + topic pages) |
| README title/intro keywords | 15 | H1 + first paragraph name the search intent |
| README badges + demo output | 10 | CI/license/Python badges, real output |
| Social preview image | 10 | Settings -> Social preview -> upload docs/assets/social-preview.png (1280x640) |
| Homepage / GitHub Pages | 10 | docs/index.html with meta description + OG tags |
| Release v0.1.0 | 10 | Releases -> Draft new release -> tag v0.1.0 -> paste docs/RELEASE-v0.1.0.md |
| Community files | 10 | CONTRIBUTING, CHANGELOG, SECURITY, issue/PR templates |
| FAQ / long-tail keywords | 5 | README FAQ answers real rejection searches |
| **Total** | **100** | |

## Settings toggles
- [ ] About: description + website + topics (above)
- [ ] Settings -> Social preview: upload image
- [ ] Settings -> Pages: main branch, /docs folder
- [ ] Settings -> General: enable Discussions, disable Wiki (empty wiki hurts trust)
- [ ] Releases: publish v0.1.0
- [ ] Pin the repo on your profile

## After that: distribution (stars follow usefulness)
- r/androiddev, Indie Hackers, Show HN, X, BD/IN dev groups
- One Short: broken app -> PlayReady report -> fix -> READY
- Answer real "12 testers rejected" threads with the testplan, no spam
