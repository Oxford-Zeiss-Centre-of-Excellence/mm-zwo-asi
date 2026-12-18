# 參與貢獻及提交到上游 {#contributing-and-upstreaming}

!!! summary "請先閱讀"
    開一個 issue 或 pull request。推送前請執行 `pixi run test`；CI
    會在全部三個平台上執行同樣的測試。如果改動影響相機的行為，
    就需要一個模擬 SDK（mock SDK）測試；如果你有該相機，還需要一個硬件測試。

## Pull request {#pull-requests}

- 每個 pull request 只處理一個主題。在 `CHANGELOG.md` 的 `Unreleased` 下加一行。
- 新行為要附帶測試，放在能看到該行為的最低[層](testing.md)。
- 如果是在相機上發現的：註明型號、SDK 版本及作業系統，把
  測量數據加進測量數據檔（fixture）或型號 JSON，並加進
  [相機規則](camera-rules.md)。
- 文件使用英式英文拼寫及短句。`pixi run -e docs docs-build`
  必須通過（strict 模式）。
- 程式碼為 C++17，不用編譯器擴充功能，在 MSVC、GCC 及 Clang 上沒有警告。
  格式跟隨周圍的程式碼。
- 授權：貢獻與儲存庫其餘部分一樣，採用 BSD-3-Clause。

## 加入另一個 ZWO 相機型號 {#adding-another-zwo-camera-model}

1. 連接相機執行 `tools/phase0/capture_fixtures.py`；提交
   `tests/fixtures/<model>/`。
2. 可選：供 CI 使用的內置型號 `src/mock_sdk/models/<model>.json`，然後
   把它加進 `tests/CMakeLists.txt` 中的 `foreach(_model ...)` 清單。
3. 型號特有的限制放進 `src/core/camera.cpp` 的 `quirks_for()`
   （例子：ASI6200 硬件合併像素 3 的寬度）。
4. 執行硬件測試，並加入一份[硬件測試記錄](hw-sessions/index.md)。

## 提交到 Micro-Manager 上游 {#upstreaming-to-micro-manager}

本轉接器可以放在 `mmCoreAndDevices/DeviceAdapters/ZWOASI`。提出之前：

- Micro-Manager 用自己的建置系統編譯轉接器，而不是 CMake 預設組態（preset）
  及 pixi。提交到上游即是要在 CMake 檔案旁邊加入一個 Visual Studio 專案及一個 Linux
  `Makefile.am`。C++ 程式碼本身無需更改。
- ZWO SDK 的二進位檔不在 Micro-Manager 的儲存庫（repository）中。它們隨
  官方轉接器安裝，因此 `ASICamera2.dll` 已經存在。
- 先在 Micro-Manager 論壇或 `mmCoreAndDevices` 的 issue 中討論，
  亦要與 ZWO 商討，因為官方轉接器是他們的。

下一步：[路線圖](roadmap.md)
