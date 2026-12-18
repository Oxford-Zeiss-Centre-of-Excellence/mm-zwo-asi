# Python API 參考 {#python-api-reference}

!!! info "你會學到／需要"
    **你會學到：** `ZWOASI-Camera` 的每一個屬性、元數據鍵及錯誤，供查閱之用。
    **需要：** Python 課 [00](00-hello.md)–[04](04-dark-calibration.md)。

```python
from pymmcore_plus import CMMCorePlus

core = CMMCorePlus(mm_path=mm_dir)               # folder holding mmgr_dal_ZWOASI
core.loadDevice("Camera", "ZWOASI", "ZWOASI-Camera")
core.setProperty("Camera", "Camera", "0: ZWO ASI6200MM Pro")  # optional, pre-init
core.initializeDevice("Camera")
core.setCameraDevice("Camera")
```

模組 `ZWOASI`，裝置 `ZWOASI-Camera`，裝置介面（device interface）75（pymmcore
12.5.1.75.\*）。其他一切都經標準的 `CMMCorePlus` 呼叫進行：
`setProperty` / `getProperty`、`setExposure`、`setROI`、`snap`、
`startSequenceAcquisition`、`popNextImageAndMD`。

## 屬性 {#properties}

只會建立所連接相機支援的屬性（`ASIGetControlCaps`）；上下限來自相機。
下列數值為 ASI6200MM Pro 的數值（模擬 SDK（mock SDK）報告相同的數值）。
「預設」是 `initializeDevice` 之後立即得到的值。

### 識別及狀態（唯讀） {#identity-and-status-read-only}

| 屬性 | 類型 | ASI6200 的值 | SDK 來源 |
|---|---|---|---|
| `CameraName` | string | `ZWO ASI6200MM Pro` | `ASI_CAMERA_INFO.Name` |
| `CameraID` | int | `0` | `ASI_CAMERA_INFO.CameraID` |
| `SerialNumber` | string | 16 位十六進制數字；相機沒有序號則不設此屬性 | `ASIGetSerialNumber` |
| `SDKVersion` | string | `1, 42, 0, 0` | `ASIGetSDKVersion` |
| `USB Host` | string | `USB3` / `USB2` | `IsUSB3Host` |
| `BitDepth` | int | `16` | `ASI_CAMERA_INFO.BitDepth`（ADC 位元數，不是容器的位元數） |
| `PixelSize (um)` | float | `3.76` | `ASI_CAMERA_INFO.PixelSize` |
| `CCDTemperature` | float | °C | `ASI_TEMPERATURE` ÷ 10 |
| `Cooler Power Percentage` | int | 0–100 | `ASI_COOLER_POWER_PERC` |
| `DroppedFrames` | int | 自上次序列開始起計 | `ASIGetDroppedFrames` |
| `Preset Gain LowestRN` | int | `300` | `ASIGetGainOffset` |
| `Preset Offset LowestRN` | int | `50` | `ASIGetGainOffset`（會截斷；見[預設方案](../../user/presets.md)） |
| `Preset Offset HighestDR` | int | `10` | `ASIGetGainOffset`（會截斷） |
| `usbfs_memory_mb` | int | 只限 Linux | `/sys/module/usbcore/parameters/usbfs_memory_mb` |
| `Description` | string | | |

### 設定 {#settings}

| 屬性 | 類型 | 可用值（ASI6200） | 預設 | 初始化前 | 作用 | SDK 控制項 |
|---|---|---|---|---|---|---|
| `Camera` | string | 每部已連接相機的 `<index>: <name>` | 第一部相機 | **是** | 開啟哪一部相機 | `ASIGetCameraProperty` |
| `Exposure` | float, ms | 0.032 – 2 000 000 | 10 | | 微秒解像度；1.234 ms 保持為 1.234 | `ASI_EXPOSURE`（µs） |
| `Binning` | int | 1, 2, 3, 4 | 1 | | 把感興趣區域（ROI）重設為新合併像素（binning）下的全幅；除非開啟 *Hardware Bin*，否則為軟件合併像素 | `ASISetROIFormat` |
| `PixelType` | string | `RAW16`、`RAW8`（低於 16 位元的相機另有 `RAW<n>`） | `RAW16` | | RAW16 會關閉 *High Speed Mode* | `ASI_IMG_TYPE` |
| `Gain` | int | 0 – 700 | **0** | | 100 = 高轉換增益的切換點 | `ASI_GAIN` |
| `Offset` | int | 0 – 200 | **20** | | 增益 0 時每級約 10 ADU；增益 0 時應 ≥ 20 | `ASI_OFFSET` |
| `Hardware Bin` | string | `off`、`on` | `off` | | 在感光元件上合併像素：較快、噪聲較多、有自己的暗場水平；合併 3 時寬度 ≤ 3176 | `ASI_HARDWARE_BIN` |
| `High Speed Mode` | string | `off`、`on` | `off` | | **只限 RAW8**；RAW16 時會被拒絕 | `ASI_HIGH_SPEED_MODE` |
| `Flip` | string | `none`、`horz`、`vert`、`both` | `none` | | ROI 座標跟隨翻轉後的影像 | `ASI_FLIP` |
| `TriggerMode` | string | `internal`（具觸發功能的相機另有觸發模式） | `internal` | | | `ASISetCameraMode` |
| `USBTraffic` | int | 40 – 100 | USB3 時為 100 | | 所佔 USB 頻寬比例；設為 50 時全幅幀率減半 | `ASI_BANDWIDTHOVERLOAD` |
| `USBTraffic Auto` | string | `off`、`on` | `off` | | | `ASI_BANDWIDTHOVERLOAD` 的自動旗標 |
| `Exp Auto`、`Gain Auto` | string | `off`、`on` | `off` | | ZWO 自動曝光／增益 | 自動旗標 |
| `Target Temperature` | int, °C | −40 – 30 | 0 | | 冷卻器設定點 | `ASI_TARGET_TEMP` |
| `Cooler Switch` | string | `off`、`on` | `off` | | | `ASI_COOLER_ON` |
| `Cooler warm-up on close (s)` | int | 0 – 1800 | 180 | | 關閉時分步提高目標溫度，最長為此時間，然後關掉冷卻器；0 = 立即關掉 | 轉接器 |
| `Anti-dew Switch` | string | `off`、`on` | `off` | | 窗口加熱器 | `ASI_ANTI_DEW_HEATER` |
| `Fan` | int | 0 – 255（不能調速的相機為 `off`/`on`） | 255 | | | `ASI_FAN_ADJUST` / `ASI_FAN_ON` |
| `Power LED Brightness` | int | 0 – 255 | 255 | | | `ASI_PWRLED_BRIGNT` |
| `Gamma` | int | 相機的範圍 | 相機的預設值 | | 只適用於 8 位元輸出 | `ASI_GAMMA` |
| `White Balance Red`、`White Balance Blue`、`White Balance Auto` | | 只限彩色相機 | | | | `ASI_WB_R`、`ASI_WB_B` |

`TransposeCorrection`、`TransposeMirrorX/Y` 及 `TransposeXY` 是
Micro-Manager 的標準影像轉置屬性。

## 逐幀元數據 {#per-frame-metadata}

序列擷取中的每一幅影像（`popNextImageAndMD`）都帶有：

| 鍵 | 值 |
|---|---|
| `ImageNumber` | 本序列中的幀索引，由 0 起 |
| `Camera` | 裝置標籤 |
| `Binning` | 本序列的合併像素 |
| `ZWOASI-FrameIndex` | 與 `ImageNumber` 相同 |
| `ZWOASI-SDKDroppedFrames` | 自本序列開始以來 SDK 丟棄的幀數（由 SDK 計算，不是從間隔推測） |
| `ZWOASI-ElapsedMs` | 該幀到達時，自序列開始以來的毫秒數 |
| `ZWOASI-HardwareBin` | `1` / `0`：本序列的讀出模式 |
| `ZWOASI-HighSpeedMode` | `1` / `0` |
| `ZWOASI-PixelType` | `RAW16` / `RAW8` |

單幀拍攝（`snapImage` / `getImage`）沒有逐幀元數據。

## 錯誤 {#errors}

轉接器拒絕某個呼叫時，`CMMCorePlus` 會拋出 `RuntimeError`。錯誤訊息會指出
是哪個呼叫；轉接器的原因則記錄在 Micro-Manager 核心日誌
（`CoreLog*.txt`）中：

```python
try:
    core.setProperty("Camera", "High Speed Mode", "on")  # with RAW16
except RuntimeError as e:
    print(e)  # Cannot set property "High Speed Mode" to "on"
```

| 代碼 | 意思 |
|---|---|
| 10099 | 該要求對這部相機無效；文字會說明原因，例如 *High Speed Mode is RAW8-only*、*binning 5 not supported*、*exposure in progress* |
| 10100 + n | ZWO SDK 錯誤 `n`（`ASI_ERROR_CODE`），文字為 *ZWO SDK error: ASI_ERROR_…*，例如 10111 = `ASI_ERROR_TIMEOUT` |

超出屬性上下限的值（`Gain` 900）在到達轉接器之前便已被 Micro-Manager 拒絕，
同樣拋出 `RuntimeError`。

要求的 ROI 若違反相機的對齊規則，並不算錯誤：它會被移到最接近的合法 ROI，
而 `getROI()` 會傳回實際套用的值（在 ASI6200 上 `setROI(1, 1, 3, 3)` →
`[2, 2, 8, 2]`）。規則見[相機規則](../camera-rules.md)。

下一步：[C++ 00 Hello world](../cpp/00-hello.md)。
