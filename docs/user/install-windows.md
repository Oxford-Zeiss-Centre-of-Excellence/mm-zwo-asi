# Install on Windows

!!! summary "Quick overview"
    1. Install ZWO's **ASI Cameras driver** (once per PC).
    2. Make sure you have **Micro-Manager 2.0** (device interface 75).
    3. Download the release zip and copy `mmgr_dal_ZWOASI.dll` and `ASICamera2.dll` into your Micro-Manager folder.
    4. In Micro-Manager, add **ZWOASI → ZWOASI-Camera**.

Most microscope users do **not** need `pixi`, Git, or a C++ compiler—just use the
standard installation tabs below.

## 1. Install the ZWO camera driver

=== "Direct download (recommended)"

    1. Open ZWO's driver page: <https://www.zwoastro.com/software/camera-driver/>.
    2. Download and install **"ASI Cameras driver"**.
    3. Accept the Windows UAC and driver-trust prompts.

=== "Using pixi (verified download)"

    If you use the repository with [pixi](https://pixi.sh), run:

    ```powershell
    pixi run install-driver
    ```

    This downloads the pinned driver, verifies its hash and digital signature,
    and launches the installer. To only check driver status:

    ```powershell
    pixi run install-driver-check
    ```

    Expected output when the driver is ready:

    ```
    ZWO devices before:
      OK       ZWO ASI6200MM Pro Camera  [USB\VID_03C3&PID_620B\...]
    ```

    If ZWO has published a newer driver and the hash no longer matches, download
    the installer manually from <https://www.zwoastro.com/software/camera-driver/>
    and run (the signature is still checked):

    ```powershell
    pixi run python tools/install_driver.py windows --from C:\path\to\ZWO_ASI_Cameras_driver_Setup_Vx.y.exe
    ```

??? note "Driver verification details (pinned checksum & signature)"
    | Pinned driver | |
    |---|---|
    | Version | 3.29.0.0 |
    | File | `ZWO_ASI_Cameras_driver_Setup_V3.29.0.0.exe` |
    | SHA256 | `3b6086a1b0e89fe5f4b5b5b947f2a35fb093b44e577e8b93d3f53f3deff4f72e` |
    | Signer | SUZHOU ZWO CO., LTD. |
    | Certificate thumbprint | `E92FD41FE9C169039F386E5D95483C0E0AEAE8AC` |
    | Source | <https://www.zwoastro.com/software/camera-driver/> |

## 2. Install or locate Micro-Manager

- **Using the Micro-Manager app**: download a Micro-Manager 2.0 nightly build
  (device interface **75**) from <https://micro-manager.org>.
- **Using Python only (`pymmcore-plus`)**:

  ```powershell
  pixi run -e hw mmcore install     # latest compatible build, into pymmcore-plus' folder
  pixi run -e hw mmcore find        # prints that folder
  ```

## 3. Install the ZWOASI adapter

=== "Release zip (recommended)"

    1. Download [`zwo-asi-microscopy-<version>-di75-win-64.zip`][releases page] from the [releases page].
    2. Check that **di75** matches your Micro-Manager version: open *Help → About*
       in Micro-Manager to see the device interface version (`pymmcore 12.5.1.75` = interface 75).
    3. **Close Micro-Manager.** Unzip the archive and copy both `mmgr_dal_ZWOASI.dll`
       and `ASICamera2.dll` into the Micro-Manager folder (the one containing `ImageJ.exe`).
       If Micro-Manager already has an `ASICamera2.dll`, replace it so only one copy remains (ours is SDK 1.42).

    The official ZWO adapter (`mmgr_dal_ZWO.dll`, device `MM_ASICam`) can stay installed:
    the device names do not clash. Just do not open the camera from both adapters at once.

=== "Build from source (developers)"

    Requires [pixi](https://pixi.sh), Git, and Visual Studio 2022 Build Tools.

    --8<-- "docs/user/_pixi.md:intro"

    --8<-- "docs/user/_pixi.md:windows"

    --8<-- "docs/user/_pixi.md:common"

    ```powershell
    pixi run build-release                       # fetch-sdk + cmake --workflow --preset release-win
    pixi run -e hw install-adapter --mm "C:\Program Files\Micro-Manager-2.0"
    ```

    `build-release` downloads the pinned ZWO SDK (hash-checked), builds, runs
    the tests, and writes the installable files and release zip into the build folder.
    `install-adapter` copies them into Micro-Manager. Details: [Building per OS](../dev/building.md).

## 4. Verify the installation

- **Micro-Manager GUI**: open *Devices → Hardware Configuration Wizard* and confirm **ZWOASI** appears in the device list.
- **Python (optional check, no camera required)**:

  ```powershell
  pixi run -e test python -c "import sys; from pymmcore_plus import CMMCorePlus; print(CMMCorePlus(mm_path=sys.argv[1]).getAvailableDevices('ZWOASI'))" "C:\Program Files\Micro-Manager-2.0"
  ```

  This should print `('ZWOASI-Camera',)`.

## 5. First test

Run the quickstart demo script from the repository folder (or follow the GUI guide below):

```powershell
pixi run -e test python examples/quickstart.py "C:\Program Files\Micro-Manager-2.0"
```

Next: [Micro-Manager GUI](micro-manager.md) or [pymmcore-plus](pymmcore-plus.md)
