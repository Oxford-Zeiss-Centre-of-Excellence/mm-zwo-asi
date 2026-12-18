# Architecture

!!! summary "Read this first"
    Three layers, each testable alone: **`zwo::core`** (talks to the SDK,
    enforces the camera rules) → **`mmgr_dal_ZWOASI`** (thin Micro-Manager
    shell) → MMCore / pymmcore-plus. Under test, the real `ASICamera2` library
    is replaced by **`src/fake_sdk`**, which has the same C API and the same
    file name.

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
    Fake[(ASICamera2<br/>src/fake_sdk)]
    Fix[tests/fixtures/*.json<br/>models/*.json]
    MMCore -->|device API 75| MM
    MM --> Core
    MM --> MMDev
    Core -->|C API| SDK
    Core -.->|same C API, tests| Fake
    Fix -.-> Fake
```

## Layers

| Layer | Folder | Knows about | Does not know about |
|---|---|---|---|
| Core | `src/core/` | the ZWO C API, camera rules, threads | Micro-Manager |
| Adapter | `src/mm/` | MMDevice, property names, metadata | SDK calls (goes through the core) |
| Fake SDK | `src/fake_sdk/` | the C API contract, measured behaviour | the core and the adapter |

The core is a static library (`zwo::core`); the adapter is a `MODULE`
(`zwo::mm_adapter`) that links it and a static MMDevice (`mm::device`).

## Threads

- **Snap** runs on the caller's thread (`ASIStartExposure` → poll
  `ASIGetExpStatus` → `ASIGetDataAfterExp`).
- **Sequences** run one stream thread inside `zwo::Camera`. Only that thread
  calls `ASIGetVideoData`. It calls `InsertImage` through a callback and,
  when it ends, `AcqFinished`.
- Every state-changing SDK call takes one mutex. The stream thread never holds
  it while blocked in `ASIGetVideoData`; `stop_video()` sets a flag, joins the
  thread, then the thread calls `ASIStopVideoCapture` (Rule 2).

## Files at run time

| OS | Adapter | SDK | Found by |
|---|---|---|---|
| Windows | `mmgr_dal_ZWOASI.dll` | `ASICamera2.dll` | the DLL search path (same folder) |
| Linux | `libmmgr_dal_ZWOASI.so.0` | `libASICamera2.so` → `.so.1.42` | `RPATH=$ORIGIN` |
| macOS | `libmmgr_dal_ZWOASI` | `libASICamera2.dylib` (`@rpath` id) | `@loader_path` |

The names are what MMCore's `PluginManager` looks for.
