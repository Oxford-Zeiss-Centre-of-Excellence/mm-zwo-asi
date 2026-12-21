# SPDX-License-Identifier: BSD-3-Clause
"""Python 03: cooler on, wait for the target, close with the warm-up ramp.

    pixi run example py-03                 # mock SDK, fast clock, 10 s warm-up
    pixi run example py-03 --mm "<Micro-Manager folder>"
"""
# --8<-- [start:example]
import argparse
import time

from pymmcore_plus import CMMCorePlus, find_micromanager

ap = argparse.ArgumentParser()
ap.add_argument("mm_dir", nargs="?")
ap.add_argument("--target", type=float, default=5.0, help="deg C (about ambient - 27 is the limit)")
ap.add_argument("--timeout", type=float, default=600, help="s to wait for the target")
ap.add_argument("--warm-up", type=int, default=180, help="s of warm-up ramp on close (0: off at once)")
args = ap.parse_args()

core = CMMCorePlus(mm_path=args.mm_dir or find_micromanager())
core.loadDevice("Camera", "ZWOASI", "ZWOASI-Camera")
core.initializeDevice("Camera")
core.setCameraDevice("Camera")

# --8<-- [start:cool]
def sensor() -> float:
    return float(core.getProperty("Camera", "CCDTemperature"))


print(f"start: {sensor():.1f} C")
core.setProperty("Camera", "Target Temperature", args.target)
core.setProperty("Camera", "Cooler Switch", "on")
start = last = time.monotonic()
while time.monotonic() - start < args.timeout:
    t, power = sensor(), core.getProperty("Camera", "Cooler Power Percentage")
    if t <= args.target + 0.5:
        break
    if time.monotonic() - last >= 15:  # print every 15 s
        print(f"{time.monotonic() - start:5.0f} s: {t:.1f} C, cooler {power} %")
        last = time.monotonic()
    time.sleep(2)
print(f"reached {sensor():.1f} C (target {args.target}) after {time.monotonic() - start:.0f} s")
# --8<-- [end:cool]

# --8<-- [start:close]
core.setProperty("Camera", "Cooler warm-up on close (s)", args.warm_up)
t0 = time.monotonic()
core.unloadAllDevices()  # ramps the target up, then switches the cooler off, then closes
print(f"closed after a {time.monotonic() - t0:.0f} s warm-up")
# --8<-- [end:close]
# --8<-- [end:example]

# Before Python exits, stop Micro-Manager's event thread. Without this, Linux and
# macOS can abort at exit ("FATAL: exception not rethrown"; see Troubleshooting).
import pymmcore  # noqa: E402

pymmcore.CMMCore.registerCallback(core, None)
