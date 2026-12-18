# C++ API reference

!!! info "You'll learn / Needs"
    **You'll learn:** every public type and function of `zwo::core` (`src/core/include/zwo/camera.hpp`), and which adapter property calls which method.
    **Needs:** C++ lessons [00](00-hello.md)–[02](02-add-property.md).

```cpp
#include "zwo/camera.hpp"   // target zwo::core; C++17

zwo::Camera cam(0);          // open camera 0, safe defaults (Rule 10)
cam.set_roi({0, 0, 2048, 2048, 1});
cam.set_exposure_us(10'000);
const auto& frame = cam.snap();
```

The header is the source of truth; each declaration there has a comment.
`tests/python/test_docs_snippets.py` fails if a public function in the header
is missing from this page.

## Errors

| Type | Thrown when | Holds |
|---|---|---|
| `zwo::SdkError` (`std::runtime_error`) | an SDK call returns an error | `code()`: the `ASI_ERROR_CODE`; `what()` names the call |
| `zwo::UsageError` (`std::invalid_argument`) | the camera cannot honour the request: illegal ROI in strict mode, unsupported bin or format, High Speed Mode with RAW16, trigger mode on a non-trigger camera, a call during a snap, a second `start_video` | message |

`error_name(code)` gives the name of an `ASI_ERROR_CODE`
(`"ASI_ERROR_TIMEOUT"`).

## Free functions

| Function | Returns |
|---|---|
| `camera_count()` | number of connected cameras; opens none |
| `camera_info(index)` | `ASI_CAMERA_INFO` of camera `index`, without opening it |
| `sdk_version()` | `ASIGetSDKVersion` text |
| `usbfs_memory_mb()` | Linux: `/sys/module/usbcore/parameters/usbfs_memory_mb`; `std::nullopt` elsewhere ([Rule 6](../camera-rules.md#rule-6-usbfs-on-linux)) |
| `quirks_for(name)` | the `ModelQuirks` measured for a model name ([Rule 9](../camera-rules.md#rule-9-hardware-bin-quirks)) |
| `align_roi(requested, max_w, max_h, strict)` | the legal ROI inside the request; pure, no SDK ([Rule 1](../camera-rules.md#rule-1-binning-first-align-read-back)) |
| `unflip_roi(roi, flip, max_w, max_h)` | an ROI in flipped image coordinates mapped to sensor coordinates (its own inverse) |
| `video_timeout_ms(exposure_us, readout_ms)` | the `ASIGetVideoData` wait ([Rule 3](../camera-rules.md#rule-3-video-wait)) |
| `shift_raw16_to_lsb(data, count, bit_depth)` | shifts MSB-aligned RAW16 data down in place ([Rule 4](../camera-rules.md#rule-4-bit-depth)) |
| `to_string(PixelFormat)`, `is_16bit`, `sdk_image_type`, `bytes_per_pixel` | facts about a `PixelFormat` |

## Types

| Type | Fields / values |
|---|---|
| `Roi` | `x`, `y`, `width`, `height`, `bin`, all in **binned** pixels; width/height 0 = full frame |
| `PixelFormat` | `RAW8`, `RAW16`, `RAW16_LSB` (only below 16-bit sensors), `Y8`, `RGB24` |
| `Mode` | `Idle`, `Snap`, `Video` |
| `FrameView` | `data` (valid only in the callback), `size_bytes`, `width`, `height`, `bytes_per_pixel`, `bit_depth`, `format`, `index`, `sdk_dropped`, `elapsed_ms` |
| `FrameCallback` | `bool(const FrameView&)`: return `false` to stop |
| `StreamFinishedCallback` | `void(int sdk_code)`: once, when the stream ends |
| `GainOffsetPresets` | `offset_highest_dr`, `offset_unity_gain`, `gain_lowest_rn`, `offset_lowest_rn` |
| `ModelQuirks` | `hw_bin_max_width` (bin → usable width), `default_gain`, `default_offset` (−1: SDK default) |
| `WarmUpOptions` | `max_total` (180 s), `step_c` (5 °C), `step_interval` (60 s), `idle_power_percent` (5) |

Constants: `kWidthMultiple` 8, `kHeightMultiple` 2, `kStartMultiple` 2,
`kFirstFrameReadoutMs` 1000, `kRecommendedUsbfsMemoryMb` 200.

## `zwo::Camera`

Not copyable. One object per open camera; the destructor stops a stream and
closes the camera, which switches the cooler off: call
`warm_up_and_cooler_off()` first if the cooler was on.

### Description

| Method | Returns |
|---|---|
| `Camera(index)` | opens camera `index` and calls `apply_safe_defaults()` |
| `info()`, `id()` | `ASI_CAMERA_INFO`; its `CameraID` |
| `sensor_bit_depth()` | `ASI_CAMERA_INFO.BitDepth`, the ADC depth |
| `supported_bins()`, `supported_formats()` | what the camera offers |
| `controls()`, `caps(type)`, `has_control(type)` | `ASI_CONTROL_CAPS` of every control; one; whether it exists |
| `gain_offset_presets()` | `ASIGetGainOffset` |
| `serial_number()` | 16 hex digits, or `std::nullopt` ([lesson 02](02-add-property.md)) |
| `quirks()` | this model's `ModelQuirks` |
| `max_binned_width(bin)` | widest usable binned frame with the current Hardware Bin setting |

### Settings

| Method | Notes |
|---|---|
| `apply_safe_defaults()` | sets every mode-relevant control explicitly ([Rule 10](../camera-rules.md#rule-10-set-everything-on-open)) |
| `get_control(type, &is_auto)`, `set_control(type, value, is_auto)` | any `ASI_CONTROL_TYPE`; Hardware Bin and High Speed Mode stop a stream first; High Speed Mode in RAW16 throws ([Rule 8](../camera-rules.md#rule-8-high-speed-mode-is-raw8-only)) |
| `exposure_us()`, `set_exposure_us(us)` | microseconds; also recomputes the video wait |
| `current_video_timeout_ms()`, `readout_estimate_ms()` | Rule 3 state |
| `temperature_c()` | sensor °C |
| `set_roi(roi, strict)`, `clear_roi(bin)`, `roi()` | binning first, aligned, read back; returns the ROI applied; stops a stream first |
| `pixel_format()`, `set_pixel_format(f)` | a 16-bit format switches High Speed Mode off |
| `output_bit_depth()`, `output_bytes_per_pixel()`, `frame_bytes()` | of the current output format |
| `is_trigger_camera()`, `supported_modes()`, `camera_mode()`, `set_camera_mode(m)` | [Rule 5](../camera-rules.md#rule-5-trigger-modes) |
| `warm_up_and_cooler_off(options, progress)` | raises the target step by step, then cooler off; blocks; `true` if it reached idle power |

### Acquisition

| Method | Notes |
|---|---|
| `mode()`, `is_streaming()` | `Idle` / `Snap` / `Video` |
| `snap()`, `last_snap()` | blocks; stops a stream first; buffer valid until the next snap or format change |
| `start_video(on_frame, max_frames, on_finished)` | returns at once; one stream thread; `max_frames` ≤ 0 runs until stopped |
| `stop_video()` | flag, join, then `ASIStopVideoCapture`; safe when idle; throws from inside the callback |
| `dropped_frames()` | `ASIGetDroppedFrames` |

[Lesson 01](01-stream.md) shows the state machine and what each call does
while streaming.

## Adapter property → core

`src/mm/ZWOASI.cpp` creates each property only if `has_control()` (or the
matching query) says the camera supports it. The values are in the
[Python API](../python/api.md#properties) table.

| Property | Core call |
|---|---|
| `Camera` (pre-init) | `camera_count()`, `camera_info(i)` |
| `CameraName`, `CameraID`, `USB Host`, `PixelSize (um)` | `info()` |
| `SDKVersion` | `sdk_version()` |
| `SerialNumber` | `serial_number()` |
| `BitDepth` | `sensor_bit_depth()` |
| `Binning` | `set_roi()` at the new bin, full frame |
| `PixelType` | `set_pixel_format()` |
| `Exposure` | `set_exposure_us()` (ms × 1000) |
| `CCDTemperature` | `temperature_c()` |
| `Gain`, `Offset`, `USBTraffic`, `Gamma`, `Target Temperature`, `Cooler Power Percentage`, `White Balance Red/Blue`, `Fan`, `Power LED Brightness` | `get_control` / `set_control` (table `kIntControls`) |
| `Cooler Switch`, `Anti-dew Switch`, `High Speed Mode`, `Hardware Bin`, `Fan` (on/off cameras) | `set_control(type, 0/1)` (table `kSwitchControls`) |
| `USBTraffic Auto`, `Exp Auto`, `Gain Auto`, `White Balance Auto` | `set_control(type, value, is_auto)` (table `kAutoControls`) |
| `Flip` | `set_control(ASI_FLIP, …)`; the ROI follows `unflip_roi()` |
| `TriggerMode` | `supported_modes()`, `set_camera_mode()` |
| `Preset Gain LowestRN`, `Preset Offset LowestRN`, `Preset Offset HighestDR` | `gain_offset_presets()` |
| `DroppedFrames` | `dropped_frames()` |
| `Cooler warm-up on close (s)` | `WarmUpOptions::max_total` for `warm_up_and_cooler_off()` in `Shutdown()` |
| `usbfs_memory_mb` | `usbfs_memory_mb()` |

`SnapImage` calls `snap()`; `StartSequenceAcquisition` calls
`start_video()` with a callback that calls `InsertImage`; ROI calls go to
`set_roi()`.

Next: [Template guide](../template.md).
