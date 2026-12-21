#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026, the zwo-asi-microscopy contributors
"""Copy the built adapter and the ZWO runtime into a Micro-Manager folder.

    pixi run build-release                         # once: real-SDK build
    pixi run -e hw install-adapter                 # into the folder `mmcore find` reports
    pixi run -e hw install-adapter --mm "C:\\Program Files\\Micro-Manager-2.0"
    pixi run -e hw install-adapter --mock          # the mock-SDK build (no camera needed)

Copies everything in build/<os>-release/adapter/ (or <os>-mock): the adapter
(mmgr_dal_ZWOASI), the ASICamera2 library and build_info.json (renamed
mmgr_dal_ZWOASI.build_info.json). Close Micro-Manager first: Windows cannot
overwrite a loaded DLL.
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
OS = "win" if sys.platform.startswith("win") else "macos" if sys.platform == "darwin" else "linux"


def default_mm_dir() -> Path | None:
    env = os.environ.get("MICROMANAGER_PATH")
    if env:
        return Path(env)
    try:
        from pymmcore_plus import find_micromanager
    except ImportError:
        return None
    found = find_micromanager()
    return Path(found) if found else None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mm", type=Path, help="Micro-Manager folder (default: $MICROMANAGER_PATH, then `mmcore find`)")
    ap.add_argument("--mock", action="store_true", help="install the mock-SDK build instead of the release build")
    args = ap.parse_args(argv)

    src = REPO / "build" / f"{OS}-{'mock' if args.mock else 'release'}" / "adapter"
    if not any(src.glob("*mmgr_dal_ZWOASI*")):
        hint = "pixi run build" if args.mock else "pixi run build-release"
        print(f"no adapter in {src} - run `{hint}` first", file=sys.stderr)
        return 1
    mm = args.mm or default_mm_dir()
    if mm is None or not mm.is_dir():
        print("Micro-Manager folder not found. Pass --mm <folder>, or run "
              "`pixi run -e hw mmcore install` (Windows/macOS) first.", file=sys.stderr)
        return 1

    for f in sorted(src.iterdir()):
        if not f.is_file():
            continue
        name = "mmgr_dal_ZWOASI.build_info.json" if f.name == "build_info.json" else f.name
        try:
            shutil.copy2(f, mm / name)  # follows symlinks (libASICamera2.so -> .so.1.42)
        except PermissionError:
            print(f"cannot write {mm / name}: close Micro-Manager (or run with rights to that folder)", file=sys.stderr)
            return 1
        print(f"copied {name}")
    if args.mock:
        print("NOTE: this is the mock-SDK build; it simulates a camera and never talks to real hardware.")
    print(f"\nMicro-Manager folder: {mm}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
