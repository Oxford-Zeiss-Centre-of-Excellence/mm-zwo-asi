# Cooling

!!! summary "Read this first"
    - The cooler holds at most about **27 °C below ambient** (at 100 % power).
      Aim for **ambient − 20 °C** (about 75 % power) and keep the power below
      90 % so it can regulate.
    - **Closing the camera switches the cooler off.** Keep Micro-Manager (or
      your script) open while you need the sensor cold.
    - On close the adapter first raises the target in 5 °C steps for up to
      *Cooler warm-up on close (s)* (default 180 s), then switches the cooler off.
    - The cooler needs the **12 V supply** plugged in.

## Measured (ASI6200MM Pro, 2026-12-18)

| Run | Result |
|---|---|
| From 28.5 °C, target −10 °C | 1.6 °C after ~10 min; power 100 %; drifted back to 2.1 °C — −10 °C not reachable |
| Official adapter, target 5 °C | 41.2 → 8.1 °C in 300 s at 85 % power |
| After closing with the cooler on | the cooler switched off by itself and the sensor warmed to 40.7 °C |
| Warm-up 5 → 20 °C in 5 °C / 60 s steps | sensor at 11.6 °C when the cooler went off |

![Three panels. Left: sensor temperature falls from about 42 to 8.1 degrees C in 300 s towards a 5 degree target, for this adapter and the official adapter, the two curves overlapping. Middle: cooler power rises to 89 and 85 percent. Right: during a stepped warm-up the sensor follows the target from 7.0 to 11.6 degrees C in 180 s](../assets/img/plots/cooling.png)

*Measured on the ASI6200MM Pro, 2026-12-18, cap on, 12 V supply
([data](https://github.com/Oxford-Zeiss-Centre-of-Excellence/zwo-asi-microscopy/blob/main/tests/fixtures/asi6200mm/cooling_curve.json), from the two
[hardware session reports](../dev/hw-sessions/index.md)).*

## Practice

1. Turn on `Cooler Switch`, set `Target Temperature` to ambient − 20 °C.
2. Wait until `CCDTemperature` is stable (10–15 minutes) and
   `Cooler Power Percentage` is below 90 %.
3. Take darks at that temperature.
4. Leave Micro-Manager open. When you close it the adapter warms the sensor
   up gently; set `Cooler warm-up on close (s)` to 0 to skip that.

The 12 V / 3 A supply ZWO specifies powers the cooler and fan only; the camera
runs without it (USB power) but cannot cool.

`Anti-dew Switch` heats the sensor window to stop condensation when cooling
far below the dew point.

Next: [Calibrate your camera](calibration.md)
