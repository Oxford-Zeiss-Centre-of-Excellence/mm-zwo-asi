# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026, the zwo-asi-microscopy contributors
"""Capture real dark frames for the Presets and Calibration pages (lens cap on).

    pixi run -e hw capture-darks                  # build/<os>-release/adapter, cap on, cooler off

Per preset (bin 1, RAW16, 10 ms): one dark frame, and for the shipping presets a
32-frame stack reduced by examples/python/04_dark_calibration.py. Plus one 10 s
dark at gain 100 / offset 50.

Full frames and maps stay local in build/hw/darks/ (git-ignored). Committed,
under tests/fixtures/asi6200mm/darks/:
    view_<name>.npz   crop: 256 x 256 centre crop, 1:1 (uint16)
                      view: full frame, 8 x 8 block mean (float32)
                      view_zero: blocks holding >= 1 zero-value pixel (bool)
                      hist / hist_overflow: full-frame histogram, 1-ADU bins 0..1199
    cal_<preset>.npz  offset_view / sigma_view: 16 x 16 block means of the maps
                      sigma_hist / sigma_edges: histogram of per-pixel sigma (0.1 ADU bins)
                      sigma_percentiles: 1, 5, 25, 50, 75, 95, 99, 99.9 %
    dark_views.json   conditions + statistics of all of the above
and darks/summary.json gets the new bin-1 entries (the mock SDK's dark model).

Safety: stops if the dark mean is not near the offset level (light leak), if the
cooler is on, or if the sensor temperature is implausible. Closes with the
adapter's warm-up rule.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pymmcore

REPO = Path(__file__).resolve().parents[1]
FIX = REPO / "tests" / "fixtures" / "asi6200mm" / "darks"
LOCAL = REPO / "build" / "hw" / "darks"
OS = "win" if sys.platform.startswith("win") else ("macos" if sys.platform == "darwin" else "linux")

# name, gain, offset, exposure ms, 32-frame stack?
SHOTS = [
    ("highest_dr", 0, 20, 10.0, True),
    ("hcg", 100, 50, 10.0, True),
    ("lowest_rn", 300, 50, 10.0, True),  # ZWO's LowestRN: clips
    ("clip_0_10", 0, 10, 10.0, False),  # what clipping looks like
    ("long_10s", 100, 50, 10000.0, False),
]
ADU_PER_OFFSET_STEP = 10  # ASI6200, presets.json validation
BLOCK = 8
CROP = 256


def _example():
    p = REPO / "examples" / "python" / "04_dark_calibration.py"
    spec = importlib.util.spec_from_file_location("dark_calibration", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def block_mean(a: np.ndarray, k: int = BLOCK) -> np.ndarray:
    h, w = (a.shape[0] // k) * k, (a.shape[1] // k) * k
    return a[:h, :w].reshape(h // k, k, w // k, k).mean(axis=(1, 3), dtype=np.float64).astype(np.float32)


def block_any(m: np.ndarray, k: int = BLOCK) -> np.ndarray:
    h, w = (m.shape[0] // k) * k, (m.shape[1] // k) * k
    return m[:h, :w].reshape(h // k, k, w // k, k).any(axis=(1, 3))


def centre_crop(a: np.ndarray, n: int = CROP) -> np.ndarray:
    y0, x0 = (a.shape[0] - n) // 2, (a.shape[1] - n) // 2
    return a[y0:y0 + n, x0:x0 + n]


def frame_stats(img: np.ndarray) -> dict:
    return {
        "shape": list(img.shape), "dtype": str(img.dtype),
        "mean": round(float(img.mean()), 3), "std": round(float(img.std()), 3),
        "min": int(img.min()), "max": int(img.max()),
        "p0_1": float(np.percentile(img, 0.1)), "p99_9": float(np.percentile(img, 99.9)),
        "zeros": int((img == 0).sum()), "zero_fraction": float((img == 0).mean()),
    }


HIST_MAX = 1200  # ADU; histogram bins are 1 ADU wide, the rest is counted as overflow


def save_view(name: str, img: np.ndarray) -> None:
    """The committed derivatives of one full frame (see the module docstring)."""
    hist = np.bincount(np.minimum(img.ravel(), HIST_MAX), minlength=HIST_MAX + 1)
    np.savez_compressed(FIX / f"view_{name}.npz", crop=centre_crop(img), view=block_mean(img),
                        view_zero=block_any(img == 0), hist=hist[:HIST_MAX].astype(np.int64),
                        hist_overflow=np.int64(hist[HIST_MAX]))


CAL_BLOCK = 16  # map thumbnails: 16 x 16 block means


def save_cal(name: str) -> None:
    off = np.load(LOCAL / "cal" / name / "offset.npy")
    sig = np.sqrt(np.load(LOCAL / "cal" / name / "read_var.npy"))
    edges = np.linspace(0, 100, 1001)  # sigma, 0.1 ADU bins; the last bin collects everything above
    hist, _ = np.histogram(sig, bins=np.append(edges, np.inf))
    np.savez_compressed(FIX / f"cal_{name}.npz", offset_view=block_mean(off, CAL_BLOCK),
                        sigma_view=block_mean(sig, CAL_BLOCK), sigma_hist=hist.astype(np.int64),
                        sigma_edges=edges.astype(np.float32),
                        sigma_percentiles=np.percentile(sig, [1, 5, 25, 50, 75, 95, 99, 99.9]).astype(np.float32))


MODEL_JSON = REPO / "src" / "mock_sdk" / "models" / "asi6200mm.json"


def pixel_pattern(name: str, frames: int) -> dict:
    """Per-pixel structure of a dark stack, for the mock SDK's dark model."""
    off = np.load(LOCAL / "cal" / name / "offset.npy")
    sig = np.sqrt(np.load(LOCAL / "cal" / name / "read_var.npy"))
    level, rn = float(np.median(off)), float(np.median(sig))
    fpn_measured = 1.4826 * float(np.median(np.abs(off - level)))  # robust spread of the per-pixel offsets
    fpn = float(np.sqrt(max(fpn_measured**2 - rn**2 / frames, 0.0)))  # minus the noise of a 32-frame mean
    hot = off > level + 10 * rn
    pcts = [1, 5, 25, 50, 75, 95, 99, 99.9]
    return {
        "temporal_std": round(rn, 3),
        "fpn_std": round(fpn, 3),
        "sigma_ratio": {"percent": pcts, "ratio": [round(float(v) / rn, 3) for v in np.percentile(sig, pcts)]},
        "hot_fraction": float(hot.mean()),
        "hot_excess_adu": [round(float(v), 1) for v in np.percentile(off[hot] - level, [10, 50, 90])] if hot.any() else [],
    }


def update_summary(out: dict) -> None:
    """darks/summary.json (+ the built-in mock model): new bin-1 entries, older bin-2/4 entries kept."""
    path = FIX / "summary.json"
    old = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {"frames": []}
    keep = [f for f in old.get("frames", []) if f.get("bin") != 1 and f.get("preset") != "unity"]
    for f in keep:
        f.setdefault("session", "2026-12-18 12:58, cooler on, ~2.3 C (previous presets)")
    new = []
    for name, shot in out["shots"].items():
        if shot["exposure_ms"] > 100:
            continue  # the long dark is not a model entry
        fr = shot["frame"]
        e = {"file": shot["file"], "preset": name, "gain": shot["gain"], "offset": shot["offset"], "bin": 1,
             "exposure_us": int(shot["exposure_ms"] * 1000), "mean": fr["mean"], "std": fr["std"], "min": fr["min"],
             "max": fr["max"], "p0_1": fr["p0_1"], "zero_fraction": fr["zero_fraction"],
             "temperature_c": shot["sensor_temperature_c"],
             "session": f"{out['date']}, cooler off, lens cap on"}
        if "calibration" in shot:
            e.update(pixel_pattern(name, shot["calibration"]["frames"]))
        new.append(e)
    summary = {"exposure_us": 10000, "_comment": "bin 1: capture_darks.py; bin 2/4: capture_fixtures.py",
               "frames": new + keep}
    path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n")
    model = json.loads(MODEL_JSON.read_text(encoding="utf-8"))
    keys = ("bin", "gain", "offset", "mean", "std", "temporal_std", "fpn_std", "sigma_ratio", "hot_fraction",
            "hot_excess_adu")
    model["darks"]["frames"] = [{k: f[k] for k in keys if k in f} for f in summary["frames"]]
    model["darks"]["_comment"] = ("bin 1: 2026-12-18, 10 ms, cap on, cooler off, ~35 C; bin 2/4: 2026-12-18, "
                                  "cooler on, ~2.3 C (tests/fixtures/asi6200mm/darks/summary.json)")
    MODEL_JSON.write_text(json.dumps(model, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print("updated darks/summary.json and", MODEL_JSON.relative_to(REPO).as_posix())


def derive_only() -> int:
    """Rebuild view_*.npz from the local full frames in build/hw/darks/ (no camera)."""
    for name, *_ in SHOTS:
        p = LOCAL / f"{name}.npy"
        if p.is_file():
            save_view(name, np.load(p))
            print("derived", f"view_{name}.npz")
        if (LOCAL / "cal" / name / "offset.npy").is_file():
            save_cal(name)
            print("derived", f"cal_{name}.npz")
    update_summary(json.loads((FIX / "dark_views.json").read_text(encoding="utf-8")))
    return 0


class Abort(RuntimeError):
    pass


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--adapter-dir", type=Path, default=REPO / "build" / f"{OS}-release" / "adapter")
    ap.add_argument("--frames", type=int, default=32)
    ap.add_argument("--warm-up", type=int, default=180, help="Cooler warm-up on close (s)")
    ap.add_argument("--derive-only", action="store_true", help="rebuild view_*.npz from build/hw/darks/*.npy")
    args = ap.parse_args()
    if args.derive_only:
        return derive_only()
    args.adapter_dir = args.adapter_dir.resolve()

    from pymmcore_plus import CMMCorePlus

    if sys.platform.startswith("win"):
        os.add_dll_directory(str(args.adapter_dir))
    ex = _example()
    LOCAL.mkdir(parents=True, exist_ok=True)
    FIX.mkdir(parents=True, exist_ok=True)

    core = CMMCorePlus(mm_path=str(args.adapter_dir))
    core.loadDevice("Camera", "ZWOASI", "ZWOASI-Camera")
    core.initializeDevice("Camera")
    core.setCameraDevice("Camera")
    cam = "Camera"
    done = False
    out: dict = {"camera": core.getProperty(cam, "CameraName"), "date": time.strftime("%Y-%m-%d"),
                 "conditions": "bin 1, RAW16, lens cap on, cooler off, USBTraffic as opened by the adapter",
                 "sdk": core.getProperty(cam, "SDKVersion"), "shots": {}}
    try:
        core.setProperty(cam, "Cooler warm-up on close (s)", args.warm_up)
        if core.getProperty(cam, "Cooler Switch") != "off":
            raise Abort("cooler is on; these darks are taken with the cooler off")
        t = float(core.getProperty(cam, "CCDTemperature"))
        if not (5.0 <= t <= 60.0):
            raise Abort(f"implausible sensor temperature {t} C")
        out["sensor_temperature_start_c"] = t
        core.setCircularBufferMemoryFootprint(4096)
        core.setProperty(cam, "PixelType", "RAW16")
        core.setProperty(cam, "Binning", "1")
        core.clearROI()
        for name, gain, offset, exp_ms, stack in SHOTS:
            core.setProperty(cam, "Gain", gain)
            core.setProperty(cam, "Offset", offset)
            core.setExposure(exp_ms)
            core.snapImage()  # discard the first frame after a change
            core.snapImage()
            img = core.getImage()
            st = frame_stats(img)
            temp = float(core.getProperty(cam, "CCDTemperature"))
            print(f"{name}: gain {gain} offset {offset} {exp_ms:g} ms: mean {st['mean']:.1f} sd {st['std']:.2f} "
                  f"min {st['min']} max {st['max']} zeros {st['zeros']} at {temp} C", flush=True)
            # Cap check: a dark sits near the offset level (10 ADU per offset step).
            level = offset * ADU_PER_OFFSET_STEP
            slack = 300 if gain >= 300 else (80 if exp_ms > 100 else (30 if gain == 0 else 60))
            if abs(np.median(img) - level) > slack:
                raise Abort(f"{name}: dark median {np.median(img):.1f} ADU is not near the offset level "
                            f"{level} ADU (+-{slack}): light leak? stopping")
            np.save(LOCAL / f"{name}.npy", img)
            zero = img == 0
            save_view(name, img)
            shot = {"gain": gain, "offset": offset, "exposure_ms": exp_ms, "sensor_temperature_c": temp,
                    "frame": st, "crop_zeros": int((centre_crop(img) == 0).sum()),
                    "crop_box": "centre 256 x 256", "view_block": BLOCK, "file": f"view_{name}.npz"}
            if stack:
                cal = ex.run(core, args.frames, LOCAL / "cal" / name)
                save_cal(name)
                shot["calibration"] = {k: cal[k] for k in ("frames", "sensor_temperature_c", "seconds")}
                shot["calibration"]["summary"] = cal["summary"]
                shot["calibration"]["file"] = f"cal_{name}.npz"
                s = cal["summary"]
                print(f"  stack {cal['frames']}: offset {s['median_offset_adu']} rn {s['median_read_noise_adu']} ADU "
                      f"hot {s['hot_pixels']} noisy {s['noisy_pixels']} col std {s['column_mean_std_adu']}", flush=True)
            out["shots"][name] = shot
        out["sensor_temperature_end_c"] = float(core.getProperty(cam, "CCDTemperature"))
        done = True
    except Abort as e:
        print("ABORT:", e, file=sys.stderr)
        out["aborted"] = str(e)
        return 2
    finally:
        t0 = time.monotonic()
        core.unloadAllDevices()  # warm-up rule, then close
        pymmcore.CMMCore.registerCallback(core, None)  # stop MM's event thread before exit (Linux/macOS)
        print(f"camera closed ({time.monotonic() - t0:.0f} s)", flush=True)
        (FIX / "dark_views.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8", newline="\n")
    if done:
        update_summary(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
