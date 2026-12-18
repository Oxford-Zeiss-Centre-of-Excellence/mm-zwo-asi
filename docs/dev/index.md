# Developer guide

!!! summary "Read this first"
    - `pixi install` gets the pinned toolchain (CMake, Ninja, compilers; on
      Windows the MSVC Build Tools come from `.vsconfig`).
    - `pixi run ci` = `cmake --workflow --preset ci-<os>`: configure, build,
      and run the C++ tests against the **mock SDK**. `pixi run -e test pytest`
      then loads the adapter in pymmcore-plus.
    - `pixi run build-release` fetches the pinned ZWO SDK and builds the
      release zip. Hardware tests: `pixi run -e test test-hardware`.
    - `CMakePresets.json` is the only build configuration. Put personal
      overrides in `CMakeUserPresets.json` (git-ignored).
    - Every camera behaviour that surprised us is a numbered rule in
      [camera rules](camera-rules.md), enforced in `src/core` and reproduced
      by the mock SDK.

## Understand

- [Architecture](architecture.md): core, adapter, mock SDK and how they fit.
- [Camera rules](camera-rules.md): the 10 rules, with the measurements behind them.
- [Differences from the official adapter](differences-official.md), with the hardware baseline.

## Build and test

- [Build system](build-system.md): presets, the pinned dependency chain, how to bump each pin.
- [Building per OS](building.md): Windows, Linux, macOS.
- [Mock hardware/SDK](fake-sdk.md): the mock SDK and the fixtures it replays.
- [Testing levels](testing.md): pure, mock, pymmcore-plus, hardware.
- [CI and releasing](ci-release.md).
- [Versioning and the device interface](versioning.md).

## Extend

- [Template guide](template.md): start a new device from this repo.
- [Porting guide](porting.md): port an existing Windows-only adapter.
- [Contributing and upstreaming](contributing.md).
- [Roadmap / reserved for later](roadmap.md).

## Hardware sessions

- [Hardware sessions](hw-sessions/index.md): dated reports from real-camera runs.
