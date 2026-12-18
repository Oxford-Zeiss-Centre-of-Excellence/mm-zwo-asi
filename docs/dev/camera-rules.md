# Camera rules

!!! summary "Read this first"
    Each rule is a behaviour of the ZWO SDK or the ASI6200 that broke
    something. Each is **enforced in `src/core`**, **reproduced by the mock
    SDK** (so a regression fails a test) and **tested** (test names below).
    Code comments cite rules as `Rule N`. This page says why; the methods
    are in the [C++ API reference](cpp/api.md).

| # | Rule | Core | Test |
|---|---|---|---|
| 1 | Binning before ROI; align width ×8, height ×2, start ×2, inward; read back size **and** start | `align_roi`, `set_roi` | `rule1_*`, `test_roi_aligned_*` |
| 2 | Never mix snap and video; stop video and join the thread first | `stop_video_locked`, `snap` | `rule2_*`, `test_continuous_then_snap` |
| 3 | Video wait = `2 × exposure + max(500, 2 × readout)` ms | `video_timeout_ms`, `stream_loop` | `rule3_*`, `test_long_exposure_live_*` |
| 4 | Report `BitDepth` as-is; shift only sensors < 16 bit | `post_process`, `output_bit_depth` | `rule4_*`, `test_12bit_model` |
| 5 | Trigger modes only if `IsTriggerCam` | `set_camera_mode` | `rule5_*` |
| 6 | Linux: warn when `usbfs_memory_mb < 200` | `usbfs_memory_mb` | `test_usbfs_property_on_linux` |
| 7 | CMake reads `DEVICE_INTERFACE_VERSION`; it must equal pymmcore's | `cmake/FetchMMDevice.cmake` | `test_device_interface_version_matches_pymmcore` |
| 8 | High Speed Mode only with RAW8 | `set_control`, `set_pixel_format` | `rule8_*`, `test_high_speed_mode_is_raw8_only` |
| 9 | Hardware bin quirks: ASI6200 hardware bin 3 width ≤ 3176 | `quirks_for`, `max_width_locked` | `rule9_*`, `test_hardware_bin3_width_limited` |
| 10 | Never trust the state left by the last session; set every mode on open | `apply_safe_defaults` | `rule10_*`, `test_reopen_ignores_leftover_camera_state` |

## Rule 1 — binning first, align, read back

The legal ROI grid depends on the bin, so the bin is applied first and the ROI
is aligned in binned coordinates: width multiple of 8, height multiple of 2,
start multiple of 2, rounded inward (never grows into pixels the user did not
ask for). `strict` raises instead of adjusting.

After every `ASISetROIFormat` / `ASISetStartPos` the core reads both back,
because the SDK changes them silently:

- a failed `ASISetROIFormat` leaves the previous format in place;
- at hardware bin 3 a start x of 1592 came back as 1589.

The adapter's `GetROI` reports the read-back values.

A bin change resets to the full frame at the new bin. (The official adapter
rescales the old ROI, which lost 8 columns going bin 4 → 1.)

## Rule 2 — snap and video never overlap

`ASIStartExposure` while video runs, or `ASIStopVideoCapture` while
`ASIGetVideoData` is in flight, can hang USB. The core stops the stream
(flag → join → `ASIStopVideoCapture` on the stream thread) before any snap,
ROI, format, HardwareBin or HighSpeedMode change. Calling `stop_video()` from
the frame callback is refused (return `false` from the callback instead).

## Rule 3 — video wait

ZWO's rule of thumb is `2 × exposure + 500` ms. The ASI6200 needs
0.75–1.1 s for its **first** full frame after `ASIStartVideoCapture`
(0.15–0.25 s with hardware bin), so that wait timed out on the first frame of
every burst (measured 2026-12-18). The core uses

```
wait_ms = 2 × exposure_ms + max(500, 2 × readout_ms)
```

with `readout_ms = 1000` for the first frame and afterwards the measured
frame period minus the exposure (smoothed). A timeout is retried, never an
error: the first frame can be late, and in trigger modes frames come only
when triggered.

## Rule 4 — bit depth

`CameraInfo.BitDepth` is reported as it is. The ASI6200 has a native 16-bit
ADC: no shift. Sensors with fewer bits deliver MSB-aligned RAW16; the extra
pixel type `RAW<n>` shifts them down.

## Rule 5 — trigger modes

`ASISetCameraMode` is only called on trigger cameras; on others only
`internal` is offered.

## Rule 6 — usbfs on Linux

Below 200 MB, large frames time out. The adapter shows the value and logs a
warning. See [Install on Linux](../user/install-linux.md).

## Rule 7 — device interface version

`cmake/FetchMMDevice.cmake` parses `DEVICE_INTERFACE_VERSION` from the pinned
MMDevice and puts it into `build_info.json` and the zip name. A pytest checks
it equals the interface of the pinned pymmcore. See [Versioning](versioning.md).

## Rule 8 — High Speed Mode is RAW8-only

Measured: with RAW16, HighSpeedMode = 1 never delivers a frame at bin 1 and
3 (`ASIGetVideoData` returns 11, timeout; snaps fail with status 3) and shifts
the dark level at bin 2/4 (102 → 98.5 ADU). The core refuses
HighSpeedMode = 1 in a 16-bit format (`UsageError`) and switches it off before
changing to a 16-bit format. With RAW8 it works (3.5 → 6.1 fps full frame).

## Rule 9 — hardware bin quirks

`zwo::quirks_for(name)` lists per-model limits. ASI6200, hardware bin 3:
binned columns 3184–3191 are a constant ~24 600 ADU stripe in every row and
column 3183 is raised. The usable width is 3176 (26.6 fps, clean). With
HardwareBin = 1 at bin 3, ROIs are limited to `start_x + width ≤ 3176`;
switching HardwareBin on narrows the current ROI.

Hardware binning is faster (bin 2: 13 fps vs 3.2) but noisier (dark σ 7.4 vs
1.6) with a different level (median 112 vs 202 ADU at offset 20): calibration
darks must match the bin mode.

## Rule 10 — set everything on open

The SDK keeps the format and controls across close/open: after a test run the
camera reopened in RAW8 with HighSpeedMode on and 1 ms exposure. On open the
core sets, in this order: HighSpeedMode 0, HardwareBin 0, camera mode
NORMAL, RAW16 full frame bin 1, Flip none, BandWidth to its maximum on USB3
(the SDK default of 50 halved the frame rate), Exposure to the SDK default,
Gain / Offset to the model's measured default where there is one
(`ModelQuirks`; ASI6200: gain 0 / offset 20, because the SDK's 200 / 1 clips
dark pixels), else the SDK defaults; auto off.

## Cooler on close

Not a numbered rule, but measured: `ASICloseCamera` switches the TEC off.
`Camera::warm_up_and_cooler_off()` raises the target in steps (default 5 °C
every 60 s, bounded), then switches it off; the adapter calls it from
`Shutdown()`.

Next: [Differences from the official adapter](differences-official.md)
