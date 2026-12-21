# ZWO Cameras for Microscopy

A portable [Micro-Manager](https://micro-manager.org) device adapter for [ZWO ASI cameras](https://www.zwoastro.com/product-category/cameras/), and a worked
template for adding new devices to Micro-Manager and pymmcore-plus.

**Documentation:** [https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/) · [繁體中文](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/zh-HK/)

[![CI](https://github.com/Oxford-Zeiss-Centre-of-Excellence/zwo-asi-microscopy/actions/workflows/ci.yml/badge.svg)](https://github.com/Oxford-Zeiss-Centre-of-Excellence/zwo-asi-microscopy/actions/workflows/ci.yml) [![Docs](https://github.com/Oxford-Zeiss-Centre-of-Excellence/zwo-asi-microscopy/actions/workflows/docs.yml/badge.svg)](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/)
· Micro-Manager device interface **75**
· win-64 · linux-64 · osx-arm64 (best-effort)
· Raspberry Pi / astronomy use: [reserved for later](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/dev/roadmap.html)

Read only as far as you need. Each section ends with where to go next.

## Features

- **Windows, Linux and macOS** from one CMake-presets + pixi build; CI builds and tests all three ([Building](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/dev/building.html)). macOS is not yet tested with a camera.
- **Micro-Manager GUI**: device `ZWOASI-Camera`, installs next to the official adapter ([Micro-Manager](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/user/micro-manager.html)).
- **pymmcore-plus**: snaps and sequences from Python, sequence length honoured ([pymmcore-plus](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/user/pymmcore-plus.html)).
- **Cooling** with a bounded warm-up on close, plus fan speed ([Cooling](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/user/cooling.html)).
- **Gain/offset presets** checked on real dark frames ([Presets](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/user/presets.html)).
- **Binning and ROI**: software and hardware bin; ROI aligned to the camera's steps and read back ([Camera properties](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/user/properties.html)).
- **Explicit speed modes**: `Hardware Bin`, row ROI, High Speed Mode only with RAW8 ([Camera facts](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/user/camera-facts.html#speed)).
- **Per-frame metadata**, including the SDK's dropped-frame count ([pymmcore-plus](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/user/pymmcore-plus.html#sequences-and-the-circular-buffer)).
- **Tested without hardware**: a mock SDK replays the real camera's measured behaviour ([Mock hardware/SDK](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/dev/mock-sdk.html)).
- **Pinned, reproducible dependencies**: `pixi.lock`, CMake presets, hash-checked SDK download ([Build system](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/dev/build-system.html)).
- **A template for new devices**: which files to copy and in which order ([Template guide](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/dev/template.html)).

---

## 1. Pick your path

| You are… | First step | Then read |
|---|---|---|
| **A microscope user** | Windows: `pixi run install-driver`, then unzip the release into your Micro-Manager folder. Linux/macOS: no driver, see the install page. | Install: [Windows](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/user/install-windows.html) · [Linux](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/user/install-linux.html) · [macOS](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/user/install-macos.html); then [Micro-Manager GUI](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/user/micro-manager.html) or the [Viewer](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/user/viewer.html) |
| **Scripting in Python** | Install as above, then run the quickstart below. | [pymmcore-plus](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/user/pymmcore-plus.html), then the [Python lessons](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/dev/python/00-hello.html) |
| **A developer** | `pixi run ci` — the same as `cmake --workflow --preset ci-<os>`: configure, build, test with the mock SDK. | [Start here](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/dev/index.html), then the [C++ lessons](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/dev/cpp/00-hello.html) |
| **Adding a new device** | Work through C++ lessons 00–02, then copy this repo's layout. | [Template guide](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/dev/template.html) |

Next: if you use Python, the quickstart below gets a frame in a minute.

---

## 2. Sixty-second quickstart (pymmcore-plus)

After installing the [release zip](https://github.com/Oxford-Zeiss-Centre-of-Excellence/zwo-asi-microscopy/releases/latest) into a Micro-Manager folder
(install: [Windows](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/user/install-windows.html) · [Linux](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/user/install-linux.html) · [macOS](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/user/install-macos.html)), snap a frame from Python:

```python
import sys

from pymmcore_plus import CMMCorePlus, find_micromanager

mm_dir = sys.argv[1] if len(sys.argv) > 1 else find_micromanager()  # holds mmgr_dal_ZWOASI
core = CMMCorePlus(mm_path=mm_dir)
core.loadDevice("Camera", "ZWOASI", "ZWOASI-Camera")
core.initializeDevice("Camera")
core.setCameraDevice("Camera")
core.setCircularBufferMemoryFootprint(4096)  # MB; a full ASI6200 frame is 122 MB
core.setProperty("Camera", "PixelType", "RAW16")
core.setProperty("Camera", "Gain", 0)
core.setProperty("Camera", "Offset", 20)  # gain 0 needs offset >= 20 (10 clips)
core.setExposure(10)  # ms
core.snapImage()
img = core.getImage()
print("snap:", img.shape, img.dtype, f"mean {img.mean():.1f}")
```

Next: the full example (sequence, cooler, closing safely) is
[examples/quickstart.py](examples/quickstart.py), explained on the [pymmcore-plus page](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/user/pymmcore-plus.html); or
read on for what surprises people about this camera.

---

## 3. What you should know about this camera

Measured on a real ASI6200MM Pro on 2026-12-18.

| Fact | What to do | Details |
|---|---|---|
| A full frame is **122 MB** | Set the circular buffer to 2–4 GB or sequences overflow at once | [pymmcore-plus](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/user/pymmcore-plus.html) |
| **Software binning does not raise the frame rate** (~3.2 fps at every bin) | For speed use `Hardware Bin` on (bin 2: 13 fps) or fewer rows (1000 rows: 20 fps) | [Camera facts](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/user/camera-facts.html) |
| **High Speed Mode only works with RAW8** | Leave it off with RAW16; the adapter refuses the combination | [Camera properties](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/user/properties.html) |
| **Cooling reaches about 27 °C below ambient**, and closing the camera switches the cooler off | Aim for ambient − 20 °C; keep Micro-Manager open while cooled | [Cooling](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/user/cooling.html) |
| **Offset 10 at gain 0 clips dark pixels to 0** | Use offset 20 or more at gain 0 | [Presets](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/user/presets.html) |
| **Hardware bin 3 has a bright stripe at the right edge** | The adapter limits the width to 3176 at hardware bin 3 | [Camera facts](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/user/camera-facts.html) |

Next: the user guide ([install on Windows](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/user/install-windows.html)) covers install, all properties
and troubleshooting.

---

## 4. Repository map

| Folder | What is in it |
|---|---|
| `src/core/` | `zwo::Camera`: portable C++17 wrapper over the ZWO SDK; enforces the camera rules |
| `src/mm/` | The Micro-Manager adapter `mmgr_dal_ZWOASI` (device `ZWOASI-Camera`) |
| `src/mock_sdk/` | A mock `ASICamera2` library driven by measured data, so CI needs no camera |
| `tests/` | C++ tests (ctest), Python tests through pymmcore-plus, hardware tests, fixtures |
| `cmake/`, `CMakePresets.json` | Build configuration; presets are the only entry point |
| `pixi.toml`, `pixi.lock` | Pinned toolchain and tasks |
| `third_party/` | Pinned ZWO SDK fetch script, vendored SDK header, ZWO licence |
| `tools/` | Driver installer/check, Phase 0 hardware tools |
| `packaging/` | Release zip extras (Linux udev rule, install notes) |
| `docs/` | User and developer guides (MkDocs: `pixi run -e docs docs-serve`) |

## 5. Licence and contributing

- This code: [BSD-3-Clause](LICENSE). It is ported from the official ZWO
  Micro-Manager adapter (BSD, © ZWO Development Team).
- ZWO ASI Camera SDK: MIT, © ZWO — [third_party/ZWO_SDK_LICENSE.txt](third_party/ZWO_SDK_LICENSE.txt).
  The SDK binaries are downloaded at build time, not stored in git.
- Changes: [CHANGELOG.md](CHANGELOG.md), including the differences from the official adapter.
- Contributing and upstreaming to Micro-Manager: [docs/dev/contributing.md](https://oxford-zeiss-centre-of-excellence.github.io/zwo-asi-microscopy/dev/contributing.html).
