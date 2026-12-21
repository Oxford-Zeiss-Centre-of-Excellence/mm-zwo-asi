# Versioning

!!! summary "Read this first"
    The version is `MAJOR.MINOR.PATCH` ([SemVer](https://semver.org)) and
    belongs to the adapter. The release zip name also carries the Micro-Manager
    **device interface** (`di75`), because that decides which Micro-Manager
    builds can load it.

`zwo-asi-microscopy-0.1.0-di75-win-64.zip`

| Part | Meaning | Source |
|---|---|---|
| `0.1.0` | adapter version | `project(VERSION)` in `CMakeLists.txt` (kept equal to `pixi.toml`) |
| `di75` | MMDevice `DEVICE_INTERFACE_VERSION` | pinned MMDevice commit (`cmake/FetchMMDevice.cmake`) |
| `win-64` | platform | `cmake/ZwoPlatform.cmake` |

## What changes the version

- **Major**: a property is renamed or removed, or a default changes in a way that changes images (for example the default preset).
- **Minor**: new properties, cameras or platforms; a new device interface (the zip name changes too).
- **Patch**: fixes, docs, or a new pinned SDK with no visible change.

## Matching Micro-Manager

Micro-Manager refuses an adapter whose device interface differs from its own
(Rule 7). `pymmcore 12.5.1.75.*` and the Micro-Manager 2.0.3 nightly 20261216 (tested) use
75. `build_info.json`, next to the adapter, records the version, device
interface, SDK version and commit. The pytest suite checks the interface
matches pymmcore (`test_device_interface_version_matches_pymmcore`).

## Changelog

`CHANGELOG.md` follows [Keep a Changelog](https://keepachangelog.com).
Each pull request adds a line under `Unreleased`.

Next: [Build system](build-system.md)
