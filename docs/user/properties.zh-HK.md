# 相機屬性 {#camera-properties}

在 Micro-Manager 中開啟 *Devices → Device Property Browser*。每一行
`Camera-…` 都是轉接器的一個屬性。以下是你在實驗中會設定的屬性：

| 工作 | 設定 | 參閱 |
|---|---|---|
| 曝光 | `Exposure`（ms，微秒解像度） | |
| 增益及偏置 | 按預設方案（preset）設定 `Gain` 及 `Offset`；相機開啟時為 gain 0 / offset 20 | [預設方案](presets.md) |
| 更快的幀率 | `Hardware Bin` 設為 `on` 並配合 `Binning` 2–4，或減少行數（感興趣區域（ROI））；`High Speed Mode` 只可配合 `PixelType` `RAW8` 使用 | [相機要點](camera-facts.md#speed) |
| 8 或 16 位元 | `PixelType` `RAW16`（預設）或 `RAW8` | |
| 冷卻 | 先設 `Target Temperature`，再把 `Cooler Switch` 設為 `on`；低於露點時把 `Anti-dew Switch` 設為 `on` | [冷卻](cooling.md) |
| 安全關閉（自動回溫） | `Cooler warm-up on close (s)`：預設 180 秒，設為 0 則立即關掉冷卻器 | [冷卻](cooling.md) |
| 方向 | `Flip`：`none`、`horz`、`vert`、`both`；ROI 跟隨翻轉後的影像 | |
| 多部相機 | `Camera`（只在 Hardware Configuration Wizard 中）：開啟哪一部；`SerialNumber` 可分辨相同型號的相機 | [Micro-Manager GUI](micro-manager.md#3-choose-which-camera) |

唯讀的行提供相機及本次執行的資訊：`CameraName`、
`BitDepth`（感光元件（sensor）的 ADC 位元數：ASI6200 為 16）、`CCDTemperature`、
`Cooler Power Percentage`、`DroppedFrames`、`USB Host`（應顯示 `USB3`），
以及 ZWO 建議的 `Preset …` 值。`Preset Offset HighestDR`（10）在 gain 0 時
會截斷（clip）暗像素；請用 20。

轉接器只會建立所連接相機支援的屬性，並使用相機自己的上下限。每個屬性、
其可用值、預設值及 SDK 控制項：[Python API 參考](../dev/python/api.md#properties)。

下一步：[疑難排解](troubleshooting.md)
