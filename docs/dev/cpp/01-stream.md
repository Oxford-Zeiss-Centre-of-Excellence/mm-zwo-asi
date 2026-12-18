# C++ 01: Stream

!!! info "You'll learn / Needs"
    **You'll learn:** video mode: stream N frames through a callback, stop a stream cleanly, and what the core does when a snap arrives mid-stream.
    **Needs:** [00 Hello world](00-hello.md).

## The example

```cpp title="examples/cpp/01_stream.cpp"
--8<-- "examples/cpp/01_stream.cpp:example"
```

## Run it

```powershell
pixi run example cpp-01            # 20 frames
pixi run example cpp-01 -- 100     # 100 frames
```

Expected output on the mock SDK (times vary):

```text
mode while streaming: video
frame 0 at 183 ms, 1024 x 1024
frame 5 at 443 ms, 1024 x 1024
frame 10 at 677 ms, 1024 x 1024
frame 15 at 918 ms, 1024 x 1024
20 frames in 1123 ms, SDK dropped 0, finish code 0, mode now: idle
snap during video: stream stopped after 8 frames, mode now: idle
```

The mock runs this example in real time (`ZWO_MOCK_TIME_SCALE=1`), so the
frame period is the real camera's for 1024 rows, about 50 ms. The first frame
is late: the sensor needs a readout before the first frame
([Rule 3](../camera-rules.md#rule-3-video-wait)).

## Step by step

### A centre ROI

```cpp
--8<-- "examples/cpp/01_stream.cpp:roi"
```

`Roi` is in binned pixels. `set_roi` applies binning first, aligns the
request inward to the SDK's multiples, writes it, and returns what the camera
really uses ([Rule 1](../camera-rules.md#rule-1-binning-first-align-read-back)).
The frame rate scales with the number of rows read
([Camera facts](../../user/camera-facts.md#speed)).

### N frames through a callback

```cpp
--8<-- "examples/cpp/01_stream.cpp:stream"
```

- **`start_video(on_frame, max_frames, on_finished)`** starts
  `ASIStartVideoCapture` and one stream thread, then returns at once.
- **`on_frame`** runs on the stream thread for every frame. `FrameView::data`
  is valid only during the call: copy what you keep. Return `false` to end the
  stream. `index` counts frames, `elapsed_ms` is the time since the start,
  `sdk_dropped` is `ASIGetDroppedFrames` since the start.
- **`on_finished(code)`** runs once on the stream thread after
  `ASIStopVideoCapture`. `code` is `ASI_SUCCESS` (0) for a normal end, or
  the SDK error that ended the stream. Here it wakes the main thread through
  a condition variable; the mutex also makes `last_ms` and `dropped` safe to
  read afterwards.
- **`stop_video()`** after the end only joins the finished thread.

### A snap while streaming

```cpp
--8<-- "examples/cpp/01_stream.cpp:stop"
```

## The state machine

`mode()` is `Idle`, `Snap` or `Video`, never two at once
([Rule 2](../camera-rules.md#rule-2-snap-and-video-never-overlap)):

```mermaid
stateDiagram-v2
    Idle --> Snap: snap()
    Snap --> Idle: image downloaded
    Idle --> Video: start_video()
    Video --> Idle: max_frames reached, callback returns false, stop_video(), SDK error
    Video --> Snap: snap() stops the stream first
```

What the core does instead of letting two SDK operations overlap:

| You call, while streaming | The core |
|---|---|
| `snap()` | stops the stream, then snaps (the example's last line) |
| `set_roi`, `set_pixel_format`, `set_control(ASI_HARDWARE_BIN / ASI_HIGH_SPEED_MODE, …)` | stops the stream, then applies |
| `set_exposure_us`, gain, offset, cooler | applies while streaming; the next video wait uses the new exposure |
| `start_video` again | throws `zwo::UsageError` |
| `stop_video()` from inside `on_frame` | throws `zwo::UsageError`: return `false` instead |

`stop_video()` from the callback would wait for the thread it runs on.
Stopping is always: set a flag, let the stream thread leave
`ASIGetVideoData`, join it; the stream thread itself calls
`ASIStopVideoCapture`, so that call never runs while a read is in flight.
The ctest cases `rule2_*` check each line of the table on the mock SDK
(`ctest --preset win-mock -R rule2`).

## On the real camera

```powershell
pixi run example cpp-01 --release
```

Expect about 20 fps at 1024 rows in RAW16 and `SDK dropped 0`. If frames are
dropped, the cause is USB or CPU load (see
[Troubleshooting](../../user/troubleshooting.md)).

Next: [02 Add a property](02-add-property.md)
