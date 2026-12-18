# SPDX-License-Identifier: BSD-3-Clause
"""Python 00: load the camera, snap one frame, print what came back.

    pixi run example py-00                 # mock SDK, no camera
    pixi run example py-00 --mm "<Micro-Manager folder>"
"""
# --8<-- [start:example]
import sys

from pymmcore_plus import CMMCorePlus, find_micromanager

mm_dir = sys.argv[1] if len(sys.argv) > 1 else find_micromanager()
core = CMMCorePlus(mm_path=mm_dir)  # finds mmgr_dal_ZWOASI in mm_dir
core.loadDevice("Camera", "ZWOASI", "ZWOASI-Camera")
core.initializeDevice("Camera")
core.setCameraDevice("Camera")

img = core.snap()
print(core.getProperty("Camera", "CameraName"))
print("image:", img.shape, img.dtype, f"mean {img.mean():.1f}")
core.unloadAllDevices()
# --8<-- [end:example]
