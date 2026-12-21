# Troubleshooting

!!! summary "Most common fixes"
    Most issues come down to one of four things: **another program has the
    camera open**, the **circular buffer is too small**, the **12 V power supply
    is unplugged** (no cooling), or on Linux **`usbfs_memory_mb` is still 16**.

| Symptom | Likely cause | Fix |
|---|---|---|
| `Camera` shows *no ASI camera connected* | another program is using it, missing driver (Windows), missing udev rule (Linux), or cable issue | close ASIStudio / SharpCap / other Micro-Manager windows; on Windows run `pixi run install-driver-check` or reinstall the driver |
| Sequence stops after ~2 frames with "buffer overflow" | circular buffer too small for 122 MB full-frame images | set `setCircularBufferMemoryFootprint(4096)` or raise *Tools → Options → Sequence buffer size* |
| No cooling at all | external 12 V supply not plugged in | plug in the 12 V / 3 A supply; `Cooler Power Percentage` should rise |
| Cooler power at 100 %, target not reached | target is more than ~27 °C below ambient | set target to **ambient − 20 °C** ([Cooling](cooling.md)) |
| Closing Micro-Manager takes up to 3 minutes | automatic cooler warm-up on close | lower `Cooler warm-up on close (s)`, or set it to `0` |
| *ZWOASI* missing from the device list | adapter not copied into Micro-Manager folder, or interface version mismatch | copy all files from the zip; confirm `di75` matches Micro-Manager's device interface (*Help → About*) |
| Windows: device shows a yellow warning mark | camera driver not installed | install ZWO's **ASI Cameras driver** (or run `pixi run install-driver`) |
| Linux: frames time out or drop | `usbfs_memory_mb` is still 16 | follow step 1 of [Install on Linux](install-linux.md) |
| "High Speed Mode is RAW8-only" | High Speed Mode turned on while using RAW16 | switch `PixelType` to `RAW8` first, or leave High Speed Mode off |
| "binning … not supported" or ROI smaller than requested | ROI alignment (width × 8, height × 2) or hardware bin 3 width limit | read back the applied size with `getROI` |
| Dark frames contain pure-zero (0) pixels | offset too low for the selected gain | use a recommended [preset](presets.md) (e.g. Gain 0 / Offset 20) |
| macOS: "cannot be opened" | macOS quarantine flag | run `xattr -d com.apple.quarantine <files>` |
| Linux / macOS: a Python script finishes, then aborts with `FATAL: exception not rethrown` | Micro-Manager was still sending an event to Python as Python shut down (more likely on a busy computer) | after `unloadAllDevices()`, end your script with `pymmcore.CMMCore.registerCallback(core, None)`, as the examples do |

**Logs:** Micro-Manager's *CoreLog* records every adapter message, including SDK
error names (for example `ZWO SDK error: ASI_ERROR_TIMEOUT`).

Next: [Developer guide](../dev/index.md)
