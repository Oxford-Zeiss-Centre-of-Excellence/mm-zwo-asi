#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026, the zwo-asi-microscopy contributors
"""Set up the operating system for a ZWO ASI camera.

    pixi run install-driver          # picks the right sub-command for this OS
    pixi run install-driver-check    # report only, changes nothing

Sub-commands
------------
windows   Download the pinned ZWO camera driver installer, verify its SHA256
          and Authenticode signature (signer + certificate thumbprint), then
          launch it *interactively*: you click through UAC and the driver-trust
          prompt yourself. Nothing is installed silently.
          --from <exe> uses an installer you downloaded yourself (e.g. when
          ZWO's URL has moved on to a newer driver): the hash pin is skipped
          but the Authenticode signer and certificate thumbprint must match.
linux     No kernel driver is needed. Installs ZWO's udev rule (camera access
          without root; it also raises usbfs_memory_mb to 200 whenever a ZWO
          camera is plugged in) and raises usbfs_memory_mb to 200 right now.
          Shows every sudo command and asks before running it.
          --print-only just prints the commands.
macos     Nothing to install; checks that the camera enumerates.

--check   Report the current state on any OS and change nothing.

Standard library only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shlex
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CACHE = Path(os.environ.get("ZWO_CACHE_DIR") or REPO / ".cache" / "zwo")
ZWO_VID = "03C3"
USBFS_MB = 200

# --- Windows driver pin. To bump: docs/dev/build-system.md ("Bumping the driver pin").
WIN_DRIVER = {
    "version": "3.29.0.0",
    "url": "https://dl.zwoastro.com/software?app=AsiCameraDriver&platform=windows86&region=Overseas",
    "file": "ZWO_ASI_Cameras_driver_Setup_V3.29.0.0.exe",
    "sha256": "3b6086a1b0e89fe5f4b5b5b947f2a35fb093b44e577e8b93d3f53f3deff4f72e",
    "signer": "SUZHOU ZWO CO., LTD.",
    "thumbprint": "E92FD41FE9C169039F386E5D95483C0E0AEAE8AC",
}

UDEV_RULE_SRC = REPO / "packaging" / "linux" / "asi.rules"
UDEV_RULE_DST = Path("/etc/udev/rules.d/99-zwo-asi.rules")
USBFS_PARAM = Path("/sys/module/usbcore/parameters/usbfs_memory_mb")

BUMP_HINT = ("If ZWO published a new driver on purpose, review it and update WIN_DRIVER in "
             "tools/install_driver.py (see docs/dev/build-system.md, 'Bumping the driver pin').")


def say(msg: str = "") -> None:
    enc = getattr(sys.stdout, "encoding", None) or "utf-8"
    print(msg.encode(enc, "replace").decode(enc), flush=True)  # e.g. a cp1252 console


def run(cmd: list[str], check: bool = False) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", check=check)


def powershell(script: str) -> str:
    # UTF-8 out: the ZWO certificate subject is not plain ASCII.
    script = "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; " + script
    r = run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script])
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or f"powershell exited {r.returncode}")
    return r.stdout.strip()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# --------------------------------------------------------------------------- #
# Windows
# --------------------------------------------------------------------------- #


def win_devices() -> list[dict]:
    out = powershell(
        f"Get-PnpDevice | Where-Object {{ $_.InstanceId -match 'VID_{ZWO_VID}' }} | "
        "Select-Object FriendlyName, InstanceId, Status, Present | ConvertTo-Json -Compress")
    if not out:
        return []
    data = json.loads(out)
    return data if isinstance(data, list) else [data]


def win_report() -> bool:
    devs = win_devices()
    if not devs:
        say(f"No USB device with VID {ZWO_VID} known to Windows. Plug the camera into a USB 3 port "
            "(not a hub) and run this again.")
        return False
    ok = True
    for d in devs:
        status = d.get("Status") or "?"
        present = d.get("Present")
        say(f"  {status:8s} {d.get('FriendlyName')}  [{d.get('InstanceId')}]"
            + ("" if present in (None, True) else "  (not plugged in now)"))
        if present in (None, True) and status != "OK":
            ok = False
    if not ok:
        say("A ZWO device is present but not 'OK'. If the driver was just installed, unplug and replug "
            "the camera. Status 'Error' with code 28 means no driver.")
    return ok


def win_verify_signature(exe: Path) -> None:
    out = powershell(
        f"$s = Get-AuthenticodeSignature -LiteralPath '{exe}'; "
        "[pscustomobject]@{Status=$s.Status.ToString(); Subject=$s.SignerCertificate.Subject; "
        "Thumbprint=$s.SignerCertificate.Thumbprint} | ConvertTo-Json -Compress")
    sig = json.loads(out)
    problems = []
    if sig.get("Status") != "Valid":
        problems.append(f"signature status is {sig.get('Status')!r}, not 'Valid'")
    if WIN_DRIVER["signer"] not in (sig.get("Subject") or ""):
        problems.append(f"signer {sig.get('Subject')!r} is not {WIN_DRIVER['signer']!r}")
    if (sig.get("Thumbprint") or "").upper() != WIN_DRIVER["thumbprint"]:
        problems.append(f"certificate thumbprint {sig.get('Thumbprint')} != pinned {WIN_DRIVER['thumbprint']}")
    if problems:
        raise SystemExit("REFUSING to run the installer: " + "; ".join(problems) + ". " + BUMP_HINT)
    say(f"  signature: Valid, {sig['Subject']}, thumbprint {sig['Thumbprint']}")


def win_obtain_installer(from_file: Path | None = None) -> Path:
    if from_file is not None:
        exe = from_file.resolve()
        if not exe.is_file():
            raise SystemExit(f"--from: {exe} not found")
        say(f"  using {exe} (sha256 {sha256_file(exe)}; not pinned, the signature check decides)")
        return exe
    exe = CACHE / WIN_DRIVER["file"]
    if not exe.is_file():
        CACHE.mkdir(parents=True, exist_ok=True)
        say(f"downloading ZWO camera driver {WIN_DRIVER['version']} ...")
        req = urllib.request.Request(WIN_DRIVER["url"], headers={"User-Agent": "zwo-asi-microscopy-install-driver"})
        tmp = exe.with_suffix(".part")
        with urllib.request.urlopen(req, timeout=300) as r, tmp.open("wb") as f:
            shutil.copyfileobj(r, f, 1 << 20)
        tmp.replace(exe)
    got = sha256_file(exe)
    if got != WIN_DRIVER["sha256"]:
        bad = exe.with_suffix(".rejected")
        exe.replace(bad)
        raise SystemExit(f"REFUSING: {exe.name} sha256 {got} != pinned {WIN_DRIVER['sha256']} "
                         f"(moved to {bad.name}). ZWO's URL always serves the latest driver.\n"
                         "Download the driver yourself from https://www.zwoastro.com/software/camera-driver/ "
                         "and run:\n    pixi run python tools/install_driver.py windows --from <downloaded .exe>\n"
                         "(the ZWO signature is still checked). " + BUMP_HINT)
    say(f"  sha256 ok: {got}")
    return exe


def cmd_windows(args: argparse.Namespace) -> int:
    say("ZWO devices before:")
    already_ok = win_report()
    if args.check:
        return 0 if already_ok else 1
    exe = win_obtain_installer(args.from_file)
    win_verify_signature(exe)
    say("\nLaunching the installer. Approve the UAC prompt and the driver-trust prompt yourself;")
    say("finish the wizard, then come back here.")
    powershell(f"Start-Process -FilePath '{exe}' -Wait")
    say("\nZWO devices after (unplug + replug the camera if it is not 'OK' yet):")
    return 0 if win_report() else 1


# --------------------------------------------------------------------------- #
# Linux
# --------------------------------------------------------------------------- #


def linux_usbfs() -> int | None:
    try:
        return int(USBFS_PARAM.read_text().strip())
    except (OSError, ValueError):
        return None


def linux_report() -> bool:
    ok = True
    mb = linux_usbfs()
    if mb is None:
        say(f"  usbfs_memory_mb: unreadable ({USBFS_PARAM})")
        ok = False
    else:
        good = mb == 0 or mb >= USBFS_MB  # 0 means "no limit"
        say(f"  usbfs_memory_mb: {mb}  ({'ok' if good else f'too low, need >= {USBFS_MB}'})")
        ok &= good
    has_rule = UDEV_RULE_DST.is_file() or any(Path(p).is_file() for p in
                                              ("/etc/udev/rules.d/asi.rules", "/lib/udev/rules.d/asi.rules"))
    say(f"  udev rule: {'installed' if has_rule else 'missing'}")
    ok &= has_rule
    if shutil.which("lsusb"):
        r = run(["lsusb", "-d", f"{ZWO_VID.lower()}:"])
        say("  lsusb: " + (r.stdout.strip() or "no ZWO device connected"))
    else:
        say("  lsusb: not installed (apt install usbutils)")
    return ok


def linux_commands() -> list[list[str]]:
    rule_lf = CACHE / "asi.rules"
    return [
        ["install", "-D", "-m", "0644", str(rule_lf), str(UDEV_RULE_DST)],
        ["udevadm", "control", "--reload-rules"],
        ["udevadm", "trigger", "--subsystem-match=usb", f"--attr-match=idVendor={ZWO_VID.lower()}"],
        ["sh", "-c", f"echo {USBFS_MB} > {USBFS_PARAM}"],
    ]


def cmd_linux(args: argparse.Namespace) -> int:
    say("Current state:")
    ok = linux_report()
    if args.check:
        return 0 if ok else 1
    # Stage the files with LF endings in the cache, then copy them with sudo.
    CACHE.mkdir(parents=True, exist_ok=True)
    (CACHE / "asi.rules").write_text(UDEV_RULE_SRC.read_text().replace("\r\n", "\n"))
    cmds = [["sudo", *c] for c in linux_commands()]
    say("\nThese commands set up the camera (udev rule, and usbfs_memory_mb right now):")
    for c in cmds:
        say("  " + shlex.join(c))
    say("\nAfter a reboot the udev rule raises usbfs_memory_mb again whenever a ZWO camera is plugged\n"
        "in, so no boot setting is needed. Alternative (not done here): add\n"
        f"usbcore.usbfs_memory_mb={USBFS_MB} to the kernel command line, e.g. in GRUB_CMDLINE_LINUX_DEFAULT.")
    if args.print_only:
        return 0
    if input("\nRun them now with sudo? [y/N] ").strip().lower() not in ("y", "yes"):
        say("Nothing changed.")
        return 1
    for c in cmds:
        say("$ " + shlex.join(c))
        if subprocess.run(c).returncode != 0:
            say("command failed; stopping.")
            return 1
    say("\nDone. Replug the camera. State now:")
    return 0 if linux_report() else 1


# --------------------------------------------------------------------------- #
# macOS
# --------------------------------------------------------------------------- #


def cmd_macos(args: argparse.Namespace) -> int:
    say("macOS needs no driver for ZWO cameras (the SDK talks to the camera through libusb).")
    r = run(["system_profiler", "SPUSBDataType"])
    lines = [ln.strip() for ln in r.stdout.splitlines() if "zwo" in ln.lower() or "asi" in ln.lower()]
    if not lines:
        r = run(["ioreg", "-p", "IOUSB", "-l"])
        lines = [ln.strip() for ln in r.stdout.splitlines() if f"0x{ZWO_VID.lower()}" in ln.lower()
                 or '"idVendor" = 963' in ln]
    if lines:
        say("ZWO device found:\n  " + "\n  ".join(lines[:6]))
        return 0
    say("No ZWO device found. Use a USB 3 port or a powered hub; some USB-C adapters do not work.")
    return 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("os", nargs="?", choices=["windows", "linux", "macos"], help="default: this OS")
    ap.add_argument("--check", action="store_true", help="report only, change nothing")
    ap.add_argument("--print-only", action="store_true", help="linux: print the sudo commands and exit")
    ap.add_argument("--from", dest="from_file", type=Path, default=None,
                    help="windows: use this installer instead of downloading the pinned one "
                         "(signature still verified)")
    args = ap.parse_args(argv)
    target = args.os or ("windows" if sys.platform.startswith("win") else
                         "macos" if sys.platform == "darwin" else "linux")
    here = "windows" if sys.platform.startswith("win") else "macos" if sys.platform == "darwin" else "linux"
    if target != here:
        ap.error(f"'{target}' must run on {target}; this is {here}")
    return {"windows": cmd_windows, "linux": cmd_linux, "macos": cmd_macos}[target](args)


if __name__ == "__main__":
    sys.exit(main())
