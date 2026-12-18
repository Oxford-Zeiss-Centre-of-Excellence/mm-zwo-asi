# Contributing and upstreaming

!!! summary "Read this first"
    Open an issue or a pull request. Before pushing, run `pixi run test`; CI
    runs the same tests on all three platforms. If a change affects camera
    behaviour, it needs a mock-SDK test, and a hardware test if you have the
    camera.

## Pull requests

- Keep each pull request to one topic. Add a line to `CHANGELOG.md` under `Unreleased`.
- New behaviour comes with a test, at the lowest [layer](testing.md) that can see it.
- If you found it on a camera: name the model, SDK version and OS, add the
  measurement to the fixtures or model JSON, and add it to
  [camera rules](camera-rules.md).
- Docs use British spelling and short sentences. `pixi run -e docs docs-build`
  must pass (strict mode).
- Code is C++17, no compiler extensions, warnings clean on MSVC, GCC and Clang.
  Format follows the surrounding code.
- Licence: contributions are BSD-3-Clause, like the rest of the repo.

## Adding another ZWO camera model

1. Run `tools/phase0/capture_fixtures.py` with the camera; commit
   `tests/fixtures/<model>/`.
2. Optional: a built-in model `src/mock_sdk/models/<model>.json` for CI, then
   add it to the `foreach(_model ...)` list in `tests/CMakeLists.txt`.
3. Model-specific limits go into `quirks_for()` in `src/core/camera.cpp`
   (example: ASI6200 hardware bin 3 width).
4. Run the hardware tests and add a [session report](hw-sessions/index.md).

## Upstreaming to Micro-Manager

The adapter could live in `mmCoreAndDevices/DeviceAdapters/ZWOASI`. Before proposing that:

- Micro-Manager builds adapters with its own build system, not CMake presets
  and pixi. Upstreaming means adding a Visual Studio project and a Linux
  `Makefile.am` next to the CMake files. The C++ itself needs no change.
- The ZWO SDK binaries are not in Micro-Manager's repository. They are
  installed with the official adapter, so `ASICamera2.dll` is already present.
- Discuss it on the Micro-Manager forum or a `mmCoreAndDevices` issue first,
  and with ZWO, since the official adapter is theirs.

Next: [Roadmap](roadmap.md)
