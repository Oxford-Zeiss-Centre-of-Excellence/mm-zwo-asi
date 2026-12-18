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

Copy `libmmgr_dal_ZWOASI.so.0`, `libASICamera2.so` and
`libASICamera2.so.1.42` from the zip into the folder Micro-Manager loads
adapters from (for pymmcore-plus: the folder `mmcore find` prints). The
adapter finds the SDK next to itself (`RPATH=$ORIGIN`).

Or build and copy it:

```bash
pixi run build-release                         # fetches the pinned ZWO SDK, builds, tests, zips
pixi run -e hw install-adapter --mm /path/to/Micro-Manager
```

`mmcore install` downloads Windows and macOS builds only; on Linux,
Micro-Manager is built from source (see micro-manager.org), and the adapter
folder is wherever your MMCore looks.

## 4. First test

```bash
pixi run -e test python examples/quickstart.py /path/to/Micro-Manager
```

Then [pymmcore-plus](pymmcore-plus.md).
