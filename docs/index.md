# mm-zwo-asi

A portable Micro-Manager device adapter for ZWO ASI cameras, and a worked
template for adding new devices to Micro-Manager and pymmcore-plus.

Read only as far as you need; each layer links to the next.

## Pick your path

| You are… | Start here | In one line |
|---|---|---|
| A microscope user | [User guide](user/index.md) | Install the driver (Windows) and the adapter zip, then use it from Micro-Manager or Python. |
| A developer | [Developer guide](dev/index.md) | `pixi run ci` builds and tests everything against a fake camera. |
| Adding a new device | [Template guide](dev/template.md) | Which files to copy, in which order, and which tests come with them. |

## Quickstart

Already have Micro-Manager or pymmcore-plus? Unzip the release into the
Micro-Manager folder and follow [pymmcore-plus](user/pymmcore-plus.md) for a
first snap in Python, or [Micro-Manager GUI](user/micro-manager.md).

## Repository and licence

Source, issues and releases:
[GitHub](https://github.com/Oxford-Zeiss-Centre-of-Excellence/mm-zwo-asi).
BSD-3-Clause; the ZWO SDK is redistributed under its own licence
(`third_party/ZWO_SDK_LICENSE.txt`).
