#!/usr/bin/env python3
"""Plain-Python tests: python3 tests/test_playready.py (no pytest needed)."""
import struct
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import playready as pr

FAILED = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAILED.append(name)


def make_project(root: Path, gradle: str, manifest: str):
    (root / "app" / "src" / "main").mkdir(parents=True)
    (root / "app" / "build.gradle.kts").write_text(gradle)
    (root / "app" / "src" / "main" / "AndroidManifest.xml").write_text(manifest)
    return root


GOOD_GRADLE = """android { defaultConfig {
 applicationId = "com.acme.app"
 minSdk = 26
 targetSdk = 36
 versionCode = 3
 versionName = "1.2"
} buildTypes { release { isMinifyEnabled = true } } }
"""
GOOD_MANIFEST = ('<manifest xmlns:android="http://schemas.android.com/apk/res/android">'
                 '<application android:label="App" /></manifest>')


def png(w, h):
    return (b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" +
            struct.pack(">II", w, h) + b"\x08\x06\x00\x00\x00" + b"\x00" * 16)


def elf(align):
    # minimal 64-bit ELF with one PT_LOAD program header
    e = bytearray(64 + 56)
    e[:4] = b"\x7fELF"; e[4] = 2; e[5] = 1
    struct.pack_into("<Q", e, 32, 64)      # phoff
    struct.pack_into("<H", e, 54, 56)      # phentsize
    struct.pack_into("<H", e, 56, 1)       # phnum
    struct.pack_into("<I", e, 64, 1)       # PT_LOAD
    struct.pack_into("<Q", e, 64 + 48, align)
    return bytes(e)


with tempfile.TemporaryDirectory() as td:
    td = Path(td)
    # broken project -> blockers
    bad = make_project(td / "bad",
                       GOOD_GRADLE.replace("com.acme.app", "com.example.x")
                                  .replace("targetSdk = 36", "targetSdk = 33"),
                       GOOD_MANIFEST.replace(
                           "<application",
                           '<uses-permission android:name="android.permission.READ_SMS" />'
                           '<application android:debuggable="true"'))
    rep = pr.check_project(bad)
    checks = {f.check: f.status for f in rep.findings}
    check("broken: placeholder ID is BLOCKER", checks.get("Application ID") == "BLOCKER")
    check("broken: old targetSdk is BLOCKER", checks.get("Target SDK") == "BLOCKER")
    check("broken: READ_SMS is BLOCKER", checks.get("Permission READ_SMS") == "BLOCKER")
    check("broken: verdict NOT READY", rep.verdict == "NOT READY" and rep.score < 100)

    # good project -> no blockers from core checks
    good = make_project(td / "good", GOOD_GRADLE, GOOD_MANIFEST)
    (good / "gradlew").write_text("#!/bin/sh\n")
    (good / "gradle" / "wrapper").mkdir(parents=True)
    (good / "gradle" / "wrapper" / "gradle-wrapper.properties").write_text("x")
    (good / "privacy.md").write_text("# Privacy\nNo data collected.\n")
    (good / "play-icon.png").write_bytes(png(512, 512))
    (good / "feature.png").write_bytes(png(1024, 500))
    shots = good / "screenshots"; shots.mkdir()
    for i in range(4):
        (shots / f"s{i}.png").write_bytes(png(1080, 1920))
    (good / "store-listing.md").write_text(
        "Title: Acme App\nShort description: Does one thing well.\n"
        "Full description: A longer description of the app.\n")
    rep = pr.check_project(good)
    check("good: no blockers", rep.blockers == [])
    check("good: verdict READY", rep.verdict == "READY TO UPLOAD")
    check("good: icon measured from header",
          any(f.check.startswith("Play icon") and f.status == "PASS"
              for f in rep.findings))

    # listing too long -> blocker
    (good / "store-listing.md").write_text("Title: " + "X" * 40 + "\n")
    rep = pr.check_project(good)
    check("listing: long title is BLOCKER",
          any(f.check == "Listing: Title" and f.status == "BLOCKER"
              for f in rep.findings))

    # bundle: fake AAB with a badly aligned .so, no signature
    aab = td / "app.aab"
    with zipfile.ZipFile(aab, "w") as z:
        z.writestr("BundleConfig.pb", b"\x00")
        z.writestr("base/manifest/AndroidManifest.xml",
                   "com.acme.app android.permission.INTERNET".encode("utf-16-le"))
        z.writestr("base/dex/classes.dex", b"dex\n")
        z.writestr("base/lib/arm64-v8a/libx.so", elf(4096))
    rep = pr.check_bundle(aab)
    checks = {f.check: f.status for f in rep.findings}
    check("aab: detected as aab", rep.kind == "aab")
    check("aab: 16KB alignment BLOCKER",
          checks.get("16 KB page-size alignment") == "BLOCKER")
    check("aab: unsigned is BLOCKER", checks.get("Signing") == "BLOCKER")
    check("aab: targetSdk is SKIP not PASS",
          checks.get("Target SDK (bundle)") == "SKIP")

    # aligned .so passes alignment
    check("elf align parse", pr.elf_min_load_align(elf(16384)) == 16384)
    check("png size parse", pr.image_size_bytes(png(512, 512)) == (512, 512))

print()
if FAILED:
    print(f"{len(FAILED)} FAILED: {FAILED}")
    raise SystemExit(1)
print("All tests passed.")
