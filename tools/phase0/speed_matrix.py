"""Measure video frame rate of a ZWO ASI camera across HardwareBin x HighSpeedMode x bin x ROI.

Talks to the SDK directly (close Micro-Manager and other camera programs first). Restores every
control it touches. Writes <out>/speed_matrix.json and prints a table.

    python tools/phase0/speed_matrix.py --sdk-lib <ASICamera2.dll> [--frames 15] [--exposure-ms 1]
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from asi_sdk import (  # noqa: E402
    BANDWIDTHOVERLOAD, EXPOSURE, HIGH_SPEED_MODE, IMG_RAW8, IMG_RAW16, AsiSdk,
    camera_info_to_dict,
)

HARDWARE_BIN = 13  # ASI_HARDWARE_BIN in ASICamera2.h


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--sdk-lib", required=True, help="path to ASICamera2.dll / libASICamera2.so")
    p.add_argument("--camera-index", type=int, default=0)
    p.add_argument("--frames", type=int, default=15, help="steady-state frames per configuration")
    p.add_argument("--exposure-ms", type=float, default=1.0, help="short = readout-limited")
    p.add_argument("--out", type=Path, default=HERE.parent.parent / "tests" / "fixtures" / "asi6200mm")
    return p.parse_args(argv)


def configs(max_w: int, max_h: int, bins: list[int]) -> list[dict]:
    out = []
    for hw in (0, 1):
        for hs in (0, 1):
            for b in bins:
                out.append(dict(hw=hw, hs=hs, bin=b, img=IMG_RAW16, rows="full"))
    # row ROI at bin 1 (centre 1000 rows) and RAW8 full frame, both speed modes
    for hs in (0, 1):
        out.append(dict(hw=0, hs=hs, bin=1, img=IMG_RAW16, rows=1000))
        out.append(dict(hw=0, hs=hs, bin=1, img=IMG_RAW8, rows="full"))
    return out


def measure(sdk: AsiSdk, cid: int, cfg: dict, max_w: int, max_h: int, exp_us: int,
            frames: int) -> dict:
    import numpy as np

    sdk.set_control(cid, HARDWARE_BIN, cfg["hw"])
    sdk.set_control(cid, HIGH_SPEED_MODE, cfg["hs"])
    b = cfg["bin"]
    w = (max_w // b) // 8 * 8
    h = (max_h // b) // 2 * 2 if cfg["rows"] == "full" else cfg["rows"]
    rc = sdk.set_roi_format(cid, w, h, b, cfg["img"])
    res: dict = dict(cfg, width=w, height=h, set_roi_rc=rc)
    if rc != 0:
        res["error"] = "set_roi_format failed"
        return res
    if cfg["rows"] != "full":
        sdk.set_start_pos(cid, 0, (max_h - h) // 2 // 2 * 2)
    roi = sdk.get_roi_format(cid)
    res["readback"] = dict(width=roi.width, height=roi.height, bin=roi.bin, img=roi.img_type)
    bpp = 2 if cfg["img"] == IMG_RAW16 else 1
    buf = np.empty((roi.height, roi.width), dtype=np.uint16 if bpp == 2 else np.uint8)
    wait = int(2 * exp_us / 1000 + 3000)  # generous: we measure latency, not test the rule
    sdk.start_video(cid)
    try:
        t0 = time.perf_counter()
        rc0 = sdk.get_video_data(cid, buf, wait)
        res["first_frame_s"] = round(time.perf_counter() - t0, 4)
        res["first_rc"] = rc0
        stamps, errors = [], {}
        for _ in range(frames):
            rc = sdk.get_video_data(cid, buf, wait)
            if rc == 0:
                stamps.append(time.perf_counter())
            else:
                errors[rc] = errors.get(rc, 0) + 1
        res["frames_ok"] = len(stamps)
        res["errors"] = errors
        if len(stamps) > 1:
            dt = np.diff(stamps)
            res["fps"] = round(1 / float(np.median(dt)), 3)
            res["period_ms_min_max"] = [round(float(dt.min()) * 1e3, 1), round(float(dt.max()) * 1e3, 1)]
            res["MBps"] = round(res["fps"] * buf.nbytes / 1e6, 1)
        res["dark_mean"] = round(float(buf.mean()), 2)
        res["dark_max"] = int(buf.max())
        res["sdk_dropped"] = sdk.dropped_frames(cid)
    finally:
        res["stop_rc"] = sdk.stop_video(cid)
    return res


def restore_state(sdk: AsiSdk, cid: int, saved: dict, roi0, pos0) -> None:
    """Put the camera back the way it was, in an order the SDK accepts.

    The SDK keeps format and controls across close/open, so a bad restore
    leaks into the next program (seen 2026-12-18: RAW8 + HighSpeedMode 1 +
    1 ms exposure after a run). Order: readout-format controls off, ROI
    format (pixel type) next, then HighSpeedMode/HardwareBin, then exposure
    and bandwidth; read everything back and print it.
    """
    # 1) neutral readout so any ROI format is accepted
    for k in (HIGH_SPEED_MODE, HARDWARE_BIN):
        sdk.set_control(cid, k, 0)
    # 2) ROI format (pixel type) and start position
    rc = sdk.set_roi_format(cid, roi0.width, roi0.height, roi0.bin, roi0.img_type)
    sdk.set_start_pos(cid, *pos0)
    # 3) readout-format controls; never HighSpeedMode with RAW16 (Rule 8)
    hs = saved[HIGH_SPEED_MODE] if roi0.img_type != IMG_RAW16 else 0
    sdk.set_control(cid, HARDWARE_BIN, saved[HARDWARE_BIN])
    sdk.set_control(cid, HIGH_SPEED_MODE, hs)
    # 4) the rest
    sdk.set_control(cid, EXPOSURE, saved[EXPOSURE])
    sdk.set_control(cid, BANDWIDTHOVERLOAD, saved[BANDWIDTHOVERLOAD])
    # read back
    back = {k: sdk.get_control(cid, k)[0] for k in saved}
    roi = sdk.get_roi_format(cid)
    print(f"restored (set_roi_format rc={rc}): {roi.width}x{roi.height} bin {roi.bin} img {roi.img_type}, "
          f"start {tuple(sdk.get_start_pos(cid))}, HardwareBin {back[HARDWARE_BIN]}, "
          f"HighSpeedMode {back[HIGH_SPEED_MODE]}, exposure {back[EXPOSURE]} us, "
          f"BandWidth {back[BANDWIDTHOVERLOAD]}", flush=True)
    if (roi.width, roi.height, roi.bin, roi.img_type) != (roi0.width, roi0.height, roi0.bin, roi0.img_type) or \
            any(back[k] != (hs if k == HIGH_SPEED_MODE else saved[k]) for k in saved):
        print("WARNING: the camera state was not fully restored", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    a = parse_args(argv)
    sdk = AsiSdk(a.sdk_lib)
    if sdk.num_cameras() < 1:
        print("no camera found", file=sys.stderr)
        return 4
    info = camera_info_to_dict(sdk.camera_info(a.camera_index))
    cid = info["CameraID"]
    bins = [b for b in info["SupportedBins"] if b]
    sdk.open(cid)
    saved = {k: sdk.get_control(cid, k)[0] for k in (HARDWARE_BIN, HIGH_SPEED_MODE, EXPOSURE, BANDWIDTHOVERLOAD)}
    roi0 = sdk.get_roi_format(cid)
    pos0 = sdk.get_start_pos(cid)
    results = []
    exp_us = int(a.exposure_ms * 1000)
    try:
        sdk.set_control(cid, EXPOSURE, exp_us)
        sdk.set_control(cid, BANDWIDTHOVERLOAD, 100)
        for cfg in configs(info["MaxWidth"], info["MaxHeight"], bins):
            r = measure(sdk, cid, cfg, info["MaxWidth"], info["MaxHeight"], exp_us, a.frames)
            results.append(r)
            img = "RAW16" if r["img"] == IMG_RAW16 else "RAW8"
            print(f'hw={r["hw"]} hs={r["hs"]} bin={r["bin"]} {img:5} rows={str(r["rows"]):5} '
                  f'{r.get("readback", {}).get("width", "-")}x{r.get("readback", {}).get("height", "-")} '
                  f'fps={r.get("fps", "-")} first={r.get("first_frame_s", "-")}s '
                  f'MB/s={r.get("MBps", "-")} err={r.get("errors", r.get("error"))} '
                  f'dark mean={r.get("dark_mean", "-")} max={r.get("dark_max", "-")}', flush=True)
    finally:
        sdk.stop_video(cid)
        restore_state(sdk, cid, saved, roi0, pos0)
        sdk.close(cid)
    a.out.mkdir(parents=True, exist_ok=True)
    out = a.out / "speed_matrix.json"
    out.write_text(json.dumps(dict(exposure_us=exp_us, sdk_version=sdk.sdk_version(),
                                   results=results), indent=2, default=str))
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
