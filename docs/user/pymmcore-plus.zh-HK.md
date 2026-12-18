# pymmcore-plus {#pymmcore-plus}

執行快速入門範例。它會單幀拍攝（snap）、錄製一段短序列、開啟冷卻器，然後關閉相機：

```powershell
pixi run -e test python examples/quickstart.py "C:\Program Files\Micro-Manager-2.0"
```

該資料夾必須有發佈壓縮檔中的 `mmgr_dal_ZWOASI` 及 `ASICamera2`
（[安裝](install-windows.md)）。沒有相機時，改為傳入模擬編譯：
執行 `pixi run build` 後的 `build/win-mock/adapter`。

```python title="examples/quickstart.py"
--8<-- "examples/quickstart.py:quickstart"
```

模組 `ZWOASI`，裝置 `ZWOASI-Camera`。轉接器是為裝置介面（device interface）75
編譯的，這正是 pymmcore 12.5.1.**75** 所要求的；名稱為 `…-di75-…` 的發佈壓縮檔即為相符。

## 序列擷取及循環緩衝區 {#sequences-and-the-circular-buffer}

請在第一次序列擷取（sequence）前設定緩衝區：預設大小只能容納很少幾幀
122 MB 的影像。

```python
core.setCircularBufferMemoryFootprint(4096)   # MB
```

序列執行期間要把幀取出，就像快速入門範例那樣，否則循環緩衝區（circular buffer）
會溢出。每一幀的元數據都有 `ImageNumber` 及
`ZWOASI-SDKDroppedFrames`，即 SDK 自己計算的丟幀數目
（所有鍵：[逐幀元數據](../dev/python/api.md#per-frame-metadata)）。

## 了解更多 {#learn-more}

| 要… | 閱讀 |
|---|---|
| 更改曝光、增益、感興趣區域（ROI）、合併像素（binning） | [Python 01 設定](../dev/python/01-settings.md) |
| 錄製序列、檢查丟幀、即時檢視 | [Python 02 序列擷取](../dev/python/02-sequence.md) |
| 安全地冷卻及回溫 | [Python 03 冷卻](../dev/python/03-cooling.md) |
| 量度暗場及熱像素 | [Python 04 暗場校準](../dev/python/04-dark-calibration.md) |
| 查閱屬性、其可用值及預設值 | [Python API 參考](../dev/python/api.md) |

下一步：[相機要點](camera-facts.md)
