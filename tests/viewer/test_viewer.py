# SPDX-License-Identifier: BSD-3-Clause
"""Viewer smoke test on the mock SDK (offscreen Qt): start, snap, live on/off, close."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
OS = "win" if sys.platform.startswith("win") else "macos" if sys.platform == "darwin" else "linux"
MOCK = REPO / "build" / f"{OS}-mock" / "adapter"

pytestmark = pytest.mark.skipif(not MOCK.is_dir(), reason="build the mock SDK first: pixi run ci")


@pytest.fixture
def viewer(qtbot, monkeypatch):
    monkeypatch.setenv("ZWO_MOCK_TIME_SCALE", "0.01")
    monkeypatch.setenv("ZWO_MOCK_MODEL", "asi6200mm")
    from zwo_viewer import ViewerWindow, load_camera

    core = load_camera(str(MOCK))
    win = ViewerWindow(core)
    qtbot.addWidget(win)
    win.show()
    yield win
    if core.getLoadedDevices() != ("Core",):
        core.unloadAllDevices()


def test_viewer_snap_live_close(viewer, qtbot):
    core = viewer.core
    assert core.getProperty("Camera", "Gain") == "0"  # opens with the highest-DR preset
    viewer.apply_preset(100, 50)
    assert (core.getProperty("Camera", "Gain"), core.getProperty("Camera", "Offset")) == ("100", "50")
    with qtbot.waitSignal(core.events.imageSnapped, timeout=10000):
        core.snap()
    core.startContinuousSequenceAcquisition(0)
    qtbot.waitUntil(lambda: core.getRemainingImageCount() > 0 or core.getImageBufferSize() > 0, timeout=10000)
    core.stopSequenceAcquisition()
    assert not core.isSequenceRunning()
    viewer.update_cooler()
    assert viewer.temp_label.text() != "-"
    viewer.close()  # starts the worker that unloads (warm-up 180 s at 0.01 time scale: fast)
    qtbot.waitUntil(lambda: core.getLoadedDevices() == ("Core",), timeout=30000)


def test_properties_pattern_hides_serial_number(qtbot, monkeypatch):
    """The screenshot tool hides SerialNumber; the viewer itself lists every property."""
    monkeypatch.setenv("ZWO_MOCK_MODEL", "asi6200mm")
    from qtpy.QtWidgets import QLabel

    from zwo_viewer import ViewerWindow, load_camera

    core = load_camera(str(MOCK))
    try:
        labels = lambda w: {lab.text() for lab in w.findChildren(QLabel)}  # noqa: E731
        full = ViewerWindow(core)
        qtbot.addWidget(full)
        assert "Camera::SerialNumber" in labels(full)
        redacted = ViewerWindow(core, properties_pattern=r"^(?!SerialNumber$)")
        qtbot.addWidget(redacted)
        assert "Camera::SerialNumber" not in labels(redacted)
        assert "Camera::Gain" in labels(redacted)
    finally:
        core.unloadAllDevices()
