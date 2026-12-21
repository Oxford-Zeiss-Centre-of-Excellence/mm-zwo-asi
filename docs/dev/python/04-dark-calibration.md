# Python 04: Dark calibration

!!! info "You'll learn / Needs"
    **You'll learn:** to stream a dark stack through pymmcore-plus into per-pixel
    offset and read-noise maps without holding the stack in memory, and to flag
    hot and noisy pixels.
    **Needs:** [03 Cooling](03-cooling.md) (or at least [00 Hello world](00-hello.md));
    numpy.

## The example

```python title="examples/python/04_dark_calibration.py (the core of it)"
--8<-- "examples/python/04_dark_calibration.py:setup"

--8<-- "examples/python/04_dark_calibration.py:stack"
```

The whole file adds argument parsing and writes the results:
[`examples/python/04_dark_calibration.py`](https://github.com/Oxford-Zeiss-Centre-of-Excellence/zwo-asi-microscopy/blob/main/examples/python/04_dark_calibration.py).

## Run it

```powershell
pixi run example py-04
```

On the mock SDK the example task sets `ZWO_MOCK_CAP=1` (lens cap on), so every
frame is a dark frame with the per-pixel pattern measured on the real camera.
Expected output (16 frames, 512 × 512 ROI):

```text
16 frames 512x512, gain 0 / offset 20
offset (median) 202.19 ADU, read noise (median) 3.834 ADU
hot 1, noisy 1722, column std 0.058 ADU
wrote conditions.json, hot_pixels.csv, offset.npy, read_var.npy
```

The files are in `build/dark-calibration/`.

## Step by step

**1. Settings first.** The [setup](#the-example) block sets a circular buffer
large enough for the whole sequence (4 GB holds 33 full frames), RAW16, the
gain and offset to calibrate, the exposure and the ROI. A calibration only
applies to the settings it was taken with: gain, offset, binning,
*Hardware Bin* and exposure.

**2. Stream, don't stack.** `dark_stack` starts a finite sequence and pops each
frame as it arrives. Each frame goes straight into a running mean and variance
(Welford's method, float64):

```python
--8<-- "examples/python/04_dark_calibration.py:welford"
```

Memory stays at two float64 maps (about 1 GB at full frame), whatever the
number of frames. Summing x and x² instead loses precision at a 500 ADU level;
Welford does not.

**3. Maps.** The mean is the offset map, the variance the read-noise map:

```python
--8<-- "examples/python/04_dark_calibration.py:maps"
```

**4. Hot, noisy, stripes.** Thresholds are relative to the medians, so they
work at any gain:

```python
--8<-- "examples/python/04_dark_calibration.py:classify"
```

## On the real camera

Put the lens cap on, then:

```powershell
pixi run example py-04 --mm "C:\Program Files\Micro-Manager-2.0" -- --frames 32 --roi 0 0 0 0 --out darks/gain0
```

`--roi 0 0 0 0` means full frame (about 90 s for 32 frames at 3 fps plus
the reduction). Check the median offset first: with the cap on it sits at
about 10 ADU per offset step (202.7 ADU at offset 20). Far above that means
light is getting in. Results from the ASI6200MM Pro, and what still needs
flats: [Calibrate your camera](../../user/calibration.md).

Add `--save-stack` to keep the raw (N, Y, X) stack as `stack.npy` for a full
fit later.

Next: [Python API reference](api.md)
