# 在 Windows 安裝 {#install-on-windows}

!!! summary "請先閱讀"
    1. 安裝 pixi 並取得本儲存庫（repository）。
    2. 安裝 ZWO 的相機驅動程式（每部電腦一次）：`pixi run install-driver`。
    3. 把轉接器及 `ASICamera2.dll` 複製到你的 Micro-Manager 資料夾。
    4. 載入 **ZWOASI → ZWOASI-Camera**。

## 1. Pixi 及儲存庫 {#1-pixi-and-the-repository}

--8<-- "docs/user/_pixi.zh-HK.md:intro"

--8<-- "docs/user/_pixi.zh-HK.md:windows"

--8<-- "docs/user/_pixi.zh-HK.md:common"

## 2. 驅動程式 {#2-driver}

在儲存庫資料夾中：

```
pixi run install-driver
```

`pixi run install-driver` 會下載下表的驅動程式，核對其雜湊值及
數碼簽署，然後啟動安裝程式；你需要逐一確認 UAC 及
驅動程式信任提示。

| 固定版本的驅動程式 | |
|---|---|
| 版本 | 3.29.0.0 |
| 檔案 | `ZWO_ASI_Cameras_driver_Setup_V3.29.0.0.exe` |
| SHA256 | `3b6086a1b0e89fe5f4b5b5b947f2a35fb093b44e577e8b93d3f53f3deff4f72e` |
| 簽署者 | SUZHOU ZWO CO., LTD. |
| 證書指紋 | `E92FD41FE9C169039F386E5D95483C0E0AEAE8AC` |
| 來源 | <https://www.zwoastro.com/software/camera-driver/> |

`pixi run install-driver-check` 只會報告狀態，例如：

```
ZWO devices before:
  OK       ZWO ASI6200MM Pro Camera  [USB\VID_03C3&PID_620B\...]
```

如果 ZWO 已把下載檔換成較新的驅動程式，雜湊值便不再相符，
工具會拒絕安裝。這時請自行從
<https://www.zwoastro.com/software/camera-driver/> 下載驅動程式，然後執行：

```
pixi run python tools/install_driver.py windows --from C:\path\to\ZWO_ASI_Cameras_driver_Setup_Vx.y.exe
```

數碼簽署仍會被核對。

不使用 pixi 的話，請從 ZWO 網站安裝「ASI Cameras driver」。

## 3. Micro-Manager {#3-micro-manager}

可以用 <https://micro-manager.org> 的 Micro-Manager 應用程式
（裝置介面（device interface）75 的 2.0 nightly 版本），或者只用 Python 的話：

```powershell
pixi run -e hw mmcore install     # latest compatible build, into pymmcore-plus' folder
pixi run -e hw mmcore find        # prints that folder
```

## 4. 轉接器 {#4-adapter}

使用發佈壓縮檔時，pixi 只用於 `install-driver`（第 2 步）及
下面的檢查。從原始碼編譯則需要 Visual Studio 2022 Build Tools。

=== "發佈壓縮檔"

    1. 從[發佈頁面][releases page]下載 [`mm-zwo-asi-<version>-di75-win-64.zip`][releases page]。
    2. 確認 **di75** 與你的 Micro-Manager 相符：*Help → About* 會顯示
       裝置介面版本；pymmcore 12.5.1.75 即介面 75。
    3. 關閉 Micro-Manager。解壓後，把 `mmgr_dal_ZWOASI.dll` **及**
       `ASICamera2.dll` 複製到 Micro-Manager 資料夾（有
       `ImageJ.exe` 的那個）。Micro-Manager 本身的 `ASICamera2.dll` 可能已經
       在內；我們的是同一 SDK 版本（1.42）。只保留一個。


=== "從原始碼編譯"

    ```
    pixi run build-release                       # fetch-sdk + cmake --workflow --preset release-win
    pixi run -e hw install-adapter --mm "C:\Program Files\Micro-Manager-2.0"
    ```

    `build-release` 會下載固定版本的 ZWO SDK（核對雜湊值）、編譯、執行
    測試，並寫出 `build/win-release/adapter/`（要安裝的檔案）
    及 `build/win-release/dist/*.zip`。`install-adapter`
    會把轉接器資料夾複製到 Micro-Manager。詳情：
    [各作業系統的編譯](../dev/building.md)。

檢查 Micro-Manager 能否看到它（不需要相機）：

```
pixi run -e test python -c "import sys; from pymmcore_plus import CMMCorePlus; print(CMMCorePlus(mm_path=sys.argv[1]).getAvailableDevices('ZWOASI'))" "C:\Program Files\Micro-Manager-2.0"
```

它會印出 `('ZWOASI-Camera',)`。在 Micro-Manager GUI 中，Hardware
Configuration Wizard 會列出 **ZWOASI**。

官方 ZWO 轉接器（`mmgr_dal_ZWO.dll`，裝置 `MM_ASICam`）可以繼續
安裝：兩者名稱不會衝突。但不要同時從兩者開啟相機。

## 5. 首次測試 {#5-first-test}

```powershell
pixi run -e test python examples/quickstart.py "C:\Program Files\Micro-Manager-2.0"
```

然後閱讀 [Micro-Manager GUI](micro-manager.md) 或 [pymmcore-plus](pymmcore-plus.md)。
