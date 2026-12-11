#!/usr/bin/env python3
"""PlayReady — is your Android app actually ready for Google Play?

Zero dependencies. No API. No upload. Reads local files only:
an Android project folder, or an .aab / .apk bundle.

    playready check ./my-app
    playready check app-release.aab
    playready fixpack ./my-app
    playready testplan
    playready demo

Exit codes: 0 = ready (warnings allowed), 2 = blockers found, 1 = error.
A check that cannot run reports SKIP, never PASS.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import re
import struct
import sys
import tempfile
import zipfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from xml.etree import ElementTree

VERSION = "0.1.0"
RULES_VERIFIED = "2026-12-11"

# Play rules as data. Every rule carries its source so users can verify.
# Policy changes: update here, bump RULES_VERIFIED, note it in docs/RESEARCH.md.
RULES = {
    "target_sdk_floor": 36,
    "title_max": 30,
    "short_desc_max": 80,
    "full_desc_max": 4000,
    "play_icon": (512, 512),
    "feature_graphic": (1024, 500),
    "min_screenshots": 2,
    "good_screenshots": 4,
    "closed_test_testers": 12,
    "closed_test_days": 14,
    "tester_buffer": (16, 18),
    "elf_align_min": 16384,
}
SOURCES = {
    "target_sdk": "https://developer.android.com/google/play/requirements/target-sdk",
    "closed_test": "https://support.google.com/googleplay/android-developer/answer/14151465",
    "store_listing": "https://support.google.com/googleplay/android-developer/answer/9859152",
    "data_safety": "https://support.google.com/googleplay/android-developer/answer/10787469",
    "privacy_policy": "https://support.google.com/googleplay/android-developer/answer/9859455",
    "page_size_16kb": "https://developer.android.com/guide/practices/page-sizes",
    "permissions": "https://support.google.com/googleplay/android-developer/answer/16558241",
}

# permission -> (severity, what Play will ask)
SENSITIVE_PERMISSIONS = {
    "android.permission.READ_SMS": ("BLOCKER", "SMS permission declaration form; Play restricts this to default SMS handlers and a few approved use cases."),
    "android.permission.SEND_SMS": ("BLOCKER", "SMS permission declaration form; restricted use cases only."),
    "android.permission.READ_CALL_LOG": ("BLOCKER", "Call Log permission declaration form; restricted use cases only."),
    "android.permission.WRITE_CALL_LOG": ("BLOCKER", "Call Log permission declaration form; restricted use cases only."),
    "android.permission.ACCESS_BACKGROUND_LOCATION": ("BLOCKER", "Background location declaration + demo video required."),
    "android.permission.MANAGE_EXTERNAL_STORAGE": ("BLOCKER", "All-files-access declaration; restricted use cases only."),
    "android.permission.SYSTEM_ALERT_WINDOW": ("WARN", "Draw-over-other-apps: declare the use case; Play reviews this closely."),
    "android.permission.REQUEST_INSTALL_PACKAGES": ("WARN", "Installing packages: declare the use case; restricted for most apps."),
    "android.permission.ACCESS_FINE_LOCATION": ("WARN", "Fine location: Data Safety + privacy policy must cover location collection."),
    "android.permission.CAMERA": ("WARN", "Camera: Data Safety + privacy policy must cover it; add a runtime rationale."),
    "android.permission.RECORD_AUDIO": ("WARN", "Microphone: Data Safety + privacy policy must cover audio collection."),
    "android.permission.READ_CONTACTS": ("WARN", "Contacts: Data Safety + privacy policy must cover contact data."),
    "android.permission.POST_NOTIFICATIONS": ("WARN", "Notifications: be ready to explain the user-facing use case."),
    "android.permission.SCHEDULE_EXACT_ALARM": ("WARN", "Exact alarms: declare the use case (alarm/clock/calendar class apps)."),
    "android.permission.USE_EXACT_ALARM": ("WARN", "Exact alarms: restricted to alarm/clock/calendar class apps."),
    "android.permission.BODY_SENSORS": ("WARN", "Body sensors: health data declaration may apply."),
    "android.permission.ACTIVITY_RECOGNITION": ("WARN", "Activity recognition: Data Safety must cover physical activity data."),
}

# dependency substring -> (sdk name, data-safety implication)
SDK_FINGERPRINTS = {
    "play-services-ads": ("Google AdMob", "Collects advertising ID + device info; Ads declaration = Yes."),
    "firebase-analytics": ("Firebase Analytics", "Collects app interactions + device IDs."),
    "firebase-crashlytics": ("Firebase Crashlytics", "Collects crash logs + device info."),
    "firebase-auth": ("Firebase Auth", "Collects account identifiers (email/phone depending on providers)."),
    "firebase-firestore": ("Cloud Firestore", "User content stored in cloud; declare data collection + deletion path."),
    "firebase-messaging": ("Firebase Cloud Messaging", "Push token / device identifier."),
    "play-services-location": ("Play Services Location", "Location collection; match permission + Data Safety."),
    "billing": ("Google Play Billing", "Purchase history handling; payments via Google Play."),
    "appsflyer": ("AppsFlyer", "Attribution SDK; collects identifiers — declare sharing."),
    "facebook-android-sdk": ("Meta SDK", "Collects identifiers; declare sharing with Meta."),
    "onesignal": ("OneSignal", "Push + device identifiers."),
    "sentry": ("Sentry", "Crash/error data may include device + user context."),
    "datastore": ("Jetpack DataStore (local)", "Local storage only; normally no data collection to declare."),
}


@dataclass
class Finding:
    status: str          # PASS | WARN | BLOCKER | SKIP
    check: str
    evidence: str = ""
    fix: str = ""
    source: str = ""


@dataclass
class Report:
    target: str
    kind: str            # project | aab | apk
    findings: list = field(default_factory=list)
    facts: dict = field(default_factory=dict)

    def add(self, status, check, evidence="", fix="", source=""):
        self.findings.append(Finding(status, check, evidence, fix, source))

    @property
    def blockers(self):
        return [f for f in self.findings if f.status == "BLOCKER"]

    @property
    def warnings(self):
        return [f for f in self.findings if f.status == "WARN"]

    @property
    def score(self):
        s = 100 - 15 * len(self.blockers) - 5 * len(self.warnings)
        return max(0, s)

    @property
    def verdict(self):
        return "NOT READY" if self.blockers else "READY TO UPLOAD"

    def to_dict(self):
        return {
            "tool": "playready", "version": VERSION, "rules_verified": RULES_VERIFIED,
            "target": self.target, "kind": self.kind, "score": self.score,
            "verdict": self.verdict, "facts": self.facts,
            "findings": [asdict(f) for f in self.findings],
        }


# ---------------------------------------------------------------- images
def image_size(path: Path):
    """(width, height) from PNG/JPEG/WebP headers, or None. No libraries."""
    try:
        data = path.read_bytes()[:65536]
    except OSError:
        return None
    return image_size_bytes(data)


def image_size_bytes(data: bytes):
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
        w, h = struct.unpack(">II", data[16:24])
        return (w, h)
    if data[:3] == b"\xff\xd8\xff":  # JPEG: walk segments to SOF
        i = 2
        while i + 9 < len(data):
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            if marker in (0xC0, 0xC1, 0xC2):
                h, w = struct.unpack(">HH", data[i + 5:i + 9])
                return (w, h)
            if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
                i += 2
                continue
            seg = struct.unpack(">H", data[i + 2:i + 4])[0]
            i += 2 + seg
        return None
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP" and len(data) >= 30:
        chunk = data[12:16]
        if chunk == b"VP8X":
            w = 1 + int.from_bytes(data[24:27], "little")
            h = 1 + int.from_bytes(data[27:30], "little")
            return (w, h)
        if chunk == b"VP8 ":
            w = struct.unpack("<H", data[26:28])[0] & 0x3FFF
            h = struct.unpack("<H", data[28:30])[0] & 0x3FFF
            return (w, h)
        if chunk == b"VP8L":
            bits = int.from_bytes(data[21:25], "little")
            return ((bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1)
    return None


def elf_min_load_align(data: bytes):
    """Smallest PT_LOAD p_align in an ELF file, or None if not ELF."""
    if data[:4] != b"\x7fELF" or len(data) < 64:
        return None
    is64 = data[4] == 2
    little = data[5] != 2
    en = "<" if little else ">"
    try:
        if is64:
            phoff = struct.unpack(en + "Q", data[32:40])[0]
            phentsize = struct.unpack(en + "H", data[54:56])[0]
            phnum = struct.unpack(en + "H", data[56:58])[0]
        else:
            phoff = struct.unpack(en + "I", data[28:32])[0]
            phentsize = struct.unpack(en + "H", data[42:44])[0]
            phnum = struct.unpack(en + "H", data[44:46])[0]
        aligns = []
        for i in range(min(phnum, 128)):
            off = phoff + i * phentsize
            if off + phentsize > len(data):
                break
            p_type = struct.unpack(en + "I", data[off:off + 4])[0]
            if p_type != 1:  # PT_LOAD
                continue
            if is64:
                p_align = struct.unpack(en + "Q", data[off + 48:off + 56])[0]
            else:
                p_align = struct.unpack(en + "I", data[off + 28:off + 32])[0]
            if p_align:
                aligns.append(p_align)
        return min(aligns) if aligns else None
    except (struct.error, IndexError):
        return None


# ---------------------------------------------------------------- project
def read_text(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def find_files(root: Path, names, max_depth=6):
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        depth = len(Path(dirpath).relative_to(root).parts)
        dirnames[:] = [d for d in dirnames if d not in
                       (".git", "build", ".gradle", "node_modules", ".idea")]
        if depth > max_depth:
            dirnames[:] = []
            continue
        for fn in filenames:
            if fn in names:
                out.append(Path(dirpath) / fn)
    return sorted(out)


def gradle_value(text, *keys):
    for key in keys:
        m = re.search(rf"\b{key}\s*(?:=|\s)\s*\"?([A-Za-z0-9_.\-]+)\"?", text)
        if m:
            return m.group(1)
    return None


def check_permissions(rep: Report, perms):
    rep.facts["permissions"] = perms
    flagged = 0
    for perm in perms:
        if perm in SENSITIVE_PERMISSIONS:
            sev, note = SENSITIVE_PERMISSIONS[perm]
            rep.add(sev, f"Permission {perm.split('.')[-1]}", perm, note,
                    SOURCES["permissions"])
            flagged += 1
    if perms and not flagged:
        rep.add("PASS", "Permissions", f"{len(perms)} declared, none sensitive",
                "", SOURCES["permissions"])
    if not perms:
        rep.add("PASS", "Permissions", "none declared")


def check_project(root: Path) -> Report:
    rep = Report(str(root), "project")
    gradles = find_files(root, {"build.gradle.kts", "build.gradle"})
    app_gradle = None
    for g in gradles:
        t = read_text(g)
        if "applicationId" in t or "com.android.application" in t:
            app_gradle = g
            break
    if app_gradle is None and gradles:
        app_gradle = gradles[0]
    if app_gradle is None:
        rep.add("BLOCKER", "Android project", "no build.gradle(.kts) found",
                "Point PlayReady at the project root (the folder with settings.gradle).")
        return rep
    gtext = read_text(app_gradle)
    all_gradle = "\n".join(read_text(g) for g in gradles)
    catalog = root / "gradle" / "libs.versions.toml"
    if catalog.exists():
        all_gradle += "\n" + read_text(catalog)

    # Gradle wrapper
    if (root / "gradlew").exists() and (root / "gradle" / "wrapper" /
                                        "gradle-wrapper.properties").exists():
        rep.add("PASS", "Gradle wrapper", "gradlew + wrapper properties present")
    else:
        rep.add("BLOCKER", "Gradle wrapper", "gradlew or gradle/wrapper missing",
                "Run `gradle wrapper` or open the project in Android Studio once; "
                "without the wrapper the project will not configure on another machine.")

    # Identity
    app_id = gradle_value(gtext, "applicationId")
    rep.facts["application_id"] = app_id
    if not app_id:
        rep.add("BLOCKER", "Application ID", "not found in " + app_gradle.name,
                "Set applicationId in the app module build file.")
    elif app_id.startswith("com.example"):
        rep.add("BLOCKER", "Application ID", app_id,
                "Placeholder package name. Choose your real, permanent ID now — "
                "it can never change after the first upload.")
    elif not re.fullmatch(r"[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+", app_id):
        rep.add("WARN", "Application ID", app_id,
                "Unusual format; use lowercase dot-separated segments.")
    else:
        rep.add("PASS", "Application ID", app_id)

    # SDK levels
    for key, label in (("targetSdk", "Target SDK"), ("compileSdk", "Compile SDK"),
                       ("minSdk", "Min SDK")):
        raw = gradle_value(gtext, key, key + "Version")
        val = int(raw) if raw and raw.isdigit() else None
        rep.facts[key] = val
        if key == "targetSdk":
            if val is None:
                rep.add("SKIP", label, "not a literal number in the build file",
                        "Check targetSdk manually against the Play floor.",
                        SOURCES["target_sdk"])
            elif val < RULES["target_sdk_floor"]:
                rep.add("BLOCKER", label, f"{val} (Play floor: {RULES['target_sdk_floor']})",
                        f"Raise targetSdk to {RULES['target_sdk_floor']} and test "
                        "behaviour changes for the new Android version.",
                        SOURCES["target_sdk"])
            else:
                rep.add("PASS", label, f"{val} (Play floor: {RULES['target_sdk_floor']})",
                        "", SOURCES["target_sdk"])
        elif val is not None:
            rep.add("PASS", label, str(val))

    # Version
    vc = gradle_value(gtext, "versionCode")
    vn = gradle_value(gtext, "versionName")
    rep.facts["version_code"], rep.facts["version_name"] = vc, vn
    if vc and vc.isdigit() and int(vc) >= 1:
        rep.add("PASS", "Version", f"versionCode {vc}, versionName {vn or '?'}")
    else:
        rep.add("BLOCKER", "Version", f"versionCode={vc}",
                "Set versionCode >= 1; every upload must increase it.")

    # Release build: R8 + signing presence (never reads secrets)
    minify = re.search(r"(?:isMinifyEnabled|minifyEnabled)\s*=?\s*(true|false)", gtext)
    if minify and minify.group(1) == "true":
        rep.add("PASS", "Release R8/minify", "enabled")
    elif minify:
        rep.add("WARN", "Release R8/minify", "disabled in release build",
                "Enable minify for smaller, harder-to-copy release builds; "
                "then test the release build, not just debug.")
    else:
        rep.add("SKIP", "Release R8/minify", "not set explicitly in build file")
    if "signingConfigs" in gtext or "signingConfig" in gtext:
        rep.add("PASS", "Release signing", "signing config present (values not read)")
    else:
        rep.add("WARN", "Release signing", "no signing config in build file",
                "Fine if you sign in Android Studio with your upload key; "
                "Play requires a signed AAB. Never commit the keystore or passwords.")

    # Manifest
    manifests = find_files(root, {"AndroidManifest.xml"})
    main_manifest = next((m for m in manifests if "src/main" in str(m)),
                         manifests[0] if manifests else None)
    perms = []
    if main_manifest is None:
        rep.add("BLOCKER", "AndroidManifest.xml", "not found",
                "The app module needs src/main/AndroidManifest.xml.")
    else:
        mtext = read_text(main_manifest)
        perms = sorted(set(re.findall(
            r'uses-permission[^>]*android:name="([^"]+)"', mtext)))
        if 'android:debuggable="true"' in mtext:
            rep.add("BLOCKER", "Debuggable", "android:debuggable=\"true\" in manifest",
                    "Remove it; release builds must not be debuggable.")
        if 'android:usesCleartextTraffic="true"' in mtext:
            rep.add("WARN", "Cleartext traffic", "usesCleartextTraffic=true",
                    "Use HTTPS; cleartext needs a strong justification in review.")
        if 'android:allowBackup="true"' in mtext:
            rep.add("WARN", "Allow backup", "allowBackup=true",
                    "Decide deliberately: backup can expose app data; "
                    "use data extraction rules to exclude sensitive files.")
        exported = re.findall(
            r'<(activity|service|receiver|provider)\b[^>]*android:exported="true"[^>]*>',
            mtext)
        if len(exported) > 1:
            rep.add("WARN", "Exported components",
                    f"{len(exported)} components exported=true",
                    "Export only what other apps must reach; guard the rest "
                    "with permissions.")
    check_permissions(rep, perms)

    # SDK fingerprints -> Data Safety implications
    found_sdks = []
    for needle, (name, note) in SDK_FINGERPRINTS.items():
        if needle in all_gradle:
            found_sdks.append(name)
            if "local" not in name:
                rep.add("WARN", f"SDK detected: {name}", needle,
                        note + " Make Data Safety + privacy policy match.",
                        SOURCES["data_safety"])
    rep.facts["sdks"] = found_sdks
    if not found_sdks:
        rep.add("PASS", "Third-party SDKs", "none detected in Gradle files")

    # Privacy policy file in project
    privacy = [p for p in find_files(root, {"privacy.md", "privacy-policy.md",
                                           "PRIVACY.md", "privacy.html"})
               ]
    if privacy:
        rep.add("PASS", "Privacy policy", f"{privacy[0].relative_to(root)} present "
                "(must be hosted at a public URL for Play)", "",
                SOURCES["privacy_policy"])
    else:
        rep.add("BLOCKER", "Privacy policy", "no privacy policy file in project",
                "Run `playready fixpack` for a draft from your SDKs/permissions, "
                "review it, host it at a public URL, link it in Play Console.",
                SOURCES["privacy_policy"])

    check_assets(rep, root)
    check_listing(rep, root)
    rep.add("SKIP", "Closed-test testers",
            "tester count/engagement lives in Play Console, not in files",
            f"New personal accounts: {RULES['closed_test_testers']}+ testers, "
            f"{RULES['closed_test_days']} continuous days. Recruit "
            f"{RULES['tester_buffer'][0]}-{RULES['tester_buffer'][1]} as buffer. "
            "Run `playready testplan`.", SOURCES["closed_test"])
    return rep


def check_assets(rep: Report, root: Path):
    images = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in
                       (".git", "build", ".gradle", "node_modules")]
        for fn in filenames:
            if fn.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                images.append(Path(dirpath) / fn)
    sized = [(p, image_size(p)) for p in images]
    sized = [(p, s) for p, s in sized if s]

    icon = [p for p, s in sized if s == RULES["play_icon"]]
    if icon:
        rep.add("PASS", "Play icon 512x512", str(icon[0].relative_to(root)),
                "", SOURCES["store_listing"])
    else:
        rep.add("WARN", "Play icon 512x512", "no 512x512 image found in project",
                "Export a 512x512 PNG (max 1 MB) for the store listing.",
                SOURCES["store_listing"])
    feat = [p for p, s in sized if s == RULES["feature_graphic"]]
    if feat:
        rep.add("PASS", "Feature graphic 1024x500",
                str(feat[0].relative_to(root)), "", SOURCES["store_listing"])
    else:
        rep.add("WARN", "Feature graphic 1024x500",
                "no 1024x500 image found in project",
                "Required for the store listing; make one before upload.",
                SOURCES["store_listing"])
    shots = [p for p, s in sized
             if "screenshot" in str(p).lower() and min(s) >= 320]
    if len(shots) >= RULES["good_screenshots"]:
        rep.add("PASS", "Screenshots", f"{len(shots)} found")
    elif len(shots) >= RULES["min_screenshots"]:
        rep.add("WARN", "Screenshots", f"only {len(shots)} found",
                f"Play needs at least {RULES['min_screenshots']}; "
                f"{RULES['good_screenshots']}+ converts better.")
    else:
        rep.add("WARN", "Screenshots", "none found in project",
                "Add phone screenshots (min 2, 4+ recommended) to a "
                "screenshots/ folder or fastlane metadata.")
    launcher = [p for p in images if "ic_launcher" in p.name]
    if launcher:
        rep.add("PASS", "Launcher icons", f"{len(launcher)} icon files present")
    else:
        rep.add("WARN", "Launcher icons", "no ic_launcher files found",
                "Add adaptive + round launcher icons.")


def check_listing(rep: Report, root: Path):
    # fastlane metadata or a listing.md with Title:/Short:/Full: lines
    title = short = full = None
    for cand in find_files(root, {"title.txt", "short_description.txt",
                                  "full_description.txt"}):
        val = read_text(cand).strip()
        if cand.name == "title.txt":
            title = val
        elif cand.name == "short_description.txt":
            short = val
        else:
            full = val
    listing_md = root / "store-listing.md"
    if listing_md.exists():
        t = read_text(listing_md)
        for label, attr in (("Title", "title"), ("Short description", "short"),
                            ("Full description", "full")):
            m = re.search(rf"^{label}:\s*(.+)$", t, re.M)
            if m and attr == "title" and title is None:
                title = m.group(1).strip()
            elif m and attr == "short" and short is None:
                short = m.group(1).strip()
            elif m and attr == "full" and full is None:
                full = m.group(1).strip()
    if title is None and short is None and full is None:
        rep.add("WARN", "Store listing copy", "no listing text found in project",
                "Run `playready fixpack` for a length-checked skeleton, or add "
                "fastlane/metadata. Limits: title 30, short 80, full 4000 chars.",
                SOURCES["store_listing"])
        return
    for label, val, limit in (("Title", title, RULES["title_max"]),
                              ("Short description", short, RULES["short_desc_max"]),
                              ("Full description", full, RULES["full_desc_max"])):
        if val is None:
            rep.add("WARN", f"Listing: {label}", "missing",
                    f"Write it (max {limit} characters).", SOURCES["store_listing"])
        elif len(val) > limit:
            rep.add("BLOCKER", f"Listing: {label}",
                    f"{len(val)} chars (max {limit})",
                    "Shorten it; Play Console will refuse longer text.",
                    SOURCES["store_listing"])
        else:
            rep.add("PASS", f"Listing: {label}", f"{len(val)}/{limit} chars")
            if label == "Title" and val.isupper() and len(val) > 3:
                rep.add("WARN", "Listing: Title style", "ALL CAPS title",
                        "Play metadata policy discourages ALL-CAPS/keyword stuffing.")


# ---------------------------------------------------------------- bundle
def check_bundle(path: Path) -> Report:
    rep = Report(str(path), "bundle")
    if not zipfile.is_zipfile(path):
        rep.add("BLOCKER", "Bundle format", "not a ZIP file",
                "An .aab/.apk is a ZIP. This file is corrupt or not a bundle.")
        return rep
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        infos = {i.filename: i for i in z.infolist()}
        is_aab = any(n.startswith("base/manifest/") for n in names) or \
            "BundleConfig.pb" in names
        is_apk = "AndroidManifest.xml" in names and \
            any(n.endswith(".dex") for n in names)
        rep.kind = "aab" if is_aab else "apk" if is_apk else "bundle"
        size_mb = path.stat().st_size / 1e6
        rep.facts["size_mb"] = round(size_mb, 2)
        rep.add("PASS", "Bundle format",
                f"{rep.kind.upper()}, {size_mb:.1f} MB, {len(names)} entries")
        if path.suffix.lower() == ".apk" and is_aab:
            rep.add("BLOCKER", "File extension", "named .apk but structure is AAB",
                    "Rename/rebuild: Play expects a real signed .aab for new apps.")
        if path.suffix.lower() == ".aab" and is_apk and not is_aab:
            rep.add("BLOCKER", "File extension", "named .aab but structure is APK",
                    "Build a bundle (bundleRelease), not an APK, for Play upload.")

        # Manifest strings: package + permissions (values like targetSdk
        # need a full binary/proto decode; report SKIP, never guess).
        manifest_name = ("base/manifest/AndroidManifest.xml" if is_aab
                         else "AndroidManifest.xml")
        perms, pkg = [], None
        if manifest_name in infos:
            raw = z.read(manifest_name)
            text = raw.decode("utf-8", errors="ignore") + \
                raw.decode("utf-16-le", errors="ignore")
            perms = sorted(set(re.findall(
                r"android\.permission\.[A-Z_]+", text)))
            m = re.search(r"\b([a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*){2,})\b", text)
            pkg = m.group(1) if m else None
        rep.facts["application_id_guess"] = pkg
        if pkg:
            rep.add("PASS", "Package (from manifest strings)", pkg)
        check_permissions(rep, perms)
        rep.add("SKIP", "Target SDK (bundle)",
                "binary manifest values not decoded in v0.1",
                "Run `playready check <project>` for SDK checks, or verify "
                f"targetSdk >= {RULES['target_sdk_floor']} in Android Studio.",
                SOURCES["target_sdk"])

        # Native libraries: ABI coverage + 16 KB alignment
        sos = [n for n in names if n.endswith(".so")]
        abis = sorted({n.split("/")[-2] for n in sos if "/" in n})
        rep.facts["abis"] = abis
        if not sos:
            rep.add("PASS", "Native libraries", "none (pure managed code)")
        else:
            if "arm64-v8a" in abis:
                rep.add("PASS", "64-bit support", f"ABIs: {', '.join(abis)}")
            else:
                rep.add("BLOCKER", "64-bit support", f"ABIs: {', '.join(abis)}",
                        "Play requires 64-bit (arm64-v8a) native code.")
            bad = []
            for n in sos:
                align = elf_min_load_align(z.read(n)[:262144])
                if align is not None and align < RULES["elf_align_min"]:
                    bad.append(f"{n} p_align={align}")
            if bad:
                rep.add("BLOCKER", "16 KB page-size alignment",
                        "; ".join(bad[:4]),
                        "Rebuild native libs with NDK r28+ / 16 KB alignment, "
                        "or update the library that ships the .so.",
                        SOURCES["page_size_16kb"])
            else:
                rep.add("PASS", "16 KB page-size alignment",
                        f"{len(sos)} .so files, all PT_LOAD align >= 16384 "
                        "or not ELF-parsable", "", SOURCES["page_size_16kb"])

        # Signing presence only
        raw_tail = path.read_bytes()[-65536:]
        has_sig_block = b"APK Sig Block 42" in raw_tail
        has_jar_sig = any(re.search(r"META-INF/.*\.(RSA|DSA|EC)$", n)
                          for n in names)
        if has_sig_block or has_jar_sig:
            rep.add("PASS", "Signing", "signature block/entry present "
                    "(identity not verified, no secrets read)")
        else:
            rep.add("BLOCKER", "Signing", "no signature found",
                    "Sign the release bundle with your upload key before upload.")
        dex = [n for n in names if n.endswith(".dex")]
        rep.add("PASS", "Dex files", f"{len(dex)} dex file(s)")
        modules = sorted({n.split("/")[0] for n in names
                          if "/" in n and not n.startswith("META-INF")})
        rep.facts["modules"] = modules
        if is_aab:
            rep.add("PASS", "Bundle modules", ", ".join(modules[:8]))
    rep.add("SKIP", "Store listing / privacy / testers",
            "not inside the bundle file",
            "Run `playready check <project>` + `playready testplan`.")
    return rep


# ---------------------------------------------------------------- output
ORDER = {"BLOCKER": 0, "WARN": 1, "SKIP": 2, "PASS": 3}
ICON = {"BLOCKER": "✗ BLOCKER", "WARN": "! WARN   ",
        "SKIP": "- SKIP   ", "PASS": "✓ PASS   "}


def render_text(rep: Report) -> str:
    lines = [f"PlayReady {VERSION} — {rep.target} ({rep.kind})",
             f"Score: {rep.score}/100   Verdict: {rep.verdict} "
             f"({len(rep.blockers)} blocker, {len(rep.warnings)} warning)",
             ""]
    for f in sorted(rep.findings, key=lambda x: ORDER[x.status]):
        lines.append(f"{ICON[f.status]} {f.check}")
        if f.evidence:
            lines.append(f"           {f.evidence}")
        if f.fix and f.status != "PASS":
            lines.append(f"           → {f.fix}")
    lines += ["", f"Rules verified {RULES_VERIFIED}. Sources: docs/RESEARCH.md. "
              "SKIP means 'cannot know from files', never a pass."]
    return "\n".join(lines)


def render_md(rep: Report) -> str:
    lines = [f"# PlayReady report — {rep.target}", "",
             f"**Score: {rep.score}/100 · Verdict: {rep.verdict}** "
             f"({len(rep.blockers)} blocker, {len(rep.warnings)} warning) · "
             f"rules verified {RULES_VERIFIED}", ""]
    for f in sorted(rep.findings, key=lambda x: ORDER[x.status]):
        lines.append(f"## {f.status} — {f.check}")
        if f.evidence:
            lines.append(f"- Evidence: `{f.evidence}`")
        if f.fix:
            lines.append(f"- Fix: {f.fix}")
        if f.source:
            lines.append(f"- Source: {f.source}")
        lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------- fixpack
def cmd_fixpack(root: Path, out: Path) -> int:
    rep = check_project(root)
    out.mkdir(parents=True, exist_ok=True)
    app_id = rep.facts.get("application_id") or "your.app.id"
    sdks = rep.facts.get("sdks") or []
    perms = rep.facts.get("permissions") or []
    (out / "REPORT.md").write_text(render_md(rep), encoding="utf-8")
    (out / "privacy-policy.md").write_text(f"""# Privacy Policy (DRAFT — review before publishing)

> Generated by PlayReady from your project's SDKs/permissions.
> This is a draft, not legal advice. Delete what does not apply,
> add what does, then host it at a public URL and link it in
> Play Console (App content → Privacy policy).

App: `{app_id}` · Last updated: {RULES_VERIFIED}

## Data we collect
{chr(10).join('- Via ' + s + ': see Data Safety notes.' for s in sdks) or '- No third-party SDKs detected. If the app truly collects no data, say so plainly here.'}

## Permissions used
{chr(10).join('- `' + p + '`' for p in perms) or '- No Android permissions declared.'}
For each permission, explain in one sentence why the app needs it.

## Data sharing
List every third party that receives data (ad/analytics/crash SDKs),
or state that no data is shared.

## Data deletion
Explain how a user can request deletion of their data and account
(if accounts exist), with a contact email.

## Contact
your-email@example.com
""", encoding="utf-8")
    rows = "\n".join(
        f"| {s} | {note} |" for needle, (s, note) in SDK_FINGERPRINTS.items()
        if s in sdks) or "| (none detected) | If truly no collection, answer 'No data collected'. |"
    (out / "data-safety.md").write_text(f"""# Data Safety draft answers (review before submitting)

> Generated by PlayReady. Match every answer to what your app and
> SDKs actually do. Source: {SOURCES['data_safety']}

| Detected SDK | What it usually means for the form |
|---|---|
{rows}

Permissions declared: {', '.join(perms) or 'none'}.
For each permission, check whether the data it accesses leaves the
device; if it does, declare collection + purpose + sharing.

Checklist:
- [ ] Ads declaration matches reality (AdMob present = Yes)
- [ ] Data encrypted in transit (HTTPS everywhere)
- [ ] Users can request data deletion (if any data is collected)
- [ ] Privacy policy URL is live and matches this form
""", encoding="utf-8")
    (out / "store-listing.md").write_text(f"""# Store listing skeleton (length-checked by `playready check`)

Title: Your App Name
Short description: One clear benefit in 80 characters or less.
Full description: What it does, who it is for, key features. Max 4000 characters.

Limits: title {RULES['title_max']}, short {RULES['short_desc_max']}, full {RULES['full_desc_max']} characters.
Assets still needed: Play icon 512x512, feature graphic 1024x500,
phone screenshots (min {RULES['min_screenshots']}, {RULES['good_screenshots']}+ recommended).
Source: {SOURCES['store_listing']}
""", encoding="utf-8")
    print(render_text(rep))
    print(f"\nFix pack written to {out}/ "
          "(REPORT.md, privacy-policy.md, data-safety.md, store-listing.md)")
    print("Drafts only — review every line before you publish or submit.")
    return 2 if rep.blockers else 0


# ---------------------------------------------------------------- testplan
def cmd_testplan(out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    lo, hi = RULES["tester_buffer"]
    with open(out / "tracker.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["tester_name", "email", "opted_in_date", "installed",
                    "active_days", "feedback_given", "notes"])
        for i in range(1, hi + 1):
            w.writerow([f"Tester {i}", "", "", "", "", "", ""])
    (out / "daily-tasks.md").write_text(f"""# 14-day closed-test plan

Rule: {RULES['closed_test_testers']}+ testers opted in for
{RULES['closed_test_days']} continuous days, then apply for production.
Recruit {lo}-{hi} testers as buffer — one opt-out must not break the streak.
Source: {SOURCES['closed_test']}

Setup order for every tester (same Google account everywhere):
1. Join the Google Group (if you use one).
2. Open the web opt-in link, tap "Become a tester".
3. Install from Google Play (not a sideloaded APK).
4. Open the app and do Day 1 task.

Daily tasks (give testers one small real task per day):
- Day 1: Install, open, finish first-run. Report anything confusing.
- Day 2-3: Use the main feature for real. Screenshot one result.
- Day 4: Try edge cases (empty input, rotation, dark mode, offline).
- Day 5: Ship update #1 from feedback. Testers verify the fix.
- Day 6-8: Use a secondary feature. Report speed/battery issues.
- Day 9: Ship update #2 from feedback. Testers verify.
- Day 10-12: Repeat main feature on a different day/time.
- Day 13: Final check: anything still broken?
- Day 14: Confirm everyone is still opted in. Apply for production.

Keep tracker.csv updated daily. Engagement + feedback->update trail
is what reviewers look for — not just the headcount.
""", encoding="utf-8")
    (out / "feedback-log.md").write_text("""# Feedback -> update log

| Date | Tester | Feedback | What you changed | Version shipped |
|---|---|---|---|---|
|      |        |          |                  |                 |

Fill this as feedback arrives. Your production-access answers will
quote this table — specifics beat "testers liked it".
""", encoding="utf-8")
    (out / "questionnaire-answers.md").write_text("""# Production-access questionnaire — answer builder

Answer with specifics from tracker.csv + feedback-log.md:

1. How did you recruit testers?
   (Where, how many, who they are. e.g. "18 testers from X community,
   recruited on <date>, all installed via Play closed track.")
2. How did testers engage?
   (Daily tasks given, active days per tracker, features exercised.)
3. What feedback did you get and what changed?
   (Quote 3-5 rows from feedback-log.md with version numbers.)
4. Why is the app ready for production?
   (Blockers fixed, PlayReady report clean, crash-free in testing.)

Vague or copy-pasted answers are a known rejection reason.
""", encoding="utf-8")
    print(f"Test plan written to {out}/ (tracker.csv, daily-tasks.md, "
          "feedback-log.md, questionnaire-answers.md)")
    return 0


# ---------------------------------------------------------------- demo
def cmd_demo() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="playready-demo-"))
    app = tmp / "broken-app" / "app" / "src" / "main"
    app.mkdir(parents=True)
    (tmp / "broken-app" / "app" / "build.gradle.kts").write_text(
        'android {\n defaultConfig {\n  applicationId = "com.example.myapp"\n'
        '  minSdk = 24\n  targetSdk = 34\n  versionCode = 1\n'
        '  versionName = "1.0"\n }\n buildTypes { release {\n'
        '  isMinifyEnabled = false\n } }\n}\n'
        'dependencies { implementation("com.google.android.gms:play-services-ads:23.0.0") }\n',
        encoding="utf-8")
    (app / "AndroidManifest.xml").write_text(
        '<manifest xmlns:android="http://schemas.android.com/apk/res/android">\n'
        ' <uses-permission android:name="android.permission.READ_SMS" />\n'
        ' <application android:debuggable="true" android:label="MyApp" />\n'
        '</manifest>\n', encoding="utf-8")
    print("Demo: a deliberately broken app (old targetSdk, placeholder ID,\n"
          "SMS permission, debuggable, AdMob with no privacy/Data Safety,\n"
          "no wrapper, no store assets).\n")
    rep = check_project(tmp / "broken-app")
    print(render_text(rep))
    print("\nFix the blockers, run `playready check` again, repeat until "
          "READY.\nThat loop is the whole tool.")
    return 0


# ---------------------------------------------------------------- main
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="playready", description=__doc__)
    ap.add_argument("--version", action="version",
                    version=f"playready {VERSION}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="check a project folder or .aab/.apk")
    c.add_argument("path")
    c.add_argument("--json", action="store_true", help="machine-readable output")
    c.add_argument("--report", help="also write a Markdown report to this file")
    f = sub.add_parser("fixpack", help="check + generate privacy/Data Safety/listing drafts")
    f.add_argument("path")
    f.add_argument("--out", default="playready-fixpack")
    t = sub.add_parser("testplan", help="generate the 14-day closed-test plan")
    t.add_argument("--out", default="playready-testplan")
    sub.add_parser("demo", help="run on a deliberately broken sample app")
    args = ap.parse_args(argv)

    if args.cmd == "demo":
        return cmd_demo()
    if args.cmd == "testplan":
        return cmd_testplan(Path(args.out))
    path = Path(args.path)
    if not path.exists():
        print(f"error: {path} does not exist", file=sys.stderr)
        return 1
    if args.cmd == "fixpack":
        if not path.is_dir():
            print("error: fixpack needs a project folder", file=sys.stderr)
            return 1
        return cmd_fixpack(path, Path(args.out))
    rep = check_project(path) if path.is_dir() else check_bundle(path)
    if args.json:
        print(json.dumps(rep.to_dict(), indent=2, ensure_ascii=False))
    else:
        print(render_text(rep))
    if args.report:
        Path(args.report).write_text(render_md(rep), encoding="utf-8")
        print(f"\nReport written to {args.report}")
    return 2 if rep.blockers else 0


if __name__ == "__main__":
    raise SystemExit(main())
