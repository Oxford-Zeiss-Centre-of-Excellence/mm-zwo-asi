# 相機規則 {#camera-rules}

!!! summary "請先閱讀"
    每條規則都是 ZWO SDK 或 ASI6200 曾經弄壞某些東西的一種行為。每條都
    **在 `src/core` 中強制執行**、**由模擬 SDK（mock SDK）重現**（所以
    倒退會令測試失敗），並且**有測試**（測試名稱見下表）。
    程式碼註解以 `Rule N` 引用規則。本頁說明原因；各方法
    見 [C++ API 參考](cpp/api.md)。

| # | 規則 | 核心 | 測試 |
|---|---|---|---|
| 1 | 先合併像素（binning）再設感興趣區域（ROI）；寬度對齊 ×8、高度 ×2、起點 ×2，向內對齊；讀回大小**及**起點 | `align_roi`, `set_roi` | `rule1_*`, `test_roi_aligned_*` |
| 2 | 永不混合單幀拍攝與影片模式；先停止影片並 join 線程 | `stop_video_locked`, `snap` | `rule2_*`, `test_continuous_then_snap` |
| 3 | 影片等待 = `2 × exposure + max(500, 2 × readout)` ms | `video_timeout_ms`, `stream_loop` | `rule3_*`, `test_long_exposure_live_*` |
| 4 | 照原樣報告 `BitDepth`；只對低於 16 位元的感光元件移位 | `post_process`, `output_bit_depth` | `rule4_*`, `test_12bit_model` |
| 5 | 只在 `IsTriggerCam` 時提供觸發模式 | `set_camera_mode` | `rule5_*` |
| 6 | Linux：`usbfs_memory_mb < 200` 時發出警告 | `usbfs_memory_mb` | `test_usbfs_property_on_linux` |
| 7 | CMake 讀取 `DEVICE_INTERFACE_VERSION`；它必須與 pymmcore 的相同 | `cmake/FetchMMDevice.cmake` | `test_device_interface_version_matches_pymmcore` |
| 8 | High Speed Mode 只配合 RAW8 | `set_control`, `set_pixel_format` | `rule8_*`, `test_high_speed_mode_is_raw8_only` |
| 9 | 硬件合併像素的特殊行為（quirk）：ASI6200 硬件合併像素 3 的寬度 ≤ 3176 | `quirks_for`, `max_width_locked` | `rule9_*`, `test_hardware_bin3_width_limited` |
| 10 | 永不信任上一次工作階段留下的狀態；開啟時設定每一個模式 | `apply_safe_defaults` | `rule10_*`, `test_reopen_ignores_leftover_camera_state` |

## 規則 1 — 先合併像素、對齊、讀回 {#rule-1-binning-first-align-read-back}

合法的 ROI 網格取決於合併像素，所以先套用合併像素，再以合併後的座標對齊
ROI：寬度為 8 的倍數，高度為 2 的倍數，起點為 2 的倍數，向內捨入（永不
擴大到用戶沒有要求的像素）。`strict` 會拋出例外而不是自動調整。

每次 `ASISetROIFormat` / `ASISetStartPos` 之後，核心都會把兩者讀回，
因為 SDK 會在不作通知的情況下改動它們：

- `ASISetROIFormat` 失敗時，會保留先前的格式；
- 在硬件合併像素 3 時，起點 x 1592 讀回來變成 1589。

轉接器的 `GetROI` 報告讀回的值。

改變合併像素會重設為新合併像素下的全幅。（官方轉接器會按比例縮放舊的
ROI，由合併像素 4 → 1 時因此失去了 8 欄。）

## 規則 2 — 單幀拍攝與影片模式永不重疊 {#rule-2-snap-and-video-never-overlap}

影片模式進行中呼叫 `ASIStartExposure`，或在 `ASIGetVideoData` 進行中呼叫
`ASIStopVideoCapture`，都可能令 USB 停頓。在任何單幀拍攝，或 ROI、格式、
HardwareBin、HighSpeedMode 改變之前，核心會先停止串流
（旗標 → join → 在串流線程上執行 `ASIStopVideoCapture`）。從幀回呼
（callback）中呼叫 `stop_video()` 會被拒絕（請改為在回呼中傳回 `false`）。

## 規則 3 — 影片等待 {#rule-3-video-wait}

ZWO 的經驗法則是 `2 × exposure + 500` ms。ASI6200 在
`ASIStartVideoCapture` 之後，**第一**幀全幅需要 0.75–1.1 s
（硬件合併像素時為 0.15–0.25 s），所以每一輪連拍的第一幀都會逾時
（2026-12-18 實測）。核心使用

```
wait_ms = 2 × exposure_ms + max(500, 2 × readout_ms)
```

第一幀的 `readout_ms = 1000`，其後則為實測幀週期減去曝光（經平滑處理）。
逾時會重試，永不當作錯誤：第一幀可能遲到，而在觸發模式下，只有觸發時
才會有幀。

## 規則 4 — 位元深度 {#rule-4-bit-depth}

`CameraInfo.BitDepth` 照原樣報告。ASI6200 有原生 16 位元
ADC：不需移位。位元數較少的感光元件輸出 MSB 對齊的 RAW16；額外的
像素類型 `RAW<n>` 會把它們向下移位。

## 規則 5 — 觸發模式 {#rule-5-trigger-modes}

只在觸發相機上呼叫 `ASISetCameraMode`；其他相機只提供
`internal`。

## 規則 6 — Linux 上的 usbfs {#rule-6-usbfs-on-linux}

低於 200 MB 時，大幀會逾時。轉接器會顯示這個值，並在日誌記錄一則
警告。見[在 Linux 安裝](../user/install-linux.md)。

## 規則 7 — 裝置介面版本 {#rule-7-device-interface-version}

`cmake/FetchMMDevice.cmake` 從已鎖定（pin）的 MMDevice 解析出
`DEVICE_INTERFACE_VERSION`，並寫入 `build_info.json` 及壓縮檔名稱。有一個
pytest 檢查它等於已鎖定的 pymmcore 的介面版本。見[版本編號](versioning.md)。

## 規則 8 — High Speed Mode 只限 RAW8 {#rule-8-high-speed-mode-is-raw8-only}

實測：在 RAW16 下，HighSpeedMode = 1 時，合併像素 1 及 3 永遠得不到任何
一幀（`ASIGetVideoData` 傳回 11，逾時；單幀拍攝以狀態 3 失敗），而在
合併像素 2/4 時會令暗場水平偏移（102 → 98.5 ADU）。核心在 16 位元格式下
拒絕 HighSpeedMode = 1（`UsageError`），並在切換到 16 位元格式之前把它
關閉。在 RAW8 下它正常運作（全幅 3.5 → 6.1 fps）。

## 規則 9 — 硬件合併像素的特殊行為 {#rule-9-hardware-bin-quirks}

`zwo::quirks_for(name)` 列出各型號的限制。ASI6200，硬件合併像素 3：
合併後的第 3184–3191 欄在每一行都是一條恆定約 24 600 ADU 的條紋，而第
3183 欄偏高。可用寬度為 3176（26.6 fps，乾淨）。在合併像素 3 且
HardwareBin = 1 時，ROI 限制為 `start_x + width ≤ 3176`；
開啟 HardwareBin 會收窄目前的 ROI。

硬件合併像素較快（合併像素 2：13 fps 對 3.2）但噪聲較大（暗場 σ 7.4 對
1.6），水平亦不同（偏置 20 時中位數 112 對 202 ADU）：校準用暗場
必須與合併像素模式相符。

## 規則 10 — 開啟時設定所有東西 {#rule-10-set-everything-on-open}

SDK 會在關閉／開啟之間保留格式及控制項：一次測試之後，相機重新開啟時
是 RAW8、HighSpeedMode 開啟、曝光 1 ms。開啟時核心按以下次序設定：
HighSpeedMode 0、HardwareBin 0、相機模式 NORMAL、RAW16 全幅合併像素 1、
Flip none、USB3 上的 BandWidth 設為最大值（SDK 預設的 50 令幀率減半）、
Exposure 設為 SDK 預設值、Gain / Offset 設為該型號的實測預設值（如有的話）
（`ModelQuirks`；ASI6200：gain 0 / offset 20，因為 SDK 的 200 / 1 會截斷
暗像素），否則用 SDK 預設值；auto 關閉。

## 關閉時的冷卻器 {#cooler-on-close}

這不是一條編號規則，但經過實測：`ASICloseCamera` 會關掉 TEC。
`Camera::warm_up_and_cooler_off()` 會分步提高目標溫度（預設每 60 s
提高 5 °C，有上限），然後關掉它；轉接器在 `Shutdown()` 中呼叫它。

下一步：[與官方轉接器的分別](differences-official.md)
