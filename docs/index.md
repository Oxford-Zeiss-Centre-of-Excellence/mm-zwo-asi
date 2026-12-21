# ZWO Cameras for Microscopy

Use [ZWO ASI cameras](https://www.zwoastro.com/product-category/cameras/) in
**Micro-Manager** and **Python (`pymmcore-plus`)** on Windows, Linux, and macOS.
The repository also serves as a [worked template](dev/template.md) for adding new
devices to Micro-Manager.

Read only as far as you need—each page links to the next step.

## Pick your path

| You are… | Start here | What you'll do |
|---|---|---|
| A microscope user | Install: [Windows](user/install-windows.md) · [Linux](user/install-linux.md) · [macOS](user/install-macos.md) | Install the camera driver (Windows) and copy the adapter into Micro-Manager, then start imaging. |
| A developer | [Developer guide](dev/index.md) | Build and test everything against a built-in mock camera (`pixi run ci`). |
| Adding a new device | [Template guide](dev/template.md) | See which files to copy, in what order, and which tests come with them. |

## Features

### For microscope users

- **Works on Windows, Linux, and macOS**: One adapter for all three desktop platforms ([building details](dev/building.md); macOS is not yet tested on a real camera).
- **Ready for Micro-Manager GUI**: Shows up as `ZWOASI-Camera` and can be installed alongside the official ZWO adapter without conflicts ([Micro-Manager guide](user/micro-manager.md)).
- **Scriptable from Python (`pymmcore-plus`)**: Take single snaps or fixed-length image sequences, with per-frame metadata including dropped-frame counts ([pymmcore-plus guide](user/pymmcore-plus.md)).
- **Safe cooling and warm-up**: Set a target temperature and fan speed; closing the camera gently ramps the temperature up before turning cooling off ([Cooling guide](user/cooling.md)).
- **Tested gain and offset presets**: Recommended values verified on real dark frames so dark pixels are not clipped to zero ([Presets](user/presets.md)).
- **Binning, ROI, and speed options**: Software or hardware binning, ROI automatically aligned to the camera's rules, and High Speed Mode (RAW8 only) ([Camera properties](user/properties.md), [Speed comparison](user/camera-facts.md#speed)).

### For developers and maintainers

- **Test without a camera**: A mock SDK replays measured camera behavior so tests run on any machine ([Mock SDK](dev/mock-sdk.md)).
- **Reproducible builds**: Locked dependencies (`pixi.lock`), CMake presets, and hash-checked SDK downloads across CI platforms ([Build system](dev/build-system.md)).
- **New-device template**: Clear layout and tests for building your own Micro-Manager adapter ([Template guide](dev/template.md)).

## Quickstart

First, install the driver (Windows) and copy the release zip into your Micro-Manager folder:
[Windows](user/install-windows.md) · [Linux](user/install-linux.md) · [macOS](user/install-macos.md).

=== "Micro-Manager GUI"

    1. Open Micro-Manager and go to *Devices → Hardware Configuration Wizard*.
    2. Expand **ZWOASI**, add **ZWOASI-Camera**, choose your camera, and save the `.cfg`.
    3. Increase *Tools → Options → Sequence buffer size* to **2048–4096 MB** (a full ASI6200 frame is 122 MB).
    4. Set **Gain = 0** and **Offset = 20** (avoiding clipping in dark regions), then click **Snap**.

    Full step-by-step screenshots → [Micro-Manager GUI](user/micro-manager.md).

=== "Python (pymmcore-plus)"

    Take a single 16-bit frame in Python:

    ```python
    --8<-- "examples/quickstart.py:snap"
    ```

    Full demo (sequences, cooling, safe shutdown) → [pymmcore-plus](user/pymmcore-plus.md).

Next: [Install on Windows](user/install-windows.md) / [Linux](user/install-linux.md) / [macOS](user/install-macos.md)
