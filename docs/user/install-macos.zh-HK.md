# 在 macOS（arm64）安裝 — 盡力支援 {#install-on-macos-arm64-best-effort}

!!! warning "未以相機測試"
    macOS 版本已在 CI 中編譯並檢查依賴項，但
    還沒有人在 Mac 上連接相機實際使用過。歡迎回報結果。

!!! summary "請先閱讀"
    1. 安裝 pixi 並取得本儲存庫（repository）。
    2. 不需要驅動程式：`pixi run install-driver` 只會檢查能否看到相機。
    3. 把轉接器及 `libASICamera2.dylib` 複製到你的 Micro-Manager /
       pymmcore-plus 資料夾。
    4. 載入 **ZWOASI → ZWOASI-Camera**。

    詳情：

    - 不需要驅動程式。SDK 使用 libusb，它要麼內置於 ZWO 的 dylib，要麼
      來自你的系統（CI 會以 `otool -L` 印出是哪一個）。
    - 從壓縮檔把 `libmmgr_dal_ZWOASI`（沒有副檔名）及 `libASICamera2.dylib`
      複製到你的 Micro-Manager / pymmcore-plus 轉接器資料夾。
    - 如果 macOS 封鎖這些程式庫（「無法打開，因為無法驗證開發者」），
      請移除隔離標記（quarantine flag）：
      `xattr -d com.apple.quarantine libmmgr_dal_ZWOASI libASICamera2.dylib`。

## 1. Pixi 及儲存庫 {#1-pixi-and-the-repository}

--8<-- "docs/user/_pixi.zh-HK.md:intro"

--8<-- "docs/user/_pixi.zh-HK.md:unix"

--8<-- "docs/user/_pixi.zh-HK.md:common"

## 2. 驅動程式檢查 {#2-driver-check}

在 macOS 上，`pixi run install-driver` 只會檢查能否看到相機
（`system_profiler SPUSBDataType`）。

由於 arm64 macOS 會拒絕執行經修改而未簽署的程式碼，SDK 程式庫在編譯時
會被設定 `@rpath` install name 並進行 ad-hoc 簽署。轉接器會在
自身旁邊尋找它（`@loader_path`）。

## 3. Micro-Manager 及轉接器 {#3-micro-manager-and-the-adapter}

```bash
pixi run -e hw mmcore install                  # Micro-Manager build for pymmcore-plus
```

=== "發佈壓縮檔"

    1. 從[發佈頁面][releases page]下載 [`mm-zwo-asi-<version>-di75-osx-arm64.zip`][releases page]。
    2. 解壓後，把 `libmmgr_dal_ZWOASI`（沒有副檔名）及
       `libASICamera2.dylib` 複製到 `pixi run -e hw mmcore find`
       印出的資料夾。如果 macOS 封鎖它們，請執行
       `xattr -d com.apple.quarantine libmmgr_dal_ZWOASI libASICamera2.dylib`。


=== "從原始碼編譯"

    ```
    pixi run build-release                       # fetch-sdk + cmake --workflow --preset release-macos
    pixi run -e hw install-adapter --mm "$(pixi run -e hw mmcore find)"
    ```

    `build-release` 會下載固定版本的 ZWO SDK（核對雜湊值）、編譯、執行
    測試，並寫出 `build/macos-release/adapter/`（要安裝的檔案）
    及 `build/macos-release/dist/*.zip`。`install-adapter`
    會把轉接器資料夾複製到 Micro-Manager。詳情：
    [各作業系統的編譯](../dev/building.md)。

檢查 Micro-Manager 能否看到它（不需要相機）：

```
pixi run -e test python -c "import sys; from pymmcore_plus import CMMCorePlus; print(CMMCorePlus(mm_path=sys.argv[1]).getAvailableDevices('ZWOASI'))" "$(pixi run -e hw mmcore find)"
```

它會印出 `('ZWOASI-Camera',)`。在 Micro-Manager GUI 中，Hardware
Configuration Wizard 會列出 **ZWOASI**。

## 4. 首次測試 {#4-first-test}

```bash
pixi run -e test python examples/quickstart.py "$(pixi run -e hw mmcore find)"
```

然後閱讀 [pymmcore-plus](pymmcore-plus.md)。
