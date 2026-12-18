# Python 01: Settings

!!! info "You'll learn / Needs"
    **You'll learn:** exposure, a gain/offset preset, binning then ROI, reading back the ROI the camera applied, and hardware binning.
    **Needs:** [00 Hello world](00-hello.md).

## The example

```python title="examples/python/01_settings.py"
--8<-- "examples/python/01_settings.py:example"
```

## Run it

```powershell
pixi run example py-01
```

Expected output on the mock SDK:

```text
exposure: 20.0 ms
after opening: gain 0 offset 20
HCG preset:    gain 100 offset 50
bin 2 full frame: [0, 0, 4784, 3194]
ROI requested:    (1001, 501, 2003, 1001)
ROI applied:      [1002, 502, 2000, 1000]
image: (1000, 2000)
hardware bin 3: [0, 0, 3176, 2128]
```

## Step by step

**Exposure** is in milliseconds, with microsecond resolution:

```python
--8<-- "examples/python/01_settings.py:exposure"
```

**Gain and offset come as a pair.** The camera opens at the *highest dynamic
range* preset, gain 0 / offset 20. Gain 100 / offset 50 is the
high-conversion-gain preset, for low read noise. Change both together: a
higher gain with the same offset can clip dark pixels to 0
([Presets](../../user/presets.md)).

```python
--8<-- "examples/python/01_settings.py:preset"
```

**Binning first, then the ROI.** Setting `Binning` resets the ROI to the full
frame at the new bin, so set the ROI afterwards. The ROI is in binned pixels.
The camera needs a width that is a multiple of 8, a height that is a multiple
of 2 and an even start, so the adapter moves the request inward to the
nearest legal ROI. **Always read back** with `getROI()`; the image has the
applied size, not the requested one
([Rule 1](../camera-rules.md#rule-1-binning-first-align-read-back)).

```python
--8<-- "examples/python/01_settings.py:roi"
```

**Hardware bin** bins on the sensor, which is several times faster than the
default software bin (13 fps at bin 2 instead of 3.2; see
[Camera facts](../../user/camera-facts.md#speed)), at the cost of more noise
and a different dark level. On the ASI6200 the full width at hardware bin 3
shows a bright stripe, so the adapter limits it to 3176
([Rule 9](../camera-rules.md#rule-9-hardware-bin-quirks)).

```python
--8<-- "examples/python/01_settings.py:hwbin"
```

Take darks with the same gain, offset, binning and *Hardware Bin* as your data.

## On the real camera

```powershell
pixi run example py-01 --mm "C:\Program Files\Micro-Manager-2.0"
```

The output is the same; the property values are read from the camera. Every
property, its values and default: [Python API reference](api.md#properties).

Next: [02 Sequence](02-sequence.md)
