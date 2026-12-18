# Micro-Manager GUI

!!! summary "Read this first"
    *Devices → Hardware Configuration Wizard → Add* **ZWOASI → ZWOASI-Camera**.
    Then raise *Tools → Options → Sequence buffer size* to 2048–4096 MB and
    set a gain/offset preset (gain 0 / offset 20).

The screenshots were taken with the [mock SDK](../dev/mock-sdk.md) build, so
the camera image is a test pattern; with a real camera the steps are the same.

Close every other program that uses the camera first (ASIStudio, SharpCap, a
second Micro-Manager, a Python script). Only one process can open it.

## 1. Start Micro-Manager

Pick an existing configuration file, or *(none)* to create one in the next step.

![Micro-Manager startup dialog with the configuration file selector](../assets/img/mm-gui/01-startup.png)

## 2. Add the camera in the Hardware Configuration Wizard

*Devices → Hardware Configuration Wizard → Create new configuration → Next*.
In the list of available devices, expand **ZWOASI**, select
**ZWOASI-Camera** and click **Add…**. Tip: click in the list and type `ZWOA`
to jump there; available adapters are listed before the "(unavailable)" ones.

![Wizard step 2: ZWOASI expanded, ZWOASI-Camera selected](../assets/img/mm-gui/02-wizard-add-zwoasi.png)

## 3. Choose which camera

The pre-initialisation property **Camera** lists the connected cameras by
index and name, for example `0: ZWO ASI6200MM Pro`. Pick one and click **OK**.

![Pre-initialisation dialog with the Camera property](../assets/img/mm-gui/03-wizard-camera-picker.png)

## 4. Finish the wizard

**ZWOASI-Camera** is listed with status **OK**. Click **Next** through the
remaining steps and save the `.cfg` file.

![Wizard with ZWOASI-Camera installed, status OK](../assets/img/mm-gui/04-wizard-installed.png)

## 5. Main window

After loading, the status line shows the full sensor:
**9576 × 6388 × 2 bytes, 16 bits**.

![Micro-Manager main window after loading the configuration](../assets/img/mm-gui/05-main-window.png)

Before taking data:

- *Tools → Options*: set the sequence buffer to at least **2048 MB**
  (a full ASI6200 frame is 122 MB).
- Set **Gain** and **Offset** from a [preset](presets.md), for example gain 0 /
  offset 20. Low offsets clip dark pixels to 0.

## 6. Snap

**Snap** shows one frame. Below is the mock SDK's gradient test pattern at
12.5 % zoom, not a real image.

![A snap with the mock SDK: gradient test pattern](../assets/img/mm-gui/06-snap-mock.png)

## 7. Device Property Browser

*Devices → Device Property Browser* lists every `Camera-*` property:

- *Gain*, *Offset* and the read-only *Preset …* values: see [Presets](presets.md).
  *Preset Offset HighestDR* is ZWO's suggestion (10), which clips at gain 0; use 20.
- *Cooler Switch*, *Target Temperature*, *Cooler warm-up on close (s)*, *Fan*:
  see [Cooling](cooling.md).
- *Hardware Bin*, *High Speed Mode*, *Binning*, *PixelType*: see [Camera properties](properties.md).

![Device Property Browser with the Camera properties](../assets/img/mm-gui/07-property-browser.png)

## Configuration file

A minimal `.cfg` that also applies the preset at start-up:

```
Device,Camera,ZWOASI,ZWOASI-Camera
Property,Camera,Camera,0: ZWO ASI6200MM Pro
Property,Core,Initialize,1
Property,Core,Camera,Camera
ConfigGroup,System,Startup,Camera,Gain,0
ConfigGroup,System,Startup,Camera,Offset,20
```

Closing Micro-Manager (or unloading the configuration) switches the cooler
off after a warm-up ramp: see [Cooling](cooling.md).

Next: [pymmcore-plus](pymmcore-plus.md)
