# pymmcore-plus

Use `pymmcore-plus` to control the camera from Python—snap single frames, record
sequences, manage cooling, and shut down safely.

## Run the full demo

This script connects to the camera, takes a snap, records a short 5-frame sequence,
turns on the cooler, reads the sensor temperature, and closes safely:

```powershell
pixi run -e test python examples/quickstart.py "C:\Program Files\Micro-Manager-2.0"
```

Make sure that folder contains `mmgr_dal_ZWOASI` and `ASICamera2` from the release
zip ([Install on Windows](install-windows.md)). To try it without a camera, build
the mock adapter once with `pixi run build` and run `pixi run example py-00`.

```python title="examples/quickstart.py"
--8<-- "examples/quickstart.py:quickstart"
```

- **Module name:** `ZWOASI`
- **Device name:** `ZWOASI-Camera`
- **Device interface:** `75` (matches `pymmcore 12.5.1.75` and release zips named `…-di75-…`).

## Sequences and the circular buffer

Before starting any sequence acquisition, increase the circular buffer size—the
default buffer holds only a few 122 MB full-frame images:

```python
core.setCircularBufferMemoryFootprint(4096)   # MB
```

Always drain frames from the buffer while the sequence is running (as shown in
the demo above), otherwise the buffer overflows. Every frame includes metadata
keys such as `ImageNumber` and `ZWOASI-SDKDroppedFrames` (the SDK's own count of
dropped frames; full list: [Per-frame metadata](../dev/python/api.md#per-frame-metadata)).

## Common recipes

=== "Faster readout (hardware bin)"

    ```python
    core.setProperty("Camera", "Hardware Bin", "on")
    core.setProperty("Camera", "Binning", 2)       # 2, 3, or 4
    ```

=== "Set an ROI and read back actual size"

    ```python
    core.setROI("Camera", 1000, 1000, 2000, 1000)  # x, y, width, height
    print(core.getROI("Camera"))                   # aligned to camera steps
    ```

=== "Safe shutdown with cooler warm-up"

    ```python
    # Default is 180 s; set to 0 only if you want immediate shut-off
    core.setProperty("Camera", "Cooler warm-up on close (s)", 180)
    core.unloadAllDevices()
    ```

## Learn more

| Goal | Guide |
|---|---|
| Change exposure, gain, ROI, and binning | [Python 01 Settings](../dev/python/01-settings.md) |
| Record sequences, check dropped frames, live view | [Python 02 Sequence](../dev/python/02-sequence.md) |
| Cool and warm up the sensor safely | [Python 03 Cooling](../dev/python/03-cooling.md) |
| Measure dark frames and hot pixels | [Python 04 Dark calibration](../dev/python/04-dark-calibration.md) |
| Look up every property, allowed values, and defaults | [Python API reference](../dev/python/api.md) |

Next: [Viewer](viewer.md)
