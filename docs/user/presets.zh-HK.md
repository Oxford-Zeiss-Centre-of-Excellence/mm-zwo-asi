# 預設方案（ASI6200MM Pro） {#presets-asi6200mm-pro}

!!! summary "請先閱讀"
    | 用途 | Gain | Offset |
    |---|---|---|
    | 最高動態範圍 | 0 | **20** |
    | 低讀出噪聲（HCG） | 100 | 50 |

    ZWO 自己的建議值會把暗像素**截斷（clip）**為 0：HighestDR（gain 0 /
    offset 10）每幀幾個，LowestRN（gain 300 / offset 50）每幀約
    22 000 個。請改用上面兩行。沒有「unity gain」預設方案（preset）：即使在 gain 0，
    相機也低於 1 e⁻/ADU。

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

gain 0 時 ElecPerADU 為 0.078 e⁻/ADU（由 SDK 報告），所以沒有任何增益
設定能達到 1 e⁻/ADU。

實測數值存於 `tests/fixtures/asi6200mm/presets.json`。

## 使用預設方案 {#using-a-preset}

```python
core.setProperty("Camera", "Gain", 0)
core.setProperty("Camera", "Offset", 20)
```

或使用 Micro-Manager 的設定組（configuration group）。拍攝校正用暗場時，
請用與數據**相同的 gain、offset、合併像素及 Hardware Bin 設定**：
硬件合併像素會改變暗場水平（見[相機要點](camera-facts.md)）。
