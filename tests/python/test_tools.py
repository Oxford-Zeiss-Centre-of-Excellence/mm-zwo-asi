# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026, the zwo-asi-microscopy contributors
"""Tests of the helper scripts: no network, no camera, no installer is run.

- third_party/fetch_sdk.py   pins, mirror URL, hash checks (synthetic archives)
- tools/install_driver.py    --check / --print-only change nothing; refusals
- tools/phase0/sdk_path.py   metadata records no local paths (regression)
"""

from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import re
import sys
import tarfile
import zipfile
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parents[2]


def _load(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod  # dataclasses look their module up here
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


fetch_sdk = _load("fetch_sdk", REPO / "third_party" / "fetch_sdk.py")
install_driver = _load("install_driver", REPO / "tools" / "install_driver.py")
sys.path.insert(0, str(REPO / "tools" / "phase0"))
sdk_path = _load("sdk_path", REPO / "tools" / "phase0" / "sdk_path.py")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# --------------------------------------------------------------------------- #
# fetch_sdk.py
# --------------------------------------------------------------------------- #

HEADER = (REPO / "third_party" / "zwo_sdk_include" / "ASICamera2.h").read_bytes()


def _zip(members: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in members.items():
            z.writestr(name, data)
    return buf.getvalue()


def _tar_bz2(members: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:bz2") as t:
        for name, data in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            t.addfile(info, io.BytesIO(data))
    return buf.getvalue()


@pytest.fixture()
def fake_sdk(tmp_path, monkeypatch):
    """A synthetic all-platform SDK zip, pinned in a copy of CAMERA_SDK."""
    pin = json.loads(json.dumps(fetch_sdk.CAMERA_SDK))  # deep copy
    win_files = {m: f"windows {out}".encode() for m, out in fetch_sdk.CAMERA_FILES["win-64"][1]}
    win_files["ASI SDK/include/ASICamera2.h"] = HEADER
    lin_files = {m: f"linux {out}".encode() for m, out in fetch_sdk.CAMERA_FILES["linux-64"][1]}
    lin_files["ASI_linux_mac_SDK_V1.42/include/ASICamera2.h"] = HEADER
    inner_win, inner_lin = _zip(win_files), _tar_bz2(lin_files)
    outer = _zip({pin["inner"]["windows"]["member"]: inner_win, pin["inner"]["linux_mac"]["member"]: inner_lin})
    pin["inner"]["windows"]["sha256"] = _sha(inner_win)
    pin["inner"]["linux_mac"]["sha256"] = _sha(inner_lin)
    pin["sha256"] = _sha(outer)
    archive = tmp_path / "downloads" / pin["file"]
    archive.parent.mkdir()
    archive.write_bytes(outer)
    monkeypatch.setattr(fetch_sdk, "CAMERA_SDK", pin)
    monkeypatch.setenv("ZWO_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.delenv("ZWO_DEPS_REPO", raising=False)
    monkeypatch.delenv("GITHUB_REPOSITORY", raising=False)

    def no_network(url, target):
        raise AssertionError(f"tried to download {url}")

    monkeypatch.setattr(fetch_sdk, "download", no_network)
    return SimpleNamespace(pin=pin, archive=archive, outer=outer, out=tmp_path / "out")


def test_fetch_sdk_installs_windows_files_from_a_local_zip(fake_sdk):
    assert fetch_sdk.main(["--platform", "win-64", "--from", str(fake_sdk.archive), "--out", str(fake_sdk.out)]) == 0
    names = {p.name for p in fake_sdk.out.iterdir()}
    assert names == {"ASICamera2.dll", "ASICamera2.lib", "ZWO_SDK_LICENSE.txt", "ASICamera2.h", "sdk_manifest.json"}
    assert (fake_sdk.out / "ASICamera2.dll").read_bytes() == b"windows ASICamera2.dll"
    manifest = json.loads((fake_sdk.out / "sdk_manifest.json").read_text(encoding="utf-8"))
    assert manifest["platform"] == "win-64"
    assert manifest["camera_sdk"]["files"]["ASICamera2.dll"] == _sha(b"windows ASICamera2.dll")


def test_fetch_sdk_linux_tarball_and_unversioned_link(fake_sdk):
    assert fetch_sdk.main(["--platform", "linux-64", "--from", str(fake_sdk.archive), "--out", str(fake_sdk.out)]) == 0
    link = fake_sdk.out / "libASICamera2.so"
    assert link.read_bytes() == b"linux libASICamera2.so.1.42"  # a symlink, or a copy without symlink rights
    assert (fake_sdk.out / "asi.rules").is_file()


def test_fetch_sdk_refuses_a_changed_inner_archive(fake_sdk):
    fake_sdk.pin["inner"]["windows"]["sha256"] = "0" * 64
    with pytest.raises(SystemExit, match="Refusing to use it"):
        fetch_sdk.main(["--platform", "win-64", "--from", str(fake_sdk.archive), "--out", str(fake_sdk.out)])
    assert not (fake_sdk.out / "ASICamera2.dll").exists()


def test_fetch_sdk_accepts_a_republished_outer_zip_with_a_warning(fake_sdk, capsys):
    fake_sdk.pin["sha256"] = "0" * 64  # ZWO re-zipped the bundle, the inner archive is unchanged
    assert fetch_sdk.main(["--platform", "win-64", "--from", str(fake_sdk.archive), "--out", str(fake_sdk.out)]) == 0
    assert "differs from the pin" in capsys.readouterr().err


def test_fetch_sdk_mirror_url_is_built_from_the_pin(fake_sdk, monkeypatch):
    urls: list[str] = []

    def fake_download(url, target):
        urls.append(url)
        target.write_bytes(fake_sdk.outer)
        return True

    monkeypatch.setattr(fetch_sdk, "download", fake_download)
    monkeypatch.setenv("ZWO_DEPS_REPO", "example-org/zwo-asi-microscopy")
    path = fetch_sdk.obtain(fake_sdk.pin, None)
    assert urls == ["https://github.com/example-org/zwo-asi-microscopy/releases/download/deps-asi-sdk-1.42/ASI_Camera_SDK.zip"]
    assert path.name == "1.42-ASI_Camera_SDK.zip" and fetch_sdk.sha256_file(path) == fake_sdk.pin["sha256"]
    # second call: served from the cache, no download
    monkeypatch.setattr(fetch_sdk, "download", lambda url, target: pytest.fail("downloaded again"))
    assert fetch_sdk.obtain(fake_sdk.pin, None) == path


def test_fetch_sdk_falls_back_to_zwo_when_the_mirror_differs(fake_sdk, monkeypatch):
    urls: list[str] = []

    def fake_download(url, target):
        urls.append(url)
        target.write_bytes(b"not the pinned archive" if "github.com" in url else fake_sdk.outer)
        return True

    monkeypatch.setattr(fetch_sdk, "download", fake_download)
    monkeypatch.setenv("GITHUB_REPOSITORY", "example-org/zwo-asi-microscopy")
    fetch_sdk.obtain(fake_sdk.pin, None)
    assert [u.split("/")[2] for u in urls] == ["github.com", "dl.zwoastro.com"]


def test_fetch_sdk_unknown_platform_exits_2(fake_sdk):
    assert fetch_sdk.main(["--platform", "linux-aarch64", "--out", str(fake_sdk.out)]) == 2


def test_fetch_sdk_pins_are_well_formed_and_documented():
    page = (REPO / "docs" / "dev" / "build-system.md").read_text(encoding="utf-8")
    for sdk in (fetch_sdk.CAMERA_SDK, fetch_sdk.EFW_SDK):
        hashes = [sdk["sha256"], *(i["sha256"] for i in sdk["inner"].values())]
        assert all(re.fullmatch(r"[0-9a-f]{64}", h) for h in hashes), sdk["name"]
        assert sdk["mirror_tag"].endswith(sdk["version"])
        assert sdk["url"].startswith("https://dl.zwoastro.com/")
    assert f"`{fetch_sdk.CAMERA_SDK['sha256'][:8]}…`" in page
    assert f"{fetch_sdk.CAMERA_SDK['version']}, outer zip" in page
    for _, files in fetch_sdk.CAMERA_FILES.values():  # every platform ships the licence and the header
        assert {"ZWO_SDK_LICENSE.txt", "ASICamera2.h"} <= {out for _, out in files}


# --------------------------------------------------------------------------- #
# install_driver.py
# --------------------------------------------------------------------------- #

DEVICE_OK = json.dumps({"FriendlyName": "ZWO ASI6200MM Pro Camera", "InstanceId": "USB\\VID_03C3&PID_620B\\X",
                        "Status": "OK", "Present": True})


@pytest.fixture()
def fake_windows(tmp_path, monkeypatch):
    """install_driver with PowerShell replaced: records every script, launches nothing."""
    scripts: list[str] = []
    state = {"signature": {"Status": "Valid", "Subject": "CN=SUZHOU ZWO CO., LTD., O=SUZHOU ZWO CO., LTD.",
                           "Thumbprint": install_driver.WIN_DRIVER["thumbprint"]}}

    def fake_powershell(script: str) -> str:
        scripts.append(script)
        if "Get-PnpDevice" in script:
            return DEVICE_OK
        if "Get-AuthenticodeSignature" in script:
            return json.dumps(state["signature"])
        if "Start-Process" in script:
            return ""
        raise AssertionError(script)

    monkeypatch.setattr(install_driver, "powershell", fake_powershell)
    monkeypatch.setattr(install_driver, "CACHE", tmp_path / "cache")

    def no_network(*a, **k):
        raise AssertionError("tried to download")

    monkeypatch.setattr(install_driver.urllib.request, "urlopen", no_network)
    launched = lambda: [s for s in scripts if "Start-Process" in s]  # noqa: E731
    return SimpleNamespace(scripts=scripts, state=state, launched=launched, tmp=tmp_path)


def _args(**kw) -> SimpleNamespace:
    return SimpleNamespace(**{"check": False, "print_only": False, "from_file": None, **kw})


def test_driver_check_reports_and_changes_nothing(fake_windows, capsys):
    assert install_driver.cmd_windows(_args(check=True)) == 0
    assert "OK       ZWO ASI6200MM Pro Camera" in capsys.readouterr().out
    assert [s for s in fake_windows.scripts if "Get-PnpDevice" not in s] == []  # no download, no installer


def test_driver_refuses_an_installer_with_the_wrong_hash(fake_windows):
    cached = fake_windows.tmp / "cache" / install_driver.WIN_DRIVER["file"]
    cached.parent.mkdir()
    cached.write_bytes(b"something else")
    with pytest.raises(SystemExit, match="REFUSING"):
        install_driver.cmd_windows(_args())
    assert not cached.exists() and cached.with_suffix(".rejected").exists()
    assert fake_windows.launched() == []


@pytest.mark.parametrize("field, value", [("Status", "HashMismatch"), ("Subject", "CN=Somebody Else"),
                                          ("Thumbprint", "0" * 40)])
def test_driver_refuses_a_wrong_signature(fake_windows, field, value):
    exe = fake_windows.tmp / "ZWO_ASI_Cameras_driver_Setup_V9.9.exe"
    exe.write_bytes(b"installer")
    fake_windows.state["signature"][field] = value
    with pytest.raises(SystemExit, match="REFUSING to run the installer"):
        install_driver.cmd_windows(_args(from_file=exe))
    assert fake_windows.launched() == []


def test_driver_launches_interactively_after_both_checks(fake_windows):
    exe = fake_windows.tmp / "ZWO_ASI_Cameras_driver_Setup_V9.9.exe"
    exe.write_bytes(b"installer")
    assert install_driver.cmd_windows(_args(from_file=exe)) == 0
    (launch,) = fake_windows.launched()
    assert "-Wait" in launch
    # never silent: no installer switches, so the user sees UAC and the wizard
    assert not re.search(r"-ArgumentList|/S\b|/SILENT|/VERYSILENT|/quiet", launch, re.I)


def test_driver_linux_print_only_runs_nothing(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(install_driver, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(install_driver, "linux_report", lambda: False)
    monkeypatch.setattr("builtins.input", lambda *a: pytest.fail("asked a question"))
    monkeypatch.setattr(install_driver.subprocess, "run", lambda *a, **k: pytest.fail(f"ran {a}"))
    assert install_driver.cmd_linux(_args(print_only=True)) == 0
    out = capsys.readouterr().out
    # (paths as this OS prints them: the tool itself only runs on Linux)
    assert "sudo install -D -m 0644" in out and str(install_driver.UDEV_RULE_DST) in out
    assert f"echo 200 > {install_driver.USBFS_PARAM}" in out
    assert "sudo udevadm control --reload-rules" in out
    assert "\r" not in (tmp_path / "cache" / "asi.rules").read_text()  # staged with LF endings


def test_driver_linux_check_runs_nothing(monkeypatch):
    monkeypatch.setattr(install_driver, "linux_report", lambda: True)
    monkeypatch.setattr(install_driver.subprocess, "run", lambda *a, **k: pytest.fail(f"ran {a}"))
    assert install_driver.cmd_linux(_args(check=True)) == 0


def test_driver_refuses_another_os():
    other = "linux" if sys.platform.startswith("win") else "windows"
    with pytest.raises(SystemExit):
        install_driver.main([other, "--check"])


def test_driver_pin_is_well_formed():
    pin = install_driver.WIN_DRIVER
    assert re.fullmatch(r"[0-9a-f]{64}", pin["sha256"])
    assert re.fullmatch(r"[0-9A-F]{40}", pin["thumbprint"])
    assert pin["version"] in pin["file"]
    assert pin["url"].startswith("https://dl.zwoastro.com/")
    page = (REPO / "docs" / "dev" / "build-system.md").read_text(encoding="utf-8")
    assert f"V{pin['version']}, SHA256 `{pin['sha256'][:8]}…`, signer thumbprint `{pin['thumbprint'][:8]}…`" in page


# --------------------------------------------------------------------------- #
# metadata: no local paths (tools/phase0/sdk_path.py, committed fixtures)
# --------------------------------------------------------------------------- #

# a drive path (except generic ones: Program Files, Windows, placeholders) or a home folder
LOCAL_PATH = re.compile(r"\b[A-Za-z]:[\\/](?![\\/])(?!Program Files|Windows\b|MM\b|path\b)|/home/\w|/Users/\w")


def test_public_path_never_returns_a_local_folder(tmp_path):
    inside_repo = REPO / "tests" / "fixtures"
    assert sdk_path.public_path(inside_repo) == "tests/fixtures"
    downloaded = (r"C:\Users\someone\Downloads\ASI SDK\lib\x64\ASICamera2.dll" if sys.platform.startswith("win")
                  else "/home/someone/Downloads/ASI SDK/lib/x64/ASICamera2.dll")
    assert sdk_path.public_path(downloaded) == "ASI SDK/lib/x64/ASICamera2.dll"
    outside = sdk_path.public_path(tmp_path / "Micro-Manager-2.0" / "ASICamera2.dll")
    assert outside == "<...>/Micro-Manager-2.0/ASICamera2.dll"
    args = SimpleNamespace(out_root=inside_repo, sdk_lib=str(tmp_path / "x" / "y.dll"), camera_index=0)
    rec = sdk_path.public_args(args)
    assert rec == {"out_root": "tests/fixtures", "sdk_lib": "<...>/x/y.dll", "camera_index": 0}


def test_committed_metadata_and_tools_have_no_local_paths():
    files = [*REPO.glob("tests/fixtures/**/*.json"), *REPO.glob("docs/dev/hw-sessions/*.md"),
             *REPO.glob("tools/*.py"), *REPO.glob("tools/phase0/*.py"), *REPO.glob("tools/phase0/*.md"),
             REPO / "tools" / "phase0" / ".gitignore"]
    assert files
    leaks = [f"{p.relative_to(REPO).as_posix()}: {m.group(0)!r}"
             for p in files for m in LOCAL_PATH.finditer(p.read_text(encoding="utf-8"))]
    assert not leaks, leaks

