# Changelog

All notable changes are listed here. Versions follow
`<major>.<minor>.<patch>`; release zips also carry the Micro-Manager device
interface version (`-di75-`), see `docs/dev/versioning.md`.

## [Unreleased] — 0.1.0

First release: a portable C++17 Micro-Manager adapter for ZWO ASI cameras,
tested against a loaned ASI6200MM Pro.

### Added

- `mmgr_dal_ZWOASI` with one device, `ZWOASI-Camera` (does not clash with the
  official `ZWO` module (`MM_ASICam` / `MM_EFW`)).
- Builds on Windows x64, Linux x64 and macOS arm64 (best-effort) from one
  `CMakePresets.json`; toolchain pinned by `pixi.lock`.
- `zwo::Camera` (src/core) with the camera rules of `docs/dev/camera-rules.md`.
- A fake `ASICamera2` SDK driven by captured fixtures, so CI tests the adapter
  without a camera.
- `pixi run install-driver` per OS; `pixi run fetch-sdk` with pinned hashes.
- Properties beyond the official adapter: `Fan` (speed 0–255 when the camera
  has FanSpeedAdjust), `TriggerMode`, read-only `BitDepth`,
  `Power LED Brightness`, `Cooler warm-up on close (s)`, `DroppedFrames`,
  `usbfs_memory_mb` (Linux).
- Per-frame metadata: `ImageNumber`, `ZWOASI-SDKDroppedFrames`,
  `ZWOASI-HardwareBin`, `ZWOASI-HighSpeedMode`, `ZWOASI-PixelType`,
  `ZWOASI-ElapsedMs`.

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
