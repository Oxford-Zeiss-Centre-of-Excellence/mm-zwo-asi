# Install on Windows

!!! summary "Read this first"
    1. Install pixi and get this repository.
    2. Install ZWO's camera driver (once per PC): `pixi run install-driver`.
    3. Copy the adapter and `ASICamera2.dll` into your Micro-Manager folder.
    4. Load **ZWOASI → ZWOASI-Camera**.

## 1. Pixi and the repository

--8<-- "docs/user/_pixi.md:intro"

--8<-- "docs/user/_pixi.md:windows"

--8<-- "docs/user/_pixi.md:common"

## 2. Driver

In the repository folder:

```
pixi run install-driver
```

`pixi run install-driver` downloads the driver below, checks its hash and
signature, then starts the installer; you click through the UAC and
driver-trust prompts.

| Pinned driver | |
|---|---|
| Version | 3.29.0.0 |
| File | `ZWO_ASI_Cameras_driver_Setup_V3.29.0.0.exe` |
| SHA256 | `3b6086a1b0e89fe5f4b5b5b947f2a35fb093b44e577e8b93d3f53f3deff4f72e` |
| Signer | SUZHOU ZWO CO., LTD. |
| Certificate thumbprint | `E92FD41FE9C169039F386E5D95483C0E0AEAE8AC` |
| Source | <https://www.zwoastro.com/software/camera-driver/> |

`pixi run install-driver-check` only reports the state, for example:

```
ZWO devices before:
  OK       ZWO ASI6200MM Pro Camera  [USB\VID_03C3&PID_620B\...]
```

If ZWO has replaced the download with a newer driver the hash no longer
matches and the tool refuses. Then download the driver yourself from
<https://www.zwoastro.com/software/camera-driver/> and run:

```
pixi run python tools/install_driver.py windows --from C:\path\to\ZWO_ASI_Cameras_driver_Setup_Vx.y.exe
```

The signature is still checked.

Without pixi, install "ASI Cameras driver" from ZWO's website.

## 3. Micro-Manager

Either the Micro-Manager application from <https://micro-manager.org>
(a 2.0 nightly with device interface 75), or, for Python only:

```powershell
pixi run -e hw mmcore install     # latest compatible build, into pymmcore-plus' folder
pixi run -e hw mmcore find        # prints that folder
```

## 4. Adapter

For the release zip, pixi is only needed for `install-driver` (step 2) and
the check below. Building needs the Visual Studio 2022 Build Tools.

=== "Release zip"

    1. Download [`mm-zwo-asi-<version>-di75-win-64.zip`][releases page] from the [releases page].
    2. Check that **di75** matches your Micro-Manager: *Help → About* shows
       the device interface version; pymmcore 12.5.1.75 is interface 75.
    3. Close Micro-Manager. Unzip, then copy `mmgr_dal_ZWOASI.dll` **and**
       `ASICamera2.dll` into the Micro-Manager folder (the one with
       `ImageJ.exe`). Micro-Manager's own `ASICamera2.dll` may already be
       there; ours is the same SDK version (1.42). Keep only one.


=== "Build from source"

    ```
    pixi run build-release                       # fetch-sdk + cmake --workflow --preset release-win
    pixi run -e hw install-adapter --mm "C:\Program Files\Micro-Manager-2.0"
    ```

    `build-release` downloads the pinned ZWO SDK (hash-checked), builds, runs
    the tests and writes `build/win-release/adapter/` (the files to
    install) and `build/win-release/dist/*.zip`. `install-adapter`
    copies the adapter folder into Micro-Manager. Details:
    [Building per OS](../dev/building.md).

Check that Micro-Manager can see it (no camera needed):

```
pixi run -e test python -c "import sys; from pymmcore_plus import CMMCorePlus; print(CMMCorePlus(mm_path=sys.argv[1]).getAvailableDevices('ZWOASI'))" "C:\Program Files\Micro-Manager-2.0"
```

It prints `('ZWOASI-Camera',)`. In the Micro-Manager GUI, the Hardware
Configuration Wizard lists **ZWOASI**.

The official ZWO adapter (`mmgr_dal_ZWO.dll`, device `MM_ASICam`) can stay
installed: the names do not clash. Do not open the camera from both at once.

## 5. First test

```powershell
pixi run -e test python examples/quickstart.py "C:\Program Files\Micro-Manager-2.0"
```

Next: [Micro-Manager GUI](micro-manager.md) or [pymmcore-plus](pymmcore-plus.md)
