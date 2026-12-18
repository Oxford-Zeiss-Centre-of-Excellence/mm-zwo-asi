# Viewer

Start the viewer from the repository folder, with the Micro-Manager folder
that holds the adapter:

```powershell
pixi run -e gui viewer "C:\Program Files\Micro-Manager-2.0"
```

Without an argument it uses the folder that `mmcore find` reports. Without a
camera, run `pixi run build` once and pass the mock build instead:
`pixi run -e gui viewer build/win-mock/adapter`.

The viewer is a small window built from
[pymmcore-widgets](https://pymmcore-plus.github.io/pymmcore-widgets/):
live view and the camera settings, no acquisition engine. For experiments
use [Micro-Manager](micro-manager.md) or a [pymmcore-plus](pymmcore-plus.md)
script. The first `pixi run -e gui` downloads Qt, which takes a while.

## Camera tab

![Viewer on the ASI6200MM Pro with the lens cap on: a dark frame, and the Camera tab with Snap, Live, exposure, gain/offset presets, readout and cooler](../assets/img/viewer/viewer-real-main.png)

ASI6200MM Pro with the lens cap on: the image is a dark frame.

| Control | Does |
|---|---|
| **Snap**, **Live** | one frame, or a live stream until you press **Live** again |
| Exposure | in ms |
| Gain / offset preset | sets `Gain` and `Offset` to a measured [preset](presets.md); the tooltips say what each is for |
| Readout | `Binning`, `Hardware Bin`, `PixelType`, `High Speed Mode` (RAW8 only); see [Camera facts](camera-facts.md#speed) |
| Cooler | `Cooler Switch`, `Target Temperature`, `Cooler warm-up on close (s)`, `Fan`; the sensor temperature and cooler power update every 2 s ([Cooling](cooling.md)) |

## ROI and All properties tabs

**ROI** sets the region of interest: centred, or by start and size. The
adapter aligns it to the camera's steps and reads it back.

**All properties** lists every camera property for direct editing
([Camera properties](properties.md)).

![The All properties tab on the ASI6200MM Pro](../assets/img/viewer/viewer-real-properties.png)

In these pictures `SerialNumber` is left out. The viewer itself lists it.

## Closing

Close the window as usual. If the cooler is on, a dialog stays open while
the adapter raises the target temperature step by step, for up to
`Cooler warm-up on close (s)` (180 s by default), and then switches the
cooler off. Do not unplug the camera during that time.

Only one program can open the camera: close the viewer before you start
Micro-Manager or a script.

Next: [Camera facts](camera-facts.md)
