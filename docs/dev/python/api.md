# Python API reference

!!! info "You'll learn / Needs"
    **You'll learn:** every property, metadata key and error of `ZWOASI-Camera`, for lookup.
    **Needs:** Python lessons [00](00-hello.md)–[04](04-dark-calibration.md).

```python
from pymmcore_plus import CMMCorePlus

core = CMMCorePlus(mm_path=mm_dir)               # folder holding mmgr_dal_ZWOASI
core.loadDevice("Camera", "ZWOASI", "ZWOASI-Camera")
core.setProperty("Camera", "Camera", "0: ZWO ASI6200MM Pro")  # optional, pre-init
core.initializeDevice("Camera")
core.setCameraDevice("Camera")
```

Module `ZWOASI`, device `ZWOASI-Camera`, device interface 75 (pymmcore
12.5.1.75.\*). Everything else goes through the standard `CMMCorePlus`
calls: `setProperty` / `getProperty`, `setExposure`, `setROI`, `snap`,
`startSequenceAcquisition`, `popNextImageAndMD`.

## Properties

Only properties the connected camera supports are created
(`ASIGetControlCaps`); limits come from the camera. Values below are the
ASI6200MM Pro's (the mock SDK reports the same). "Default" is the value right
after `initializeDevice`.

### Identity and status (read-only)

| Property | Type | ASI6200 value | SDK source |
|---|---|---|---|
| `CameraName` | string | `ZWO ASI6200MM Pro` | `ASI_CAMERA_INFO.Name` |
| `CameraID` | int | `0` | `ASI_CAMERA_INFO.CameraID` |
| `SerialNumber` | string | 16 hex digits; absent if the camera has none | `ASIGetSerialNumber` |
| `SDKVersion` | string | `1, 42, 0, 0` | `ASIGetSDKVersion` |
| `USB Host` | string | `USB3` / `USB2` | `IsUSB3Host` |
| `BitDepth` | int | `16` | `ASI_CAMERA_INFO.BitDepth` (ADC bits, not the container) |
| `PixelSize (um)` | float | `3.76` | `ASI_CAMERA_INFO.PixelSize` |
| `CCDTemperature` | float | °C | `ASI_TEMPERATURE` ÷ 10 |
| `Cooler Power Percentage` | int | 0–100 | `ASI_COOLER_POWER_PERC` |
| `DroppedFrames` | int | since the last sequence start | `ASIGetDroppedFrames` |
| `Preset Gain LowestRN` | int | `300` | `ASIGetGainOffset` |
| `Preset Offset LowestRN` | int | `50` | `ASIGetGainOffset` (clips; see [Presets](../../user/presets.md)) |
| `Preset Offset HighestDR` | int | `10` | `ASIGetGainOffset` (clips) |
| `usbfs_memory_mb` | int | Linux only | `/sys/module/usbcore/parameters/usbfs_memory_mb` |
| `Description` | string | | |

### Settings

| Property | Type | Values (ASI6200) | Default | Pre-init | Effect | SDK control |
|---|---|---|---|---|---|---|
| `Camera` | string | `<index>: <name>` of each connected camera | first camera | **yes** | which camera to open | `ASIGetCameraProperty` |
| `Exposure` | float, ms | 0.032 – 2 000 000 | 10 | | µs resolution; 1.234 ms stays 1.234 | `ASI_EXPOSURE` (µs) |
| `Binning` | int | 1, 2, 3, 4 | 1 | | resets the ROI to the full frame at the new bin; software bin unless *Hardware Bin* is on | `ASISetROIFormat` |
| `PixelType` | string | `RAW16`, `RAW8` (+ `RAW<n>` below 16 bits) | `RAW16` | | RAW16 turns *High Speed Mode* off | `ASI_IMG_TYPE` |
| `Gain` | int | 0 – 700 | **0** | | 100 = high-conversion-gain switch point | `ASI_GAIN` |
| `Offset` | int | 0 – 200 | **20** | | ~10 ADU per step at gain 0; ≥ 20 at gain 0 | `ASI_OFFSET` |
| `Hardware Bin` | string | `off`, `on` | `off` | | bins on the sensor: faster, noisier, own dark level; width ≤ 3176 at bin 3 | `ASI_HARDWARE_BIN` |
| `High Speed Mode` | string | `off`, `on` | `off` | | **RAW8 only**; refused with RAW16 | `ASI_HIGH_SPEED_MODE` |
| `Flip` | string | `none`, `horz`, `vert`, `both` | `none` | | ROI coordinates follow the flipped image | `ASI_FLIP` |
| `TriggerMode` | string | `internal` (+ trigger modes on trigger cameras) | `internal` | | | `ASISetCameraMode` |
| `USBTraffic` | int | 40 – 100 | 100 on USB3 | | USB bandwidth share; at 50 the full-frame rate halves | `ASI_BANDWIDTHOVERLOAD` |
| `USBTraffic Auto` | string | `off`, `on` | `off` | | | auto flag of `ASI_BANDWIDTHOVERLOAD` |
| `Exp Auto`, `Gain Auto` | string | `off`, `on` | `off` | | ZWO auto exposure / gain | auto flags |
| `Target Temperature` | int, °C | −40 – 30 | 0 | | cooler set point | `ASI_TARGET_TEMP` |
| `Cooler Switch` | string | `off`, `on` | `off` | | | `ASI_COOLER_ON` |
| `Cooler warm-up on close (s)` | int | 0 – 1800 | 180 | | on close, raise the target in steps for up to this long, then cooler off; 0 = off at once | adapter |
| `Anti-dew Switch` | string | `off`, `on` | `off` | | window heater | `ASI_ANTI_DEW_HEATER` |
| `Fan` | int | 0 – 255 (`off`/`on` on cameras without speed control) | 255 | | | `ASI_FAN_ADJUST` / `ASI_FAN_ON` |
| `Power LED Brightness` | int | 0 – 255 | 255 | | | `ASI_PWRLED_BRIGNT` |
| `Gamma` | int | camera range | camera default | | 8-bit output only | `ASI_GAMMA` |
| `White Balance Red`, `White Balance Blue`, `White Balance Auto` | | colour cameras only | | | | `ASI_WB_R`, `ASI_WB_B` |

`TransposeCorrection`, `TransposeMirrorX/Y` and `TransposeXY` are
Micro-Manager's standard image-transpose properties.

## Per-frame metadata

Every image from a sequence (`popNextImageAndMD`) carries:

| Key | Value |
|---|---|
| `ImageNumber` | frame index in this sequence, from 0 |
| `Camera` | the device label |
| `Binning` | the bin of this sequence |
| `ZWOASI-FrameIndex` | same as `ImageNumber` |
| `ZWOASI-SDKDroppedFrames` | frames the SDK dropped since the start of this sequence (counted by the SDK, not guessed from gaps) |
| `ZWOASI-ElapsedMs` | ms since the sequence started, when the frame arrived |
| `ZWOASI-HardwareBin` | `1` / `0`: readout mode of this sequence |
| `ZWOASI-HighSpeedMode` | `1` / `0` |
| `ZWOASI-PixelType` | `RAW16` / `RAW8` |

A snap (`snapImage` / `getImage`) has no per-frame metadata.

## Errors

`CMMCorePlus` raises `RuntimeError` when the adapter refuses a call. The
message names the call; the adapter's reason is in the Micro-Manager core
log (`CoreLog*.txt`):

```python
try:
    core.setProperty("Camera", "High Speed Mode", "on")  # with RAW16
except RuntimeError as e:
    print(e)  # Cannot set property "High Speed Mode" to "on"
```

| Code | Meaning |
|---|---|
| 10099 | the request is not valid for this camera; the text says why, e.g. *High Speed Mode is RAW8-only*, *binning 5 not supported*, *exposure in progress* |
| 10100 + n | ZWO SDK error `n` (`ASI_ERROR_CODE`), text *ZWO SDK error: ASI_ERROR_…*, e.g. 10111 = `ASI_ERROR_TIMEOUT` |

Values outside a property's limits (`Gain` 900) are refused by Micro-Manager
before they reach the adapter, with the same `RuntimeError`.

A requested ROI that breaks the camera's alignment rules is not an error: it
is moved to the nearest legal ROI and `getROI()` returns what was applied
(`setROI(1, 1, 3, 3)` → `[2, 2, 8, 2]` on the ASI6200). The rules are in
[Camera rules](../camera-rules.md).

Next: [C++ 00 Hello world](../cpp/00-hello.md).
