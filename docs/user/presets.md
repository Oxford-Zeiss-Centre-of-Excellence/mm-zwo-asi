# Presets (ASI6200MM Pro)

!!! summary "Read this first"
    | Use | Gain | Offset |
    |---|---|---|
    | Highest dynamic range | 0 | **20** |
    | Low read noise (HCG) | 100 | 50 |

    ZWO's own suggestions **clip** dark pixels to 0: HighestDR (gain 0 /
    offset 10) a few per frame, LowestRN (gain 300 / offset 50) about
    22 000 per frame. Use the two rows above instead. There is no "unity gain" preset: the camera is below
    1 e⁻/ADU even at gain 0.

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

ElecPerADU is 0.078 e⁻/ADU at gain 0 (reported by the SDK), so no gain
setting gives 1 e⁻/ADU.

The measured values are in `tests/fixtures/asi6200mm/presets.json`.

## Using a preset

```python
core.setProperty("Camera", "Gain", 0)
core.setProperty("Camera", "Offset", 20)
```

or in a Micro-Manager configuration group. Take calibration darks with the
**same gain, offset, binning and Hardware Bin setting** as the data:
hardware bin changes the dark level (see [Camera facts](camera-facts.md)).
