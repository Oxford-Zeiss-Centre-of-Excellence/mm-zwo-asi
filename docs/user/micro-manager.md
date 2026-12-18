# Micro-Manager GUI

!!! summary "Read this first"
    *Devices → Hardware Configuration Wizard → Add* **ZWOASI → ZWOASI-Camera**.
    Then raise *Tools → Options → Sequence buffer size* to 2048–4096 MB.

1. Close every other program that uses the camera (ASIStudio, SharpCap, a
   second Micro-Manager, a Python script). Only one process can open it.
2. Start Micro-Manager, open the *Hardware Configuration Wizard*, create a new
   configuration and add **ZWOASI → ZWOASI-Camera**.
3. The pre-initialisation property *Camera* lists the connected cameras as
   `0: ZWO ASI6200MM Pro`. Pick one.
4. Finish the wizard and save the `.cfg`.
5. *Tools → Options*: set the sequence buffer to at least **2048 MB**
   (a full ASI6200 frame is 122 MB).
6. Snap. Then set *Gain* and *Offset* (see [Presets](presets.md)).

A minimal configuration file looks like:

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
