# ZWO 顯微鏡相機

一個可跨平台使用的 Micro-Manager 裝置轉接器（device adapter），用於 [ZWO ASI 相機](https://www.zwoastro.com/product-category/cameras/)；
同時也是一個[完整範例](dev/template.md)，示範如何為 Micro-Manager 及 pymmcore-plus 加入新裝置。

按需要閱讀即可；每一層都會連結到下一層。

## 選擇你的路線 {#pick-your-path}

| 你是… | 由此開始 | 一句話 |
|---|---|---|
| 顯微鏡用戶 | 安裝：[Windows](user/install-windows.md) · [Linux](user/install-linux.md) · [macOS](user/install-macos.md) | 安裝驅動程式（Windows）及轉接器壓縮檔，然後在 Micro-Manager 或 Python 中使用。 |
| 開發者 | [開發者指南](dev/index.md) | `pixi run ci` 以模擬相機編譯及測試所有內容。 |
| 加入新裝置 | [範本指南](dev/template.md) | 要複製哪些檔案、按甚麼次序，以及隨附哪些測試。 |

## 功能 {#features}

- **Windows、Linux 及 macOS**：同一套 CMake presets + pixi 編譯；CI 會編譯及測試全部三個平台（[各作業系統的編譯](dev/building.md)）。macOS 尚未以相機測試。
- **Micro-Manager GUI**：裝置名稱 `ZWOASI-Camera`，可與官方轉接器並存安裝（[Micro-Manager](user/micro-manager.md)）。
- **pymmcore-plus**：在 Python 中單幀拍攝及序列擷取，並遵從序列長度（[pymmcore-plus](user/pymmcore-plus.md)）。
- **冷卻**：關閉時有限時回溫，另可調風扇速度（[冷卻](user/cooling.md)）。
- **增益／偏置預設方案（preset）**：已用真實暗場（dark frame）驗證（[預設方案](user/presets.md)）。
- **合併像素（binning）及感興趣區域（ROI）**：軟件及硬件合併像素；ROI 按相機的步距對齊並讀回實際值（[相機屬性](user/properties.md)）。
- **明確的速度模式**：`Hardware Bin`、按行設定 ROI、High Speed Mode 只限 RAW8（[相機要點](user/camera-facts.md#speed)）。
- **逐幀元數據**，包括 SDK 的丟幀計數（[pymmcore-plus](user/pymmcore-plus.md#sequences-and-the-circular-buffer)）。
- **無需硬件即可測試**：模擬 SDK（mock SDK）重現真實相機的實測行為（[模擬硬件／SDK](dev/mock-sdk.md)）。
- **固定版本、可重現的依賴項**：`pixi.lock`、CMake presets、經雜湊值核對的 SDK 下載（[建置系統](dev/build-system.md)）。
- **新裝置範本**：要複製哪些檔案，按甚麼次序（[範本指南](dev/template.md)）。

## 快速入門 {#quickstart}

用 Python（pymmcore-plus）拍攝一幀：

```python
--8<-- "examples/quickstart.py:snap"
```

- 請先把發佈壓縮檔解壓到 Micro-Manager 資料夾（安裝：[Windows](user/install-windows.md) · [Linux](user/install-linux.md) · [macOS](user/install-macos.md)）。
- 完整範例：序列擷取、冷卻器、安全關閉 → [pymmcore-plus](user/pymmcore-plus.md)。
- 偏好圖形介面？[Micro-Manager GUI](user/micro-manager.md)。

下一步：[在 Windows 安裝](user/install-windows.md) / [Linux](user/install-linux.md) / [macOS](user/install-macos.md)
