# Testing

!!! summary "Read this first"
    `pixi run test` runs everything that needs no camera: C++ tests against
    the [mock SDK](mock-sdk.md), then pytest loading the real adapter into
    pymmcore-plus. Tests that need a camera are marked `hardware` and only run
    with `--run-hardware`.

## Test layers

| Layer | Files | Runs with | Needs |
|---|---|---|---|
| Pure C++ (no SDK calls) | `tests/core/test_pure.cpp` | `ctest` (tests `core.pure.*`) | nothing |
| `zwo::Camera` against the mock SDK | `tests/core/test_camera_mock.cpp` | `ctest` (`core.mock.asi6200mm.*`, `core.mock.synthetic12.*`) | mock build |
| Lesson examples | `examples/cpp/*.cpp`, `examples/python/*.py` | `ctest` (`example.cpp.*`), pytest (`test_examples.py`) | mock build |
| Docs drift | `tests/python/test_docs_snippets.py` | pytest | |
| Helper scripts | `tests/python/test_tools.py` | pytest | nothing: no network, no camera, no installer run |
| Adapter in pymmcore-plus, mock SDK | `tests/python/test_adapter_mock.py` | `pixi run -e test pytest tests/python` | mock build |
| Adapter in pymmcore-plus, real camera | `tests/python/test_hardware.py` | `--run-hardware` | release build + camera |

The C++ tests use [doctest](https://github.com/doctest/doctest) 2.5, pinned by
pixi (`doctest = "2.5.*"`; without pixi CMake fetches v2.5.3 by SHA256,
`cmake/TestDependencies.cmake`). `TEST_CASE("name")` defines a test; `CHECK`,
`CHECK_EQ`, `CHECK_THROWS_AS(expr, Type)` record failures; a compound
condition needs its own parentheses: `CHECK((a && b))`. A test that needs a
model feature calls `SKIP("reason")` (`tests/core/test_support.hpp`): it
prints `[ SKIP ]` and returns, and ctest reports the test as *Skipped*.

`doctest_discover_tests` registers **every test case as its own ctest test**,
named `<suite>.<case>`. The mock tests are built twice, once per mock model,
so each model is its own suite:

```text
 1/79 Test  #1: core.pure.align_full_frame_bin1 ..........................   Passed
...
26/79 Test #26: core.mock.asi6200mm.rule3_streaming_survives_the_first_... Passed
...
62/79 Test #62: core.mock.synthetic12.cooler_drifts_towards_target ......***Skipped
100% tests passed out of 79
```

The 14 skips are the ASI6200- and cooler-only tests on the 12-bit
`synthetic12` model.

## Commands

```
pixi run ci                                         # configure + build + ctest (mock)
pixi run -e test pytest tests/python -v             # adapter tests (mock)
pixi run test                                       # both
ctest --preset win-mock -R core.mock.synthetic12 -V # one suite (or linux-/macos-mock)
ctest --preset win-mock -R rule3                    # one rule, both models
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

| Rule | C++ (mock, `TEST_CASE`) | pytest (mock) | pytest (hardware) |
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
| Mock matches the camera | `mock_darks_match_measurements`, `mock_darks_have_a_fixed_pixel_pattern`, `mock_frame_rates_match_measurements` | `test_captured_fixture_loads` | `test_hw_dark_not_clipped`, `test_hw_sdk_lowest_rn_preset_clips` |

Select tests by name: `ctest --preset win-mock -R core.mock.asi6200mm -V`,
`pytest tests/python -k "bin3"`.

Next: [Hardware sessions](hw-sessions/index.md)
