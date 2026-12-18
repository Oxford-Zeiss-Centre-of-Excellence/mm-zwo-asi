"""Shared helpers for the Phase 0 bring-up scripts.

Everything here is stdlib-only so that ``--help`` and the preflight checks work
in an environment that does not have ``zwoasi`` / ``pymmcore_plus`` installed.

Responsibilities
----------------
* locate the ZWO ASI camera SDK shared library (``ASICamera2.dll`` /
  ``libASICamera2.so`` / ``libASICamera2.dylib``);
* locate a Micro-Manager install and check it contains the official ZWO
  adapter plus the vendor DLLs the adapter links against;
* USB / OS diagnostics for the "no camera found" case (driver missing,
  Linux usbfs memory limit, ...);
* small output helpers (timestamps, JSON writing, file fingerprints).
"""

from __future__ import annotations

import ctypes.util
import datetime as _dt
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# --------------------------------------------------------------------------- #
# Paths
# --------------------------------------------------------------------------- #

PHASE0_DIR: Path = Path(__file__).resolve().parent
REPO_ROOT: Path = PHASE0_DIR.parent.parent
FIXTURES_DIR: Path = REPO_ROOT / "tests" / "fixtures"
OUT_DIR: Path = PHASE0_DIR / "out"

#: USB vendor id of ZWO (all ASI cameras / EFW / EAF).
ZWO_USB_VID = "03C3"

#: Where the operator should copy the summary report: the hardware-session folder of the project that
#: uses the camera. Set ZWO_HW_SESSIONS_DIR to name it; the default is this repo's own docs folder.
HW_SESSIONS_HINT = os.environ.get("ZWO_HW_SESSIONS_DIR", "docs/dev/hw-sessions")

ZWO_DRIVER_URL = "https://www.zwoastro.com/software/camera-driver/"
ZWO_SDK_URL = "https://www.zwoastro.com/software/"  # "For Developers" section

IS_WINDOWS = sys.platform.startswith("win")
IS_MAC = sys.platform == "darwin"


def _sdk_lib_names() -> list[str]:
    if IS_WINDOWS:
        return ["ASICamera2.dll"]
    if IS_MAC:
        return ["libASICamera2.dylib"]
    return ["libASICamera2.so", "libASICamera2.so.1.42"]


def _sdk_arch_dir() -> str:
    """Sub-folder name used inside the ZWO SDK zip (``ASI SDK/lib/<arch>``)."""
    m = platform.machine().lower()
    if IS_WINDOWS:
        return "x64" if m in ("amd64", "x86_64", "arm64") else "x86"
    if IS_MAC:
        return "mac"
    if m in ("aarch64", "arm64"):
        return "armv8"
    if m.startswith("armv7"):
        return "armv7"
    return "x64"


# --------------------------------------------------------------------------- #
# ZWO SDK library
# --------------------------------------------------------------------------- #


class SdkNotFoundError(RuntimeError):
    """The ASICamera2 shared library could not be located."""


def sdk_library_hint() -> str:
    """Human-readable instructions on how to obtain the SDK library."""
    arch = _sdk_arch_dir()
    name = _sdk_lib_names()[0]
    return (
        f"Download the 'ASI Camera SDK' for your OS from {ZWO_SDK_URL} "
        f"(For Developers), unzip it and point to 'ASI SDK/lib/{arch}/{name}' "
        f"with --sdk-lib <path> or the environment variable ZWO_ASI_LIB."
    )


def find_asi_library(explicit: str | os.PathLike[str] | None = None,
                     mm_path: str | os.PathLike[str] | None = None) -> Path:
    """Return the path of the ASICamera2 library or raise :class:`SdkNotFoundError`.

    Search order:
      1. ``explicit`` (``--sdk-lib``), a file or a folder containing the library;
      2. environment variable ``ZWO_ASI_LIB`` (file or folder);
      3. the Micro-Manager folder (``mm_path``), where the official adapter
         needs a copy anyway;
      4. ``<repo>/third_party`` and ``<repo>/.sdk`` (recursive);
      5. ``$CONDA_PREFIX/Library/bin`` / ``$CONDA_PREFIX/lib`` (pixi env);
      6. ``ctypes.util.find_library('ASICamera2')`` (system paths).
    """
    names = _sdk_lib_names()
    tried: list[str] = []

    def _check(p: Path) -> Path | None:
        if p.is_file():
            return p
        if p.is_dir():
            for n in names:
                c = p / n
                tried.append(str(c))
                if c.is_file():
                    return c
        else:
            tried.append(str(p))
        return None

    if explicit:
        hit = _check(Path(explicit).expanduser())
        if hit:
            return hit.resolve()
        raise SdkNotFoundError(
            f"--sdk-lib {explicit!s} does not exist or does not contain "
            f"{' / '.join(names)}.\n{sdk_library_hint()}"
        )

    candidates: list[Path] = []
    env = os.environ.get("ZWO_ASI_LIB")
    if env:
        candidates.append(Path(env).expanduser())
    if mm_path:
        candidates.append(Path(mm_path))
    for c in candidates:
        hit = _check(c)
        if hit:
            return hit.resolve()

    arch = _sdk_arch_dir()
    for root in (REPO_ROOT / "third_party", REPO_ROOT / ".sdk"):
        if root.is_dir():
            for n in names:
                hits = sorted(root.rglob(n))
                # prefer the matching architecture folder of the SDK zip layout
                hits.sort(key=lambda h: (arch not in h.parts, len(h.parts)))
                for h in hits:
                    return h.resolve()
            tried.append(f"{root}{os.sep}**{os.sep}{names[0]}")

    prefix = os.environ.get("CONDA_PREFIX")
    if prefix:
        for sub in ("Library/bin", "lib", "bin"):
            hit = _check(Path(prefix) / sub)
            if hit:
                return hit.resolve()

    found = ctypes.util.find_library("ASICamera2")
    if found:
        p = Path(found)
        if p.is_file():
            return p.resolve()
        # find_library on Linux returns a soname; ctypes can still load it.
        return p
    tried.append("ctypes.util.find_library('ASICamera2')")

    raise SdkNotFoundError(
        "Could not find the ZWO ASI SDK library "
        f"({' / '.join(names)}).\nTried:\n  - " + "\n  - ".join(tried)
        + f"\n{sdk_library_hint()}"
    )


# --------------------------------------------------------------------------- #
# Micro-Manager folder
# --------------------------------------------------------------------------- #


def find_mm_path(explicit: str | os.PathLike[str] | None = None) -> Path | None:
    """Return the Micro-Manager folder: ``explicit`` or pymmcore-plus' default.

    Returns ``None`` if nothing was given and pymmcore-plus cannot find one
    (or is not installed).
    """
    if explicit:
        return Path(explicit).expanduser().resolve()
    env = os.environ.get("MICROMANAGER_PATH")
    if env and Path(env).is_dir():
        return Path(env).resolve()
    try:
        from pymmcore_plus import find_micromanager  # lazy: optional dependency
    except ImportError:
        return None
    found = find_micromanager()
    return Path(found).resolve() if found else None


@dataclass
class MMPreflight:
    """Result of :func:`preflight_mm_folder`."""

    mm_path: Path | None
    ok: bool
    found: dict[str, str] = field(default_factory=dict)  # role -> path
    missing: list[str] = field(default_factory=list)  # roles
    instructions: list[str] = field(default_factory=list)

    def report(self) -> str:
        lines = [f"Micro-Manager folder: {self.mm_path or '(not found)'}"]
        for role, p in self.found.items():
            lines.append(f"  [ok]      {role:<22} {p}")
        for role in self.missing:
            lines.append(f"  [MISSING] {role}")
        if self.instructions:
            lines.append("")
            lines.append("To fix:")
            lines.extend(f"  {i + 1}. {s}" for i, s in enumerate(self.instructions))
        return "\n".join(lines)


def _mm_requirements() -> dict[str, list[str]]:
    """role -> glob patterns (first match wins) for the current OS."""
    if IS_WINDOWS:
        return {
            "ZWO adapter": ["mmgr_dal_ZWO*.dll"],
            "ASICamera2 (camera SDK)": ["ASICamera2.dll"],
            "EFW_filter (wheel SDK)": ["EFW_filter.dll"],
        }
    if IS_MAC:
        return {
            "ZWO adapter": ["libmmgr_dal_ZWO*"],
            "ASICamera2 (camera SDK)": ["libASICamera2*.dylib"],
            "EFW_filter (wheel SDK)": ["libEFWFilter*.dylib"],
        }
    return {
        "ZWO adapter": ["libmmgr_dal_ZWO*"],
        "ASICamera2 (camera SDK)": ["libASICamera2.so*"],
        "EFW_filter (wheel SDK)": ["libEFWFilter.so*"],
    }


def preflight_mm_folder(mm_path: Path | None,
                        sdk_lib: Path | None = None) -> MMPreflight:
    """Check that ``mm_path`` can load the official ZWO adapter.

    The official adapter (``mmgr_dal_ZWO``) links against ``ASICamera2`` *and*
    ``EFW_filter``; Windows refuses to load it if either is missing from the
    Micro-Manager folder (the error then looks like "adapter not found").
    """
    pf = MMPreflight(mm_path=mm_path, ok=False)
    if mm_path is None or not mm_path.is_dir():
        pf.missing = list(_mm_requirements())
        pf.instructions.append(
            "Install Micro-Manager (nightly) with pymmcore-plus: "
            "`pixi run -e hw mmcore install` (or `mmcore install --dest <dir>`), "
            "then pass --mm-path <dir> if it is not in the default location."
        )
        if mm_path is not None:
            pf.instructions.insert(0, f"Folder does not exist: {mm_path}")
        return pf

    for role, patterns in _mm_requirements().items():
        hit = None
        for pat in patterns:
            hits = sorted(mm_path.glob(pat))
            if hits:
                hit = hits[0]
                break
        if hit:
            pf.found[role] = str(hit)
        else:
            pf.missing.append(role)

    arch = _sdk_arch_dir()
    for role in pf.missing:
        if role.startswith("ZWO adapter"):
            pf.instructions.append(
                "The ZWO device adapter is not in this Micro-Manager build. "
                "Use a recent Windows nightly (`mmcore install`), or copy "
                "mmgr_dal_ZWO.dll from a full Micro-Manager 2.0 nightly "
                "installer into " + str(mm_path)
            )
        elif role.startswith("ASICamera2"):
            src = str(sdk_lib) if sdk_lib else f"<ASI SDK zip>/ASI SDK/lib/{arch}/{_sdk_lib_names()[0]}"
            pf.instructions.append(f"Copy {src}  ->  {mm_path}{os.sep}")
        elif role.startswith("EFW_filter"):
            pf.instructions.append(
                "Copy EFW_filter.dll (64-bit) from the ZWO 'EFW SDK' "
                f"({ZWO_SDK_URL}, For Developers -> EFW SDK, lib/{arch}/) into "
                f"{mm_path}{os.sep}. The adapter needs it even without a filter wheel."
            )
    pf.ok = not pf.missing
    return pf


# --------------------------------------------------------------------------- #
# Diagnostics
# --------------------------------------------------------------------------- #


def usb_diagnostics(timeout_s: float = 90.0) -> str:
    """Return a short text describing ZWO USB devices seen by the OS."""
    try:
        if IS_WINDOWS:
            ps = shutil.which("powershell") or shutil.which("pwsh")
            if not ps:
                return "(powershell not found; check Device Manager for VID_03C3 devices)"
            # Win32_PnPEntity also gives ConfigManagerErrorCode (28 = no driver).
            cmd = [
                ps, "-NoProfile", "-NonInteractive", "-Command",
                "Get-CimInstance Win32_PnPEntity -Filter "
                f"\"DeviceID LIKE '%VID_{ZWO_USB_VID}%'\" | Format-Table -AutoSize "
                "Status,ConfigManagerErrorCode,PNPClass,Name,DeviceID | Out-String -Width 200",
            ]
            print("  (querying Windows for ZWO USB devices, can take ~20 s ...)", flush=True)
            out = subprocess.run(cmd, capture_output=True, text=True,
                                 timeout=timeout_s).stdout.strip()
            if not out:
                return (f"No USB device with VID_{ZWO_USB_VID} is present. Check the "
                        "USB3 cable / 12 V power and try another port.")
            hint = ""
            if re.search(r"^\s*\S+\s+28\s", out, re.M):
                hint = (f"\n-> ConfigManagerErrorCode 28 = no driver installed. Install the "
                        f"ZWO camera driver: {ZWO_DRIVER_URL}")
            elif "Error" in out or "Unknown" in out or "Degraded" in out:
                hint = (f"\n-> Status not 'OK': (re)install the ZWO camera driver "
                        f"({ZWO_DRIVER_URL}), replug the camera.")
            return out + hint
        if IS_MAC:
            out = subprocess.run(["system_profiler", "SPUSBDataType"],
                                 capture_output=True, text=True,
                                 timeout=timeout_s).stdout
            lines = [ln.strip() for ln in out.splitlines() if "ZWO" in ln or "0x03c3" in ln]
            return "\n".join(lines) or "No ZWO USB device found by system_profiler."
        lines: list[str] = []
        lsusb = shutil.which("lsusb")
        if lsusb:
            out = subprocess.run([lsusb, "-d", f"{ZWO_USB_VID.lower()}:"],
                                 capture_output=True, text=True,
                                 timeout=timeout_s).stdout.strip()
            lines.append(out or "lsusb: no ZWO (03c3) device.")
        mb = linux_usbfs_memory_mb()
        if mb is not None:
            lines.append(f"usbfs_memory_mb = {mb}"
                         + ("  (TOO LOW: raise to >= 200, see README)" if mb < 200 else ""))
        if not Path("/etc/udev/rules.d/asi.rules").exists():
            lines.append("No /etc/udev/rules.d/asi.rules: non-root access will fail "
                         "(install asi.rules from the SDK).")
        return "\n".join(lines)
    except (OSError, subprocess.SubprocessError) as exc:  # diagnostics must never crash
        return f"(USB diagnostics failed: {exc})"


def linux_usbfs_memory_mb() -> int | None:
    """Return the Linux usbfs memory limit in MB (None if not Linux / unknown)."""
    p = Path("/sys/module/usbcore/parameters/usbfs_memory_mb")
    try:
        return int(p.read_text().strip())
    except (OSError, ValueError):
        return None


def no_camera_message(mm: bool) -> str:
    via = "Micro-Manager's ZWO adapter" if mm else "the ASI SDK"
    return (
        f"No ZWO ASI camera was found by {via}.\n"
        "Checklist:\n"
        f"  * ZWO camera driver installed ({ZWO_DRIVER_URL}) and Device Manager shows "
        "the camera with Status OK (PowerShell: "
        f"Get-PnpDevice | ? InstanceId -match 'VID_{ZWO_USB_VID}')\n"
        "  * USB3 cable in a USB3 port (blue), 12 V supply connected for the cooler\n"
        "  * no other program (ASICap, SharpCap, NINA, another Micro-Manager / Python "
        "session) holds the camera\n"
        "OS view of ZWO USB devices:\n" + usb_diagnostics()
    )


# --------------------------------------------------------------------------- #
# Output helpers
# --------------------------------------------------------------------------- #


def timestamp() -> str:
    """Local timestamp used for output folders, e.g. ``20261218-142233``."""
    return _dt.datetime.now().strftime("%Y%m%d-%H%M%S")


def iso_now() -> str:
    return _dt.datetime.now().astimezone().isoformat(timespec="seconds")


def _json_default(o: Any) -> Any:
    try:
        import numpy as np  # local: keep this module importable without numpy
        if isinstance(o, np.generic):
            return o.item()
        if isinstance(o, np.ndarray):
            return o.tolist()
    except ImportError:
        pass
    if isinstance(o, Path):
        return str(o)
    if isinstance(o, (set, tuple)):
        return list(o)
    if isinstance(o, bytes):
        return o.decode(errors="replace")
    raise TypeError(f"not JSON serialisable: {type(o).__name__}")


def write_json(path: Path, data: Any) -> Path:
    """Write ``data`` as pretty, stable JSON (UTF-8, trailing newline)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False,
                               default=_json_default) + "\n", encoding="utf-8")
    return path


def public_path(path: str | os.PathLike[str] | None) -> str | None:
    """A path that is safe to commit: no user name, no local folders.

    Inside a ZWO SDK tree: relative to it ("ASI SDK/lib/x64/ASICamera2.dll").
    Inside this repository: relative to the repository. Otherwise: the last
    folder and the file name ("<...>/Micro-Manager_2.0.3_20261216/ASICamera2.dll").
    """
    if path is None:
        return None
    parts = Path(path).parts
    for i, part in enumerate(parts):
        if part.lower() in ("asi sdk", "asi_camera_sdk", "asi_windows_sdk", "asi_linux_mac_sdk"):
            return "/".join(parts[i:])
    repo = Path(__file__).resolve().parents[2]
    try:
        return Path(path).resolve().relative_to(repo).as_posix()
    except (ValueError, OSError):
        pass
    return "<...>/" + "/".join(parts[-2:]) if len(parts) > 1 else str(path)


def public_args(args: Any) -> dict[str, Any]:
    """vars(args) with every path-like value passed through public_path()."""
    out: dict[str, Any] = {}
    for k, v in vars(args).items():
        if isinstance(v, Path) or (isinstance(v, str) and ("/" in v or "\\" in v)):
            out[k] = public_path(v)
        else:
            out[k] = v
    return out


def file_fingerprint(path: str | os.PathLike[str]) -> dict[str, Any]:
    """Size, mtime and short sha256 of a file (to record which DLL was used)."""
    p = Path(path)
    try:
        st = p.stat()
    except OSError:
        return {"path": public_path(p), "exists": False}
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return {
        "path": public_path(p),
        "size": st.st_size,
        "mtime": _dt.datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds"),
        "sha256_16": h.hexdigest()[:16],
    }


def host_info() -> dict[str, Any]:
    return {
        "hostname_redacted": True,
        "os": platform.platform(),
        "machine": platform.machine(),
        "python": sys.version.split()[0],
        "cpu_count": os.cpu_count(),
    }


def md_table(header: Iterable[str], rows: Iterable[Iterable[Any]]) -> str:
    """Render a GitHub-flavoured markdown table."""
    header = list(header)
    out = ["| " + " | ".join(header) + " |",
           "|" + "|".join("---" for _ in header) + "|"]
    for r in rows:
        out.append("| " + " | ".join("" if v is None else str(v) for v in r) + " |")
    return "\n".join(out)


if __name__ == "__main__":  # quick manual check: python sdk_path.py
    print(f"repo root : {REPO_ROOT}")
    try:
        print(f"ASI SDK   : {find_asi_library()}")
    except SdkNotFoundError as e:
        print(f"ASI SDK   : not found\n{e}")
    mm = find_mm_path()
    print(preflight_mm_folder(mm).report())
    print("USB:\n" + usb_diagnostics())
