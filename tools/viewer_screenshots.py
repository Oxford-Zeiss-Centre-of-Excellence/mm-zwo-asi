#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-3-Clause
"""Render the viewer and save screenshots for the docs.

    pixi run -e gui viewer-screenshots                         # mock SDK -> docs/assets/img/viewer/viewer-*.png
    pixi run -e gui viewer-screenshots --mm <MM folder> --real # real camera -> viewer-real-*.png

Opens the window on screen for a few seconds (vispy needs a real GL
context), snaps a frame, grabs the window and each tab, then closes with
the cooler warm-up set to 0 (the cooler is never switched on here).
The "All properties" tab leaves out SerialNumber, so a camera's serial
number never ends up in a committed picture.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
OS = "win" if sys.platform.startswith("win") else "macos" if sys.platform == "darwin" else "linux"
OUT = REPO / "docs" / "assets" / "img" / "viewer"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mm", default=str(REPO / "build" / f"{OS}-mock" / "adapter"))
    ap.add_argument("--real", action="store_true", help="name the files viewer-real-*.png")
    args = ap.parse_args()
    os.environ.setdefault("ZWO_MOCK_MODEL", "asi6200mm")

    from qtpy.QtWidgets import QApplication, QTabWidget

    from zwo_viewer import ViewerWindow, load_camera

    app = QApplication.instance() or QApplication(sys.argv[:1])
    core = load_camera(args.mm)
    win = ViewerWindow(core, properties_pattern=r"^(?!SerialNumber$)")  # no serial number in pictures
    win.resize(1400, 860)
    win.show()
    prefix = "viewer-real" if args.real else "viewer"
    OUT.mkdir(parents=True, exist_ok=True)

    def wait(ms: int) -> None:
        from qtpy.QtCore import QEventLoop, QTimer

        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    core.setExposure(10)
    core.snap()
    wait(1500)
    tabs = win.findChild(QTabWidget)
    saved = []
    for i, name in enumerate(["main", "roi", "properties"]):
        tabs.setCurrentIndex(i)
        wait(500)
        path = OUT / f"{prefix}-{name}.png"
        win.grab().save(str(path))
        saved.append(path)
    core.setProperty("Camera", "Cooler warm-up on close (s)", 0)
    core.unloadAllDevices()
    win._closing = True  # devices already unloaded; skip the close worker
    win.close()
    for p in saved:
        print(f"saved {p.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
