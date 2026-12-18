# Differences from the official adapter

!!! summary "Read this first"
    The official ZWO Micro-Manager adapter (`mmgr_dal_ZWO.dll`, devices
    `MM_ASICam` and `MM_EFW`) is Windows-only. This one runs on Windows, Linux and macOS,
    follows the [camera rules](camera-rules.md), and was measured against the
    official one on the same ASI6200MM Pro.

## Behaviour

"(source)" marks rows taken from reading the official `MyASICam2.cpp`; the
numbers come from the smoke test on the camera.

| Topic | Official adapter | This adapter |
|---|---|---|
| Platforms | Windows | Windows, Linux, macOS (best-effort) |
| Module / device name | `ZWO` / `MM_ASICam` (+ `MM_EFW`) | `ZWOASI` / `ZWOASI-Camera` (both can be installed) |
| `startSequenceAcquisition(n, …)` | ignores `n`, runs until stopped | stops after `n` images |
| Video wait | `2 × exposure` ms (source) | `2 × exposure + max(500, 2 × readout)` ms ([Rule 3](camera-rules.md)) |
| Exposure read-back | truncated to whole ms (source) | µs precision |
| Bin change | rescales the old ROI: bin 4 → 1 gives width 9568 (source) | full frame at the new bin |
| USB traffic (BandWidth) | left as found | maximum on a USB3 host |
| Bin 4 | silently changes hardware-bin/speed settings (dark mean 190.7 vs 202) | `Hardware Bin` explicit, recorded in metadata |
| RAW16 + High Speed Mode (times out in the SDK) | not guarded | refused |
| Hardware bin 3 (stripe beyond column 3176) | not guarded | width ≤ 3176 |
| Settings left by the previous session | not reset by the adapter | every mode set on open |
| Closing with the cooler on | cooler stops at once (ASICloseCamera) | target ramped up first (bounded) |
| Dropped frames | not reported (the smoke test inferred them from arrival gaps) | counted per frame (`ZWOASI-SDKDroppedFrames`) |
| Notable properties | (not compared) | `Fan` speed, `TriggerMode`, `BitDepth`, `Power LED Brightness`, `Cooler warm-up on close (s)`, `usbfs_memory_mb` |
| EFW filter wheel | yes | not yet ([Roadmap](roadmap.md)) |

## Baseline: official adapter on the ASI6200MM Pro

Smoke test 2026-12-18 (`tools/phase0/smoke_official.py`, [report](hw-sessions/20261218-asi6200mm-official-baseline.md)),
MMCore 12.5.1, device interface 75:

| Measurement | Official adapter | Target for this adapter |
|---|---|---|
| Initialise | 3 s | ≤ 3 s |
| Circular buffer | 4096 MB read back | same |
| Snap bin 1 (gain 0, offset 20, 10 ms) | 1.83 s (SDK direct: 0.75 s) | ≤ 0.9 s |
| Snap bin 4 | 0.41 s | — (software bin 4 reads the full sensor) |
| Sequence bin 1 | 3.19 fps, 390 MB/s, 100/100 frames, 2 "suspected" drops | ≥ 3 fps, 0 SDK-reported drops |
| Sequence bin 4 | 6.47 fps, 10 "suspected" drops, dark mean 190.7 (implicit hardware bin) | explicit `Hardware Bin` |
| Cooling (target 5 °C) | 41.2 → 8.1 °C in 300 s at 85 % | same hardware |
| Warm-up 5 → 20 °C, 5 °C / 60 s | sensor 11.6 °C at cooler off | default warm-up profile |

Results of this adapter on the same camera: [Hardware sessions](hw-sessions/index.md).
