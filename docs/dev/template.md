# Template guide: a new device from this repo

!!! summary "Read this first"
    This repo is meant to be copied. A new device adapter (camera, stage,
    laser, filter wheel) follows the same eight steps in the same order:
    **measure → capture fixtures → core library → mock SDK → C++ tests →
    adapter → pytest → hardware run**, then CI and docs. Each step below names
    the files to copy, what to rename and which tests come with it.
    The ZWO camera is the worked example.

## The idea in one paragraph

Vendor SDKs are poorly documented, and hardware is on the desk for a limited
time. So the device's real behaviour is **measured first** and stored as JSON
fixtures. A **mock SDK** with the vendor's C API replays those fixtures, so
everything above it is developed and tested in CI without hardware. Every
surprise found on the hardware becomes a numbered **rule**, and each rule gets
code in the core, behaviour in the mock, a mock test and a hardware test.

## Names to replace

| In this repo | In yours (example: a "Foo" laser) |
|---|---|
| repo / pixi workspace `zwo-asi-microscopy` | `mm-foo-laser` |
| CMake project `zwo_asi_microscopy`, option prefix `ZWO_` | `mm_foo_laser`, `FOO_` |
| C++ namespace `zwo`, targets `zwo::core`, `zwo::mock_sdk`, `zwo::asisdk`, `zwo::mm_adapter` | `foo`, `foo::core`, ... |
| MM module `ZWOASI` (`ZWO_MM_MODULE_NAME`), device `ZWOASI-Camera` | `FooLaser`, `FooLaser-Laser` |
| vendor library `ASICamera2`, header `ASICamera2.h` | the vendor's library and header |
| `cmake/ZwoSdk.cmake`, `cmake/ZwoPlatform.cmake` | `FooSdk.cmake`, `FooPlatform.cmake` |
| `tests/fixtures/asi6200mm/`, `src/mock_sdk/models/asi6200mm.json` | `tests/fixtures/<model>/`, `models/<model>.json` |

Pick a module name that does not clash with the official Micro-Manager adapter
for the same device, so both can be installed side by side.

## File by file

| File | Copy | Change |
|---|---|---|
| `pixi.toml`, `.vsconfig`, `.gitignore`, `.gitattributes` | as is | names; add the vendor's run-time deps (here `libusb` on Linux/macOS) |
| `CMakePresets.json` | as is | option names (`ZWO_USE_MOCK_SDK` → `FOO_USE_MOCK_SDK`) |
| `CMakeLists.txt` | as is | project name, options, `HOMEPAGE_URL` |
| `cmake/FetchMMDevice.cmake`, `cmake/Dependencies.cmake` | as is | nothing (MMDevice pin shared with Micro-Manager) |
| `cmake/ZwoPlatform.cmake` | as is | rename |
| `cmake/ZwoSdk.cmake` | rewrite | import the vendor library as `foo::sdk` (per-OS file names, Linux link deps, macOS install name + ad-hoc sign) |
| `cmake/Packaging.cmake`, `packaging/README-INSTALL.txt` | as is | zip name, files listed, licence files |
| `third_party/fetch_sdk.py` | as is | `CAMERA_SDK` dict: URL, file, mirror tag, SHA256s, inner members |
| `third_party/<vendor>_LICENSE.txt` | new | the vendor SDK licence (check it allows redistribution) |
| `tools/install_driver.py` | adapt | only if the device needs a driver / udev rule |
| `tools/phase0/` | adapt | `asi_sdk.py` → ctypes binding of the vendor API; `capture_fixtures.py`, `smoke_official.py`, `speed_matrix.py` → what your device can measure |
| `src/core/` | rewrite | device class over the vendor C API + the rules |
| `src/mock_sdk/` | rewrite, keep the shape | same exported C API, same library `OUTPUT_NAME`, `zwo_mock.h` hooks, JSON model loader, `CMakeLists.txt` with `zwo_embed_json()` |
| `src/mm/` | rewrite, keep the shape | MM device class (`CCameraBase`, `CShutterBase`, `CStageBase`, ...) that only calls the core |
| `tests/core/test_support.hpp`, `cmake/TestDependencies.cmake` | as is | nothing (doctest, `SKIP`) |
| `tests/CMakeLists.txt`, `tests/python/conftest.py` | as is | names, models, the `mock` fixture's hook names |
| `.github/workflows/*.yml` | as is | SDK hash variable, file names in the dependency checks |
| `mkdocs.yml`, `overrides/`, `docs/stylesheets/`, `docs/assets/` | as is | names, logos, nav |

## Steps, in order

### 1. Measure (Phase 0) — while the hardware is on the desk

1. Write the ctypes binding (`tools/phase0/asi_sdk.py` is the example): only
   the calls you need, every return code checked.
2. If there is an official adapter, smoke-test it through pymmcore-plus
   (`smoke_official.py`). Its timings become the **baseline**
   ([example](differences-official.md#baseline-official-adapter-on-the-asi6200mm-pro)).
3. Record everything the SDK reports and how the device behaves
   (`capture_fixtures.py`): identity, every control's min/max/default, ROI
   limits, timings, darks, modes. A capture that failed is marked
   (`capture_meta.json` `exit_code`) and refused by the mock, so half a fixture never gets in.
4. Record speed/latency per mode (`speed_matrix.py`). Restore the device's
   state at the end, in a safe order.
5. Write a [hardware session report](hw-sessions/index.md).

Output: `tests/fixtures/<model>/*.json` + `README.md` describing each file
(see `tests/fixtures/README.md`), committed.

### 2. Core library (`src/core`)

- One class owns one device handle; constructor opens and **sets every mode
  explicitly** (Rule 10); destructor closes.
- Every vendor call goes through one checker that turns error codes into
  exceptions with the call's name.
- Pure helpers (alignment, time-outs, unit conversion) are free functions,
  so `tests/core/test_pure.cpp` tests them without any SDK.
- Write the rules into [camera rules](camera-rules.md) as you go.

### 3. Mock SDK (`src/mock_sdk`)

- Export the same C functions as the vendor library, with the same
  `OUTPUT_NAME`, so the core and adapter link to it unchanged.
- Load a model from JSON (`ZWO_MOCK_MODEL`) or a fixture folder (`ZWO_MOCK_FIXTURE`).
- **Count protocol violations** instead of crashing (`ZWOMock_ViolationCount`):
  that is how tests prove the core obeys the rules.
- Reproduce each measured quirk (time-outs, stripes, limits), with the
  measured numbers in the model JSON, not in code.
- Add a time scale (`ZWO_MOCK_TIME_SCALE`) so slow behaviour (cooling,
  long exposures) runs in milliseconds.

### 4. C++ tests (`tests/core`)

Keep doctest (`tests/core/test_support.hpp`). Write, per rule, one test that the core obeys it
(`ViolationCount == 0`) and one that the mock reproduces the quirk (call the
mock directly and see it fail). Add `mock_*_match_measurements` tests that
compare the mock with the fixtures. Add one `add_zwo_test()` per mock model
in `tests/CMakeLists.txt`; every test case becomes its own ctest test.

### 5. Micro-Manager adapter (`src/mm`)

- Only properties, units, metadata and MM callbacks; no vendor calls.
- Use `ZWO_MM_DEVICE_INTERFACE_VERSION` from the pinned MMDevice.
- Output name `mmgr_dal_<Module>` with the per-OS prefix/suffix of
  `src/mm/CMakeLists.txt` (copy the Linux `$ORIGIN` RPATH and macOS
  `@loader_path` handling as is).

### 6. pytest through pymmcore-plus (`tests/python`)

Copy `conftest.py` (adapter discovery, `--run-hardware`, the `mock` ctypes
fixture). `test_adapter_mock.py` loads the adapter in CMMCorePlus against the
mock, one test per user-visible behaviour, plus the two "plumbing" tests to
copy verbatim: `test_adapter_file_name_matches_plugin_manager` and
`test_device_interface_version_matches_pymmcore`.

### 7. Hardware run

`test_hardware.py`: one `@pytest.mark.hardware` test per rule and per
baseline number, printing `HW-RESULT` lines. Run it, write the session
report, and turn every failure into either a fix or a new rule
(rule → core → mock → mock test → hardware test → docs).

### 8. Release, CI, docs

`pixi run build-release` must produce a zip that loads on a clean machine.
Then copy the workflows and the docs site; update [Roadmap](roadmap.md) with
what you left out.

## Checklist before the first release

- [ ] `pixi run ci` and `pixi run -e test pytest tests/python` pass on each platform.
- [ ] `pixi run build-release` zip loads in a clean Micro-Manager install.
- [ ] Every rule has a mock test and a hardware test.
- [ ] A dated hardware session report is committed.
- [ ] `mkdocs build --strict` passes; user pages say what was *not* tested.

Next: [Porting guide](porting.md)
