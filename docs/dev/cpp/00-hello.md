# C++ 00: Hello world

!!! info "You'll learn / Needs"
    **You'll learn:** build a program against `zwo::Camera`, open the camera, snap one frame and print its size.
    **Needs:** [Start here](../index.md) done: `pixi run ci` has built everything into `build/<os>-mock`.

## The example

```cpp title="examples/cpp/00_hello.cpp"
--8<-- "examples/cpp/00_hello.cpp:example"
```

## Run it

```powershell
pixi run build
pixi run example cpp-00
```

Expected output on the mock SDK:

```text
ZWO ASI6200MM Pro, SDK 1, 42, 0, 0 (mock)
image: 9576 x 6388, RAW16, 122342976 bytes
```

122 342 976 bytes is 9576 × 6388 pixels × 2 bytes: one full RAW16 frame.

## Step by step

1. **`zwo::camera_count()`** enumerates cameras without opening any.
2. **`zwo::Camera cam(0)`** opens camera 0, reads its controls, and sets every
   mode explicitly ([Rule 10](../camera-rules.md#rule-10-set-everything-on-open)):
   RAW16, bin 1, full frame, gain 0 / offset 20 on the ASI6200. Nothing from
   the previous session is trusted.
3. **`set_exposure_us`** takes microseconds, as the SDK does (Micro-Manager
   uses milliseconds; the adapter converts).
4. **`snap()`** runs `ASIStartExposure`, polls `ASIGetExpStatus`, then
   `ASIGetDataAfterExp`. It blocks, and returns a reference to an internal
   buffer that stays valid until the next snap or format change.
5. **`roi()`** reads the geometry back from the SDK; `to_string(pixel_format())`
   names the output format.
6. **`~Camera`** closes the camera. Errors are exceptions: `zwo::SdkError`
   (an SDK call failed, `code()` is the `ASI_ERROR_CODE`) or
   `zwo::UsageError` (a request this camera cannot honour).

## How it is built

`examples/cpp/CMakeLists.txt` makes one executable per lesson:

```cmake
add_executable(00_hello 00_hello.cpp)
target_link_libraries(00_hello PRIVATE zwo::core)
```

`zwo::core` brings the include path, C++17 and the `ASICamera2` library:
the mock in `build/<os>-mock`, ZWO's in `build/<os>-release`. The example
source is the same for both. ctest runs it on the mock as
`example.cpp.00_hello` and checks the `image:` line.

## On the real camera

```powershell
pixi run build-release
pixi run example cpp-00 --release
```

`build-release` downloads and verifies ZWO's SDK
([Building](../building.md)), and `--release` runs the example from
`build/<os>-release/examples/cpp`. Close Micro-Manager first: one program at a
time can open the camera. A full-frame snap takes about 0.8 s.

Next: [01 Stream](01-stream.md)
