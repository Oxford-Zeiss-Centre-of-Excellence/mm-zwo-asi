# Phase 0: bring-up of the loaned ZWO ASI6200MM Pro

This phase has two goals:

1. Check that the camera works on this PC with Micro-Manager's **official** ZWO adapter.
2. Record how the camera behaves through the SDK, as test fixtures for our own adapter.

The camera is on loan, so do both while it is on the desk.

| Script | Talks to the camera through | Writes |
|---|---|---|
| `smoke_official.py` | pymmcore-plus → Micro-Manager `ZWO` / `MM_ASICam` | `tools/phase0/out/<timestamp>/results.{json,md}` |
| `capture_fixtures.py` | `ASICamera2` directly (ctypes) | `tests/fixtures/asi6200mm/` |

The other files here are helpers: `sdk_path.py` finds the SDK and the MM
folder and checks USB, `asi_sdk.py` is the ctypes binding, and `sim_sdk.py`
is a simulated camera used by `--simulate`.

The camera at a glance: IMX455 sensor, 9576 × 6388 pixels at 3.76 µm, a
native 16-bit ADC, a TEC cooler, and about **122 MB per full 16-bit frame**.

Plan for about 45 minutes. Most of that is cooling and the bin-1 streaming.

---

## 0. Before you start

- Connect the camera to a **USB 3** port on the PC itself, not on a hub.
- Plug in the **12 V supply**. Without it the cooler does nothing, though
  imaging still works.
- Close ASICap, SharpCap, NINA, Micro-Manager and any Python session that
  might hold the camera. The SDK allows only one owner at a time.
- Have pixi set up for this repo. The commands below use the `hw`
  environment, which has `zwoasi`, `pymmcore-plus` and `numpy`.

## 1. Install the ZWO camera driver (Windows)

1. Download and run the **ZWO camera driver** from
   <https://www.zwoastro.com/software/camera-driver/>.
2. Unplug the camera and plug it back in.
3. Check that Windows sees it, in PowerShell:

   ```powershell
   Get-PnpDevice | ? InstanceId -match 'VID_03C3'
   ```

   The camera (`USB\VID_03C3&PID_620B\…`, "ASI6200MM Pro") must show
   **Status `OK`**. In Device Manager, it should not have a yellow warning icon.

   Before the driver is installed it shows `Error`, with
   `ConfigManagerErrorCode 28` (no driver). That is the state the camera was
   in on 2026-12-18.

## 2. Install Micro-Manager (nightly) with pymmcore-plus

```powershell
pixi run -e hw mmcore install                 # -> %LOCALAPPDATA%\pymmcore-plus\mm\Micro-Manager_<date>
pixi run -e hw mmcore list                    # shows where it went
```

By default `smoke_official.py` uses the install that pymmcore-plus selects (see `mmcore list` and `mmcore use`). To use a
different folder, pass `--mm-path <folder>` (or use `mmcore install --dest <dir>`).

The Windows nightly from 2026-12-16 includes `mmgr_dal_ZWO.dll`. It does
**not** include the two ZWO libraries that adapter needs: `ASICamera2.dll`
and `EFW_filter.dll`. Step 3 adds them.

## 3. Copy the ZWO DLLs into the Micro-Manager folder

The adapter needs both DLLs, **even with no filter wheel attached**. If
either one is missing, Windows will not load `mmgr_dal_ZWO.dll`, and
Micro-Manager just says the adapter failed to load.

| File | Where to get it |
|---|---|
| `ASICamera2.dll` (64-bit) | ZWO *ASI Camera SDK* for Windows (<https://www.zwoastro.com/software/> → For Developers), zip path `ASI SDK\lib\x64\ASICamera2.dll` (V1.42) |
| `EFW_filter.dll` (64-bit) | ZWO *EFW SDK* for Windows, same page, `lib\x64\EFW_filter.dll` |

```powershell
$MM = (Get-ChildItem "$env:LOCALAPPDATA\pymmcore-plus\mm" -Directory | Sort-Object Name | Select-Object -Last 1).FullName
Copy-Item "<unzipped>\ASI SDK\lib\x64\ASICamera2.dll" $MM
Copy-Item "<unzipped EFW SDK>\lib\x64\EFW_filter.dll"  $MM
pixi run -e hw smoke-official --preflight-only     # all three files must show [ok]
```

The preflight lists anything still missing, with the exact source and
destination to copy.

`capture_fixtures.py` finds `ASICamera2.dll` in this order:

1. `--sdk-lib <file or folder>`
2. the `ZWO_ASI_LIB` environment variable
3. `--mm-path`
4. `<repo>/third_party/**`
5. the pixi env
6. the system path

## 4. Smoke test with the official adapter

```powershell
pixi run -e hw smoke-official
# options: --frames 100 --buffer-mb 4096 --target-temp -10 --cool-seconds 180
#          --exposure-ms 10 --hw-sessions-dir <your project's hw-sessions folder>
```

What it does, in order:

1. **Preflight.** Checks the MM folder for the three DLLs.
2. **Loads the adapter.** Loads `ZWO` / `MM_ASICam` and lists the cameras it
   sees. If it sees none, the script stops with a checklist and the Windows
   USB status.
3. **Sets the circular buffer.** Calls
   `setCircularBufferMemoryFootprint(--buffer-mb)` **before** any
   acquisition and reads it back. The MM default (a few hundred MB) holds
   only 1–2 bin-1 frames.
4. **Sets the format.** `PixelType = RAW16` and the chosen exposure.
5. **Snaps.** One snap each at **bin 1** and **bin 4**, reporting shape,
   dtype, min/mean/max, time and BitDepth.
6. **Cooling.** Turns the cooler on at `--target-temp` and logs CCD
   temperature and cooler power for `--cool-seconds`.
7. **Sequence acquisition.** `startSequenceAcquisition` of `--frames` frames
   at **bin 4**, then **bin 1**. It reports fps, MB/s, buffer overflow,
   *suspected drops* (gaps over 1.5× the median frame interval) and the frames
   that arrived after the stop.
8. **Cooler at the end:**
   - If it was **on** when the script started: it stays on and the original
     target is restored.
   - If it was **off**: it is **left on** at the test target. Switching it
     straight off is not allowed (thermal shock).
   - With `--cooler-off`: the target is raised in 5 °C steps to
     `--warmup-to` (15 °C), waiting for the sensor at each step, and then the
     cooler is switched off.
9. **Unloads all devices**, which closes the camera.

Output goes to `tools/phase0/out/<timestamp>/results.json` and
`results.md`. The `.md` file uses the hardware-session report layout. Copy it to
`docs/dev/hw-sessions/zwo-phase0-<timestamp>.md`, or to the folder named by
`ZWO_HW_SESSIONS_DIR` (your own project's hardware-session folder).

`--hw-sessions-dir <that folder>` does the copy for you. Fill in the
"Operator" line.

Exit codes:

| Code | Meaning |
|---|---|
| 0 | all checks PASS or WARN |
| 1 | a check failed |
| 2 | Python dependencies missing |
| 3 | preflight failed or the adapter did not load |
| 4 | no camera found |
| 5 | the camera could not be opened (busy) |

### Official-adapter quirks to look for in the results

These come from reading `DeviceAdapters/ZWO/MyASICam2.cpp`:

- **It does not stop after N frames.** The sequence thread ignores
  `numImages` and runs until it is stopped. The script stops it explicitly
  and reports *extra after stop*.
- **Short `ASIGetVideoData` wait.** The adapter waits `2 * exposure_ms`,
  without ZWO's recommended `+500 ms`. At short exposures with bin-1 frames
  that means many timed-out polls. Compare the fps with `timings.json`
  from step 5.
- **Exposure is rounded down.** `GetExposure()` truncates to whole
  milliseconds.
- **Changing the bin rescales the old ROI.** Going from bin 4 back to bin 1
  gives a width of 9568, not 9576. The script calls `clearROI()` after every
  bin change.
- **The camera does not report its own drops through MM.** Only the gaps in
  frame intervals hint at them. `capture_fixtures.py` reads
  `ASIGetDroppedFrames` directly.

## 5. Capture the fixtures (SDK directly)

The smoke test closes the camera when it finishes. Also close the
Micro-Manager GUI if it is open. Then put the **lens / C-mount cap on** and run:

```powershell
pixi run -e hw capture-fixtures                  # asks you to confirm the cap is on
pixi run -e hw capture-fixtures --cap-on         # you confirm on the command line instead
pixi run -e hw capture-fixtures --cap-on --no-bin1-dark --cool-to -10
```

It writes these files to `tests/fixtures/asi6200mm/` (the schema is in
[`tests/fixtures/README.md`](../../tests/fixtures/README.md)):

- `camera_info.json`: the `ASI_CAMERA_INFO` fields, plus the SDK version and
  the serial number (redacted unless you pass `--keep-serial`)
- `controls.json`: every control's caps and its current value at power-on
- `gain_offset.json` (`ASIGetGainOffset`) and `modes.json` (`ASIGetCameraSupportMode`)
- `roi_limits.json`: the largest ROI at each bin, plus **probes** that try
  illegal sizes and start positions on purpose and record the SDK's error codes
- `timings.json`: snap time and RAW16 video fps at each bin, with
  `ASIGetDroppedFrames`
- `darks/*.npy` and `darks/summary.json`: darks at the presets
  **highest_dr** (gain 0 + `Offset_HighestDR`), **hcg** (gain 100, the HCG
  switch point, + `Offset_LowestRN`) and **unity**, at bins 1, 2 and 4.
  For each frame the summary has mean, std, min, 0.1th percentile, the
  fraction of zero pixels and the low-bit usage.
- `presets.json`: the recommended gain and offset per preset, marked
  `validated` only if no dark pixel was 0 ADU
- `capture_meta.json`: the tool version, SDK DLL fingerprint, arguments and exit code

**Disk use.** A bin-1 dark is 122 MB, so the full set is about 0.5 GB.
`--no-bin1-dark` brings that down to about 115 MB. Bin-1 and bin-2 `.npy`
files are git-ignored. Commit the JSON files and the bin-4 darks.

**Safety.** Video capture is always stopped in a `finally`, and the camera is
always closed, even after Ctrl+C. The cooler is only changed with
`--cool-to`, and it is never switched off.

If any preset is **not validated** (some dark pixels at 0), the script exits
with code 1. Raise that preset's offset and re-run with `--force`.

## 6. Linux / Raspberry Pi notes (for the SBC build)

- **Permissions.** Install `asi.rules` from the Linux SDK into
  `/etc/udev/rules.d/`, then run `sudo udevadm control --reload` and replug
  the camera.
- **USB memory limit.** Linux limits **usbfs memory to 16 MB** by default.
  A 122 MB frame cannot be transferred under that limit, and you will see
  timeouts and dropped frames. Raise it to at least 200 MB:

  ```bash
  cat /sys/module/usbcore/parameters/usbfs_memory_mb          # check
  echo 200 | sudo tee /sys/module/usbcore/parameters/usbfs_memory_mb   # until reboot
  ```

  To make it permanent on a Raspberry Pi, append `usbcore.usbfs_memory_mb=200`
  to `/boot/firmware/cmdline.txt`. On other distros, add it to the kernel
  command line in GRUB.

  The scripts print this value in their "no camera" diagnostics and warn
  when it is below 200.
- **Library.** The SDK library is `lib/armv8/libASICamera2.so` for aarch64
  and `lib/x64/` for PCs. Point to it with `--sdk-lib` or `ZWO_ASI_LIB`.

## 7. Testing the scripts without the camera

```powershell
# full capture pipeline against a simulated ASI6200 (placeholder numbers; refuses tests/fixtures)
python tools/phase0/capture_fixtures.py --simulate --out-root $env:TEMP\fx --yes --no-bin1-dark

# smoke-test logic against Micro-Manager's DemoCamera (developer override)
pixi run -e hw smoke-official --adapter DemoCamera --device DCam --frames 30 --buffer-mb 1024

# where the scripts would look for the SDK / MM folder, and what USB shows
python tools/phase0/sdk_path.py
```

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| `Cameras found: 0` / "no ASI camera connected" | Driver not installed (PnP `Error`, code 28), a USB2 port or hub, or another program holds the camera |
| `load adapter: FAIL` with all three DLLs present | 32-bit DLL or one from a different SDK version, or the VC++ 2015–2022 x64 runtime is missing |
| `initialize: FAIL` | The camera is open in ASICap, SharpCap, NINA or another MM session |
| Bin-1 sequence overflows | `--buffer-mb` too small, or the host cannot keep up; check RAM |
| Bin-1 fps far below ~3 fps | USB2 port (see `USB Host` in the report), or `USBTraffic` / `BandWidth` too low |
| Cooler `WARN`, temperature not falling | No 12 V supply |
| `presets ... NOT validated` | The offset is too low for that gain (darks clipped at 0); raise the offset |
