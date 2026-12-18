# Camera fixtures (schema v1)

Each sub-folder holds what one real ZWO ASI camera model reported through the
ASI SDK. The files are a **contract** between two pieces of code:

- **writer:** `tools/phase0/capture_fixtures.py` (ctypes on `ASICamera2`, not through Micro-Manager)
- **reader:** the mock SDK (`src/mock_sdk`), which plays these values back so
  CI can test the adapter without hardware

If you change a file layout here, change the writer, the mock SDK and this
page in the same commit, and bump `schema_version` in `capture_meta.json`.

```
tests/fixtures/
  README.md                 <- this file
  .gitignore                <- keeps the large bin-1/bin-2 darks out of git
  <model-slug>/             <- e.g. asi6200mm
    camera_info.json
    controls.json
    gain_offset.json
    modes.json
    roi_limits.json
    timings.json            (missing if captured with --skip-timings)
    presets.json
    capture_meta.json
    speed_matrix.json       (tools/phase0/speed_matrix.py, optional)
    hwbin_quirks.json       (hand-written from real frames, optional)
    mock_extra.json         (mock-SDK-only parameters, optional)
    cooling_curve.json      (measured cooling runs, for the docs plots)
    darks/                  (missing if captured with --no-darks)
      summary.json
      <preset>_bin<b>.npy
      dark_views.json       (tools/capture_darks.py: conditions + statistics)
      view_<name>.npz       (crop 256 x 256 1:1, 8 x 8 block-mean view, zero mask, histogram)
      cal_<preset>.npz      (16 x 16 thumbnails of the offset / read-noise maps, sigma histogram)
```

## Conventions

- JSON is UTF-8, 2-space indent. Field names that come from the SDK keep the
  **exact C names** from `ASICamera2.h` (V1.42).
- `ASI_BOOL` values stay integers `0` / `1`, as the SDK returns them (not JSON booleans).
- Enum values are integers, as in the header:
  - `ASI_IMG_TYPE`: RAW8=0, RGB24=1, RAW16=2, Y8=3
  - `ASI_CONTROL_TYPE`: Gain=0, Exposure=1, Offset=5, BandWidth=6,
    Temperature=8, HighSpeedMode=14, CoolerPowerPerc=15, TargetTemp=16, CoolerOn=17, ...
  - `ASI_ERROR_CODE`: 0=SUCCESS, 8=INVALID_SIZE, 9=INVALID_IMGTYPE,
    10=OUTOF_BOUNDARY, 11=TIMEOUT, 12=INVALID_SEQUENCE, 16=GENERAL_ERROR, ...
- Units are the SDK's: exposure in µs, `Temperature` in 0.1 °C, `TargetTemp`
  in °C, gain in 0.1 dB steps, `PixelSize` in µm.
- If `capture_meta.json` has `exit_code != 0`, the capture was cut short and
  some files may be missing. Use the set only with that in mind.

## `camera_info.json`

The `ASI_CAMERA_INFO` fields, unchanged, plus two extra keys:

| key | type | notes |
|---|---|---|
| `Name` | str | e.g. `"ZWO ASI6200MM Pro"` |
| `CameraID` | int | SDK id at capture time (not stable across PCs) |
| `MaxHeight`, `MaxWidth` | int | full sensor, bin 1 |
| `IsColorCam` | 0/1 | |
| `BayerPattern` | int | `ASI_BAYER_PATTERN` |
| `SupportedBins` | int[] | trailing `0` terminators removed |
| `SupportedVideoFormat` | int[] | `ASI_IMG_TYPE` values, `ASI_IMG_END` (-1) and anything after it removed |
| `PixelSize` | float | µm |
| `MechanicalShutter`, `ST4Port`, `IsCoolerCam`, `IsUSB3Host`, `IsUSB3Camera` | 0/1 | `IsUSB3Host` shows the port the camera was on during the capture |
| `ElecPerADU` | float | e⁻/ADU at gain 0, rounded to 6 digits |
| `BitDepth` | int | real ADC depth; report this as the camera's bit depth, don't assume one |
| `IsTriggerCam` | 0/1 | |
| `sdk_version` | str | `ASIGetSDKVersion()`, e.g. `"1, 42, 0, 0"` |
| `serial` | str \| null | `"REDACTED"` unless captured with `--keep-serial`; `null` if the camera has none. The mock SDK reports `"REDACTED"` as 16 zeros, and `null` as "no serial number" (`ASIGetSerialNumber` fails) |

## `controls.json`

A list with one object per `ASIGetControlCaps` index, in SDK order:

```json
{"ControlType": 0, "Name": "Gain", "Description": "Gain", "MaxValue": 470,
 "MinValue": 0, "DefaultValue": 0, "IsAutoSupported": 0, "IsWritable": 1,
 "current_value": 0, "current_auto": 0}
```

`current_value` and `current_auto` come from `ASIGetControlValue` right after
`ASIOpenCamera` + `ASIInitCamera`, before the tool changes anything. They are
the power-on defaults the mock should start with. If the read failed, both are
`null` and there is an extra key, `read_error`, with the error name.

## `gain_offset.json`

The four values from `ASIGetGainOffset`:

```json
{"Offset_HighestDR": 0, "Offset_UnityGain": 0, "Gain_LowestRN": 0, "Offset_LowestRN": 0}
```

## `modes.json`

```json
{"supported_modes": [0, 1, 2]}
```

This is `ASIGetCameraSupportMode` with the `ASI_MODE_END` terminator removed.
It is captured only when `IsTriggerCam == 1`. Otherwise the list is `[]`.

## `roi_limits.json`

```json
{
  "1": {"max_width": 9576, "max_height": 6388},
  "2": {"max_width": 4784, "max_height": 3194},
  "width_multiple": 8,
  "height_multiple": 2,
  "probe": [
    {"desc": "width not multiple of 8 (max-4)", "bin": 1, "width": 9572, "height": 6388,
     "img_type": 2, "rc": 8, "rc_name": "ASI_ERROR_INVALID_SIZE",
     "readback": {"width": 2392, "height": 1596, "bin": 4, "img_type": 2}}
  ],
  "start_pos_probe": [
    {"desc": "x past edge", "x": 8560, "y": 0, "rc": 10,
     "rc_name": "ASI_ERROR_OUTOF_BOUNDARY", "readback": [0, 0]}
  ]
}
```

- Each `"<bin>"` key is a supported bin. Its value is what `ASIGetROIFormat`
  read back after `ASISetROIFormat(floor8(MaxWidth/bin), floor2(MaxHeight/bin), bin, RAW16)`.
  If the SDK rejected that call, the bin has `error` and `requested` and its
  maxima are `null`.
- `width_multiple` and `height_multiple` are the documented rules. The
  `probe` list shows how the SDK really behaves:
  - `rc` is the raw `ASI_ERROR_CODE`.
  - `readback` is the ROI the SDK reports after the call. On failure this is
    usually the ROI from before, so the mock has to keep the old ROI when a
    call fails.
  - The probes cover: width not a multiple of 8 (at bin 1 and bin 4), odd
    height, width or height over the limit, the smallest ROI (8×2), an
    unsupported bin (5), the bin-1 full size requested at bin 4, and RGB24 on
    a mono camera.
- `start_pos_probe` records `ASISetStartPos` behaviour on a centred 1024×1024
  bin-1 ROI:
  - the start position the SDK chooses itself after `ASISetROIFormat`
  - in-bounds and out-of-bounds positions
  - odd x and odd y
  - whether a start position set at bin 1 survives a `ASISetROIFormat` at bin 2

## `timings.json`

```json
{"exposure_us": 1000, "img_type": 2, "video_frames_requested": 10,
 "BandWidth": 50, "HighSpeedMode": 0,
 "bins": {"1": {"width": 9576, "height": 6388, "frame_bytes": 122342976,
                "snap_s": [..3 values..], "snap_s_median": 0.0,
                "video_wait_ms": 502, "video_frames": 10, "video_timeouts": 0,
                "video_errors": {}, "sdk_dropped_frames": 0,
                "video_fps": 0.0, "video_MBps": 0.0, "stop_video_rc": 0}}}
```

- `snap_s` is the wall time of `ASIStartExposure` → `ASIGetExpStatus`
  polling → `ASIGetDataAfterExp`, measured 3 times.
- The video burst is `ASIStartVideoCapture` followed by `ASIGetVideoData`
  with a wait of `2*exposure_ms + 500` ms (ZWO's recommendation), then
  `ASIStopVideoCapture` in a `finally`.
- `sdk_dropped_frames` is the change in `ASIGetDroppedFrames` over the burst.
- The mock can use these numbers to pace frames realistically. Tests should
  not depend on them exactly, because the speed depends on the host's USB.

## `presets.json`

```json
{
  "highest_dr": {"gain": 0,   "offset": 0, "offset_source": "ASIGetGainOffset.Offset_HighestDR", ...},
  "hcg":        {"gain": 100, "offset": 0, "offset_source": "ASIGetGainOffset.Offset_LowestRN",
                 "gain_lowest_rn_from_sdk": 0, ...},
  "unity":      {"gain": 0,   "offset": 0, "gain_source": "200*log10(ElecPerADU) (gain unit 0.1 dB)", ...}
}
```

Every preset also has:

- `purpose`
- `validated` (bool): `true` only if every dark at that preset had `zero_fraction == 0`
- `dark_zero_fraction_max` and `dark_min_adu`
- `note`, when the preset is not validated

`hcg` is fixed at gain 100 (the ASI6200 high-conversion-gain switch point,
clamped to the gain range). The SDK's own `Gain_LowestRN` is kept next to it
for comparison. The unity gain is worked out from `ElecPerADU` unless
`--unity-gain` was given.

After validation a preset may carry:

- `validation`: the measurements that justified the choice, e.g. an
  `offsets` table of `{offset, mean, min, zeros_per_frame}` rows (ASI6200:
  offset 10 clips 7–10 pixels per frame to 0, offset 20 does not).
- `dropped: true` with a `reason`, when the preset cannot exist on this
  model (ASI6200 `unity`: 0.078 e-/ADU even at gain 0).

## `speed_matrix.json`

Written by `tools/phase0/speed_matrix.py`: video-mode rate for every
combination of HardwareBin (`hw`), HighSpeedMode (`hs`), bin, pixel type
(`img`, SDK `ASI_IMG_TYPE`) and row range (`rows`: `"full"` or a row count).

```json
{"exposure_us": 1000, "sdk_version": "1, 42, 0, 0",
 "results": [{"hw": 0, "hs": 0, "bin": 1, "img": 2, "rows": "full",
              "width": 9576, "height": 6388, "set_roi_rc": 0,
              "readback": {"width": 9576, "height": 6388, "bin": 1, "img": 2},
              "first_frame_s": 1.10, "first_rc": 0, "frames_ok": 15, "errors": {},
              "fps": 3.27, "period_ms_min_max": [67.2, 389.9], "MBps": 400.2,
              "dark_mean": 102.6, "dark_max": 225, "sdk_dropped": 0, "stop_rc": 0}]}
```

The mock SDK uses it for:

- frame period and first-frame latency per `(hw, hs, bin, bytes/pixel)`;
- RAW16 + HighSpeedMode bins that never deliver (`frames_ok == 0`,
  `first_rc == 11`) — Rule 8;
- the dark level shift of each mode against software bin (`dark_mean`).

Rows with a `dark_max` above 50× `dark_mean` (the hardware-bin-3 stripe) are
not used for the level shift.

## `hwbin_quirks.json`

Measured on real frames, written by hand. The mock SDK reads
`hardware_bin_3.full_width` (stripe in the last 8 binned columns, the one
before raised) and `edge_roi_check.requested_start_x` /
`readback_start_x` (the SDK's start-x adjustment). The core has the same
limit in `zwo::quirks_for()` (Rule 9).

```json
{"hardware_bin_3": {
   "full_width": 3192, "clean_max_width": 3176,
   "artifact": "bright stripe ~24600 ADU in every row, binned columns 3184-3191",
   "edge_roi_check": {"roi": [1600, 2128], "requested_start_x": 1592, "readback_start_x": 1589}},
 "hardware_vs_software_bin_dark": {"hw_bin2": {"median": 112, "std": 7.36}, "sw_bin3": {"median": 202, "std": 1.61}}}
```

## `mock_extra.json` (optional)

Parameters only the mock SDK needs, in the same form as the built-in model
`src/mock_sdk/models/asi6200mm.json`: `cooler` (`ambient_c`, `max_delta_c`,
`tau_s`), `darks` (`offset_adu_per_step`, `low_tail`) and `quirks`
(`hsm_raw16_timeout_bins`, `hw_bin_stripes`, `hw_bin_dark`).

## `darks/summary.json` and `darks/*.npy`

The `.npy` files are `numpy.save` of a `uint16` array with shape `(height, width)`,
taken in snap mode with `ASIStartExposure(..., is_dark=1)` and the cap on.
They are named `<preset>_bin<b>.npy`. One frame is thrown away after each
change of gain, offset or bin.

```json
{"exposure_us": 10000, "cooler_on": 0,
 "frames": [{"file": "hcg_bin4.npy", "preset": "hcg", "gain": 100, "offset": 0, "bin": 4,
             "exposure_us": 10000, "snap_s": 0.1, "temperature_c": 21.5,
             "shape": [1596, 2392], "dtype": "uint16",
             "mean": 0.0, "std": 0.0, "min": 0, "max": 0, "p0_1": 0.0,
             "zero_fraction": 0.0, "saturated_fraction": 0.0,
             "low4bits_nonzero_fraction": 0.94}]}
```

- `p0_1` is the 0.1th percentile.
- `zero_fraction` is the fraction of pixels at exactly 0 ADU. It must be 0
  for a usable offset.
- `low4bits_nonzero_fraction` checks the bit alignment. A native 16-bit ADC
  such as the ASI6200 uses the low bits (about 15/16 of pixels non-zero).
  A 12- or 14-bit camera whose data is left-shifted into the MSBs would give
  about 0, which is the sign that a shift is happening.
- The mock SDK should build its dark frames as noise from `mean` and `std`
  and only fall back to the `.npy` files when they are present. The bin-1 and
  bin-2 `.npy` files are git-ignored because of their size (122 MB and 30 MB),
  so CI will not have them.

### Entries from `tools/capture_darks.py`

`pixi run -e hw capture-darks` (lens cap on, cooler off) replaces the bin-1
entries; bin-2/4 entries from `capture_fixtures.py` are kept. Entries with a
32-frame stack also carry the per-pixel structure the mock SDK reproduces:

| Field | Meaning |
|---|---|
| `temporal_std` | median per-pixel read noise, ADU |
| `fpn_std` | spread of the per-pixel offsets (robust, minus the noise of a 32-frame mean), ADU |
| `sigma_ratio` | per-pixel read noise / median at `percent` 1 … 99.9 |
| `hot_fraction`, `hot_excess_adu` | pixels whose offset is > 10 × read noise above the median; 10th/50th/90th percentile of the excess |

The full frames and maps stay local in `build/hw/darks/`;
`--derive-only` rebuilds the committed `.npz` files from them.

## `capture_meta.json`

Information about the capture itself:

- `schema_version`, `tool`, `captured_at`, `finished_at`
- `simulated`: always `false` in this folder, because `--simulate` refuses to
  write here
- `host`: OS, Python, CPU count
- `sdk_library`: path, size, mtime and sha256 prefix of the `ASICamera2` used
- `sdk_version`, `zwoasi_version`
- `args`: the command-line arguments
- `steps`: steps that were skipped, plus the cooling trace when `--cool-to` was used
- `close_rc`, `exit_code`
