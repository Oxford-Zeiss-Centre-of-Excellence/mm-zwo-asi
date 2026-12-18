# Porting guide: a Windows-only adapter to all platforms

!!! summary "Read this first"
    Most Micro-Manager adapters are Windows-only for a handful of reasons:
    `<windows.h>` timing calls, `#ifdef WIN32` code paths and a Visual Studio
    project. This page lists what was changed to port the official ZWO
    adapter (`DeviceAdapters/ZWO/MyASICam2.cpp`), so the same recipe works for
    other adapters. For a brand-new device, start from the
    [Template guide](template.md) instead.

## 1. Keep the licence and the history

- Keep the original copyright lines and the BSD notice in every derived file
  (`src/core/camera.cpp`, `src/mm/ZWOASI.h`).
- Add a short "changes from the original" list at the top of each file.
- Pick **new module and device names** (`ZWOASI` / `ZWOASI-Camera`). Then the
  port can be installed next to the original, and old configs keep working.

## 2. Replace Windows-only calls

| Windows | Portable C++17 |
|---|---|
| `GetTickCount()`, `timeGetTime()` | `std::chrono::steady_clock::now()` |
| `Sleep(ms)` | `std::this_thread::sleep_for(std::chrono::milliseconds(ms))` |
| `CreateThread`, `MMThreadLock`/`CRITICAL_SECTION` | `std::thread`, `std::mutex`, `std::condition_variable` |
| `sprintf_s`, `strcpy_s` | `std::snprintf`, `std::string` |
| `#ifdef _WINDOWS` around SDK calls | nothing: the vendor C API is the same on every OS |
| `.vcxproj` | `CMakeLists.txt` + `CMakePresets.json` |

The adapter build must not depend on Micro-Manager's source tree: fetch
MMDevice alone at a pinned commit (`cmake/FetchMMDevice.cmake`) and link it
statically.

## 3. Split the code in two

Move every vendor call into a library with no Micro-Manager headers
(`src/core`). The adapter (`src/mm`) keeps only properties, ROI and
sequence-to-MM plumbing. Only the core needs the mock SDK and the rules; the
adapter shrinks to a thin, readable layer. Here, `MyASICam2.cpp` +
`SequenceThread.cpp` became `camera.cpp` (core) and `ZWOASI.cpp` (adapter).

## 4. Load the vendor library per OS

| | Windows | Linux | macOS |
|---|---|---|---|
| Vendor file | `ASICamera2.dll` (+ import `.lib`) | `libASICamera2.so.<ver>` | `libASICamera2.dylib` |
| Found at run time by | same folder as the adapter | `RPATH=$ORIGIN` (patchelf, `--disable-new-dtags`) | `@loader_path` rpath; the vendor dylib's id is rewritten to `@rpath/...` and re-signed ad hoc |
| Extra system deps | driver (`pixi run install-driver`) | `libusb-1.0`, udev rule, `usbfs_memory_mb` | `libusb` |

See `cmake/ZwoSdk.cmake` and `src/mm/CMakeLists.txt`. On Linux, check the
result with `readelf -d` (only `$ORIGIN` in RPATH) and load it with system
libraries only. Building with conda-forge compilers adds the environment's lib
folder to the RPATH unless it is reset.

## 5. Fix the bugs you find on the way

Porting is when the original's assumptions surface. Here they became
[camera rules](camera-rules.md): binning before ROI, a readout-aware video
wait, stopping video before snapping, setting every mode on open. Write each
one down with its measurement, then add a mock-SDK test, so the port is
*better tested* than the original rather than merely compiling elsewhere.

## 6. Prove it on each platform

1. `pixi run ci` and pytest (mock SDK) on Windows, Linux and macOS: CI does this.
2. `pixi run build-release` on each platform: CI checks link dependencies.
3. A real device on at least one platform, compared against the original
   adapter's numbers ([example](differences-official.md)).
4. State clearly on the user pages which platforms have **not** run with real
   hardware (here: macOS).

Next: [CI and releasing](ci-release.md)
