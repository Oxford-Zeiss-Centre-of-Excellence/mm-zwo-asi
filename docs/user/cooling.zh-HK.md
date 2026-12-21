# 冷卻 {#cooling}

!!! summary "重點一覽"
    - 冷卻器最多可維持在約**低於環境溫度 27 °C**（100 % 功率）。建議目標設為**環境溫度 − 20 °C**（約 75 % 功率），並讓功率保持在 90 % 以下以確保溫控穩定。
    - **關閉相機會同時關掉冷卻器。** 如需保持感光元件（sensor）低溫，請讓 Micro-Manager（或你的程式）保持開啟。
    - 為避免感光元件承受溫度劇變，關閉相機時轉接器會先以每級 5 °C 逐步回溫，最長為 *Cooler warm-up on close (s)*（預設 180 s），然後才關閉冷卻器。
    - 冷卻功能必須接上外置 **12 V 電源**。

## 建議操作流程 {#recommended-workflow}

1. 接上 ZWO 指定的 **12 V / 3 A 電源**（僅供冷卻器及風扇使用；只接 USB 相機仍可拍攝，但無法冷卻）。
2. 開啟 `Cooler Switch`，把 `Target Temperature` 設為**環境溫度 − 20 °C**。
3. 等待 **10–15 分鐘**，直到 `CCDTemperature` 穩定，且 `Cooler Power Percentage` 保持在 **90 % 以下**。
4. 在該穩定溫度下拍攝暗場影像。
5. 實驗期間請保持 Micro-Manager 開啟；結束關閉時轉接器會自動逐步回溫（僅在你想立即關機時才把 `Cooler warm-up on close (s)` 設為 `0`）。

若冷卻溫度遠低於露點，請開啟 `Anti-dew Switch` 加熱感光元件窗口，避免表面凝結水氣。

## 實測表現（ASI6200MM Pro，2026-12-18） {#measured-performance-asi6200mm-pro-2026-12-18}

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

下一步：[相機校準](calibration.md)
