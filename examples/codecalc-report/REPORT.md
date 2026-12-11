# PlayReady report — /home/hatch/workspace/your_files/CodeCalc-Android

**Score: 50/100 · Verdict: NOT READY** (1 blocker, 7 warning) · rules verified 2026-12-11

## BLOCKER — Privacy policy
- Evidence: `no privacy policy file in project`
- Fix: Run `playready fixpack` for a draft from your SDKs/permissions, review it, host it at a public URL, link it in Play Console.
- Source: https://support.google.com/googleplay/android-developer/answer/9859455

## WARN — Release R8/minify
- Evidence: `disabled in release build`
- Fix: Enable minify for smaller, harder-to-copy release builds; then test the release build, not just debug.

## WARN — Release signing
- Evidence: `no signing config in build file`
- Fix: Fine if you sign in Android Studio with your upload key; Play requires a signed AAB. Never commit the keystore or passwords.

## WARN — Allow backup
- Evidence: `allowBackup=true`
- Fix: Decide deliberately: backup can expose app data; use data extraction rules to exclude sensitive files.

## WARN — Play icon 512x512
- Evidence: `no 512x512 image found in project`
- Fix: Export a 512x512 PNG (max 1 MB) for the store listing.
- Source: https://support.google.com/googleplay/android-developer/answer/9859152

## WARN — Feature graphic 1024x500
- Evidence: `no 1024x500 image found in project`
- Fix: Required for the store listing; make one before upload.
- Source: https://support.google.com/googleplay/android-developer/answer/9859152

## WARN — Screenshots
- Evidence: `none found in project`
- Fix: Add phone screenshots (min 2, 4+ recommended) to a screenshots/ folder or fastlane metadata.

## WARN — Store listing copy
- Evidence: `no listing text found in project`
- Fix: Run `playready fixpack` for a length-checked skeleton, or add fastlane/metadata. Limits: title 30, short 80, full 4000 chars.
- Source: https://support.google.com/googleplay/android-developer/answer/9859152

## SKIP — Closed-test testers
- Evidence: `tester count/engagement lives in Play Console, not in files`
- Fix: New personal accounts: 12+ testers, 14 continuous days. Recruit 16-18 as buffer. Run `playready testplan`.
- Source: https://support.google.com/googleplay/android-developer/answer/14151465

## PASS — Gradle wrapper
- Evidence: `gradlew + wrapper properties present`

## PASS — Application ID
- Evidence: `com.genzapps.codecalc`

## PASS — Target SDK
- Evidence: `36 (Play floor: 36)`
- Source: https://developer.android.com/google/play/requirements/target-sdk

## PASS — Compile SDK
- Evidence: `36`

## PASS — Min SDK
- Evidence: `26`

## PASS — Version
- Evidence: `versionCode 1, versionName 1.0`

## PASS — Permissions
- Evidence: `1 declared, none sensitive`
- Source: https://support.google.com/googleplay/android-developer/answer/16558241

## PASS — Launcher icons
- Evidence: `11 icon files present`
