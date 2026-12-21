# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2026, the zwo-asi-microscopy contributors
"""Draw the measured-data plots used in the user guide.

    pixi run -e docs docs-figures                 # into docs/assets/img/plots/
    pixi run -e docs python tools/docs_figures.py --out <dir>

Every number comes from a committed fixture in tests/fixtures/asi6200mm/;
nothing is simulated. Each panel is 4 x 4 inches; a figure with n panels is
(4n, 4). The plots are English only, on every language's pages (like the
formulas). The zh-HK labels below are kept for reference; drawing them again
(add "zh-HK" to LANGS) needs a CJK font (Microsoft JhengHei, or Noto Sans TC).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.colors  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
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

LANGS = ("en",)  # English only: zh-HK pages show the English plots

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

T.update({
    "p_highest_dr": {"en": "Highest DR", "zh-HK": "最高動態範圍"},
    "p_hcg": {"en": "HCG", "zh-HK": "高轉換增益（HCG）"},
    "p_lowest_rn": {"en": "ZWO LowestRN", "zh-HK": "ZWO LowestRN"},
    "p_clip_0_10": {"en": "Offset 10 (ZWO HighestDR)", "zh-HK": "偏置 10（ZWO HighestDR）"},
    "go": {"en": "gain {g} / offset {o}", "zh-HK": "增益 {g} / 偏置 {o}"},
    "mean_sd": {"en": "{m:.1f} ± {s:.1f} ADU", "zh-HK": "{m:.1f} ± {s:.1f} ADU"},
    "zeros": {"en": "{n:,} pixels at 0", "zh-HK": "{n:,} 個像素為 0"},
    "zero1": {"en": "1 pixel at 0", "zh-HK": "1 個像素為 0"},
    "adu": {"en": "ADU", "zh-HK": "ADU"},
    "adu_value": {"en": "Pixel value (ADU)", "zh-HK": "像素值（ADU）"},
    "pixels_log": {"en": "Pixels (log scale)", "zh-HK": "像素數目（對數刻度）"},
    "full_view": {"en": "full frame, 8 × 8 mean", "zh-HK": "全幅，8 × 8 平均"},
    "crop_view": {"en": "centre 256 × 256, 1:1", "zh-HK": "中央 256 × 256，1:1"},
    "row_stretch": {"en": "ADU (shared, {lo:.0f}–{hi:.0f})", "zh-HK": "ADU（共用，{lo:.0f}–{hi:.0f}）"},
    "pct_stretch": {"en": "ADU (1st–99.9th percentile)", "zh-HK": "ADU（第 1 至 99.9 百分位）"},
    "long_title": {"en": "10 s dark, gain 100 / offset 50", "zh-HK": "10 秒暗場，增益 100 / 偏置 50"},
    "long_sub": {"en": "centre 256 × 256, 1:1", "zh-HK": "中央 256 × 256，1:1"},
    "offset_map": {"en": "Offset map (16 × 16 mean)", "zh-HK": "偏置圖（16 × 16 平均）"},
    "rn_map": {"en": "Read-noise map σ (16 × 16 mean)", "zh-HK": "讀出噪聲圖 σ（16 × 16 平均）"},
    "rn_hist": {"en": "Per-pixel read noise", "zh-HK": "逐像素讀出噪聲"},
    "sigma_adu": {"en": "σ (ADU)", "zh-HK": "σ（ADU）"},
    "median": {"en": "median {v:.2f}", "zh-HK": "中位數 {v:.2f}"},
})

CJK_FONTS = ("Microsoft JhengHei", "Noto Sans CJK TC", "Noto Sans TC", "Noto Sans CJK HK")


def tr(key: str, lang: str, **kw) -> str:
    if key == "zeros" and kw.get("n") == 1:
        key = "zero1"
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


# --------------------------------------------------------------------------- darks
DARKS = FIX / "darks"
PRESET_PANELS = ("highest_dr", "hcg", "lowest_rn", "clip_0_10")


def _views() -> tuple[dict, dict]:
    meta = load("darks/dark_views.json")
    return meta, {n: np.load(DARKS / f"view_{n}.npz") for n in meta["shots"]}


def _zero_overlay(ax, mask) -> None:
    """Zero-value pixels as small dots, so even one is visible at print size."""
    ys, xs = np.nonzero(mask)
    if xs.size > 500:  # dense: paint the pixels themselves
        rgba = np.zeros(mask.shape + (4,))
        rgba[mask] = matplotlib.colors.to_rgba(CLIP)
        ax.imshow(rgba, interpolation="nearest")
    elif xs.size:
        ax.scatter(xs, ys, s=6, marker="o", color=CLIP, linewidths=0)
        ax.set_xlim(-0.5, mask.shape[1] - 0.5)
        ax.set_ylim(mask.shape[0] - 0.5, -0.5)


def _shot_title(name: str, shot: dict, lang: str) -> str:
    f = shot["frame"]
    return (f"{tr('p_' + name, lang)}\n{tr('go', lang, g=shot['gain'], o=shot['offset'])}, "
            f"{tr('mean_sd', lang, m=f['mean'], s=f['std'])}")


def fig_dark_frames(out: Path, lang: str) -> Path:
    meta, v = _views()
    fig, axes = plt.subplots(2, len(PRESET_PANELS), figsize=(PANEL * len(PRESET_PANELS) + 1.2, 2 * PANEL + 0.6),
                             layout="constrained")
    views = [v[n]["view"] for n in PRESET_PANELS]
    lo = min(float(np.percentile(a, 0.1)) for a in views)
    hi = max(float(np.percentile(a, 99.9)) for a in views)
    for j, name in enumerate(PRESET_PANELS):
        shot = meta["shots"][name]
        d = v[name]
        ax = axes[0, j]
        im0 = ax.imshow(d["view"], cmap="gray", vmin=lo, vmax=hi, interpolation="nearest")
        _zero_overlay(ax, d["view_zero"])
        ax.set_title(_shot_title(name, shot, lang) + "\n" + tr("zeros", lang, n=shot["frame"]["zeros"]),
                     fontsize=9.5, loc="left")
        ax.set_xlabel(tr("full_view", lang), color=INK2, fontsize=9)
        crop = d["crop"]
        ax = axes[1, j]
        c_lo, c_hi = np.percentile(crop, [1, 99.9])
        im1 = ax.imshow(crop, cmap="gray", vmin=c_lo, vmax=c_hi, interpolation="nearest")
        _zero_overlay(ax, crop == 0)
        ax.set_title(tr("zeros", lang, n=shot["crop_zeros"]), fontsize=9.5, loc="left")
        ax.set_xlabel(tr("crop_view", lang), color=INK2, fontsize=9)
        fig.colorbar(im1, ax=ax, location="right", shrink=0.8, pad=0.02).ax.tick_params(labelsize=8)
    for ax in axes.ravel():
        ax.set_xticks([])
        ax.set_yticks([])
        ax.grid(False)
        for sp in ax.spines.values():
            sp.set_visible(False)
    cb = fig.colorbar(im0, ax=axes[0, :], location="right", shrink=0.8, pad=0.01)
    cb.set_label(tr("row_stretch", lang, lo=lo, hi=hi))
    cb.ax.tick_params(labelsize=8)
    axes[1, -1].images[0].colorbar.set_label(tr("pct_stretch", lang), fontsize=9)
    return save(fig, out, "dark_frames", lang)


def fig_dark_hist(out: Path, lang: str) -> Path:
    meta, v = _views()
    n = len(PRESET_PANELS)
    fig, axes = plt.subplots(1, n, figsize=(PANEL * n, PANEL), layout="constrained", sharex=True, sharey=True)
    for ax, name in zip(axes, PRESET_PANELS):
        shot = meta["shots"][name]
        h = v[name]["hist"]
        x = np.arange(h.size)
        ax.fill_between(x, np.where(h > 0, h, np.nan), step="mid", color=C1, alpha=0.35, linewidth=0)
        ax.step(x, np.where(h > 0, h, np.nan), where="mid", color=C1, linewidth=1.2)
        ax.axvline(0, color=CLIP, linewidth=1.5)
        ax.set_yscale("log")
        ax.set_xlim(-20, 1000)
        ax.set_ylim(0.5, 5e7)
        ax.set_title(f"{tr('p_' + name, lang)}, {shot['gain']}/{shot['offset']}\n"
                     f"{tr('zeros', lang, n=shot['frame']['zeros'])}", fontsize=10, loc="left")
        ax.set_xlabel(tr("adu_value", lang))
    axes[0].set_ylabel(tr("pixels_log", lang))
    return save(fig, out, "dark_hist", lang)


def fig_dark_long(out: Path, lang: str) -> Path:
    meta, v = _views()
    shot = meta["shots"]["long_10s"]
    crop = v["long_10s"]["crop"]
    fig, ax = plt.subplots(figsize=(PANEL, PANEL), layout="constrained")
    lo, hi = np.percentile(crop, [1, 99.9])
    im = ax.imshow(crop, cmap="gray", vmin=lo, vmax=hi, interpolation="nearest")
    ax.set_title(tr("long_title", lang) + "\n" + tr("mean_sd", lang, m=shot["frame"]["mean"], s=shot["frame"]["std"]),
                 fontsize=10, loc="left")
    ax.set_xlabel(tr("long_sub", lang), color=INK2, fontsize=9)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.grid(False)
    for sp in ax.spines.values():
        sp.set_visible(False)
    cb = fig.colorbar(im, ax=ax, shrink=0.8, pad=0.02)
    cb.set_label(tr("pct_stretch", lang), fontsize=9)
    cb.ax.tick_params(labelsize=8)
    return save(fig, out, "dark_long", lang)


def fig_calibration(out: Path, lang: str, name: str = "highest_dr") -> Path:
    meta, _ = _views()
    shot = meta["shots"][name]
    c = np.load(DARKS / f"cal_{name}.npz")
    fig, axes = plt.subplots(1, 3, figsize=(3 * PANEL + 1.0, PANEL), layout="constrained")
    for ax, key, title in ((axes[0], "offset_view", "offset_map"), (axes[1], "sigma_view", "rn_map")):
        a = c[key]
        lo, hi = np.percentile(a, [0.5, 99.5])
        im = ax.imshow(a, cmap="gray", vmin=lo, vmax=hi, interpolation="nearest")
        ax.set_title(tr(title, lang), fontsize=10, loc="left")
        ax.set_xticks([])
        ax.set_yticks([])
        ax.grid(False)
        for sp in ax.spines.values():
            sp.set_visible(False)
        cb = fig.colorbar(im, ax=ax, shrink=0.8, pad=0.02)
        cb.set_label(tr("adu", lang), fontsize=9)
        cb.ax.tick_params(labelsize=8)
    ax = axes[2]
    h, e = c["sigma_hist"], c["sigma_edges"]
    centres = e + (e[1] - e[0]) / 2
    ax.step(centres[:-1], np.where(h[:-1] > 0, h[:-1], np.nan), where="mid", color=C1, linewidth=1.5)
    med = shot["calibration"]["summary"]["median_read_noise_adu"]
    ax.axvline(med, color=INK2, linestyle="--", linewidth=1.2)
    ax.text(med + 5, 2e6, tr("median", lang, v=med), color=INK2, ha="left", va="top", fontsize=9)
    ax.set_yscale("log")
    ax.set_xlim(0, 40)
    ax.set(xlabel=tr("sigma_adu", lang), ylabel=tr("pixels_log", lang))
    ax.set_title(tr("rn_hist", lang), fontsize=10, loc="left")
    return save(fig, out, "calibration", lang)


FIGURES = {"speed": fig_speed, "cooling": fig_cooling, "dark_frames": fig_dark_frames, "dark_hist": fig_dark_hist,
           "dark_long": fig_dark_long, "calibration": fig_calibration}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=OUT, help="output folder (default: docs/assets/img/plots)")
    ap.add_argument("--only", nargs="*", choices=sorted(FIGURES), help="draw only these figures")
    args = ap.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    cjk = _cjk_font() if any(lang != "en" for lang in LANGS) else None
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
