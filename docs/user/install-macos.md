# Install on macOS (arm64) — best-effort

!!! warning "Not tested with a camera"
    The macOS build is compiled and its dependencies are checked in CI, but
    nobody has run it with a camera on a Mac yet. Please report results.

!!! summary "Read this first"
    1. Install pixi and get this repository.
    2. No driver: `pixi run install-driver` only checks the camera is visible.
    3. Copy the adapter and `libASICamera2.dylib` into your Micro-Manager /
       pymmcore-plus folder.
    4. Load **ZWOASI → ZWOASI-Camera**.

    Details:

    - No driver. The SDK uses libusb, which ships inside ZWO's dylib or comes
      from your system (CI prints which: `otool -L`).
    - Copy `libmmgr_dal_ZWOASI` (no extension) and `libASICamera2.dylib` from
      the zip into your Micro-Manager / pymmcore-plus adapter folder.
    - If macOS blocks the libraries ("cannot be opened because the developer
      cannot be verified"), remove the quarantine flag:
      `xattr -d com.apple.quarantine libmmgr_dal_ZWOASI libASICamera2.dylib`.

## 1. Pixi and the repository

--8<-- "docs/user/_pixi.md:intro"

--8<-- "docs/user/_pixi.md:unix"

--8<-- "docs/user/_pixi.md:common"

## 2. Driver check

`pixi run install-driver` on macOS only checks that the camera is visible
(`system_profiler SPUSBDataType`).

The SDK library is given an `@rpath` install name and ad-hoc signed during
the build, because arm64 macOS refuses modified unsigned code. The adapter
looks for it next to itself (`@loader_path`).

## 3. Micro-Manager and the adapter

```bash
pixi run -e hw mmcore install                  # Micro-Manager build for pymmcore-plus
pixi run build-release                         # or download the osx-arm64 release zip
pixi run -e hw install-adapter                 # copies into the folder `mmcore find` prints
```

## 4. First test

```bash
pixi run -e test python examples/quickstart.py "$(pixi run -e hw mmcore find)"
```

Then [pymmcore-plus](pymmcore-plus.md).
