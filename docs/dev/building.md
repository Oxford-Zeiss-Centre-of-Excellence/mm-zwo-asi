# Building per OS

!!! summary "Read this first"
    Install [pixi](https://pixi.sh), clone, then `pixi run ci`. Windows also
    needs the VS 2022 Build Tools once (from `.vsconfig`). For a release zip:
    `pixi run build-release` (downloads the pinned ZWO SDK).

## Windows x64

```
winget install --id Microsoft.VisualStudio.2022.BuildTools --exact --override "--quiet --wait --norestart --config <repo>\.vsconfig"
pixi run ci                    # mock SDK: configure, build, ctest
pixi run -e test pytest tests/python
pixi run build-release         # real SDK -> build\win-release\dist\zwo-asi-microscopy-<v>-di75-win-64.zip
```

Verified on Windows 11 with Build Tools 17.14 (MSVC 14.44.35207, SDK 10.0.26100).

## Linux x64

Needs nothing from the system except `git` and `curl` (pixi brings CMake,
Ninja, GCC 12, libusb, patchelf):

```
curl -fsSL https://pixi.sh/install.sh | bash
pixi run ci
pixi run -e test pytest tests/python
pixi run build-release         # build/linux-release/dist/zwo-asi-microscopy-<v>-di75-linux-64.zip
```

Verified on Ubuntu 24.04 (x86_64). The release adapter has
`RPATH=$ORIGIN`, needs `GLIBCXX` ≤ 3.4.29 and loads with only system
libraries (`libusb-1.0.so.0` from the distribution).

## macOS arm64 (best-effort)

```
curl -fsSL https://pixi.sh/install.sh | bash
xcode-select --install         # codesign / install_name_tool
pixi run ci
pixi run build-release
otool -L build/macos-release/adapter/libmmgr_dal_ZWOASI
```

Only built in CI so far. The SDK dylib gets an `@rpath` install name and an
ad-hoc signature during configure (`cmake/ZwoSdk.cmake`).

## Working on a remote Linux box

Keep the clone in your home directory and move commits with a bundle:

```
git bundle create mmzwo.bundle main && scp mmzwo.bundle host:src/
ssh host 'cd ~/src/zwo-asi-microscopy && git pull ~/src/mmzwo.bundle main && pixi run ci'
```

Next: [Mock SDK internals](mock-sdk.md)
