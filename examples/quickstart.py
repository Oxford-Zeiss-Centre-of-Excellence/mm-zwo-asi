# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026, the zwo-asi-microscopy contributors
"""Quickstart: snap, a short sequence and the cooler through pymmcore-plus.

    pixi run -e test python examples/quickstart.py "C:\\Program Files\\Micro-Manager-2.0"
    pixi run -e test python examples/quickstart.py build/win-mock/adapter   # mock SDK, no camera

Without an argument it uses the Micro-Manager folder pymmcore-plus finds
(`mmcore find`). The folder must hold mmgr_dal_ZWOASI and ASICamera2.

The sections between the "--8<--" markers are included in the docs
(docs/index.md, docs/user/pymmcore-plus.md) and copied into README.md;
tests/python/test_docs_snippets.py checks the README copy.
"""
# --8<-- [start:quickstart]
# --8<-- [start:snap]
import sys

from pymmcore_plus import CMMCorePlus, find_micromanager

mm_dir = sys.argv[1] if len(sys.argv) > 1 else find_micromanager()  # holds mmgr_dal_ZWOASI
core = CMMCorePlus(mm_path=mm_dir)
core.loadDevice("Camera", "ZWOASI", "ZWOASI-Camera")
core.initializeDevice("Camera")
core.setCameraDevice("Camera")
core.setCircularBufferMemoryFootprint(4096)  # MB; a full ASI6200 frame is 122 MB
core.setProperty("Camera", "PixelType", "RAW16")
core.setProperty("Camera", "Gain", 0)
core.setProperty("Camera", "Offset", 20)  # gain 0 needs offset >= 20 (10 clips)
core.setExposure(10)  # ms
core.snapImage()
img = core.getImage()
print("snap:", img.shape, img.dtype, f"mean {img.mean():.1f}")
# --8<-- [end:snap]

# A short sequence: stops by itself after 5 images
core.startSequenceAcquisition(5, 0, True)
while core.isSequenceRunning() or core.getRemainingImageCount():
    if core.getRemainingImageCount():
        frame, md = core.popNextImageAndMD()
        print("frame", md["ImageNumber"], "SDK dropped", md["ZWOASI-SDKDroppedFrames"])
    else:
        core.sleep(10)

# Cooler: switch on with a target, read the sensor temperature
core.setProperty("Camera", "Target Temperature", 5)  # deg C
core.setProperty("Camera", "Cooler Switch", "on")
print("sensor", core.getProperty("Camera", "CCDTemperature"), "C")

# Closing ramps the cooler target up for up to "Cooler warm-up on close (s)"
# (default 180 s) before switching the cooler off; 0 switches it off at once.
core.setProperty("Camera", "Cooler warm-up on close (s)", 0)
core.unloadAllDevices()
# --8<-- [end:quickstart]

# Before Python exits, stop Micro-Manager's event thread. Without this, Linux and
# macOS can abort at exit ("FATAL: exception not rethrown"; see Troubleshooting).
import pymmcore  # noqa: E402

pymmcore.CMMCore.registerCallback(core, None)
