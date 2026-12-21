# 預設方案（ASI6200MM Pro） {#presets-asi6200mm-pro}

!!! summary "建議設定"
    | 用途 | Gain | Offset |
    |---|---|---|
    | 最高動態範圍 | 0 | **20** |
    | 低讀出噪聲（HCG） | 100 | 50 |

    **甚麼是 Offset（偏置）？** 它是加在整張影像上的一個小底值，讓背景雜訊保持在 0 以上。
    如果 Offset 太低，極暗的像素會被**截斷（clip）**成純黑（0），永久失去微弱訊號的細節。

    ZWO 官方建議的數值會造成截斷：HighestDR（gain 0 / offset 10）每幀會截斷幾個像素，
    LowestRN（gain 300 / offset 50）每幀更會截斷約 22 000 個像素。請改用上表兩組建議值。
    目前未提供「unity gain」預設方案，因為 e⁻/ADU 仍待以平場影像實測（見[相機校準](calibration.md)）。

## 偏置值如何選定 {#how-the-offsets-were-chosen}

暗場（dark frame），gain 0，合併 1，10 ms，RAW16，蓋上鏡頭蓋，每組 3 幀
（2026-12-18）：

| Offset | 平均值（ADU） | 最小值（ADU） | 每幀為 0 的像素 |
|---|---|---|---|
| 10 | 102.7 | 0 | 7–10，位置隨機 |
| 15 | 152.7 | 53 | 0 |
| **20** | **202.7** | **94** | **0** |
| 30 | 302.7 | 179 | 0 |

偏置（offset）每改一級，水平約變化 10 ADU。在 offset 10 時，隨機的低值
尾部（每幀約 16 000 個像素低於 60 ADU）會觸及 0。Offset 20 則留有
94 ADU 的餘量。

在 gain 100 / offset 50 時，暗場的平均值為 503、最小值 320、標準
差 6.0 ADU（全幅）：沒有截斷。

## 暗場的樣子 {#what-the-darks-look-like}

ASI6200MM Pro 的真實暗場，2026-12-18：合併像素 1，RAW16，10 ms，
蓋上鏡頭蓋，冷卻器關閉，感光元件 35.5 °C。每個預設方案一幀；0/10 一行
是 ZWO 的 HighestDR 偏置，用來展示截斷的樣子。

![四個預設方案的暗場。上排：全幅（8 × 8 區塊平均），四幅共用同一灰階，可見偏置的級差：增益 0 偏置 20 約 203 ADU，增益 100 偏置 50 約 503，增益 300 偏置 50 約 510，全幅有 22 552 個為 0 的像素以紅色標示，增益 0 偏置 10 約 103，有一個為 0 的像素。下排：中央 256 × 256、1:1，各自調整對比；只有增益 300 的裁切範圍內有為 0 的像素（24 個）](../assets/img/plots/dark_frames.png)

*真實暗場，ASI6200MM Pro，2026-12-18（[數據](https://github.com/Oxford-Zeiss-Centre-of-Excellence/zwo-asi-microscopy/tree/main/tests/fixtures/asi6200mm/darks)）。
上排：全幅，8 × 8 區塊平均，四幅共用同一線性灰階。
下排：中央 256 × 256、1:1，各按第 1 至 99.9 百分位拉伸。紅色：值為 0 的像素。*

![四幅暗場的直方圖，對數刻度，0 ADU 處有紅線：增益 0 及增益 100 的直方圖遠在 0 之上結束；增益 300 的直方圖很寬，觸及 0，有 22 552 個像素；偏置 10 的直方圖剛好觸及 0，有一個像素](../assets/img/plots/dark_hist.png)

*同一批暗場的全幅直方圖，每格 1 ADU，x 軸範圍相同；紅線為 0 ADU。*

| 預設方案 | 增益 / 偏置 | 平均值 ± 標準差（ADU） | 最小值（ADU） | 為 0 的像素 |
|---|---|---|---|---|
| 最高動態範圍 | 0 / 20 | 202.7 ± 4.7 | 97 | 0 |
| 高轉換增益（HCG） | 100 / 50 | 502.9 ± 6.0 | 356 | 0 |
| ZWO LowestRN | 300 / 50 | 509.6 ± 50.9 | 0 | 22 552 |
| ZWO HighestDR 偏置 | 0 / 10 | 102.7 ± 4.7 | 0 | 1 |

在 0/10 時，未冷卻的感光元件這次只截斷了一個像素（上面冷卻後的測試為每幀
7–10 個）：低值尾部隨機觸及 0，這已足以說明應使用偏置 20。

增益 100 / 偏置 50 的 10 秒暗場可見熱像素（1 768 個高於 1000 ADU，37 個
飽和），但沒有放大器輝光（amp glow）：四角平均值與中央相差不足 1 ADU。

![10 秒暗場（增益 100、偏置 50）的中央 256 × 256 裁切：均勻噪聲，散佈單個明亮熱像素，沒有輝光](../assets/img/plots/dark_long.png){ width="400" }

*真實 10 秒暗場，ASI6200MM Pro，2026-12-18，蓋上鏡頭蓋，冷卻器關閉，35.3 °C；
中央 256 × 256、1:1，按第 1 至 99.9 百分位拉伸。*

逐像素的偏置圖及讀出噪聲圖（由一疊暗場計算），見
[相機校準](calibration.md)。

## 為何不用 ZWO 的 LowestRN（gain 300 / offset 50） {#why-not-zwos-lowestrn-gain-300-offset-50}

在 gain 300 時暗場噪聲大得多，而 offset 50 太低。全幅
暗場，10 ms，蓋上鏡頭蓋：

| gain 300 時的 Offset | 每幀為 0 的像素（約） |
|---|---|
| 50（ZWO 的值） | 22 000 |
| 60 | 9 700 |
| 70 | 4 000 |
| 80 | 1 560 |
| 100 | 200（標準差 51 ADU） |

Gain 100 是高轉換增益（HCG）的切換點，因此已可取得大部分
讀出噪聲（read noise）的改善，而沒有截斷問題。

SDK 報告 ElecPerADU = 0.078 e⁻/ADU，但沒有說明對應哪個增益。用它換算實測的
讀出噪聲，在 gain 0 只得 0.3 e⁻，遠低於 ZWO 公佈的數字，因此在用平場實測
e⁻/ADU 之前，請視之為未經驗證。

實測數值：[數據](https://github.com/Oxford-Zeiss-Centre-of-Excellence/zwo-asi-microscopy/blob/main/tests/fixtures/asi6200mm/presets.json)。

## 使用預設方案 {#using-a-preset}

```python
core.setProperty("Camera", "Gain", 0)
core.setProperty("Camera", "Offset", 20)
```

或使用 Micro-Manager 的設定組（configuration group）。拍攝校準用暗場時，
請用與數據**相同的 gain、offset、合併像素及 Hardware Bin 設定**：
硬件合併像素會改變暗場水平（見[相機要點](camera-facts.md)）。

下一步：[冷卻](cooling.md)
