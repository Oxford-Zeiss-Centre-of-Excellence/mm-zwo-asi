#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026, the zwo-asi-microscopy contributors
"""Download the pinned ZWO SDKs and unpack this platform's runtime.

Standard library only. Run through pixi:  ``pixi run fetch-sdk``

What it does
------------
1. Downloads ZWO's all-platform "ASI Camera SDK" archive (once; cached in
   ``.cache/zwo/``) and checks its SHA256 against the pin below.
2. Opens the per-OS archive inside it (also pinned by SHA256) and copies only
   the files this platform needs into ``third_party/zwo_sdk/<platform>/``:

   ========== ==============================================================
   win-64     ASICamera2.dll, ASICamera2.lib
   linux-64   libASICamera2.so.1.42 (+ libASICamera2.so link), asi.rules
   osx-arm64  libASICamera2.dylib.1.42
   ========== ==============================================================

   plus ``ZWO_SDK_LICENSE.txt`` (MIT) and ``sdk_manifest.json``.
3. With ``--with-efw`` also fetches the ZWO EFW (filter wheel) SDK. Only the
   *official* Micro-Manager ZWO adapter needs ``EFW_filter.dll``; this
   project's adapter does not use it.

ZWO's download URLs always serve the *latest* SDK, so the archive hash can
change under us. If the outer archive hash differs but the inner per-OS
archive still matches its pin, we accept it with a warning. Otherwise the
script stops: a new SDK must be reviewed and pinned on purpose
(docs/dev/build-system.md, "Bumping the ZWO SDK pin").

Where the archive comes from (first match wins)
------------------------------------------------
1. ``--from <zip>`` / ``ZWO_SDK_ZIP`` (camera SDK), ``--efw-from`` / ``ZWO_EFW_ZIP``:
   a copy you downloaded yourself (e.g. ~/Downloads/ASI_Camera_SDK.zip)
2. the cache ``.cache/zwo/`` (CI caches it, keyed on the pinned hash)
3. our mirror: the exact archive attached to a GitHub Release of this repo
   (tags ``deps-asi-sdk-1.42`` / ``deps-efw-sdk-1.8.6``); the repo is taken
   from ``ZWO_DEPS_REPO`` or, in GitHub Actions, ``GITHUB_REPOSITORY``.
   Both SDKs are MIT-licensed, so mirroring them is allowed.
4. ZWO's own download URL (a "latest" redirect - only works while ZWO
   still serves the pinned version)

Every source is checked against the pinned SHA256.

ZWO_CACHE_DIR overrides the cache folder (default: <repo>/.cache/zwo).
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import platform
import shutil
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
OUT_ROOT = REPO / "third_party" / "zwo_sdk"
VENDORED_HEADER = REPO / "third_party" / "zwo_sdk_include" / "ASICamera2.h"

# --------------------------------------------------------------------------- #
# Pins. To bump: download, review the change log, update every hash here and
# in docs/dev/build-system.md, run the tests, commit.
# --------------------------------------------------------------------------- #
CAMERA_SDK = {
    "name": "ZWO ASI Camera SDK",
    "version": "1.42",
    "url": "https://dl.zwoastro.com/software?app=DeveloperCameraSdk&platform=windows86&region=Overseas",
    "file": "ASI_Camera_SDK.zip",
    "mirror_tag": "deps-asi-sdk-1.42",
    "sha256": "2293e356266d3d65e53af220080dc38e0c0c200d8697109c8460361f3fb111e7",
    "inner": {
        "windows": {
            "member": "ASI_Camera_SDK/ASI_Windows_SDK_V1.42.zip",
            "sha256": "fabf3cd5b6cbfd66a885f874f01c778dc387b2000f8437bc29b539756a71166f",
        },
        "linux_mac": {
            "member": "ASI_Camera_SDK/ASI_linux_mac_SDK_V1.42.tar.bz2",
            "sha256": "c0ef7a81915353087a39aa2255856527d8550160c3877e4381bbe554338e50bb",
        },
    },
}

EFW_SDK = {
    "name": "ZWO EFW SDK",
    "version": "1.8.6",
    "url": "https://dl.zwoastro.com/software?app=DeveloperEfwSdk&platform=windows86&region=Overseas",
    "file": "EFW_SDK.zip",
    "mirror_tag": "deps-efw-sdk-1.8.6",
    "sha256": "770d67bdff25cb9b13d2e105f8cf9d4d8821fee132b0c402648a6d3a66debdf1",
    "inner": {
        "windows": {
            "member": "EFW_SDK_V1.8.6/EFW_Windows_SDK_V1.8.6.zip",
            "sha256": "18de84f13f12f1cef227dfbddf89ebf074bec09dd7350ad2198479290a613fef",
        },
        "linux_mac": {
            "member": "EFW_SDK_V1.8.6/EFW_Linux_macOS_SDK_V1.8.6.tar.bz2",
            "sha256": "003fec1ce20a5910f916eeb323301fce97f54e36f9849a69ddb5e42d6c830bf3",
        },
    },
}

# platform -> (inner archive, [(member path, output name)])
CAMERA_FILES = {
    "win-64": ("windows", [
        ("ASI SDK/lib/x64/ASICamera2.dll", "ASICamera2.dll"),
        ("ASI SDK/lib/x64/ASICamera2.lib", "ASICamera2.lib"),
        ("ASI SDK/license.txt", "ZWO_SDK_LICENSE.txt"),
        ("ASI SDK/include/ASICamera2.h", "ASICamera2.h"),
    ]),
    "linux-64": ("linux_mac", [
        ("ASI_linux_mac_SDK_V1.42/lib/x64/libASICamera2.so.1.42", "libASICamera2.so.1.42"),
        ("ASI_linux_mac_SDK_V1.42/lib/asi.rules", "asi.rules"),
        ("ASI_linux_mac_SDK_V1.42/license.txt", "ZWO_SDK_LICENSE.txt"),
        ("ASI_linux_mac_SDK_V1.42/include/ASICamera2.h", "ASICamera2.h"),
    ]),
    "osx-arm64": ("linux_mac", [
        ("ASI_linux_mac_SDK_V1.42/lib/mac_arm64/libASICamera2.dylib.1.42", "libASICamera2.dylib.1.42"),
        ("ASI_linux_mac_SDK_V1.42/license.txt", "ZWO_SDK_LICENSE.txt"),
        ("ASI_linux_mac_SDK_V1.42/include/ASICamera2.h", "ASICamera2.h"),
    ]),
}

EFW_FILES = {
    "win-64": ("windows", [
        ("EFW_Windows_SDK_V1.8.6/lib/x64/Release/EFW_filter.dll", "EFW_filter.dll"),
        ("EFW_Windows_SDK_V1.8.6/license.txt", "ZWO_EFW_SDK_LICENSE.txt"),
    ]),
}

# Unversioned names the linker / loader look for.
LINKS = {
    "linux-64": [("libASICamera2.so", "libASICamera2.so.1.42")],
    "osx-arm64": [("libASICamera2.dylib", "libASICamera2.dylib.1.42")],
}


def detect_platform() -> str:
    machine = platform.machine().lower()
    if sys.platform.startswith("win"):
        return "win-64"
    if sys.platform == "darwin":
        return "osx-arm64" if machine in ("arm64", "aarch64") else "osx-64"
    if sys.platform.startswith("linux"):
        return "linux-64" if machine in ("x86_64", "amd64") else f"linux-{machine}"
    return f"{sys.platform}-{machine}"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def cache_dir() -> Path:
    return Path(os.environ.get("ZWO_CACHE_DIR") or REPO / ".cache" / "zwo")


def download(url: str, target: Path) -> bool:
    print(f"  downloading {url.split('?')[0]} ...", flush=True)
    req = urllib.request.Request(url, headers={"User-Agent": "zwo-asi-microscopy-fetch-sdk"})
    tmp = target.with_suffix(".part")
    try:
        with urllib.request.urlopen(req, timeout=300) as r, tmp.open("wb") as f:
            shutil.copyfileobj(r, f, 1 << 20)
    except OSError as e:  # URLError / HTTPError are OSErrors
        print(f"  failed: {e}", file=sys.stderr)
        tmp.unlink(missing_ok=True)
        return False
    tmp.replace(target)
    return True


def obtain(sdk: dict, local: str | None) -> Path:
    """Return a local path of the outer archive (see 'Where the archive comes from')."""
    if local:
        p = Path(local).expanduser()
        if not p.is_file():
            sys.exit(f"{p} does not exist")
        return p
    target = cache_dir() / f"{sdk['version']}-{sdk['file']}"
    if target.is_file() and sha256_file(target) == sdk["sha256"]:
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    print(f"{sdk['name']} {sdk['version']}: not cached", flush=True)
    repo = os.environ.get("ZWO_DEPS_REPO") or os.environ.get("GITHUB_REPOSITORY")
    if repo:
        mirror = f"https://github.com/{repo}/releases/download/{sdk['mirror_tag']}/{sdk['file']}"
        if download(mirror, target) and sha256_file(target) == sdk["sha256"]:
            return target
        print("  mirror unavailable or different; trying ZWO's own URL", file=sys.stderr)
    if not download(sdk["url"], target):
        sys.exit(f"ERROR: could not download {sdk['name']}. Download it by hand and pass --from <zip>.")
    return target


def inner_archive(sdk: dict, outer: Path, which: str) -> bytes:
    """Verify the outer archive (lenient) and the inner one (strict); return inner bytes."""
    outer_hash = sha256_file(outer)
    if outer_hash != sdk["sha256"]:
        print(f"WARNING: {outer.name} sha256 {outer_hash} differs from the pin; "
              "ZWO may have re-published the bundle. Checking the inner archive ...", file=sys.stderr)
    pin = sdk["inner"][which]
    with zipfile.ZipFile(outer) as z:
        try:
            data = z.read(pin["member"])
        except KeyError:
            sys.exit(f"ERROR: {pin['member']} not in {outer}. ZWO published a different SDK version. "
                     "Review it and bump the pin (docs/dev/build-system.md).")
    got = sha256_bytes(data)
    if got != pin["sha256"]:
        sys.exit(f"ERROR: {pin['member']} sha256 {got} != pinned {pin['sha256']}. Refusing to use it. "
                 "Review the new SDK and bump the pin (docs/dev/build-system.md).")
    return data


def read_member(archive: bytes, which: str, member: str) -> bytes:
    if which == "windows":
        with zipfile.ZipFile(io.BytesIO(archive)) as z:
            return z.read(member)
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:bz2") as t:
        info = t.getmember(member)
        if not info.isfile():
            raise KeyError(f"{member} is not a regular file")
        f = t.extractfile(info)
        assert f is not None
        return f.read()


def install(sdk: dict, local: str | None, table: dict, plat: str, out: Path) -> dict:
    which, files = table[plat]
    archive = inner_archive(sdk, obtain(sdk, local), which)
    out.mkdir(parents=True, exist_ok=True)
    written = {}
    for member, name in files:
        data = read_member(archive, which, member)
        (out / name).write_bytes(data)
        written[name] = sha256_bytes(data)
        print(f"  {name:28s} {len(data):>10,d} bytes")
    return written


def make_links(plat: str, out: Path) -> None:
    for link, target in LINKS.get(plat, []):
        dst = out / link
        if dst.is_symlink() or dst.exists():
            dst.unlink()
        try:
            dst.symlink_to(target)
        except OSError:
            shutil.copyfile(out / target, dst)  # e.g. Windows host without symlink rights


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--platform", default=detect_platform(),
                    help="target platform (default: this machine): " + ", ".join(CAMERA_FILES))
    ap.add_argument("--with-efw", action="store_true",
                    help="also fetch EFW_filter (needed only by the official MM ZWO adapter, Windows)")
    ap.add_argument("--out", type=Path, default=None, help="output folder (default third_party/zwo_sdk/<platform>)")
    ap.add_argument("--from", dest="sdk_zip", default=os.environ.get("ZWO_SDK_ZIP") or os.environ.get("ZWO_SDK_ARCHIVE"),
                    help="local ASI_Camera_SDK.zip (env ZWO_SDK_ZIP)")
    ap.add_argument("--efw-from", dest="efw_zip", default=os.environ.get("ZWO_EFW_ZIP"),
                    help="local EFW SDK zip (env ZWO_EFW_ZIP)")
    args = ap.parse_args(argv)

    plat = args.platform
    if plat not in CAMERA_FILES:
        print(f"No ZWO SDK files for platform '{plat}'. Supported: {', '.join(CAMERA_FILES)}. "
              "Use the *-mock presets on other platforms (linux-aarch64 is planned, see docs/dev/roadmap.md).",
              file=sys.stderr)
        return 2
    out = args.out or OUT_ROOT / plat
    print(f"{CAMERA_SDK['name']} {CAMERA_SDK['version']} -> {out}")
    manifest = {
        "platform": plat,
        "camera_sdk": {"version": CAMERA_SDK["version"], "files": install(CAMERA_SDK, args.sdk_zip,
                                                                         CAMERA_FILES, plat, out)},
    }
    make_links(plat, out)

    header = out / "ASICamera2.h"
    if header.read_bytes() != VENDORED_HEADER.read_bytes():
        print(f"WARNING: the SDK's ASICamera2.h differs from {VENDORED_HEADER.relative_to(REPO)}; "
              "the build compiles against the vendored copy.", file=sys.stderr)

    if args.with_efw:
        if plat not in EFW_FILES:
            print(f"EFW SDK: not needed on {plat} (the official adapter is Windows-only).")
        else:
            efw_out = out / "efw"
            print(f"{EFW_SDK['name']} {EFW_SDK['version']} -> {efw_out}")
            manifest["efw_sdk"] = {"version": EFW_SDK["version"],
                                   "files": install(EFW_SDK, args.efw_zip, EFW_FILES, plat, efw_out)}

    (out / "sdk_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print("done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
