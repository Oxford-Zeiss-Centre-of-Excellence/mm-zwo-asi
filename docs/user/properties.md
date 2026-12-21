# Camera properties

Open *Devices → Device Property Browser* in Micro-Manager. Every
`Camera-…` row is a property of the adapter. These are the ones you set for
an experiment:

| Task | Set | See |
|---|---|---|
| exposure | `Exposure` (ms, µs resolution) | |
| gain and offset | `Gain` and `Offset` from a preset; the camera opens at gain 0 / offset 20 | [Presets](presets.md) |
| faster frames | `Hardware Bin` `on` with `Binning` 2–4, or fewer rows (ROI); `High Speed Mode` only with `PixelType` `RAW8` | [Camera facts](camera-facts.md#speed) |
| 8 or 16 bits | `PixelType` `RAW16` (default) or `RAW8` | |
| cooling | `Target Temperature`, then `Cooler Switch` `on`; `Anti-dew Switch` `on` below the dew point | [Cooling](cooling.md) |
| safe shutdown (warm-up) | `Cooler warm-up on close (s)`: 180 s by default; set to 0 to switch the cooler off immediately | [Cooling](cooling.md) |
| orientation | `Flip`: `none`, `horz`, `vert`, `both`; the ROI follows the flipped image | |
| several cameras | `Camera` (only in the Hardware Configuration Wizard): which one to open; `SerialNumber` tells identical models apart | [Micro-Manager GUI](micro-manager.md#3-choose-which-camera) |

Read-only rows tell you about the camera and the run: `CameraName`,
`BitDepth` (the sensor's ADC bits: 16 on the ASI6200), `CCDTemperature`,
`Cooler Power Percentage`, `DroppedFrames`, `USB Host` (should say `USB3`),
and ZWO's suggested `Preset …` values. `Preset Offset HighestDR` (10) clips
dark pixels at gain 0; use 20.

The adapter creates only the properties the connected camera supports, with
the camera's own limits. Every property, its values, default and SDK
control: [Python API reference](../dev/python/api.md#properties).

Next: [Troubleshooting](troubleshooting.md)
