# 疑難排解 {#troubleshooting}

!!! summary "請先閱讀"
    大部分問題都屬以下其中一種：另一個程式已開啟相機、
    循環緩衝區（circular buffer）太小、12 V 電源未接上（無法冷卻），
    或在 Linux 上 `usbfs_memory_mb` 為 16。

| 症狀 | 原因 | 解決方法 |
|---|---|---|
| 裝置清單中沒有 *ZWOASI* | 轉接器不在 Micro-Manager 資料夾內，或裝置介面不符 | 複製壓縮檔內所有檔案；壓縮檔的 `di75` 必須與 Micro-Manager 的裝置介面（device interface）相符 |
| `Camera` 顯示 *no ASI camera connected* | 缺少驅動程式（Windows）、缺少 udev 規則（Linux）、連接線問題，或另一個程式正在使用 | `pixi run install-driver-check`；關閉 ASIStudio / SharpCap / 其他 Micro-Manager |
| Windows：裝置顯示黃色標記 | 未安裝驅動程式 | `pixi run install-driver` |
| Linux：幀逾時或丟失 | `usbfs_memory_mb` = 16 | [在 Linux 安裝](install-linux.md) |
| 序列擷取約 2 幀後停止，顯示「buffer overflow」 | 循環緩衝區容納不了 122 MB 的幀 | `setCircularBufferMemoryFootprint(4096)` 或 Micro-Manager *Tools → Options* |
| 「High Speed Mode is RAW8-only」 | 在 RAW16 下使用 High Speed Mode | 先切換到 RAW8，或不要開啟 |
| 「binning … not supported」或 ROI 比要求的小 | 感興趣區域（ROI）對齊（寬度 × 8、高度 × 2）或硬件合併像素（binning）3 的寬度限制 | 用 `getROI` 讀回 |
| 冷卻器功率 100 %，未達目標溫度 | 目標溫度比環境溫度低超過約 27 °C | 目標 = 環境溫度 − 20 °C（[冷卻](cooling.md)） |
| 完全無法冷卻 | 未接上 12 V 電源 | 接上電源；`Cooler Power Percentage` 應會上升 |
| 關閉 Micro-Manager 需時長達 3 分鐘 | 關閉時冷卻器回溫 | 把 `Cooler warm-up on close (s)` 調低，或設為 0 |
| 暗場（dark frame）出現 0 值 | 偏置（offset）對該增益而言太低 | [預設方案](presets.md) |
| macOS：「cannot be opened」 | 隔離標記（quarantine flag） | `xattr -d com.apple.quarantine <files>` |

日誌：Micro-Manager 的 *CoreLog* 包含轉接器的每一條訊息，包括 SDK
錯誤名稱（`ZWO SDK error: ASI_ERROR_TIMEOUT`，…）。

下一步：[開發者指南](../dev/index.md)
