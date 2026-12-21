# Micro-Manager GUI

!!! summary "Quick overview"
    Open *Devices → Hardware Configuration Wizard* and add **ZWOASI → ZWOASI-Camera**.
    Then set *Tools → Options → Sequence buffer size* to **2048–4096 MB** and choose
    a recommended gain/offset preset (**Gain = 0, Offset = 20**).

The screenshots below use a gradient test pattern for demonstration; the steps
are identical with a real camera.

Before you begin, close any other program using the camera (ASIStudio, SharpCap,
a second Micro-Manager window, or a Python script). Only one program can open
the camera at a time.

## 1. Start Micro-Manager

Choose an existing configuration file, or select *(none)* to create a new one.

![Micro-Manager startup dialog with the configuration file selector](../assets/img/mm-gui/01-startup.png)

## 2. Add the camera in the Hardware Configuration Wizard

Go to *Devices → Hardware Configuration Wizard → Create new configuration → Next*.
Expand **ZWOASI**, select **ZWOASI-Camera**, and click **Add…**.

*Tip:* click anywhere in the list and type `ZWOA` to jump straight to it;
available adapters appear before the "(unavailable)" group.

![Wizard step 2: ZWOASI expanded, ZWOASI-Camera selected](../assets/img/mm-gui/02-wizard-add-zwoasi.png)

## 3. Choose which camera to open {#3-choose-which-camera}

The startup setting **Camera** lists connected cameras by index and model name,
for example `0: ZWO ASI6200MM Pro`. Select your camera and click **OK**.

![Pre-initialisation dialog with the Camera property](../assets/img/mm-gui/03-wizard-camera-picker.png)

## 4. Finish the wizard

Confirm **ZWOASI-Camera** shows status **OK**. Click **Next** through the
remaining steps and save your `.cfg` file.

![Wizard with ZWOASI-Camera installed, status OK](../assets/img/mm-gui/04-wizard-installed.png)

## 5. Main window

Once loaded, the status bar displays the full sensor size:
**9576 × 6388 × 2 bytes, 16 bits**.

![Micro-Manager main window after loading the configuration](../assets/img/mm-gui/05-main-window.png)

Before acquiring data:

- Go to *Tools → Options* and set the sequence buffer to at least **2048 MB**
  (a single full-frame ASI6200 image is 122 MB).
- Set **Gain** and **Offset** using a [recommended preset](presets.md) (for
  example, Gain 0 / Offset 20). Too low an offset clips dark pixels to 0.

## 6. Snap an image

Click **Snap** to capture a single frame. The example below shows a gradient
test pattern scaled to 12.5 % zoom.

![A snap with the mock SDK: gradient test pattern](../assets/img/mm-gui/06-snap-mock.png)

## 7. Device Property Browser

Open *Devices → Device Property Browser* to adjust every `Camera-*` setting:

- **Gain**, **Offset**, and read-only **Preset …** hints: see [Presets](presets.md).
  *(Note: `Preset Offset HighestDR` reports ZWO's default of 10, which clips dark
  pixels at gain 0; use **20** instead.)*
- **Cooler Switch**, **Target Temperature**, **Cooler warm-up on close (s)**, **Fan**:
  see [Cooling](cooling.md).
- **Hardware Bin**, **High Speed Mode**, **Binning**, **PixelType**:
  see [Camera properties](properties.md).

![Device Property Browser with the Camera properties](../assets/img/mm-gui/07-property-browser.png)

## Configuration file

A minimal `.cfg` file that automatically applies the recommended preset on startup:

```
Device,Camera,ZWOASI,ZWOASI-Camera
Property,Camera,Camera,0: ZWO ASI6200MM Pro
Property,Core,Initialize,1
Property,Core,Camera,Camera
ConfigGroup,System,Startup,Camera,Gain,0
ConfigGroup,System,Startup,Camera,Offset,20
```

When you close Micro-Manager (or unload the configuration), the adapter gently
ramps the cooler temperature up before turning cooling off. See [Cooling](cooling.md).

Next: [pymmcore-plus](pymmcore-plus.md)
