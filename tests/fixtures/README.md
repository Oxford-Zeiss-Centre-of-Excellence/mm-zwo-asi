# Camera fixtures (schema v1)

Each sub-folder holds what one real ZWO ASI camera model reported through the
ASI SDK. The files are a **contract** between two pieces of code:

- **writer:** `tools/phase0/capture_fixtures.py` (ctypes on `ASICamera2`, not through Micro-Manager)
- **reader:** the fake SDK (`src/fake_sdk`), which plays these values back so
  CI can test the adapter without hardware

If you change a file layout here, change the writer, the fake SDK and this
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
    darks/                  (missing if captured with --no-darks)
      summary.json
      <preset>_bin<b>.npy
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
| `serial` | str \| null | `"REDACTED"` unless captured with `--keep-serial`; `null` if the camera has none |

## `controls.json`

A list with one object per `ASIGetControlCaps` index, in SDK order:

```json
{"ControlType": 0, "Name": "Gain", "Description": "Gain", "MaxValue": 470,
 "MinValue": 0, "DefaultValue": 0, "IsAutoSupported": 0, "IsWritable": 1,
 "current_value": 0, "current_auto": 0}
```

`current_value` and `current_auto` come from `ASIGetControlValue` right after
`ASIOpenCamera` + `ASIInitCamera`, before the tool changes anything. They are
the power-on defaults the fake should start with. If the read failed, both are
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
    usually the ROI from before, so the fake has to keep the old ROI when a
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
- The fake can use these numbers to pace frames realistically. Tests should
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
- The fake SDK should build its dark frames as noise from `mean` and `std`
  and only fall back to the `.npy` files when they are present. The bin-1 and
  bin-2 `.npy` files are git-ignored because of their size (122 MB and 30 MB),
  so CI will not have them.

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
