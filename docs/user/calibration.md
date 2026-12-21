# Calibrate your camera

!!! summary "Do this"
    Put the lens cap on, then for each gain / offset you use:

    ```powershell
    pixi run example py-04 --mm "C:\Program Files\Micro-Manager-2.0" -- --frames 32 --roi 0 0 0 0 --gain 0 --offset 20 --out darks/gain0
    ```

    You get a per-pixel **offset map**, a **read-noise map**, a list of hot and
    noisy pixels and the capture conditions. No light source needed.
    The per-pixel **gain** needs flats as well (planned, below).

## What a calibration gives

Each pixel reports

$$
y = g\,n + o + \varepsilon, \qquad n \sim \operatorname{Poisson}(\text{photoelectrons}), \qquad \varepsilon \sim \mathcal{N}(0,\ \sigma^2)
$$

| Term | Meaning | Unit | From |
|---|---|---|---|
| $y$ | the pixel value | ADU | the image |
| $g$ | gain: ADU per photoelectron | ADU/e⁻ | flats (photon transfer) |
| $o$ | offset: the value with no light | ADU | darks |
| $\sigma^2$ | read-noise variance | ADU² | darks |

This is the EMVA 1288 photon-transfer model: darks give $o$ and $\sigma^2$ per pixel;
a series of evenly lit frames then gives $g$ from how the variance grows with
the mean.

## What you can do now: darks only

The [Dark calibration lesson](../dev/python/04-dark-calibration.md) captures a dark
stack through pymmcore-plus and reduces it frame by frame, so a full-frame
stack never sits in memory. Run it from the repository folder:

```bash
# Try it on the mock camera first
pixi run example py-04
# Real camera, lens cap on: 32 full-frame darks at gain 0 / offset 20
pixi run example py-04 --mm "C:\Program Files\Micro-Manager-2.0" -- --frames 32 --gain 0 --offset 20 --roi 0 0 0 0 --out darks/gain0
```

It writes, into the `--out` folder:

| File | Content |
|---|---|
| `offset.npy` | float32 (Y, X): mean dark value per pixel, ADU |
| `read_var.npy` | float32 (Y, X): temporal variance per pixel, ADU² |
| `hot_pixels.csv` | `y, x, offset_adu, sigma_adu, kind`: *hot* = offset above the median by more than 10 × the median read noise; *noisy* = σ above 5 × the median |
| `conditions.json` | camera, gain, offset, exposure, binning, ROI, sensor temperature, frame count, and the summary numbers (medians, hot / noisy counts, column-stripe statistics) |

![Three panels for gain 0 offset 20. Left: offset map, 202.5 to 202.9 ADU, a faint left-to-right gradient. Middle: read-noise map, 3.9 to 4.7 ADU, uniform. Right: histogram of per-pixel read noise on a log scale, median 3.83 ADU, with a long tail to 40 ADU](../assets/img/plots/calibration.png)

*Real 32-frame dark stack, ASI6200MM Pro, gain 0 / offset 20, bin 1, 10 ms,
cap on, cooler off, 35.5 °C, 2026-12-18 ([data](https://github.com/Oxford-Zeiss-Centre-of-Excellence/zwo-asi-microscopy/blob/main/tests/fixtures/asi6200mm/darks/cal_highest_dr.npz)).
The maps are 16 × 16 block means of the per-pixel maps.*

Measured the same way at each preset:

| Preset | Gain / offset | Median read noise (ADU) | ≈ e⁻ (ZWO's quoted figures, not measured) | Hot | Noisy | Column-mean SD (ADU) |
|---|---|---|---|---|---|---|
| Highest DR | 0 / 20 | 3.84 | 3.0 | 39 | 204 891 (0.33 %) | 0.07 |
| HCG | 100 / 50 | 4.43 | 1.1 | 74 | 400 824 (0.66 %) | 0.08 |
| ZWO LowestRN | 300 / 50 | 34.4 | 0.85 | 142 | 666 430 (1.1 %) | 0.39 |

The e⁻ column uses ZWO's quoted figures, not a measurement: about 0.78 e⁻/ADU
at gain 0 (51.4 ke⁻ full well over 16 bits) and gain in 0.1 dB steps, so
$\text{e}^-/\text{ADU} = 0.78 \times 10^{-\text{gain}/200}$. The SDK's `ElecPerADU` (0.078) matches this
at gain 200. Measure it with flats before you rely on it.

The *noisy* pixels are the long tail of the histogram (random telegraph
noise and similar); with 32 frames a pixel's σ is known to about ±13 %, so
the 5 × threshold is well clear of chance.

## What needs flats (planned)

A per-pixel gain map, and a measured e⁻/ADU, need evenly lit frames:

- 5–10 light levels, from a few percent of full scale to below saturation;
- the same exposure, gain, offset and binning as the darks;
- 16–32 frames per level, saved as (N, Y, X) stacks.

The capture is not part of this repository yet.

## The full fit

The full per-pixel fit, gain included, is done by `pysrx.camera.calibrate`
from the Oxford-ZEISS Centre of Excellence's pySRX library. pySRX is not
publicly released; it is available on enquiry to the
[Oxford-ZEISS Centre of Excellence](https://oxford-zeiss-centre-of-excellence.github.io/).

Indicative call:

```python
maps = calibrate(dark, flats, saturation=65535)
# dark:  (N, Y, X) uint16 stack
# flats: list of (N, Y, X) uint16 stacks, one per light level
# maps:  offset, read_var, gain  (each (Y, X))
```

Captures in that layout, (N, Y, X) uint16 stacks plus a JSON of the
conditions, can be fed to it as they are: add `--save-stack` to the example
and it also writes `stack.npy` (N, Y, X) next to `conditions.json`, streamed to
disk frame by frame. A full-frame bin-1 stack is 122 MB per frame.

Next: [Camera properties](properties.md)
