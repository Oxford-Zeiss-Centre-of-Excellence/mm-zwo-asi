# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026, the zwo-asi-microscopy contributors
"""Run a lesson example: `pixi run example py-00` ... `py-04`, `cpp-00` ...

    pixi run example py-02                       # on the mock SDK build
    pixi run example py-02 --mm "C:/Program Files/Micro-Manager-2.0"   # real camera
    pixi run example py-04 -- --frames 32        # arguments after -- go to the example

Python examples get the adapter folder as their first argument: --mm if given,
else build/<os>-mock/adapter. On the mock: ZWO_MOCK_TIME_SCALE 0.05 (20x
faster; py-02 and cpp-01 real time), py-03 gets --warm-up 10, py-04 ZWO_MOCK_CAP=1 (lens
cap on: dark frames).
C++ examples are the executables built by `pixi run build` (build/<os>-mock/examples/cpp);
with --release, the ones built against ZWO's SDK by `pixi run build-release`
(build/<os>-release/examples/cpp), for the real camera.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
OS = "win" if sys.platform.startswith("win") else ("macos" if sys.platform == "darwin" else "linux")
MOCK_ADAPTER = REPO / "build" / f"{OS}-mock" / "adapter"


def find(lang: str, num: str, release: bool = False) -> Path:
    if lang == "py":
        hits = sorted((REPO / "examples" / "python").glob(f"{num}_*.py"))
    else:
        exe = ".exe" if OS == "win" else ""
        hits = sorted((REPO / "build" / f"{OS}-{'release' if release else 'mock'}" / "examples" / "cpp").glob(f"{num}_*{exe}"))
        hits = [h for h in hits if h.suffix in ("", ".exe")]
    if not hits:
        raise SystemExit(f"no example {lang}-{num}" + (f" (run `pixi run {'build-release' if release else 'build'}` first)" if lang == "cpp" else ""))
    return hits[0]


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    extra: list[str] = []
    if "--" in argv:
        i = argv.index("--")
        argv, extra = argv[:i], argv[i + 1:]
    ap = argparse.ArgumentParser(description="Run a lesson example (py-NN or cpp-NN).")
    ap.add_argument("name", help="py-00 ... py-04, cpp-00 ... cpp-01")
    ap.add_argument("--mm", help="Micro-Manager folder with the real adapter (default: the mock build)")
    ap.add_argument("--release", action="store_true",
                    help="C++: run the build against ZWO's SDK (pixi run build-release), for the real camera")
    args = ap.parse_args(argv)
    try:
        lang, num = args.name.split("-", 1)
        assert lang in ("py", "cpp") and num.isdigit()
    except (ValueError, AssertionError):
        ap.error("name is py-NN or cpp-NN, e.g. py-00")
    path = find(lang, num.zfill(2), args.release)
    env = dict(os.environ)
    num = num.zfill(2)
    if not (args.mm or args.release):
        # py-02 / cpp-01 stream: real time, so reading keeps up as on the camera
        env.setdefault("ZWO_MOCK_TIME_SCALE", "1" if (lang, num) in (("py", "02"), ("cpp", "01")) else "0.05")
        if (lang, num) == ("py", "03") and not any(a.startswith("--warm-up") for a in extra):
            extra += ["--warm-up", "10"]  # the adapter's warm-up runs in real time
        if (lang, num) == ("py", "04"):
            env.setdefault("ZWO_MOCK_CAP", "1")
    if lang == "py":
        mm = args.mm or str(MOCK_ADAPTER)
        if not args.mm and not (MOCK_ADAPTER / "build_info.json").is_file():
            raise SystemExit("no mock build: run `pixi run build` first")
        cmd = [sys.executable, str(path), mm, *extra]
    else:
        cmd = [str(path), *extra]
    return subprocess.call(cmd, env=env, cwd=REPO)


if __name__ == "__main__":
    raise SystemExit(main())
