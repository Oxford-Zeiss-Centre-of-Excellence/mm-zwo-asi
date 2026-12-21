# Cooling

!!! summary "Key points"
    - The cooler holds at most about **27 °C below ambient** (at 100 % power).
      Aim for **ambient − 20 °C** (about 75 % power) and keep power below
      90 % so the cooler has headroom to regulate smoothly.
    - **Closing the camera turns the cooler off.** Keep Micro-Manager (or
      your script) open while you need the sensor cold.
    - To protect the sensor from sudden temperature swings, closing first raises
      the target in 5 °C steps for up to *Cooler warm-up on close (s)* (default
      180 s), then turns cooling off.
    - Cooling requires the external **12 V power supply** plugged in.

## Recommended workflow

1. Plug in the 12 V / 3 A power supply (it powers the cooler and fan only; the camera still works over USB without it, just without cooling).
2. Turn on `Cooler Switch` and set `Target Temperature` to **ambient − 20 °C**.
3. Wait **10–15 minutes** until `CCDTemperature` stabilizes and `Cooler Power Percentage` stays below **90 %**.
4. Take your dark frames at that same temperature.
5. Keep Micro-Manager open during your session. When you close it, the adapter warms the sensor up gradually (set `Cooler warm-up on close (s)` to `0` only if you want immediate shut-off).

If you cool far below the dew point, turn on `Anti-dew Switch` to warm the sensor
window and prevent condensation.

## Measured performance (ASI6200MM Pro, 2026-12-18)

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

Next: [Calibrate your camera](calibration.md)
