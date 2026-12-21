# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026, the zwo-asi-microscopy contributors
"""tools/docs_figures.py draws every committed plot, in both languages."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
PLOTS = REPO / "docs" / "assets" / "img" / "plots"

pytest.importorskip("matplotlib")


def _module():
    spec = importlib.util.spec_from_file_location("docs_figures", REPO / "tools" / "docs_figures.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _expected(mod) -> set[str]:
    return {f"{n}.png" if lang == "en" else f"{n}.{lang}.png" for n in mod.FIGURES for lang in mod.LANGS}


def test_docs_figures_draws_every_file(tmp_path: Path) -> None:
    mod = _module()
    if any(lang != "en" for lang in mod.LANGS):
        try:
            mod._cjk_font()
        except SystemExit as e:  # e.g. a CI image without CJK fonts: say so, don't pass silently
            pytest.skip(str(e))
    assert mod.main(["--out", str(tmp_path)]) == 0
    made = {p.name for p in tmp_path.glob("*.png")}
    assert made == _expected(mod)
    for p in tmp_path.glob("*.png"):
        assert p.stat().st_size > 10_000, p.name


def test_committed_plots_exist_and_are_used() -> None:
    mod = _module()
    docs = "\n".join(p.read_text(encoding="utf-8") for p in (REPO / "docs").rglob("*.md"))
    for name in _expected(mod):
        assert (PLOTS / name).is_file(), f"run `pixi run -e docs docs-figures`: {name} missing"
        assert f"plots/{name}" in docs, f"{name} is not used on any page"
