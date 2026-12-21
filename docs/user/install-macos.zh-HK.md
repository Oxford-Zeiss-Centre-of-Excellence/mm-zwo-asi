# 在 macOS（arm64）安裝 — 盡力支援 {#install-on-macos-arm64-best-effort}

!!! warning "尚未以實體相機測試"
    macOS 版本已在 CI 中完成編譯及依賴項檢查，但尚未在 Mac 上連接實體相機測試。歡迎回報測試結果！

!!! summary "安裝步驟一覽"
    1. macOS 不需要安裝驅動程式（SDK 使用 `libusb`）。
    2. 下載發佈壓縮檔，把 `libmmgr_dal_ZWOASI`（無副檔名）及 `libASICamera2.dylib` 複製到 Micro-Manager / `pymmcore-plus` 資料夾。
    3. 如 macOS 封鎖這些檔案，請移除隔離標記（`xattr -d com.apple.quarantine ...`）。
    4. 在 Micro-Manager 中載入 **ZWOASI → ZWOASI-Camera**。

## 1. 安裝或尋找 Micro-Manager {#1-install-or-locate-micro-manager}

如使用 Python（`pymmcore-plus`），可透過 `pixi` 安裝 Micro-Manager：

```bash
pixi run -e hw mmcore install     # latest compatible build
pixi run -e hw mmcore find        # prints the folder path
```

## 2. 安裝 ZWOASI 轉接器 {#2-install-the-zwoasi-adapter}

=== "發佈壓縮檔（推薦）"

    1. 從[發佈頁面][releases page]下載 [`zwo-asi-microscopy-<version>-di75-osx-arm64.zip`][releases page]。
    2. 解壓後，把 `libmmgr_dal_ZWOASI`（無副檔名）及 `libASICamera2.dylib` 複製到 Micro-Manager / `pymmcore-plus` 的轉接器資料夾（即 `mmcore find` 印出的路徑）。
    3. 如 macOS 顯示「無法打開，因為無法驗證開發者」，請在終端機執行以下指令移除隔離標記：

       ```bash
       xattr -d com.apple.quarantine libmmgr_dal_ZWOASI libASICamera2.dylib
       ```

=== "從原始碼編譯（開發者）"

    --8<-- "docs/user/_pixi.zh-HK.md:intro"

    --8<-- "docs/user/_pixi.zh-HK.md:unix"

    --8<-- "docs/user/_pixi.zh-HK.md:common"

    ```bash
    pixi run build-release                       # fetch-sdk + cmake --workflow --preset release-macos
    pixi run -e hw install-adapter --mm "$(pixi run -e hw mmcore find)"
    ```

    編譯時會為 SDK 程式庫設定 `@rpath` 並進行 ad-hoc 簽署，以符合 arm64 macOS 的安全規定。轉接器會在自身旁邊尋找 SDK（`@loader_path`）。詳情：[各作業系統的編譯](../dev/building.md)。

## 3. 檢查相機與轉接器 {#3-check-camera-visibility-installation}

如使用 `pixi`，在 macOS 上執行 `pixi run install-driver` 會透過 `system_profiler SPUSBDataType` 檢查系統能否偵測到相機。

確認 Micro-Manager 能看到轉接器（無需連接相機）：

```bash
pixi run -e test python -c "import sys; from pymmcore_plus import CMMCorePlus; print(CMMCorePlus(mm_path=sys.argv[1]).getAvailableDevices('ZWOASI'))" "$(pixi run -e hw mmcore find)"
```

畫面應印出 `('ZWOASI-Camera',)`。

## 4. 首次測試 {#4-first-test}

```bash
pixi run -e test python examples/quickstart.py "$(pixi run -e hw mmcore find)"
```

下一步：[pymmcore-plus](pymmcore-plus.md)
