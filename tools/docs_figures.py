# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026, the mm-zwo-asi contributors
"""Draw the measured-data plots used in the user guide (English and zh-HK).

    pixi run -e docs docs-figures                 # into docs/assets/img/plots/
    pixi run -e docs python tools/docs_figures.py --out <dir>

Every number comes from a committed fixture in tests/fixtures/asi6200mm/;
nothing is simulated. Each panel is 4 x 4 inches; a figure with n panels is
(4n, 4). The zh-HK labels need a CJK font (Microsoft JhengHei, or Noto Sans
CJK TC / Noto Sans TC); without one the script stops instead of drawing tofu.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
FIX = REPO / "tests" / "fixtures" / "asi6200mm"
OUT = REPO / "docs" / "assets" / "img" / "plots"

PANEL = 4.0  # inches per subplot side
DPI = 150
C1, C2, C3 = "#257de0", "#f47230", "#00b894"  # categorical order; one series = C1
CLIP = "#ec4647"  # zero-value pixels in dark-frame images
INK, INK2 = "#191919", "#666666"
GRID = "#e6e6e6"

LANGS = ("en", "zh-HK")

# Labels. zh-HK terms follow tools/i18n/glossary-zh-HK.md.
T = {
    "fps": {"en": "Frame rate (fps)", "zh-HK": "幀率（fps）"},
    "times_out": {"en": "times out", "zh-HK": "逾時"},
    "sw_bin": {"en": "Software bin {b}", "zh-HK": "軟件合併像素 {b}"},
    "hw_bin": {"en": "Hardware bin {b}", "zh-HK": "硬件合併像素 {b}"},
    "rows": {"en": "Bin 1, 1000 rows", "zh-HK": "合併像素 1，1000 行"},
    "raw8": {"en": "RAW8, full frame", "zh-HK": "RAW8，全幅"},
    "raw8_hsm": {"en": "RAW8 + HSM", "zh-HK": "RAW8 + 高速模式"},
    "raw16_hsm": {"en": "RAW16 + HSM, bin {b}", "zh-HK": "RAW16 + 高速模式，合併像素 {b}"},
    "speed_title": {"en": "Video mode, 1 ms exposure", "zh-HK": "視頻模式，曝光 1 ms"},
    "time_s": {"en": "Time after cooler on (s)", "zh-HK": "開啟冷卻器後時間（秒）"},
    "time_off_s": {"en": "Time after close starts (s)", "zh-HK": "開始關閉後時間（秒）"},
    "temp_c": {"en": "Sensor temperature (°C)", "zh-HK": "感光元件溫度（°C）"},
    "power_pct": {"en": "Cooler power (%)", "zh-HK": "冷卻器功率（%）"},
    "target": {"en": "target {t} °C", "zh-HK": "目標 {t} °C"},
    "target_series": {"en": "target", "zh-HK": "目標"},
    "sensor": {"en": "sensor", "zh-HK": "感光元件"},
    "adapter": {"en": "this adapter", "zh-HK": "本轉接器"},
    "official": {"en": "official adapter", "zh-HK": "官方轉接器"},
    "t_cool": {"en": "Cooling to 5 °C", "zh-HK": "冷卻至 5 °C"},
    "t_power": {"en": "Cooler power", "zh-HK": "冷卻器功率"},
    "t_warm": {"en": "Stepped warm-up (official adapter)", "zh-HK": "分段回溫（官方轉接器）"},
    "warm_y": {"en": "Temperature (°C)", "zh-HK": "溫度（°C）"},
}

CJK_FONTS = ("Microsoft JhengHei", "Noto Sans CJK TC", "Noto Sans TC", "Noto Sans CJK HK")


def tr(key: str, lang: str, **kw) -> str:
    return T[key][lang].format(**kw)


def _cjk_font() -> str:
    """Register and return a Traditional Chinese font, or exit with an error."""
    if sys.platform.startswith("win"):
        for f in ("msjh.ttc", "msjhbd.ttc"):
            p = Path("C:/Windows/Fonts") / f
            if p.is_file():
                font_manager.fontManager.addfont(str(p))
    names = {f.name for f in font_manager.fontManager.ttflist}
    for name in CJK_FONTS:
        if name in names:
            return name
    raise SystemExit(
        "docs_figures: no CJK font for the zh-HK figures (tried: " + ", ".join(CJK_FONTS) + "). "
        "Install one (Windows ships Microsoft JhengHei; Linux: fonts-noto-cjk) and rerun."
    )


class NoCJKFont(RuntimeError):
    pass


def style(lang: str, cjk: str | None) -> None:
    plt.rcdefaults()
    family = [cjk, "DejaVu Sans"] if lang != "en" else ["DejaVu Sans"]
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": family,
        "font.size": 10,
        "axes.edgecolor": INK2,
        "axes.labelcolor": INK,
        "axes.titlecolor": INK,
        "axes.titlesize": 11,
        "axes.grid": True,
        "axes.axisbelow": True,
        "grid.color": GRID,
        "grid.linewidth": 0.8,
        "xtick.color": INK2,
        "ytick.color": INK2,
        "text.color": INK,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "lines.linewidth": 2.0,
        "lines.markersize": 8.0,
        "legend.frameon": False,
        "legend.labelcolor": INK,
        "svg.fonttype": "none",
    })


def save(fig, out: Path, name: str, lang: str) -> Path:
    path = out / (f"{name}.png" if lang == "en" else f"{name}.{lang}.png")
    fig.savefig(path, dpi=DPI, metadata={"Software": None})
    plt.close(fig)
    return path


def load(name: str):
    return json.loads((FIX / name).read_text(encoding="utf-8"))


# --------------------------------------------------------------------------- speed
def speed_rows() -> list[tuple[str, dict, float | None]]:
    """(label key, format kwargs, fps or None for 'times out'), measured 2026-12-18."""
    sm = load("speed_matrix.json")["results"]
    hwq = load("hwbin_quirks.json")

    def pick(hw, hs, b, img, rows="full"):
        (r,) = [r for r in sm if (r["hw"], r["hs"], r["bin"], r["img"], r["rows"]) == (hw, hs, b, img, rows)]
        return r

    rows: list[tuple[str, dict, float | None]] = []
    for b in (1, 2, 3, 4):
        rows.append(("sw_bin", {"b": b}, pick(0, 0, b, 2)["fps"]))
    for b in (2, 4):
        rows.append(("hw_bin", {"b": b}, pick(1, 0, b, 2)["fps"]))
    # hardware bin 3 as the adapter runs it: width limited to 3176 (hwbin_quirks.json)
    clean = _find_clean_check(hwq)
    rows.append(("hw_bin", {"b": 3}, clean["fps"]))
    rows.append(("rows", {}, pick(0, 0, 1, 2, rows=1000)["fps"]))
    rows.append(("raw8", {}, pick(0, 0, 1, 0)["fps"]))
    rows.append(("raw8_hsm", {}, pick(0, 1, 1, 0)["fps"]))
    for b in (1, 3):
        r = pick(0, 1, b, 2)
        assert r["frames_ok"] == 0, "RAW16 + HSM was expected to time out"
        rows.append(("raw16_hsm", {"b": b}, None))
    return rows


def _find_clean_check(obj):
    if isinstance(obj, dict):
        if "clean_check" in obj:
            return obj["clean_check"]
        for v in obj.values():
            r = _find_clean_check(v)
            if r is not None:
                return r
    return None


def fig_speed(out: Path, lang: str) -> Path:
    rows = speed_rows()
    ok = sorted([r for r in rows if r[2] is not None], key=lambda r: r[2])
    bad = [r for r in rows if r[2] is None]
    order = bad + ok  # bottom to top: time-outs at the bottom
    fig, ax = plt.subplots(figsize=(PANEL, PANEL), layout="constrained")
    ys = range(len(order))
    vals = [r[2] or 0 for r in order]
    ax.barh(list(ys), vals, color=C1, height=0.65)
    xmax = max(vals) * 1.18
    for y, (_, _, v) in zip(ys, order):
        if v is None:
            ax.text(0.3, y, tr("times_out", lang), va="center", ha="left", color=INK2, fontstyle="italic")
        else:
            ax.text(v + xmax * 0.01, y, f"{v:.1f}", va="center", ha="left", color=INK, fontsize=9)
    ax.set_yticks(list(ys), [tr(k, lang, **kw) for k, kw, _ in order])
    ax.set_xlim(0, xmax)
    ax.set_xlabel(tr("fps", lang))
    ax.set_title(tr("speed_title", lang), loc="left")
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", length=0)
    return save(fig, out, "speed", lang)


# --------------------------------------------------------------------------- cooling
def fig_cooling(out: Path, lang: str) -> Path:
    cc = load("cooling_curve.json")
    runs = [("adapter", C1, "o"), ("official", C2, "s")]
    fig, axes = plt.subplots(1, 3, figsize=(3 * PANEL, PANEL), layout="constrained")
    ax_t, ax_p, ax_w = axes
    target = cc["runs"]["adapter"]["target_c"]
    for key, color, marker in runs:
        pts = cc["runs"][key]["points"]
        t = [p[0] for p in pts]
        ms = 8 if key == "adapter" else 5  # official run has 10 s sampling: smaller markers
        ax_t.plot(t, [p[1] for p in pts], color=color, marker=marker, markersize=ms, label=tr(key, lang))
        pw = [(p[0], p[2]) for p in pts if p[2] is not None]
        ax_p.plot([a for a, _ in pw], [b for _, b in pw], color=color, marker=marker, markersize=ms,
                  label=tr(key, lang))
    ax_t.axhline(target, color=INK2, linestyle="--", linewidth=1.2)
    ax_t.text(0, target + 0.8, tr("target", lang, t=target), color=INK2, ha="left", va="bottom")
    ax_t.set(xlabel=tr("time_s", lang), ylabel=tr("temp_c", lang), xlim=(-10, 310), ylim=(0, 45))
    ax_t.set_title(tr("t_cool", lang), loc="left")
    ax_t.legend(loc="upper right")
    ax_p.set(xlabel=tr("time_s", lang), ylabel=tr("power_pct", lang), xlim=(-10, 310), ylim=(0, 100))
    ax_p.set_title(tr("t_power", lang), loc="left")
    ax_p.legend(loc="lower right")

    w = cc["warm_up"]
    pts = w["points"]
    # target: step function starting at start_target_c at t=0, +5 C each 60 s
    st_t = [0]
    st_v = [w["start_target_c"]]
    for t, tgt, _ in pts:
        st_t += [t, t]
        st_v += [st_v[-1], tgt]
    ax_w.plot(st_t, st_v, color=INK2, linestyle="--", linewidth=1.2, label=tr("target_series", lang))
    ax_w.plot([p[0] for p in pts], [p[2] for p in pts], color=C1, marker="o", label=tr("sensor", lang))
    ax_w.set(xlabel=tr("time_off_s", lang), ylabel=tr("warm_y", lang), xlim=(-10, 200), ylim=(0, 25))
    ax_w.set_title(tr("t_warm", lang), loc="left")
    ax_w.legend(loc="upper left")
    return save(fig, out, "cooling", lang)


FIGURES = {"speed": fig_speed, "cooling": fig_cooling}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=OUT, help="output folder (default: docs/assets/img/plots)")
    ap.add_argument("--only", nargs="*", choices=sorted(FIGURES), help="draw only these figures")
    args = ap.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    cjk = _cjk_font()
    for name, fn in FIGURES.items():
        if args.only and name not in args.only:
            continue
        for lang in LANGS:
            style(lang, cjk)
            p = fn(args.out, lang)
            print(p.relative_to(args.out.parent) if args.out.parent in p.parents else p.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
