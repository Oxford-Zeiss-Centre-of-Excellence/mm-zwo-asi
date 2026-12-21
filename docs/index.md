# ZWO Cameras for Microscopy

A portable Micro-Manager device adapter for [ZWO ASI cameras](https://www.zwoastro.com/product-category/cameras/), and a [worked
template](dev/template.md) for adding new devices to Micro-Manager and pymmcore-plus.

Read only as far as you need; each layer links to the next.

## Pick your path

| You are… | Start here | In one line |
|---|---|---|
| A microscope user | Install: [Windows](user/install-windows.md) · [Linux](user/install-linux.md) · [macOS](user/install-macos.md) | Install the driver (Windows) and the adapter zip, then use it from Micro-Manager or Python. |
| A developer | [Developer guide](dev/index.md) | `pixi run ci` builds and tests everything against a mock camera. |
| Adding a new device | [Template guide](dev/template.md) | Which files to copy, in which order, and which tests come with them. |

## Features

- **Windows, Linux and macOS** from one CMake-presets + pixi build; CI builds and tests all three ([Building](dev/building.md)). macOS is not yet tested with a camera.
- **Micro-Manager GUI**: device `ZWOASI-Camera`, installs next to the official adapter ([Micro-Manager](user/micro-manager.md)).
- **pymmcore-plus**: snaps and sequences from Python, sequence length honoured ([pymmcore-plus](user/pymmcore-plus.md)).
- **Cooling** with a bounded warm-up on close, plus fan speed ([Cooling](user/cooling.md)).
- **Gain/offset presets** checked on real dark frames ([Presets](user/presets.md)).
- **Binning and ROI**: software and hardware bin; ROI aligned to the camera's steps and read back ([Camera properties](user/properties.md)).
- **Explicit speed modes**: `Hardware Bin`, row ROI, High Speed Mode only with RAW8 ([Camera facts](user/camera-facts.md#speed)).
- **Per-frame metadata**, including the SDK's dropped-frame count ([pymmcore-plus](user/pymmcore-plus.md#sequences-and-the-circular-buffer)).
- **Tested without hardware**: a mock SDK replays the real camera's measured behaviour ([Mock hardware/SDK](dev/mock-sdk.md)).
- **Pinned, reproducible dependencies**: `pixi.lock`, CMake presets, hash-checked SDK download ([Build system](dev/build-system.md)).
- **A template for new devices**: which files to copy and in which order ([Template guide](dev/template.md)).

## Quickstart

Snap a frame from Python (pymmcore-plus):

```python
--8<-- "examples/quickstart.py:snap"
```

- Unzip the release into the Micro-Manager folder first (install: [Windows](user/install-windows.md) · [Linux](user/install-linux.md) · [macOS](user/install-macos.md)).
- Full example: sequence, cooler, closing safely → [pymmcore-plus](user/pymmcore-plus.md).
- Prefer a GUI? [Micro-Manager GUI](user/micro-manager.md).

Next: [Install on Windows](user/install-windows.md) / [Linux](user/install-linux.md) / [macOS](user/install-macos.md)
