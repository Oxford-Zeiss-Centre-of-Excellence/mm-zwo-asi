# zh-HK glossary (繁體中文，香港)

Term list used for the Traditional Chinese (Hong Kong) translation of the
user and developer guides (`docs/**/*.zh-HK.md`). Follow it on every page.

Rules:

- 香港書面語，香港用詞及標點：「」『』，全形 ，。：；（）。
- First use of a term on a page: Chinese, then the English in full-width
  brackets, e.g. 循環緩衝區（circular buffer）. Later uses: Chinese only.
- Keep in English: code, commands, file names, paths, property names
  (`Gain`, `Offset`, `Cooler Switch`, `Target Temperature`,
  `Cooler warm-up on close (s)` …), menu paths and button names in the
  Micro-Manager GUI (*Tools → Options*, **Snap** …, the GUI is English),
  device/library names (ZWOASI, ZWOASI-Camera), product names
  (Micro-Manager, pymmcore-plus, pixi, ZWO, ASI6200MM Pro, ASIStudio,
  SharpCap), units and numbers.
- Code blocks are never translated (not even comments).
- Translated headings carry the English slug: `## 冷卻 {#cooling}`, so
  links with `#anchor` work in both languages.

| English | 繁體中文（香港） | Notes |
|---|---|---|
| adapter, device adapter | 裝置轉接器（device adapter）；轉接器 | Micro-Manager's plug-in library |
| ambient (temperature) | 環境溫度 | |
| anti-dew | 防結露 | property name `Anti-dew Switch` stays English |
| best-effort | 盡力支援 | |
| bin, binning | 合併像素（binning） | |
| software bin / hardware bin | 軟件合併像素 / 硬件合併像素 | property `Hardware Bin` stays English |
| build (verb) / build from source | 編譯 / 從原始碼編譯 | |
| calibration, calibrate | 校準 | page *Calibrate your camera* = 相機校準 |
| calibration darks | 校準用暗場 | |
| camera | 相機 | |
| circular buffer / sequence buffer | 循環緩衝區（circular buffer） / 序列緩衝區 | |
| clip (to 0) | 截斷（clip）為 0 | |
| configuration file | 設定檔 | `.cfg` |
| configuration group | 設定組（configuration group） | |
| cooler / cooling | 冷卻器 / 冷卻 | |
| condensation / dew point | 凝結 / 露點 | |
| dark frame, darks | 暗場（dark frame）；暗場影像 | |
| dark level | 暗場水平 | |
| default | 預設 | |
| dependency | 依賴項 | |
| device interface | 裝置介面（device interface） | `di75` |
| driver | 驅動程式 | |
| dynamic range | 動態範圍 | |
| environment (pixi) | 環境 | |
| exposure | 曝光 | |
| fan | 風扇 | |
| file / folder | 檔案 / 資料夾 | |
| first test | 首次測試 | |
| frame / full frame | 幀 / 全幅 | |
| frame rate | 幀率 | fps stays |
| gain / offset | 增益（gain） / 偏置（offset） | property names `Gain` / `Offset` stay |
| hash / signature / certificate thumbprint | 雜湊值 / 數碼簽署 / 證書指紋 | |
| high conversion gain (HCG) | 高轉換增益（HCG） | |
| install / installer | 安裝 / 安裝程式 | |
| kernel / kernel command line | 內核 / 內核啟動參數 | |
| library | 程式庫 | |
| log | 日誌 | |
| main window | 主視窗 | |
| menu | 菜單 | |
| metadata | 元數據 | |
| mock SDK / mock camera | 模擬 SDK（mock SDK） / 模擬相機 | |
| pixel | 像素 | |
| power (cooler power) | 功率 | |
| power supply | 電源 | |
| pre-initialisation property | 初始化前屬性（pre-initialisation property） | |
| preset | 預設方案（preset） | not 預設 alone (= default) |
| property | 屬性 | |
| quarantine flag | 隔離標記（quarantine flag） | macOS |
| quirk | 特殊行為（quirk） | |
| read noise | 讀出噪聲（read noise） | |
| readout | 讀出 | |
| release zip / releases page | 發佈壓縮檔 / 發佈頁面 | |
| repository | 儲存庫（repository） | |
| resolution | 解像度 | |
| ROI | 感興趣區域（ROI）；其後用 ROI | |
| screenshot | 螢幕截圖 | |
| sensor | 感光元件（sensor） | |
| sequence (acquisition) | 序列擷取（sequence） | |
| settings / set | 設定 | |
| snap | 單幀拍攝（snap） | button **Snap** stays |
| software | 軟件 | |
| status line | 狀態列 | |
| support / supported | 支援 | |
| target (temperature) | 目標溫度 | |
| template | 範本 | |
| terminal | 終端機 | |
| test pattern | 測試圖案 | |
| time out | 逾時 | |
| troubleshooting | 疑難排解 | |
| udev rule | udev 規則 | |
| user | 用戶 | |
| user guide / developer guide | 用戶指南 / 開發者指南 | |
| USB traffic | USB 流量（USB traffic） | SDK control |
| warm-up (on close) | 回溫（關閉時） | |
| wizard | 精靈（wizard） | *Hardware Configuration Wizard* stays English |
| zoom | 縮放 | |

## Developer guide terms

| English | 繁體中文（香港） | Notes |
|---|---|---|
| lesson / track | 課 / 路線 | "Python 00" stays |
| example | 範例 | |
| Hello world | Hello world | keep |
| test-first, test-driven | 先寫測試 | |
| red / green (test state) | 紅燈（失敗） / 綠燈（通過） | |
| test case / test suite | 測試案例 / 測試套件 | |
| fixture (captured camera data) | 測量數據檔（fixture） | pytest fixture: 夾具（fixture） |
| mock / mock SDK hook | 模擬 / 模擬 SDK 測試接口（hook） | |
| core (zwo::core) | 核心（core） | |
| layer | 層 | |
| callback | 回呼（callback） | |
| thread / stream thread | 線程 / 串流線程 | |
| mutex / lock | 互斥鎖（mutex） / 鎖 | |
| stream, streaming / video mode | 串流 / 影片模式（video mode） | |
| state machine | 狀態機 | |
| exception / throw | 例外 / 拋出 | |
| header (file) | 標頭檔 | |
| build system / preset (CMake) | 建置系統 / CMake 預設組態（preset） | not 預設方案 (= gain/offset preset) |
| pin, pinned (version, hash) | 鎖定（pin） | |
| release / tag | 發佈 / 標籤（tag） | |
| workflow (CI) | 工作流程（workflow） | |
| drift (docs vs code) | 偏離 | |
| hardware session (report) | 硬件測試記錄 | |
| porting | 移植 | |
| roadmap | 路線圖 | |
| contributing | 參與貢獻 | |
| reference (API) | 參考 | |
| Rule N (camera rule) | 規則 N | `Rule N` in code comments stays |
| function / method / type / field / constant | 函式 / 方法 / 型別 / 欄位 / 常數 | |
| constructor / destructor / declaration | 建構函式 / 解構函式 / 宣告 | |
| condition variable / flag / poll / block | 條件變數 / 旗標 / 輪詢 / 阻塞 | |
| SDK control / read-only | 控制項 / 唯讀 | |
| trigger mode / bit depth / serial number | 觸發模式 / 位元深度 / 序號 | |
| dropped frames | 丟幀 | |
| live mode / live view | 即時模式（live mode） / 即時檢視 | |
| smoke test / baseline | 冒煙測試（smoke test） / 基準 | |
| upstream / mirror / cache | 上游 / 鏡像 / 快取 | |
| toolchain / changelog / versioning | 工具鏈 / 更新日誌 / 版本編號 | |
| hot pixel / zero pixel | 熱像素 / 零值像素 | |
| row / column (sensor) | 行 / 列 | |
| commit, pull request, issue, job, artifact | English | |
