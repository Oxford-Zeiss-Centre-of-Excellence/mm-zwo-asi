# 與官方轉接器的差異 {#differences-from-the-official-adapter}

!!! summary "請先閱讀"
    ZWO 官方的 Micro-Manager 轉接器（`mmgr_dal_ZWO.dll`，裝置
    `MM_ASICam` 及 `MM_EFW`）只支援 Windows。本轉接器可在 Windows、Linux 及 macOS 上運行，
    遵從[相機規則](camera-rules.md)，並已在同一部 ASI6200MM Pro 上與官方轉接器
    作實測比較。

## 行為 {#behaviour}

標有「（原始碼）」的行取自閱讀官方的 `MyASICam2.cpp`；數字來自在相機上進行的
冒煙測試（smoke test）。

| 項目 | 官方轉接器 | 本轉接器 |
|---|---|---|
| 平台 | Windows | Windows、Linux、macOS（盡力支援） |
| 模組／裝置名稱 | `ZWO` / `MM_ASICam`（+ `MM_EFW`） | `ZWOASI` / `ZWOASI-Camera`（兩者可同時安裝） |
| `startSequenceAcquisition(n, …)` | 忽略 `n`，一直運行至停止 | 擷取 `n` 幅影像後停止 |
| 影片等待時間 | `2 × exposure` ms（原始碼） | `2 × exposure + max(500, 2 × readout)` ms（[規則 3](camera-rules.md#rule-3-video-wait)） |
| 曝光讀回 | 截斷至整數 ms（原始碼） | µs 精度 |
| 更改合併像素 | 按比例縮放舊的 ROI：合併 4 → 1 得出寬度 9568（原始碼） | 以新的合併像素設定使用全幅 |
| USB 流量（USB traffic，BandWidth） | 保持原狀 | 在 USB3 主機上設為最大 |
| 合併 4 | 靜默更改硬件合併像素／速度設定（暗場平均值 190.7 對 202） | `Hardware Bin` 明確設定，並記錄於元數據 |
| RAW16 + High Speed Mode（在 SDK 中逾時） | 沒有防範 | 拒絕 |
| 硬件合併像素 3（第 3176 列以外出現條紋） | 沒有防範 | 寬度 ≤ 3176 |
| 上一次工作階段遺留的設定 | 轉接器不會重設 | 開啟時設定每個模式 |
| 冷卻器開啟時關閉 | 冷卻器立即停止（ASICloseCamera） | 先把目標溫度逐步調高（有時限） |
| 丟幀 | 不報告（冒煙測試從到達時間的間隔推斷） | 逐幀計數（`ZWOASI-SDKDroppedFrames`） |
| 值得注意的屬性 | （未比較） | `Fan` 速度、`TriggerMode`、`BitDepth`、`SerialNumber`、`Power LED Brightness`、`Cooler warm-up on close (s)`、`usbfs_memory_mb`；全部：[Python API](python/api.md#properties) |
| EFW 濾鏡輪 | 有 | 暫未支援（[路線圖](roadmap.md)） |
| 載入後的合併像素（2026-12-18） | 只有第一次更改生效：先後設定合併 1、4、2 後，影像仍為 4784 × 3194；`getROI()` 永遠是 `[0, 0, 0, 0]`，因此無法先設合併像素再讀回 ROI | 每次更改都生效；`getROI()` 傳回實際套用的 ROI |
| 經 scopectl 以合併 2 + Hardware Bin 即時預覽（2026-12-18） | 被拒絕：讀回的 ROI 是感光元件尺寸的兩倍；*Hardware Bin* 從未開啟，10 s 內 0 fps | 9.1 fps；之後還原 *Hardware Bin* |
| 序列擷取令循環緩衝區（circular buffer）溢出（60 幅全幅，4 GB，2026-12-18） | 在 36/60 時以逾時結束，沒有溢出錯誤 | 在 37/60 時給出清晰的 `RuntimeError` |

## 基準：官方轉接器在 ASI6200MM Pro 上的表現 {#baseline-official-adapter-on-the-asi6200mm-pro}

冒煙測試 2026-12-18（`tools/phase0/smoke_official.py`，[記錄](hw-sessions/20261218-asi6200mm-official-baseline.md)），
MMCore 12.5.1，裝置介面（device interface）75：

| 測量項目 | 官方轉接器 | 本轉接器的目標 |
|---|---|---|
| 初始化 | 3 s | ≤ 3 s |
| 循環緩衝區 | 讀回 4096 MB | 相同 |
| 單幀拍攝，合併 1（gain 0，offset 20，10 ms） | 1.83 s（直接用 SDK：0.75 s） | ≤ 0.9 s |
| 單幀拍攝，合併 4 | 0.41 s | —（軟件合併 4 會讀出整個感光元件） |
| 序列擷取，合併 1 | 3.19 fps，390 MB/s，100/100 幀，2 次「疑似」丟幀 | ≥ 3 fps，SDK 報告的丟幀為 0 |
| 序列擷取，合併 4 | 6.47 fps，10 次「疑似」丟幀，暗場平均值 190.7（隱含硬件合併像素） | 明確設定 `Hardware Bin` |
| 冷卻（目標溫度 5 °C） | 300 s 內由 41.2 → 8.1 °C，功率 85 % | 相同硬件 |
| 回溫 5 → 20 °C，每 60 s 5 °C | 冷卻器關閉時感光元件 11.6 °C | 預設回溫曲線 |

本轉接器在同一部相機上的結果：[硬件測試記錄](hw-sessions/index.md)。

表格末尾三行標明 2026-12-18 的資料，來自 2026-12-18 的 scopectl 端對端測試：
Oxford-ZEISS Centre of Excellence 的（非公開）顯微鏡控制平台，在同一部相機上
透過 pymmcore-plus 0.19 及 Micro-Manager 2.0.3（nightly 20261216）驅動兩個轉接器。

下一步：[範本指南](template.md)
