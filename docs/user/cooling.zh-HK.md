# 冷卻 {#cooling}

!!! summary "請先閱讀"
    - 冷卻器最多只能維持在約**低於環境溫度 27 °C**（100 % 功率）。
      目標宜設為**環境溫度 − 20 °C**（約 75 % 功率），並把功率保持在
      90 % 以下，讓它有空間調節。
    - **關閉相機會關掉冷卻器。** 需要感光元件（sensor）保持低溫時，請讓 Micro-Manager（或
      你的程式）保持開啟。
    - 關閉時，轉接器會先以每級 5 °C 提高目標溫度，最長
      *Cooler warm-up on close (s)*（預設 180 s），然後才關掉冷卻器。
    - 冷卻器需要接上 **12 V 電源**。

## 實測（ASI6200MM Pro，2026-12-18） {#measured-asi6200mm-pro-2026-12-18}

| 測試 | 結果 |
|---|---|
| 由 28.5 °C 開始，目標 −10 °C | 約 10 分鐘後達 1.6 °C；功率 100 %；回升至 2.1 °C — 無法達到 −10 °C |
| 官方轉接器，目標 5 °C | 300 s 內由 41.2 → 8.1 °C，功率 85 % |
| 在冷卻器開啟時關閉相機 | 冷卻器自行關掉，感光元件升溫至 40.7 °C |
| 由 5 → 20 °C 回溫，每 60 s 升 5 °C | 冷卻器關掉時感光元件為 11.6 °C |

![三幅圖。左：目標 5 °C，感光元件溫度在 300 秒內由約 42 °C 降至 8.1 °C，本轉接器與官方轉接器兩條曲線重疊。中：冷卻器功率升至 89 % 及 85 %。右：分段回溫期間，感光元件溫度在 180 秒內由 7.0 °C 升至 11.6 °C，跟隨目標溫度](../assets/img/plots/cooling.png)

*ASI6200MM Pro 實測，2026-12-18，蓋上鏡頭蓋，接上 12 V 電源
（[數據](https://github.com/Oxford-Zeiss-Centre-of-Excellence/zwo-asi-microscopy/blob/main/tests/fixtures/asi6200mm/cooling_curve.json)，來自兩份
[硬件測試報告](../dev/hw-sessions/index.md)）。*

## 實際操作 {#practice}

1. 開啟 `Cooler Switch`，把 `Target Temperature` 設為環境溫度 − 20 °C。
2. 等待 `CCDTemperature` 穩定（10–15 分鐘），且
   `Cooler Power Percentage` 低於 90 %。
3. 在該溫度下拍攝暗場（dark frame）。
4. 保持 Micro-Manager 開啟。關閉時轉接器會讓感光元件
   緩慢回溫；把 `Cooler warm-up on close (s)` 設為 0 可略過此步。

ZWO 指定的 12 V / 3 A 電源只供冷卻器及風扇使用；相機
沒有它也能運作（USB 供電），但無法冷卻。

`Anti-dew Switch` 會加熱感光元件窗口，在冷卻至遠低於露點時
防止凝結。

下一步：[相機校準](calibration.md)
