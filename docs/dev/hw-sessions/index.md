# Hardware sessions

!!! summary "Read this first"
    One dated report per real-camera run: setup, every check with its
    result, measured numbers and what changed because of them. Rules in
    [camera rules](../camera-rules.md) link back to the session that found
    them.

| Date | Camera | Adapter | Report |
|---|---|---|---|
| 2026-12-18 | ASI6200MM Pro | official `ZWO` (baseline, Phase 0) | [Official adapter baseline](20261218-asi6200mm-official-baseline.md) |
| 2026-12-18 | ASI6200MM Pro | zwo-asi-microscopy 0.1.0 (15/15 hardware tests) | [Adapter on the real camera](20261218-asi6200mm-adapter.md) |

## Writing a report

Copy the structure of the last report:

1. **Setup**: date, host, OS, USB host controller, power supply, ambient
   temperature, SDK / driver / MMCore versions, adapter commit (`build_info.json`).
2. **Results table**: one row per check: name, PASS/WARN/FAIL, measured values.
   The `HW-RESULT` lines printed by `test_hardware.py -s` go here.
3. **Comparison** with the baseline ([differences](../differences-official.md)).
4. **Findings**: what surprised you, and the rule, fix or fixture it became.
5. **Raw log**: path of the pytest log and JUnit XML.

Name it `YYYYMMDD-<camera>-<topic>.md` in this folder and add a row above.

Next: [2026-12-18 adapter on the camera](20261218-asi6200mm-adapter.md)
