# Python 02: Sequence

!!! info "You'll learn / Needs"
    **You'll learn:** acquire N frames, read the per-frame metadata, check for dropped frames, and run live mode.
    **Needs:** [01 Settings](01-settings.md).

## The example

```python title="examples/python/02_sequence.py"
--8<-- "examples/python/02_sequence.py:example"
```

## Run it

```powershell
pixi run example py-02
```

Expected output on the mock SDK (it runs this example in real time, so the
rates are the camera's):

```text
frame 0 at 424 ms, SDK dropped so far: 0 | hw bin 0 | pixel type RAW16
frame 1 at 488 ms, SDK dropped so far: 0 | hw bin 0 | pixel type RAW16
frame 2 at 593 ms, SDK dropped so far: 0 | hw bin 0 | pixel type RAW16
20 frames of (2048, 2048), 10.3 fps after the first
dropped by the SDK: 0 (ok)
live: newest image (2048, 2048)
```

## Step by step

**1. Size the circular buffer.** Micro-Manager puts every frame into a
circular buffer in RAM and you take them out. Its default (a few hundred MB)
holds two full ASI6200 frames. 4096 MB holds 33. Set it before the first
sequence.

**2. Fewer rows, more frames per second.** The readout time is set by the
number of rows. A 2048-row ROI runs at about 10 fps; the full frame (6388
rows) at about 3.2 fps whatever the software binning
([Camera facts](../../user/camera-facts.md#speed)).

**3. A finite sequence.** `startSequenceAcquisition(N, 0, True)` takes N
frames and stops by itself. The `True` means stop if the buffer overflows
instead of overwriting frames.

**4. Pop while it runs.** Take frames out as they arrive. Waiting until the
end only works if all N fit in the buffer.

```python
--8<-- "examples/python/02_sequence.py:sequence"
```

**5. Check the metadata.** Each frame carries its index, the time since the
start, and how many frames the **SDK** has dropped so far. A rising
`ZWOASI-SDKDroppedFrames` means the USB link or the computer did not keep up.
The adapter counts SDK drops; it does not guess from time gaps. All keys:
[Python API reference](api.md#per-frame-metadata).

```python
--8<-- "examples/python/02_sequence.py:metadata"
```

The first frame comes 0.4–1.1 s after the start (the sensor's first readout),
so the rate is measured from frame 1 on.

**6. Live mode** runs until you stop it and overwrites the oldest frames when
the buffer is full. Use `getLastImage()` for display; use a finite sequence
for data.

```python
--8<-- "examples/python/02_sequence.py:live"
```

## On the real camera

```powershell
pixi run example py-02 --mm "C:\Program Files\Micro-Manager-2.0"
```

Expect about 10 fps at 2048 rows and 3.2 fps at the full frame, with 0 drops
on USB3 with `USBTraffic` 100. Drops at full frame usually mean another
program is using the USB bus, or Linux's `usbfs_memory_mb` is below 200
([Install on Linux](../../user/install-linux.md)).

Next: [03 Cooling](03-cooling.md)
