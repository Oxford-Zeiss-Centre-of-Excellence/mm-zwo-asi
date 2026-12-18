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
100% tests passed out of 75
```

Then load the adapter in pymmcore-plus, still without a camera:

```
pixi run -e test pytest tests/python
```

```
44 passed, 17 skipped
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
| Python | you script a microscope with pymmcore-plus | [00 Hello world](python/00-hello.md) |
| C++ | you change the adapter or its core | [00 Hello world](cpp/00-hello.md) |

Each lesson is one runnable file in `examples/`, run in CI on the mock SDK,
and ends with the one change needed for a real camera.

| # | Python lesson | Run | C++ lesson | Run |
|---|---|---|---|---|
| 00 | [Hello world](python/00-hello.md) | `pixi run example py-00` | [Hello world](cpp/00-hello.md) | `pixi run example cpp-00` |
| 01 | [Settings](python/01-settings.md) | `pixi run example py-01` | [Stream](cpp/01-stream.md) | `pixi run example cpp-01` |
| 02 | [Sequence](python/02-sequence.md) | `pixi run example py-02` | [Add a property end to end](cpp/02-add-property.md) | worked diff |
| 03 | [Cooling](python/03-cooling.md) | `pixi run example py-03` | | |
| 04 | [Dark calibration](python/04-dark-calibration.md) | `pixi run example py-04` | | |
| API | [Python API reference](python/api.md) | | [C++ API reference](cpp/api.md) | |

## Where next

| I want to… | Page |
|---|---|
| use the camera from Python | [Python lessons](python/00-hello.md), then [Python API reference](python/api.md) |
| change the adapter | [C++ lessons](cpp/00-hello.md), then [C++ API reference](cpp/api.md) |
| understand a behaviour | [Camera rules](camera-rules.md), [Architecture](architecture.md) |
| release a version | [CI and releasing](ci-release.md) |
| add a new device | [Template guide](template.md) (after C++ lessons 00–02) |

Next: [Python 00 Hello world](python/00-hello.md) or [C++ 00 Hello world](cpp/00-hello.md).
