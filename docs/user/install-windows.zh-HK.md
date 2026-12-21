# 在 Windows 安裝 {#install-on-windows}

!!! summary "安裝步驟一覽"
    1. 安裝 ZWO 的 **ASI Cameras driver**（每部電腦只需安裝一次）。
    2. 確認已安裝 **Micro-Manager 2.0**（裝置介面 75）。
    3. 下載發佈壓縮檔，把 `mmgr_dal_ZWOASI.dll` 及 `ASICamera2.dll` 複製到 Micro-Manager 資料夾。
    4. 在 Micro-Manager 中加入 **ZWOASI → ZWOASI-Camera**。

一般顯微鏡用戶**不需要**安裝 `pixi`、Git 或 C++ 編譯器，直接跟隨下方的預設分頁操作即可。

## 1. 安裝 ZWO 相機驅動程式 {#1-install-the-zwo-camera-driver}

=== "直接下載安裝（推薦）"

    1. 開啟 ZWO 官方驅動頁面：<https://www.zwoastro.com/software/camera-driver/>。
    2. 下載並安裝 **「ASI Cameras driver」**。
    3. 按提示確認 Windows 的 UAC 及驅動程式信任視窗。

=== "使用 pixi 自動驗證安裝"

    如果你已使用 [pixi](https://pixi.sh) 下載本專案，可在資料夾內執行：

    ```powershell
    pixi run install-driver
    ```

    這條指令會下載固定版本的驅動程式，核對雜湊值及數碼簽署後啟動安裝程式。如只想檢查驅動程式狀態：

    ```powershell
    pixi run install-driver-check
    ```

    驅動程式正常時會顯示類似以下內容：

    ```
    ZWO devices before:
      OK       ZWO ASI6200MM Pro Camera  [USB\VID_03C3&PID_620B\...]
    ```

    如果 ZWO 已更新網站上的安裝檔，導致雜湊值不再相符，請先自行從 <https://www.zwoastro.com/software/camera-driver/> 下載，再執行（仍會檢查數碼簽署）：

    ```powershell
    pixi run python tools/install_driver.py windows --from C:\path\to\ZWO_ASI_Cameras_driver_Setup_Vx.y.exe
    ```

??? note "驅動程式驗證資訊（雜湊值與簽署）"
    | 固定版本的驅動程式 | |
    |---|---|
    | 版本 | 3.29.0.0 |
    | 檔案 | `ZWO_ASI_Cameras_driver_Setup_V3.29.0.0.exe` |
    | SHA256 | `3b6086a1b0e89fe5f4b5b5b947f2a35fb093b44e577e8b93d3f53f3deff4f72e` |
    | 簽署者 | SUZHOU ZWO CO., LTD. |
    | 證書指紋 | `E92FD41FE9C169039F386E5D95483C0E0AEAE8AC` |
    | 來源 | <https://www.zwoastro.com/software/camera-driver/> |

## 2. 安裝或尋找 Micro-Manager {#2-install-or-locate-micro-manager}

- **使用 Micro-Manager 桌面程式**：從 <https://micro-manager.org> 下載裝置介面（device interface）**75** 的 2.0 nightly 版本。
- **只使用 Python（`pymmcore-plus`）**：

  ```powershell
  pixi run -e hw mmcore install     # latest compatible build, into pymmcore-plus' folder
  pixi run -e hw mmcore find        # prints that folder
  ```

## 3. 安裝 ZWOASI 轉接器 {#3-install-the-zwoasi-adapter}

=== "發佈壓縮檔（推薦）"

    1. 從[發佈頁面][releases page]下載 [`zwo-asi-microscopy-<version>-di75-win-64.zip`][releases page]。
    2. 確認 **di75** 與你的 Micro-Manager 相符：開啟 *Help → About* 可查看裝置介面版本（`pymmcore 12.5.1.75` 即介面 75）。
    3. **先關閉 Micro-Manager。** 解壓後，把 `mmgr_dal_ZWOASI.dll` 及 `ASICamera2.dll` 一起複製到 Micro-Manager 資料夾（即包含 `ImageJ.exe` 的資料夾）。如原本已有 `ASICamera2.dll`，請直接覆蓋，只保留一份（本壓縮檔內含 SDK 1.42）。

    官方 ZWO 轉接器（`mmgr_dal_ZWO.dll`，裝置 `MM_ASICam`）可以保留並存，兩者名稱不會衝突，但請勿同時從兩者開啟相機。

=== "從原始碼編譯（開發者）"

    需要 [pixi](https://pixi.sh)、Git 及 Visual Studio 2022 Build Tools。

    --8<-- "docs/user/_pixi.zh-HK.md:intro"

    --8<-- "docs/user/_pixi.zh-HK.md:windows"

    --8<-- "docs/user/_pixi.zh-HK.md:common"

    ```powershell
    pixi run build-release                       # fetch-sdk + cmake --workflow --preset release-win
    pixi run -e hw install-adapter --mm "C:\Program Files\Micro-Manager-2.0"
    ```

    `build-release` 會下載固定版本的 ZWO SDK（核對雜湊值）、編譯、執行測試，並把安裝檔案與發佈壓縮檔輸出至 build 資料夾。`install-adapter` 會把轉接器複製到 Micro-Manager。詳情：[各作業系統的編譯](../dev/building.md)。

## 4. 確認安裝成功 {#4-verify-the-installation}

- **Micro-Manager GUI**：開啟 *Devices → Hardware Configuration Wizard*，確認清單中有 **ZWOASI**。
- **Python（可選檢查，無需連接相機）**：

  ```powershell
  pixi run -e test python -c "import sys; from pymmcore_plus import CMMCorePlus; print(CMMCorePlus(mm_path=sys.argv[1]).getAvailableDevices('ZWOASI'))" "C:\Program Files\Micro-Manager-2.0"
  ```

  畫面應印出 `('ZWOASI-Camera',)`。

## 5. 首次測試 {#5-first-test}

如已下載本專案，可執行快速入門腳本測試（或直接跟隨下方的 GUI 教學）：

```powershell
pixi run -e test python examples/quickstart.py "C:\Program Files\Micro-Manager-2.0"
```

下一步：[Micro-Manager GUI](micro-manager.md) 或 [pymmcore-plus](pymmcore-plus.md)
