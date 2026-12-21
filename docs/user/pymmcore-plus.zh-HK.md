# pymmcore-plus {#pymmcore-plus}

透過 `pymmcore-plus` 用 Python 控制相機：支援單張拍攝、序列擷取、冷卻控制及安全關閉。

## 執行完整範例 {#run-the-full-demo}

這個範例會示範完整流程：單張拍攝、錄製 5 幀序列、開啟冷卻器、讀取感光元件溫度，以及安全關閉相機：

```powershell
pixi run -e test python examples/quickstart.py "C:\Program Files\Micro-Manager-2.0"
```

請確認該資料夾內已放入發佈壓縮檔中的 `mmgr_dal_ZWOASI` 與 `ASICamera2`（[在 Windows 安裝](install-windows.md)）。沒有實體相機時，可先執行 `pixi run build` 編譯模擬版本，再用 `pixi run example py-00` 體驗。

```python title="examples/quickstart.py"
--8<-- "examples/quickstart.py:quickstart"
```

- **模組名稱：** `ZWOASI`
- **裝置名稱：** `ZWOASI-Camera`
- **裝置介面版本：** `75`（對應 `pymmcore 12.5.1.75` 及名稱含 `…-di75-…` 的發佈壓縮檔）。

## 序列擷取及循環緩衝區 {#sequences-and-the-circular-buffer}

開始序列擷取（sequence）前，請先加大循環緩衝區（circular buffer）—預設大小只能容納極少數 122 MB 的全幅影像：

```python
core.setCircularBufferMemoryFootprint(4096)   # MB
```

拍攝期間請持續取出影像（如上方範例），否則緩衝區會溢出。每一幀的元數據都包含 `ImageNumber` 及 `ZWOASI-SDKDroppedFrames`（SDK 計算的丟幀數；完整欄位見[逐幀元數據](../dev/python/api.md#per-frame-metadata)）。

## 常用操作速查 {#common-recipes}

=== "加快讀取速度（硬件合併像素）"

    ```python
    core.setProperty("Camera", "Hardware Bin", "on")
    core.setProperty("Camera", "Binning", 2)       # 2, 3, or 4
    ```

=== "設定 ROI 並讀回實際尺寸"

    ```python
    core.setROI("Camera", 1000, 1000, 2000, 1000)  # x, y, width, height
    print(core.getROI("Camera"))                   # aligned to camera steps
    ```

=== "安全關閉並自動回溫"

    ```python
    # Default is 180 s; set to 0 only if you want immediate shut-off
    core.setProperty("Camera", "Cooler warm-up on close (s)", 180)
    core.unloadAllDevices()
    ```

## 了解更多 {#learn-more}

| 目標 | 指南 |
|---|---|
| 更改曝光、增益、局部區域（ROI）、合併像素（binning） | [Python 01 設定](../dev/python/01-settings.md) |
| 錄製序列、檢查丟幀、即時檢視 | [Python 02 序列擷取](../dev/python/02-sequence.md) |
| 安全冷卻及回溫 | [Python 03 冷卻](../dev/python/03-cooling.md) |
| 量度暗場及熱像素 | [Python 04 暗場校準](../dev/python/04-dark-calibration.md) |
| 查閱所有屬性、可用值及預設值 | [Python API 參考](../dev/python/api.md) |

下一步：[檢視器](viewer.md)
