# C++ API 參考 {#c-api-reference}

!!! info "你會學到／需要"
    **你會學到：**`zwo::core`（`src/core/include/zwo/camera.hpp`）的每個公開型別及函式，以及哪個轉接器屬性呼叫哪個方法。
    **需要：**C++ 課 [00](00-hello.md)–[02](02-add-property.md)。

```cpp
#include "zwo/camera.hpp"   // target zwo::core; C++17

zwo::Camera cam(0);          // open camera 0, safe defaults (Rule 10)
cam.set_roi({0, 0, 2048, 2048, 1});
cam.set_exposure_us(10'000);
const auto& frame = cam.snap();
```

以標頭檔為準；其中每個宣告都有註解。
如果標頭檔中某個公開函式沒有列在本頁，`tests/python/test_docs_snippets.py`
便會失敗。

## 錯誤 {#errors}

| 型別 | 何時拋出 | 包含 |
|---|---|---|
| `zwo::SdkError`（`std::runtime_error`） | 某個 SDK 呼叫傳回錯誤 | `code()`：`ASI_ERROR_CODE`；`what()` 指出是哪個呼叫 |
| `zwo::UsageError`（`std::invalid_argument`） | 相機無法執行該要求：嚴格模式下不合法的感興趣區域（ROI）、不支援的合併像素或格式、RAW16 下的 High Speed Mode、在非觸發相機上設定觸發模式、單幀拍攝期間的呼叫、第二次 `start_video` | 訊息 |

`error_name(code)` 給出 `ASI_ERROR_CODE` 的名稱
（`"ASI_ERROR_TIMEOUT"`）。

## 自由函式 {#free-functions}

| 函式 | 傳回 |
|---|---|
| `camera_count()` | 已連接相機的數目；不會開啟任何一部 |
| `camera_info(index)` | 相機 `index` 的 `ASI_CAMERA_INFO`，不需開啟它 |
| `sdk_version()` | `ASIGetSDKVersion` 的文字 |
| `usbfs_memory_mb()` | Linux：`/sys/module/usbcore/parameters/usbfs_memory_mb`；其他平台為 `std::nullopt`（[規則 6](../camera-rules.md#rule-6-usbfs-on-linux)） |
| `quirks_for(name)` | 為某型號名稱實測得出的 `ModelQuirks`（[規則 9](../camera-rules.md#rule-9-hardware-bin-quirks)） |
| `align_roi(requested, max_w, max_h, strict)` | 要求範圍內合法的 ROI；純函式，不經 SDK（[規則 1](../camera-rules.md#rule-1-binning-first-align-read-back)） |
| `unflip_roi(roi, flip, max_w, max_h)` | 把翻轉後影像座標中的 ROI 對應到感光元件座標（它是自身的反函式） |
| `video_timeout_ms(exposure_us, readout_ms)` | `ASIGetVideoData` 的等待時間（[規則 3](../camera-rules.md#rule-3-video-wait)） |
| `shift_raw16_to_lsb(data, count, bit_depth)` | 就地把 MSB 對齊的 RAW16 數據向下移位（[規則 4](../camera-rules.md#rule-4-bit-depth)） |
| `to_string(PixelFormat)`, `is_16bit`, `sdk_image_type`, `bytes_per_pixel` | 關於某個 `PixelFormat` 的資料 |

## 型別 {#types}

| 型別 | 欄位 / 值 |
|---|---|
| `Roi` | `x`、`y`、`width`、`height`、`bin`，全部以**合併後**的像素為單位；width/height 為 0 = 全幅 |
| `PixelFormat` | `RAW8`、`RAW16`、`RAW16_LSB`（只限低於 16 位元的感光元件）、`Y8`、`RGB24` |
| `Mode` | `Idle`、`Snap`、`Video` |
| `FrameView` | `data`（只在回呼（callback）內有效）、`size_bytes`、`width`、`height`、`bytes_per_pixel`、`bit_depth`、`format`、`index`、`sdk_dropped`、`elapsed_ms` |
| `FrameCallback` | `bool(const FrameView&)`：傳回 `false` 即停止 |
| `StreamFinishedCallback` | `void(int sdk_code)`：串流結束時呼叫一次 |
| `GainOffsetPresets` | `offset_highest_dr`、`offset_unity_gain`、`gain_lowest_rn`、`offset_lowest_rn` |
| `ModelQuirks` | `hw_bin_max_width`（合併像素 → 可用寬度）、`default_gain`、`default_offset`（−1：SDK 預設） |
| `WarmUpOptions` | `max_total`（180 s）、`step_c`（5 °C）、`step_interval`（60 s）、`idle_power_percent`（5） |

常數：`kWidthMultiple` 8、`kHeightMultiple` 2、`kStartMultiple` 2、
`kFirstFrameReadoutMs` 1000、`kRecommendedUsbfsMemoryMb` 200。

## `zwo::Camera` {#zwocamera}

不可複製。每部開啟的相機一個物件；解構函式會停止串流並關閉相機，而關閉
相機會關掉冷卻器：如果冷卻器曾開啟，請先呼叫
`warm_up_and_cooler_off()`。

### 描述 {#description}

| 方法 | 傳回 |
|---|---|
| `Camera(index)` | 開啟相機 `index` 並呼叫 `apply_safe_defaults()` |
| `info()`, `id()` | `ASI_CAMERA_INFO`；其 `CameraID` |
| `sensor_bit_depth()` | `ASI_CAMERA_INFO.BitDepth`，即 ADC 的位元深度 |
| `supported_bins()`, `supported_formats()` | 相機提供的選項 |
| `controls()`, `caps(type)`, `has_control(type)` | 所有控制項的 `ASI_CONTROL_CAPS`；單一控制項的；該控制項是否存在 |
| `gain_offset_presets()` | `ASIGetGainOffset` |
| `serial_number()` | 16 個十六進位數字，或 `std::nullopt`（[第 02 課](02-add-property.md)） |
| `quirks()` | 這個型號的 `ModelQuirks` |
| `max_binned_width(bin)` | 在目前 Hardware Bin 設定下，最寬的可用合併後幀 |

### 設定 {#settings}

| 方法 | 備註 |
|---|---|
| `apply_safe_defaults()` | 明確設定每個與模式相關的控制項（[規則 10](../camera-rules.md#rule-10-set-everything-on-open)） |
| `get_control(type, &is_auto)`, `set_control(type, value, is_auto)` | 任何 `ASI_CONTROL_TYPE`；Hardware Bin 及 High Speed Mode 會先停止串流；RAW16 下設定 High Speed Mode 會拋出例外（[規則 8](../camera-rules.md#rule-8-high-speed-mode-is-raw8-only)） |
| `exposure_us()`, `set_exposure_us(us)` | 微秒；同時重新計算影片等待時間 |
| `current_video_timeout_ms()`, `readout_estimate_ms()` | 規則 3 的狀態 |
| `temperature_c()` | 感光元件 °C |
| `set_roi(roi, strict)`, `clear_roi(bin)`, `roi()` | 先合併像素、對齊、讀回；傳回已套用的 ROI；會先停止串流 |
| `pixel_format()`, `set_pixel_format(f)` | 16 位元格式會關閉 High Speed Mode |
| `output_bit_depth()`, `output_bytes_per_pixel()`, `frame_bytes()` | 目前輸出格式的數值 |
| `is_trigger_camera()`, `supported_modes()`, `camera_mode()`, `set_camera_mode(m)` | [規則 5](../camera-rules.md#rule-5-trigger-modes) |
| `warm_up_and_cooler_off(options, progress)` | 逐步提高目標溫度，然後關閉冷卻器；會阻塞；若達到閒置功率則傳回 `true` |

### 擷取 {#acquisition}

| 方法 | 備註 |
|---|---|
| `mode()`, `is_streaming()` | `Idle` / `Snap` / `Video` |
| `snap()`, `last_snap()` | 會阻塞；先停止串流；緩衝區在下一次單幀拍攝或格式改變之前有效 |
| `start_video(on_frame, max_frames, on_finished)` | 立即返回；一條串流線程；`max_frames` ≤ 0 則一直執行至被停止 |
| `stop_video()` | 設定旗標、join，然後 `ASIStopVideoCapture`；閒置時呼叫亦安全；在回呼內呼叫會拋出例外 |
| `dropped_frames()` | `ASIGetDroppedFrames` |

[第 01 課](01-stream.md)展示狀態機，以及串流期間每個呼叫的行為。

## 轉接器屬性 → 核心 {#adapter-property-core}

`src/mm/ZWOASI.cpp` 只在 `has_control()`（或相應的查詢）表示相機支援時，
才建立每個屬性。各值見
[Python API](../python/api.md#properties) 表格。

| 屬性 | 核心呼叫 |
|---|---|
| `Camera`（初始化前） | `camera_count()`, `camera_info(i)` |
| `CameraName`, `CameraID`, `USB Host`, `PixelSize (um)` | `info()` |
| `SDKVersion` | `sdk_version()` |
| `SerialNumber` | `serial_number()` |
| `BitDepth` | `sensor_bit_depth()` |
| `Binning` | 以新的合併像素、全幅呼叫 `set_roi()` |
| `PixelType` | `set_pixel_format()` |
| `Exposure` | `set_exposure_us()`（ms × 1000） |
| `CCDTemperature` | `temperature_c()` |
| `Gain`, `Offset`, `USBTraffic`, `Gamma`, `Target Temperature`, `Cooler Power Percentage`, `White Balance Red/Blue`, `Fan`, `Power LED Brightness` | `get_control` / `set_control`（表 `kIntControls`） |
| `Cooler Switch`, `Anti-dew Switch`, `High Speed Mode`, `Hardware Bin`, `Fan`（只有開／關的相機） | `set_control(type, 0/1)`（表 `kSwitchControls`） |
| `USBTraffic Auto`, `Exp Auto`, `Gain Auto`, `White Balance Auto` | `set_control(type, value, is_auto)`（表 `kAutoControls`） |
| `Flip` | `set_control(ASI_FLIP, …)`；ROI 跟隨 `unflip_roi()` |
| `TriggerMode` | `supported_modes()`, `set_camera_mode()` |
| `Preset Gain LowestRN`, `Preset Offset LowestRN`, `Preset Offset HighestDR` | `gain_offset_presets()` |
| `DroppedFrames` | `dropped_frames()` |
| `Cooler warm-up on close (s)` | `Shutdown()` 中 `warm_up_and_cooler_off()` 所用的 `WarmUpOptions::max_total` |
| `usbfs_memory_mb` | `usbfs_memory_mb()` |

`SnapImage` 呼叫 `snap()`；`StartSequenceAcquisition` 呼叫
`start_video()`，並傳入一個呼叫 `InsertImage` 的回呼；ROI 相關呼叫則交給
`set_roi()`。

下一步：[範本指南](../template.md)。
