# Python 00: Hello world

!!! info "You'll learn / Needs"
    **You'll learn:** load the ZWOASI adapter into pymmcore-plus, snap one frame, print its shape and mean.
    **Needs:** [Start here](../index.md) done: `pixi run ci` has built the mock adapter into `build/<os>-mock/adapter`.

## The example

```python title="examples/python/00_hello.py"
--8<-- "examples/python/00_hello.py:example"
```

## Run it

```powershell
pixi run example py-00
```

Expected output on the mock SDK:

```text
ZWO ASI6200MM Pro
image: (6388, 9576) uint16 mean 27462.0
```

The mock reports itself as the ASI6200MM Pro and returns a test pattern, so
the mean is the pattern's, not a real image's. pymmcore-plus may also log
*Could not find a compatible Micro-Manager installation*: harmless here,
because `mm_path` is given.

## Step by step

1. **`CMMCorePlus(mm_path=mm_dir)`** creates a Micro-Manager core that looks
   for adapters in `mm_dir`. `pixi run example` passes the mock build folder;
   on a real set-up it is your Micro-Manager folder, which holds
   `mmgr_dal_ZWOASI.dll` (Windows) or `libmmgr_dal_ZWOASI.so.0` / `.dylib`
   and ZWO's `ASICamera2` library next to it.
2. **`loadDevice("Camera", "ZWOASI", "ZWOASI-Camera")`**: label, module,
   device. The label is yours; the other two are fixed.
3. **`initializeDevice`** opens the first camera the SDK finds and sets every
   mode explicitly ([Rule 10](../camera-rules.md#rule-10-set-everything-on-open)):
   RAW16, bin 1, full frame, gain 0, offset 20 on the ASI6200.
4. **`setCameraDevice`** makes it the camera that `snap` uses.
5. **`core.snap()`** exposes once and returns a numpy array, (height, width),
   `uint16` for RAW16.
6. **`unloadAllDevices()`** closes the camera. Always close: if the cooler
   is on, the adapter warms the sensor up first ([03 Cooling](03-cooling.md)).

## On the real camera

```powershell
pixi run example py-00 --mm "C:\Program Files\Micro-Manager-2.0"
```

The adapter has to be in that folder first ([Install on Windows](../../user/install-windows.md)).
With the cap on, expect a mean near 203 ADU (offset 20); a snap takes about 0.8 s.

Next: [01 Settings](01-settings.md)
