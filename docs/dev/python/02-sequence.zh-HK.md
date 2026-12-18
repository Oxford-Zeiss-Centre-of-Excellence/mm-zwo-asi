# Python 02：序列擷取 {#python-02-sequence}

!!! info "你會學到／需要"
    **你會學到：** 擷取 N 幀、讀取逐幀元數據、檢查丟幀，以及執行即時模式（live mode）。
    **需要：** [01 設定](01-settings.md)。

## 範例 {#the-example}

```python title="examples/python/02_sequence.py"
--8<-- "examples/python/02_sequence.py:example"
```

## 執行 {#run-it}

```powershell
pixi run example py-02
```

在模擬 SDK（mock SDK）上的預期輸出（模擬 SDK 以實時執行這個範例，所以速率與相機相同）：

```text
frame 0 at 424 ms, SDK dropped so far: 0 | hw bin 0 | pixel type RAW16
frame 1 at 488 ms, SDK dropped so far: 0 | hw bin 0 | pixel type RAW16
frame 2 at 593 ms, SDK dropped so far: 0 | hw bin 0 | pixel type RAW16
20 frames of (2048, 2048), 10.3 fps after the first
dropped by the SDK: 0 (ok)
live: newest image (2048, 2048)
```

## 逐步說明 {#step-by-step}

**1. 設定循環緩衝區的大小。** Micro-Manager 把每一幀放進記憶體中的
循環緩衝區（circular buffer），再由你取出。其預設大小（數百 MB）可容納
兩幀 ASI6200 全幅影像；4096 MB 可容納 33 幀。請在第一次序列擷取前設定。

**2. 行數越少，每秒幀數越多。** 讀出時間取決於行數。2048 行的
感興趣區域（ROI）約為 10 fps；全幅（6388 行）則不論軟件合併像素為何，
都約為 3.2 fps（[相機要點](../../user/camera-facts.md#speed)）。

**3. 有限長度的序列。** `startSequenceAcquisition(N, 0, True)` 擷取 N
幀後自行停止。`True` 表示緩衝區溢出時停止，而不是覆寫幀。

**4. 邊擷取邊取出。** 幀一到達便取出。等到最後才取，只在 N 幀全部
放得進緩衝區時才可行。

```python
--8<-- "examples/python/02_sequence.py:sequence"
```

**5. 檢查元數據。** 每一幀都帶有其索引、自開始以來的時間，以及 **SDK**
至今丟棄了多少幀。`ZWOASI-SDKDroppedFrames` 上升表示 USB 連線或電腦
跟不上。轉接器計算的是 SDK 的丟幀，不會從時間間隔推測。所有鍵：
[Python API 參考](api.md#per-frame-metadata)。

```python
--8<-- "examples/python/02_sequence.py:metadata"
```

第一幀在開始後 0.4–1.1 秒才到（感光元件的首次讀出），所以速率由第 1 幀起計算。

**6. 即時模式**會一直執行直至你停止它，緩衝區滿了便覆寫最舊的幀。
顯示時用 `getLastImage()`；收集數據時用有限長度的序列。

```python
--8<-- "examples/python/02_sequence.py:live"
```

## 用真實相機 {#on-the-real-camera}

```powershell
pixi run example py-02 --mm "C:\Program Files\Micro-Manager-2.0"
```

預期 2048 行時約 10 fps，全幅時約 3.2 fps；在 USB3 上、`USBTraffic` 為 100 時
丟幀為 0。全幅時出現丟幀，通常表示另一個程式正在使用 USB 匯流排，或 Linux 的
`usbfs_memory_mb` 低於 200（[在 Linux 安裝](../../user/install-linux.md)）。

下一步：[03 冷卻](03-cooling.md)
