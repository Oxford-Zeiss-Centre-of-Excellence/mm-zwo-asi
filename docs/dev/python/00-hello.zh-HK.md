# Python 00：Hello world {#python-00-hello-world}

!!! info "你會學到／需要"
    **你會學到：** 把 ZWOASI 轉接器載入 pymmcore-plus，單幀拍攝（snap）一幀，並印出其形狀及平均值。
    **需要：** 已完成[由此開始](../index.md)：`pixi run ci` 已把模擬轉接器編譯到 `build/<os>-mock/adapter`。

## 範例 {#the-example}

```python title="examples/python/00_hello.py"
--8<-- "examples/python/00_hello.py:example"
```

## 執行 {#run-it}

```powershell
pixi run example py-00
```

在模擬 SDK（mock SDK）上的預期輸出：

```text
ZWO ASI6200MM Pro
image: (6388, 9576) uint16 mean 27462.0
```

模擬 SDK 會報稱自己是 ASI6200MM Pro，並傳回測試圖案，所以平均值是圖案的平均值，
而不是真實影像的。pymmcore-plus 亦可能記錄
*Could not find a compatible Micro-Manager installation*：在這裏並無影響，
因為已提供 `mm_path`。

## 逐步說明 {#step-by-step}

1. **`CMMCorePlus(mm_path=mm_dir)`** 建立一個 Micro-Manager 核心，它會在
   `mm_dir` 中尋找轉接器。`pixi run example` 傳入的是模擬編譯的資料夾；
   在真實裝置上則是你的 Micro-Manager 資料夾，其中有
   `mmgr_dal_ZWOASI.dll`（Windows）或 `libmmgr_dal_ZWOASI.so.0` / `.dylib`，
   旁邊是 ZWO 的 `ASICamera2` 程式庫。
2. **`loadDevice("Camera", "ZWOASI", "ZWOASI-Camera")`**：標籤、模組、
   裝置。標籤由你決定；其餘兩個是固定的。
3. **`initializeDevice`** 開啟 SDK 找到的第一部相機，並明確設定每一個
   模式（[規則 10](../camera-rules.md#rule-10-set-everything-on-open)）：
   在 ASI6200 上為 RAW16、合併像素（binning）1、全幅、增益（gain）0、偏置（offset）20。
4. **`setCameraDevice`** 把它設為 `snap` 所用的相機。
5. **`core.snap()`** 曝光一次並傳回一個 numpy 陣列，形狀為 (height, width)，
   RAW16 時為 `uint16`。
6. **`unloadAllDevices()`** 關閉相機。務必關閉：如冷卻器開着，
   轉接器會先讓感光元件（sensor）回溫（[03 冷卻](03-cooling.md)）。

## 用真實相機 {#on-the-real-camera}

```powershell
pixi run example py-00 --mm "C:\Program Files\Micro-Manager-2.0"
```

轉接器必須先放在該資料夾中（[在 Windows 安裝](../../user/install-windows.md)）。
蓋上鏡頭蓋時，平均值應接近 203 ADU（偏置 20）；單幀拍攝約需 0.8 秒。

下一步：[01 設定](01-settings.md)
