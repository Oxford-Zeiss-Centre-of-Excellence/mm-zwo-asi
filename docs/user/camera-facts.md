# Camera facts (ASI6200MM Pro)

!!! summary "Five things worth knowing first"
    1. **One full-frame image is 122 MB.** Increase Micro-Manager's circular buffer to **2–4 GB** ([Sensor](#sensor), [buffer setup](pymmcore-plus.md#sequences-and-the-circular-buffer)).
    2. **Want faster frame rates?** Turn on `Hardware Bin` or crop to fewer rows (ROI). Software binning does **not** speed up readout ([Speed](#speed)).
    3. **High Speed Mode works with RAW8 only** ([Handled camera limits](#quirks-the-adapter-handles)).
    4. **Cooling reaches about ambient − 27 °C**, and closing the camera turns cooling off ([Cooling](cooling.md)).
    5. **Use Offset ≥ 20 at Gain 0** so dark pixels are not clipped to pure black ([Dark level](#dark-level-and-noise-gain-0-10-ms), [Presets](presets.md)).

All measurements below were taken on an ASI6200MM Pro on 2026-12-18 (USB3,
SDK 1.42, lens cap on). [Raw data](https://github.com/Oxford-Zeiss-Centre-of-Excellence/zwo-asi-microscopy/tree/main/tests/fixtures/asi6200mm).

## Sensor

| | |
|---|---|
| Pixels | 9576 × 6388, 3.76 µm |
| ADC | 16 bit (no bit shift needed) |
| Gain | 0–700 (0.1 dB units); 100 is the high-conversion-gain switch point |
| e⁻/ADU at gain 0 | 0.078 (SDK `ElecPerADU`) |
| Pixel formats | RAW8, RAW16 |
| Trigger | none (not a trigger camera) |

## Speed

**Takeaway:** Frame rate scales with the number of **rows read from the sensor**.
Software binning runs *after* reading the whole sensor, so it shrinks file size
but does not make acquisition faster.

Video mode, 1 ms exposure, USB traffic 100:

![Horizontal bar chart of frame rate by mode: hardware bin 3 26.6 fps, 1000 rows 20.2, hardware bin 2 13.1, hardware bin 4 12.4, RAW8 with High Speed Mode 6.1, RAW8 3.5, software bin 1 to 4 about 3.2 to 3.3 fps; RAW16 with High Speed Mode at bin 1 and 3 times out](../assets/img/plots/speed.png){ width="400" }

*Measured on the ASI6200MM Pro, 2026-12-18, 15 frames per mode
([data](https://github.com/Oxford-Zeiss-Centre-of-Excellence/zwo-asi-microscopy/blob/main/tests/fixtures/asi6200mm/speed_matrix.json); hardware bin 3 at the 3176-pixel
width the adapter uses: [data](https://github.com/Oxford-Zeiss-Centre-of-Excellence/zwo-asi-microscopy/blob/main/tests/fixtures/asi6200mm/hwbin_quirks.json)).*


| Mode | Frame | Rate |
|---|---|---|
| Software bin 1 | 9576 × 6388 | 3.3 fps (400 MB/s) |
| Software bin 2 / 3 / 4 | | 3.2 fps — **no faster** |
| Hardware bin 2 | 4784 × 3194 | 13.1 fps |
| Hardware bin 3 | 3176 × 2128 (limited) | 26.6 fps |
| Hardware bin 4 | 2392 × 1596 | 12.4 fps |
| 1000 rows, bin 1 | 9576 × 1000 | 20 fps |
| RAW8 full frame | | 3.5 fps; 6.1 fps with High Speed Mode |
| RAW16 + High Speed Mode | bin 1 / 3 | **no frames** (time-outs) |

Software binning happens after a full readout, so it reduces data, not
readout time. The rate scales with the number of rows read.

First frame after starting a sequence: 0.75–1.1 s (software bin),
0.15–0.25 s (hardware bin). A snap takes about 0.8 s at bin 1.

USB traffic matters: at the SDK default (50) the full-frame rate halves. The
adapter sets it to the maximum on USB3.

**Saving needs fast storage.** Full frames at 3.3 fps are about 400 MB/s, and
the disk has to keep up. On a 130 MB/s disk you save about 1 frame per second;
the circular buffer only buys time (4 GB ≈ 33 full frames), then frames are
lost. Use a larger buffer for short bursts, an ROI or hardware binning to
reduce the data, or a fast NVMe drive that sustains ≥ 400 MB/s.

## Dark level and noise (gain 0, 10 ms)

| Mode | Offset | Level (ADU) | Noise σ (ADU) |
|---|---|---|---|
| Software bin 1 | 20 | 202.7 | 4.7 |
| Software bin 3 | 20 | 202 (median) | 1.6 |
| Hardware bin 2 | 20 | 112 (median) | 7.4 |
| Hardware bin 3 | 20 | 112 (median) | 8.9 |
| High Speed Mode (RAW16, bin 2/4) | 10 | 98.5 (vs 102.3) | |

Offset adds about 10 ADU per step in software bin, much less in hardware bin.

## Quirks the adapter handles

| Quirk | What the adapter does |
|---|---|
| Hardware bin 3: a ~24 600 ADU stripe in binned columns 3184–3191 | limits the width to 3176 at hardware bin 3 |
| The SDK silently moves the ROI start (1592 → 1589 at hardware bin 3) | reads the ROI back; `getROI` shows what was applied |
| RAW16 + High Speed Mode gives no frames | refuses the combination; RAW16 turns it off |
| The camera keeps the last session's settings (e.g. RAW8 + High Speed Mode) | sets every mode when it opens |
| Closing the camera switches the cooler off | ramps the target up first ([Cooling](cooling.md)) |
| First temperature reading after opening is 0.0 °C | waits up to 1.5 s for a real reading |
| Offset 10 at gain 0 clips random dark pixels to 0 | recommends offset 20 ([Presets](presets.md)) |
| ZWO's LowestRN preset (gain 300 / offset 50) clips ~22 000 pixels per frame | not recommended; even offset 100 leaves ~200 |

Next: [Presets](presets.md)
