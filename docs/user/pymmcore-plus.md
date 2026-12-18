# pymmcore-plus

!!! summary "Read this first"
    ```python
    core.loadDevice("Camera", "ZWOASI", "ZWOASI-Camera")
    core.initializeDevice("Camera"); core.setCameraDevice("Camera")
    core.setCircularBufferMemoryFootprint(4096)   # before any sequence
    ```
    pymmcore 12.5.1.**75** ↔ adapter **di75**. Sequence frames carry
    `ImageNumber` and `ZWOASI-SDKDroppedFrames` in their metadata.

## Full example

`examples/quickstart.py` in the repository; run it with
`pixi run -e test python examples/quickstart.py <Micro-Manager folder>`
(the mock build `build/<os>-fake/adapter` works without a camera).

```python
--8<-- "examples/quickstart.py:quickstart"
```

## Set up

```python
from pymmcore_plus import CMMCorePlus, find_micromanager

core = CMMCorePlus()
core.setDeviceAdapterSearchPaths([find_micromanager()])  # folder holding mmgr_dal_ZWOASI
core.loadDevice("Camera", "ZWOASI", "ZWOASI-Camera")
core.initializeDevice("Camera")
core.setCameraDevice("Camera")
```

`mmcore install` installs a Micro-Manager build; copy the release zip's files
into the folder `mmcore find` prints.

## Snap

```python
core.setProperty("Camera", "Gain", 0)
core.setProperty("Camera", "Offset", 20)
core.setExposure(10)          # ms; the adapter keeps µs precision
img = core.snap()             # uint16, (6388, 9576)
```

## Sequences and the circular buffer

The default circular buffer holds very few 122 MB frames. Set it first:

```python
core.setCircularBufferMemoryFootprint(4096)   # MB
core.startSequenceAcquisition(100, 0, True)   # stops after exactly 100 images
while core.isSequenceRunning() or core.getRemainingImageCount():
    if core.getRemainingImageCount():
        img, md = core.popNextImageAndMD()
        print(md["ImageNumber"], md["ZWOASI-SDKDroppedFrames"])
```

Per-frame metadata added by the adapter:

| Key | Meaning |
|---|---|
| `ImageNumber`, `ZWOASI-FrameIndex` | 0-based frame index of this sequence |
| `ZWOASI-SDKDroppedFrames` | frames the SDK reports dropped since the start (count, not a guess) |
| `ZWOASI-ElapsedMs` | time since the sequence started |
| `ZWOASI-HardwareBin`, `ZWOASI-HighSpeedMode`, `ZWOASI-PixelType` | readout mode used |

## Faster frames

Software binning does not raise the frame rate; see
[Camera facts](camera-facts.md#speed). For a fast live view:

```python
core.setProperty("Camera", "Binning", "2")
core.setProperty("Camera", "Hardware Bin", "on")   # ~13 fps, noisier
```
