# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026, the zwo-asi-microscopy contributors
"""The ZWOASI adapter inside pymmcore-plus, against the mock SDK.

Every test that loads the camera also checks (in conftest) that the mock SDK
saw no protocol violations, i.e. the adapter obeyed the camera rules.
"""

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

import numpy as np
import pytest

from conftest import DEVICE_LABEL as CAM

REPO = Path(__file__).resolve().parents[2]
W, H = 9576, 6388  # ASI6200MM Pro (built-in mock model, probed values)


def wait_for(predicate, timeout_s: float = 10.0) -> None:
    end = time.monotonic() + timeout_s
    while not predicate():
        if time.monotonic() > end:
            raise TimeoutError
        time.sleep(0.01)


# --------------------------------------------------------------------------- #
# Rule 7: interface version
# --------------------------------------------------------------------------- #


def test_device_interface_version_matches_pymmcore(build_info):
    import pymmcore

    api = pymmcore.CMMCore().getAPIVersionInfo()
    m = re.search(r"Device API version (\d+)", api)
    assert m, api
    assert build_info["device_interface_version"] == int(m.group(1)), (
        f"adapter built for DI {build_info['device_interface_version']}, pymmcore has {api}. "
        "Bump the MMDevice pin (cmake/FetchMMDevice.cmake) together with pymmcore in pixi.toml."
    )


def test_adapter_file_name_matches_plugin_manager(adapter_dir, build_info):
    expected = {"win": "mmgr_dal_ZWOASI.dll", "linux": "libmmgr_dal_ZWOASI.so.0", "macos": "libmmgr_dal_ZWOASI"}
    from conftest import OS

    assert build_info["adapter_file"] == expected[OS]
    assert (adapter_dir / expected[OS]).is_file()


def test_module_lists_only_our_device(adapter_dir, mock, mock_env):
    from conftest import _make_core

    core = _make_core(adapter_dir)
    devices = list(core.getAvailableDevices("ZWOASI"))
    assert devices == ["ZWOASI-Camera"]  # no clash with the official MM_ASICam / MM_EFW


# --------------------------------------------------------------------------- #
# properties
# --------------------------------------------------------------------------- #

EXPECTED_PROPERTIES = {
    "Binning", "PixelType", "Exposure", "Gain", "Offset", "CCDTemperature", "USBTraffic",
    "USBTraffic Auto", "Cooler Switch", "Target Temperature", "Cooler Power Percentage",
    "Anti-dew Switch", "High Speed Mode", "Hardware Bin", "Flip", "Fan", "TriggerMode",
    "BitDepth", "Exp Auto", "Gain Auto", "USB Host", "SDKVersion", "CameraName",
}


def test_properties_present(core):
    props = set(core.getDevicePropertyNames(CAM))
    missing = EXPECTED_PROPERTIES - props
    assert not missing, missing
    assert "White Balance Red" not in props  # mono camera


# --8<-- [start:lesson02]
def test_serial_number_is_read_only_hex(core):
    # C++ lesson 02: the mock reports 16 zeros for the redacted fixture serial
    assert core.getProperty(CAM, "SerialNumber") == "0000000000000000"
    assert core.isPropertyReadOnly(CAM, "SerialNumber")
# --8<-- [end:lesson02]


def test_bit_depth_is_sensor_depth(core):
    # Rule 4: ASI6200 has a native 16-bit ADC -> 16, and no shifted format
    assert core.getProperty(CAM, "BitDepth") == "16"
    assert set(core.getAllowedPropertyValues(CAM, "PixelType")) == {"RAW8", "RAW16"}  # probed: RAW8, RAW16 only
    core.setProperty(CAM, "PixelType", "RAW16")
    assert core.getImageBitDepth() == 16


def test_trigger_mode_internal_only_on_non_trigger_camera(core):
    # Rule 5
    assert list(core.getAllowedPropertyValues(CAM, "TriggerMode")) == ["internal"]


def test_exposure_keeps_microsecond_precision(core):
    core.setExposure(1.234)
    assert core.getExposure() == pytest.approx(1.234, abs=1e-6)


def test_gain_limits_from_control_caps(core):
    assert core.getPropertyLowerLimit(CAM, "Gain") == 0
    assert core.getPropertyUpperLimit(CAM, "Gain") == 700
    core.setProperty(CAM, "Gain", 100)
    assert core.getProperty(CAM, "Gain") == "100"


def test_presets_exposed(core):
    assert core.getProperty(CAM, "Preset Gain LowestRN") == "300"
    assert core.getProperty(CAM, "Preset Offset HighestDR") == "10"
    # unity gain is unreachable on the ASI6200 (0.078 e-/ADU at gain 0)
    assert not core.hasProperty(CAM, "Preset Offset UnityGain")


# --------------------------------------------------------------------------- #
# images
# --------------------------------------------------------------------------- #


def test_snap_full_frame(core):
    core.setExposure(1)
    core.snapImage()
    img = core.getImage()
    assert img.shape == (H, W)
    assert img.dtype == np.uint16


def test_roi_aligned_and_visible_in_pixels(core):
    # Rule 1: 101 x 51 at (16, 10) -> 96 x 50
    core.setROI(16, 10, 101, 51)
    assert list(core.getROI()) == [16, 10, 96, 50]
    core.snapImage()
    img = core.getImage().astype(np.int64)
    assert img.shape == (50, 96)
    # mock pattern: offset*16 + sx + 7*sy + 13*frame
    assert img[0, 1] - img[0, 0] == 1
    assert img[1, 0] - img[0, 0] == 7
    offset = int(core.getProperty(CAM, "Offset"))
    assert (img[0, 0] - (offset * 16 + 16 + 7 * 10)) % 13 == 0


def test_binning_resets_to_full_frame_without_rounding_loss(core):
    # Official adapter: bin 4 -> bin 1 gave width 9568. Ours: full frame again.
    core.setProperty(CAM, "Binning", "4")
    assert core.getImageWidth() == 2392  # 9576/4 = 2394 -> multiple of 8
    assert core.getImageHeight() == 1596
    core.setProperty(CAM, "Binning", "1")
    assert (core.getImageWidth(), core.getImageHeight()) == (W, H)


def test_flip_roi_round_trip(core):
    core.setProperty(CAM, "Flip", "horz")
    core.setROI(16, 10, 96, 50)
    assert list(core.getROI()) == [16, 10, 96, 50]
    core.setProperty(CAM, "Flip", "none")


# --------------------------------------------------------------------------- #
# sequence acquisition (Rule 2 / 3)
# --------------------------------------------------------------------------- #


def test_sequence_honours_num_images(core):
    core.setROI(0, 0, 256, 128)
    core.setExposure(2)
    core.startSequenceAcquisition(7, 0, True)
    wait_for(lambda: not core.isSequenceRunning())
    assert core.getRemainingImageCount() == 7  # the official adapter ignored n


def test_continuous_then_snap(core):
    core.setROI(0, 0, 256, 128)
    core.setExposure(2)
    core.startContinuousSequenceAcquisition(0)
    wait_for(lambda: core.getRemainingImageCount() >= 3)
    core.stopSequenceAcquisition()
    assert not core.isSequenceRunning()
    core.snapImage()  # live -> snap: video fully stopped first
    assert core.getImage().shape == (128, 256)


def test_long_exposure_live_does_not_time_out(core, mock):
    core.setROI(0, 0, 64, 32)
    core.setExposure(10_000)  # "10 s"; 100 ms with ZWO_MOCK_TIME_SCALE=0.01
    core.startContinuousSequenceAcquisition(0)
    wait_for(lambda: core.getRemainingImageCount() >= 2, timeout_s=10)
    core.stopSequenceAcquisition()
    # Rule 3: 2*exp + max(500, 2*readout); first frame assumes 1000 ms readout
    assert 2 * 10_000 + 500 <= mock.ZWOMock_LastVideoWaitMs(0) <= 2 * 10_000 + 2000


def test_full_frame_sequence_needs_big_circular_buffer(core):
    # 122 MB per frame: the default buffer can hold very few; size it explicitly.
    core.setCircularBufferMemoryFootprint(1024)
    core.setExposure(1)
    core.startSequenceAcquisition(3, 0, True)
    wait_for(lambda: not core.isSequenceRunning(), timeout_s=60)
    assert core.getRemainingImageCount() == 3
    assert core.popNextImage().shape == (H, W)


def test_cooler_drifts(core):
    t0 = float(core.getProperty(CAM, "CCDTemperature"))
    core.setProperty(CAM, "Target Temperature", -10)
    core.setProperty(CAM, "Cooler Switch", "on")
    time.sleep(1.0)  # 100 s simulated
    assert float(core.getProperty(CAM, "CCDTemperature")) < t0 - 5
    assert int(core.getProperty(CAM, "Cooler Power Percentage")) > 0
    core.setProperty(CAM, "Cooler Switch", "off")


# --------------------------------------------------------------------------- #
# 12-bit trigger model (Rule 4 + Rule 5)
# --------------------------------------------------------------------------- #


def test_12bit_model(load_camera, mock_env):
    mock_env.setenv("ZWO_MOCK_MODEL", "synthetic12")
    core = load_camera()
    assert core.getProperty(CAM, "BitDepth") == "12"
    assert "RAW12" in core.getAllowedPropertyValues(CAM, "PixelType")
    core.setROI(0, 0, 64, 8)
    core.setProperty(CAM, "PixelType", "RAW16")
    assert core.getImageBitDepth() == 16
    core.snapImage()
    raw = core.getImage()
    assert np.all(raw & 0xF == 0)  # MSB-aligned as the SDK delivers it
    core.setProperty(CAM, "PixelType", "RAW12")
    assert core.getImageBitDepth() == 12
    core.snapImage()
    assert core.getImage().max() < 4096
    modes = set(core.getAllowedPropertyValues(CAM, "TriggerMode"))
    assert {"internal", "software edge", "rising edge"} <= modes
    core.setProperty(CAM, "TriggerMode", "software edge")
    core.setProperty(CAM, "TriggerMode", "internal")


def test_no_camera(adapter_dir, mock, mock_env):
    from conftest import _make_core

    mock_env.setenv("ZWO_MOCK_NUM_CAMERAS", "0")
    assert mock.ZWOMock_Reset() == 0
    core = _make_core(adapter_dir)
    core.loadDevice(CAM, "ZWOASI", "ZWOASI-Camera")
    with pytest.raises(RuntimeError):
        core.initializeDevice(CAM)
    core.unloadAllDevices()


# --------------------------------------------------------------------------- #
# captured fixtures (run once tests/fixtures/<model> exists)
# --------------------------------------------------------------------------- #


def _fixture_sets():
    root = REPO / "tests" / "fixtures"
    out = []
    for d in sorted(p for p in root.iterdir() if p.is_dir()) if root.is_dir() else []:
        if not (d / "camera_info.json").is_file():
            continue
        meta = d / "capture_meta.json"
        if meta.is_file() and json.loads(meta.read_text(encoding="utf-8")).get("exit_code", 0) != 0:
            continue
        out.append(d)
    return out


@pytest.mark.parametrize("fixture_dir", _fixture_sets() or [pytest.param(None, marks=pytest.mark.skip(
    reason="no captured fixtures yet (run `pixi run -e hw capture-fixtures` with the camera)"))])
def test_captured_fixture_loads(load_camera, mock_env, fixture_dir):
    mock_env.setenv("ZWO_MOCK_FIXTURE", str(fixture_dir))
    core = load_camera()
    info = json.loads((fixture_dir / "camera_info.json").read_text(encoding="utf-8"))
    assert core.getProperty(CAM, "CameraName") == info["Name"]
    assert core.getProperty(CAM, "BitDepth") == str(info["BitDepth"])
    core.setROI(0, 0, 256, 128)
    core.snapImage()
    assert core.getImage().shape == (128, 256)


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="Linux only")
def test_usbfs_property_on_linux(core):
    # Rule 6: the adapter reports usbfs_memory_mb (and logs a warning if < 200)
    assert int(core.getProperty(CAM, "usbfs_memory_mb")) >= 0


def test_fan_is_speed_on_asi6200(core):
    # ASI6200MM Pro has FanSpeedAdjust (0-255), not FanOn
    assert core.getPropertyUpperLimit(CAM, "Fan") == 255
    core.setProperty(CAM, "Fan", 128)
    assert core.getProperty(CAM, "Fan") == "128"


@pytest.mark.parametrize("binning, size", [(2, (4784, 3194)), (3, (3192, 2128)), (4, (2392, 1596))])
def test_full_frame_per_binning(core, binning, size):
    core.setProperty(CAM, "Binning", str(binning))
    assert (core.getImageWidth(), core.getImageHeight()) == size


# --------------------------------------------------------------------------- #
# measured ASI6200 behaviour (2026-12-18): Rules 8, 9, 10 and cooler shutdown
# --------------------------------------------------------------------------- #


def test_high_speed_mode_is_raw8_only(core):
    # Rule 8: RAW16 + HighSpeedMode times out on the ASI6200 (bin 1/3)
    assert core.getProperty(CAM, "PixelType") == "RAW16"
    with pytest.raises(RuntimeError):
        core.setProperty(CAM, "High Speed Mode", "on")
    assert core.getProperty(CAM, "High Speed Mode") == "off"
    core.setProperty(CAM, "PixelType", "RAW8")
    core.setProperty(CAM, "High Speed Mode", "on")
    core.setROI(0, 0, 256, 128)
    core.snapImage()
    core.setProperty(CAM, "PixelType", "RAW16")  # switches High Speed Mode off
    assert core.getProperty(CAM, "High Speed Mode") == "off"
    core.snapImage()
    assert core.getImage().dtype == np.uint16


def test_hardware_bin3_width_limited(core):
    # Rule 9: ASI6200 hardware bin 3 has a stripe in binned columns 3184-3191
    core.setProperty(CAM, "Binning", "3")
    assert core.getImageWidth() == 3192
    core.setProperty(CAM, "Hardware Bin", "on")
    assert core.getImageWidth() == 3176
    core.snapImage()
    assert core.getImage()[:, -16:].max() < 20000
    core.setROI(1592, 0, 1576, 2128)
    x, y, w, h = core.getROI()
    assert (x, w) == (1589, 1576)  # the SDK moved the start; GetROI reports it
    core.setProperty(CAM, "Binning", "2")
    assert core.getImageWidth() == 4784
    core.setProperty(CAM, "Hardware Bin", "off")


def test_reopen_ignores_leftover_camera_state(load_camera, mock_env):
    # Rule 10: the SDK keeps the previous session's format/controls
    core = load_camera()
    core.setProperty(CAM, "PixelType", "RAW8")
    core.setProperty(CAM, "High Speed Mode", "on")
    core.setProperty(CAM, "Gain", 42)
    core.setExposure(1.0)
    core.unloadAllDevices()
    core = load_camera()
    assert core.getProperty(CAM, "PixelType") == "RAW16"
    assert core.getProperty(CAM, "High Speed Mode") == "off"
    assert core.getProperty(CAM, "Gain") == "0"  # ASI6200 opens with the highest-DR preset (SDK default: 200)
    assert (core.getImageWidth(), core.getImageHeight()) == (W, H)


def test_shutdown_warm_up_is_bounded(core):
    # ASICloseCamera switches the TEC off; Shutdown ramps the target first,
    # bounded by "Cooler warm-up on close (s)".
    assert core.getProperty(CAM, "Cooler warm-up on close (s)") == "180"
    core.setProperty(CAM, "Target Temperature", -10)
    core.setProperty(CAM, "Cooler Switch", "on")
    time.sleep(0.5)
    core.setProperty(CAM, "Cooler warm-up on close (s)", 1)
    t0 = time.monotonic()
    core.unloadAllDevices()
    assert time.monotonic() - t0 < 5


def test_sequence_metadata_counts_drops_and_mode(core):
    core.setROI(0, 0, 256, 128)
    core.setExposure(1000)  # 10 ms with time scale 0.01: slower than we consume
    core.startSequenceAcquisition(5, 0, True)
    wait_for(lambda: not core.isSequenceRunning(), timeout_s=20)
    mds = []
    while core.getRemainingImageCount():
        mds.append(core.popNextImageAndMD()[1])
    assert [int(md["ImageNumber"]) for md in mds] == list(range(5))
    assert all(md["ZWOASI-SDKDroppedFrames"] == "0" for md in mds)
    assert all(md["ZWOASI-HardwareBin"] == "0" and md["ZWOASI-PixelType"] == "RAW16" for md in mds)


def test_asi6200_opens_with_highest_dr_preset(core):
    # the SDK defaults (gain 200 / offset 1) clip darks; the adapter opens with 0 / 20
    assert core.getProperty(CAM, "Gain") == "0"
    assert core.getProperty(CAM, "Offset") == "20"
