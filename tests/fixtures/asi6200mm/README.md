# ASI6200MM Pro fixtures

**Not captured yet.** The loaned camera needs the ZWO driver installed first.
Then close Micro-Manager and every other camera program, put the cap on, and run:

```
pixi run -e hw capture-fixtures
```

See [`tools/phase0/README.md`](../../../tools/phase0/README.md) for the
steps and [`../README.md`](../README.md) for the file schema.

The run writes `camera_info.json`, `controls.json`, `gain_offset.json`,
`modes.json`, `roi_limits.json`, `timings.json`, `presets.json`,
`capture_meta.json` and `darks/` here. Commit the JSON files and the bin-4
darks. The bin-1 and bin-2 `.npy` files are git-ignored because of their size.

Until then, the fake SDK must not read this folder (it holds no JSON yet).
