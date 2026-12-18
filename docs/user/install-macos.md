# Install on macOS (arm64) — best-effort

!!! warning "Not tested with a camera"
    The macOS build is compiled and its dependencies are checked in CI, but
    nobody has run it with a camera on a Mac yet. Please report results.

!!! summary "Read this first"
    - No driver. The SDK uses libusb, which ships inside ZWO's dylib or comes
      from your system (CI prints which: `otool -L`).
    - Copy `libmmgr_dal_ZWOASI` (no extension) and `libASICamera2.dylib` from
      the zip into your Micro-Manager / pymmcore-plus adapter folder.
    - If macOS blocks the libraries ("cannot be opened because the developer
      cannot be verified"), remove the quarantine flag:
      `xattr -d com.apple.quarantine libmmgr_dal_ZWOASI libASICamera2.dylib`.

`pixi run install-driver` on macOS only checks that the camera is visible
(`system_profiler SPUSBDataType`).

The SDK library is given an `@rpath` install name and ad-hoc signed during
the build, because arm64 macOS refuses modified unsigned code. The adapter
looks for it next to itself (`@loader_path`).
