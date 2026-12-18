"""In-process stand-in for :class:`asi_sdk.AsiSdk`, used by ``--simulate``.

Purpose: let the operator (and CI) exercise ``capture_fixtures.py`` end to end
without hardware or the SDK library.  The numbers are PLACEHOLDERS shaped like
an ASI6200MM Pro; they are NOT measurements and must never be committed as
fixtures (``capture_fixtures.py --simulate`` refuses to write into
``tests/fixtures``).  The authoritative mock SDK lives in the C++ project
(``src/mock_sdk``) and is driven by the *captured* fixtures.
"""

from __future__ import annotations

import time
from typing import Any

import asi_sdk as A

_MAX_W, _MAX_H = 9576, 6388
_BINS = (1, 2, 3, 4)

# (type, name, description, max, min, default, auto, writable)
_CAPS: list[tuple[int, str, str, int, int, int, int, int]] = [
    (A.GAIN, "Gain", "Gain", 470, 0, 0, 0, 1),
    (A.EXPOSURE, "Exposure", "Exposure Time(us)", 2_000_000_000, 32, 10_000, 1, 1),
    (A.OFFSET, "Offset", "offset", 300, 0, 50, 0, 1),
    (A.BANDWIDTHOVERLOAD, "BandWidth", "The total data transfer rate percentage", 100, 40, 50, 1, 1),
    (9, "Flip", "Flip: 0->None 1->Horiz 2->Vert 3->Both", 3, 0, 0, 0, 1),
    (A.TEMPERATURE, "Temperature", "Sensor temperature(degrees Celsius)", 1000, -500, 20, 0, 0),
    (A.HIGH_SPEED_MODE, "HighSpeedMode", "Is high speed mode:0->No 1->Yes", 1, 0, 0, 0, 1),
    (A.COOLER_POWER_PERC, "CoolPowerPerc", "Cooler power percent", 100, 0, 0, 0, 0),
    (A.TARGET_TEMP, "TargetTemp", "Target temperature(cool camera only)", 30, -40, 0, 0, 1),
    (A.COOLER_ON, "CoolerOn", "turn on/off cooler(cool camera only)", 1, 0, 0, 0, 1),
    (21, "AntiDewHeater", "turn on/off anti dew heater", 1, 0, 0, 0, 1),
]


class SimAsiSdk:
    """Same surface as :class:`asi_sdk.AsiSdk` (only what the tools use)."""

    path = "<simulated>"
    missing_symbols: list[str] = []

    def __init__(self, *, n_cameras: int = 1, seed: int = 0) -> None:
        self._n = n_cameras
        self._values = {t: d for t, _, _, _, _, d, _, _ in _CAPS}
        self._values[A.TEMPERATURE] = 215  # 21.5 C
        self._roi = A.Roi(_MAX_W, _MAX_H, 1, A.IMG_RAW8)
        self._start = (0, 0)
        self._video = False
        self._opened = False
        self._dropped = 0
        self._last_frame_t = 0.0
        import numpy as np
        self._rng = np.random.default_rng(seed)

    # -- plumbing ------------------------------------------------------------ #
    def has(self, name: str) -> bool:
        return True

    def try_call(self, name: str, *args: Any) -> int:
        return 0

    # -- API ----------------------------------------------------------------- #
    def sdk_version(self) -> str:
        return "1, 42, 0, 0 (simulated)"

    def num_cameras(self) -> int:
        return self._n

    def camera_info(self, index: int) -> A.ASI_CAMERA_INFO:
        if index >= self._n:
            raise A.AsiError("ASIGetCameraProperty", 1)
        ci = A.ASI_CAMERA_INFO()
        ci.Name = b"ZWO ASI6200MM Pro"
        ci.CameraID = index
        ci.MaxHeight, ci.MaxWidth = _MAX_H, _MAX_W
        ci.IsColorCam, ci.BayerPattern = 0, 0
        for i, b in enumerate(_BINS):
            ci.SupportedBins[i] = b
        for i, f in enumerate((A.IMG_RAW8, A.IMG_RAW16, A.IMG_END)):
            ci.SupportedVideoFormat[i] = f
        ci.PixelSize = 3.76
        ci.MechanicalShutter, ci.ST4Port, ci.IsCoolerCam = 0, 0, 1
        ci.IsUSB3Host, ci.IsUSB3Camera = 1, 1
        ci.ElecPerADU = 0.78
        ci.BitDepth = 16
        ci.IsTriggerCam = 0
        return ci

    def open(self, cam_id: int) -> None:
        self._opened = True

    def close(self, cam_id: int) -> int:
        self._video = False
        self._opened = False
        return 0

    def serial(self, cam_id: int) -> str | None:
        return "0123456789abcdef"

    def control_caps(self, cam_id: int) -> list[A.ASI_CONTROL_CAPS]:
        out = []
        for t, n, d, mx, mn, df, au, wr in _CAPS:
            cc = A.ASI_CONTROL_CAPS()
            cc.ControlType, cc.Name, cc.Description = t, n.encode(), d.encode()
            cc.MaxValue, cc.MinValue, cc.DefaultValue = mx, mn, df
            cc.IsAutoSupported, cc.IsWritable = au, wr
            out.append(cc)
        return out

    def get_control(self, cam_id: int, ctrl: int) -> tuple[int, bool]:
        if ctrl not in self._values:
            raise A.AsiError("ASIGetControlValue", 3)
        return self._values[ctrl], False

    def set_control(self, cam_id: int, ctrl: int, value: int, auto: bool = False) -> None:
        if ctrl not in self._values:
            raise A.AsiError("ASISetControlValue", 3)
        self._values[ctrl] = int(value)

    def set_roi_format(self, cam_id: int, w: int, h: int, bin_: int, img: int) -> int:
        if self._video:
            return 12  # INVALID_SEQUENCE
        if bin_ not in _BINS:
            return 8
        if w % 8 or h % 2 or w < 8 or h < 2 or w > _MAX_W // bin_ or h > _MAX_H // bin_:
            return 8  # INVALID_SIZE
        if img not in (A.IMG_RAW8, A.IMG_RAW16):
            return 9
        self._roi = A.Roi(w, h, bin_, img)
        self._start = ((_MAX_W // bin_ - w) // 2, (_MAX_H // bin_ - h) // 2)
        return 0

    def get_roi_format(self, cam_id: int) -> A.Roi:
        return A.Roi(**vars(self._roi))

    def set_start_pos(self, cam_id: int, x: int, y: int) -> int:
        b = self._roi.bin
        if x < 0 or y < 0 or x + self._roi.width > _MAX_W // b or y + self._roi.height > _MAX_H // b:
            return 10
        self._start = (x, y)
        return 0

    def get_start_pos(self, cam_id: int) -> tuple[int, int]:
        return self._start

    def gain_offset(self, cam_id: int) -> dict[str, int]:
        return {"Offset_HighestDR": 10, "Offset_UnityGain": 50,
                "Gain_LowestRN": 100, "Offset_LowestRN": 50}

    def supported_modes(self, cam_id: int) -> list[int]:
        return [0]

    def dropped_frames(self, cam_id: int) -> int:
        return self._dropped

    # -- acquisition --------------------------------------------------------- #
    def _fill(self, buf: Any) -> None:
        import numpy as np
        off = self._values[A.OFFSET]
        gain = self._values[A.GAIN]
        mean = 10.0 * off + 2.0  # placeholder: offset 0 -> mean ~2 ADU (clipped darks)
        std = 3.0 * (10 ** (gain / 200.0))
        n = buf.size
        # cheap noise: a 1M-sample normal tile repeated over the frame
        tile = self._rng.normal(mean, std, size=min(n, 1 << 20))
        flat = np.resize(tile, n)
        np.clip(flat, 0, 65535, out=flat)
        buf.reshape(-1)[:] = flat.astype(buf.dtype, copy=False)

    def snap(self, cam_id: int, buf: Any, exposure_us: int, *,
             timeout_s: float | None = None, is_dark: bool = False) -> float:
        if self._video:
            raise A.AsiError("ASIStartExposure", 14)
        t0 = time.perf_counter()
        time.sleep(min(exposure_us / 1e6, 0.05))
        self._fill(buf)
        return time.perf_counter() - t0

    def start_video(self, cam_id: int) -> None:
        self._video = True
        self._last_frame_t = time.perf_counter()

    def stop_video(self, cam_id: int) -> int:
        self._video = False
        return 0

    def get_video_data(self, cam_id: int, buf: Any, wait_ms: int) -> int:
        if not self._video:
            return 12
        px = self._roi.width * self._roi.height
        period = max(self._values[A.EXPOSURE] / 1e6, px * 2 / 400e6)  # ~400 MB/s USB3
        dt = self._last_frame_t + period - time.perf_counter()
        if dt > 0:
            time.sleep(dt)
        self._last_frame_t = time.perf_counter()
        return 0
