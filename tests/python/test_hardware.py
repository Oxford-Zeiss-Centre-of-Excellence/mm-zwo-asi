# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026, the zwo-asi-microscopy contributors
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


@pytest.mark.parametrize("gain, offset", [(0, 20), (100, 50)])
def test_hw_dark_not_clipped(hw_core, gain, offset):
    # the recommended presets (docs/user/presets.md); full frame, bin 1
    hw_core.setProperty(CAM, "Gain", gain)
    hw_core.setProperty(CAM, "Offset", offset)
    hw_core.setExposure(10)
    hw_core.snapImage()
    hw_core.snapImage()
    img = hw_core.getImage()
    _say(f"dark_gain{gain}_offset{offset}", (round(float(img.mean()), 1), int(img.min()), int((img == 0).sum())))
    assert np.count_nonzero(img == 0) == 0, "offset too low: dark pixels clipped at 0"


def test_hw_sdk_lowest_rn_preset_clips(hw_core):
    # Finding 2026-12-18: ZWO's LowestRN preset (gain 300 / offset 50) clips
    # ~22 000 random pixels per full frame to 0; even offset 100 leaves ~200.
    # Recorded, not hidden: this test documents it (fails if ZWO fixes it).
    hw_core.setProperty(CAM, "Gain", hw_core.getProperty(CAM, "Preset Gain LowestRN"))
    hw_core.setProperty(CAM, "Offset", hw_core.getProperty(CAM, "Preset Offset LowestRN"))
    hw_core.setExposure(10)
    hw_core.snapImage()
    img = hw_core.getImage()
    zeros = int((img == 0).sum())
    _say("dark_lowest_rn_zeros", zeros)
    assert zeros > 0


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


def _say(key: str, value) -> None:
    print(f"HW-RESULT {key} = {value}", flush=True)


def _run_sequence(core, n: int, timeout_s: float) -> list:
    """Acquire n images, popping them while the sequence runs (a 4 GB buffer
    holds only ~33 full ASI6200 frames)."""
    out = []
    core.startSequenceAcquisition(n, 0, True)
    end = time.monotonic() + timeout_s
    while (core.isSequenceRunning() or core.getRemainingImageCount()) and time.monotonic() < end:
        if core.getRemainingImageCount():
            out.append(core.popNextImageAndMD()[1])
        else:
            time.sleep(0.005)
    assert not core.isSequenceRunning(), "sequence did not finish"
    assert not core.isBufferOverflowed(), "circular buffer overflowed"
    return out


def _temperature(core) -> float:
    """CCDTemperature; the first reads after opening can be 0.0, so wait for a real one."""
    end = time.monotonic() + 10
    t = float(core.getProperty(CAM, "CCDTemperature"))
    while t == 0.0 and time.monotonic() < end:
        time.sleep(0.5)
        t = float(core.getProperty(CAM, "CCDTemperature"))
    return t


def test_hw_snap_bin1_time(hw_core):
    # official adapter: 1.83 s through MM vs 0.75 s SDK-direct -> target <= 0.9 s
    hw_core.setProperty(CAM, "Gain", 0)
    hw_core.setProperty(CAM, "Offset", 20)
    hw_core.setExposure(10)
    hw_core.snapImage()  # first snap after a format change may be slower
    times = []
    for _ in range(5):
        t0 = time.perf_counter()
        hw_core.snapImage()
        times.append(time.perf_counter() - t0)
    dt = float(np.median(times))
    _say("snap_bin1_s", [round(t, 3) for t in times])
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
    _say("sequence_bin1_fps_incl_start", round(fps, 2))
    _say("sequence_bin1_sdk_dropped", mds[-1]["ZWOASI-SDKDroppedFrames"])
    assert len(mds) == 100
    assert [int(md["ImageNumber"]) for md in mds] == list(range(100))
    elapsed = [float(md["ZWOASI-ElapsedMs"]) for md in mds]
    steady = 98 / ((elapsed[-1] - elapsed[1]) / 1000)  # frames 1..99, without the start latency
    _say("sequence_bin1_fps_steady", round(steady, 2))
    _say("sequence_bin1_first_frame_ms", round(elapsed[0]))
    assert int(mds[-1]["ZWOASI-SDKDroppedFrames"]) == 0
    assert steady >= 3.0, f"{steady:.2f} fps"  # official adapter 3.19 fps; SDK direct 3.3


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


# --------------------------------------------------------------------------- #
# Camera rules on the real camera
# --------------------------------------------------------------------------- #


def test_hw_rule8_high_speed_only_with_raw8(hw_core):
    assert hw_core.getProperty(CAM, "PixelType") == "RAW16"
    with pytest.raises(RuntimeError):
        hw_core.setProperty(CAM, "High Speed Mode", "on")
    hw_core.setProperty(CAM, "PixelType", "RAW8")
    hw_core.setProperty(CAM, "High Speed Mode", "on")
    hw_core.setExposure(1)
    mds = _run_sequence(hw_core, 10, 60)
    assert len(mds) == 10
    hw_core.setProperty(CAM, "PixelType", "RAW16")
    assert hw_core.getProperty(CAM, "High Speed Mode") == "off"
    hw_core.snapImage()
    assert hw_core.getImage().dtype == np.uint16


def test_hw_rule9_hw_bin3_width_and_start_readback(hw_core):
    hw_core.setProperty(CAM, "Gain", 0)
    hw_core.setProperty(CAM, "Offset", 20)
    hw_core.setExposure(10)
    hw_core.setProperty(CAM, "Binning", "3")
    hw_core.setProperty(CAM, "Hardware Bin", "on")
    try:
        assert hw_core.getImageWidth() == 3176
        hw_core.snapImage()
        img = hw_core.getImage()
        _say("hwbin3_full_shape", img.shape)
        _say("hwbin3_right16_max", int(img[:, -16:].max()))
        assert img.shape == (2128, 3176)
        assert img[:, -16:].max() < 2000, "edge stripe inside the image"
        hw_core.setROI(1592, 0, 1576, 2128)
        x, y, w, h = hw_core.getROI()
        _say("hwbin3_roi_requested", (1592, 0, 1576, 2128))
        _say("hwbin3_roi_readback", (x, y, w, h))
        assert x + w <= 3176
        hw_core.snapImage()
        img = hw_core.getImage()
        assert img.shape == (h, w)
        assert img.max() < 2000
    finally:
        hw_core.clearROI()
        hw_core.setProperty(CAM, "Hardware Bin", "off")


def test_hw_hardware_bin2_is_faster(hw_core):
    hw_core.setCircularBufferMemoryFootprint(2048)
    hw_core.setProperty(CAM, "Binning", "2")
    hw_core.setExposure(1)
    rates = {}
    for hw in ("off", "on"):
        hw_core.setProperty(CAM, "Hardware Bin", hw)
        t0 = time.perf_counter()
        mds = _run_sequence(hw_core, 30, 60)
        rates[hw] = 30 / (time.perf_counter() - t0)
        _say(f"bin2_hw_{hw}_sdk_dropped", mds[-1]["ZWOASI-SDKDroppedFrames"])
        assert int(mds[-1]["ZWOASI-SDKDroppedFrames"]) <= 1  # a rare early drop; speed is the point here
    hw_core.setProperty(CAM, "Hardware Bin", "off")
    _say("bin2_fps_software", round(rates["off"], 2))
    _say("bin2_fps_hardware", round(rates["on"], 2))
    assert rates["on"] > 2 * rates["off"]
    assert rates["on"] >= 10  # ~13 fps measured SDK-direct (speed_matrix)


def test_hw_rule3_long_exposure_live(hw_core):
    # 5 s exposures, full frame: 2*exp + max(500, 2*readout) must not time out
    hw_core.setCircularBufferMemoryFootprint(2048)
    hw_core.setExposure(5000)
    t0 = time.perf_counter()
    mds = _run_sequence(hw_core, 2, 60)
    _say("live_5s_x2_seconds", round(time.perf_counter() - t0, 2))
    assert len(mds) == 2
    assert [int(m["ImageNumber"]) for m in mds] == [0, 1]


def test_hw_rule10_reopen_resets_leftover_state(hw_core):
    from conftest import DEVICE, MODULE, _make_core

    hw_core.setProperty(CAM, "PixelType", "RAW8")
    hw_core.setProperty(CAM, "High Speed Mode", "on")
    hw_core.setProperty(CAM, "Hardware Bin", "on")
    hw_core.setProperty(CAM, "Binning", "2")
    hw_core.setExposure(1)
    adapter_dir = hw_core.getDeviceAdapterSearchPaths()[0]
    hw_core.unloadAllDevices()
    core = _make_core(adapter_dir)
    core.loadDevice(CAM, MODULE, DEVICE)
    core.initializeDevice(CAM)
    core.setCameraDevice(CAM)
    try:
        assert core.getProperty(CAM, "PixelType") == "RAW16"
        assert core.getProperty(CAM, "High Speed Mode") == "off"
        assert core.getProperty(CAM, "Hardware Bin") == "off"
        assert core.getProperty(CAM, "Binning") == "1"
        assert (core.getImageWidth(), core.getImageHeight()) == (9576, 6388)
        assert core.getProperty(CAM, "Gain") == "0"  # highest-DR preset, not the SDK's 200
        assert core.getProperty(CAM, "Offset") == "20"
    finally:
        core.unloadAllDevices()


def test_hw_zz_cooling_and_warm_up_on_close(hw_core):
    # Last test (zz): cool towards +5 C for up to 300 s (the official adapter's
    # baseline: 41.2 -> 8.1 C in 300 s at 85 %), then let Shutdown() ramp the
    # target up (default 180 s), reopen and read where the sensor ended up.
    from conftest import DEVICE, MODULE, _make_core

    t0 = _temperature(hw_core)
    _say("temperature_first_read_c", hw_core.getProperty(CAM, "CCDTemperature"))
    hw_core.setProperty(CAM, "Target Temperature", 5)
    hw_core.setProperty(CAM, "Cooler Switch", "on")
    start = time.monotonic()
    curve = []
    while time.monotonic() - start < 300:
        time.sleep(30)
        t = _temperature(hw_core)
        p = int(hw_core.getProperty(CAM, "Cooler Power Percentage"))
        curve.append((round(time.monotonic() - start), t, p))
        if t <= 5.5:
            break
    t1, p1 = curve[-1][1], curve[-1][2]
    _say("cool_start_c", t0)
    _say("cool_curve_s_c_pct", curve)
    _say("cool_end_c", t1)
    _say("cool_end_power", p1)
    _say("cool_seconds", curve[-1][0])
    assert t1 < t0 - 15
    hw_core.setProperty(CAM, "Cooler warm-up on close (s)", 180)
    w0 = time.monotonic()
    adapter_dir = hw_core.getDeviceAdapterSearchPaths()[0]
    hw_core.unloadAllDevices()  # Shutdown(): warm-up ramp, then cooler off, then close
    _say("warm_up_seconds", round(time.monotonic() - w0, 1))
    core = _make_core(adapter_dir)
    core.loadDevice(CAM, MODULE, DEVICE)
    core.initializeDevice(CAM)
    try:
        _say("sensor_after_warm_up_c", _temperature(core))
        _say("cooler_after_close", core.getProperty(CAM, "Cooler Switch"))
        assert core.getProperty(CAM, "Cooler Switch") == "off"
        core.setProperty(CAM, "Cooler warm-up on close (s)", 0)
    finally:
        core.unloadAllDevices()
