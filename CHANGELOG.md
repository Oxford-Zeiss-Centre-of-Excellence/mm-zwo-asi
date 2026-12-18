# Changelog

All notable changes are listed here. Versions follow
`<major>.<minor>.<patch>`; release zips also carry the Micro-Manager device
interface version (`-di75-`), see `docs/dev/versioning.md`.

## [0.1.0] — unreleased (not tagged)

First release: a portable C++17 Micro-Manager adapter for ZWO ASI cameras,
tested on an ASI6200MM Pro.

### Added

- `mmgr_dal_ZWOASI` with one device, `ZWOASI-Camera` (does not clash with the
  official `ZWO` module (`MM_ASICam` / `MM_EFW`)).
- Builds on Windows x64, Linux x64 and macOS arm64 (best-effort) from one
  `CMakePresets.json`; toolchain pinned by `pixi.lock`.
- `zwo::Camera` (src/core) with the camera rules of `docs/dev/camera-rules.md`.
- A mock `ASICamera2` SDK driven by captured fixtures, so CI tests the adapter
  without a camera.
- `pixi run install-driver` per OS; `pixi run fetch-sdk` with pinned hashes.
- Properties beyond the official adapter: `Fan` (speed 0–255 when the camera
  has FanSpeedAdjust), `TriggerMode`, read-only `BitDepth`,
  `Power LED Brightness`, `Cooler warm-up on close (s)`, `DroppedFrames`,
  `usbfs_memory_mb` (Linux).
- Per-frame metadata: `ImageNumber`, `ZWOASI-SDKDroppedFrames`,
  `ZWOASI-HardwareBin`, `ZWOASI-HighSpeedMode`, `ZWOASI-PixelType`,
  `ZWOASI-ElapsedMs`.
- Read-only `SerialNumber` property (`zwo::Camera::serial_number()`), added
  test-first as C++ lesson 02.
- Opens the ASI6200 at gain 0 / offset 20; USB bandwidth set to the maximum on
  open; every mode set on open instead of trusting the last session.
- Linux: GCC 12 toolchain (GLIBCXX <= 3.4.30), static libstdc++, `$ORIGIN`
  rpath, libusb linked explicitly.
- Viewer: a minimal pymmcore-widgets window (`pixi run viewer`, env `gui`),
  tested offscreen in CI.

### Tests and CI

- C++ tests on doctest, one ctest test per test case, run against both mock
  camera models; examples registered as ctest tests.
- pytest through pymmcore-plus on the mock SDK; hardware tests for the real
  camera (see `docs/dev/testing.md`), last real-camera report 15/15.
- Tool tests (fetch_sdk, install_driver, metadata paths), docs drift tests
  (API pages, README links, snippets) and a test that no local paths are
  committed.
- GitHub Actions: Windows / Linux / macOS (best-effort) matrix with the mock
  and the real SDK, viewer job, tagged releases, docs built and deployed to
  GitHub Pages.

### Tools

- `tools/install_driver.py` (pinned ZWO driver, SHA256 and Authenticode check,
  interactive installer only; udev rule on Linux), `tools/fetch_sdk.py`.
- Fixture capture, speed matrix and dark-frame capture tools; the ASI6200MM Pro
  fixtures (timing, darks, cooler limit, hardware-bin quirks) drive the mock.
- `tools/docs_figures.py` draws the speed and cooling plots from measured data.

### Documentation

- MkDocs site in English and Traditional Chinese (繁體中文).
- User guide: install per OS, Micro-Manager GUI, pymmcore-plus, Viewer,
  camera facts, gain/offset presets with real dark frames, cooling,
  calibration, camera properties, troubleshooting.
- Developer guide: Start here, Python lessons 00–04 and C++ lessons 00–02
  (example-driven, each example run in CI), Python and C++ API pages,
  architecture, camera rules, differences from the official adapter, template
  for adding a new device, porting, CI and release, versioning, build system,
  mock SDK, testing, hardware sessions, contributing, roadmap.

### Differences from the official ZWO adapter

| Topic | Official adapter | This adapter |
|---|---|---|
| `startSequenceAcquisition(n, …)` | ignores `n`, runs until stopped | stops after `n` images |
| Video wait | `2 × exposure` | `2 × exposure + max(500, 2 × readout)` ms (Rule 3) |
| Exposure read-back | truncated to whole ms | keeps µs precision |
| Binning change | rescales the old ROI (bin 4 → 1 gave width 9568) | full frame at the new bin |
| Bin 4 | silently uses hardware bin / speed settings | `Hardware Bin` is explicit and in the metadata |
| RAW16 + High Speed Mode | allowed (frames time out at bin 1/3) | refused; RAW16 switches it off (Rule 8) |
| Hardware bin 3 (ASI6200) | full width, edge stripe | width limited to 3176 (Rule 9) |
| State left by the last session | trusted | every mode set on open (Rule 10) |
| Closing with the cooler on | cooler stops at once | target ramped up first, bounded |
| Dropped frames | not reported | counted per frame from `ASIGetDroppedFrames` |
| Platforms | Windows | Windows, Linux, macOS |
