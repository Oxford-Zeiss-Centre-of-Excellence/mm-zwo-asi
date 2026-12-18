# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026, the mm-zwo-asi contributors
"""Tests on a real camera. Skipped unless: pytest -m hardware --run-hardware

Build against the real SDK first (`pixi run build-release`); the tests load
build/<os>-release/adapter. Close every other camera program. Put the cap on.
Written for the ASI6200MM Pro; most checks read limits from the camera.
"""

from __future__ import annotations

import time

import numpy as np
import pytest

from conftest import DEVICE_LABEL as CAM

pytestmark = pytest.mark.hardware


def test_hw_identity(hw_core):
    name = hw_core.getProperty(CAM, "CameraName")
    assert name.startswith("ZWO ASI")
    depth = int(hw_core.getProperty(CAM, "BitDepth"))
    assert depth in (8, 10, 12, 14, 16)
    if "6200" in name:
        assert depth == 16


def test_hw_snap_roi_and_binning(hw_core):
    hw_core.setExposure(10)
    hw_core.setROI(0, 0, 1024, 1024)
    hw_core.snapImage()
    assert hw_core.getImage().shape == (1024, 1024)
    hw_core.setProperty(CAM, "Binning", "4")
    hw_core.setProperty(CAM, "Binning", "1")
    w, h = hw_core.getImageWidth(), hw_core.getImageHeight()
    hw_core.snapImage()
    assert hw_core.getImage().shape == (h, w)


def test_hw_dark_not_clipped(hw_core):
    hw_core.setProperty(CAM, "Gain", hw_core.getProperty(CAM, "Preset Gain LowestRN"))
    hw_core.setProperty(CAM, "Offset", hw_core.getProperty(CAM, "Preset Offset LowestRN"))
    hw_core.setROI(0, 0, 1024, 1024)
    hw_core.setExposure(10)
    hw_core.snapImage()
    img = hw_core.getImage()
    assert np.mean(img == 0) == 0.0, "offset too low: dark pixels clipped at 0"


def test_hw_sequence_bin4(hw_core):
    hw_core.setCircularBufferMemoryFootprint(2048)
    hw_core.setProperty(CAM, "Binning", "4")
    hw_core.setExposure(5)
    hw_core.startSequenceAcquisition(20, 0, True)
    end = time.monotonic() + 30
    while hw_core.isSequenceRunning() and time.monotonic() < end:
        time.sleep(0.05)
    assert hw_core.getRemainingImageCount() == 20


# --------------------------------------------------------------------------- #
# Baseline: the official ZWO adapter on the same ASI6200MM Pro (2026-12-18,
# tools/phase0 smoke test). Ours must match or beat it.
# --------------------------------------------------------------------------- #


def _run_sequence(core, n: int, timeout_s: float) -> list:
    core.startSequenceAcquisition(n, 0, True)
    end = time.monotonic() + timeout_s
    while core.isSequenceRunning() and time.monotonic() < end:
        time.sleep(0.05)
    assert not core.isSequenceRunning(), "sequence did not finish"
    out = []
    while core.getRemainingImageCount():
        out.append(core.popNextImageAndMD()[1])
    return out


def test_hw_snap_bin1_time(hw_core):
    # official adapter: 1.83 s through MM vs 0.75 s SDK-direct -> target <= 0.9 s
    hw_core.setProperty(CAM, "Gain", 0)
    hw_core.setProperty(CAM, "Offset", 20)
    hw_core.setExposure(10)
    hw_core.snapImage()  # first snap after a format change may be slower
    t0 = time.perf_counter()
    hw_core.snapImage()
    dt = time.perf_counter() - t0
    img = hw_core.getImage()
    assert img.shape == (6388, 9576)
    assert dt <= 0.9, f"snap took {dt:.2f} s"
    assert np.count_nonzero(img == 0) == 0, "offset 20 must not clip"


def test_hw_sequence_bin1_no_sdk_drops(hw_core):
    # official adapter: 3.19 fps, 100/100 frames, 2 "suspected" drops from gaps.
    # Ours counts drops (ASIGetDroppedFrames) in the metadata instead.
    hw_core.setCircularBufferMemoryFootprint(4096)
    assert hw_core.getCircularBufferMemoryFootprint() == 4096
    hw_core.setExposure(10)
    t0 = time.perf_counter()
    mds = _run_sequence(hw_core, 100, 120)
    fps = 100 / (time.perf_counter() - t0)
    assert len(mds) == 100
    assert [int(md["ImageNumber"]) for md in mds] == list(range(100))
    assert int(mds[-1]["ZWOASI-SDKDroppedFrames"]) == 0
    assert fps >= 2.9, f"{fps:.2f} fps"


def test_hw_bin4_mode_is_explicit(hw_core):
    # The official adapter silently switches to hardware bin/speed at bin 4
    # (dark mean 190.7 vs 202 software). Ours honours "Hardware Bin" and
    # records it in the metadata.
    hw_core.setProperty(CAM, "Gain", 0)
    hw_core.setProperty(CAM, "Offset", 20)
    hw_core.setProperty(CAM, "Binning", "4")
    hw_core.setExposure(10)
    for hw in ("off", "on"):
        hw_core.setProperty(CAM, "Hardware Bin", hw)
        mds = _run_sequence(hw_core, 10, 60)
        assert {md["ZWOASI-HardwareBin"] for md in mds} == {"1" if hw == "on" else "0"}
        hw_core.snapImage()
        mean = float(np.mean(hw_core.getImage()))
        if hw == "off":
            assert 195 < mean < 210, mean  # software bin keeps the 1x1 level (~202)
    hw_core.setProperty(CAM, "Hardware Bin", "off")
