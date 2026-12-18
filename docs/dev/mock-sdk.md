# Mock hardware/SDK

!!! summary "Read this first"
    The **mock SDK** is a library with the **same name and C API** as ZWO's
    `ASICamera2`. It lives in `src/mock_sdk` and is enabled with `ZWO_USE_MOCK_SDK` / the `*-mock`
    presets. It simulates a camera from JSON (a built-in model, or a
    captured fixture folder), **counts protocol violations** (mode mixing, ROI
    change during video, …) and reproduces every measured quirk, so the
    [camera rules](camera-rules.md) are tested without hardware.

## Choosing the camera

| Variable | Effect |
|---|---|
| `ZWO_MOCK_MODEL` | built-in model: `asi6200mm` (default) or `synthetic12` (12-bit trigger camera) |
| `ZWO_MOCK_FIXTURE` | folder of captured JSON (`tests/fixtures/asi6200mm`) — wins over the model |
| `ZWO_MOCK_NUM_CAMERAS` | 0–8 (default 1) |
| `ZWO_MOCK_TIME_SCALE` | 0.01 = 100× faster than real (tests use it) |
| `ZWO_MOCK_AMBIENT_C` | ambient temperature for the cooler model |
| `ZWO_MOCK_CAP` | `1`: lens cap on, every frame (snap and video) is a dark frame; `pixi run example py-04` sets it |

The built-in models are `src/mock_sdk/models/*.json`, embedded at build time;
they use the same schema as captured fixtures (`tests/fixtures/README.md`).

## What it simulates

| Behaviour | Source |
|---|---|
| Controls, limits, defaults, ROI limits per bin, pixel formats | `controls.json`, `camera_info.json`, `roi_limits.json` |
| Frame period and first-frame latency per (HardwareBin, HighSpeedMode, bin, bytes/pixel); rate ∝ rows | `speed_matrix.json`, `timings.json` |
| RAW16 + HighSpeedMode: no frames at bin 1/3, failed snaps | `speed_matrix.json` |
| Hardware bin 3 stripe (columns 3184–3191) and start-x shift (−3) | `hwbin_quirks.json` |
| Dark frames: level, noise, offset scale, random low tail that clips at offset 10, hardware-bin level/noise | `darks/summary.json`, model `darks`, `quirks.hw_bin_dark` |
| Dark frames, bin 1: a fixed per-pixel pattern (offset spread, per-pixel read noise matching the measured distribution, hot pixels), the same in every frame | `darks/summary.json` entries with `temporal_std`, `fpn_std`, `sigma_ratio`, `hot_fraction`, `hot_excess_adu` (`tools/capture_darks.py`) |
| Cooler: ΔT max 27 °C, power saturating at 100 %, switched off by `ASICloseCamera` | model `cooler` |
| Settings kept across close/open | always |
| A small frame queue; older frames dropped and counted | always |

Images that are not darks are a ramp that encodes position and frame number
(`ZWOMock_PatternValue`), so tests check ROI, flip and frame order from
pixel values.

## Test hooks (`zwo_mock.h`)

`ZWOMock_IsMock`, `ZWOMock_Reset`, `ZWOMock_ViolationCount`,
`ZWOMock_LastViolation`, `ZWOMock_LastVideoWaitMs`, `ZWOMock_ReadoutMs`,
`ZWOMock_PatternValue`, `ZWOMock_SetSerial`. Python reaches them through `ctypes` on the same
library the adapter loaded (`tests/python/conftest.py`, fixture `mock`).

## Fixtures

Captured with the camera by `pixi run -e hw capture-fixtures`
(`tools/phase0/capture_fixtures.py`) and `tools/phase0/speed_matrix.py`;
`hwbin_quirks.json` and the presets' `validation` were written by hand from
real frames. A capture whose `capture_meta.json` has `exit_code != 0` is
refused. The full schema is in `tests/fixtures/README.md`.

Next: [Testing](testing.md)
