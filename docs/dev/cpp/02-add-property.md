# C++ 02: Add a property end to end

!!! info "You'll learn / Needs"
    **You'll learn:** add a camera property through every layer, test first: a failing test, then the mock SDK, the core, the adapter, pytest, and the docs table.
    **Needs:** [01 Stream](01-stream.md).

The property is **`SerialNumber`**: the camera's serial number, read-only,
from `ASIGetSerialNumber`. With two identical cameras on one PC it tells you
which one you opened. Every snippet below is pulled from the repository, so
the lesson shows the code as it is.

| Step | Layer | File | Proved by |
|---|---|---|---|
| 1 | test (red) | `tests/core/test_camera_mock.cpp` | build fails |
| 2 | mock SDK | `src/mock_sdk/mock_asi.cpp`, `zwo_mock.h` | |
| 3 | core | `src/core/camera.cpp`, `include/zwo/camera.hpp` | ctest green |
| 4 | adapter | `src/mm/ZWOASI.cpp` | pytest red → green |
| 5 | docs | `docs/dev/python/api.md` | docs test red → green |

## 1. Write the test first

Say what the core should do, on the mock SDK, before writing it:

```cpp title="tests/core/test_camera_mock.cpp"
--8<-- "tests/core/test_camera_mock.cpp:lesson02"
```

Three cases: the serial from the model file, a serial set by the test
(the SDK gives 8 bytes; the core prints them as 16 upper-case hex digits),
and a camera without one. `ZWOMock_SetSerial` is a test hook that does not
exist yet either.

```powershell
pixi run build
```

Red: neither the method nor the hook exists.

```text
test_camera_mock.cpp: error C2039: 'serial_number': is not a member of 'zwo::Camera'
test_camera_mock.cpp: error C3861: 'ZWOMock_SetSerial': identifier not found
```

## 2. Teach the mock SDK

The mock already answered `ASIGetSerialNumber` from the model's `"serial"`
field. Two gaps:

- The captured ASI6200 fixture says `"REDACTED"` (serials are not committed),
  which the mock parsed as hex into `00DA0CED00000000`. Now anything that is
  not 16 hex digits reads as 16 zeros.
- A camera **without** a serial number (`"serial": null`) must make
  `ASIGetSerialNumber` fail with `ASI_ERROR_GENERAL_ERROR`, as ZWO's header
  documents.

```cpp title="src/mock_sdk/mock_asi.cpp (the new hook)"
--8<-- "src/mock_sdk/mock_asi.cpp:lesson02"
```

with its declaration in `zwo_mock.h` and the list in
[Mock hardware/SDK](../mock-sdk.md#test-hooks-zwo_mockh). The mock follows
the SDK's documented behaviour, not what the core happens to need.

## 3. Implement it in the core

Declare it in `camera.hpp` next to `gain_offset_presets()`:

```cpp
/// ASIGetSerialNumber as 16 upper-case hex digits ("1234ABCD5678EF90"), or
/// std::nullopt if the camera has none (the SDK returns
/// ASI_ERROR_GENERAL_ERROR). Other SDK errors throw SdkError.
std::optional<std::string> serial_number() const;
```

```cpp title="src/core/camera.cpp"
--8<-- "src/core/camera.cpp:lesson02"
```

Every SDK call takes the camera mutex
([Architecture](../architecture.md#threads)); `check()` turns any other error
into a `zwo::SdkError`.

```powershell
pixi run build
pixi run ctest --preset win-mock -R serial     # linux-mock / macos-mock elsewhere
```

Green, on both mock models:

```text
1/2 Test #44: core.mock.asi6200mm.serial_number_reads_the_sdk .....   Passed    0.43 sec
2/2 Test #77: core.mock.synthetic12.serial_number_reads_the_sdk ...   Passed    0.49 sec

100% tests passed out of 2
```

## 4. Expose it in the adapter

Again test first, through pymmcore-plus:

```python title="tests/python/test_adapter_mock.py"
--8<-- "tests/python/test_adapter_mock.py:lesson02"
```

```powershell
pixi run -e test python -m pytest tests/python/test_adapter_mock.py -k serial
```

Red:

```text
E       RuntimeError: Cannot get value of property "SerialNumber"
FAILED tests/python/test_adapter_mock.py::test_serial_number_is_read_only_hex
```

The adapter creates the property in `Initialize()`, after the camera is open:

```cpp title="src/mm/ZWOASI.cpp, ZwoAsiCamera::Initialize"
--8<-- "src/mm/ZWOASI.cpp:lesson02"
```

Two adapter rules show here. Properties exist only when the camera supports
them, so a camera without a serial has no `SerialNumber`. An optional extra
must never make `initializeDevice` fail, so an SDK error is logged instead.
The value never changes, so it needs no `CPropertyAction`: a read-only
property set once is enough. A value that changes (a temperature) gets an
action that reads it on `BeforeGet`.

```powershell
pixi run build
pixi run -e test python -m pytest tests/python/test_adapter_mock.py -k serial
```

```text
1 passed, 32 deselected
```

## 5. Document it

The full test suite has one more red:

```text
E       AssertionError: add to docs/dev/python/api.md: ['SerialNumber']
FAILED tests/python/test_docs_snippets.py::test_python_api_page_lists_every_property
```

`test_python_api_page_lists_every_property` loads the adapter and checks that
every property it creates is in the [Python API](../python/api.md) table.
Add the row:

```markdown
| `SerialNumber` | string | 16 hex digits; absent if the camera has none | `ASIGetSerialNumber` |
```

Then everything is green:

```powershell
pixi run ci
pixi run test
```

## On the real camera

```powershell
pixi run build-release
pixi run -e test python -c "from pymmcore_plus import CMMCorePlus; c = CMMCorePlus(mm_path='build/win-release/adapter'); c.loadDevice('Camera', 'ZWOASI', 'ZWOASI-Camera'); c.initializeDevice('Camera'); print(c.getProperty('Camera', 'SerialNumber'))"
```

This prints your camera's real serial number. Do not paste it into issues,
fixtures or test reports: `tools/phase0/capture_fixtures.py` writes `"REDACTED"`
unless you pass `--keep-serial`.

## The same steps for any property

1. A doctest case on the mock that fails.
2. The mock SDK behaves as ZWO documents (plus a `ZWOMock_*` hook if a test
   needs to set something up).
3. The core method, with the camera mutex and `check()`.
4. A pytest that fails, then the adapter property, created only if supported.
5. The row in the [Python API](../python/api.md) table; the docs test
   enforces it.

Writable properties add one thing: an action handler that calls the core on
`AfterSet` (see `OnFlip` in `src/mm/ZWOASI.cpp`), and a pytest that sets a
value and reads it back.

Next: [C++ API reference](api.md)
