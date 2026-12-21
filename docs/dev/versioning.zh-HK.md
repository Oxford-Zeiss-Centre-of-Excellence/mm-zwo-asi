# 版本編號 {#versioning}

!!! summary "請先閱讀"
    版本是 `MAJOR.MINOR.PATCH`（[SemVer](https://semver.org)），
    屬於轉接器本身。發佈壓縮檔的名稱亦帶有 Micro-Manager 的
    **裝置介面（device interface）**（`di75`），因為它決定哪些 Micro-Manager
    版本可以載入轉接器。

`zwo-asi-microscopy-0.1.0-di75-win-64.zip`

| 部分 | 意思 | 來源 |
|---|---|---|
| `0.1.0` | 轉接器版本 | `CMakeLists.txt` 中的 `project(VERSION)`（與 `pixi.toml` 保持一致） |
| `di75` | MMDevice 的 `DEVICE_INTERFACE_VERSION` | 鎖定（pin）的 MMDevice commit（`cmake/FetchMMDevice.cmake`） |
| `win-64` | 平台 | `cmake/ZwoPlatform.cmake` |

## 甚麼會改變版本 {#what-changes-the-version}

- **Major**：某個屬性被改名或移除，或者某個預設值的改變會令影像不同（例如預設的預設方案（preset））。
- **Minor**：新的屬性、相機或平台；新的裝置介面（壓縮檔名稱亦會改變）。
- **Patch**：修正、文件，或者沒有可見改變的新鎖定 SDK。

## 配合 Micro-Manager {#matching-micro-manager}

Micro-Manager 會拒絕裝置介面與自身不同的轉接器
（Rule 7）。`pymmcore 12.5.1.75.*` 及 Micro-Manager 2.0.3 nightly 20261216（已測試）使用
75。轉接器旁邊的 `build_info.json` 記錄版本、裝置
介面、SDK 版本及 commit。pytest 測試套件會檢查介面
與 pymmcore 相符（`test_device_interface_version_matches_pymmcore`）。

## 更新日誌 {#changelog}

`CHANGELOG.md` 遵循 [Keep a Changelog](https://keepachangelog.com)。
每個 pull request 都在 `Unreleased` 之下加一行。

下一步：[建置系統](build-system.md)
