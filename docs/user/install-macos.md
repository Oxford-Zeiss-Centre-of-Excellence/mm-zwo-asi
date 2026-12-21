# Install on macOS (arm64) — best-effort

!!! warning "Not yet tested with a real camera"
    The macOS build compiles and passes dependency checks in CI, but has not
    yet been tested with a physical camera on a Mac. Please report your results!

!!! summary "Quick overview"
    1. No driver is needed on macOS—the SDK uses `libusb`.
    2. Download the release zip and copy `libmmgr_dal_ZWOASI` (no file extension) and `libASICamera2.dylib` into your Micro-Manager / `pymmcore-plus` folder.
    3. If macOS blocks the files, remove the quarantine flag (`xattr -d com.apple.quarantine ...`).
    4. Load **ZWOASI → ZWOASI-Camera**.

## 1. Install or locate Micro-Manager

For Python (`pymmcore-plus`), you can install Micro-Manager via `pixi`:

```bash
pixi run -e hw mmcore install     # latest compatible build
pixi run -e hw mmcore find        # prints the folder path
```

## 2. Install the ZWOASI adapter

=== "Release zip (recommended)"

    1. Download [`zwo-asi-microscopy-<version>-di75-osx-arm64.zip`][releases page] from the [releases page].
    2. Unzip and copy `libmmgr_dal_ZWOASI` (no extension) and `libASICamera2.dylib`
       into your Micro-Manager / `pymmcore-plus` adapter folder (the path printed by `mmcore find`).
    3. If macOS shows *"cannot be opened because the developer cannot be verified"*,
       clear the quarantine flag in Terminal:

       ```bash
       xattr -d com.apple.quarantine libmmgr_dal_ZWOASI libASICamera2.dylib
       ```

=== "Build from source (developers)"

    --8<-- "docs/user/_pixi.md:intro"

    --8<-- "docs/user/_pixi.md:unix"

    --8<-- "docs/user/_pixi.md:common"

    ```bash
    pixi run build-release                       # fetch-sdk + cmake --workflow --preset release-macos
    pixi run -e hw install-adapter --mm "$(pixi run -e hw mmcore find)"
    ```

    During the build, the SDK library is given an `@rpath` install name and ad-hoc
    signed so arm64 macOS will load it. The adapter looks for it next to itself
    (`@loader_path`). Details: [Building per OS](../dev/building.md).

## 3. Check camera visibility & installation

If you use `pixi`, `pixi run install-driver` on macOS simply checks whether the
camera is visible via `system_profiler SPUSBDataType`.

To verify that Micro-Manager can see the adapter (no camera required):

```bash
pixi run -e test python -c "import sys; from pymmcore_plus import CMMCorePlus; print(CMMCorePlus(mm_path=sys.argv[1]).getAvailableDevices('ZWOASI'))" "$(pixi run -e hw mmcore find)"
```

This should print `('ZWOASI-Camera',)`.

## 4. First test

```bash
pixi run -e test python examples/quickstart.py "$(pixi run -e hw mmcore find)"
```

Next: [pymmcore-plus](pymmcore-plus.md)
