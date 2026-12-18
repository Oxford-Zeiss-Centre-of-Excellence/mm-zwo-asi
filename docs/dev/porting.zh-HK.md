# 移植指南：把只支援 Windows 的轉接器移植到所有平台 {#porting-guide-a-windows-only-adapter-to-all-platforms}

!!! summary "請先閱讀"
    大部分 Micro-Manager 轉接器只支援 Windows，原因不外乎幾個：
    `<windows.h>` 的計時呼叫、`#ifdef WIN32` 程式碼路徑，以及 Visual Studio
    專案。本頁列出移植（porting）ZWO 官方轉接器
    （`DeviceAdapters/ZWO/MyASICam2.cpp`）時改動了甚麼，讓同一套做法也適用於
    其他轉接器。如果是全新裝置，請改為從
    [範本指南](template.md)開始。

## 1. 保留授權及歷史 {#1-keep-the-licence-and-the-history}

- 在每個衍生檔案中保留原本的版權行及 BSD 聲明
  （`src/core/camera.cpp`、`src/mm/ZWOASI.h`）。
- 在每個檔案頂部加上一段簡短的「相對原版的改動」清單。
- 選用**新的模組及裝置名稱**（`ZWOASI` / `ZWOASI-Camera`）。這樣移植版本
  可以與原版並存安裝，舊的設定檔亦可繼續使用。

## 2. 替換只限 Windows 的呼叫 {#2-replace-windows-only-calls}

| Windows | 可移植的 C++17 |
|---|---|
| `GetTickCount()`、`timeGetTime()` | `std::chrono::steady_clock::now()` |
| `Sleep(ms)` | `std::this_thread::sleep_for(std::chrono::milliseconds(ms))` |
| `CreateThread`、`MMThreadLock`/`CRITICAL_SECTION` | `std::thread`、`std::mutex`、`std::condition_variable` |
| `sprintf_s`、`strcpy_s` | `std::snprintf`、`std::string` |
| SDK 呼叫外圍的 `#ifdef _WINDOWS` | 不需要：廠商的 C API 在每個作業系統上都相同 |
| `.vcxproj` | `CMakeLists.txt` + `CMakePresets.json` |

轉接器的編譯不可依賴 Micro-Manager 的原始碼樹：只在鎖定（pin）的 commit 單獨取得
MMDevice（`cmake/FetchMMDevice.cmake`），並靜態連結。

## 3. 把程式碼一分為二 {#3-split-the-code-in-two}

把每個廠商呼叫移到一個不含任何 Micro-Manager 標頭檔的程式庫
（`src/core`）。轉接器（`src/mm`）只保留屬性、ROI 及
序列擷取到 MM 的管線。只有核心（core）需要模擬 SDK（mock SDK）及規則；
轉接器縮減為薄而易讀的一層。在本儲存庫中，`MyASICam2.cpp` +
`SequenceThread.cpp` 變成 `camera.cpp`（核心）及 `ZWOASI.cpp`（轉接器）。

## 4. 按作業系統載入廠商程式庫 {#4-load-the-vendor-library-per-os}

| | Windows | Linux | macOS |
|---|---|---|---|
| 廠商檔案 | `ASICamera2.dll`（+ 匯入用 `.lib`） | `libASICamera2.so.<ver>` | `libASICamera2.dylib` |
| 執行時如何找到 | 與轉接器在同一資料夾 | `RPATH=$ORIGIN`（patchelf，`--disable-new-dtags`） | `@loader_path` rpath；廠商 dylib 的 id 被改寫為 `@rpath/...` 並重新以 ad hoc 方式簽署 |
| 額外的系統依賴項 | 驅動程式（`pixi run install-driver`） | `libusb-1.0`、udev 規則、`usbfs_memory_mb` | `libusb` |

見 `cmake/ZwoSdk.cmake` 及 `src/mm/CMakeLists.txt`。在 Linux 上，用
`readelf -d` 檢查結果（RPATH 中只有 `$ORIGIN`），並只用系統程式庫載入它。
以 conda-forge 編譯器編譯時，除非重設，否則會把環境的 lib
資料夾加進 RPATH。

## 5. 修正途中發現的錯誤 {#5-fix-the-bugs-you-find-on-the-way}

移植正是原版各種假設浮現的時候。在本儲存庫中，它們變成了
[相機規則](camera-rules.md)：先設合併像素再設 ROI、考慮讀出時間的影片
等待時間、單幀拍攝前先停止影片、開啟時設定每個模式。把每一條連同其測量數據
寫下來，再加上一個模擬 SDK 測試，令移植版本比原版*測試得更充分*，
而不只是能在別的平台編譯。

## 6. 在每個平台上證明 {#6-prove-it-on-each-platform}

1. 在 Windows、Linux 及 macOS 上執行 `pixi run ci` 及 pytest（模擬 SDK）：CI 會做這件事。
2. 在每個平台上執行 `pixi run build-release`：CI 會檢查連結依賴項。
3. 至少在一個平台上使用真實裝置，並與原版轉接器的數字比較
   （[範例](differences-official.md)）。
4. 在用戶頁面上清楚說明哪些平台**未**以真實硬件運行過
   （在本儲存庫中：macOS）。

下一步：[CI 及發佈](ci-release.md)
