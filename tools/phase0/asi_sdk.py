"""Minimal ctypes binding of the ZWO ASI camera SDK (header V1.42).

Why not just ``zwoasi``?  ``zwoasi`` validates ROI sizes in Python and raises
``ValueError`` before the SDK is called, hides raw SDK return codes and (in
some releases) does not wrap every entry point.  The Phase 0 fixture capture
needs the *raw* SDK behaviour (e.g. the error code of an illegal ROI width),
so this module talks to the very same shared library directly.  ``zwoasi`` is
still imported opportunistically to report its version in the fixtures.

Every call returns/raises with the SDK's integer error code preserved in
:class:`AsiError.code`.  :meth:`AsiSdk.try_call` returns the raw code instead
of raising (used by probes).
"""

from __future__ import annotations

import ctypes as c
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# --------------------------------------------------------------------------- #
# Constants (ASICamera2.h V1.42)
# --------------------------------------------------------------------------- #

ERROR_NAMES: dict[int, str] = {
    0: "ASI_SUCCESS",
    1: "ASI_ERROR_INVALID_INDEX",
    2: "ASI_ERROR_INVALID_ID",
    3: "ASI_ERROR_INVALID_CONTROL_TYPE",
    4: "ASI_ERROR_CAMERA_CLOSED",
    5: "ASI_ERROR_CAMERA_REMOVED",
    6: "ASI_ERROR_INVALID_PATH",
    7: "ASI_ERROR_INVALID_FILEFORMAT",
    8: "ASI_ERROR_INVALID_SIZE",
    9: "ASI_ERROR_INVALID_IMGTYPE",
    10: "ASI_ERROR_OUTOF_BOUNDARY",
    11: "ASI_ERROR_TIMEOUT",
    12: "ASI_ERROR_INVALID_SEQUENCE",
    13: "ASI_ERROR_BUFFER_TOO_SMALL",
    14: "ASI_ERROR_VIDEO_MODE_ACTIVE",
    15: "ASI_ERROR_EXPOSURE_IN_PROGRESS",
    16: "ASI_ERROR_GENERAL_ERROR",
    17: "ASI_ERROR_INVALID_MODE",
    18: "ASI_ERROR_GPS_NOT_SUPPORTED",
    19: "ASI_ERROR_GPS_VER_ERR",
    20: "ASI_ERROR_GPS_FPGA_ERR",
    21: "ASI_ERROR_GPS_PARAM_OUT_OF_RANGE",
    22: "ASI_ERROR_GPS_DATA_INVALID",
}

# ASI_IMG_TYPE
IMG_RAW8, IMG_RGB24, IMG_RAW16, IMG_Y8, IMG_END = 0, 1, 2, 3, -1
IMG_BYTES = {IMG_RAW8: 1, IMG_RGB24: 3, IMG_RAW16: 2, IMG_Y8: 1}

# ASI_CONTROL_TYPE (subset used here)
GAIN = 0
EXPOSURE = 1  # microseconds
OFFSET = 5
BANDWIDTHOVERLOAD = 6
TEMPERATURE = 8  # value is 10 * degC
HIGH_SPEED_MODE = 14
COOLER_POWER_PERC = 15
TARGET_TEMP = 16  # degC
COOLER_ON = 17

# ASI_EXPOSURE_STATUS
EXP_IDLE, EXP_WORKING, EXP_SUCCESS, EXP_FAILED = 0, 1, 2, 3

MODE_END = -1


# --------------------------------------------------------------------------- #
# Structures
# --------------------------------------------------------------------------- #


class ASI_CAMERA_INFO(c.Structure):
    _fields_ = [
        ("Name", c.c_char * 64),
        ("CameraID", c.c_int),
        ("MaxHeight", c.c_long),
        ("MaxWidth", c.c_long),
        ("IsColorCam", c.c_int),
        ("BayerPattern", c.c_int),
        ("SupportedBins", c.c_int * 16),
        ("SupportedVideoFormat", c.c_int * 8),
        ("PixelSize", c.c_double),
        ("MechanicalShutter", c.c_int),
        ("ST4Port", c.c_int),
        ("IsCoolerCam", c.c_int),
        ("IsUSB3Host", c.c_int),
        ("IsUSB3Camera", c.c_int),
        ("ElecPerADU", c.c_float),
        ("BitDepth", c.c_int),
        ("IsTriggerCam", c.c_int),
        ("Unused", c.c_char * 16),
    ]


class ASI_CONTROL_CAPS(c.Structure):
    _fields_ = [
        ("Name", c.c_char * 64),
        ("Description", c.c_char * 128),
        ("MaxValue", c.c_long),
        ("MinValue", c.c_long),
        ("DefaultValue", c.c_long),
        ("IsAutoSupported", c.c_int),
        ("IsWritable", c.c_int),
        ("ControlType", c.c_int),
        ("Unused", c.c_char * 32),
    ]


class ASI_ID(c.Structure):
    _fields_ = [("id", c.c_ubyte * 8)]


class ASI_SUPPORTED_MODE(c.Structure):
    _fields_ = [("SupportedCameraMode", c.c_int * 16)]


def _s(b: bytes) -> str:
    return b.split(b"\0", 1)[0].decode("utf-8", errors="replace")


def camera_info_to_dict(ci: ASI_CAMERA_INFO) -> dict[str, Any]:
    """ASI_CAMERA_INFO verbatim (field names as in the header).

    ``SupportedBins`` is trimmed at the first 0, ``SupportedVideoFormat`` at
    ``ASI_IMG_END`` (-1).  ASI_BOOL fields are kept as ints (0/1) exactly as
    the SDK reports them.
    """
    bins: list[int] = []
    for v in ci.SupportedBins:
        if v == 0:
            break
        bins.append(int(v))
    fmts: list[int] = []
    for v in ci.SupportedVideoFormat:
        if v == IMG_END:
            break
        fmts.append(int(v))
    return {
        "Name": _s(ci.Name),
        "CameraID": int(ci.CameraID),
        "MaxHeight": int(ci.MaxHeight),
        "MaxWidth": int(ci.MaxWidth),
        "IsColorCam": int(ci.IsColorCam),
        "BayerPattern": int(ci.BayerPattern),
        "SupportedBins": bins,
        "SupportedVideoFormat": fmts,
        "PixelSize": float(ci.PixelSize),
        "MechanicalShutter": int(ci.MechanicalShutter),
        "ST4Port": int(ci.ST4Port),
        "IsCoolerCam": int(ci.IsCoolerCam),
        "IsUSB3Host": int(ci.IsUSB3Host),
        "IsUSB3Camera": int(ci.IsUSB3Camera),
        "ElecPerADU": round(float(ci.ElecPerADU), 6),
        "BitDepth": int(ci.BitDepth),
        "IsTriggerCam": int(ci.IsTriggerCam),
    }


def control_caps_to_dict(cc: ASI_CONTROL_CAPS) -> dict[str, Any]:
    return {
        "ControlType": int(cc.ControlType),
        "Name": _s(cc.Name),
        "Description": _s(cc.Description),
        "MaxValue": int(cc.MaxValue),
        "MinValue": int(cc.MinValue),
        "DefaultValue": int(cc.DefaultValue),
        "IsAutoSupported": int(cc.IsAutoSupported),
        "IsWritable": int(cc.IsWritable),
    }


# --------------------------------------------------------------------------- #
# Errors
# --------------------------------------------------------------------------- #


class AsiError(RuntimeError):
    def __init__(self, func: str, code: int) -> None:
        self.func = func
        self.code = int(code)
        self.code_name = ERROR_NAMES.get(self.code, f"UNKNOWN_{self.code}")
        super().__init__(f"{func} failed: {self.code_name} ({self.code})")


@dataclass
class Roi:
    width: int
    height: int
    bin: int
    img_type: int


# --------------------------------------------------------------------------- #
# Library wrapper
# --------------------------------------------------------------------------- #


_PROTOTYPES: dict[str, tuple[Any, list[Any]]] = {
    "ASIGetNumOfConnectedCameras": (c.c_int, []),
    "ASIGetCameraProperty": (c.c_int, [c.POINTER(ASI_CAMERA_INFO), c.c_int]),
    "ASIOpenCamera": (c.c_int, [c.c_int]),
    "ASIInitCamera": (c.c_int, [c.c_int]),
    "ASICloseCamera": (c.c_int, [c.c_int]),
    "ASIGetNumOfControls": (c.c_int, [c.c_int, c.POINTER(c.c_int)]),
    "ASIGetControlCaps": (c.c_int, [c.c_int, c.c_int, c.POINTER(ASI_CONTROL_CAPS)]),
    "ASIGetControlValue": (c.c_int, [c.c_int, c.c_int, c.POINTER(c.c_long), c.POINTER(c.c_int)]),
    "ASISetControlValue": (c.c_int, [c.c_int, c.c_int, c.c_long, c.c_int]),
    "ASISetROIFormat": (c.c_int, [c.c_int, c.c_int, c.c_int, c.c_int, c.c_int]),
    "ASIGetROIFormat": (c.c_int, [c.c_int, c.POINTER(c.c_int), c.POINTER(c.c_int),
                                  c.POINTER(c.c_int), c.POINTER(c.c_int)]),
    "ASISetStartPos": (c.c_int, [c.c_int, c.c_int, c.c_int]),
    "ASIGetStartPos": (c.c_int, [c.c_int, c.POINTER(c.c_int), c.POINTER(c.c_int)]),
    "ASIGetDroppedFrames": (c.c_int, [c.c_int, c.POINTER(c.c_int)]),
    "ASIStartVideoCapture": (c.c_int, [c.c_int]),
    "ASIStopVideoCapture": (c.c_int, [c.c_int]),
    "ASIGetVideoData": (c.c_int, [c.c_int, c.c_void_p, c.c_long, c.c_int]),
    "ASIStartExposure": (c.c_int, [c.c_int, c.c_int]),
    "ASIStopExposure": (c.c_int, [c.c_int]),
    "ASIGetExpStatus": (c.c_int, [c.c_int, c.POINTER(c.c_int)]),
    "ASIGetDataAfterExp": (c.c_int, [c.c_int, c.c_void_p, c.c_long]),
    "ASIGetGainOffset": (c.c_int, [c.c_int, c.POINTER(c.c_int), c.POINTER(c.c_int),
                                   c.POINTER(c.c_int), c.POINTER(c.c_int)]),
    "ASIGetSDKVersion": (c.c_char_p, []),
    "ASIGetCameraSupportMode": (c.c_int, [c.c_int, c.POINTER(ASI_SUPPORTED_MODE)]),
    "ASIGetCameraMode": (c.c_int, [c.c_int, c.POINTER(c.c_int)]),
    "ASIGetSerialNumber": (c.c_int, [c.c_int, c.POINTER(ASI_ID)]),
}


class AsiSdk:
    """Thin, explicit wrapper around ``ASICamera2``. One instance per process."""

    def __init__(self, lib_path: str | Path) -> None:
        self.path = str(lib_path)
        try:
            self.lib = c.CDLL(self.path)
        except OSError as exc:
            raise OSError(
                f"Could not load the ASI SDK library {self.path}: {exc}. "
                "Check it is the 64-bit build for this OS/architecture."
            ) from exc
        self.missing_symbols: list[str] = []
        for name, (restype, argtypes) in _PROTOTYPES.items():
            fn = getattr(self.lib, name, None)
            if fn is None:
                self.missing_symbols.append(name)
                continue
            fn.restype = restype
            fn.argtypes = argtypes

    # -- plumbing ---------------------------------------------------------- #

    def has(self, name: str) -> bool:
        return name not in self.missing_symbols and hasattr(self.lib, name)

    def _fn(self, name: str) -> Callable[..., Any]:
        if not self.has(name):
            raise AttributeError(f"{name} is not exported by {self.path} (SDK too old?)")
        return getattr(self.lib, name)

    def try_call(self, name: str, *args: Any) -> int:
        """Call an ``ASI_ERROR_CODE`` function and return the raw code."""
        return int(self._fn(name)(*args))

    def call(self, name: str, *args: Any) -> None:
        rc = self.try_call(name, *args)
        if rc != 0:
            raise AsiError(name, rc)

    # -- API ---------------------------------------------------------------- #

    def sdk_version(self) -> str:
        if not self.has("ASIGetSDKVersion"):
            return "unknown"
        v = self._fn("ASIGetSDKVersion")()
        return v.decode(errors="replace") if v else "unknown"

    def num_cameras(self) -> int:
        return int(self._fn("ASIGetNumOfConnectedCameras")())

    def camera_info(self, index: int) -> ASI_CAMERA_INFO:
        ci = ASI_CAMERA_INFO()
        self.call("ASIGetCameraProperty", c.byref(ci), index)
        return ci

    def open(self, cam_id: int) -> None:
        self.call("ASIOpenCamera", cam_id)
        self.call("ASIInitCamera", cam_id)

    def close(self, cam_id: int) -> int:
        return self.try_call("ASICloseCamera", cam_id)

    def serial(self, cam_id: int) -> str | None:
        if not self.has("ASIGetSerialNumber"):
            return None
        sn = ASI_ID()
        if self.try_call("ASIGetSerialNumber", cam_id, c.byref(sn)) != 0:
            return None
        return bytes(sn.id).hex()

    def control_caps(self, cam_id: int) -> list[ASI_CONTROL_CAPS]:
        n = c.c_int()
        self.call("ASIGetNumOfControls", cam_id, c.byref(n))
        out = []
        for i in range(n.value):
            cc = ASI_CONTROL_CAPS()
            self.call("ASIGetControlCaps", cam_id, i, c.byref(cc))
            out.append(cc)
        return out

    def get_control(self, cam_id: int, ctrl: int) -> tuple[int, bool]:
        v, a = c.c_long(), c.c_int()
        self.call("ASIGetControlValue", cam_id, ctrl, c.byref(v), c.byref(a))
        return int(v.value), bool(a.value)

    def set_control(self, cam_id: int, ctrl: int, value: int, auto: bool = False) -> None:
        self.call("ASISetControlValue", cam_id, ctrl, int(value), int(auto))

    def set_roi_format(self, cam_id: int, w: int, h: int, bin_: int, img: int) -> int:
        """Raw code (0 on success): probes need the code, so this never raises."""
        return self.try_call("ASISetROIFormat", cam_id, w, h, bin_, img)

    def get_roi_format(self, cam_id: int) -> Roi:
        w, h, b, t = c.c_int(), c.c_int(), c.c_int(), c.c_int()
        self.call("ASIGetROIFormat", cam_id, c.byref(w), c.byref(h), c.byref(b), c.byref(t))
        return Roi(w.value, h.value, b.value, t.value)

    def set_start_pos(self, cam_id: int, x: int, y: int) -> int:
        return self.try_call("ASISetStartPos", cam_id, x, y)

    def get_start_pos(self, cam_id: int) -> tuple[int, int]:
        x, y = c.c_int(), c.c_int()
        self.call("ASIGetStartPos", cam_id, c.byref(x), c.byref(y))
        return x.value, y.value

    def gain_offset(self, cam_id: int) -> dict[str, int]:
        a, b, g, d = c.c_int(), c.c_int(), c.c_int(), c.c_int()
        self.call("ASIGetGainOffset", cam_id, c.byref(a), c.byref(b), c.byref(g), c.byref(d))
        return {"Offset_HighestDR": a.value, "Offset_UnityGain": b.value,
                "Gain_LowestRN": g.value, "Offset_LowestRN": d.value}

    def supported_modes(self, cam_id: int) -> list[int]:
        m = ASI_SUPPORTED_MODE()
        self.call("ASIGetCameraSupportMode", cam_id, c.byref(m))
        out: list[int] = []
        for v in m.SupportedCameraMode:
            if v == MODE_END:
                break
            out.append(int(v))
        return out

    def dropped_frames(self, cam_id: int) -> int:
        n = c.c_int()
        self.call("ASIGetDroppedFrames", cam_id, c.byref(n))
        return int(n.value)

    # -- acquisition -------------------------------------------------------- #

    def snap(self, cam_id: int, buf: Any, exposure_us: int, *,
             timeout_s: float | None = None, is_dark: bool = False) -> float:
        """Single exposure (snap mode) into ``buf`` (writable buffer, e.g. numpy).

        Returns the wall time in seconds from start to data-in-buffer.
        Always calls ``ASIStopExposure`` if the exposure did not finish.
        """
        if timeout_s is None:
            timeout_s = 2 * exposure_us / 1e6 + 10.0
        st = c.c_int()
        t0 = time.perf_counter()
        self.call("ASIStartExposure", cam_id, int(is_dark))
        finished = False
        try:
            while True:
                self.call("ASIGetExpStatus", cam_id, c.byref(st))
                if st.value != EXP_WORKING:
                    break
                if time.perf_counter() - t0 > timeout_s:
                    raise TimeoutError(f"snap did not finish within {timeout_s:.1f}s")
                time.sleep(0.002)
            if st.value != EXP_SUCCESS:
                raise RuntimeError(f"exposure failed (ASI_EXPOSURE_STATUS={st.value})")
            finished = True
            ptr, size = _buffer_ptr(buf)
            self.call("ASIGetDataAfterExp", cam_id, ptr, size)
            return time.perf_counter() - t0
        finally:
            if not finished:
                self.try_call("ASIStopExposure", cam_id)

    def start_video(self, cam_id: int) -> None:
        self.call("ASIStartVideoCapture", cam_id)

    def stop_video(self, cam_id: int) -> int:
        return self.try_call("ASIStopVideoCapture", cam_id)

    def get_video_data(self, cam_id: int, buf: Any, wait_ms: int) -> int:
        ptr, size = _buffer_ptr(buf)
        return self.try_call("ASIGetVideoData", cam_id, ptr, size, int(wait_ms))


def _buffer_ptr(buf: Any) -> tuple[c.c_void_p, int]:
    """(pointer, nbytes) of a writable numpy array / bytearray."""
    try:
        import numpy as np
        if isinstance(buf, np.ndarray):
            if not buf.flags.c_contiguous or not buf.flags.writeable:
                raise ValueError("buffer must be a writable C-contiguous array")
            return c.c_void_p(buf.ctypes.data), int(buf.nbytes)
    except ImportError:
        pass
    mv = memoryview(buf)
    if mv.readonly:
        raise ValueError("buffer must be writable")
    arr = (c.c_char * mv.nbytes).from_buffer(buf)
    return c.cast(arr, c.c_void_p), mv.nbytes


def video_wait_ms(exposure_us: int) -> int:
    """ZWO's recommended ASIGetVideoData timeout: 2 * exposure + 500 ms."""
    return int(2 * exposure_us / 1000 + 500)
