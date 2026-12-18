# Roadmap: reserved for later

!!! summary "Read this first"
    These are planned but **not in the current phase**. The code leaves room
    for them; nothing here is built or tested yet.

| Item | Why later | What is ready |
|---|---|---|
| **EFW filter wheel** (`ZWOASI-FilterWheel`) | The camera came first; the wheel is a separate SDK | EFW SDK 1.8.6 pinned and fetched (`pixi run -e hw fetch-sdk-efw`); the official `MM_EFW` works meanwhile |
| **linux-aarch64 / Raspberry Pi** | Needs a Pi + camera test; USB bandwidth on a Pi limits full-frame rates | Code is portable; the SDK ships `armv8` libraries; add `linux-aarch64` to `pixi.toml` platforms and a preset |
| **Astronomy control boxes** | INDI (`indi-asi`) and ASCOM Alpaca already serve that community | The core (`zwo::core`) has no Micro-Manager dependency and could back another front end |
| **Python bindings** (nanobind) / pure-Python core | pymmcore-plus already gives Python access through the adapter | The core API is small and binding-friendly |
| **macOS validated with a camera** | No Mac with the camera yet | CI builds and checks the dylib; [install page](../user/install-macos.md) lists the steps |
| **Hardware trigger** | The ASI6200MM Pro has no trigger port | Rule 5 and the `synthetic12` model test trigger handling |
| **Actions pinned by SHA** | Tags are easier to read during set-up | Replace `@vX.Y.Z` with commit SHAs once the repository is public |

Next: [Start here](index.md)
