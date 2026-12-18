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
```

=== "Release zip"

    1. Download [`mm-zwo-asi-<version>-di75-osx-arm64.zip`][releases page] from the [releases page].
    2. Unzip, then copy `libmmgr_dal_ZWOASI` (no extension) and
       `libASICamera2.dylib` into the folder `pixi run -e hw mmcore find`
       prints. If macOS blocks them, run
       `xattr -d com.apple.quarantine libmmgr_dal_ZWOASI libASICamera2.dylib`.


=== "Build from source"

    ```
    pixi run build-release                       # fetch-sdk + cmake --workflow --preset release-macos
    pixi run -e hw install-adapter --mm "$(pixi run -e hw mmcore find)"
    ```

    `build-release` downloads the pinned ZWO SDK (hash-checked), builds, runs
    the tests and writes `build/macos-release/adapter/` (the files to
    install) and `build/macos-release/dist/*.zip`. `install-adapter`
    copies the adapter folder into Micro-Manager. Details:
    [Building per OS](../dev/building.md).

Check that Micro-Manager can see it (no camera needed):

```
pixi run -e test python -c "import sys; from pymmcore_plus import CMMCorePlus; print(CMMCorePlus(mm_path=sys.argv[1]).getAvailableDevices('ZWOASI'))" "$(pixi run -e hw mmcore find)"
```

It prints `('ZWOASI-Camera',)`. In the Micro-Manager GUI, the Hardware
Configuration Wizard lists **ZWOASI**.

## 4. First test

```bash
pixi run -e test python examples/quickstart.py "$(pixi run -e hw mmcore find)"
```

Then [pymmcore-plus](pymmcore-plus.md).
