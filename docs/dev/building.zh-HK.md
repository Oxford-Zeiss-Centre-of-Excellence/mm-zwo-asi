# 各作業系統的編譯 {#building-per-os}

!!! summary "請先閱讀"
    安裝 [pixi](https://pixi.sh)，複製儲存庫（repository），然後 `pixi run ci`。Windows 另外
    需要安裝一次 VS 2022 Build Tools（從 `.vsconfig`）。要製作發佈壓縮檔：
    `pixi run build-release`（會下載鎖定（pin）版本的 ZWO SDK）。

## Windows x64 {#windows-x64}

```
winget install --id Microsoft.VisualStudio.2022.BuildTools --exact --override "--quiet --wait --norestart --config <repo>\.vsconfig"
pixi run ci                    # mock SDK: configure, build, ctest
pixi run -e test pytest tests/python
pixi run build-release         # real SDK -> build\win-release\dist\zwo-asi-microscopy-<v>-di75-win-64.zip
```

已在 Windows 11 配合 Build Tools 17.14（MSVC 14.44.35207，SDK 10.0.26100）驗證。

## Linux x64 {#linux-x64}

系統只需要 `git` 及 `curl`（pixi 會提供 CMake、
Ninja、GCC 12、libusb、patchelf）：

```
curl -fsSL https://pixi.sh/install.sh | bash
pixi run ci
pixi run -e test pytest tests/python
pixi run build-release         # build/linux-release/dist/zwo-asi-microscopy-<v>-di75-linux-64.zip
```

已在 Ubuntu 24.04（x86_64）驗證。發佈版轉接器的
`RPATH=$ORIGIN`，需要 `GLIBCXX` ≤ 3.4.29，並且只需系統程式庫便可載入
（發行版提供的 `libusb-1.0.so.0`）。

## macOS arm64（盡力支援） {#macos-arm64-best-effort}

```
curl -fsSL https://pixi.sh/install.sh | bash
xcode-select --install         # codesign / install_name_tool
pixi run ci
pixi run build-release
otool -L build/macos-release/adapter/libmmgr_dal_ZWOASI
```

目前只在 CI 中編譯過。configure 期間，SDK 的 dylib 會獲得 `@rpath` 安裝名稱及
臨時（ad-hoc）簽署（`cmake/ZwoSdk.cmake`）。

## 在遠端 Linux 機器上工作 {#working-on-a-remote-linux-box}

把複製的儲存庫放在你的主目錄，並用 bundle 傳送 commit：

```
git bundle create mmzwo.bundle main && scp mmzwo.bundle host:src/
ssh host 'cd ~/src/zwo-asi-microscopy && git pull ~/src/mmzwo.bundle main && pixi run ci'
```

下一步：[模擬 SDK 內部](mock-sdk.md)
