#!/usr/bin/env python3
"""Phase 0: record a ZWO ASI camera's real SDK behaviour as test fixtures.

Talks to ``ASICamera2`` directly (ctypes; NOT through Micro-Manager) and
writes the fixture set described in ``tests/fixtures/README.md`` to
``tests/fixtures/<model-slug>/``.  The fake SDK of the C++ adapter reads these
files, so the schema is a contract: change it only together with the fake.

Close Micro-Manager / ASICap / SharpCap first: the SDK allows one owner.

Typical use (inside the pixi ``hw`` environment)::

    pixi run -e hw capture-fixtures                     # interactive cap prompt
    pixi run -e hw capture-fixtures --cap-on --no-bin1-dark
    python tools/phase0/capture_fixtures.py --simulate --out-root /tmp/fx   # no hardware

Safety: video mode is always stopped (try/finally) and the camera is always
closed.  The cooler is only touched with ``--cool-to`` and is never switched
off by this tool.
"""

from __future__ import annotations

import argparse
import math
import re
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))  # works with python -I / -P too

import sdk_path as SP  # noqa: E402  (stdlib-only helper)

TOOL_VERSION = "0.1.0"
SCHEMA_VERSION = 1

DEFAULT_SLUG = "asi6200mm"
HCG_GAIN = 100  # ASI6200: HCG switches in at gain 100 (user requirement)


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="capture_fixtures.py",
        description=(
            "Record camera_info / controls / gain-offset / modes / ROI limits / "
            "timings / dark frames of a ZWO ASI camera into tests/fixtures/<slug>/ "
            "via the ASI SDK directly (close Micro-Manager first)."
        ),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    g = p.add_argument_group("camera / SDK")
    g.add_argument("--sdk-lib", help="path to ASICamera2.dll / libASICamera2.so (file or folder); "
                   "default: $ZWO_ASI_LIB, the MM folder, <repo>/third_party, system")
    g.add_argument("--mm-path", help="Micro-Manager folder (only used to find ASICamera2.dll)")
    g.add_argument("--camera-index", type=int, default=0, help="SDK camera index")
    g.add_argument("--simulate", action="store_true",
                   help="use a built-in simulated ASI6200 (no hardware, no SDK); "
                   "requires --out-root outside tests/fixtures")

    g = p.add_argument_group("output")
    g.add_argument("--model-slug", default=None,
                   help=f"fixture folder name (default {DEFAULT_SLUG}; must be given "
                   "explicitly for a camera that is not an ASI6200)")
    g.add_argument("--out-root", type=Path, default=SP.FIXTURES_DIR,
                   help="root folder; fixtures go to <out-root>/<model-slug>/")
    g.add_argument("--force", action="store_true",
                   help="overwrite an existing fixture set")
    g.add_argument("--keep-serial", action="store_true",
                   help="store the real serial number (default: redacted)")

    g = p.add_argument_group("darks")
    g.add_argument("--no-darks", action="store_true", help="skip dark frames entirely")
    g.add_argument("--no-bin1-dark", action="store_true",
                   help="skip the bin-1 darks (122 MB each)")
    g.add_argument("--dark-exposure-ms", type=float, default=10.0,
                   help="dark exposure; short = worst case for clipping at 0")
    g.add_argument("--dark-bins", default="1,2,4", help="bins for dark frames")
    g.add_argument("--unity-gain", type=int, default=None,
                   help="override the unity-gain value (default: 200*log10(ElecPerADU))")
    g.add_argument("--cap-on", action="store_true",
                   help="operator asserts the lens cap / sensor cover is on (no prompt)")
    g.add_argument("--yes", "-y", action="store_true",
                   help="non-interactive: answer yes to every prompt")
    g.add_argument("--cool-to", type=float, default=None,
                   help="switch the cooler on to this target (C) and wait before darks; "
                   "the cooler is left ON afterwards")
    g.add_argument("--cool-wait-s", type=float, default=600.0,
                   help="max wait for --cool-to (stable within 0.5 C)")

    g = p.add_argument_group("timings")
    g.add_argument("--skip-timings", action="store_true")
    g.add_argument("--timing-exposure-ms", type=float, default=1.0,
                   help="exposure for snap/video timing (short: readout-limited)")
    g.add_argument("--video-frames", type=int, default=10,
                   help="frames per bin in the video burst")
    g.add_argument("--timing-bins", default=None,
                   help="comma list (default: every supported bin)")
    return p


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #


def log(msg: str) -> None:
    print(msg, flush=True)


def parse_bins(s: str | None, supported: list[int]) -> list[int]:
    if not s:
        return list(supported)
    out = []
    for tok in s.split(","):
        tok = tok.strip()
        if not tok:
            continue
        b = int(tok)
        if b not in supported:
            log(f"  ! bin {b} not supported by this camera (supported {supported}); skipped")
            continue
        out.append(b)
    return out


def full_roi(info: dict[str, Any], bin_: int) -> tuple[int, int]:
    """Largest legal ROI at ``bin_`` (width multiple of 8, height of 2)."""
    w = info["MaxWidth"] // bin_ // 8 * 8
    h = info["MaxHeight"] // bin_ // 2 * 2
    return w, h


def slug_ok(name: str, slug: str | None) -> tuple[str, str | None]:
    """Return (slug, error)."""
    if slug:
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", slug):
            return slug, f"--model-slug {slug!r} must be lowercase [a-z0-9_-]"
        return slug, None
    if "6200" in name:
        return DEFAULT_SLUG, None
    guess = re.sub(r"[^a-z0-9]+", "", name.lower().replace("zwo", ""))
    return guess, (f"Camera is {name!r}, not an ASI6200: pass --model-slug "
                   f"explicitly (e.g. --model-slug {guess}).")


def confirm(prompt: str, assume_yes: bool) -> bool:
    if assume_yes:
        log(f"{prompt} [yes: --yes]")
        return True
    if not sys.stdin or not sys.stdin.isatty():
        log(f"{prompt} -> no interactive terminal; re-run with --cap-on/--yes.")
        return False
    try:
        ans = input(f"{prompt} [y/N] ").strip().lower()
    except EOFError:
        return False
    return ans in ("y", "yes")


def frame_stats(img: Any) -> dict[str, Any]:
    import numpy as np
    flat = img.reshape(-1)
    n = flat.size
    full_scale = 65535 if img.dtype == np.uint16 else 255
    # percentile 0.1 via partition (much cheaper than a full sort on 61 Mpx)
    k = max(0, int(math.floor(0.001 * (n - 1))))
    p01 = float(np.partition(flat, k)[k])
    low4 = flat & 0xF if img.dtype == np.uint16 else None
    return {
        "shape": list(img.shape),
        "dtype": str(img.dtype),
        "mean": round(float(flat.mean(dtype=np.float64)), 3),
        "std": round(float(flat.std(dtype=np.float64)), 3),
        "min": int(flat.min()),
        "max": int(flat.max()),
        "p0_1": p01,
        "zero_fraction": float(np.count_nonzero(flat == 0) / n),
        "saturated_fraction": float(np.count_nonzero(flat == full_scale) / n),
        # native 16-bit ADC -> low 4 bits are used; a 12-bit camera shifted into
        # the MSBs would have low4 == 0 for every pixel (nonzero fraction ~0).
        "low4bits_nonzero_fraction": (float(np.count_nonzero(low4) / n)
                                      if low4 is not None else None),
    }


def read_temperature(sdk: Any, cam: int, have: set[int]) -> float | None:
    import asi_sdk as A
    if A.TEMPERATURE not in have:
        return None
    try:
        return sdk.get_control(cam, A.TEMPERATURE)[0] / 10.0
    except Exception:  # noqa: BLE001 - diagnostics only
        return None


# --------------------------------------------------------------------------- #
# Capture steps
# --------------------------------------------------------------------------- #


def capture_controls(sdk: Any, cam: int) -> list[dict[str, Any]]:
    import asi_sdk as A
    out = []
    for cc in sdk.control_caps(cam):
        d = A.control_caps_to_dict(cc)
        try:
            v, auto = sdk.get_control(cam, d["ControlType"])
            d["current_value"], d["current_auto"] = v, int(auto)
        except A.AsiError as e:
            d["current_value"], d["current_auto"] = None, None
            d["read_error"] = e.code_name
        out.append(d)
    return out


def capture_roi_limits(sdk: Any, cam: int, info: dict[str, Any]) -> dict[str, Any]:
    import asi_sdk as A
    res: dict[str, Any] = {}
    img = A.IMG_RAW16
    for b in info["SupportedBins"]:
        w, h = full_roi(info, b)
        rc = sdk.set_roi_format(cam, w, h, b, img)
        if rc == 0:
            r = sdk.get_roi_format(cam)
            res[str(b)] = {"max_width": r.width, "max_height": r.height}
            log(f"  bin {b}: max ROI {r.width} x {r.height}")
        else:
            res[str(b)] = {"max_width": None, "max_height": None,
                           "error": A.ERROR_NAMES.get(rc, rc), "requested": [w, h]}
            log(f"  bin {b}: ASISetROIFormat({w},{h}) -> {A.ERROR_NAMES.get(rc, rc)}")
    res["width_multiple"] = 8
    res["height_multiple"] = 2

    probes: list[dict[str, Any]] = []

    def probe(desc: str, w: int, h: int, b: int, t: int = img) -> None:
        rc = sdk.set_roi_format(cam, w, h, b, t)
        entry: dict[str, Any] = {"desc": desc, "bin": b, "width": w, "height": h,
                                 "img_type": t, "rc": rc,
                                 "rc_name": A.ERROR_NAMES.get(rc, f"UNKNOWN_{rc}")}
        try:
            r = sdk.get_roi_format(cam)
            entry["readback"] = {"width": r.width, "height": r.height,
                                 "bin": r.bin, "img_type": r.img_type}
        except A.AsiError as e:
            entry["readback_error"] = e.code_name
        probes.append(entry)
        log(f"  probe {desc:<34} -> {entry['rc_name']}")

    w1, h1 = full_roi(info, 1)
    probe("width not multiple of 8 (max-4)", w1 - 4, h1, 1)
    probe("width multiple of 4 only (1004)", 1004, 1000, 1)
    probe("height odd (max-1)", w1, h1 - 1, 1)
    probe("width > max (max+8)", w1 + 8, h1, 1)
    probe("height > max (max+2)", w1, h1 + 2, 1)
    probe("tiny 8 x 2", 8, 2, 1)
    probe("unsupported bin 5", 64, 64, 5)
    if 4 in info["SupportedBins"]:
        w4, h4 = full_roi(info, 4)
        probe("bin4 with bin1 full size", w1, h1, 4)
        probe("bin4 width not multiple of 8", w4 - 4, h4, 4)
    probe("img type RGB24 on mono", 64, 64, 1, A.IMG_RGB24)

    # start position: centred 1024x1024 then push past the edge
    sp: list[dict[str, Any]] = []
    if sdk.set_roi_format(cam, 1024, 1024, 1, img) == 0:
        sp.append({"desc": "after SetROIFormat (SDK auto-centres?)",
                   "readback": list(sdk.get_start_pos(cam))})
        for desc, x, y in (("in bounds (0,0)", 0, 0),
                           ("x past edge", w1 - 1024 + 8, 0),
                           ("odd x (3,0)", 3, 0),
                           ("odd y (0,3)", 0, 3)):
            rc = sdk.set_start_pos(cam, x, y)
            sp.append({"desc": desc, "x": x, "y": y, "rc": rc,
                       "rc_name": A.ERROR_NAMES.get(rc, f"UNKNOWN_{rc}"),
                       "readback": list(sdk.get_start_pos(cam))})
            log(f"  start-pos {desc:<28} -> {sp[-1]['rc_name']} readback {sp[-1]['readback']}")
        # does changing bin keep / rescale the start position?
        sdk.set_start_pos(cam, 1000, 600)
        rc = sdk.set_roi_format(cam, 256, 256, 2 if 2 in info["SupportedBins"] else 1, img)
        sp.append({"desc": "start (1000,600)@bin1 then SetROIFormat(256,256,bin2)",
                   "rc": rc, "readback": list(sdk.get_start_pos(cam))})
    res["probe"] = probes
    res["start_pos_probe"] = sp

    # restore full frame, bin 1, RAW16
    sdk.set_roi_format(cam, w1, h1, 1, img)
    return res


def capture_timings(sdk: Any, cam: int, info: dict[str, Any], bins: list[int],
                    exposure_us: int, n_frames: int) -> dict[str, Any]:
    import numpy as np

    import asi_sdk as A

    sdk.set_control(cam, A.EXPOSURE, exposure_us)
    out: dict[str, Any] = {"exposure_us": exposure_us, "img_type": A.IMG_RAW16,
                           "video_frames_requested": n_frames, "bins": {}}
    for name, ctrl in (("BandWidth", A.BANDWIDTHOVERLOAD), ("HighSpeedMode", A.HIGH_SPEED_MODE)):
        try:
            out[name] = sdk.get_control(cam, ctrl)[0]
        except A.AsiError:
            out[name] = None

    for b in bins:
        w, h = full_roi(info, b)
        rc = sdk.set_roi_format(cam, w, h, b, A.IMG_RAW16)
        if rc != 0:
            out["bins"][str(b)] = {"error": A.ERROR_NAMES.get(rc, rc)}
            continue
        buf = np.empty((h, w), dtype=np.uint16)
        entry: dict[str, Any] = {"width": w, "height": h, "frame_bytes": int(buf.nbytes)}

        snaps = []
        for _ in range(3):
            snaps.append(sdk.snap(cam, buf, exposure_us))
        entry["snap_s"] = [round(s, 4) for s in snaps]
        entry["snap_s_median"] = round(float(np.median(snaps)), 4)

        wait_ms = A.video_wait_ms(exposure_us)
        entry["video_wait_ms"] = wait_ms
        got, timeouts, errors = 0, 0, {}
        stamps: list[float] = []
        dropped0 = None
        sdk.start_video(cam)
        try:
            try:
                dropped0 = sdk.dropped_frames(cam)
            except A.AsiError:
                pass
            deadline = time.perf_counter() + max(30.0, n_frames * (wait_ms / 1000) * 2)
            while got < n_frames and time.perf_counter() < deadline:
                rc = sdk.get_video_data(cam, buf, wait_ms)
                if rc == 0:
                    got += 1
                    stamps.append(time.perf_counter())
                elif rc == 11:
                    timeouts += 1
                else:
                    name = A.ERROR_NAMES.get(rc, str(rc))
                    errors[name] = errors.get(name, 0) + 1
                    if sum(errors.values()) > 5:
                        break
            try:
                dropped1 = sdk.dropped_frames(cam)
            except A.AsiError:
                dropped1 = None
        finally:
            src = sdk.stop_video(cam)
            entry["stop_video_rc"] = src
        entry.update({
            "video_frames": got, "video_timeouts": timeouts, "video_errors": errors,
            "sdk_dropped_frames": (None if dropped1 is None or dropped0 is None
                                   else dropped1 - dropped0),
        })
        if len(stamps) >= 2:
            fps = (len(stamps) - 1) / (stamps[-1] - stamps[0])
            entry["video_fps"] = round(fps, 3)
            entry["video_MBps"] = round(fps * buf.nbytes / 1e6, 1)
        else:
            entry["video_fps"] = None
        out["bins"][str(b)] = entry
        log(f"  bin {b}: snap {entry['snap_s_median']*1e3:.0f} ms, video "
            f"{entry['video_fps']} fps ({got}/{n_frames}, {timeouts} timeouts, "
            f"dropped {entry['sdk_dropped_frames']})")
        del buf
    w1, h1 = full_roi(info, 1)
    sdk.set_roi_format(cam, w1, h1, 1, A.IMG_RAW16)
    return out


def compute_presets(info: dict[str, Any], go: dict[str, int], controls: list[dict[str, Any]],
                    unity_override: int | None) -> dict[str, Any]:
    gain_cap = next((c for c in controls if c["ControlType"] == 0), None)
    gmin = gain_cap["MinValue"] if gain_cap else 0
    gmax = gain_cap["MaxValue"] if gain_cap else 0
    if unity_override is not None:
        unity, src = unity_override, "--unity-gain"
    else:
        # ASI gain unit is 0.1 dB: e/ADU(g) = ElecPerADU * 10**(-g/200)
        epa = float(info.get("ElecPerADU") or 0)
        unity = round(200 * math.log10(epa)) if epa > 0 else 0
        src = "200*log10(ElecPerADU) (gain unit 0.1 dB)"
    unity = min(max(unity, gmin), gmax)
    hcg = min(max(HCG_GAIN, gmin), gmax)
    return {
        "highest_dr": {"gain": gmin, "offset": go["Offset_HighestDR"],
                       "offset_source": "ASIGetGainOffset.Offset_HighestDR",
                       "purpose": "max full well / dynamic range"},
        "hcg": {"gain": hcg, "offset": go["Offset_LowestRN"],
                "offset_source": "ASIGetGainOffset.Offset_LowestRN",
                "gain_lowest_rn_from_sdk": go["Gain_LowestRN"],
                "purpose": "HCG switch point (gain 100): low read noise"},
        "unity": {"gain": unity, "gain_source": src, "offset": go["Offset_UnityGain"],
                  "offset_source": "ASIGetGainOffset.Offset_UnityGain",
                  "purpose": "~1 e-/ADU"},
    }


def capture_darks(sdk: Any, cam: int, info: dict[str, Any], presets: dict[str, Any],
                  bins: list[int], exposure_us: int, out_dir: Path,
                  have_ctrl: set[int]) -> dict[str, Any]:
    import numpy as np

    import asi_sdk as A

    out_dir.mkdir(parents=True, exist_ok=True)
    frames: list[dict[str, Any]] = []
    sdk.set_control(cam, A.EXPOSURE, exposure_us)
    for pname, pre in presets.items():
        sdk.set_control(cam, A.GAIN, pre["gain"])
        sdk.set_control(cam, A.OFFSET, pre["offset"])
        g_rb = sdk.get_control(cam, A.GAIN)[0]
        o_rb = sdk.get_control(cam, A.OFFSET)[0]
        for b in bins:
            w, h = full_roi(info, b)
            rc = sdk.set_roi_format(cam, w, h, b, A.IMG_RAW16)
            if rc != 0:
                log(f"  ! {pname} bin{b}: SetROIFormat -> {A.ERROR_NAMES.get(rc, rc)}")
                continue
            img = np.empty((h, w), dtype=np.uint16)
            # one throw-away frame after a gain/offset/bin change
            sdk.snap(cam, img, exposure_us, is_dark=True)
            t = sdk.snap(cam, img, exposure_us, is_dark=True)
            fname = f"{pname}_bin{b}.npy"
            np.save(out_dir / fname, img)
            st = frame_stats(img)
            st.update({"file": fname, "preset": pname, "gain": g_rb, "offset": o_rb,
                       "bin": b, "exposure_us": exposure_us, "snap_s": round(t, 4),
                       "temperature_c": read_temperature(sdk, cam, have_ctrl)})
            frames.append(st)
            log(f"  {pname:<10} bin{b}: mean {st['mean']:.1f}  std {st['std']:.2f}  "
                f"min {st['min']}  p0.1 {st['p0_1']:.0f}  zeros {st['zero_fraction']:.2e}")
            del img
    w1, h1 = full_roi(info, 1)
    sdk.set_roi_format(cam, w1, h1, 1, A.IMG_RAW16)
    return {"exposure_us": exposure_us, "frames": frames}


def wait_for_cooling(sdk: Any, cam: int, target: float, max_wait_s: float,
                     have: set[int]) -> dict[str, Any]:
    import asi_sdk as A
    if A.COOLER_ON not in have:
        log("  ! camera has no cooler control; --cool-to ignored")
        return {"skipped": "no cooler"}
    sdk.set_control(cam, A.TARGET_TEMP, int(round(target)))
    sdk.set_control(cam, A.COOLER_ON, 1)
    t0 = time.perf_counter()
    trace = []
    stable_since = None
    while time.perf_counter() - t0 < max_wait_s:
        temp = read_temperature(sdk, cam, have)
        pwr = sdk.get_control(cam, A.COOLER_POWER_PERC)[0] if A.COOLER_POWER_PERC in have else None
        trace.append([round(time.perf_counter() - t0, 1), temp, pwr])
        log(f"  cooling: {temp} C, power {pwr} %")
        if temp is not None and abs(temp - target) <= 0.5:
            stable_since = stable_since or time.perf_counter()
            if time.perf_counter() - stable_since >= 30:
                break
        else:
            stable_since = None
        time.sleep(10)
    return {"target_c": target, "trace_t_temp_power": trace,
            "reached": stable_since is not None}


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #


def run(args: argparse.Namespace) -> int:
    try:
        import numpy as np  # noqa: F401
    except ImportError:
        log("numpy is required: run inside the pixi 'hw' environment (pixi run -e hw ...)")
        return 2
    import asi_sdk as A

    fixtures_root = SP.FIXTURES_DIR.resolve()
    out_root = args.out_root.resolve()
    if args.simulate and (out_root == fixtures_root or fixtures_root in out_root.parents):
        log("--simulate writes placeholder data; refusing to write into tests/fixtures. "
            "Pass --out-root <scratch dir>.")
        return 2

    # ---------------- SDK ---------------- #
    lib_fp: dict[str, Any] | None = None
    if args.simulate:
        from sim_sdk import SimAsiSdk
        sdk: Any = SimAsiSdk()
        log("SIMULATION: no hardware is used; values are placeholders.")
    else:
        try:
            mm = SP.find_mm_path(args.mm_path) if args.mm_path else None
            lib = SP.find_asi_library(args.sdk_lib, mm)
        except SP.SdkNotFoundError as e:
            log(f"ERROR: {e}")
            return 3
        log(f"ASI SDK library: {lib}")
        try:
            sdk = A.AsiSdk(lib)
        except OSError as e:
            log(f"ERROR: {e}")
            return 3
        if sdk.missing_symbols:
            log(f"  note: library lacks {', '.join(sdk.missing_symbols)}")
        lib_fp = SP.file_fingerprint(lib) if Path(lib).is_file() else {"path": str(lib)}

    sdk_version = sdk.sdk_version()
    log(f"SDK version: {sdk_version}")
    n = sdk.num_cameras()
    log(f"Cameras found: {n}")
    if n == 0:
        log("ERROR: " + SP.no_camera_message(mm=False))
        return 4
    if args.camera_index >= n:
        log(f"ERROR: --camera-index {args.camera_index} but only {n} camera(s) connected")
        return 4
    for i in range(n):
        log(f"  [{i}] {A.camera_info_to_dict(sdk.camera_info(i))['Name']}")

    ci = sdk.camera_info(args.camera_index)
    info = A.camera_info_to_dict(ci)
    cam = info["CameraID"]
    slug, err = slug_ok(info["Name"], args.model_slug)
    if err:
        log(f"ERROR: {err}")
        return 2
    dest = out_root / slug
    if (dest / "camera_info.json").exists() and not args.force:
        log(f"ERROR: {dest} already holds a fixture set; pass --force to overwrite.")
        return 2
    log(f"Writing fixtures to {dest}")

    # Decide about darks before opening the camera (no half-done runs on 'no').
    do_darks = not args.no_darks
    if do_darks:
        log("\nDark frames need the sensor fully covered (lens cap / C-mount cap, "
            "room lights low).")
        if not confirm("Is the cap ON the camera?", args.cap_on or args.yes):
            log("Darks skipped (cap not confirmed). Re-run with --cap-on once it is on.")
            do_darks = False

    try:
        sdk.open(cam)
    except A.AsiError as e:
        log(f"ERROR: could not open camera {cam}: {e}\n"
            "Is Micro-Manager, ASICap, SharpCap or another Python session using it? "
            "Close them and retry.")
        return 5

    meta: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "tool": f"tools/phase0/capture_fixtures.py {TOOL_VERSION}",
        "captured_at": SP.iso_now(),
        "simulated": bool(args.simulate),
        "host": SP.host_info(),
        "sdk_library": lib_fp,
        "sdk_version": sdk_version,
        "args": {k: (str(v) if isinstance(v, Path) else v) for k, v in vars(args).items()},
        "steps": {},
    }
    # Record the installed zwoasi version without importing it: importing
    # zwoasi auto-loads an ASICamera2 from the system path, possibly a second,
    # different copy of the SDK in this process.
    try:
        from importlib.metadata import PackageNotFoundError, version
        meta["zwoasi_version"] = version("zwoasi")
    except PackageNotFoundError:
        meta["zwoasi_version"] = None

    rc_total = 0
    try:
        # -------- camera_info.json -------- #
        serial = sdk.serial(cam)
        info_out = dict(info)
        info_out["sdk_version"] = sdk_version
        info_out["serial"] = serial if (args.keep_serial or serial is None) else "REDACTED"
        SP.write_json(dest / "camera_info.json", info_out)
        log(f"\ncamera_info: {info['Name']}  {info['MaxWidth']}x{info['MaxHeight']}  "
            f"bins {info['SupportedBins']}  BitDepth {info['BitDepth']}  "
            f"ElecPerADU {info['ElecPerADU']}  USB3 host {info['IsUSB3Host']}")
        if not info["IsUSB3Host"]:
            log("  ! camera is NOT on a USB3 host: timings will be USB2-limited")

        # -------- controls.json -------- #
        controls = capture_controls(sdk, cam)
        SP.write_json(dest / "controls.json", controls)
        have_ctrl = {c["ControlType"] for c in controls}
        log(f"controls: {len(controls)} ({', '.join(c['Name'] for c in controls)})")

        # -------- gain_offset.json -------- #
        go = sdk.gain_offset(cam)
        SP.write_json(dest / "gain_offset.json", go)
        log(f"gain_offset: {go}")

        # -------- modes.json -------- #
        modes: list[int] = []
        if info["IsTriggerCam"]:
            try:
                modes = sdk.supported_modes(cam)
            except (A.AsiError, AttributeError) as e:
                log(f"  ! ASIGetCameraSupportMode failed: {e}")
        SP.write_json(dest / "modes.json", {"supported_modes": modes})
        log(f"modes: {modes} (IsTriggerCam={info['IsTriggerCam']})")

        # -------- roi_limits.json -------- #
        log("\nROI limits / probes:")
        roi = capture_roi_limits(sdk, cam, info)
        SP.write_json(dest / "roi_limits.json", roi)

        # -------- timings.json -------- #
        if not args.skip_timings:
            log("\nTimings (RAW16):")
            tb = parse_bins(args.timing_bins, info["SupportedBins"])
            timings = capture_timings(sdk, cam, info, tb,
                                      int(round(args.timing_exposure_ms * 1000)),
                                      args.video_frames)
            SP.write_json(dest / "timings.json", timings)
        else:
            meta["steps"]["timings"] = "skipped"

        # -------- cooling (optional) -------- #
        if args.cool_to is not None and do_darks:
            log(f"\nCooling to {args.cool_to} C (max {args.cool_wait_s:.0f} s) ...")
            meta["steps"]["cooling"] = wait_for_cooling(sdk, cam, args.cool_to,
                                                        args.cool_wait_s, have_ctrl)

        # -------- darks + presets -------- #
        presets = compute_presets(info, go, controls, args.unity_gain)
        if do_darks:
            bins = parse_bins(args.dark_bins, info["SupportedBins"])
            if args.no_bin1_dark:
                bins = [b for b in bins if b != 1]
            log(f"\nDarks: presets {list(presets)}  bins {bins}  "
                f"exposure {args.dark_exposure_ms} ms")
            darks = capture_darks(sdk, cam, info, presets, bins,
                                  int(round(args.dark_exposure_ms * 1000)),
                                  dest / "darks", have_ctrl)
            darks["cooler_on"] = (sdk.get_control(cam, A.COOLER_ON)[0]
                                  if A.COOLER_ON in have_ctrl else None)
            SP.write_json(dest / "darks" / "summary.json", darks)
            for pname, pre in presets.items():
                fr = [f for f in darks["frames"] if f["preset"] == pname]
                zmax = max((f["zero_fraction"] for f in fr), default=None)
                pre["dark_zero_fraction_max"] = zmax
                pre["dark_min_adu"] = min((f["min"] for f in fr), default=None)
                pre["validated"] = bool(fr) and zmax == 0.0
                if fr and not pre["validated"]:
                    pre["note"] = ("darks touch 0 ADU at this offset: raise the offset "
                                   "until zero_fraction == 0")
                    rc_total = max(rc_total, 1)
        else:
            meta["steps"]["darks"] = "skipped"
            for pre in presets.values():
                pre["validated"] = False
                pre["note"] = "not validated: darks were skipped"
        SP.write_json(dest / "presets.json", presets)
        log("\npresets: " + ", ".join(
            f"{k}=gain {v['gain']}/offset {v['offset']} "
            f"({'OK' if v['validated'] else 'NOT validated'})" for k, v in presets.items()))
    except KeyboardInterrupt:
        log("\nInterrupted: stopping capture and closing the camera.")
        rc_total = 130
    except A.AsiError as e:
        log(f"\nERROR: {e}")
        rc_total = 6
    finally:
        # Never leave the camera in video mode or exposing; always close.
        try:
            sdk.stop_video(cam)
            sdk.try_call("ASIStopExposure", cam)
        finally:
            close_rc = sdk.close(cam)
            meta["close_rc"] = close_rc
            meta["finished_at"] = SP.iso_now()
            meta["exit_code"] = rc_total
            SP.write_json(dest / "capture_meta.json", meta)

    log(f"\nDone (exit {rc_total}). Fixtures in {dest}")
    if not args.simulate and dest.is_relative_to(fixtures_root):
        log("Large files: darks/*_bin1.npy and *_bin2.npy are git-ignored by "
            "tests/fixtures/.gitignore; commit the JSON + bin-4 darks.")
    return rc_total


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
