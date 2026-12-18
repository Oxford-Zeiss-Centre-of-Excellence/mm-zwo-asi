# Python 03: Cooling

!!! info "You'll learn / Needs"
    **You'll learn:** switch the cooler on, wait for the target, and close with the warm-up ramp.
    **Needs:** [02 Sequence](02-sequence.md); on the real camera the 12 V supply plugged in.

## The example

```python title="examples/python/03_cooling.py"
--8<-- "examples/python/03_cooling.py:example"
```

## Run it

```powershell
pixi run example py-03
```

On the mock SDK the example task uses a 20× clock and passes `--warm-up 10`.
Expected output:

```text
start: 28.5 C
   16 s: 9.0 C, cooler 72 %
   32 s: 5.7 C, cooler 85 %
reached 5.5 C (target 5.0) after 34 s
closed after a 10 s warm-up
```

## Step by step

**1. Target, then switch on.** `Target Temperature` is the set point in °C;
`Cooler Switch` turns regulation on.

**2. Wait for it.** Poll `CCDTemperature` and `Cooler Power Percentage`. The
cooler reaches about 27 °C below ambient at 100 % power; a target that needs
more than about 90 % cannot be held steadily. Aim for ambient − 20 °C.

```python
--8<-- "examples/python/03_cooling.py:cool"
```

**3. Close with the warm-up.** The SDK switches the cooler off when the
camera closes, and a cold sensor then warms up abruptly (measured: 1.6 °C
→ 40.7 °C). So on close the adapter first raises the target in steps for up
to `Cooler warm-up on close (s)` seconds (default 180), then switches the
cooler off ([Camera rules](../camera-rules.md#cooler-on-close)).
`unloadAllDevices()` returns when that is done.

```python
--8<-- "examples/python/03_cooling.py:close"
```

Closing switches the cooler off: keep the core open for as long as you need
the sensor cold.

## On the real camera

```powershell
pixi run example py-03 --mm "C:\Program Files\Micro-Manager-2.0"
```

The default target is 5 °C with a 180 s warm-up. Measured on the ASI6200MM
Pro: 41.9 → 8.1 °C in 300 s at 89 % power
([Cooling](../../user/cooling.md)), so give it `--timeout 900` to reach 5 °C.
Below the dew point, also set `Anti-dew Switch` to `on`.

Next: [04 Dark calibration](04-dark-calibration.md)
