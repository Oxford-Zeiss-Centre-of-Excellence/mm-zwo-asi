# 測試 {#testing}

!!! summary "請先閱讀"
    `pixi run test` 執行所有無需相機的測試：先以[模擬 SDK](mock-sdk.md)
    執行 C++ 測試，然後以 pytest 把真實的轉接器載入
    pymmcore-plus。需要相機的測試標記為 `hardware`，只在加上
    `--run-hardware` 時執行。

## 測試層 {#test-layers}

| 層 | 檔案 | 執行方式 | 需要 |
|---|---|---|---|
| 純 C++（不呼叫 SDK） | `tests/core/test_pure.cpp` | `ctest`（測試 `core.pure.*`） | 無 |
| 以模擬 SDK 測試 `zwo::Camera` | `tests/core/test_camera_mock.cpp` | `ctest`（`core.mock.asi6200mm.*`、`core.mock.synthetic12.*`） | 模擬 SDK 編譯 |
| 各課範例 | `examples/cpp/*.cpp`、`examples/python/*.py` | `ctest`（`example.cpp.*`）、pytest（`test_examples.py`） | 模擬 SDK 編譯 |
| 文件偏離 | `tests/python/test_docs_snippets.py` | pytest | |
| 輔助腳本 | `tests/python/test_tools.py` | pytest | 無：不用網絡、不用相機、不執行安裝程式 |
| 在 pymmcore-plus 中的轉接器，模擬 SDK | `tests/python/test_adapter_mock.py` | `pixi run -e test pytest tests/python` | 模擬 SDK 編譯 |
| 在 pymmcore-plus 中的轉接器，真實相機 | `tests/python/test_hardware.py` | `--run-hardware` | 發佈編譯 + 相機 |

C++ 測試使用 [doctest](https://github.com/doctest/doctest) 2.5，由
pixi 鎖定（pin）（`doctest = "2.5.*"`；不用 pixi 時，CMake 會以 SHA256 取得 v2.5.3，
`cmake/TestDependencies.cmake`）。`TEST_CASE("name")` 定義一個測試；`CHECK`、
`CHECK_EQ`、`CHECK_THROWS_AS(expr, Type)` 記錄失敗；複合條件需要
自己的一對括號：`CHECK((a && b))`。需要某型號功能的測試會呼叫
`SKIP("reason")`（`tests/core/test_support.hpp`）：它會輸出 `[ SKIP ]` 並返回，
ctest 會把該測試報告為 *Skipped*。

`doctest_discover_tests` 把**每個測試案例登記為獨立的 ctest 測試**，
命名為 `<suite>.<case>`。模擬測試會編譯兩次，每個模擬型號一次，
因此每個型號都是獨立的測試套件：

```text
 1/79 Test  #1: core.pure.align_full_frame_bin1 ..........................   Passed
...
26/79 Test #26: core.mock.asi6200mm.rule3_streaming_survives_the_first_... Passed
...
62/79 Test #62: core.mock.synthetic12.cooler_drifts_towards_target ......***Skipped
100% tests passed out of 79
```

那 14 個跳過的測試，是在 12 位元 `synthetic12` 型號上只適用於 ASI6200 及
冷卻器的測試。

## 命令 {#commands}

```
pixi run ci                                         # configure + build + ctest (mock)
pixi run -e test pytest tests/python -v             # adapter tests (mock)
pixi run test                                       # both
ctest --preset win-mock -R core.mock.synthetic12 -V # one suite (or linux-/macos-mock)
ctest --preset win-mock -R rule3                    # one rule, both models
```

pytest 按以下次序尋找轉接器：`--adapter-dir`、`$MM_ZWO_ADAPTER_DIR`，
然後是 `build/<os>-mock/adapter`（硬件測試則為 `build/<os>-release/adapter`）。
模擬測試會設定 `ZWO_MOCK_TIME_SCALE=0.01`，因此 10 s 的冷卻器測試
只需 0.1 s。

## 硬件測試 {#hardware-tests}

```
pixi run build-release
pixi run -e test pytest tests/python -m hardware --run-hardware \
    --adapter-dir "C:\Program Files\Micro-Manager-2.0" -v -s
```

- 先關閉其他所有正在使用相機的程式（ASIStudio、Micro-Manager、SharpCap）。
- 冷卻器測試最後執行（`test_zz_…`）：它們會冷卻最多 180 s，然後回溫最多 180 s。
- 每項測量都輸出為 `HW-RESULT key = value`。把這些行複製到
  [硬件測試記錄](hw-sessions/index.md)中。

## 規則 → 測試對照表 {#rule-test-map}

每條[相機規則](camera-rules.md)都有一個模擬測試**及**一個硬件測試。
C++ 測試名稱帶有規則編號：

| 規則 | C++（模擬，`TEST_CASE`） | pytest（模擬） | pytest（硬件） |
|---|---|---|---|
| 1 ROI 對齊／讀回 | `rule1_*`、`align_*` | `test_roi_aligned_and_visible_in_pixels`、`test_binning_resets_to_full_frame_without_rounding_loss` | `test_hw_snap_roi_and_binning`、`test_hw_rule9_hw_bin3_width_and_start_readback` |
| 2 單幀拍攝／影片永不混用 | `rule2_*` | `test_continuous_then_snap`、`test_sequence_honours_num_images` | `test_hw_sequence_bin1_no_sdk_drops` |
| 3 影片等待時間 | `rule3_*`、`video_timeout_rule3` | `test_long_exposure_live_does_not_time_out` | `test_hw_rule3_long_exposure_live` |
| 4 真實位元深度 | `rule4_*`、`shift_only_below_16_bits` | `test_bit_depth_is_sensor_depth` | `test_hw_identity` |
| 5 只在支援時使用觸發 | `rule5_*` | `test_trigger_mode_internal_only_on_non_trigger_camera` | — |
| 8 HSM 只限 RAW8 | `rule8_*` | `test_high_speed_mode_is_raw8_only` | `test_hw_rule8_high_speed_only_with_raw8` |
| 9 硬件合併像素 3 的寬度 | `rule9_*` | `test_hardware_bin3_width_limited` | `test_hw_rule9_hw_bin3_width_and_start_readback` |
| 10 開啟時設定每個模式 | `rule10_*` | `test_reopen_ignores_leftover_camera_state` | `test_hw_rule10_reopen_resets_leftover_state` |
| 冷卻器 + 回溫 | `cooler_*`、`close_switches_the_cooler_off`、`warm_up_*` | `test_cooler_drifts`、`test_shutdown_warm_up_is_bounded` | `test_hw_zz_cooling_and_warm_up_on_close` |
| 模擬 SDK 與相機相符 | `mock_darks_match_measurements`、`mock_darks_have_a_fixed_pixel_pattern`、`mock_frame_rates_match_measurements` | `test_captured_fixture_loads` | `test_hw_dark_not_clipped`、`test_hw_sdk_lowest_rn_preset_clips` |

按名稱選擇測試：`ctest --preset win-mock -R core.mock.asi6200mm -V`、
`pytest tests/python -k "bin3"`。

下一步：[硬件測試記錄](hw-sessions/index.md)
