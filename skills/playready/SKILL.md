---
name: playready
description: Check whether an Android app is ready to publish on Google Play. Use before uploading an AAB/APK, when a Play submission was rejected, when preparing privacy policy / Data Safety / store listing, or when planning the 12-tester 14-day closed test. Runs a local zero-dependency CLI; no API key, no upload, never reads keystores or passwords.
---

# PlayReady

Run the local checker, explain blockers in plain language, and apply
safe fixes only with the user's approval.

## Commands

```bash
python3 playready.py check <project-or-aab> --json
python3 playready.py fixpack <project> --out playready-fixpack
python3 playready.py testplan --out playready-testplan
python3 playready.py demo
```

If `playready.py` is not in the workspace, clone the PlayReady repo
first. Python 3.10+ is the only requirement.

## Workflow

1. Run `check --json` on the project folder (preferred) or the bundle.
2. Report verdict first: score, blocker count, then blockers in order.
   Each finding has evidence, a fix, and a Google source link — quote
   the evidence, do not invent values.
3. `SKIP` means "cannot know from files" (e.g. tester engagement).
   Never present a SKIP as a pass. Tell the user where to verify it
   (usually Play Console).
4. Offer fixes one blocker at a time. Safe mechanical fixes (listing
   length, asset export, manifest flags) may be applied after the user
   agrees. Never edit signing configs, never ask for or read
   keystores/passwords/tokens.
5. For privacy/Data Safety blockers, run `fixpack` and present the
   drafts as drafts — the user must review them against reality
   before submitting.
6. For closed-test questions, run `testplan` and help fill the
   tracker/feedback log. Never suggest fake testers or engagement
   farming; real testers with real tasks is the method.
7. Re-run `check` after fixes and show the score change. Done means
   zero blockers, with warnings and SKIPs stated plainly.
