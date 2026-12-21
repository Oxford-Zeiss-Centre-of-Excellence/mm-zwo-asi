# 範本指南：以本儲存庫為藍本建立新裝置 {#template-guide-a-new-device-from-this-repo}

!!! summary "請先閱讀"
    本儲存庫（repository）本來就是供人複製的。新的裝置轉接器（device adapter）（相機、載物台、
    激光、濾鏡輪）都按同樣的八個步驟、同樣的次序進行：
    **測量 → 擷取測量數據檔 → 核心程式庫 → 模擬 SDK → C++ 測試 →
    轉接器 → pytest → 硬件測試**，然後是 CI 及文件。下面每個步驟都列明
    要複製的檔案、要改的名稱，以及隨附的測試。
    以 ZWO 相機作為完整範例。

## 一段話說明概念 {#the-idea-in-one-paragraph}

廠商的 SDK 文件不足，而硬件放在桌上的時間有限。因此先**實測**裝置的真實行為，
並存成 JSON 測量數據檔（fixture）。一個與廠商 C API 相同的**模擬 SDK（mock SDK）**
重播這些測量數據檔，令上面的所有層都可以在 CI 中、無需硬件下開發及測試。
在硬件上發現的每個意外都成為一條編號的**規則**，而每條規則都要有核心（core）中的程式碼、
模擬中的行為、一個模擬測試及一個硬件測試。

## 要替換的名稱 {#names-to-replace}

| 本儲存庫 | 你的儲存庫（例子：一部「Foo」激光） |
|---|---|
| 儲存庫／pixi workspace `zwo-asi-microscopy` | `mm-foo-laser` |
| CMake 專案 `zwo_asi_microscopy`，選項前綴 `ZWO_` | `mm_foo_laser`、`FOO_` |
| C++ 命名空間 `zwo`，目標 `zwo::core`、`zwo::mock_sdk`、`zwo::asisdk`、`zwo::mm_adapter` | `foo`、`foo::core`、... |
| MM 模組 `ZWOASI`（`ZWO_MM_MODULE_NAME`），裝置 `ZWOASI-Camera` | `FooLaser`、`FooLaser-Laser` |
| 廠商程式庫 `ASICamera2`，標頭檔 `ASICamera2.h` | 廠商的程式庫及標頭檔 |
| `cmake/ZwoSdk.cmake`、`cmake/ZwoPlatform.cmake` | `FooSdk.cmake`、`FooPlatform.cmake` |
| `tests/fixtures/asi6200mm/`、`src/mock_sdk/models/asi6200mm.json` | `tests/fixtures/<model>/`、`models/<model>.json` |

請選一個不會與同一裝置的官方 Micro-Manager 轉接器衝突的模組名稱，
令兩者可以並存安裝。

## 逐個檔案 {#file-by-file}

| 檔案 | 複製方式 | 要改的地方 |
|---|---|---|
| `pixi.toml`、`.vsconfig`、`.gitignore`、`.gitattributes` | 照搬 | 名稱；加入廠商的執行期依賴項（這裏是 Linux／macOS 上的 `libusb`） |
| `CMakePresets.json` | 照搬 | 選項名稱（`ZWO_USE_MOCK_SDK` → `FOO_USE_MOCK_SDK`） |
| `CMakeLists.txt` | 照搬 | 專案名稱、選項、`HOMEPAGE_URL` |
| `cmake/FetchMMDevice.cmake`、`cmake/Dependencies.cmake` | 照搬 | 無需更改（MMDevice 的鎖定版本與 Micro-Manager 共用） |
| `cmake/ZwoPlatform.cmake` | 照搬 | 改名 |
| `cmake/ZwoSdk.cmake` | 重寫 | 把廠商程式庫匯入為 `foo::sdk`（各作業系統的檔名、Linux 連結依賴項、macOS install name + ad-hoc 簽署） |
| `cmake/Packaging.cmake`、`packaging/README-INSTALL.txt` | 照搬 | 壓縮檔名稱、列出的檔案、授權檔案 |
| `third_party/fetch_sdk.py` | 照搬 | `CAMERA_SDK` dict：URL、檔案、鏡像標籤（tag）、SHA256、內部成員 |
| `third_party/<vendor>_LICENSE.txt` | 新增 | 廠商 SDK 的授權（檢查是否容許再分發） |
| `tools/install_driver.py` | 修改 | 只在裝置需要驅動程式／udev 規則時才需要 |
| `tools/phase0/` | 修改 | `asi_sdk.py` → 廠商 API 的 ctypes 綁定；`capture_fixtures.py`、`smoke_official.py`、`speed_matrix.py` → 你的裝置可以測量的項目 |
| `src/core/` | 重寫 | 基於廠商 C API 的裝置類別 + 規則 |
| `src/mock_sdk/` | 重寫，保留結構 | 相同的匯出 C API、相同的程式庫 `OUTPUT_NAME`、`zwo_mock.h` 測試接口（hook）、JSON 型號載入器、使用 `zwo_embed_json()` 的 `CMakeLists.txt` |
| `src/mm/` | 重寫，保留結構 | 只呼叫核心的 MM 裝置類別（`CCameraBase`、`CShutterBase`、`CStageBase`、...） |
| `tests/core/test_support.hpp`、`cmake/TestDependencies.cmake` | 照搬 | 無需更改（doctest、`SKIP`） |
| `tests/CMakeLists.txt`、`tests/python/conftest.py` | 照搬 | 名稱、型號、`mock` 夾具（fixture）的測試接口名稱 |
| `.github/workflows/*.yml` | 照搬 | SDK 雜湊值變數、依賴項檢查中的檔名 |
| `mkdocs.yml`、`overrides/`、`docs/stylesheets/`、`docs/assets/` | 照搬 | 名稱、標誌、導覽 |

## 步驟，按次序 {#steps-in-order}

### 1. 測量（Phase 0）：趁硬件還在桌上 {#1-measure-phase-0-while-the-hardware-is-on-the-desk}

1. 編寫 ctypes 綁定（範例見 `tools/phase0/asi_sdk.py`）：只包括
   需要的呼叫，並檢查每個傳回碼。
2. 如果有官方轉接器，透過 pymmcore-plus 對它進行冒煙測試（smoke test）
   （`smoke_official.py`）。它的計時數字就是**基準**
   （[範例](differences-official.md#baseline-official-adapter-on-the-asi6200mm-pro)）。
3. 記錄 SDK 報告的一切及裝置的行為
   （`capture_fixtures.py`）：身份資料、每個控制項的最小值／最大值／預設值、ROI
   限制、計時、暗場、模式。失敗的擷取會被標記
   （`capture_meta.json` 的 `exit_code`）並被模擬 SDK 拒絕，所以不完整的測量數據檔永遠不會混進來。
4. 記錄每個模式的速度／延遲（`speed_matrix.py`）。最後以安全的次序
   還原裝置的狀態。
5. 撰寫一份[硬件測試記錄](hw-sessions/index.md)。

產出：`tests/fixtures/<model>/*.json` + 描述每個檔案的 `README.md`
（見 `tests/fixtures/README.md`），並提交。

### 2. 核心程式庫（`src/core`） {#2-core-library-srccore}

- 一個類別擁有一個裝置控制代碼；建構函式開啟裝置並**明確設定每個
  模式**（規則 10）；解構函式關閉裝置。
- 每個廠商呼叫都經過同一個檢查函式，把錯誤碼轉換成
  附帶該呼叫名稱的例外。
- 純輔助函式（對齊、逾時、單位換算）是獨立函式，
  因此 `tests/core/test_pure.cpp` 無需任何 SDK 便可測試它們。
- 邊做邊把規則寫進[相機規則](camera-rules.md)。

### 3. 模擬 SDK（`src/mock_sdk`） {#3-mock-sdk-srcmock_sdk}

- 匯出與廠商程式庫相同的 C 函式，使用相同的
  `OUTPUT_NAME`，令核心及轉接器無需更改便可連結到它。
- 從 JSON（`ZWO_MOCK_MODEL`）或測量數據檔資料夾（`ZWO_MOCK_FIXTURE`）載入型號。
- **計算違反協定的次數**而不是當機（`ZWOMock_ViolationCount`）：
  測試就是靠這個證明核心遵從規則。
- 重現每個實測到的特殊行為（quirk）（逾時、條紋、限制），
  實測數字放在型號 JSON 中，而不是寫在程式碼裏。
- 加入時間比例（`ZWO_MOCK_TIME_SCALE`），令緩慢的行為（冷卻、
  長曝光）在幾毫秒內完成。

### 4. C++ 測試（`tests/core`） {#4-c-tests-testscore}

保留 doctest（`tests/core/test_support.hpp`）。每條規則寫一個測試證明核心遵從它
（`ViolationCount == 0`），再寫一個證明模擬 SDK 重現該特殊行為（直接呼叫
模擬 SDK 並看到它失敗）。加入 `mock_*_match_measurements` 測試，
把模擬 SDK 與測量數據檔比較。在 `tests/CMakeLists.txt` 中每個模擬型號加一個
`add_zwo_test()`；每個測試案例都成為獨立的 ctest 測試。

### 5. Micro-Manager 轉接器（`src/mm`） {#5-micro-manager-adapter-srcmm}

- 只處理屬性、單位、元數據及 MM 回呼（callback）；不作任何廠商呼叫。
- 使用鎖定版本 MMDevice 中的 `ZWO_MM_DEVICE_INTERFACE_VERSION`。
- 輸出名稱為 `mmgr_dal_<Module>`，並使用 `src/mm/CMakeLists.txt` 中
  各作業系統的前綴／後綴（照搬 Linux 的 `$ORIGIN` RPATH 及 macOS 的
  `@loader_path` 處理）。

### 6. 透過 pymmcore-plus 執行 pytest（`tests/python`） {#6-pytest-through-pymmcore-plus-testspython}

複製 `conftest.py`（尋找轉接器、`--run-hardware`、`mock` ctypes
夾具）。`test_adapter_mock.py` 在 CMMCorePlus 中針對模擬 SDK 載入轉接器，
每個用戶可見的行為一個測試，另加兩個要原封不動複製的「管線」測試：
`test_adapter_file_name_matches_plugin_manager` 及
`test_device_interface_version_matches_pymmcore`。

### 7. 硬件測試 {#7-hardware-run}

`test_hardware.py`：每條規則及每個基準數字各一個 `@pytest.mark.hardware` 測試，
輸出 `HW-RESULT` 行。執行它，撰寫測試記錄，並把每個失敗變成修正或新規則
（規則 → 核心 → 模擬 → 模擬測試 → 硬件測試 → 文件）。

### 8. 發佈、CI、文件 {#8-release-ci-docs}

`pixi run build-release` 必須產生一個可在全新電腦上載入的壓縮檔。
然後複製工作流程（workflow）及文件網站；在[路線圖](roadmap.md)中寫下
你未做的部分。

## 首次發佈前的檢查清單 {#checklist-before-the-first-release}

- [ ] `pixi run ci` 及 `pixi run -e test pytest tests/python` 在每個平台上通過。
- [ ] `pixi run build-release` 的壓縮檔可在全新安裝的 Micro-Manager 中載入。
- [ ] 每條規則都有模擬測試及硬件測試。
- [ ] 已提交一份註明日期的硬件測試記錄。
- [ ] `mkdocs build --strict` 通過；用戶頁面註明哪些*未*測試。

下一步：[移植指南](porting.md)
