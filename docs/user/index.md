# User guide

!!! summary "Read this first"
    - **Windows:** run `pixi run install-driver` (or install ZWO's driver yourself),
      then unzip `mm-zwo-asi-<version>-di75-win-64.zip` into your Micro-Manager
      folder. The device is **ZWOASI → ZWOASI-Camera**.
    - **Linux / macOS:** there is no driver. Linux needs ZWO's udev rule and
      `usbfs_memory_mb ≥ 200`; both need libusb.
    - Before a sequence, set the circular buffer to 2–4 GB.
    - Keep Micro-Manager open while the camera is cooled: closing it switches the cooler off.
    - Gain 0 needs offset ≥ 20.
    - The five camera facts that matter most: [Camera facts](camera-facts.md).

## Install

| OS | Page |
|---|---|
| Windows x64 | [Install on Windows](install-windows.md) |
| Linux x64 | [Install on Linux](install-linux.md) |
| macOS arm64 (best-effort, untested with a camera) | [Install on macOS](install-macos.md) |

## Use

- [Micro-Manager GUI](micro-manager.md): hardware configuration wizard, first snap.
- [pymmcore-plus](pymmcore-plus.md): Python, sequences, buffer size.

## Reference

- [Camera facts](camera-facts.md): measured speed, binning, darks, the quirks.
- [Properties](properties.md): every property the adapter exposes.
- [Presets](presets.md): gain/offset choices for the ASI6200.
- [Cooling](cooling.md): targets, power, warm-up on close.
- [Troubleshooting](troubleshooting.md).
