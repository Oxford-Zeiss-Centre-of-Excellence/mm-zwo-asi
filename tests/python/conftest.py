# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026, the zwo-asi-microscopy contributors
"""pytest set-up: load the built adapter into pymmcore-plus.

The adapter folder is found in this order:
  1. --adapter-dir <path>
  2. $MM_ZWO_ADAPTER_DIR
  3. build/<os>-mock/adapter, then build/dev/adapter   (mock-SDK builds)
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
    OS, MOCK_LIB = "win", "ASICamera2.dll"
elif sys.platform == "darwin":
    OS, MOCK_LIB = "macos", "libASICamera2.dylib"
else:
    OS, MOCK_LIB = "linux", "libASICamera2.so"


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
    names = [f"{OS}-release"] if hardware else [f"{OS}-mock", "dev"]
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
def mock(adapter_dir: Path, build_info: dict):
    """ctypes handle on the mock SDK - the same library instance the adapter uses."""
    if not build_info["mock_sdk"]:
        pytest.skip("adapter was built against the real SDK")
    lib = ctypes.CDLL(str(adapter_dir / MOCK_LIB))
    lib.ZWOMock_LastViolation.restype = ctypes.c_char_p
    lib.ZWOMock_PatternValue.restype = ctypes.c_uint
    lib.ZWOMock_PatternValue.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_ulonglong, ctypes.c_int, ctypes.c_int]
    assert lib.ZWOMock_IsMock() == 1
    return lib


def _stop_events(core) -> None:
    """Stop Micro-Manager's event thread while Python is fully alive.

    MMCore delivers events to pymmcore-plus on its own thread. If one is still
    in flight when Python shuts down, Python 3.12 ends that thread with
    pthread_exit, MMCore's catch (...) swallows the forced unwind and glibc
    aborts ("FATAL: exception not rethrown"). Seen on loaded Linux CI runners.
    """
    import pymmcore

    pymmcore.CMMCore.registerCallback(core, None)


def _make_core(adapter_dir: Path):
    from pymmcore_plus import CMMCorePlus

    core = CMMCorePlus()
    core.setDeviceAdapterSearchPaths([str(adapter_dir)])
    return core


@pytest.fixture
def mock_env(monkeypatch: pytest.MonkeyPatch):
    """Default mock-SDK environment; tests may override before loading."""
    monkeypatch.setenv("ZWO_MOCK_TIME_SCALE", "0.01")
    monkeypatch.setenv("ZWO_MOCK_MODEL", "asi6200mm")
    monkeypatch.delenv("ZWO_MOCK_FIXTURE", raising=False)
    monkeypatch.delenv("ZWO_MOCK_NUM_CAMERAS", raising=False)
    return monkeypatch


@pytest.fixture
def load_camera(adapter_dir: Path, mock, mock_env):
    """Factory: load ZWOASI-Camera with the current mock environment.

    Asserts after the test that the mock SDK saw no protocol violations."""
    cores = []

    def _load(**props):
        assert mock.ZWOMock_Reset() == 0, "a mock camera is still open"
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
        violations = mock.ZWOMock_ViolationCount(0)
        last = mock.ZWOMock_LastViolation(0).decode()
        if core.isSequenceRunning():
            core.stopSequenceAcquisition()
        core.unloadAllDevices()
        _stop_events(core)
        assert violations == 0, f"mock SDK protocol violation: {last}"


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
    _stop_events(core)
