# Testing

!!! summary "Read this first"
    `pixi run test` runs everything that needs no camera: C++ tests against
    the [mock SDK](mock-sdk.md), then pytest loading the real adapter into
    pymmcore-plus. Tests that need a camera are marked `hardware` and only run
    with `--run-hardware`.

## Three layers

| Layer | Files | Runs with | Needs |
|---|---|---|---|
| Pure C++ (no SDK calls) | `tests/core/test_pure.cpp` | `ctest` (test `core.pure`) | nothing |
| `zwo::Camera` against the mock SDK | `tests/core/test_camera_mock.cpp` | `ctest` (`core.mock.asi6200mm`, `core.mock.synthetic12`) | mock build |
| Adapter in pymmcore-plus, mock SDK | `tests/python/test_adapter_mock.py` | `pixi run -e test pytest tests/python` | mock build |
| Adapter in pymmcore-plus, real camera | `tests/python/test_hardware.py` | `--run-hardware` | release build + camera |

The C++ tests use a 115-line header (`tests/core/mini_test.hpp`), no framework.
`TEST(name)` registers a test; `CHECK`, `CHECK_EQ`, `CHECK_THROWS` record failures.
A test that needs a model feature calls `SKIP("reason")`.

## Commands

```
pixi run ci                                         # configure + build + ctest (mock)
pixi run -e test pytest tests/python -v             # adapter tests (mock)
pixi run test                                       # both
ctest --preset win-mock -R core.mock.synthetic12 -V # one suite (or linux-/macos-mock)
```

pytest finds the adapter in this order: `--adapter-dir`, `$MM_ZWO_ADAPTER_DIR`,
then `build/<os>-mock/adapter` (or `build/<os>-release/adapter` for hardware
tests). The mock tests set `ZWO_MOCK_TIME_SCALE=0.01`, so a 10 s cooler test
takes 0.1 s.

## Hardware tests

```
pixi run build-release
pixi run -e test pytest tests/python -m hardware --run-hardware \
    --adapter-dir "C:\Program Files\Micro-Manager-2.0" -v -s
```

- Close every other program using the camera first (ASIStudio, Micro-Manager, SharpCap).
- The cooler tests run last (`test_zz_…`): they cool for up to 180 s, then warm up for up to 180 s.
- Each measurement is printed as `HW-RESULT key = value`. Copy these lines into
  a [hardware session report](hw-sessions/index.md).

## Rule → test map

Every [camera rule](camera-rules.md) has a mock test **and** a hardware test.
The C++ test names carry the rule number:

| Rule | C++ (mock, `TEST(...)`) | pytest (mock) | pytest (hardware) |
|---|---|---|---|
| 1 ROI alignment / read-back | `rule1_*`, `align_*` | `test_roi_aligned_and_visible_in_pixels`, `test_binning_resets_to_full_frame_without_rounding_loss` | `test_hw_snap_roi_and_binning`, `test_hw_rule9_hw_bin3_width_and_start_readback` |
| 2 Snap / video never mixed | `rule2_*` | `test_continuous_then_snap`, `test_sequence_honours_num_images` | `test_hw_sequence_bin1_no_sdk_drops` |
| 3 Video wait | `rule3_*`, `video_timeout_rule3` | `test_long_exposure_live_does_not_time_out` | `test_hw_rule3_long_exposure_live` |
| 4 Real bit depth | `rule4_*`, `shift_only_below_16_bits` | `test_bit_depth_is_sensor_depth` | `test_hw_identity` |
| 5 Trigger only where supported | `rule5_*` | `test_trigger_mode_internal_only_on_non_trigger_camera` | — |
| 8 HSM is RAW8-only | `rule8_*` | `test_high_speed_mode_is_raw8_only` | `test_hw_rule8_high_speed_only_with_raw8` |
| 9 Hardware bin 3 width | `rule9_*` | `test_hardware_bin3_width_limited` | `test_hw_rule9_hw_bin3_width_and_start_readback` |
| 10 Open sets every mode | `rule10_*` | `test_reopen_ignores_leftover_camera_state` | `test_hw_rule10_reopen_resets_leftover_state` |
| Cooler + warm-up | `cooler_*`, `close_switches_the_cooler_off`, `warm_up_*` | `test_cooler_drifts`, `test_shutdown_warm_up_is_bounded` | `test_hw_zz_cooling_and_warm_up_on_close` |
| Mock matches the camera | `mock_darks_match_measurements`, `mock_frame_rates_match_measurements` | `test_captured_fixture_loads` | `test_hw_dark_not_clipped`, `test_hw_sdk_lowest_rn_preset_clips` |

Select tests by name: `ctest --preset win-mock -R core.mock.asi6200mm -V`,
`pytest tests/python -k "bin3"`.
