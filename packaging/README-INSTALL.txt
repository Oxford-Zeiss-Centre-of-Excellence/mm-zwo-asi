zwo-asi-microscopy — Micro-Manager adapter for ZWO ASI cameras
======================================================

Full documentation: docs/user/ in the source repository.

1. Find your Micro-Manager folder
   - Micro-Manager GUI: the installation folder (contains ImageJ.exe / mmgr_dal_*.dll).
   - pymmcore-plus: `mmcore find` prints the folder `mmcore install` used.
   The adapter's device interface version (the "di75" in this archive's
   name) must equal the one of that Micro-Manager / pymmcore build.

2. Copy EVERY file from this archive's top folder into that folder:
   - the adapter (mmgr_dal_ZWOASI.dll, libmmgr_dal_ZWOASI.so.0 or libmmgr_dal_ZWOASI)
   - the ZWO runtime (ASICamera2.dll, libASICamera2.so*, libASICamera2.dylib)

3. Platform set-up
   - Windows: install the ZWO camera driver (`pixi run install-driver` in the
     source repo, or ZWO's "ASI Cameras driver" installer).
   - Linux: install linux/asi.rules into /etc/udev/rules.d/ AND raise
     usbfs_memory_mb to >= 200 (see docs/user/install-linux.md).
   - macOS: nothing to install.

4. In Micro-Manager's Hardware Configuration Wizard choose
   ZWOASI -> ZWOASI-Camera. With pymmcore-plus:
       core.loadDevice("Camera", "ZWOASI", "ZWOASI-Camera")

Large sensors (ASI6200: 122 MB per 16-bit frame) need a bigger circular
buffer: core.setCircularBufferMemoryFootprint(4096)

Licences are in licenses/.
