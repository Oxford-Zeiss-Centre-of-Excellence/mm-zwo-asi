# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026, the mm-zwo-asi contributors
"""pytest set-up: load the built adapter into pymmcore-plus.

The adapter folder is found in this order:
  1. --adapter-dir <path>
  2. $MM_ZWO_ADAPTER_DIR
  3. build/<os>-fake/adapter, then build/dev/adapter   (fake-SDK builds)
Hardware tests (-m hardware --run-hardware) default to build/<os>-release/adapter.
"""

from __future__ import annotations

import ctypes
import json
import os
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
DEVICE_LABEL = "Camera"
MODULE = "ZWOASI"
DEVICE = "ZWOASI-Camera"

if sys.platform.startswith("win"):
    OS, FAKE_LIB = "win", "ASICamera2.dll"
elif sys.platform == "darwin":
    OS, FAKE_LIB = "macos", "libASICamera2.dylib"
else:
    OS, FAKE_LIB = "linux", "libASICamera2.so"


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption("--adapter-dir", default=None, help="folder with the built adapter + ASICamera2")
    parser.addoption("--run-hardware", action="store_true", help="run tests that need a real camera")


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line("markers", "hardware: needs a real ZWO camera (skipped unless --run-hardware)")


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if config.getoption("--run-hardware"):
        return
    skip = pytest.mark.skip(reason="needs a real camera: pass --run-hardware (and -m hardware)")
    for item in items:
        if "hardware" in item.keywords:
            item.add_marker(skip)


def _find_adapter_dir(config: pytest.Config, hardware: bool) -> Path:
    explicit = config.getoption("--adapter-dir") or os.environ.get("MM_ZWO_ADAPTER_DIR")
    if explicit:
        return Path(explicit).resolve()
    names = [f"{OS}-release"] if hardware else [f"{OS}-fake", "dev"]
    for name in names:
        d = REPO / "build" / name / "adapter"
        if (d / "build_info.json").is_file():
            return d
    pytest.skip(f"no built adapter found in build/{{{','.join(names)}}}/adapter - run `pixi run build` first")


@pytest.fixture(scope="session")
def adapter_dir(request: pytest.FixtureRequest) -> Path:
    d = _find_adapter_dir(request.config, hardware=False)
    if sys.platform.startswith("win"):
        os.add_dll_directory(str(d))  # so the adapter finds ASICamera2.dll next to it
        os.environ["PATH"] = str(d) + os.pathsep + os.environ.get("PATH", "")
    return d


@pytest.fixture(scope="session")
def build_info(adapter_dir: Path) -> dict:
    return json.loads((adapter_dir / "build_info.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def fake(adapter_dir: Path, build_info: dict):
    """ctypes handle on the fake SDK - the same library instance the adapter uses."""
    if not build_info["fake_sdk"]:
        pytest.skip("adapter was built against the real SDK")
    lib = ctypes.CDLL(str(adapter_dir / FAKE_LIB))
    lib.ZWOFake_LastViolation.restype = ctypes.c_char_p
    lib.ZWOFake_PatternValue.restype = ctypes.c_uint
    lib.ZWOFake_PatternValue.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_ulonglong, ctypes.c_int, ctypes.c_int]
    assert lib.ZWOFake_IsFake() == 1
    return lib


def _make_core(adapter_dir: Path):
    from pymmcore_plus import CMMCorePlus

    core = CMMCorePlus()
    core.setDeviceAdapterSearchPaths([str(adapter_dir)])
    return core


@pytest.fixture
def fake_env(monkeypatch: pytest.MonkeyPatch):
    """Default fake-SDK environment; tests may override before loading."""
    monkeypatch.setenv("ZWO_FAKE_TIME_SCALE", "0.01")
    monkeypatch.setenv("ZWO_FAKE_MODEL", "asi6200mm")
    monkeypatch.delenv("ZWO_FAKE_FIXTURE", raising=False)
    monkeypatch.delenv("ZWO_FAKE_NUM_CAMERAS", raising=False)
    return monkeypatch


@pytest.fixture
def load_camera(adapter_dir: Path, fake, fake_env):
    """Factory: load ZWOASI-Camera with the current fake environment.

    Asserts after the test that the fake SDK saw no protocol violations."""
    cores = []

    def _load(**props):
        assert fake.ZWOFake_Reset() == 0, "a fake camera is still open"
        core = _make_core(adapter_dir)
        core.loadDevice(DEVICE_LABEL, MODULE, DEVICE)
        for k, v in props.items():
            core.setProperty(DEVICE_LABEL, k, v)
        core.initializeDevice(DEVICE_LABEL)
        core.setCameraDevice(DEVICE_LABEL)
        cores.append(core)
        return core

    yield _load

    for core in cores:
        violations = fake.ZWOFake_ViolationCount(0)
        last = fake.ZWOFake_LastViolation(0).decode()
        if core.isSequenceRunning():
            core.stopSequenceAcquisition()
        core.unloadAllDevices()
        assert violations == 0, f"fake SDK protocol violation: {last}"


@pytest.fixture
def core(load_camera):
    return load_camera()


@pytest.fixture
def hw_core(request: pytest.FixtureRequest):
    """A real camera through the adapter built against the real SDK."""
    d = _find_adapter_dir(request.config, hardware=True)
    if sys.platform.startswith("win"):
        os.add_dll_directory(str(d))
    core = _make_core(d)
    core.loadDevice(DEVICE_LABEL, MODULE, DEVICE)
    core.initializeDevice(DEVICE_LABEL)
    core.setCameraDevice(DEVICE_LABEL)
    yield core
    if core.isSequenceRunning():
        core.stopSequenceAcquisition()
    core.unloadAllDevices()
