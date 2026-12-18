# 架構 {#architecture}

!!! summary "請先閱讀"
    三層，每一層都可以單獨測試：**`zwo::core`**（與 SDK 溝通，
    執行相機規則）→ **`mmgr_dal_ZWOASI`**（薄薄的 Micro-Manager
    外殼）→ MMCore / pymmcore-plus。測試時，真實的 `ASICamera2` 程式庫
    由 **`src/mock_sdk`** 取代，它有相同的 C API 及相同的
    檔案名稱。

```mermaid
flowchart LR
    subgraph host[Micro-Manager / pymmcore-plus]
        MMCore
    end
    subgraph adapter[mmgr_dal_ZWOASI]
        MM[src/mm<br/>ZwoAsiCamera<br/>properties, metadata, threads to MM]
        Core[src/core<br/>zwo::Camera<br/>Rules 1-10]
        MMDev[MMDevice<br/>static, pinned commit]
    end
    SDK[(ASICamera2<br/>real SDK 1.42)]
    Mock[(ASICamera2<br/>src/mock_sdk)]
    Fix[tests/fixtures/*.json<br/>models/*.json]
    MMCore -->|device API 75| MM
    MM --> Core
    MM --> MMDev
    Core -->|C API| SDK
    Core -.->|same C API, tests| Mock
    Fix -.-> Mock
```

## 層 {#layers}

| 層 | 資料夾 | 知道 | 不知道 |
|---|---|---|---|
| 核心（core） | `src/core/` | ZWO 的 C API、相機規則、線程 | Micro-Manager |
| 轉接器 | `src/mm/` | MMDevice、屬性名稱、元數據 | SDK 呼叫（經由核心） |
| 模擬 SDK（mock SDK） | `src/mock_sdk/` | C API 的約定、實測行為 | 核心及轉接器 |

核心是一個靜態程式庫（`zwo::core`）；轉接器是一個 `MODULE`
（`zwo::mm_adapter`），它連結核心及一個靜態的 MMDevice（`mm::device`）。

## 線程 {#threads}

- **單幀拍攝（snap）**在呼叫者的線程上執行（`ASIStartExposure` → 輪詢
  `ASIGetExpStatus` → `ASIGetDataAfterExp`）。
- **序列擷取（sequence）**在 `zwo::Camera` 內執行一條串流線程。只有該線程
  呼叫 `ASIGetVideoData`。它經回呼（callback）呼叫 `InsertImage`，並在
  結束時呼叫 `AcqFinished`。
- 每個會改變狀態的 SDK 呼叫都會取得同一個互斥鎖（mutex）。串流線程在
  `ASIGetVideoData` 中阻塞時永不持有它；`stop_video()` 設定旗標、join
  該線程，然後由該線程呼叫 `ASIStopVideoCapture`（[規則 2](camera-rules.md#rule-2-snap-and-video-never-overlap)）。
  [C++ 01 串流](cpp/01-stream.md)從呼叫者的角度展示這一點；
  各方法見 [C++ API 參考](cpp/api.md)。

## 執行時的檔案 {#files-at-run-time}

| 作業系統 | 轉接器 | SDK | 如何找到 |
|---|---|---|---|
| Windows | `mmgr_dal_ZWOASI.dll` | `ASICamera2.dll` | DLL 搜尋路徑（同一資料夾） |
| Linux | `libmmgr_dal_ZWOASI.so.0` | `libASICamera2.so` → `.so.1.42` | `RPATH=$ORIGIN` |
| macOS | `libmmgr_dal_ZWOASI` | `libASICamera2.dylib`（`@rpath` id） | `@loader_path` |

這些名稱就是 MMCore 的 `PluginManager` 會尋找的名稱。

下一步：[相機規則](camera-rules.md)
