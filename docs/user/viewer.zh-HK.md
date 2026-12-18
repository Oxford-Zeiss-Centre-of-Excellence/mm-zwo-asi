# 檢視器 {#viewer}

在儲存庫（repository）資料夾中啟動檢視器，並指定存放轉接器的 Micro-Manager
資料夾：

```powershell
pixi run -e gui viewer "C:\Program Files\Micro-Manager-2.0"
```

不加參數時，它會使用 `mmcore find` 報告的資料夾。沒有相機時，先執行一次
`pixi run build`，然後改為指定模擬 SDK（mock SDK）的編譯：
`pixi run -e gui viewer build/win-mock/adapter`。

檢視器是一個由
[pymmcore-widgets](https://pymmcore-plus.github.io/pymmcore-widgets/)
組成的小視窗：提供即時檢視及相機設定，沒有擷取引擎。做實驗請用
[Micro-Manager](micro-manager.md) 或 [pymmcore-plus](pymmcore-plus.md)
腳本。第一次執行 `pixi run -e gui` 時會下載 Qt，需要一段時間。

## Camera 分頁 {#camera-tab}

![ASI6200MM Pro 蓋上鏡頭蓋時的檢視器：一幅暗場影像，以及 Camera 分頁中的 Snap、Live、曝光、增益/偏置預設方案、讀出及冷卻器設定](../assets/img/viewer/viewer-real-main.png)

ASI6200MM Pro 蓋上鏡頭蓋：影像是一幅暗場（dark frame）。

| 控制項 | 作用 |
|---|---|
| **Snap**、**Live** | 單幀拍攝（snap），或持續即時串流，直至再按 **Live** |
| Exposure | 曝光，單位 ms |
| Gain / offset preset | 把 `Gain` 及 `Offset` 設為實測的[預設方案（preset）](presets.md)；滑鼠提示說明每個方案的用途 |
| Readout | `Binning`、`Hardware Bin`、`PixelType`、`High Speed Mode`（只限 RAW8）；見[相機要點](camera-facts.md#speed) |
| Cooler | `Cooler Switch`、`Target Temperature`、`Cooler warm-up on close (s)`、`Fan`；感光元件溫度及冷卻器功率每 2 秒更新（[冷卻](cooling.md)） |

## ROI 及 All properties 分頁 {#roi-and-all-properties-tabs}

**ROI** 設定感興趣區域（ROI）：置中，或按起點及大小。轉接器會把它對齊相機的
步距，並讀回實際值。

**All properties** 列出相機的所有屬性，可直接修改（[相機屬性](properties.md)）。

![ASI6200MM Pro 的 All properties 分頁](../assets/img/viewer/viewer-real-properties.png)

這些圖片沒有顯示 `SerialNumber`；檢視器本身會列出它。

## 關閉 {#closing}

照常關閉視窗即可。如冷卻器開着，會有一個對話框保持開啟，期間轉接器逐步調高
目標溫度，最長 `Cooler warm-up on close (s)`（預設 180 秒），然後關掉冷卻器。
這段時間內請勿拔除相機。

同一時間只有一個程式可以開啟相機：啟動 Micro-Manager 或腳本前，請先關閉檢視器。

下一步：[相機要點](camera-facts.md)
