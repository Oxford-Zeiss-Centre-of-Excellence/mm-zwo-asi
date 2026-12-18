# Start here

!!! info "You'll learn / Needs"
    **You'll learn:** how to build and test the adapter on your machine without a camera, and which track to follow next.
    **Needs:** git and [pixi](https://pixi.sh) (install steps: [Install on Windows](../user/install-windows.md#1-pixi-and-the-repository)). On Windows, building also needs the Visual Studio 2022 Build Tools.

## 1. Build and test on the mock SDK

```
git clone https://github.com/Oxford-Zeiss-Centre-of-Excellence/mm-zwo-asi.git
cd mm-zwo-asi
pixi run ci
```

`pixi run ci` configures, builds and runs the C++ tests against the
[mock SDK](mock-sdk.md), a stand-in for ZWO's library that replays the real
camera's measured behaviour. It ends with:

```
100% tests passed out of 3
```

Then load the adapter in pymmcore-plus, still without a camera:

```
pixi run -e test pytest tests/python
```

```
34 passed, 17 skipped
```

The 17 skipped tests need a real camera ([Testing](testing.md)).

## 2. Snap a frame through the adapter

```
pixi run -e test python examples/quickstart.py build/win-mock/adapter
```

(`linux-mock` / `macos-mock` on the other systems.)

```
snap: (6388, 9576) uint16 mean 27462.0
```

The image is the mock SDK's test pattern. With a camera, pass your
Micro-Manager folder instead of the mock build folder.

## 3. Pick a track

| Track | For you if… | Starts with |
|---|---|---|
| [Python](python/index.md) | you script a microscope with pymmcore-plus | [00 Hello world](python/00-hello.md) |
| [C++](cpp/index.md) | you change the adapter or its core | [00 Hello world](cpp/00-hello.md) |

Both tracks run on the mock SDK; each lesson ends with the one change needed
for a real camera.

## Where next

| I want to… | Page |
|---|---|
| use the camera from Python | [Python track](python/index.md), then [Python API reference](python/api.md) |
| change the adapter | [C++ track](cpp/index.md), then [C++ API reference](cpp/api.md) |
| understand a behaviour | [Camera rules](camera-rules.md), [Architecture](architecture.md) |
| release a version | [CI and releasing](ci-release.md) |
| add a new device | [Template guide](template.md) (after C++ lessons 00–02) |

Next: [Python track](python/index.md) or [C++ track](cpp/index.md).
