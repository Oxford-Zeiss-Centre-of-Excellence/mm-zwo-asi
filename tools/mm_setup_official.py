#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026, the zwo-asi-microscopy contributors
"""Install a pinned Micro-Manager build for hardware comparisons (Windows).

    pixi run -e hw mm-setup-official            # official ZWO adapter ready to use
    pixi run -e hw mm-setup-official --with-ours  # also copy our built adapter

1. `mmcore install -r <MM_RELEASE> -d <dest>` (pinned nightly, device
   interface 75), unless that build is already there.
2. Copy the pinned ZWO runtime from third_party/zwo_sdk/win-64/ into it:
   ASICamera2.dll (and EFW_filter.dll, which the official ZWO adapter
   mmgr_dal_ZWO.dll needs; our adapter does not).
3. --with-ours: copy build/win-release/adapter/mmgr_dal_ZWOASI.dll too.

Prints the Micro-Manager folder at the end (use it as --adapter-dir).
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
MM_RELEASE = "20261216"  # bump together with pymmcore (docs/dev/versioning.md)
DEFAULT_DEST = REPO / ".cache" / "micro-manager"
SDK = REPO / "third_party" / "zwo_sdk" / "win-64"


def find_install(dest: Path) -> Path | None:
    hits = sorted(p for p in dest.glob(f"Micro-Manager*{MM_RELEASE}*") if p.is_dir())
    return hits[-1] if hits else None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dest", type=Path, default=DEFAULT_DEST)
    ap.add_argument("--with-ours", action="store_true", help="also copy our release-built adapter")
    args = ap.parse_args(argv)
    if not sys.platform.startswith("win"):
        print("The official ZWO Micro-Manager adapter is Windows-only; nothing to do.")
        return 0
    dest = args.dest.resolve()
    mm = find_install(dest)
    if mm is None:
        dest.mkdir(parents=True, exist_ok=True)
        cmd = ["mmcore", "install", "-r", MM_RELEASE, "-d", str(dest), "--plain-output"]
        print("$ " + " ".join(cmd), flush=True)
        if subprocess.run(cmd).returncode != 0:
            return 1
        mm = find_install(dest)
        if mm is None:
            print(f"mmcore install finished but no Micro-Manager*{MM_RELEASE}* folder in {dest}", file=sys.stderr)
            return 1
    copies = [SDK / "ASICamera2.dll", SDK / "efw" / "EFW_filter.dll"]
    if args.with_ours:
        copies.append(REPO / "build" / "win-release" / "adapter" / "mmgr_dal_ZWOASI.dll")
    for src in copies:
        if not src.is_file():
            hint = "pixi run build-release" if "build" in src.parts else "pixi run fetch-sdk-efw"
            print(f"missing {src} - run `{hint}` first", file=sys.stderr)
            return 1
        shutil.copy2(src, mm / src.name)
        print(f"copied {src.name}")
    print(f"\nMicro-Manager folder: {mm}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
