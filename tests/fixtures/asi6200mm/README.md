# ASI6200MM Pro fixtures

Captured 2026-12-18 from the loaned ZWO ASI6200MM Pro (SDK 1.42, Windows,
USB3, lens cap on) with `pixi run -e hw capture-fixtures` and
`tools/phase0/speed_matrix.py`. `hwbin_quirks.json` and the `validation`
block of `presets.json` were added by hand from real frames.

The schema is in [`../README.md`](../README.md). The bin-1 and bin-2 `.npy`
darks are git-ignored because of their size; the fake SDK only needs
`darks/summary.json`.

Run the fake SDK against these files with:

```
ZWO_FAKE_FIXTURE=tests/fixtures/asi6200mm pixi run -e test pytest tests/python
```

Key measurements (details in `docs/user/camera-facts.md`):

| What | Value |
|---|---|
| Full frame | 9576 x 6388, 16-bit, 122 MB |
| Video rate, software bin 1–4 | ~3.2 fps (readout-limited) |
| Video rate, HardwareBin bin 2 / 4 | 13.1 / 12.4 fps |
| HardwareBin bin 3 | 29 fps; width limited to 3176 (edge stripe) |
| 1000 rows, bin 1 | 20 fps |
| RAW16 + HighSpeedMode | no frames at bin 1 / 3 |
| First frame after start | 0.75–1.1 s (software bin), 0.15–0.25 s (hardware bin) |
| Cooling | ΔT ≈ 27 °C at 100 % power |
| Dark, gain 0, offset 20 | mean 202.7, no zero pixels |
