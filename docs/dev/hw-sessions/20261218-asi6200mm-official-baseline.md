# ZWO ASI6200MM Pro - Phase 0 smoke test (official MM adapter) 2026-12-18 13:22

- Operator: (fill in)
- Tool: tools/phase0/smoke_official.py 0.1.0
- Report written: 2026-12-18T13:32:11+00:00
- Micro-Manager: <...>\Micro-Manager_2.0.3_20261216
- MMCore: MMCore version 12.5.1 / Device API version 75, Module API version 10
- Host: Windows-11-10.0.26200-SP0, Python 3.12.16
- Result: 10 PASS, 0 FAIL, 2 WARN, 0 skipped

| Check | Result | Detail |
|---|---|---|
| preflight | PASS | <...>\Micro-Manager_2.0.3_20261216 |
| load adapter | PASS | ZWO/MM_ASICam |
| camera present | PASS | ZWO ASI6200MM Pro |
| initialize | PASS |  |
| USB host | PASS | USB3 |
| circular buffer | PASS | requested 4096 MB, read back 4096 MB |
| PixelType RAW16 | PASS | allowed ['RAW12', 'RAW16', 'RAW8'] |
| snap bin 1 | PASS | 9576x6388 uint16 min 101 mean 202.69 max 1726 in 1.83 s, BitDepth 16 |
| snap bin 4 | PASS | 2392x1596 uint16 min 172 mean 190.69 max 260 in 0.41 s, BitDepth 16 |
| cooler | PASS | 41.2 -> 8.1 C in 300 s (target 5, power 85.0 %) |
| sequence bin 4 | WARN | 100/100 frames 2392x1596, 6.47 fps (49.4 MB/s), overflow False, suspected drops 10, extra after stop 1 |
| sequence bin 1 | WARN | 100/100 frames 9576x6388, 3.19 fps (390.3 MB/s), overflow False, suspected drops 2, extra after stop 1 |

## Libraries

| File | Size | Modified | sha256[:16] |
|---|---|---|---|
| mmgr_dal_ZWO.dll | 110080 | 2026-12-17T06:21:10 | b37e4fcd93fbab48 |
| ASICamera2.dll | 3185664 | 2026-12-18T13:22:13 | 7cca322c572b4712 |
| EFW_filter.dll | 91648 | 2026-12-18T13:22:13 | a5940369c38670dd |

## Circular buffer

- requested 4096 MB, read back 4096 MB

- capacity: bin 4: 70 frames, bin 1: 562 frames

## Snaps

| Bin | Shape | dtype | min | mean | max | time [s] | BitDepth |
|---|---|---|---|---|---|---|---|
| 1 | 6388x9576 | uint16 | 101 | 202.69 | 1726 | 1.832 | 16 |
| 4 | 1596x2392 | uint16 | 172 | 190.69 | 260 | 0.407 | 16 |

## Cooling

- found: cooler off, target -10 C
- set: target 5 C for 300.0 s
- end: stepped up to 20 C, then cooler off

| t [s] | CCD temp [C] | power [%] |
|---|---|---|
| 0.0 | 41.2 | 0.0 |
| 20.0 | 38.1 | 6.0 |
| 40.0 | 35.3 | 13.0 |
| 60.0 | 32.5 | 24.0 |
| 80.0 | 29.0 | 39.0 |
| 100.0 | 25.8 | 48.0 |
| 120.1 | 22.8 | 57.0 |
| 140.1 | 20.0 | 65.0 |
| 160.1 | 17.5 | 70.0 |
| 180.1 | 15.1 | 72.0 |
| 200.1 | 13.6 | 74.0 |
| 220.1 | 12.3 | 75.0 |
| 240.1 | 11.1 | 77.0 |
| 260.1 | 10.1 | 79.0 |
| 280.1 | 9.1 | 82.0 |
| 300.0 | 8.1 | 85.0 |

## Sequence acquisition

| Bin | Shape | exp [ms] | received | fps | MB/s | overflow | suspected drops | extra after stop | time [s] |
|---|---|---|---|---|---|---|---|---|---|
| 4 | 1596x2392 | 10.0 | 100/100 | 6.47 | 49.4 | False | 10 | 1 | 22.86 |
| 1 | 6388x9576 | 10.0 | 100/100 | 3.19 | 390.3 | False | 2 | 1 | 40.29 |

## Notes

- The official adapter's sequence thread ignores numImages and runs until stopSequenceAcquisition(); 'extra after stop' counts frames that arrived meanwhile.
- Camera-side drops are not visible through MMCore; 'suspected drops' are inferred from gaps > 1.5x the median frame interval. capture_fixtures.py records ASIGetDroppedFrames directly.
- unloadAllDevices() calls ASICloseCamera; note whether the TEC keeps running after the camera is closed (check CCD temperature in ASICap afterwards).

## Session log

```
[13:22:32] Micro-Manager folder: <...>\Micro-Manager_2.0.3_20261216
[13:22:32]   [ok]      ZWO adapter            <...>\Micro-Manager_2.0.3_20261216\mmgr_dal_ZWO.dll
[13:22:32]   [ok]      ASICamera2 (camera SDK) <...>\Micro-Manager_2.0.3_20261216\ASICamera2.dll
[13:22:32]   [ok]      EFW_filter (wheel SDK) <...>\Micro-Manager_2.0.3_20261216\EFW_filter.dll
[13:22:32] preflight: PASS - <...>\Micro-Manager_2.0.3_20261216
[13:22:45] MMCore version 12.5.1  Device API version 75, Module API version 10
[13:22:46] load adapter: PASS - ZWO/MM_ASICam
[13:22:46] cameras seen by the adapter: ['ZWO ASI6200MM Pro']
[13:22:46] camera present: PASS - ZWO ASI6200MM Pro
[13:22:49] initialize: PASS
[13:22:49] USB host: PASS - USB3
[13:22:55] circular buffer: PASS - requested 4096 MB, read back 4096 MB
[13:22:55] PixelType RAW16: PASS - allowed ['RAW12', 'RAW16', 'RAW8']
[13:22:55] exposure 10.0 ms; Gain 0, Offset 20, USBTraffic 100
[13:22:57] snap bin 1: PASS - 9576x6388 uint16 min 101 mean 202.69 max 1726 in 1.83 s, BitDepth 16
[13:22:59] snap bin 4: PASS - 2392x1596 uint16 min 172 mean 190.69 max 260 in 0.41 s, BitDepth 16
[13:22:59] cooler on, target 5 C; polling 300 s every 10 s
[13:22:59]   t=   0.0s  T=41.2 C  power=0.0 %
[13:23:09]   t=  10.0s  T=40.2 C  power=2.0 %
[13:23:19]   t=  20.0s  T=38.1 C  power=6.0 %
[13:23:29]   t=  30.0s  T=36.5 C  power=8.0 %
[13:23:39]   t=  40.0s  T=35.3 C  power=13.0 %
[13:23:49]   t=  50.0s  T=33.8 C  power=20.0 %
[13:23:59]   t=  60.0s  T=32.5 C  power=24.0 %
[13:24:09]   t=  70.0s  T=30.8 C  power=32.0 %
[13:24:19]   t=  80.0s  T=29.0 C  power=39.0 %
[13:24:29]   t=  90.0s  T=27.7 C  power=41.0 %
[13:24:39]   t= 100.0s  T=25.8 C  power=48.0 %
[13:24:49]   t= 110.0s  T=24.5 C  power=54.0 %
[13:24:59]   t= 120.1s  T=22.8 C  power=57.0 %
[13:25:09]   t= 130.1s  T=21.2 C  power=62.0 %
[13:25:19]   t= 140.1s  T=20.0 C  power=65.0 %
[13:25:29]   t= 150.1s  T=18.5 C  power=67.0 %
[13:25:39]   t= 160.1s  T=17.5 C  power=70.0 %
[13:25:49]   t= 170.1s  T=16.2 C  power=72.0 %
[13:25:59]   t= 180.1s  T=15.1 C  power=72.0 %
[13:26:09]   t= 190.1s  T=14.5 C  power=73.0 %
[13:26:19]   t= 200.1s  T=13.6 C  power=74.0 %
[13:26:29]   t= 210.1s  T=13.0 C  power=74.0 %
[13:26:39]   t= 220.1s  T=12.3 C  power=75.0 %
[13:26:49]   t= 230.1s  T=11.8 C  power=76.0 %
[13:26:59]   t= 240.1s  T=11.1 C  power=77.0 %
[13:27:09]   t= 250.1s  T=10.5 C  power=78.0 %
[13:27:19]   t= 260.1s  T=10.1 C  power=79.0 %
[13:27:29]   t= 270.1s  T=9.5 C  power=81.0 %
[13:27:39]   t= 280.1s  T=9.1 C  power=82.0 %
[13:27:49]   t= 290.1s  T=8.6 C  power=84.0 %
[13:27:59]   t= 300.0s  T=8.1 C  power=85.0 %
[13:27:59] cooler: PASS - 41.2 -> 8.1 C in 300 s (target 5, power 85.0 %)
[13:28:22] sequence bin 4: WARN - 100/100 frames 2392x1596, 6.47 fps (49.4 MB/s), overflow False, suspected drops 10, extra after stop 1
[13:29:10] sequence bin 1: WARN - 100/100 frames 9576x6388, 3.19 fps (390.3 MB/s), overflow False, suspected drops 2, extra after stop 1
[13:29:10] --cooler-off: stepping target 5 -> 20 C in 5 C steps
[13:30:10]   target 10 C, sensor 7.0000 C
[13:31:10]   target 15 C, sensor 8.1000 C
[13:32:10]   target 20 C, sensor 11.6000 C
[13:32:10] cooler at end: stepped up to 20 C, then cooler off
[13:32:11] devices unloaded (camera closed)
```

Copy this file to `D:\Projects\TIRF-SIM-Labview\Docs\hw-sessions\zwo-phase0-<timestamp>.md`.
