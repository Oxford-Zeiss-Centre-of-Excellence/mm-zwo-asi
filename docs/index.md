# mm-zwo-asi

A portable Micro-Manager device adapter for [ZWO ASI cameras](https://www.zwoastro.com/product-category/cameras/), and a worked
template for adding new devices to Micro-Manager and pymmcore-plus.

Read only as far as you need; each layer links to the next.

## Pick your path

| You are… | Start here | In one line |
|---|---|---|
| A microscope user | [User guide](user/index.md) | Install the driver (Windows) and the adapter zip, then use it from Micro-Manager or Python. |
| A developer | [Developer guide](dev/index.md) | `pixi run ci` builds and tests everything against a fake camera. |
| Adding a new device | [Template guide](dev/template.md) | Which files to copy, in which order, and which tests come with them. |

## Features

- **Windows, Linux and macOS** from one CMake-presets + pixi build; CI builds and tests all three ([Building](dev/building.md)). macOS is not yet tested with a camera.
- **Micro-Manager GUI**: device `ZWOASI-Camera`, installs next to the official adapter ([Micro-Manager](user/micro-manager.md)).
- **pymmcore-plus**: snaps and sequences from Python, sequence length honoured ([pymmcore-plus](user/pymmcore-plus.md)).
- **Cooling** with a bounded warm-up on close, plus fan speed ([Cooling](user/cooling.md)).
- **Gain/offset presets** checked on real dark frames ([Presets](user/presets.md)).
- **Binning and ROI**: software and hardware bin; ROI aligned to the camera's steps and read back ([Properties](user/properties.md)).
- **Explicit speed modes**: `Hardware Bin`, row ROI, High Speed Mode only with RAW8 ([Camera facts](user/camera-facts.md#speed)).
- **Per-frame metadata**, including the SDK's dropped-frame count ([pymmcore-plus](user/pymmcore-plus.md#sequences-and-the-circular-buffer)).
- **Tested without hardware**: a fake SDK replays the real camera's measured behaviour ([Fake SDK](dev/fake-sdk.md)).
- **Pinned, reproducible dependencies**: `pixi.lock`, CMake presets, hash-checked SDK download ([Build system](dev/build-system.md)).
- **A template for new devices**: which files to copy and in which order ([Template guide](dev/template.md)).
- Not yet: EFW filter wheel, Raspberry Pi ([Roadmap](dev/roadmap.md)).

## Quickstart

Already have Micro-Manager or pymmcore-plus? Unzip the release into the
Micro-Manager folder and follow [pymmcore-plus](user/pymmcore-plus.md) for a
first snap in Python, or [Micro-Manager GUI](user/micro-manager.md).

## Repository and licence

Source, issues and releases:
[GitHub](https://github.com/Oxford-Zeiss-Centre-of-Excellence/mm-zwo-asi).
BSD-3-Clause; the ZWO SDK is redistributed under its own licence
(`third_party/ZWO_SDK_LICENSE.txt`).
