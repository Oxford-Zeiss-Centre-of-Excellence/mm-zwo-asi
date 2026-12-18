# Camera properties

!!! summary "Read this first"
    Standard names (*Exposure*, *Binning*, *PixelType*, *Gain*, *Offset*,
    *CCDTemperature*) behave as in every Micro-Manager camera. The ZWO extras
    that matter most: **Hardware Bin**, **High Speed Mode** (RAW8 only),
    **Target Temperature** / **Cooler Switch**, **Cooler warm-up on close (s)**.

Only properties the connected camera supports are created (from
`ASIGetControlCaps`). Limits come from the camera.

## Identity (read-only)

| Property | Example (ASI6200MM Pro) |
|---|---|
| `Camera` (pre-init) | `0: ZWO ASI6200MM Pro` — which camera to open |
| `CameraName` | `ZWO ASI6200MM Pro` |
| `CameraID` | `0` |
| `SDKVersion` | `1, 42, 0, 0` |
| `USB Host` | `USB3` / `USB2` |
| `BitDepth` | `16` — the sensor's ADC bits (`CameraInfo.BitDepth`), not the container |
| `PixelSize (um)` | `3.76` |
| `usbfs_memory_mb` | Linux only; should be ≥ 200 |
| `DroppedFrames` | `ASIGetDroppedFrames` since the last start |

## Image

| Property | Values | Notes |
|---|---|---|
| `Exposure` | ms, µs resolution | 1.234 ms stays 1.234 |
| `Binning` | 1–4 | Changing it resets the ROI to the full frame at the new bin |
| `PixelType` | `RAW16`, `RAW8` (+ `RAW<n>` on < 16-bit sensors) | `RAW<n>` is RAW16 shifted to the sensor's bit depth |
| `Flip` | `none`, `horz`, `vert`, `both` | ROI coordinates follow the flipped image |
| `Hardware Bin` | `on` / `off` | Bins on the sensor: much faster, noisier, different dark level. At bin 3 the width is limited to 3176 |
| `High Speed Mode` | `on` / `off` | **RAW8 only**; switching to RAW16 turns it off |
| `TriggerMode` | `internal` (+ trigger modes on trigger cameras) | The ASI6200 is not a trigger camera |

## Gain and offset

| Property | ASI6200 range | Notes |
|---|---|---|
| `Gain` | 0–700 (default 200) | 100 = high-conversion-gain switch point |
| `Offset` | 0–200 (default 1) | ~10 ADU per step at gain 0; use ≥ 20 at gain 0 |
| `Preset Gain LowestRN`, `Preset Offset LowestRN`, `Preset Offset HighestDR` | read-only | ZWO's own suggestions (`ASIGetGainOffset`). HighestDR's offset 10 clips; see [Presets](presets.md) |
| `USBTraffic`, `USBTraffic Auto` | 40–100 | USB bandwidth share |
| `Gamma` | | Only affects 8-bit output |

## Cooling and fan

| Property | Notes |
|---|---|
| `Cooler Switch` | `on` / `off` |
| `Target Temperature` | °C |
| `CCDTemperature` | read-only, °C |
| `Cooler Power Percentage` | read-only; stay below ~90 % for stable regulation |
| `Cooler warm-up on close (s)` | default 180; 0 = switch off at once. See [Cooling](cooling.md) |
| `Anti-dew Switch` | window heater |
| `Fan` | speed 0–255 on cameras with fan speed control (ASI6200), else `on`/`off` |
| `Power LED Brightness` | 0–255 |

Colour cameras also get `White Balance Red/Blue` and `White Balance Auto`.
