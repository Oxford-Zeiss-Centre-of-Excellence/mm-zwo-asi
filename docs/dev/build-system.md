# Build system

!!! summary "Read this first"
    - **`CMakePresets.json` is the only build configuration.** pixi tasks and
      CI call presets; nobody passes `-D` flags.
    - Every input is pinned: **`pixi.lock`** pins the toolchain,
      **CMake** pins downloaded sources by URL + SHA256,
      **`third_party/fetch_sdk.py`** pins the ZWO SDK, **`.vsconfig`** pins
      the MSVC Build Tools workloads, **`tools/install_driver.py`** pins the
      Windows driver.
    - Personal overrides go in `CMakeUserPresets.json` (git-ignored).

## Presets

| Kind | Names | What |
|---|---|---|
| configure / build / test | `win-mock`, `linux-mock`, `macos-mock` | mock SDK, Release, all tests |
| configure / build / test / package | `win-release`, `linux-release`, `macos-release` | real ZWO SDK, release zip |
| configure / build / test | `dev` | Debug, mock SDK, any OS |
| workflow | `ci-win`, `ci-linux`, `ci-macos` | configure → build → test (mock) |
| workflow | `release-win`, `release-linux`, `release-macos` | configure → build → test → package |

Hidden base presets: `base` (Ninja, `build/<preset>`, C++17,
`compile_commands.json`, `CMAKE_PREFIX_PATH=$env{CONDA_PREFIX}`),
`windows-msvc`, `linux-gcc`, `macos-clang` (each with a host `condition`),
`real-sdk`, `mock-sdk`.

Options (set by presets only):

| Option | Default | Meaning |
|---|---|---|
| `ZWO_BUILD_MM_ADAPTER` | ON | build `mmgr_dal_ZWOASI` |
| `ZWO_USE_MOCK_SDK` | ON in `*-mock`, OFF in `*-release` | link the mock `ASICamera2` |
| `ZWO_BUILD_TESTS` | ON | ctest targets |

pixi tasks pick the preset family from `ZWO_OS` (`win` / `linux` / `macos`,
set by pixi's activation per platform):

| Task | Runs |
|---|---|
| `pixi run ci` | `cmake --workflow --preset ci-$ZWO_OS` |
| `pixi run build-release` | `fetch-sdk`, then `cmake --workflow --preset release-$ZWO_OS` |
| `pixi run configure` / `build` / `test-cpp` | the single steps of `<os>-mock` |
| `pixi run -e test pytest` | pytest through pymmcore-plus |

### `CMakeUserPresets.json`

Not committed. Use it for local variations, inheriting from the shared
presets:

```json
{
  "version": 6,
  "configurePresets": [
    { "name": "my-asan", "inherits": "dev",
      "cacheVariables": { "CMAKE_CXX_FLAGS": "-fsanitize=address" } }
  ],
  "buildPresets": [ { "name": "my-asan", "configurePreset": "my-asan" } ]
}
```

## The dependency chain

```mermaid
flowchart TD
    lock[pixi.lock] --> tc[cmake 4, ninja 1.13, compiler, python 3.12, libusb, patchelf]
    vsconfig[.vsconfig] --> msvc[VS 2022 Build Tools 17.14 + Windows SDK]
    tc --> presets[CMakePresets.json]
    msvc --> presets
    presets --> fc[FetchContent: MMDevice commit + SHA256, nlohmann_json 3.12.0 + SHA256]
    presets --> sdk[fetch_sdk.py: ZWO SDK 1.42 zip + inner SHA256]
    fc --> out[adapter + tests]
    sdk --> out
```

| Pin | Where | Current |
|---|---|---|
| Toolchain | `pixi.toml` → `pixi.lock` | cmake 4.*, ninja 1.13.*, GCC 12 (Linux), clang 21 (macOS), `vs2022_win-64` 19.44 (MSVC 14.44) |
| MSVC itself | `.vsconfig` | VS 2022 Build Tools, VC tools x86/x64, Windows 11 SDK |
| MMDevice | `cmake/FetchMMDevice.cmake` | commit `77fdd086…`, tarball SHA256 `4d206bf0…` (device interface 75) |
| nlohmann_json | `cmake/Dependencies.cmake` | 3.12.0, `json.tar.xz` SHA256 `42f6e95c…`; found from pixi first (`FIND_PACKAGE_ARGS`) |
| ZWO camera SDK | `third_party/fetch_sdk.py` | 1.42, outer zip `2293e356…`, inner archives per OS |
| ZWO EFW SDK | `third_party/fetch_sdk.py` | 1.8.6 (official adapter comparisons only) |
| Windows driver | `tools/install_driver.py` | V3.29.0.0, SHA256 `3b6086a1…`, signer thumbprint `E92FD41F…` |
| pymmcore / pymmcore-plus | `pixi.toml` feature `test` | 12.5.1.75.*, 0.19.* |
| GitHub Actions | `.github/workflows/*.yml` | exact release tags |

### Windows: Build Tools

pixi cannot install MSVC. Install it once from `.vsconfig`:

```
winget install --id Microsoft.VisualStudio.2022.BuildTools --exact --override "--quiet --wait --norestart --config D:\path\to\zwo-asi-microscopy\.vsconfig"
```

`vs2022_win-64` then activates that installation inside pixi. Its activation
exports `CMAKE_GENERATOR=Visual Studio 17 2022` etc.; `pixi.toml` blanks
those so the Ninja presets work.

### Why the Linux compiler is GCC 12

The adapter is loaded into someone else's process next to their libstdc++.
GCC 12 keeps the required `GLIBCXX` at 3.4.29/3.4.30, so it loads on Ubuntu
22.04+ and Debian 12+. A statically linked libstdc++ crashed in `std::locale`
next to pymmcore's. conda-forge's GCC adds `-rpath $CONDA_PREFIX/lib` by
itself; `patchelf` resets the adapter's rpath to `$ORIGIN` after linking.

## Bumping a pin

| Pin | Steps |
|---|---|
| Toolchain | edit the version in `pixi.toml`, `pixi lock`, `pixi run ci` on each OS, commit both files |
| MMDevice | pick the commit pymmcore's `subprojects/mmdevice.wrap` uses; download `https://github.com/micro-manager/mmdevice/archive/<commit>.tar.gz`, `sha256sum` it, update both values in `cmake/FetchMMDevice.cmake`; bump pymmcore in `pixi.toml`; see [Versioning](versioning.md) |
| nlohmann_json | new release URL + SHA256 in `cmake/Dependencies.cmake`, version in `pixi.toml` |
| ZWO SDK | see below |
| Windows driver | download the new installer, check it by hand, run `Get-AuthenticodeSignature` on it, update `WIN_DRIVER` (version, file, sha256, thumbprint if the certificate changed) in `tools/install_driver.py`; test with `--from` first |
| Actions | update the tag in both workflow files |

### Bumping the ZWO SDK

ZWO's download URLs always serve the **latest** SDK, so CI never downloads
from ZWO. The exact zip is mirrored as a release asset of this repository.

1. Download the new `ASI_Camera_SDK.zip` from
   <https://www.zwoastro.com/software/camera-driver/> (developer section).
2. Unzip it into an **empty** folder and `sha256sum` the zip and the inner
   archives (`*Windows*.zip`, `*linux_mac*.tar.bz2`); read the changelog.
   (`fetch_sdk.py --from <zip>` also prints the outer hash when it differs
   from the pin, and refuses inner archives that differ.)
3. Update `CAMERA_SDK` in `third_party/fetch_sdk.py`: `version`,
   `mirror_tag` (`deps-asi-sdk-<version>`), `sha256`, inner `sha256`s and
   member paths; replace `third_party/zwo_sdk_include/ASICamera2.h` if it
   changed.
4. Upload the mirror:
   `gh release create deps-asi-sdk-<version> <zip> --title "ZWO ASI SDK <version> (mirror)" --notes "Unmodified copy of ZWO's SDK, MIT licence. sha256 <hash>"`
5. `pixi run build-release` on each OS; the CI cache key is the zip hash
   (`ZWO_SDK_SHA256` in the workflows) — update it too.

Source order in `fetch_sdk.py`: `--from` / `ZWO_SDK_ZIP` → cache
`.cache/zwo/` → mirror (`ZWO_DEPS_REPO` or `GITHUB_REPOSITORY`) → ZWO
upstream. The inner archive hashes are always enforced.

Next: [Building per OS](building.md)
