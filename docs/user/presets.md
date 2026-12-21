# Presets (ASI6200MM Pro)

!!! summary "Recommended settings"
    | Goal | Gain | Offset |
    |---|---|---|
    | Highest dynamic range | 0 | **20** |
    | Low read noise (HCG) | 100 | 50 |

    **What is Offset?** It is a small baseline added to every pixel so faint background
    noise stays above zero. If Offset is too low, very dark pixels get **clipped** to
    pure black (0), permanently losing subtle signal details.

    ZWO's own suggestions clip dark pixels to 0: HighestDR (gain 0 / offset 10) clips
    a few pixels per frame, and LowestRN (gain 300 / offset 50) clips about 22 000 per
    frame. Use the two recommended rows above instead. There is no "unity gain" preset
    yet because e⁻/ADU has not been measured with flat frames (see [Calibrate your camera](calibration.md)).

## How the offsets were chosen

Dark frames, gain 0, bin 1, 10 ms, RAW16, cap on, 3 frames each
(2026-12-18):

| Offset | Mean (ADU) | Min (ADU) | Pixels at 0 per frame |
|---|---|---|---|
| 10 | 102.7 | 0 | 7–10, random positions |
| 15 | 152.7 | 53 | 0 |
| **20** | **202.7** | **94** | **0** |
| 30 | 302.7 | 179 | 0 |

Offset changes the level by about 10 ADU per step. At offset 10 a random low
tail (about 16 000 pixels per frame below 60 ADU) reaches 0. Offset 20 leaves
a 94 ADU margin.

At gain 100 / offset 50 the darks have mean 503, minimum 320 and standard
deviation 6.0 ADU (full frame): no clipping.

## What the darks look like

Real dark frames from the ASI6200MM Pro, 2026-12-18: bin 1, RAW16, 10 ms,
lens cap on, cooler off, sensor at 35.5 °C. One frame per preset; the 0/10 row
is ZWO's HighestDR offset, to show what clipping looks like.

![Dark frames for four presets. Top row: whole frame (8 x 8 block mean) on one shared grey scale, so the offset steps show: gain 0 offset 20 at 203 ADU, gain 100 offset 50 at 503, gain 300 offset 50 at 510 with 22 552 zero pixels marked red across the frame, gain 0 offset 10 at 103 with one zero pixel. Bottom row: 256 x 256 centre crops at 1:1 with their own contrast; only the gain 300 crop has zero pixels (24)](../assets/img/plots/dark_frames.png)

*Real dark frames, ASI6200MM Pro, 2026-12-18 ([data](https://github.com/Oxford-Zeiss-Centre-of-Excellence/zwo-asi-microscopy/tree/main/tests/fixtures/asi6200mm/darks)). Top: whole frame, 8 × 8 block mean, one linear grey scale
for all four. Bottom: centre 256 × 256 at 1:1, each stretched from its 1st to
99.9th percentile. Red: pixels at 0.*

![Histograms of the four dark frames on a log scale with a red line at 0 ADU: the gain 0 and gain 100 histograms end far above 0; the gain 300 histogram is wide and reaches 0 with 22 552 pixels; the offset 10 histogram just reaches 0 with one pixel](../assets/img/plots/dark_hist.png)

*Full-frame histograms of the same frames, 1-ADU bins, same x-range; the red line is 0 ADU.*

| Preset | Gain / offset | Mean ± SD (ADU) | Min (ADU) | Pixels at 0 |
|---|---|---|---|---|
| Highest DR | 0 / 20 | 202.7 ± 4.7 | 97 | 0 |
| HCG | 100 / 50 | 502.9 ± 6.0 | 356 | 0 |
| ZWO LowestRN | 300 / 50 | 509.6 ± 50.9 | 0 | 22 552 |
| ZWO HighestDR offset | 0 / 10 | 102.7 ± 4.7 | 0 | 1 |

At 0/10 the warm sensor clipped one pixel this time (7–10 per frame in the
cooled run above): the low tail touches 0 at random, which is enough reason to
use offset 20.

A 10 s dark at gain 100 / offset 50 shows hot pixels (1 768 above 1000 ADU, 37
saturated) but no amplifier glow: the corner means are within 1 ADU of the centre.

![256 x 256 centre crop of a 10 s dark at gain 100 offset 50: uniform noise with scattered single bright hot pixels and no glow](../assets/img/plots/dark_long.png){ width="400" }

*Real 10 s dark, ASI6200MM Pro, 2026-12-18, cap on, cooler off, 35.3 °C;
centre 256 × 256 at 1:1, 1st–99.9th percentile stretch.*

For per-pixel offset and read-noise maps from a dark stack, see
[Calibrate your camera](calibration.md).

## Why not ZWO's LowestRN (gain 300 / offset 50)

At gain 300 the dark noise is much larger, and offset 50 is too low. Full-frame
darks, 10 ms, cap on:

| Offset at gain 300 | Pixels at 0 per frame (approx.) |
|---|---|
| 50 (ZWO's value) | 22 000 |
| 60 | 9 700 |
| 70 | 4 000 |
| 80 | 1 560 |
| 100 | 200 (std 51 ADU) |

Gain 100 is the high-conversion-gain switch point, so it already gives most
of the read-noise benefit without the clipping.

The SDK reports ElecPerADU = 0.078 e⁻/ADU but not at which gain. Applied to the
measured read noise it gives 0.3 e⁻ at gain 0, far below ZWO's published
figures, so treat it as unverified until e⁻/ADU is measured with flats.

The measured values: [data](https://github.com/Oxford-Zeiss-Centre-of-Excellence/zwo-asi-microscopy/blob/main/tests/fixtures/asi6200mm/presets.json).

## Using a preset

```python
core.setProperty("Camera", "Gain", 0)
core.setProperty("Camera", "Offset", 20)
```

or in a Micro-Manager configuration group. Take calibration darks with the
**same gain, offset, binning and Hardware Bin setting** as the data:
hardware bin changes the dark level (see [Camera facts](camera-facts.md)).

Next: [Cooling](cooling.md)
