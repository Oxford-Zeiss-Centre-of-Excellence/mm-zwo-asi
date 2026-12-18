# Troubleshooting

!!! summary "Read this first"
    Most problems are one of: another program has the camera open, the
    circular buffer is too small, the 12 V supply is unplugged (no cooling),
    or on Linux `usbfs_memory_mb` is 16.

| Symptom | Cause | Fix |
|---|---|---|
| *ZWOASI* not in the device list | adapter not in the Micro-Manager folder, or interface mismatch | copy all files from the zip; the zip's `di75` must match Micro-Manager's device interface |
| `Camera` shows *no ASI camera connected* | driver missing (Windows), udev rule missing (Linux), cable, or another program has it | `pixi run install-driver-check`; close ASIStudio / SharpCap / other Micro-Manager |
| Windows: device shows a yellow mark | driver not installed | `pixi run install-driver` |
| Linux: frames time out or drop | `usbfs_memory_mb` = 16 | [Install on Linux](install-linux.md) |
| Sequence stops after ~2 frames, "buffer overflow" | circular buffer too small for 122 MB frames | `setCircularBufferMemoryFootprint(4096)` or Micro-Manager *Tools → Options* |
| "High Speed Mode is RAW8-only" | High Speed Mode with RAW16 | switch to RAW8 first, or leave it off |
| "binning … not supported" or ROI smaller than asked | ROI alignment (width × 8, height × 2) or hardware bin 3 width limit | read back with `getROI` |
| Cooler power at 100 %, target not reached | target more than ~27 °C below ambient | target = ambient − 20 °C ([Cooling](cooling.md)) |
| No cooling at all | 12 V supply not plugged in | plug it in; `Cooler Power Percentage` should rise |
| Closing Micro-Manager takes up to 3 minutes | cooler warm-up on close | set `Cooler warm-up on close (s)` lower, or 0 |
| Dark frames contain zeros | offset too low for the gain | [Presets](presets.md) |
| macOS: "cannot be opened" | quarantine flag | `xattr -d com.apple.quarantine <files>` |

Logs: Micro-Manager's *CoreLog* contains every adapter message, including SDK
error names (`ZWO SDK error: ASI_ERROR_TIMEOUT`, …).

Next: [Developer guide](../dev/index.md)
