#!/usr/bin/env python3
"""Phase 0 smoke test of a ZWO ASI camera through Micro-Manager's OFFICIAL adapter.

Uses pymmcore-plus (``CMMCorePlus``) with device library ``ZWO`` / device
``MM_ASICam`` and records what the official adapter does on this PC:

1. preflight: the MM folder has ``mmgr_dal_ZWO``, ``ASICamera2`` and ``EFW_filter``;
2. circular buffer set to ``--buffer-mb`` *before* anything starts (read back);
3. snaps at bin 1 and bin 4 (shape, dtype, min/mean/max, time);
4. cooler on at ``--target-temp``, temperature / power trace for ``--cool-seconds``;
5. ``startSequenceAcquisition`` bursts of ``--frames`` at bin 4 and bin 1:
   fps, buffer overflow, interval gaps (suspected drops);
6. ``results.json`` + ``results.md`` (hw-session style) in ``--out``.

The cooler is never switched off abruptly: it is left as found / running,
unless ``--cooler-off`` is given, which first steps the target temperature up.

Run inside the pixi ``hw`` environment::

    pixi run -e hw smoke-official
    pixi run -e hw smoke-official --frames 30 --cool-seconds 60
    python tools/phase0/smoke_official.py --preflight-only --mm-path C:/MM
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
import time
import traceback
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))  # works with python -I / -P too

import sdk_path as SP  # noqa: E402  (stdlib-only helper)

TOOL_VERSION = "0.1.0"

# Property names of the official adapter (DeviceAdapters/ZWO/MyASICam2.cpp)
P_SELECTED = "Selected Device"      # pre-init; allowed values = connected camera names
P_BINNING = "Binning"
P_PIXELTYPE = "PixelType"
P_GAIN = "Gain"
P_OFFSET = "Offset"
P_TEMP = "CCDTemperature"           # read-only, degC
P_COOLER = "Cooler Switch"          # "on" / "off"
P_TARGET = "Target Temperature"     # integer degC
P_POWER = "Cooler Power Percentage"  # read-only
P_USBTRAFFIC = "USBTraffic"
P_HIGHSPEED = "High Speed Mode"
P_USBHOST = "USB Host"


# --------------------------------------------------------------------------- #
# Reporting
# --------------------------------------------------------------------------- #


@dataclass
class Report:
    out_dir: Path
    started: str = field(default_factory=SP.iso_now)
    checks: list[dict[str, Any]] = field(default_factory=list)
    data: dict[str, Any] = field(default_factory=dict)
    log_lines: list[str] = field(default_factory=list)

    def log(self, msg: str) -> None:
        line = f"[{time.strftime('%H:%M:%S')}] {msg}"
        self.log_lines.append(line)
        print(line, flush=True)

    def check(self, name: str, result: str, detail: str = "") -> None:
        """result: PASS / FAIL / WARN / SKIP / INFO."""
        self.checks.append({"check": name, "result": result, "detail": detail})
        self.log(f"{name}: {result}" + (f" - {detail}" if detail else ""))

    # ------------------------------------------------------------------ #
    def write(self) -> tuple[Path, Path]:
        self.out_dir.mkdir(parents=True, exist_ok=True)
        counts = {k: sum(1 for c in self.checks if c["result"] == k)
                  for k in ("PASS", "FAIL", "WARN", "SKIP")}
        payload = {
            "tool": f"tools/phase0/smoke_official.py {TOOL_VERSION}",
            "started": self.started,
            "finished": SP.iso_now(),
            "summary": counts,
            "checks": self.checks,
            **self.data,
            "log": self.log_lines,
        }
        jpath = SP.write_json(self.out_dir / "results.json", payload)
        mpath = self.out_dir / "results.md"
        mpath.write_text(self._markdown(counts), encoding="utf-8")
        return jpath, mpath

    def _markdown(self, counts: dict[str, int]) -> str:
        d = self.data
        cam = d.get("camera", {})
        name = cam.get("CameraName") or cam.get(P_SELECTED) or "ASI camera"
        lines = [
            f"# {name if name.startswith('ZWO') else 'ZWO ' + name} - Phase 0 smoke test (official MM adapter) {self.started[:16].replace('T', ' ')}",
            "",
            "- Operator: (fill in)",
            f"- Tool: tools/phase0/smoke_official.py {TOOL_VERSION}",
            f"- Report written: {SP.iso_now()}",
            f"- Micro-Manager: {d.get('mm', {}).get('path', '?')}",
            f"- MMCore: {d.get('mm', {}).get('version', '?')} / {d.get('mm', {}).get('api', '?')}",
            f"- Host: {d.get('host', {}).get('os', '?')}, Python {d.get('host', {}).get('python', '?')}",
            f"- Result: {counts['PASS']} PASS, {counts['FAIL']} FAIL, {counts['WARN']} WARN, "
            f"{counts['SKIP']} skipped",
            "",
            SP.md_table(["Check", "Result", "Detail"],
                        [[c["check"], c["result"], c["detail"].replace("|", "/")]
                         for c in self.checks]),
            "",
        ]
        if d.get("dlls"):
            lines += ["## Libraries", "",
                      SP.md_table(["File", "Size", "Modified", "sha256[:16]"],
                                  [[Path(v.get("path", "")).name, v.get("size"), v.get("mtime"),
                                    v.get("sha256_16")] for v in d["dlls"].values()]), ""]
        if "buffer" in d:
            b = d["buffer"]
            lines += ["## Circular buffer", "",
                      f"- requested {b.get('requested_mb')} MB, read back "
                      f"{b.get('readback_mb')} MB", ""]
            caps = b.get("capacity_frames", {})
            if caps:
                lines.append("- capacity: " + ", ".join(f"bin {k}: {v} frames"
                                                        for k, v in caps.items()))
                lines.append("")
        if d.get("snaps"):
            lines += ["## Snaps", "",
                      SP.md_table(["Bin", "Shape", "dtype", "min", "mean", "max", "time [s]",
                                   "BitDepth"],
                                  [[s["bin"], "x".join(map(str, s.get("shape", []))), s.get("dtype"),
                                    s.get("min"), s.get("mean"), s.get("max"), s.get("snap_s"),
                                    s.get("bit_depth")] for s in d["snaps"]]), ""]
        if d.get("cooling"):
            c = d["cooling"]
            lines += ["## Cooling", "",
                      f"- found: cooler {c.get('found_cooler')}, target {c.get('found_target')} C",
                      f"- set: target {c.get('target_c')} C for {c.get('seconds')} s",
                      f"- end: {c.get('end_action')}", ""]
            tr = c.get("trace", [])
            if tr:
                step = max(1, len(tr) // 12)
                lines.append(SP.md_table(["t [s]", "CCD temp [C]", "power [%]"],
                                         tr[::step] + ([tr[-1]] if (len(tr) - 1) % step else [])))
                lines.append("")
        if d.get("streams"):
            lines += ["## Sequence acquisition", "",
                      SP.md_table(["Bin", "Shape", "exp [ms]", "received", "fps", "MB/s",
                                   "overflow", "suspected drops", "extra after stop", "time [s]"],
                                  [[s["bin"], "x".join(map(str, s.get("shape", []))),
                                    s.get("exposure_ms"), f"{s.get('received')}/{s.get('requested')}",
                                    s.get("fps"), s.get("MBps"), s.get("overflowed"),
                                    s.get("suspected_dropped"), s.get("extra_after_stop"),
                                    s.get("elapsed_s")] for s in d["streams"]]), ""]
        if d.get("notes"):
            lines += ["## Notes", ""] + [f"- {n}" for n in d["notes"]] + [""]
        lines += ["## Session log", "", "```", *self.log_lines, "```", "",
                  f"Copy this file to `{SP.HW_SESSIONS_HINT}\\zwo-phase0-<timestamp>.md`.", ""]
        return "\n".join(lines)


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="smoke_official.py",
        description="Phase 0 smoke test of a ZWO ASI camera through Micro-Manager's "
                    "official ZWO adapter (pymmcore-plus).",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument("--mm-path", default=None,
                   help="Micro-Manager folder (default: pymmcore_plus.find_micromanager())")
    p.add_argument("--buffer-mb", type=int, default=4096,
                   help="circular buffer size (MB); one 16-bit bin-1 frame is ~122 MB")
    p.add_argument("--exposure-ms", type=float, default=10.0, help="exposure for snaps/streams")
    p.add_argument("--target-temp", type=float, default=-10.0, help="cooler target (C)")
    p.add_argument("--cool-seconds", type=float, default=180.0,
                   help="how long to poll temperature / cooler power")
    p.add_argument("--poll-s", type=float, default=5.0, help="cooling poll interval (s)")
    p.add_argument("--skip-cooling", action="store_true", help="do not touch the cooler")
    p.add_argument("--cooler-off", action="store_true",
                   help="at the end, step the target up to --warmup-to, then switch the cooler off")
    p.add_argument("--warmup-to", type=float, default=15.0, help="final target before cooler off")
    p.add_argument("--warmup-step", type=float, default=5.0, help="target step (C)")
    p.add_argument("--warmup-step-s", type=float, default=60.0, help="max wait per step (s)")
    p.add_argument("--frames", type=int, default=100, help="frames per sequence burst")
    p.add_argument("--stream-bins", default="4,1", help="bins for sequence bursts, in order")
    p.add_argument("--snap-bins", default="1,4", help="bins for snaps")
    p.add_argument("--camera-name", default=None,
                   help="value for the 'Selected Device' pre-init property (default: first camera)")
    p.add_argument("--out", type=Path, default=None,
                   help="output folder (default tools/phase0/out/<timestamp>/)")
    p.add_argument("--hw-sessions-dir", type=Path, default=None,
                   help=f"also copy results.md there as zwo-phase0-<timestamp>.md "
                        f"(e.g. {SP.HW_SESSIONS_HINT})")
    p.add_argument("--preflight-only", action="store_true",
                   help="only check the MM folder / DLLs, do not load the device")
    dev = p.add_argument_group("developer overrides (testing the script with another camera)")
    dev.add_argument("--adapter", default="ZWO", help="device adapter library name")
    dev.add_argument("--device", default="MM_ASICam", help="device name inside the adapter")
    return p


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #


def img_stats(img: Any) -> dict[str, Any]:
    import numpy as np
    return {"shape": list(img.shape), "dtype": str(img.dtype),
            "min": int(img.min()), "mean": round(float(img.mean(dtype=np.float64)), 2),
            "max": int(img.max())}


def md_get(md: Any, key: str) -> Any:
    """Read a tag from a pymmcore / pymmcore-plus Metadata object."""
    if md is None:
        return None
    for getter in (lambda: md[key], lambda: md.get(key),
                   lambda: md.GetSingleTag(key).GetValue()):
        try:
            v = getter()
            if v is not None:
                return v
        except Exception:  # noqa: BLE001 - try the next API flavour
            continue
    return None


def has_prop(core: Any, label: str, prop: str) -> bool:
    try:
        return bool(core.hasProperty(label, prop))
    except Exception:  # noqa: BLE001
        return False


def get_prop(core: Any, label: str, prop: str) -> str | None:
    return core.getProperty(label, prop) if has_prop(core, label, prop) else None


def dump_properties(core: Any, label: str) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for name in core.getDevicePropertyNames(label):
        e: dict[str, Any] = {}
        try:
            e["value"] = core.getProperty(label, name)
            e["read_only"] = bool(core.isPropertyReadOnly(label, name))
            e["pre_init"] = bool(core.isPropertyPreInit(label, name))
            allowed = list(core.getAllowedPropertyValues(label, name))
            if allowed:
                e["allowed"] = allowed
            if core.hasPropertyLimits(label, name):
                e["limits"] = [core.getPropertyLowerLimit(label, name),
                               core.getPropertyUpperLimit(label, name)]
        except Exception as exc:  # noqa: BLE001 - record, keep going
            e["error"] = str(exc)
        out[name] = e
    return out


def set_binning(core: Any, cam: str, b: int) -> None:
    core.setProperty(cam, P_BINNING, str(b))
    # The adapter rescales the previous ROI on a bin change (bin4->bin1 gives
    # 2392*4 = 9568, not 9576): always reset to full frame.
    core.clearROI()
    core.waitForDevice(cam)


def parse_bins(s: str) -> list[int]:
    return [int(t) for t in s.split(",") if t.strip()]


# --------------------------------------------------------------------------- #
# Steps
# --------------------------------------------------------------------------- #


def step_snaps(core: Any, cam: str, bins: list[int], rep: Report) -> None:
    allowed = [int(v) for v in core.getAllowedPropertyValues(cam, P_BINNING)] or [1]
    snaps = []
    for b in bins:
        if b not in allowed:
            rep.check(f"snap bin {b}", "SKIP", f"bin not offered (allowed {allowed})")
            continue
        try:
            set_binning(core, cam, b)
            t0 = time.perf_counter()
            core.snapImage()
            img = core.getImage()
            dt = time.perf_counter() - t0
            s = img_stats(img)
            s.update({"bin": b, "snap_s": round(dt, 3),
                      "bit_depth": core.getImageBitDepth(),
                      "bytes_per_pixel": core.getBytesPerPixel()})
            snaps.append(s)
            ok = s["max"] > 0 and s["shape"][0] > 0
            rep.check(f"snap bin {b}", "PASS" if ok else "FAIL",
                      f"{s['shape'][1]}x{s['shape'][0]} {s['dtype']} min {s['min']} "
                      f"mean {s['mean']} max {s['max']} in {dt:.2f} s, BitDepth {s['bit_depth']}")
        except Exception as exc:  # noqa: BLE001
            rep.check(f"snap bin {b}", "FAIL", f"{type(exc).__name__}: {exc}")
    rep.data["snaps"] = snaps


def step_cooling(core: Any, cam: str, args: argparse.Namespace, rep: Report) -> dict[str, Any]:
    c: dict[str, Any] = {}
    rep.data["cooling"] = c
    if not (has_prop(core, cam, P_COOLER) and has_prop(core, cam, P_TARGET)):
        rep.check("cooler", "SKIP", "adapter exposes no cooler properties")
        return c
    c["found_cooler"] = core.getProperty(cam, P_COOLER)
    c["found_target"] = core.getProperty(cam, P_TARGET)
    if args.skip_cooling:
        rep.check("cooler", "SKIP", f"--skip-cooling (found cooler {c['found_cooler']}, "
                  f"target {c['found_target']} C)")
        return c
    tgt = int(round(args.target_temp))
    core.setProperty(cam, P_TARGET, str(tgt))
    core.setProperty(cam, P_COOLER, "on")
    c.update({"target_c": tgt, "seconds": args.cool_seconds, "trace": []})
    rep.log(f"cooler on, target {tgt} C; polling {args.cool_seconds:.0f} s every {args.poll_s:.0f} s")
    t0 = time.perf_counter()
    while True:
        el = time.perf_counter() - t0
        temp = get_prop(core, cam, P_TEMP)
        pwr = get_prop(core, cam, P_POWER)
        row = [round(el, 1), float(temp) if temp else None, float(pwr) if pwr else None]
        c["trace"].append(row)
        rep.log(f"  t={row[0]:6.1f}s  T={row[1]} C  power={row[2]} %")
        if el >= args.cool_seconds:
            break
        time.sleep(min(args.poll_s, max(0.1, args.cool_seconds - el)))
    tr = c["trace"]
    t_start, t_end = tr[0][1], tr[-1][1]
    if t_start is None or t_end is None:
        rep.check("cooler", "FAIL", "CCDTemperature not readable")
    else:
        drop = t_start - t_end
        reached = abs(t_end - tgt) <= 1.0
        res = "PASS" if reached or drop >= 3.0 else "WARN"
        rep.check("cooler", res, f"{t_start:.1f} -> {t_end:.1f} C in {tr[-1][0]:.0f} s "
                  f"(target {tgt}, power {tr[-1][2]} %)"
                  + ("" if res == "PASS" else "; not cooling? check the 12 V supply"))
    return c


def step_stream(core: Any, cam: str, b: int, n: int, rep: Report) -> dict[str, Any]:
    import numpy as np
    s: dict[str, Any] = {"bin": b, "requested": n, "exposure_ms": core.getExposure()}
    set_binning(core, cam, b)
    w, h, bpp = core.getImageWidth(), core.getImageHeight(), core.getBytesPerPixel()
    frame_mb = w * h * bpp / 1e6
    s.update({"shape": [h, w], "frame_MB": round(frame_mb, 1)})
    try:
        s["buffer_capacity_frames"] = core.getBufferTotalCapacity()
    except Exception:  # noqa: BLE001
        s["buffer_capacity_frames"] = None
    rep.data.setdefault("buffer", {}).setdefault("capacity_frames", {})[str(b)] = \
        s["buffer_capacity_frames"]
    core.clearCircularBuffer()

    # The official adapter ignores numImages (its thread runs until stopped),
    # so we count frames ourselves and stop explicitly.
    elapsed_md: list[float] = []
    pop_t: list[float] = []
    numbers: list[int] = []
    first: dict[str, Any] | None = None
    last: dict[str, Any] | None = None
    last_img: Any = None
    overflowed = False
    deadline_s = max(60.0, n * (s["exposure_ms"] / 1000.0 + max(0.5, frame_mb / 100.0)) * 3)
    t0 = time.perf_counter()
    core.startSequenceAcquisition(n, 0.0, False)
    try:
        while len(pop_t) < n:
            if time.perf_counter() - t0 > deadline_s:
                rep.log(f"  bin {b}: deadline {deadline_s:.0f} s reached")
                break
            if core.isBufferOverflowed():
                overflowed = True
                rep.log(f"  bin {b}: circular buffer OVERFLOW")
                break
            if core.getRemainingImageCount() == 0:
                if not core.isSequenceRunning():
                    rep.log(f"  bin {b}: sequence stopped by the camera")
                    break
                time.sleep(0.001)
                continue
            img, md = core.popNextImageAndMD()
            pop_t.append(time.perf_counter())
            et = md_get(md, "ElapsedTime-ms")
            if et is not None:
                try:
                    elapsed_md.append(float(et))
                except ValueError:
                    pass
            num = md_get(md, "ImageNumber")
            if num is not None:
                try:
                    numbers.append(int(num))
                except ValueError:
                    pass
            if first is None:
                first = img_stats(img)
            last_img = img
        if last_img is not None:
            last = img_stats(last_img)
    finally:
        if core.isSequenceRunning():
            core.stopSequenceAcquisition()
        t_stop = time.perf_counter()
        extra = core.getRemainingImageCount()
        core.clearCircularBuffer()
    s["elapsed_s"] = round(t_stop - t0, 2)
    s["received"] = len(pop_t)
    s["overflowed"] = overflowed
    s["extra_after_stop"] = extra
    s["first_frame"], s["last_frame"] = first, last

    stamps = np.array(elapsed_md if len(elapsed_md) == len(pop_t) else
                      [1000.0 * (t - t0) for t in pop_t])
    s["timestamp_source"] = ("MMCore ElapsedTime-ms" if len(elapsed_md) == len(pop_t)
                             else "pop time (host)")
    if len(stamps) >= 3:
        d = np.diff(stamps)
        med = float(np.median(d))
        s["fps"] = round(1000.0 * (len(stamps) - 1) / float(stamps[-1] - stamps[0]), 2) \
            if stamps[-1] > stamps[0] else None
        s["MBps"] = round((s["fps"] or 0) * frame_mb, 1)
        s["interval_ms"] = {"median": round(med, 2), "min": round(float(d.min()), 2),
                            "max": round(float(d.max()), 2),
                            "p99": round(float(np.percentile(d, 99)), 2)}
        gaps = d[d > 1.5 * med] if med > 0 else np.array([])
        s["suspected_dropped"] = int(sum(max(0, round(g / med) - 1) for g in gaps)) if med > 0 else None
        s["gaps_over_1.5x_median"] = int(gaps.size)
    else:
        s["fps"] = s["MBps"] = s["suspected_dropped"] = None
    if numbers:
        nn = np.array(numbers)
        s["image_number_gaps"] = int(np.count_nonzero(np.diff(nn) != 1))

    ok = s["received"] == n and not overflowed
    res = "PASS" if ok and not s.get("suspected_dropped") else ("WARN" if ok else "FAIL")
    rep.check(f"sequence bin {b}", res,
              f"{s['received']}/{n} frames {w}x{h}, {s['fps']} fps ({s.get('MBps')} MB/s), "
              f"overflow {overflowed}, suspected drops {s.get('suspected_dropped')}, "
              f"extra after stop {extra}")
    return s


def step_end_cooling(core: Any, cam: str, args: argparse.Namespace, rep: Report) -> None:
    c = rep.data.get("cooling") or {}
    if "found_cooler" not in c or args.skip_cooling:
        return
    if args.cooler_off:
        cur = float(core.getProperty(cam, P_TARGET))
        rep.log(f"--cooler-off: stepping target {cur:.0f} -> {args.warmup_to:.0f} C "
                f"in {args.warmup_step:.0f} C steps")
        tgt = cur
        while tgt < args.warmup_to:
            tgt = min(args.warmup_to, tgt + args.warmup_step)
            core.setProperty(cam, P_TARGET, str(int(round(tgt))))
            t0 = time.perf_counter()
            while time.perf_counter() - t0 < args.warmup_step_s:
                temp = get_prop(core, cam, P_TEMP)
                if temp is not None and float(temp) >= tgt - 1.0:
                    break
                time.sleep(min(5.0, args.poll_s))
            rep.log(f"  target {tgt:.0f} C, sensor {get_prop(core, cam, P_TEMP)} C")
        core.setProperty(cam, P_COOLER, "off")
        c["end_action"] = f"stepped up to {args.warmup_to:.0f} C, then cooler off"
    elif c["found_cooler"] == "on":
        core.setProperty(cam, P_TARGET, str(c["found_target"]))
        c["end_action"] = f"cooler left on, target restored to {c['found_target']} C"
    else:
        c["end_action"] = (f"cooler left ON at {get_prop(core, cam, P_TARGET)} C (it was off; "
                           "not switched off abruptly - use --cooler-off to step it down)")
    rep.log(f"cooler at end: {c['end_action']}")


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #


def run(args: argparse.Namespace) -> int:
    ts = SP.timestamp()
    out_dir = (args.out or (SP.OUT_DIR / ts)).resolve()
    rep = Report(out_dir=out_dir)
    rep.data["host"] = SP.host_info()
    rep.data["args"] = {k: (str(v) if isinstance(v, Path) else v) for k, v in vars(args).items()}
    rep.data["notes"] = []
    exit_code = 0
    try:
        exit_code = _run(args, rep, "Camera")
    except _Abort as a:
        exit_code = a.code
    finally:
        jpath, mpath = rep.write()
        print(f"\nResults: {jpath}\n         {mpath}")
        if args.hw_sessions_dir:
            dst = Path(args.hw_sessions_dir) / f"zwo-phase0-{ts}.md"
            try:
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(mpath, dst)
                print(f"Copied to {dst}")
            except OSError as exc:
                print(f"Could not copy to {dst}: {exc}")
        else:
            print(f"Copy results.md to {SP.HW_SESSIONS_HINT}\\zwo-phase0-{ts}.md "
                  "(or pass --hw-sessions-dir).")
    return exit_code


class _Abort(Exception):
    def __init__(self, code: int) -> None:
        super().__init__(code)
        self.code = code


def _run(args: argparse.Namespace, rep: Report, cam: str) -> int:
    # ------------------------------------------------------------ preflight
    mm = SP.find_mm_path(args.mm_path)
    rep.data["mm"] = {"path": str(mm) if mm else None}
    official = args.adapter == "ZWO"
    if official:
        pf = SP.preflight_mm_folder(mm)
        for line in pf.report().splitlines():
            rep.log(line)
        rep.data["dlls"] = {role: SP.file_fingerprint(p) for role, p in pf.found.items()}
        if not pf.ok:
            rep.check("preflight", "FAIL", "missing: " + ", ".join(pf.missing))
            raise _Abort(3)
        rep.check("preflight", "PASS", f"{mm}")
    elif mm is None or not mm.is_dir():
        rep.check("preflight", "FAIL", "Micro-Manager folder not found; pass --mm-path")
        raise _Abort(3)
    if args.preflight_only:
        return 0

    # ------------------------------------------------------------ core
    try:
        import numpy  # noqa: F401
        from pymmcore_plus import CMMCorePlus
    except ImportError as exc:
        rep.check("python deps", "FAIL", f"{exc}; run inside `pixi run -e hw ...`")
        raise _Abort(2) from exc

    if SP.IS_WINDOWS and hasattr(os, "add_dll_directory"):
        # the adapter's dependencies (ASICamera2.dll, EFW_filter.dll) live next to it
        os.add_dll_directory(str(mm))
        os.environ["PATH"] = str(mm) + os.pathsep + os.environ.get("PATH", "")

    core = CMMCorePlus(mm_path=str(mm))  # explicit: skips auto-discovery noise
    core.setDeviceAdapterSearchPaths([str(mm)])
    rep.data["mm"].update({"version": core.getVersionInfo(), "api": core.getAPIVersionInfo()})
    rep.log(f"{core.getVersionInfo()}  {core.getAPIVersionInfo()}")
    try:
        _session(core, cam, args, rep)
    finally:
        try:
            if core.isSequenceRunning():
                core.stopSequenceAcquisition()
        except Exception:  # noqa: BLE001
            pass
        try:
            core.unloadAllDevices()  # closes the camera so capture_fixtures can open it
            rep.log("devices unloaded (camera closed)")
        except Exception as exc:  # noqa: BLE001
            rep.log(f"unloadAllDevices failed: {exc}")
    failed = any(c["result"] == "FAIL" for c in rep.checks)
    return 1 if failed else 0


def _session(core: Any, cam: str, args: argparse.Namespace, rep: Report) -> None:
    # ------------------------------------------------------------ load
    try:
        core.loadDevice(cam, args.adapter, args.device)
    except Exception as exc:  # noqa: BLE001
        hint = ""
        if args.adapter == "ZWO":
            hint = (" - the adapter DLL exists but did not load: usually ASICamera2.dll or "
                    "EFW_filter.dll is missing / 32-bit / from a different SDK, or the VC++ "
                    "runtime is missing.")
        rep.check("load adapter", "FAIL", f"{exc}{hint}")
        raise _Abort(3) from exc
    rep.check("load adapter", "PASS", f"{args.adapter}/{args.device}")

    if has_prop(core, cam, P_SELECTED):
        names = list(core.getAllowedPropertyValues(cam, P_SELECTED))
        rep.log(f"cameras seen by the adapter: {names}")
        if not names:
            msg = SP.no_camera_message(mm=True)
            rep.check("camera present", "FAIL", msg.splitlines()[0])
            for line in msg.splitlines()[1:]:
                rep.log(line)
            raise _Abort(4)
        if args.camera_name:
            if args.camera_name not in names:
                rep.check("camera present", "FAIL", f"{args.camera_name!r} not in {names}")
                raise _Abort(4)
            core.setProperty(cam, P_SELECTED, args.camera_name)
        rep.check("camera present", "PASS", core.getProperty(cam, P_SELECTED))

    try:
        core.initializeDevice(cam)
    except Exception as exc:  # noqa: BLE001
        rep.check("initialize", "FAIL", f"{exc} (camera held by another program?)")
        raise _Abort(5) from exc
    core.setCameraDevice(cam)
    rep.check("initialize", "PASS", "")

    props = dump_properties(core, cam)
    rep.data["properties"] = props
    rep.data["camera"] = {k: v.get("value") for k, v in props.items()}
    usb = props.get(P_USBHOST, {}).get("value")
    if usb is not None:
        rep.check("USB host", "PASS" if "3" in str(usb) else "WARN", str(usb))

    # ------------------------------------------------------------ buffer (BEFORE acquisition)
    core.setCircularBufferMemoryFootprint(int(args.buffer_mb))
    rb = int(core.getCircularBufferMemoryFootprint())
    rep.data["buffer"] = {"requested_mb": args.buffer_mb, "readback_mb": rb, "capacity_frames": {}}
    rep.check("circular buffer", "PASS" if rb >= args.buffer_mb else "FAIL",
              f"requested {args.buffer_mb} MB, read back {rb} MB")

    # ------------------------------------------------------------ format
    if has_prop(core, cam, P_PIXELTYPE):
        allowed = list(core.getAllowedPropertyValues(cam, P_PIXELTYPE))
        if "RAW16" in allowed:
            core.setProperty(cam, P_PIXELTYPE, "RAW16")
            rep.check("PixelType RAW16", "PASS", f"allowed {allowed}")
        else:
            rep.check("PixelType RAW16", "WARN", f"not offered; allowed {allowed}")
    core.setExposure(float(args.exposure_ms))
    rep.log(f"exposure {core.getExposure()} ms; Gain {get_prop(core, cam, P_GAIN)}, "
            f"Offset {get_prop(core, cam, P_OFFSET)}, USBTraffic {get_prop(core, cam, P_USBTRAFFIC)}")
    if args.exposure_ms < 1.0:
        rep.data["notes"].append(
            "Official adapter: GetExposure() truncates to whole ms and the sequence thread "
            "waits only 2*exposure_ms in ASIGetVideoData (no +500 ms): sub-ms exposures "
            "spin with 0 ms timeouts.")

    # ------------------------------------------------------------ snaps
    step_snaps(core, cam, parse_bins(args.snap_bins), rep)

    # ------------------------------------------------------------ cooling
    try:
        step_cooling(core, cam, args, rep)
    except Exception as exc:  # noqa: BLE001
        rep.check("cooler", "FAIL", f"{type(exc).__name__}: {exc}")

    # ------------------------------------------------------------ streams
    streams = []
    allowed_bins = [int(v) for v in core.getAllowedPropertyValues(cam, P_BINNING)] or [1]
    for b in parse_bins(args.stream_bins):
        if b not in allowed_bins:
            rep.check(f"sequence bin {b}", "SKIP", f"bin not offered ({allowed_bins})")
            continue
        try:
            streams.append(step_stream(core, cam, b, args.frames, rep))
        except Exception as exc:  # noqa: BLE001
            rep.check(f"sequence bin {b}", "FAIL", f"{type(exc).__name__}: {exc}")
            rep.log(traceback.format_exc())
    rep.data["streams"] = streams
    rep.data["notes"].append(
        "The official adapter's sequence thread ignores numImages and runs until "
        "stopSequenceAcquisition(); 'extra after stop' counts frames that arrived meanwhile.")
    rep.data["notes"].append(
        "Camera-side drops are not visible through MMCore; 'suspected drops' are inferred "
        "from gaps > 1.5x the median frame interval. capture_fixtures.py records "
        "ASIGetDroppedFrames directly.")

    # ------------------------------------------------------------ end
    try:
        step_end_cooling(core, cam, args, rep)
    except Exception as exc:  # noqa: BLE001
        rep.check("cooler end", "FAIL", f"{type(exc).__name__}: {exc}")
    try:
        set_binning(core, cam, 1)
    except Exception:  # noqa: BLE001
        pass
    rep.data["notes"].append(
        "unloadAllDevices() calls ASICloseCamera; note whether the TEC keeps running "
        "after the camera is closed (check CCD temperature in ASICap afterwards).")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.frames < 2:
        print("--frames must be >= 2")
        return 2
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
