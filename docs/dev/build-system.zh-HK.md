# 建置系統 {#build-system}

!!! summary "請先閱讀"
    - **`CMakePresets.json` 是唯一的建置設定。** pixi 工作及
      CI 都呼叫 CMake 預設組態（preset）；沒有人傳入 `-D` 參數。
    - 每項輸入都已鎖定（pin）：**`pixi.lock`** 鎖定工具鏈，
      **CMake** 以 URL + SHA256 鎖定下載的原始碼，
      **`third_party/fetch_sdk.py`** 鎖定 ZWO SDK，**`.vsconfig`** 鎖定
      MSVC Build Tools 的工作負載，**`tools/install_driver.py`** 鎖定
      Windows 驅動程式。
    - 個人的覆寫設定放在 `CMakeUserPresets.json`（git 會忽略）。

## 預設組態 {#presets}

| 類別 | 名稱 | 內容 |
|---|---|---|
| configure / build / test | `win-mock`、`linux-mock`、`macos-mock` | 模擬 SDK（mock SDK）、Release、所有測試 |
| configure / build / test / package | `win-release`、`linux-release`、`macos-release` | 真正的 ZWO SDK、發佈壓縮檔 |
| configure / build / test | `dev` | Debug、模擬 SDK、任何作業系統 |
| workflow | `ci-win`、`ci-linux`、`ci-macos` | configure → build → test（模擬） |
| workflow | `release-win`、`release-linux`、`release-macos` | configure → build → test → package |

隱藏的基礎預設組態：`base`（Ninja、`build/<preset>`、C++17、
`compile_commands.json`、`CMAKE_PREFIX_PATH=$env{CONDA_PREFIX}`）、
`windows-msvc`、`linux-gcc`、`macos-clang`（各自帶有主機 `condition`）、
`real-sdk`、`mock-sdk`。

選項（只由預設組態設定）：

| 選項 | 預設 | 意思 |
|---|---|---|
| `ZWO_BUILD_MM_ADAPTER` | ON | 編譯 `mmgr_dal_ZWOASI` |
| `ZWO_USE_MOCK_SDK` | `*-mock` 中為 ON，`*-release` 中為 OFF | 連結模擬的 `ASICamera2` |
| `ZWO_BUILD_TESTS` | ON | ctest 目標 |

pixi 工作按 `ZWO_OS`（`win` / `linux` / `macos`，由 pixi 按平台
啟用環境時設定）選擇預設組態系列：

| 工作 | 執行 |
|---|---|
| `pixi run ci` | `cmake --workflow --preset ci-$ZWO_OS` |
| `pixi run build-release` | 先 `fetch-sdk`，然後 `cmake --workflow --preset release-$ZWO_OS` |
| `pixi run configure` / `build` / `test-cpp` | `<os>-mock` 的個別步驟 |
| `pixi run -e test pytest` | 經 pymmcore-plus 執行 pytest |

### `CMakeUserPresets.json` {#cmakeuserpresetsjson}

不會提交到儲存庫（repository）。用它作本機的變化，從共用的
預設組態繼承：

```json
{
  "version": 6,
  "configurePresets": [
    { "name": "my-asan", "inherits": "dev",
      "cacheVariables": { "CMAKE_CXX_FLAGS": "-fsanitize=address" } }
  ],
  "buildPresets": [ { "name": "my-asan", "configurePreset": "my-asan" } ]
}
```

## 依賴項鏈 {#the-dependency-chain}

```mermaid
flowchart TD
    lock[pixi.lock] --> tc[cmake 4, ninja 1.13, compiler, python 3.12, libusb, patchelf]
    vsconfig[.vsconfig] --> msvc[VS 2022 Build Tools 17.14 + Windows SDK]
    tc --> presets[CMakePresets.json]
    msvc --> presets
    presets --> fc[FetchContent: MMDevice commit + SHA256, nlohmann_json 3.12.0 + SHA256]
    presets --> sdk[fetch_sdk.py: ZWO SDK 1.42 zip + inner SHA256]
    fc --> out[adapter + tests]
    sdk --> out
```

| 鎖定項目 | 位置 | 目前 |
|---|---|---|
| 工具鏈 | `pixi.toml` → `pixi.lock` | cmake 4.*、ninja 1.13.*、GCC 12（Linux）、clang 21（macOS）、`vs2022_win-64` 19.44（MSVC 14.44） |
| MSVC 本身 | `.vsconfig` | VS 2022 Build Tools、VC tools x86/x64、Windows 11 SDK |
| MMDevice | `cmake/FetchMMDevice.cmake` | commit `77fdd086…`，tarball SHA256 `4d206bf0…`（裝置介面（device interface）75） |
| nlohmann_json | `cmake/Dependencies.cmake` | 3.12.0，`json.tar.xz` SHA256 `42f6e95c…`；先從 pixi 尋找（`FIND_PACKAGE_ARGS`） |
| ZWO 相機 SDK | `third_party/fetch_sdk.py` | 1.42，外層 zip `2293e356…`，各作業系統的內層壓縮檔 |
| ZWO EFW SDK | `third_party/fetch_sdk.py` | 1.8.6（只用於與官方轉接器比較） |
| Windows 驅動程式 | `tools/install_driver.py` | V3.29.0.0，SHA256 `3b6086a1…`，簽署者證書指紋 `E92FD41F…` |
| pymmcore / pymmcore-plus | `pixi.toml` 的 feature `test` | 12.5.1.75.*、0.19.* |
| GitHub Actions | `.github/workflows/*.yml` | 確切的發佈標籤（tag） |

### Windows：Build Tools {#windows-build-tools}

pixi 無法安裝 MSVC。請從 `.vsconfig` 安裝一次：

```
winget install --id Microsoft.VisualStudio.2022.BuildTools --exact --override "--quiet --wait --norestart --config D:\path\to\zwo-asi-microscopy\.vsconfig"
```

之後 `vs2022_win-64` 會在 pixi 內啟用該安裝。它的啟用腳本
會匯出 `CMAKE_GENERATOR=Visual Studio 17 2022` 等變數；`pixi.toml` 把
這些清空，讓 Ninja 預設組態可以運作。

### 為何 Linux 編譯器是 GCC 12 {#why-the-linux-compiler-is-gcc-12}

轉接器會被載入別人的程序，與對方的 libstdc++ 並存。
GCC 12 把所需的 `GLIBCXX` 保持在 3.4.29/3.4.30，因此可以在 Ubuntu
22.04+ 及 Debian 12+ 載入。靜態連結的 libstdc++ 與 pymmcore 的並存時，
會在 `std::locale` 中崩潰。conda-forge 的 GCC 會自行加入
`-rpath $CONDA_PREFIX/lib`；連結後，`patchelf` 把轉接器的 rpath 重設為 `$ORIGIN`。

## 更新鎖定版本 {#bumping-a-pin}

| 鎖定項目 | 步驟 |
|---|---|
| 工具鏈 | 修改 `pixi.toml` 中的版本，`pixi lock`，在每個作業系統執行 `pixi run ci`，提交兩個檔案 |
| MMDevice | 選用 pymmcore 的 `subprojects/mmdevice.wrap` 所用的 commit；下載 `https://github.com/micro-manager/mmdevice/archive/<commit>.tar.gz`，用 `sha256sum` 計算，更新 `cmake/FetchMMDevice.cmake` 中的兩個值；更新 `pixi.toml` 中的 pymmcore；見[版本編號](versioning.md) |
| nlohmann_json | 在 `cmake/Dependencies.cmake` 填入新發佈的 URL + SHA256，並在 `pixi.toml` 更新版本 |
| ZWO SDK | 見下文 |
| Windows 驅動程式 | 下載新的安裝程式，人手檢查，對它執行 `Get-AuthenticodeSignature`，更新 `tools/install_driver.py` 中的 `WIN_DRIVER`（版本、檔案、sha256，證書改變的話還有證書指紋）；先用 `--from` 測試 |
| Actions | 更新兩個工作流程（workflow）檔案中的標籤 |

### 更新 ZWO SDK {#bumping-the-zwo-sdk}

ZWO 的下載 URL 永遠提供**最新**的 SDK，所以 CI 從不從 ZWO 下載。
確切的 zip 作為本儲存庫的發佈資產（release asset）作鏡像。

1. 從 <https://www.zwoastro.com/software/camera-driver/>（開發者部分）
   下載新的 `ASI_Camera_SDK.zip`。
2. 把它解壓到一個**空的**資料夾，用 `sha256sum` 計算 zip 及內層
   壓縮檔（`*Windows*.zip`、`*linux_mac*.tar.bz2`）；閱讀更新日誌。
   （外層雜湊值與鎖定值不同時，`fetch_sdk.py --from <zip>` 也會印出它，
   並拒絕不相符的內層壓縮檔。）
3. 更新 `third_party/fetch_sdk.py` 中的 `CAMERA_SDK`：`version`、
   `mirror_tag`（`deps-asi-sdk-<version>`）、`sha256`、內層 `sha256` 及
   成員路徑；如果 `third_party/zwo_sdk_include/ASICamera2.h` 有改變，便替換它。
4. 上載鏡像：
   `gh release create deps-asi-sdk-<version> <zip> --title "ZWO ASI SDK <version> (mirror)" --notes "Unmodified copy of ZWO's SDK, MIT licence. sha256 <hash>"`
5. 在每個作業系統執行 `pixi run build-release`；CI 快取鍵是 zip 的雜湊值
   （工作流程中的 `ZWO_SDK_SHA256`）——也要一併更新。

`fetch_sdk.py` 的來源次序：`--from` / `ZWO_SDK_ZIP` → 快取
`.cache/zwo/` → 鏡像（`ZWO_DEPS_REPO` 或 `GITHUB_REPOSITORY`）→ ZWO
上游。內層壓縮檔的雜湊值一律會強制核對。

下一步：[各作業系統的編譯](building.md)
