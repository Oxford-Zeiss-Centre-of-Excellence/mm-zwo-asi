# 模擬硬件／SDK {#mock-hardwaresdk}

!!! summary "請先閱讀"
    **模擬 SDK（mock SDK）**是一個與 ZWO 的 `ASICamera2` **名稱及 C API 相同**的
    程式庫。它位於 `src/mock_sdk`，以 `ZWO_USE_MOCK_SDK` / `*-mock`
    CMake 預設組態（preset）啟用。它以 JSON（內置型號，或擷取所得的
    測量數據檔（fixture）資料夾）模擬一部相機，**計算違反協定的次數**（混用模式、
    影片模式期間更改 ROI 等），並重現每個實測到的特殊行為（quirk），因此
    [相機規則](camera-rules.md)無需硬件便可測試。

## 選擇相機 {#choosing-the-camera}

| 變數 | 作用 |
|---|---|
| `ZWO_MOCK_MODEL` | 內置型號：`asi6200mm`（預設）或 `synthetic12`（12 位元、有觸發功能的相機） |
| `ZWO_MOCK_FIXTURE` | 擷取所得 JSON 的資料夾（`tests/fixtures/asi6200mm`），優先於型號 |
| `ZWO_MOCK_NUM_CAMERAS` | 0–8（預設 1） |
| `ZWO_MOCK_TIME_SCALE` | 0.01 = 比真實快 100 倍（測試會使用） |
| `ZWO_MOCK_AMBIENT_C` | 冷卻器模型使用的環境溫度 |
| `ZWO_MOCK_CAP` | `1`：蓋上鏡頭蓋，每一幀（單幀拍攝及影片）都是暗場；`pixi run example py-04` 會設定它 |

內置型號是 `src/mock_sdk/models/*.json`，在編譯時嵌入；
它們與擷取所得的測量數據檔使用相同的格式（`tests/fixtures/README.md`）。

## 模擬的內容 {#what-it-simulates}

| 行為 | 來源 |
|---|---|
| 控制項、限制、預設值、每種合併像素的 ROI 限制、像素格式 | `controls.json`、`camera_info.json`、`roi_limits.json` |
| 每種（HardwareBin、HighSpeedMode、合併像素、每像素位元組數）組合的幀週期及首幀延遲；速率 ∝ 行數 | `speed_matrix.json`、`timings.json` |
| RAW16 + HighSpeedMode：合併 1／3 時沒有幀，單幀拍攝失敗 | `speed_matrix.json` |
| 硬件合併像素 3 的條紋（第 3184–3191 列）及起始 x 偏移（−3） | `hwbin_quirks.json` |
| 暗場：水平、噪聲、偏置比例、在 offset 10 時被截斷的隨機低值尾部、硬件合併像素的水平／噪聲 | `darks/summary.json`、型號 `darks`、`quirks.hw_bin_dark` |
| 暗場，合併 1：固定的逐像素圖案（偏置分佈、與實測分佈相符的逐像素讀出噪聲、熱像素），每一幀都相同 | `darks/summary.json` 中帶有 `temporal_std`、`fpn_std`、`sigma_ratio`、`hot_fraction`、`hot_excess_adu` 的項目（`tools/capture_darks.py`） |
| 冷卻器：最大 ΔT 27 °C，功率在 100 % 飽和，`ASICloseCamera` 會關閉它 | 型號 `cooler` |
| 設定在關閉／開啟之間保留 | 一律 |
| 一個小型幀佇列；較舊的幀被丟棄並計數 | 一律 |

非暗場的影像是一個編碼了位置及幀號的漸變圖案
（`ZWOMock_PatternValue`），因此測試可從像素值檢查 ROI、翻轉及幀次序。

## 測試接口（`zwo_mock.h`） {#test-hooks-zwo_mockh}

`ZWOMock_IsMock`、`ZWOMock_Reset`、`ZWOMock_ViolationCount`、
`ZWOMock_LastViolation`、`ZWOMock_LastVideoWaitMs`、`ZWOMock_ReadoutMs`、
`ZWOMock_PatternValue`、`ZWOMock_SetSerial`。Python 透過 `ctypes`，在轉接器所載入的
同一個程式庫上存取它們（`tests/python/conftest.py`，夾具（fixture）`mock`）。

## 測量數據檔 {#fixtures}

以相機透過 `pixi run -e hw capture-fixtures`
（`tools/phase0/capture_fixtures.py`）及 `tools/phase0/speed_matrix.py` 擷取；
`hwbin_quirks.json` 及預設方案（preset）的 `validation` 是根據真實幀人手編寫的。
`capture_meta.json` 中 `exit_code != 0` 的擷取會被拒絕。完整格式見 `tests/fixtures/README.md`。

下一步：[測試](testing.md)
