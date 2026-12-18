# Python 01：設定 {#python-01-settings}

!!! info "你會學到／需要"
    **你會學到：** 曝光、增益／偏置預設方案（preset）、先設合併像素（binning）再設感興趣區域（ROI）、讀回相機實際套用的 ROI，以及硬件合併像素。
    **需要：** [00 Hello world](00-hello.md)。

## 範例 {#the-example}

```python title="examples/python/01_settings.py"
--8<-- "examples/python/01_settings.py:example"
```

## 執行 {#run-it}

```powershell
pixi run example py-01
```

在模擬 SDK（mock SDK）上的預期輸出：

```text
exposure: 20.0 ms
after opening: gain 0 offset 20
HCG preset:    gain 100 offset 50
bin 2 full frame: [0, 0, 4784, 3194]
ROI requested:    (1001, 501, 2003, 1001)
ROI applied:      [1002, 502, 2000, 1000]
image: (1000, 2000)
hardware bin 3: [0, 0, 3176, 2128]
```

## 逐步說明 {#step-by-step}

**曝光**以毫秒為單位，解像度為微秒：

```python
--8<-- "examples/python/01_settings.py:exposure"
```

**增益與偏置成對設定。** 相機開啟時處於*最高動態範圍*預設方案，即增益（gain）0 /
偏置（offset）20。增益 100 / 偏置 50 是高轉換增益（HCG）預設方案，用於低讀出噪聲（read noise）。
兩者要一起改：增益提高而偏置不變，可能會把暗像素截斷（clip）為 0
（[預設方案](../../user/presets.md)）。

```python
--8<-- "examples/python/01_settings.py:preset"
```

**先設合併像素，再設 ROI。** 設定 `Binning` 會把 ROI 重設為新合併像素下的全幅，
所以 ROI 要在之後設定。ROI 以合併後的像素為單位。相機要求寬度為 8 的倍數、
高度為 2 的倍數，且起點為偶數，所以轉接器會把要求向內移到最接近的合法 ROI。
**務必用 `getROI()` 讀回**；影像的大小是實際套用的大小，而不是要求的大小
（[規則 1](../camera-rules.md#rule-1-binning-first-align-read-back)）。

```python
--8<-- "examples/python/01_settings.py:roi"
```

**硬件合併像素**在感光元件（sensor）上合併像素，比預設的軟件合併像素快數倍
（合併 2 時為 13 fps，而不是 3.2；見
[相機要點](../../user/camera-facts.md#speed)），代價是噪聲較多及暗場水平不同。
在 ASI6200 上，硬件合併 3 時的全寬會出現一條光帶，所以轉接器把寬度限制為 3176
（[規則 9](../camera-rules.md#rule-9-hardware-bin-quirks)）。

```python
--8<-- "examples/python/01_settings.py:hwbin"
```

拍攝暗場（dark frame）時，增益、偏置、合併像素及 *Hardware Bin* 要與你的數據相同。

## 用真實相機 {#on-the-real-camera}

```powershell
pixi run example py-01 --mm "C:\Program Files\Micro-Manager-2.0"
```

輸出相同；屬性值從相機讀出。每個屬性、其可用值及預設值：
[Python API 參考](api.md#properties)。

下一步：[02 序列擷取](02-sequence.md)
