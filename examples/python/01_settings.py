# SPDX-License-Identifier: BSD-3-Clause
"""Python 01: exposure, a gain/offset preset, binning then ROI.

    pixi run example py-01                 # mock SDK, no camera
    pixi run example py-01 --mm "<Micro-Manager folder>"
"""
# --8<-- [start:example]
import sys

from pymmcore_plus import CMMCorePlus, find_micromanager

mm_dir = sys.argv[1] if len(sys.argv) > 1 else find_micromanager()
core = CMMCorePlus(mm_path=mm_dir)
core.loadDevice("Camera", "ZWOASI", "ZWOASI-Camera")
core.initializeDevice("Camera")
core.setCameraDevice("Camera")

# --8<-- [start:exposure]
core.setExposure(20)  # ms
print("exposure:", core.getExposure(), "ms")
# --8<-- [end:exposure]

# --8<-- [start:preset]
print("after opening: gain", core.getProperty("Camera", "Gain"), "offset", core.getProperty("Camera", "Offset"))  # 0 / 20 on the ASI6200
core.setProperty("Camera", "Gain", 100)  # HCG preset: gain 100 / offset 50
core.setProperty("Camera", "Offset", 50)
print("HCG preset:    gain", core.getProperty("Camera", "Gain"), "offset", core.getProperty("Camera", "Offset"))
# --8<-- [end:preset]

# --8<-- [start:roi]
core.setProperty("Camera", "Binning", "2")  # binning first: it resets the ROI to the full frame
print("bin 2 full frame:", core.getROI())
core.setROI(1001, 501, 2003, 1001)  # in binned pixels; the camera needs width % 8, height % 2
print("ROI requested:    (1001, 501, 2003, 1001)")
print("ROI applied:     ", core.getROI())
img = core.snap()
print("image:", img.shape)
# --8<-- [end:roi]

# --8<-- [start:hwbin]
core.clearROI()
core.setProperty("Camera", "Binning", "3")
core.setProperty("Camera", "Hardware Bin", "on")  # faster; at bin 3 the width stops at 3176
print("hardware bin 3:", core.getROI())
core.setProperty("Camera", "Hardware Bin", "off")
# --8<-- [end:hwbin]
core.unloadAllDevices()
# --8<-- [end:example]

# Before Python exits, stop Micro-Manager's event thread. Without this, Linux and
# macOS can abort at exit ("FATAL: exception not rethrown"; see Troubleshooting).
import pymmcore  # noqa: E402

pymmcore.CMMCore.registerCallback(core, None)
