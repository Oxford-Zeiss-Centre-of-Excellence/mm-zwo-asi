# SPDX-License-Identifier: BSD-3-Clause
"""Python 02: a sequence of N frames, their metadata, and a dropped-frame check.

    pixi run example py-02                 # mock SDK, no camera
    pixi run example py-02 --mm "<Micro-Manager folder>"
"""
# --8<-- [start:example]
import sys
import time

from pymmcore_plus import CMMCorePlus, find_micromanager

mm_dir = sys.argv[1] if len(sys.argv) > 1 else find_micromanager()
core = CMMCorePlus(mm_path=mm_dir)
core.loadDevice("Camera", "ZWOASI", "ZWOASI-Camera")
core.initializeDevice("Camera")
core.setCameraDevice("Camera")

# --8<-- [start:sequence]
N = 20
core.setCircularBufferMemoryFootprint(4096)  # MB: 33 full frames of 122 MB
core.setExposure(10)
core.setROI(3764, 2170, 2048, 2048)  # centre 2048 x 2048: fewer rows read, ~3x the full-frame rate
core.startSequenceAcquisition(N, 0, True)  # stops by itself after N images

frames = []
while core.isSequenceRunning() or core.getRemainingImageCount():
    if core.getRemainingImageCount():
        img, md = core.popNextImageAndMD()  # pop while it runs, or the buffer fills
        frames.append(md)
    else:
        time.sleep(0.005)
# --8<-- [end:sequence]

# --8<-- [start:metadata]
for md in frames[:3]:
    print(f"frame {md['ImageNumber']} at {float(md['ZWOASI-ElapsedMs']):.0f} ms,",
          "SDK dropped so far:", md["ZWOASI-SDKDroppedFrames"],
          "| hw bin", md["ZWOASI-HardwareBin"], "| pixel type", md["ZWOASI-PixelType"])
elapsed = [float(md["ZWOASI-ElapsedMs"]) for md in frames]
print(f"{len(frames)} frames of {img.shape}, {(len(frames) - 2) / ((elapsed[-1] - elapsed[1]) / 1000):.1f} fps after the first")
dropped = int(frames[-1]["ZWOASI-SDKDroppedFrames"])
print("dropped by the SDK:", dropped, "(ok)" if dropped == 0 else "(check USB / CPU load)")
# --8<-- [end:metadata]

# --8<-- [start:live]
core.startContinuousSequenceAcquisition(0)  # live: runs until stopped, overwrites the oldest frames
t0 = time.monotonic()
while core.getRemainingImageCount() == 0 and time.monotonic() - t0 < 5:
    time.sleep(0.01)  # the first frame takes up to ~1 s
print("live: newest image", core.getLastImage().shape)
core.stopSequenceAcquisition()
# --8<-- [end:live]
core.unloadAllDevices()
# --8<-- [end:example]

# Before Python exits, stop Micro-Manager's event thread. Without this, Linux and
# macOS can abort at exit ("FATAL: exception not rethrown"; see Troubleshooting).
import pymmcore  # noqa: E402

pymmcore.CMMCore.registerCallback(core, None)
