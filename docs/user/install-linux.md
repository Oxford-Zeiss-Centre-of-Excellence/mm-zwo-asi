# Install on Linux (x64)

!!! summary "Quick overview"
    1. No kernel driver is needed—install ZWO's **udev rule** so you can open the camera without `root`, and raise `usbfs_memory_mb` to **200**.
    2. Download the release zip and copy `libmmgr_dal_ZWOASI.so.0`, `libASICamera2.so.1.42`, and the `libASICamera2.so` symlink into your Micro-Manager folder.
    3. Load **ZWOASI → ZWOASI-Camera**.

    Supported systems: x64 with `glibc ≥ 2.17` and `libstdc++` from GCC ≥ 11
    (Ubuntu 22.04+, Debian 12+). Raspberry Pi / aarch64 is [planned for later](../dev/roadmap.md).

## 1. Set up USB permissions (udev rule) and buffer size

On Linux there is **no kernel driver**—the ZWO SDK uses **libusb** (`libusb-1.0-0`,
already installed on most desktops). However, Linux defaults to a **16 MB** USB buffer
(`usbfs_memory_mb`), which causes large 122 MB ASI6200 frames to time out.

=== "Using the release zip (recommended)"

    Download the release zip first (step 2 below), then run these commands using the
    `asi.rules` file inside its `linux` folder:

    ```bash
    sudo install -D -m 0644 asi.rules /etc/udev/rules.d/99-zwo-asi.rules
    sudo udevadm control --reload-rules
    sudo udevadm trigger --subsystem-match=usb --attr-match=idVendor=03c3
    sudo sh -c 'echo 200 > /sys/module/usbcore/parameters/usbfs_memory_mb'
    ```

=== "Using pixi"

    ```bash
    pixi run install-driver            # shows the sudo commands and asks first
    pixi run install-driver-check      # report only
    python3 tools/install_driver.py linux --print-only   # just print the commands
    ```

ZWO's udev rule automatically sets `usbfs_memory_mb = 200` whenever a ZWO camera is
plugged in. Alternatively, you can add `usbcore.usbfs_memory_mb=200` to your kernel
command line.

To verify:

```bash
cat /sys/module/usbcore/parameters/usbfs_memory_mb   # should print 200
lsusb -d 03c3:                                       # should list your camera
```

The adapter also exposes `usbfs_memory_mb` as a read-only property and logs a
warning if it is below 200.

## 2. Install the ZWOASI adapter

`mmcore install` only downloads Windows and macOS builds. On Linux, Micro-Manager
is built from source (see <https://micro-manager.org>), so copy the adapter into the
folder where your Micro-Manager / MMCore loads device adapters.

=== "Release zip (recommended)"

    1. Download [`zwo-asi-microscopy-<version>-di75-linux-64.zip`][releases page] from the [releases page].
    2. Unzip and copy `libmmgr_dal_ZWOASI.so.0`, `libASICamera2.so.1.42`, and the
       `libASICamera2.so` symlink into your Micro-Manager adapter folder. The adapter
       finds the SDK library next to itself (`RPATH=$ORIGIN`).
    3. Use the `asi.rules` file inside the zip for step 1 if you haven't already.

=== "Build from source (developers)"

    --8<-- "docs/user/_pixi.md:intro"

    --8<-- "docs/user/_pixi.md:unix"

    --8<-- "docs/user/_pixi.md:common"

    ```bash
    pixi run build-release                       # fetch-sdk + cmake --workflow --preset release-linux
    pixi run -e hw install-adapter --mm "/path/to/Micro-Manager"
    ```

    `build-release` downloads the pinned ZWO SDK (hash-checked), builds, runs the
    tests, and writes the installable files and release zip into the build folder.
    `install-adapter` copies them into Micro-Manager. Details: [Building per OS](../dev/building.md).

## 3. Verify the installation

- **Micro-Manager GUI**: open *Devices → Hardware Configuration Wizard* and confirm **ZWOASI** appears in the list.
- **Python (optional check, no camera required)**:

  ```bash
  pixi run -e test python -c "import sys; from pymmcore_plus import CMMCorePlus; print(CMMCorePlus(mm_path=sys.argv[1]).getAvailableDevices('ZWOASI'))" "/path/to/Micro-Manager"
  ```

  This should print `('ZWOASI-Camera',)`.

## 4. First test

```bash
pixi run -e test python examples/quickstart.py /path/to/Micro-Manager
```

Next: [pymmcore-plus](pymmcore-plus.md)
