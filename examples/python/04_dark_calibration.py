# SPDX-License-Identifier: BSD-3-Clause
"""Python 04: dark calibration - per-pixel offset and read-noise maps from a dark stack.

    pixi run example py-04                       # mock SDK, small ROI
    pixi run example py-04 --mm "<Micro-Manager folder>" -- --frames 32 --out darks/hdr

Put the lens cap on. The stack is reduced frame by frame (Welford, float64),
so a full-frame bin-1 stack never sits in memory. Writes into --out:

    offset.npy      float32 (Y, X)  mean dark level per pixel, ADU
    read_var.npy    float32 (Y, X)  temporal variance per pixel, ADU^2
    hot_pixels.csv  y, x, offset, sigma, kind (hot / noisy)
    stack.npy       uint16 (N, Y, X), only with --save-stack (122 MB per full frame)
    conditions.json camera, gain, offset, exposure, binning, ROI, sensor temperature, frames
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pymmcore
from pymmcore_plus import CMMCorePlus, find_micromanager


# --8<-- [start:welford]
class Welford:
    """Running per-pixel mean and variance (float64), one frame at a time."""

    def __init__(self, shape: tuple[int, int]) -> None:
        self.n = 0
        self.mean = np.zeros(shape, np.float64)
        self.m2 = np.zeros(shape, np.float64)

    def add(self, frame: np.ndarray) -> None:
        self.n += 1
        delta = frame - self.mean  # uint16 - float64 -> float64
        self.mean += delta / self.n
        self.m2 += delta * (frame - self.mean)

    def variance(self) -> np.ndarray:
        return self.m2 / (self.n - 1)  # unbiased; needs n >= 2
# --8<-- [end:welford]


# --8<-- [start:stack]
def dark_stack(core: CMMCorePlus, frames: int, stack: np.ndarray | None = None) -> Welford:
    """Stream `frames` dark frames through Welford; returns the accumulator."""
    acc = Welford((core.getImageHeight(), core.getImageWidth()))
    core.startSequenceAcquisition(frames, 0, True)
    while acc.n < frames:
        if core.getRemainingImageCount():
            img = core.popNextImage()
            if stack is not None:
                stack[acc.n] = img  # memory-mapped: goes to disk, not RAM
            acc.add(img)
        elif not core.isSequenceRunning():
            raise RuntimeError(f"sequence stopped after {acc.n} of {frames} frames")
        else:
            time.sleep(0.002)
    return acc
# --8<-- [end:stack]


# --8<-- [start:classify]
def classify(offset: np.ndarray, sigma: np.ndarray, hot_k: float = 10.0, noisy_k: float = 5.0):
    """Hot: level above the median by hot_k x the median read noise. Noisy: sigma > noisy_k x median."""
    level, rn = float(np.median(offset)), float(np.median(sigma))
    hot = offset > level + hot_k * rn
    noisy = sigma > noisy_k * rn
    return level, rn, hot, noisy


def column_stats(offset: np.ndarray) -> dict:
    """Column-stripe statistics: spread of the column means around the frame median."""
    cols = offset.mean(axis=0) - np.median(offset)
    return {"column_mean_std_adu": round(float(cols.std()), 3),
            "column_mean_max_abs_adu": round(float(np.abs(cols).max()), 3)}
# --8<-- [end:classify]


def run(core: CMMCorePlus, frames: int, out: Path, save_stack: bool = False) -> dict:
    cam = core.getCameraDevice()
    temp = core.getProperty(cam, "CCDTemperature") if core.hasProperty(cam, "CCDTemperature") else None
    t0 = time.monotonic()
    out.mkdir(parents=True, exist_ok=True)
    stack = None
    if save_stack:
        shape = (frames, core.getImageHeight(), core.getImageWidth())
        stack = np.lib.format.open_memmap(out / "stack.npy", mode="w+", dtype=np.uint16, shape=shape)
    acc = dark_stack(core, frames, stack)
    if stack is not None:
        stack.flush()
        del stack
    # --8<-- [start:maps]
    offset = acc.mean.astype(np.float32)
    read_var = acc.variance().astype(np.float32)
    sigma = np.sqrt(read_var)
    level, rn, hot, noisy = classify(offset, sigma)
    out.mkdir(parents=True, exist_ok=True)
    np.save(out / "offset.npy", offset)
    np.save(out / "read_var.npy", read_var)
    with open(out / "hot_pixels.csv", "w", encoding="utf-8", newline="\n") as f:
        f.write("y,x,offset_adu,sigma_adu,kind\n")
        for kind, mask in (("hot", hot), ("noisy", noisy & ~hot)):
            for y, x in zip(*np.nonzero(mask)):
                f.write(f"{y},{x},{offset[y, x]:.1f},{sigma[y, x]:.2f},{kind}\n")
    # --8<-- [end:maps]
    x, y, w, h = core.getROI()
    cond = {
        "camera": core.getProperty(cam, "CameraName"),
        "gain": int(core.getProperty(cam, "Gain")),
        "offset": int(core.getProperty(cam, "Offset")),
        "exposure_ms": core.getExposure(),
        "binning": int(core.getProperty(cam, "Binning")),
        "pixel_type": core.getProperty(cam, "PixelType"),
        "roi": [x, y, w, h],
        "frames": acc.n,
        "sensor_temperature_c": float(temp) if temp is not None else None,
        "date": time.strftime("%Y-%m-%d"),
        "seconds": round(time.monotonic() - t0, 1),
        "layout": "offset.npy / read_var.npy: float32 (Y, X) ADU / ADU^2",
    }
    summary = {
        "median_offset_adu": round(level, 2),
        "median_read_noise_adu": round(rn, 3),
        "hot_pixels": int(hot.sum()),
        "noisy_pixels": int((noisy & ~hot).sum()),
        "zero_value_mean_pixels": int((offset == 0).sum()),
        **column_stats(offset),
    }
    (out / "conditions.json").write_text(json.dumps({**cond, "summary": summary}, indent=2) + "\n", encoding="utf-8", newline="\n")
    return {**cond, "summary": summary}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("mm_dir", nargs="?", help="folder with mmgr_dal_ZWOASI (default: find_micromanager())")
    ap.add_argument("--frames", type=int, default=16)
    ap.add_argument("--gain", type=int, default=0)
    ap.add_argument("--offset", type=int, default=20)
    ap.add_argument("--exposure", type=float, default=10.0, help="ms")
    ap.add_argument("--roi", type=int, nargs=4, metavar=("X", "Y", "W", "H"), default=[0, 0, 512, 512],
                    help="0 0 0 0 for the full frame")
    ap.add_argument("--out", type=Path, default=Path("build/dark-calibration"))
    ap.add_argument("--save-stack", action="store_true", help="also write stack.npy (N, Y, X) uint16")
    args = ap.parse_args()

    core = CMMCorePlus(mm_path=args.mm_dir or find_micromanager())
    core.loadDevice("Camera", "ZWOASI", "ZWOASI-Camera")
    core.initializeDevice("Camera")
    core.setCameraDevice("Camera")
    # --8<-- [start:setup]
    core.setCircularBufferMemoryFootprint(4096)  # MB
    core.setProperty("Camera", "PixelType", "RAW16")
    core.setProperty("Camera", "Gain", args.gain)
    core.setProperty("Camera", "Offset", args.offset)
    core.setExposure(args.exposure)
    if any(args.roi[2:]):
        core.setROI(*args.roi)
    # --8<-- [end:setup]
    res = run(core, args.frames, args.out, args.save_stack)
    s = res["summary"]
    print(f"{res['frames']} frames {res['roi'][2]}x{res['roi'][3]}, gain {res['gain']} / offset {res['offset']}")
    print(f"offset (median) {s['median_offset_adu']} ADU, read noise (median) {s['median_read_noise_adu']} ADU")
    print(f"hot {s['hot_pixels']}, noisy {s['noisy_pixels']}, column std {s['column_mean_std_adu']} ADU")
    print("wrote", ", ".join(sorted(p.name for p in args.out.iterdir())))
    core.unloadAllDevices()
    # Stop Micro-Manager's event thread before Python exits (Linux/macOS abort otherwise; see Troubleshooting).
    pymmcore.CMMCore.registerCallback(core, None)


if __name__ == "__main__":
    sys.exit(main())
