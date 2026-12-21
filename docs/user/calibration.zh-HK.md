# 相機校準 {#calibrate-your-camera}

!!! summary "請這樣做"
    蓋上鏡頭蓋，然後為每組你會用到的增益 / 偏置執行：

    ```powershell
    pixi run example py-04 --mm "C:\Program Files\Micro-Manager-2.0" -- --frames 32 --roi 0 0 0 0 --gain 0 --offset 20 --out darks/gain0
    ```

    你會得到逐像素的**偏置圖**、**讀出噪聲圖**、熱像素及高噪聲像素清單，
    以及拍攝條件。不需要光源。
    逐像素的**增益**還需要平場（flat）（計劃中，見下文）。

## 校準得到甚麼 {#what-a-calibration-gives}

每個像素的讀數為

$$
y = g\,n + o + \varepsilon, \qquad n \sim \operatorname{Poisson}(\text{photoelectrons}), \qquad \varepsilon \sim \mathcal{N}(0,\ \sigma^2)
$$

| 項 | 意思 | 單位 | 來源 |
|---|---|---|---|
| $y$ | 像素值 | ADU | 影像 |
| $g$ | 增益：每個光電子的 ADU | ADU/e⁻ | 平場（光子轉移） |
| $o$ | 偏置：沒有光時的值 | ADU | 暗場 |
| $\sigma^2$ | 讀出噪聲方差 | ADU² | 暗場 |

這就是 EMVA 1288 的光子轉移（photon transfer）模型：暗場給出每個像素的 $o$
及 $\sigma^2$；再拍一系列均勻照明的影像，便可從方差隨平均值增長的斜率得出 $g$。

## 現在就能做的：只用暗場 {#what-you-can-do-now-darks-only}

[暗場校準課](../dev/python/04-dark-calibration.md)經 pymmcore-plus 拍攝一疊暗場，
並逐幀累計，所以全幅的整疊影像永遠不會同時放在記憶體中。
在儲存庫資料夾內執行：

```bash
# Try it on the mock camera first
pixi run example py-04
# Real camera, lens cap on: 32 full-frame darks at gain 0 / offset 20
pixi run example py-04 --mm "C:\Program Files\Micro-Manager-2.0" -- --frames 32 --gain 0 --offset 20 --roi 0 0 0 0 --out darks/gain0
```

它會在 `--out` 資料夾寫出：

| 檔案 | 內容 |
|---|---|
| `offset.npy` | float32 (Y, X)：每個像素的暗場平均值，ADU |
| `read_var.npy` | float32 (Y, X)：每個像素的時間方差，ADU² |
| `hot_pixels.csv` | `y, x, offset_adu, sigma_adu, kind`：*hot*（熱像素）= 偏置比中位數高出超過 10 × 中位讀出噪聲；*noisy*（高噪聲）= σ 超過中位數的 5 倍 |
| `conditions.json` | 相機、增益、偏置、曝光、合併像素、ROI、感光元件溫度、幀數，以及摘要數字（中位數、熱 / 高噪聲像素數目、列條紋統計） |

![增益 0、偏置 20 的三幅圖。左：偏置圖，202.5 至 202.9 ADU，由左至右有輕微漸變。中：讀出噪聲圖，3.9 至 4.7 ADU，均勻。右：逐像素讀出噪聲的直方圖，對數刻度，中位數 3.83 ADU，長尾伸延至 40 ADU](../assets/img/plots/calibration.png)

*真實的 32 幀暗場，ASI6200MM Pro，增益 0 / 偏置 20，合併像素 1，10 ms，
蓋上鏡頭蓋，冷卻器關閉，35.5 °C，2026-12-18（[數據](https://github.com/Oxford-Zeiss-Centre-of-Excellence/zwo-asi-microscopy/blob/main/tests/fixtures/asi6200mm/darks/cal_highest_dr.npz)）。
兩幅圖為逐像素圖的 16 × 16 區塊平均。*

以同一方法量度各預設方案：

| 預設方案 | 增益 / 偏置 | 中位讀出噪聲（ADU） | ≈ e⁻（按 ZWO 公佈數字，非實測） | 熱像素 | 高噪聲像素 | 列平均標準差（ADU） |
|---|---|---|---|---|---|---|
| 最高動態範圍 | 0 / 20 | 3.84 | 3.0 | 39 | 204 891（0.33 %） | 0.07 |
| 高轉換增益（HCG） | 100 / 50 | 4.43 | 1.1 | 74 | 400 824（0.66 %） | 0.08 |
| ZWO LowestRN | 300 / 50 | 34.4 | 0.85 | 142 | 666 430（1.1 %） | 0.39 |

e⁻ 一欄用的是 ZWO 公佈的數字，並非實測：gain 0 時約 0.78 e⁻/ADU
（滿阱 51.4 ke⁻ 分佈於 16 位元），增益以 0.1 dB 為一級，所以
$\text{e}^-/\text{ADU} = 0.78 \times 10^{-\text{gain}/200}$。SDK 的 `ElecPerADU`（0.078）與 gain 200
時的值吻合。依賴這些數字之前，請先用平場實測。

*高噪聲*像素就是直方圖的長尾（隨機電報噪聲等）；用 32 幀時，每個像素的
σ 誤差約 ±13 %，所以 5 倍的門檻遠高於偶然波動。

## 需要平場的部分（計劃中） {#what-needs-flats-planned}

逐像素增益圖及實測的 e⁻/ADU 需要均勻照明的影像：

- 5–10 個光度，由滿刻度的百分之幾到飽和以下；
- 曝光、增益、偏置及合併像素與暗場相同；
- 每個光度 16–32 幀，存成 (N, Y, X) 影像疊。

本儲存庫暫未包括這部分的拍攝。

## 完整擬合 {#the-full-fit}

連同增益在內的完整逐像素擬合，由 Oxford-ZEISS Centre of Excellence 的
pySRX 程式庫中的 `pysrx.camera.calibrate` 完成。pySRX 未公開發佈；
如有需要，可向 [Oxford-ZEISS Centre of Excellence](https://oxford-zeiss-centre-of-excellence.github.io/)
查詢。

呼叫方式（僅供參考）：

```python
maps = calibrate(dark, flats, saturation=65535)
# dark:  (N, Y, X) uint16 影像疊
# flats: (N, Y, X) uint16 影像疊的列表，每個光度一疊
# maps:  offset, read_var, gain（各為 (Y, X)）
```

以這種格式保存的拍攝結果，即 (N, Y, X) uint16 影像疊加上記錄條件的 JSON，
可以直接使用：在範例加上 `--save-stack`，它便會在 `conditions.json` 旁邊
寫出 `stack.npy` (N, Y, X)，逐幀串流到磁碟。全幅合併像素 1 的影像疊每幀
122 MB。

下一步：[相機屬性](properties.md)
