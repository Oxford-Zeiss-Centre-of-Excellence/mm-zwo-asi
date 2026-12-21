# Python 04：暗場校準 {#python-04-dark-calibration}

!!! info "你會學到／需要"
    **你會學到：** 經 pymmcore-plus 串流一疊暗場（dark frame），得出逐像素的
    偏置圖及讀出噪聲（read noise）圖，而無需把整疊影像放在記憶體中；並標記
    熱像素及高噪聲像素。
    **需要：** [03 冷卻](03-cooling.md)（或至少 [00 Hello world](00-hello.md)）；
    numpy。

## 範例 {#the-example}

```python title="examples/python/04_dark_calibration.py (the core of it)"
--8<-- "examples/python/04_dark_calibration.py:setup"

--8<-- "examples/python/04_dark_calibration.py:stack"
```

完整檔案另外加上參數解析及寫出結果：
[`examples/python/04_dark_calibration.py`](https://github.com/Oxford-Zeiss-Centre-of-Excellence/zwo-asi-microscopy/blob/main/examples/python/04_dark_calibration.py)。

## 執行 {#run-it}

```powershell
pixi run example py-04
```

在模擬 SDK（mock SDK）上，範例任務會設定 `ZWO_MOCK_CAP=1`（蓋上鏡頭蓋），所以每一幀
都是暗場，帶有在真實相機上實測的逐像素圖案。
預期輸出（16 幀，512 × 512 ROI）：

```text
16 frames 512x512, gain 0 / offset 20
offset (median) 202.19 ADU, read noise (median) 3.834 ADU
hot 1, noisy 1722, column std 0.058 ADU
wrote conditions.json, hot_pixels.csv, offset.npy, read_var.npy
```

檔案位於 `build/dark-calibration/`。

## 逐步說明 {#step-by-step}

**1. 先設定。** [setup](#the-example) 區塊設定一個足以容納整個序列的
循環緩衝區（circular buffer）（4 GB 可容納 33 幀全幅影像）、RAW16、要校準的
增益（gain）及偏置（offset）、曝光，以及感興趣區域（ROI）。校準結果只適用於
拍攝時的設定：增益、偏置、合併像素（binning）、*Hardware Bin* 及曝光。

**2. 串流，不要疊起來。** `dark_stack` 啟動一個有限長度的序列，每幀一到達便取出。
每一幀直接累計到流動平均值及方差中（Welford 方法，float64）：

```python
--8<-- "examples/python/04_dark_calibration.py:welford"
```

不論幀數多少，記憶體用量都維持在兩幅 float64 圖（全幅約 1 GB）。改為累加 x 及
x² 的話，在 500 ADU 的水平會損失精度；Welford 方法則不會。

**3. 圖。** 平均值就是偏置圖，方差就是讀出噪聲圖：

```python
--8<-- "examples/python/04_dark_calibration.py:maps"
```

**4. 熱像素、高噪聲像素、條紋。** 門檻是相對於中位數而定的，所以在任何增益下
都適用：

```python
--8<-- "examples/python/04_dark_calibration.py:classify"
```

## 用真實相機 {#on-the-real-camera}

蓋上鏡頭蓋，然後執行：

```powershell
pixi run example py-04 --mm "C:\Program Files\Micro-Manager-2.0" -- --frames 32 --roi 0 0 0 0 --out darks/gain0
```

`--roi 0 0 0 0` 表示全幅（以 3 fps 拍 32 幀約 90 秒，另加計算時間）。先檢查
偏置中位數：蓋上鏡頭蓋時，偏置每一級約為 10 ADU（偏置 20 時為 202.7 ADU）。
遠高於此表示有光漏入。ASI6200MM Pro 的結果，以及仍需平場（flat）的部分：
[相機校準](../../user/calibration.md)。

加上 `--save-stack` 可把原始的 (N, Y, X) 影像疊保存為 `stack.npy`，供日後作完整擬合。

下一步：[Python API 參考](api.md)
