# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026, the zwo-asi-microscopy contributors
"""Every lesson example runs on the mock SDK and prints what its page says."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
PY = REPO / "examples" / "python"

# example file -> (extra args, extra env, regexes the output must contain)
CASES = {
    "00_hello.py": ([], {}, [r"^ZWO ASI6200MM Pro$", r"image: \(6388, 9576\) uint16 mean \d+\.\d"]),
    "01_settings.py": ([], {}, [r"after opening: gain 0 offset 20", r"HCG preset:    gain 100 offset 50",
                                r"ROI applied:      \[1002, 502, 2000, 1000\]", r"image: \(1000, 2000\)",
                                r"hardware bin 3: \[0, 0, 3176, 2128\]"]),
    # real time, as `pixi run example py-02` runs it: the rates are the camera's
    "02_sequence.py": ([], {"ZWO_MOCK_TIME_SCALE": "1"}, [r"20 frames of \(2048, 2048\)",
                                                          r"live: newest image \(2048, 2048\)"]),
    "03_cooling.py": (["--warm-up", "5"], {}, [r"^start: 28\.5 C$", r"reached [45]\.\d C \(target 5\.0\)",
                                               r"closed after a [5-9] s warm-up"]),
    "04_dark_calibration.py": (
        ["--frames", "8", "--roi", "0", "0", "256", "256"],
        {"ZWO_MOCK_CAP": "1"},
        [r"8 frames 256x256, gain 0 / offset 20",
         r"offset \(median\) 20[12]\.\d+ ADU, read noise \(median\) 3\.\d+ ADU",
         r"wrote conditions\.json, hot_pixels\.csv, offset\.npy, read_var\.npy"],
    ),
}


def run_example(name: str, adapter_dir: Path, args: list[str], env: dict, tmp: Path) -> str:
    e = dict(os.environ, ZWO_MOCK_TIME_SCALE="0.05", ZWO_MOCK_MODEL="asi6200mm")
    e.update(env)
    e.pop("ZWO_MOCK_FIXTURE", None)
    r = subprocess.run([sys.executable, str(PY / name), str(adapter_dir), *args], cwd=tmp, env=e,
                       capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout


@pytest.mark.parametrize("name", sorted(CASES))
def test_example_runs_on_the_mock(name: str, adapter_dir: Path, build_info: dict, tmp_path: Path) -> None:
    if not build_info["mock_sdk"]:
        pytest.skip("adapter was built against the real SDK")
    args, env, patterns = CASES[name]
    out = run_example(name, adapter_dir, [*args, "--out", str(tmp_path / "out")] if name.startswith("04") else args,
                      env, tmp_path)
    for p in patterns:
        assert re.search(p, out, re.MULTILINE), f"{p!r} not in:\n{out}"


def test_dark_calibration_outputs(adapter_dir: Path, build_info: dict, tmp_path: Path) -> None:
    if not build_info["mock_sdk"]:
        pytest.skip("adapter was built against the real SDK")
    import numpy as np

    out = tmp_path / "cal"
    run_example("04_dark_calibration.py", adapter_dir,
                ["--frames", "4", "--roi", "0", "0", "128", "64", "--out", str(out), "--save-stack"],
                {"ZWO_MOCK_CAP": "1"}, tmp_path)
    off, var = np.load(out / "offset.npy"), np.load(out / "read_var.npy")
    stack = np.load(out / "stack.npy")
    assert off.shape == var.shape == (64, 128) and off.dtype == np.float32
    assert stack.shape == (4, 64, 128) and stack.dtype == np.uint16
    np.testing.assert_allclose(off, stack.mean(axis=0), atol=1e-3)  # Welford == two-pass
    np.testing.assert_allclose(var, stack.var(axis=0, ddof=1), rtol=1e-4, atol=1e-3)
    cond = json.loads((out / "conditions.json").read_text(encoding="utf-8"))
    assert cond["frames"] == 4 and cond["roi"] == [0, 0, 128, 64]
    assert (out / "hot_pixels.csv").read_text(encoding="utf-8").startswith("y,x,offset_adu,sigma_adu,kind\n")
