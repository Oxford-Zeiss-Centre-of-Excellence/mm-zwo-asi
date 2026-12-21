# 相機要點（ASI6200MM Pro） {#camera-facts-asi6200mm-pro}

!!! summary "最重要的五項要點"
    1. **全幅影像每幀約 122 MB。** 請把 Micro-Manager 的循環緩衝區（circular buffer）調大到 **2–4 GB**（[感光元件](#sensor)、[緩衝區設定](pymmcore-plus.md#sequences-and-the-circular-buffer)）。
    2. **想拍得更快？** 開啟 `Hardware Bin` 或縮小拍攝行數（ROI）。單用軟件合併像素**不會**加速讀出（[速度](#speed)）。
    3. **High Speed Mode 僅適用於 RAW8**（[已自動處理的相機限制](#quirks-the-adapter-handles)）。
    4. **冷卻最多可達環境溫度 − 27 °C**；關閉相機會同時關掉冷卻器（[冷卻](cooling.md)）。
    5. **Gain 0 時請用 Offset ≥ 20**，避免暗部像素截斷為純黑（[暗場背景值](#dark-level-and-noise-gain-0-10-ms)、[預設方案](presets.md)）。

以下所有數字均於 2026-12-18 在 ASI6200MM Pro 上實測（USB3、SDK 1.42、蓋上鏡頭蓋）。[原始數據](https://github.com/Oxford-Zeiss-Centre-of-Excellence/zwo-asi-microscopy/tree/main/tests/fixtures/asi6200mm)。

## 感光元件 {#sensor}

| | |
|---|---|
| 像素 | 9576 × 6388，3.76 µm |
| ADC | 16 bit（無需位移） |
| 增益（gain） | 0–700（單位 0.1 dB）；100 是高轉換增益的切換點 |
| gain 0 時 e⁻/ADU | 0.078（SDK `ElecPerADU`） |
| 像素格式 | RAW8、RAW16 |
| 觸發 | 沒有（並非觸發型相機） |

## 速度 {#speed}

**重點結論：** 幀率取決於**從感光元件讀取的行數**。軟件合併像素是在整幅影像讀出後才計算，因此只會縮小檔案大小，不會加快拍攝速度。

影片模式（video mode），1 ms 曝光，USB 流量（USB traffic）100：

![各模式幀率的橫向棒形圖：硬件合併像素 3 為 26.6 fps，1000 行 20.2，硬件合併像素 2 為 13.1，硬件合併像素 4 為 12.4，RAW8 加高速模式 6.1，RAW8 3.5，軟件合併像素 1 至 4 約 3.2 至 3.3 fps；RAW16 加高速模式在合併像素 1 及 3 逾時](../assets/img/plots/speed.png){ width="400" }

*ASI6200MM Pro 實測，2026-12-18，每個模式 15 幀
（[數據](https://github.com/Oxford-Zeiss-Centre-of-Excellence/zwo-asi-microscopy/blob/main/tests/fixtures/asi6200mm/speed_matrix.json)；硬件合併像素 3 採用轉接器所用的
3176 像素寬度：[數據](https://github.com/Oxford-Zeiss-Centre-of-Excellence/zwo-asi-microscopy/blob/main/tests/fixtures/asi6200mm/hwbin_quirks.json)）。*


| 模式 | 幀尺寸 | 幀率 |
|---|---|---|
| 軟件合併像素 1 | 9576 × 6388 | 3.3 fps（400 MB/s） |
| 軟件合併像素 2 / 3 / 4 | | 3.2 fps — **沒有更快** |
| 硬件合併像素 2 | 4784 × 3194 | 13.1 fps |
| 硬件合併像素 3 | 3176 × 2128（受限） | 26.6 fps |
| 硬件合併像素 4 | 2392 × 1596 | 12.4 fps |
| 1000 行，合併 1 | 9576 × 1000 | 20 fps |
| RAW8 全幅 | | 3.5 fps；開 High Speed Mode 為 6.1 fps |
| RAW16 + High Speed Mode | 合併 1 / 3 | **沒有影像**（逾時） |

軟件合併像素在完整讀出之後才進行，所以只會減少數據量，不會縮短
讀出時間。幀率與讀取的行數成比例。

開始序列擷取後的第一幀：0.75–1.1 s（軟件合併像素），
0.15–0.25 s（硬件合併像素）。合併 1 時單幀拍攝約需 0.8 s。

USB 流量有影響：在 SDK 預設值（50）下，全幅幀率減半。
轉接器在 USB3 上會把它設為最大值。

**儲存需要高速磁碟。** 全幅影像以 3.3 fps 計約為 400 MB/s，磁碟必須跟得上。
在 130 MB/s 的磁碟上，每秒只能儲存約 1 幀；循環緩衝區（circular buffer）
只能爭取時間（4 GB ≈ 33 幀全幅影像），之後便會失去影像。短時間連拍可用較大的
緩衝區；或以 ROI、硬件合併像素減少數據量；或使用持續速度 ≥ 400 MB/s 的
NVMe 高速磁碟。

## 暗場水平及噪聲（gain 0，10 ms） {#dark-level-and-noise-gain-0-10-ms}

| 模式 | Offset | 水平（ADU） | 噪聲 σ（ADU） |
|---|---|---|---|
| 軟件合併像素 1 | 20 | 202.7 | 4.7 |
| 軟件合併像素 3 | 20 | 202（中位數） | 1.6 |
| 硬件合併像素 2 | 20 | 112（中位數） | 7.4 |
| 硬件合併像素 3 | 20 | 112（中位數） | 8.9 |
| High Speed Mode（RAW16，合併 2/4） | 10 | 98.5（對比 102.3） | |

在軟件合併像素下，偏置（offset）每加一級約增加 10 ADU；硬件合併像素下則少得多。

## 已自動處理的相機限制 {#quirks-the-adapter-handles}

| 相機限制／特殊行為（quirk） | 轉接器的自動處理 |
|---|---|
| 硬件合併像素 3：合併後第 3184–3191 列出現約 24 600 ADU 的條紋 | 硬件合併像素 3 時把寬度限制為 3176 |
| SDK 會靜默移動 ROI 起點（硬件合併像素 3 時 1592 → 1589） | 讀回 ROI；`getROI` 顯示實際套用的值 |
| RAW16 + High Speed Mode 沒有影像 | 拒絕此組合；切換到 RAW16 會關掉它 |
| 相機會保留上一次的設定（例如 RAW8 + High Speed Mode） | 開啟時重新設定每一個模式 |
| 關閉相機會關掉冷卻器 | 先逐步提高目標溫度（[冷卻](cooling.md)） |
| 開啟後第一次讀取的溫度為 0.0 °C | 最多等候 1.5 s 取得真實讀數 |
| gain 0 時 offset 10 會把隨機的暗像素截斷為 0 | 建議用 offset 20（[預設方案](presets.md)） |
| ZWO 的 LowestRN 預設方案（gain 300 / offset 50）每幀截斷約 22 000 個像素 | 不建議使用；即使 offset 100 仍剩約 200 個 |

下一步：[預設方案](presets.md)
