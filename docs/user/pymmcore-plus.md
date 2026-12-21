# pymmcore-plus

Run the quickstart. It snaps, records a short sequence, switches the cooler
on and closes the camera:

```powershell
pixi run -e test python examples/quickstart.py "C:\Program Files\Micro-Manager-2.0"
```

The folder must hold `mmgr_dal_ZWOASI` and `ASICamera2` from the release zip
([Install](install-windows.md)). Without a camera, pass the mock build
instead: run `pixi run build`, then `pixi run example py-00` uses it for you.

```python title="examples/quickstart.py"
--8<-- "examples/quickstart.py:quickstart"
```

Module `ZWOASI`, device `ZWOASI-Camera`. The adapter is built for device
interface 75, which is what pymmcore 12.5.1.**75** expects; a release zip
named `…-di75-…` matches.

## Sequences and the circular buffer

Set the buffer before the first sequence: the default holds very few
122 MB frames.

```python
core.setCircularBufferMemoryFootprint(4096)   # MB
```

Pop frames while the sequence runs, as the quickstart does, or the buffer
overflows. Each frame's metadata has `ImageNumber` and
`ZWOASI-SDKDroppedFrames`, the SDK's own count of dropped frames
(all keys: [Per-frame metadata](../dev/python/api.md#per-frame-metadata)).

## Learn more

| To… | Read |
|---|---|
| change exposure, gain, ROI, binning | [Python 01 Settings](../dev/python/01-settings.md) |
| record sequences, check dropped frames, live view | [Python 02 Sequence](../dev/python/02-sequence.md) |
| cool and warm up safely | [Python 03 Cooling](../dev/python/03-cooling.md) |
| measure darks and hot pixels | [Python 04 Dark calibration](../dev/python/04-dark-calibration.md) |
| look up a property, its values and default | [Python API reference](../dev/python/api.md) |

Next: [Viewer](viewer.md)
