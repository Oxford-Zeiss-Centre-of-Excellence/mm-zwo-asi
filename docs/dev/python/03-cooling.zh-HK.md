# Python 03：冷卻 {#python-03-cooling}

!!! info "你會學到／需要"
    **你會學到：** 開啟冷卻器、等待達到目標溫度，以及在關閉時按回溫斜坡回溫。
    **需要：** [02 序列擷取](02-sequence.md)；用真實相機時須接上 12 V 電源。

## 範例 {#the-example}

```python title="examples/python/03_cooling.py"
--8<-- "examples/python/03_cooling.py:example"
```

## 執行 {#run-it}

```powershell
pixi run example py-03
```

在模擬 SDK（mock SDK）上，範例任務使用 20 倍速的時鐘，並傳入 `--warm-up 10`。
預期輸出：

```text
start: 28.5 C
   16 s: 9.0 C, cooler 72 %
   32 s: 5.7 C, cooler 85 %
reached 5.5 C (target 5.0) after 34 s
closed after a 10 s warm-up
```

## 逐步說明 {#step-by-step}

**1. 先設目標溫度，再開啟。** `Target Temperature` 是以 °C 為單位的設定點；
`Cooler Switch` 開啟溫度調節。

**2. 等待。** 輪詢 `CCDTemperature` 及 `Cooler Power Percentage`。冷卻器在
100 % 功率時可降至比環境溫度低約 27 °C；需要超過約 90 % 功率的目標溫度
無法穩定維持。目標宜設為環境溫度 − 20 °C。

```python
--8<-- "examples/python/03_cooling.py:cool"
```

**3. 關閉時回溫。** 相機關閉時，SDK 會關掉冷卻器，冷的感光元件隨即急速回溫
（實測：1.6 °C → 40.7 °C）。所以關閉時，轉接器會先分步提高目標溫度，
最長 `Cooler warm-up on close (s)` 秒（預設 180），然後才關掉冷卻器
（[相機規則](../camera-rules.md#cooler-on-close)）。
完成後 `unloadAllDevices()` 才會返回。

```python
--8<-- "examples/python/03_cooling.py:close"
```

關閉會關掉冷卻器：需要感光元件保持低溫多久，便讓核心開着多久。

## 用真實相機 {#on-the-real-camera}

```powershell
pixi run example py-03 --mm "C:\Program Files\Micro-Manager-2.0"
```

預設目標溫度為 5 °C，回溫 180 秒。在 ASI6200MM Pro 上實測：300 秒內由
41.9 °C 降至 8.1 °C，功率 89 %（[冷卻](../../user/cooling.md)），所以要達到
5 °C 請加上 `--timeout 900`。低於露點時，亦請把 `Anti-dew Switch` 設為 `on`。

下一步：[04 暗場校準](04-dark-calibration.md)
