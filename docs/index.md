# mm-zwo-asi

A portable Micro-Manager device adapter for ZWO ASI cameras (first target:
ASI6200MM Pro), and a worked template for adding new devices to
Micro-Manager and pymmcore-plus.

Read only as far as you need; each layer links to the next.

## Pick your path

| You are… | Start here | In one line |
|---|---|---|
| A microscope user | [User guide](user/index.md) | Install the driver (Windows) and the adapter zip, then use it from Micro-Manager or Python. |
| A developer | [Developer guide](dev/index.md) | `pixi run ci` builds and tests everything against a fake camera. |
| Adding a new device | [Template guide](dev/template.md) | Which files to copy, in which order, and which tests come with them. |

## The five facts that matter most

1. A full frame is 122 MB: give Micro-Manager a 2–4 GB circular buffer.
2. Software binning does not make the camera faster; `Hardware Bin` or fewer rows do.
3. High Speed Mode only with RAW8.
4. Cooling reaches about ambient − 27 °C; closing the camera switches the cooler off.
5. Use offset ≥ 20 at gain 0.

Details: [Camera facts](user/camera-facts.md).
