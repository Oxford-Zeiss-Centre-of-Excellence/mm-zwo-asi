# Install on Linux (x64)

!!! summary "Read this first"
    1. Install pixi and get this repository.
    2. No kernel driver: install ZWO's udev rule and raise `usbfs_memory_mb`
       (`pixi run install-driver`).
    3. Copy the adapter and `libASICamera2.so*` into your Micro-Manager /
       pymmcore-plus folder.
    4. Load **ZWOASI → ZWOASI-Camera**.

    Details:

    - There is **no kernel driver**. The ZWO SDK talks to the camera through
      **libusb** (`libusb-1.0-0`, installed on most desktops).
    - Install ZWO's **udev rule** so you can open the camera without root.
    - **usbfs_memory_mb must be ≥ 200** or large frames time out. The udev rule
      sets it whenever a ZWO camera is plugged in.
    - Supported: x64 with glibc ≥ 2.17 and libstdc++ from GCC ≥ 11
      (Ubuntu 22.04+, Debian 12+). Raspberry Pi / aarch64 is
      [reserved for later](../dev/roadmap.md).

## 1. Pixi and the repository

--8<-- "docs/user/_pixi.md:intro"

--8<-- "docs/user/_pixi.md:unix"

--8<-- "docs/user/_pixi.md:common"

## 2. udev rule and usbfs

In the repository folder:

```
pixi run install-driver            # shows the sudo commands and asks first
pixi run install-driver-check      # report only
python3 tools/install_driver.py linux --print-only   # just print the commands
```

The commands it runs (after you answer *y*):

```
sudo install -D -m 0644 .cache/zwo/asi.rules /etc/udev/rules.d/99-zwo-asi.rules
sudo udevadm control --reload-rules
sudo udevadm trigger --subsystem-match=usb --attr-match=idVendor=03c3
sudo sh -c 'echo 200 > /sys/module/usbcore/parameters/usbfs_memory_mb'
```

Without pixi, the release zip contains `linux/asi.rules`; run the
same commands with that file.

The default `usbfs_memory_mb` is **16** MB. A 122 MB ASI6200 frame then times
out or drops. ZWO's rule raises it to 200 each time a camera is plugged in, so
nothing is needed at boot. Alternatively add `usbcore.usbfs_memory_mb=200`
to the kernel command line.

Check:

```
cat /sys/module/usbcore/parameters/usbfs_memory_mb   # 200
lsusb -d 03c3:                                       # the camera
```

The adapter also shows `usbfs_memory_mb` as a read-only property and logs a
warning when it is below 200.

## 3. Adapter

`mmcore install` downloads Windows and macOS builds only; on Linux,
Micro-Manager is built from source (see micro-manager.org), and the adapter
folder is wherever your MMCore looks.

=== "Release zip"

    1. Download [`mm-zwo-asi-<version>-di75-linux-64.zip`][releases page] from the [releases page].
    2. Unzip, then copy `libmmgr_dal_ZWOASI.so.0`, `libASICamera2.so.1.42`
       and the `libASICamera2.so` link into the folder Micro-Manager loads
       adapters from. The adapter finds the SDK next to itself
       (`RPATH=$ORIGIN`). `linux/asi.rules` is the udev rule of step 2.


=== "Build from source"

    ```
    pixi run build-release                       # fetch-sdk + cmake --workflow --preset release-linux
    pixi run -e hw install-adapter --mm "/path/to/Micro-Manager"
    ```

    `build-release` downloads the pinned ZWO SDK (hash-checked), builds, runs
    the tests and writes `build/linux-release/adapter/` (the files to
    install) and `build/linux-release/dist/*.zip`. `install-adapter`
    copies the adapter folder into Micro-Manager. Details:
    [Building per OS](../dev/building.md).

Check that Micro-Manager can see it (no camera needed):

```
pixi run -e test python -c "import sys; from pymmcore_plus import CMMCorePlus; print(CMMCorePlus(mm_path=sys.argv[1]).getAvailableDevices('ZWOASI'))" "/path/to/Micro-Manager"
```

It prints `('ZWOASI-Camera',)`. In the Micro-Manager GUI, the Hardware
Configuration Wizard lists **ZWOASI**.

## 4. First test

```bash
pixi run -e test python examples/quickstart.py /path/to/Micro-Manager
```

Next: [pymmcore-plus](pymmcore-plus.md)
