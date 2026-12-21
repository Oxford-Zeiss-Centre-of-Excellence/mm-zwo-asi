# 疑難排解 {#troubleshooting}

!!! summary "最常見的解決方法"
    大部分問題都屬於以下四種：**另一個程式正在佔用相機**、**循環緩衝區（circular buffer）太小**、**沒有接上 12 V 電源（無法冷卻）**，或在 Linux 上 **`usbfs_memory_mb` 仍為 16**。

| 症狀 | 常見原因 | 解決方法 |
|---|---|---|
| `Camera` 顯示 *no ASI camera connected* | 另一個程式正在使用相機、缺少驅動程式（Windows）、缺少 udev 規則（Linux）或連接線問題 | 先關閉 ASIStudio / SharpCap / 其他 Micro-Manager 視窗；Windows 可執行 `pixi run install-driver-check` 或重裝驅動 |
| 序列擷取約 2 幀後停止，顯示「buffer overflow」 | 循環緩衝區太小，容納不了 122 MB 全幅影像 | 呼叫 `setCircularBufferMemoryFootprint(4096)`，或在 Micro-Manager *Tools → Options* 調大緩衝區 |
| 完全無法冷卻 | 未接上外置 12 V 電源 | 接上 12 V / 3 A 電源，確認 `Cooler Power Percentage` 開始上升 |
| 冷卻器功率達 100 %，但未達目標溫度 | 目標溫度比環境溫度低超過約 27 °C | 將目標設為**環境溫度 − 20 °C**（[冷卻](cooling.md)） |
| 關閉 Micro-Manager 需時長達 3 分鐘 | 關閉時正在執行冷卻器自動回溫 | 調低 `Cooler warm-up on close (s)`，或設為 `0` |
| 裝置清單中沒有 *ZWOASI* | 轉接器未複製到 Micro-Manager 資料夾，或介面版本不符 | 複製壓縮檔內所有檔案；在 *Help → About* 確認裝置介面與 `di75` 相符 |
| Windows：裝置管理員顯示黃色警告標記 | 未安裝相機驅動程式 | 安裝 ZWO 的 **ASI Cameras driver**（或執行 `pixi run install-driver`） |
| Linux：影像逾時或丟幀 | `usbfs_memory_mb` 仍為 16 | 跟隨[在 Linux 安裝](install-linux.md)第 1 步調高至 200 |
| 「High Speed Mode is RAW8-only」 | 在 RAW16 格式下開啟 High Speed Mode | 先把 `PixelType` 切換至 `RAW8`，或關閉 High Speed Mode |
| 「binning … not supported」或 ROI 比要求的小 | ROI 尺寸需對齊步距（寬度 × 8、高度 × 2），或硬件合併像素 3 的寬度上限 | 使用 `getROI` 讀回實際套用的尺寸 |
| 暗場影像出現純黑（0 值）像素 | 該增益下的偏置（offset）太低 | 參考[預設方案](presets.md)（例如 Gain 0 / Offset 20） |
| macOS：「cannot be opened」 | 系統隔離標記（quarantine flag） | 執行 `xattr -d com.apple.quarantine <files>` |
| Linux / macOS：Python 程式完成後以 `FATAL: exception not rethrown` 中止 | Python 關閉時，Micro-Manager 仍在向 Python 傳送事件（電腦繁忙時較易發生） | 在 `unloadAllDevices()` 之後，以 `pymmcore.CMMCore.registerCallback(core, None)` 結束程式，與範例相同 |

**查看日誌：** Micro-Manager 的 *CoreLog* 記錄了所有轉接器訊息與 SDK 錯誤代碼（例如 `ZWO SDK error: ASI_ERROR_TIMEOUT`）。

下一步：[開發者指南](../dev/index.md)
