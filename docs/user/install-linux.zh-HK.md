# 在 Linux（x64）安裝 {#install-on-linux-x64}

!!! summary "安裝步驟一覽"
    1. 不需要安裝內核驅動程式：只需設定 ZWO 的 **udev 規則**（免 root 權限開啟相機），並把 `usbfs_memory_mb` 提高到 **200**。
    2. 下載發佈壓縮檔，把 `libmmgr_dal_ZWOASI.so.0`、`libASICamera2.so.1.42` 及 `libASICamera2.so` 連結複製到 Micro-Manager 資料夾。
    3. 在 Micro-Manager 中載入 **ZWOASI → ZWOASI-Camera**。

    支援系統：x64，glibc ≥ 2.17 及 GCC ≥ 11 的 libstdc++（Ubuntu 22.04+、Debian 12+）。
    Raspberry Pi / aarch64 [留待日後支援](../dev/roadmap.md)。

## 1. 設定 USB 權限（udev 規則）與緩衝區 {#1-set-up-usb-permissions-udev-rule-and-buffer-size}

Linux 上**不需要內核驅動程式**——ZWO SDK 透過 **libusb**（`libusb-1.0-0`，大部分桌面系統已內建）與相機通訊。
但系統預設的 USB 緩衝區（`usbfs_memory_mb`）只有 **16 MB**，拍攝 122 MB 的 ASI6200 全幅影像會逾時或丟幀，必須調高至 200。

=== "使用發佈壓縮檔（推薦）"

    先下載發佈壓縮檔（見第 2 步），再使用 `linux` 資料夾內的 `asi.rules` 執行以下指令：

    ```bash
    sudo install -D -m 0644 asi.rules /etc/udev/rules.d/99-zwo-asi.rules
    sudo udevadm control --reload-rules
    sudo udevadm trigger --subsystem-match=usb --attr-match=idVendor=03c3
    sudo sh -c 'echo 200 > /sys/module/usbcore/parameters/usbfs_memory_mb'
    ```

=== "使用 pixi"

    ```bash
    pixi run install-driver            # shows the sudo commands and asks first
    pixi run install-driver-check      # report only
    python3 tools/install_driver.py linux --print-only   # just print the commands
    ```

每次接上 ZWO 相機時，這條 udev 規則都會自動把 `usbfs_memory_mb` 設為 200；你也可以改為在內核啟動參數中加入 `usbcore.usbfs_memory_mb=200`。

檢查設定是否生效：

```bash
cat /sys/module/usbcore/parameters/usbfs_memory_mb   # should print 200
lsusb -d 03c3:                                       # should list your camera
```

轉接器亦會把 `usbfs_memory_mb` 顯示為唯讀屬性，如低於 200 會在日誌中發出警告。

## 2. 安裝 ZWOASI 轉接器 {#2-install-the-zwoasi-adapter}

`mmcore install` 只會下載 Windows 及 macOS 版本；在 Linux 上，Micro-Manager 需從原始碼編譯（見 <https://micro-manager.org>），把轉接器放入 Micro-Manager / MMCore 載入裝置轉接器的資料夾即可。

=== "發佈壓縮檔（推薦）"

    1. 從[發佈頁面][releases page]下載 [`zwo-asi-microscopy-<version>-di75-linux-64.zip`][releases page]。
    2. 解壓後，把 `libmmgr_dal_ZWOASI.so.0`、`libASICamera2.so.1.42` 及 `libASICamera2.so` 連結複製到 Micro-Manager 的轉接器資料夾。轉接器會在自身旁邊尋找 SDK（`RPATH=$ORIGIN`）。
    3. 如尚未設定 udev 規則，請用壓縮檔內的 `asi.rules` 完成第 1 步。

=== "從原始碼編譯（開發者）"

    --8<-- "docs/user/_pixi.zh-HK.md:intro"

    --8<-- "docs/user/_pixi.zh-HK.md:unix"

    --8<-- "docs/user/_pixi.zh-HK.md:common"

    ```bash
    pixi run build-release                       # fetch-sdk + cmake --workflow --preset release-linux
    pixi run -e hw install-adapter --mm "/path/to/Micro-Manager"
    ```

    `build-release` 會下載固定版本的 ZWO SDK（核對雜湊值）、編譯、執行測試，並把安裝檔案與發佈壓縮檔輸出至 build 資料夾。`install-adapter` 會把轉接器複製到 Micro-Manager。詳情：[各作業系統的編譯](../dev/building.md)。

## 3. 確認安裝成功 {#3-verify-the-installation}

- **Micro-Manager GUI**：開啟 *Devices → Hardware Configuration Wizard*，確認清單中有 **ZWOASI**。
- **Python（可選檢查，無需連接相機）**：

  ```bash
  pixi run -e test python -c "import sys; from pymmcore_plus import CMMCorePlus; print(CMMCorePlus(mm_path=sys.argv[1]).getAvailableDevices('ZWOASI'))" "/path/to/Micro-Manager"
  ```

  畫面應印出 `('ZWOASI-Camera',)`。

## 4. 首次測試 {#4-first-test}

```bash
pixi run -e test python examples/quickstart.py /path/to/Micro-Manager
```

下一步：[pymmcore-plus](pymmcore-plus.md)
