# Install on Windows

!!! summary "Read this first"
    1. Install ZWO's camera driver (once per PC).
    2. Copy the files of the release zip into your Micro-Manager folder.
    3. Load **ZWOASI → ZWOASI-Camera**.

## 1. Driver

From a clone of this repository:

```
pixi run install-driver
```

This downloads the pinned ZWO driver (V3.29.0.0), checks its SHA256 and its
Authenticode signature (signer *SUZHOU ZWO CO., LTD.*, certificate thumbprint
`E92FD41F…AE8AC`), then starts the installer. **You click through the UAC
and driver-trust prompts yourself**; nothing is installed silently.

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

Without the repository, install "ASI Cameras driver" from ZWO's website.

## 2. Adapter

1. Download `mm-zwo-asi-<version>-di75-win-64.zip` from the releases page.
2. Check that **di75** matches your Micro-Manager: *Help → About* shows the
   device interface version; pymmcore 12.5.1.75 is interface 75.
3. Close Micro-Manager. Copy `mmgr_dal_ZWOASI.dll` **and** `ASICamera2.dll`
   into the Micro-Manager folder (the one with `ImageJ.exe`).
   Micro-Manager's own `ASICamera2.dll` may already be there; ours is the
   same SDK version (1.42). Keep only one.

The official ZWO adapter (`mmgr_dal_ZWO.dll`, device *ASICamera*) can stay
installed: the names do not clash. Do not open the camera from both at once.

## 3. First test

See [Micro-Manager GUI](micro-manager.md) or [pymmcore-plus](pymmcore-plus.md).
