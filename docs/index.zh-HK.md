# ZWO 顯微鏡相機 {#zwo-cameras-for-microscopy}

在 Windows、Linux 及 macOS 上，透過 **Micro-Manager** 或 **Python（pymmcore-plus）**
使用 [ZWO ASI 相機](https://www.zwoastro.com/product-category/cameras/)。
本專案同時提供一個[完整範例](dev/template.md)，示範如何為 Micro-Manager 加入新裝置。

按需要閱讀即可；每一頁都會連結到下一步。

## 選擇你的路線 {#pick-your-path}

| 你是… | 由此開始 | 簡要說明 |
|---|---|---|
| 顯微鏡用戶 | 安裝：[Windows](user/install-windows.md) · [Linux](user/install-linux.md) · [macOS](user/install-macos.md) | 安裝驅動程式（Windows）並把轉接器放入 Micro-Manager，即可開始拍攝。 |
| 開發者 | [開發者指南](dev/index.md) | 使用內建模擬相機編譯及測試所有功能（`pixi run ci`）。 |
| 加入新裝置 | [範本指南](dev/template.md) | 了解需要複製哪些檔案、先後次序及隨附的測試。 |

## 功能 {#features}

### 適合顯微鏡用戶 {#for-microscope-users}

- **支援 Windows、Linux 及 macOS**：同一套轉接器涵蓋三個桌面平台（[各作業系統的編譯](dev/building.md)；macOS 尚未以實機測試）。
- **可直接在 Micro-Manager GUI 使用**：裝置名稱為 `ZWOASI-Camera`，可與官方轉接器並存安裝，互不衝突（[Micro-Manager 指南](user/micro-manager.md)）。
- **支援 Python 自動化拍攝（pymmcore-plus）**：支援單張拍攝及指定張數的序列擷取，並可在每幀元數據中查看丟幀數（[pymmcore-plus 指南](user/pymmcore-plus.md)）。
- **安全冷卻與自動回溫**：可設定目標溫度及風扇轉速；關閉相機時會自動分段回溫，保護感光元件（[冷卻指南](user/cooling.md)）。
- **經實測驗證的增益／偏置建議值**：以真實暗場影像驗證，避免暗部細節遺失（[預設方案](user/presets.md)）。
- **像素合併、局部區域及速度設定**：支援軟件及硬件合併像素（binning），局部區域（ROI）會自動對齊相機步距並讀回實際值；High Speed Mode 僅適用於 RAW8（[相機屬性](user/properties.md)、[速度比較](user/camera-facts.md#speed)）。

### 適合開發者與維護人員 {#for-developers-and-maintainers}

- **無需實體相機即可測試**：模擬 SDK（mock SDK）可重現真實相機的實測行為，方便在任何電腦測試（[模擬 SDK](dev/mock-sdk.md)）。
- **可重現的建置環境**：透過 `pixi.lock`、CMake presets 及經雜湊值核對的 SDK 下載，確保 CI 建置一致（[建置系統](dev/build-system.md)）。
- **新裝置範本**：清楚列出新增 Micro-Manager 裝置轉接器所需的檔案結構與測試（[範本指南](dev/template.md)）。

## 快速入門 {#quickstart}

開始前，請先安裝驅動程式（Windows）並把發佈壓縮檔解壓至 Micro-Manager 資料夾：
[Windows](user/install-windows.md) · [Linux](user/install-linux.md) · [macOS](user/install-macos.md)。

=== "Micro-Manager GUI（推薦新手）"

    1. 開啟 Micro-Manager，前往 *Devices → Hardware Configuration Wizard*。
    2. 展開 **ZWOASI**，加入 **ZWOASI-Camera**，選擇相機後儲存 `.cfg` 設定檔。
    3. 前往 *Tools → Options*，將序列緩衝區設為 **2048–4096 MB**（ASI6200 全幅影像每幀約 122 MB）。
    4. 設定 **Gain = 0** 及 **Offset = 20**（避免暗部截斷為 0），然後按 **Snap** 拍攝。

    完整圖文教學 → [Micro-Manager GUI](user/micro-manager.md)。

=== "Python（pymmcore-plus）"

    用 Python 拍攝一幀 16-bit 影像：

    ```python
    --8<-- "examples/quickstart.py:snap"
    ```

    完整範例（序列擷取、冷卻器、安全關閉）→ [pymmcore-plus](user/pymmcore-plus.md)。

下一步：[在 Windows 安裝](user/install-windows.md) / [Linux](user/install-linux.md) / [macOS](user/install-macos.md)
