# 在 Linux（x64）安裝 {#install-on-linux-x64}

!!! summary "請先閱讀"
    1. 安裝 pixi 並取得本儲存庫（repository）。
    2. 沒有內核驅動程式：安裝 ZWO 的 udev 規則並提高 `usbfs_memory_mb`
       （`pixi run install-driver`）。
    3. 把轉接器及 `libASICamera2.so*` 複製到你的 Micro-Manager /
       pymmcore-plus 資料夾。
    4. 載入 **ZWOASI → ZWOASI-Camera**。

    詳情：

    - **沒有內核驅動程式**。ZWO SDK 透過 **libusb**
      （`libusb-1.0-0`，大部分桌面系統已安裝）與相機通訊。
    - 安裝 ZWO 的 **udev 規則**，便可不用 root 權限開啟相機。
    - **usbfs_memory_mb 必須 ≥ 200**，否則大幀會逾時。每當接上 ZWO 相機，
      udev 規則都會設定此值。
    - 支援：x64，glibc ≥ 2.17 及 GCC ≥ 11 的 libstdc++
      （Ubuntu 22.04+、Debian 12+）。Raspberry Pi / aarch64
      [留待日後](../dev/roadmap.md)。

## 1. Pixi 及儲存庫 {#1-pixi-and-the-repository}

--8<-- "docs/user/_pixi.zh-HK.md:intro"

--8<-- "docs/user/_pixi.zh-HK.md:unix"

--8<-- "docs/user/_pixi.zh-HK.md:common"

## 2. udev 規則及 usbfs {#2-udev-rule-and-usbfs}

在儲存庫資料夾中：

```
pixi run install-driver            # shows the sudo commands and asks first
pixi run install-driver-check      # report only
python3 tools/install_driver.py linux --print-only   # just print the commands
```

它執行的指令（在你回答 *y* 之後）：

```
sudo install -D -m 0644 .cache/zwo/asi.rules /etc/udev/rules.d/99-zwo-asi.rules
sudo udevadm control --reload-rules
sudo udevadm trigger --subsystem-match=usb --attr-match=idVendor=03c3
sudo sh -c 'echo 200 > /sys/module/usbcore/parameters/usbfs_memory_mb'
```

不使用 pixi 的話，發佈壓縮檔內有 `linux/asi.rules`；用該檔案執行
相同的指令。

`usbfs_memory_mb` 預設為 **16** MB。這時一幀 122 MB 的 ASI6200 影像會
逾時或丟失。ZWO 的規則每次接上相機都會把它提高到 200，所以
開機時無需任何設定。另一個做法是在內核啟動參數加入
`usbcore.usbfs_memory_mb=200`。

檢查：

```
cat /sys/module/usbcore/parameters/usbfs_memory_mb   # 200
lsusb -d 03c3:                                       # the camera
```

轉接器亦會把 `usbfs_memory_mb` 顯示為唯讀屬性，並在低於 200 時於日誌
記錄警告。

## 3. 轉接器 {#3-adapter}

`mmcore install` 只會下載 Windows 及 macOS 版本；在 Linux 上，
Micro-Manager 需從原始碼編譯（見 micro-manager.org），而轉接器
資料夾就是你的 MMCore 搜尋的位置。

=== "發佈壓縮檔"

    1. 從[發佈頁面][releases page]下載 [`mm-zwo-asi-<version>-di75-linux-64.zip`][releases page]。
    2. 解壓後，把 `libmmgr_dal_ZWOASI.so.0`、`libASICamera2.so.1.42`
       及 `libASICamera2.so` 連結複製到 Micro-Manager 載入
       轉接器的資料夾。轉接器會在自身旁邊尋找 SDK
       （`RPATH=$ORIGIN`）。`linux/asi.rules` 就是第 2 步的 udev 規則。


=== "從原始碼編譯"

    ```
    pixi run build-release                       # fetch-sdk + cmake --workflow --preset release-linux
    pixi run -e hw install-adapter --mm "/path/to/Micro-Manager"
    ```

    `build-release` 會下載固定版本的 ZWO SDK（核對雜湊值）、編譯、執行
    測試，並寫出 `build/linux-release/adapter/`（要安裝的檔案）
    及 `build/linux-release/dist/*.zip`。`install-adapter`
    會把轉接器資料夾複製到 Micro-Manager。詳情：
    [各作業系統的編譯](../dev/building.md)。

檢查 Micro-Manager 能否看到它（不需要相機）：

```
pixi run -e test python -c "import sys; from pymmcore_plus import CMMCorePlus; print(CMMCorePlus(mm_path=sys.argv[1]).getAvailableDevices('ZWOASI'))" "/path/to/Micro-Manager"
```

它會印出 `('ZWOASI-Camera',)`。在 Micro-Manager GUI 中，Hardware
Configuration Wizard 會列出 **ZWOASI**。

## 4. 首次測試 {#4-first-test}

```bash
pixi run -e test python examples/quickstart.py /path/to/Micro-Manager
```

然後閱讀 [pymmcore-plus](pymmcore-plus.md)。
