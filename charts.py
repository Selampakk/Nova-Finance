"""NOVA FINANCE — Zero-Overlap Dark Neon Matplotlib Chart Engine.

Every chart follows strict layout rules:
- Dark card surface (#141C2E), no top/right spines, low-contrast dashed grid.
- Legends live in a dedicated header band above the plot area (never over data).
- Turkish currency & compact axis formatting, automatic label truncation.
- Sparse non-overlapping X-axis date ticks (handles 1 to 180+ days cleanly).
- Safe hover tooltips that flip direction near edges so they never clip.
- Memory-safe ChartHost widget that properly closes old Figures on every redraw.
"""

from datetime import date
from typing import Callable, List, Optional, Tuple

import matplotlib
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter, MaxNLocator
import numpy as np
import pandas as pd

import theme

try:
    import customtkinter as ctk
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
except ImportError:
    ctk = None
    FigureCanvasTkAgg = None


def configure_matplotlib_defaults() -> None:
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["font.sans-serif"] = [theme.FONT_FAMILY, "Segoe UI", "DejaVu Sans", "Arial"]
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["figure.facecolor"] = theme.CARD_BG
    plt.rcParams["axes.facecolor"] = theme.CARD_BG
    plt.rcParams["savefig.facecolor"] = theme.CARD_BG


configure_matplotlib_defaults()


# ---------------------------------------------------------------------------
# Internal Layout & Formatting Helpers
# ---------------------------------------------------------------------------
def _apply_dark_axis(ax, y_currency: bool = True, x_grid: bool = False) -> None:
    ax.set_facecolor(theme.CARD_BG)
    ax.tick_params(axis="x", colors=theme.TEXT_SECONDARY, labelsize=8.5, length=0, pad=7)
    ax.tick_params(axis="y", colors=theme.TEXT_SECONDARY, labelsize=8.5, length=0, pad=7)
    ax.yaxis.grid(True, linestyle=(0, (3, 4)), linewidth=0.8, alpha=0.45, color=theme.BORDER)
    if x_grid:
        ax.xaxis.grid(True, linestyle=(0, (3, 4)), linewidth=0.8, alpha=0.35, color=theme.BORDER)
    else:
        ax.xaxis.grid(False)
    ax.set_axisbelow(True)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    for sp in ("left", "bottom"):
        ax.spines[sp].set_color(theme.BORDER)
        ax.spines[sp].set_linewidth(0.9)
    if y_currency:
        ax.yaxis.set_major_locator(MaxNLocator(nbins=5, prune=None))
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: theme.fmt_tl_axis(v)))


def _sparse_tick_indices(n: int, max_ticks: int = 8) -> List[int]:
    if n <= 0:
        return []
    if n <= max_ticks:
        return list(range(n))
    step = max(1, int(np.ceil((n - 1) / float(max_ticks - 1))))
    idxs = list(range(0, n, step))
    if idxs[-1] != n - 1:
        if (n - 1) - idxs[-1] < max(1, step // 2):
            idxs[-1] = n - 1
        else:
            idxs.append(n - 1)
    return idxs


def _create_tooltip_artist(ax):
    annot = ax.annotate(
        "",
        xy=(0, 0),
        xytext=(12, 12),
        textcoords="offset points",
        bbox=dict(
            boxstyle="round,pad=0.55",
            facecolor=theme.CARD_ELEVATED,
            edgecolor=theme.NEON_TURQUOISE,
            linewidth=1.0,
            alpha=0.97,
        ),
        color=theme.TEXT_PRIMARY,
        fontsize=8.3,
        fontweight="medium",
        zorder=50,
    )
    annot.set_visible(False)
    return annot


def _position_tooltip(ax, annot, x_val: float, y_val: float, text: str) -> None:
    annot.xy = (x_val, y_val)
    annot.set_text(text)
    xlim = ax.get_xlim()
    ylim = ax.get_ylim()
    x_mid = (xlim[0] + xlim[1]) / 2.0
    y_span = max(1e-6, ylim[1] - ylim[0])
    dx = -135 if x_val > x_mid else 14
    dy = -44 if (y_val - ylim[0]) / y_span > 0.72 else 14
    annot.xyann = (dx, dy)
    annot.set_visible(True)


def _place_header_legend(ax, ncol: int = 3, y_anchor: float = 1.03, fontsize: float = 8.0) -> None:
    handles, labels = ax.get_legend_handles_labels()
    if not handles:
        return
    ax.legend(
        handles,
        labels,
        loc="lower right",
        bbox_to_anchor=(1.0, y_anchor),
        ncol=min(ncol, len(handles)),
        frameon=False,
        labelcolor=theme.TEXT_SECONDARY,
        fontsize=fontsize,
        handlelength=1.6,
        columnspacing=1.1,
        borderaxespad=0.0,
    )


def _deconflict_y_positions(values: List[float], min_gap: float) -> List[float]:
    """Separates close y-positions vertically so end-point labels never overlap."""
    if len(values) <= 1 or min_gap <= 0:
        return list(values)
    indexed = sorted(enumerate(values), key=lambda pair: pair[1])
    placed = [pair[1] for pair in indexed]
    for i in range(1, len(placed)):
        if placed[i] - placed[i - 1] < min_gap:
            placed[i] = placed[i - 1] + min_gap
    result = [0.0] * len(values)
    for (orig_idx, _), new_y in zip(indexed, placed):
        result[orig_idx] = new_y
    return result


def build_empty_figure(
    title: str,
    message: str = "Gösterilecek veri bulunmuyor.",
    figsize: Tuple[float, float] = (8.0, 3.6),
    dpi: int = 100,
) -> Figure:
    fig = Figure(figsize=figsize, dpi=dpi, facecolor=theme.CARD_BG)
    ax = fig.add_subplot(111)
    ax.set_facecolor(theme.CARD_BG)
    ax.axis("off")
    if title:
        ax.text(
            0.0, 0.94, title,
            transform=ax.transAxes,
            ha="left", va="top",
            color=theme.TEXT_PRIMARY,
            fontsize=10.5, fontweight="bold",
        )
    ax.text(
        0.5, 0.48, message,
        transform=ax.transAxes,
        ha="center", va="center",
        color=theme.TEXT_MUTED,
        fontsize=9.8,
        bbox=dict(
            boxstyle="round,pad=0.75",
            facecolor=theme.CARD_HOVER,
            edgecolor=theme.BORDER,
            linewidth=1.0,
        ),
    )
    fig.subplots_adjust(left=0.04, right=0.96, top=0.94, bottom=0.06)
    return fig


# ---------------------------------------------------------------------------
# 1. OVERVIEW: Gelir ve Gider Analizi (Line + Area Chart + Hover)
# ---------------------------------------------------------------------------
def build_income_expense_figure(
    cashflow_df: pd.DataFrame,
    show_net: bool = True,
    figsize: Tuple[float, float] = (9.8, 3.8),
    dpi: int = 100,
) -> Figure:
    if cashflow_df is None or cashflow_df.empty:
        return build_empty_figure(
            "Gelir ve Gider Analizi",
            "Gelir ve gider trendini görmek için bir banka ekstresi içe aktarın.",
            figsize=figsize,
            dpi=dpi,
        )

    fig = Figure(figsize=figsize, dpi=dpi, facecolor=theme.CARD_BG)
    ax = fig.add_subplot(111)

    n = len(cashflow_df)
    x = np.arange(n)
    labels = cashflow_df["etiket"].astype(str).tolist()
    cum_in = cashflow_df["kumulatif_gelir"].astype(float).values
    cum_out = cashflow_df["kumulatif_gider"].astype(float).values
    daily_in = cashflow_df["gelir"].astype(float).values
    daily_out = cashflow_df["gider"].astype(float).values
    net_series = cashflow_df["net_akis"].astype(float).values

    # Plot cumulative income & expense trajectories for clear macro cash-flow visibility
    marker_size = 4.2 if n <= 22 else 2.8
    narrow = figsize[0] < 7.2
    ax.plot(
        x, cum_in, color=theme.NEON_TURQUOISE, linewidth=2.3,
        marker="o", markersize=marker_size, markerfacecolor=theme.CARD_BG,
        markeredgewidth=1.6, label="Gelir" if narrow else "Kümülatif Gelir", zorder=4,
    )
    ax.fill_between(x, 0, cum_in, color=theme.NEON_TURQUOISE, alpha=0.08, zorder=2)

    ax.plot(
        x, cum_out, color=theme.NEON_PINK, linewidth=2.3,
        marker="o", markersize=marker_size, markerfacecolor=theme.CARD_BG,
        markeredgewidth=1.6, label="Gider" if narrow else "Kümülatif Gider", zorder=4,
    )
    ax.fill_between(x, 0, cum_out, color=theme.NEON_PINK, alpha=0.09, zorder=2)

    if show_net:
        ax.plot(
            x, net_series, color=theme.NEON_BLUE, linewidth=1.7,
            linestyle="--", alpha=0.9, label="Net Akış" if narrow else "Net Nakit Akışı", zorder=3,
        )
        if np.min(net_series) < 0:
            ax.axhline(0, color=theme.NEON_RED, linewidth=0.9, linestyle=":", alpha=0.7)

    _apply_dark_axis(ax, y_currency=True)
    if narrow:
        ax.set_title(
            "Gelir ve Gider Analizi",
            loc="left", pad=24,
            color=theme.TEXT_PRIMARY, fontsize=10.2, fontweight="bold",
        )
        handles, lbls = ax.get_legend_handles_labels()
        ax.legend(
            handles, lbls, loc="lower left", bbox_to_anchor=(0.0, 1.01),
            ncol=3, frameon=False, labelcolor=theme.TEXT_SECONDARY,
            fontsize=7.6, handlelength=1.4, columnspacing=0.9, borderaxespad=0.0,
        )
    else:
        ax.set_title(
            "Gelir ve Gider Analizi",
            loc="left", pad=16,
            color=theme.TEXT_PRIMARY, fontsize=11.0, fontweight="bold",
        )
        _place_header_legend(ax, ncol=3, y_anchor=1.03, fontsize=8.2)

    max_ticks = 9 if figsize[0] >= 8.0 else 6
    tick_idx = _sparse_tick_indices(n, max_ticks=max_ticks)
    ax.set_xticks(tick_idx)
    ax.set_xticklabels([labels[i] for i in tick_idx], color=theme.TEXT_SECONDARY, fontsize=8.4)
    ax.set_xlim(-0.4, max(0.4, n - 0.6))

    all_vals = np.concatenate([cum_in, cum_out, net_series if show_net else np.array([0.0])])
    y_min = float(np.min(all_vals))
    y_max = float(np.max(all_vals))
    span = max(100.0, y_max - min(0.0, y_min))
    ax.set_ylim(min(0.0, y_min - span * 0.12), y_max + span * 0.18)

    fig.subplots_adjust(left=0.105 if figsize[0] >= 7.5 else 0.16, right=0.975, top=0.78 if narrow else 0.84, bottom=0.15)

    # Hover tooltip
    annot = _create_tooltip_artist(ax)
    vline = ax.axvline(0, color=theme.BORDER_LIGHT, linewidth=1.0, linestyle="--", visible=False, zorder=1)

    def on_hover(event):
        if event.inaxes != ax or event.xdata is None:
            if annot.get_visible():
                annot.set_visible(False)
                vline.set_visible(False)
                fig.canvas.draw_idle()
            return
        idx = int(round(event.xdata))
        if 0 <= idx < n:
            vline.set_xdata([idx, idx])
            vline.set_visible(True)
            txt = (
                f"{labels[idx]}\n"
                f"Günlük Gelir: {theme.fmt_tl(daily_in[idx])}\n"
                f"Günlük Gider: {theme.fmt_tl(daily_out[idx])}\n"
                f"Küm. Net Akış: {theme.fmt_tl(net_series[idx], signed=True)}"
            )
            anchor_y = max(cum_in[idx], cum_out[idx])
            _position_tooltip(ax, annot, idx, anchor_y, txt)
            fig.canvas.draw_idle()

    fig._nova_hover_cb = on_hover
    return fig


# ---------------------------------------------------------------------------
# 2. CASH FLOW: Dual Daily Limit Charts (Fixed & Dynamic) — Zero Label Clutter
# ---------------------------------------------------------------------------
def build_dual_daily_figure(
    daily_df: pd.DataFrame,
    kk_mode_label: str = "",
    sub_summary: Optional[dict] = None,
    borsa_included: bool = False,
    on_day_click: Optional[Callable[[date], None]] = None,
    figsize: Tuple[float, float] = (10.6, 6.2),
    dpi: int = 100,
) -> Figure:
    if daily_df is None or daily_df.empty:
        return build_empty_figure(
            "Günlük Harcama ve Limit Analizi",
            "Günlük limit grafikleri için en az bir dönemlik veri gerekiyor.",
            figsize=figsize,
            dpi=dpi,
        )

    fig = Figure(figsize=figsize, dpi=dpi, facecolor=theme.CARD_BG)
    ax1 = fig.add_subplot(2, 1, 1)
    ax2 = fig.add_subplot(2, 1, 2, sharex=ax1)

    n = len(daily_df)
    x = np.arange(n)
    labels = daily_df["etiket"].astype(str).tolist()
    days = daily_df["gun"].tolist()
    spends = daily_df["net_harcama"].astype(float).values
    kk_shares = daily_df["kk_payi"].astype(float).values
    totals = daily_df["toplam_harcama"].astype(float).values
    sabit_lim = float(daily_df["sabit_limit"].iloc[0])
    sabit_fark = daily_df["sabit_fark"].astype(float).values
    dyn_lims = daily_df["dinamik_limit"].astype(float).values
    dyn_fark = daily_df["dinamik_fark"].astype(float).values

    kk_bottoms = np.maximum(0.0, spends)
    bar_tops = kk_bottoms + kk_shares
    has_kk = bool(np.any(kk_shares > 0.01))
    bar_w = 0.62 if n <= 20 else 0.56

    # --- SUBPLOT 1: Sabit Günlük Hedef ---
    colors1 = [theme.NEON_TURQUOISE if f >= 0 else theme.NEON_PINK for f in sabit_fark]
    bars1 = ax1.bar(x, spends, color=colors1, width=bar_w, alpha=0.92, picker=True, zorder=3)
    kk_bars1 = []
    if has_kk:
        kk_bars1 = ax1.bar(
            x, kk_shares, bottom=kk_bottoms, color=theme.NEON_PURPLE,
            alpha=0.90, width=bar_w, picker=True, zorder=3,
            label=f"KK Payı ({kk_mode_label})" if kk_mode_label else "KK Payı",
        )
    if sabit_lim > 0:
        ax1.axhline(
            sabit_lim, color=theme.NEON_ORANGE, linestyle="--", linewidth=1.7,
            label=f"Sabit Hedef ({theme.fmt_tl_axis(sabit_lim)})", zorder=4,
        )

    _apply_dark_axis(ax1, y_currency=True)
    ax1.tick_params(axis="x", labelbottom=False)
    ax1.set_title(
        "Sabit Günlük Hedefe Göre Harcama",
        loc="left", pad=15, color=theme.TEXT_PRIMARY, fontsize=10.5, fontweight="bold",
    )
    _place_header_legend(ax1, ncol=2, y_anchor=1.03, fontsize=7.9)

    max_y1 = max(sabit_lim, float(np.max(bar_tops)) if n else 0.0, float(np.max(totals)) if n else 0.0, 100.0)
    min_y1 = min(0.0, float(np.min(spends)) if n else 0.0)
    ax1.set_ylim(min_y1 * 1.15 if min_y1 < 0 else 0.0, max_y1 * 1.26)

    # Highlight ONLY the peak day cleanly above both bar and limit line (never collides!)
    if n > 0 and np.max(bar_tops) > 0:
        peak_idx = int(np.argmax(bar_tops))
        peak_y = max(float(bar_tops[peak_idx]), sabit_lim) if abs(bar_tops[peak_idx] - sabit_lim) < max_y1 * 0.10 else float(bar_tops[peak_idx])
        ax1.annotate(
            f"Zirve: {theme.fmt_tl_axis(totals[peak_idx])}",
            xy=(peak_idx, bar_tops[peak_idx]),
            xytext=(peak_idx, min(max_y1 * 1.18, peak_y + max_y1 * 0.07)),
            ha="center", va="bottom",
            color=theme.TEXT_PRIMARY, fontsize=7.8, fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.25", facecolor=theme.CARD_ELEVATED, edgecolor=theme.BORDER_LIGHT, lw=0.8),
            zorder=10,
        )

    # --- SUBPLOT 2: Dinamik Günlük Limit ---
    colors2 = [theme.NEON_GREEN if f >= 0 else theme.NEON_RED for f in dyn_fark]
    bars2 = ax2.bar(x, spends, color=colors2, width=bar_w, alpha=0.90, picker=True, zorder=3)
    kk_bars2 = []
    if has_kk:
        kk_bars2 = ax2.bar(
            x, kk_shares, bottom=kk_bottoms, color=theme.NEON_PURPLE,
            alpha=0.90, width=bar_w, picker=True, zorder=3,
            label="KK Payı",
        )
    ax2.step(
        x, dyn_lims, where="mid", color=theme.NEON_TURQUOISE, linewidth=2.0,
        marker="o", markersize=3.2 if n <= 25 else 2.0,
        label="Dinamik Limit", zorder=5,
    )

    if sub_summary and float(sub_summary.get("odenmemis_uyelik", 0.0) + sub_summary.get("odenmemis_taksit", 0.0)) > 0:
        u_lim = float(sub_summary.get("sabitler_sonrasi_gunluk_limit", sub_summary.get("uyelik_sonrasi_gunluk_limit", 0.0)))
        ax2.axhline(
            u_lim, color=theme.NEON_PINK, linestyle=":", linewidth=1.7,
            label=f"Sabitler Sonrası ({theme.fmt_tl_axis(u_lim)})", zorder=4,
        )

    dyn_src = "Borsa Dahil" if borsa_included else "Banka Bakiyesi"
    _apply_dark_axis(ax2, y_currency=True)
    ax2.set_title(
        f"Dinamik Günlük Limite Göre Harcama  ·  {dyn_src}",
        loc="left", pad=15, color=theme.TEXT_PRIMARY, fontsize=10.5, fontweight="bold",
    )
    _place_header_legend(ax2, ncol=3, y_anchor=1.03, fontsize=7.9)

    max_ticks = 11 if figsize[0] >= 9.0 else 7
    tick_idx = _sparse_tick_indices(n, max_ticks=max_ticks)
    ax2.set_xticks(tick_idx)
    ax2.set_xticklabels([labels[i] for i in tick_idx], color=theme.TEXT_SECONDARY, fontsize=8.4)
    ax2.set_xlim(-0.6, max(0.6, n - 0.4))

    max_y2 = max(
        float(np.max(dyn_lims)) if n else 0.0,
        float(np.max(bar_tops)) if n else 0.0,
        float(np.max(totals)) if n else 0.0,
        100.0,
    )
    min_y2 = min(0.0, float(np.min(spends)) if n else 0.0, float(np.min(dyn_lims)) if n else 0.0)
    ax2.set_ylim(min_y2 * 1.15 if min_y2 < 0 else 0.0, max_y2 * 1.24)

    fig.subplots_adjust(
        hspace=0.44,
        left=0.095 if figsize[0] >= 8.5 else 0.14,
        right=0.98,
        top=0.90,
        bottom=0.09,
    )

    # Interactive pick (click bar to open day detail)
    pick_groups = [bars1, bars2]
    if has_kk:
        pick_groups.extend([kk_bars1, kk_bars2])

    def on_pick(event):
        if on_day_click is None:
            return
        artist = event.artist
        for group in pick_groups:
            if artist in group:
                idx = list(group).index(artist)
                if 0 <= idx < len(days):
                    on_day_click(days[idx])
                break

    # Hover tooltips on both axes
    annot1 = _create_tooltip_artist(ax1)
    annot2 = _create_tooltip_artist(ax2)

    def on_hover(event):
        if event.inaxes not in (ax1, ax2) or event.xdata is None:
            changed = False
            for a in (annot1, annot2):
                if a.get_visible():
                    a.set_visible(False)
                    changed = True
            if changed:
                fig.canvas.draw_idle()
            return
        idx = int(round(event.xdata))
        if not (0 <= idx < n):
            return
        if event.inaxes == ax1:
            annot2.set_visible(False)
            kk_line = f"\nKK Payı: {theme.fmt_tl(kk_shares[idx])}" if kk_shares[idx] > 0 else ""
            txt = (
                f"{days[idx].strftime('%d.%m.%Y')} (Tıkla → Detay)\n"
                f"Saf Harcama: {theme.fmt_tl(spends[idx])}{kk_line}\n"
                f"Toplam: {theme.fmt_tl(totals[idx])}\n"
                f"Sabit Fark: {theme.fmt_tl(sabit_fark[idx], signed=True)}"
            )
            _position_tooltip(ax1, annot1, idx, float(bar_tops[idx]), txt)
        else:
            annot1.set_visible(False)
            kk_line = f"\nKK Payı: {theme.fmt_tl(kk_shares[idx])}" if kk_shares[idx] > 0 else ""
            txt = (
                f"{days[idx].strftime('%d.%m.%Y')} (Tıkla → Detay)\n"
                f"Toplam: {theme.fmt_tl(totals[idx])}{kk_line}\n"
                f"Dinamik Limit: {theme.fmt_tl(dyn_lims[idx])}\n"
                f"Fark: {theme.fmt_tl(dyn_fark[idx], signed=True)}"
            )
            _position_tooltip(ax2, annot2, idx, max(float(bar_tops[idx]), float(dyn_lims[idx])), txt)
        fig.canvas.draw_idle()

    fig._nova_pick_cb = on_pick
    fig._nova_hover_cb = on_hover
    return fig


# ---------------------------------------------------------------------------
# 3. CATEGORY SPENDING: Horizontal Bar Chart (Top 9 + "Diğer", Click-to-Filter)
# ---------------------------------------------------------------------------
def build_category_bar_figure(
    cat_df: pd.DataFrame,
    selected_category: str = "Tüm Kategoriler",
    on_category_click: Optional[Callable[[str], None]] = None,
    max_categories: int = 9,
    figsize: Tuple[float, float] = (6.4, 4.6),
    dpi: int = 100,
) -> Figure:
    if cat_df is None or cat_df.empty:
        return build_empty_figure(
            "Kategori Harcama Dağılımı",
            "Bu dönemde harcama kaydı bulunmuyor.",
            figsize=figsize,
            dpi=dpi,
        )

    pos_df = cat_df[cat_df["toplam"] > 0].sort_values("toplam", ascending=False).reset_index(drop=True)
    if pos_df.empty:
        return build_empty_figure(
            "Kategori Harcama Dağılımı",
            "Bu dönemde pozitif kategori harcaması yok.",
            figsize=figsize,
            dpi=dpi,
        )

    # Group excess categories into "Diğer" if > max_categories
    if len(pos_df) > max_categories:
        top_part = pos_df.iloc[: max_categories - 1].copy()
        other_sum = round(float(pos_df.iloc[max_categories - 1 :]["toplam"].sum()), 2)
        other_row = pd.DataFrame([{"kategori": "Diğer (Kalanlar)", "toplam": other_sum}])
        plot_df = pd.concat([top_part, other_row], ignore_index=True)
    else:
        plot_df = pos_df.copy()

    raw_names = plot_df["kategori"].astype(str).tolist()
    display_names = [theme.truncate_text(name, 20) for name in raw_names]
    totals = plot_df["toplam"].astype(float).tolist()
    grand_total = max(1e-6, sum(totals))
    n = len(raw_names)

    fig = Figure(figsize=figsize, dpi=dpi, facecolor=theme.CARD_BG)
    ax = fig.add_subplot(111)

    y_pos = np.arange(n)
    is_filtered = selected_category in raw_names
    bar_colors = []
    for idx, name in enumerate(raw_names):
        base_color = theme.CHART_CATEGORY_PALETTE[idx % len(theme.CHART_CATEGORY_PALETTE)]
        if is_filtered:
            bar_colors.append(theme.NEON_TURQUOISE if name == selected_category else "#24324B")
        else:
            bar_colors.append(base_color)

    ax.barh(y_pos, totals, color=bar_colors, height=0.58, zorder=3)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(display_names, color=theme.TEXT_PRIMARY, fontsize=8.8)
    ax.invert_yaxis()

    narrow_cat = figsize[0] < 6.0
    if is_filtered:
        title_str = f"Seçili: {theme.truncate_text(selected_category, 16)}"
    elif narrow_cat:
        title_str = "Kategori Harcama Dağılımı"
    else:
        title_str = "Kategori Harcama Dağılımı  (Filtrelemek için tıkla)"
    ax.set_title(
        title_str, loc="left", pad=14,
        color=theme.NEON_TURQUOISE if is_filtered else theme.TEXT_PRIMARY,
        fontsize=9.6 if narrow_cat else 10.2, fontweight="bold",
    )

    _apply_dark_axis(ax, y_currency=False, x_grid=True)
    ax.yaxis.grid(False)
    ax.xaxis.set_major_locator(MaxNLocator(nbins=4))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: theme.fmt_tl_axis(v)))

    max_val = max(totals) if totals else 100.0
    headroom = 1.62 if narrow_cat else 1.42
    ax.set_xlim(0.0, max_val * headroom)

    for idx, (name, val) in enumerate(zip(raw_names, totals)):
        pct = (val / grand_total) * 100.0
        txt_col = theme.TEXT_PRIMARY if (not is_filtered or name == selected_category) else theme.TEXT_MUTED
        wt = "bold" if (not is_filtered or name == selected_category) else "normal"
        amt_txt = theme.fmt_tl_axis(val) if (narrow_cat and val >= 100_000) else theme.fmt_tl(val, decimals=0)
        ax.annotate(
            f"{amt_txt} (%{pct:.0f})",
            xy=(val, idx),
            xytext=(6, 0),
            textcoords="offset points",
            va="center", ha="left",
            color=txt_col, fontsize=7.8 if narrow_cat else 8.3, fontweight=wt,
            clip_on=True,
        )

    for tick_lbl, name in zip(ax.get_yticklabels(), raw_names):
        if is_filtered and name == selected_category:
            tick_lbl.set_color(theme.NEON_TURQUOISE)
            tick_lbl.set_fontweight("bold")
        elif is_filtered:
            tick_lbl.set_color(theme.TEXT_MUTED)

    longest_lbl = max((len(s) for s in display_names), default=8)
    left_margin = min(0.38, max(0.22, 0.10 + longest_lbl * 0.0115))
    fig.subplots_adjust(left=left_margin, right=0.95, top=0.88, bottom=0.11)

    if on_category_click is not None:
        def on_click(event):
            if event.button != 1:
                return
            if event.inaxes == ax and event.ydata is not None:
                y_val = event.ydata
            else:
                try:
                    _, y_val = ax.transData.inverted().transform((event.x, event.y))
                except Exception:
                    return
                bbox = ax.get_window_extent()
                if event.y < bbox.y0 or event.y > bbox.y1:
                    return
            idx = int(round(y_val))
            if 0 <= idx < n and abs(y_val - idx) <= 0.45:
                clicked = raw_names[idx]
                if clicked != "Diğer (Kalanlar)":
                    next_cat = "Tüm Kategoriler" if selected_category == clicked else clicked
                    on_category_click(next_cat)

        fig._nova_click_cb = on_click

    return fig


# ---------------------------------------------------------------------------
# 4. WEEKDAY HABITS: Mon–Sun Bar Chart (Peak Highlighted, Zero Line Overlap)
# ---------------------------------------------------------------------------
def build_weekday_figure(
    wdf: pd.DataFrame,
    wstats: Optional[dict] = None,
    fixed_limit: float = 0.0,
    figsize: Tuple[float, float] = (6.8, 4.1),
    dpi: int = 100,
) -> Figure:
    if wdf is None or wdf.empty or int(wdf["gun_sayisi"].sum()) == 0:
        return build_empty_figure(
            "Haftanın Günlerine Göre Harcama",
            "Haftalık harcama dağılımı için yeterli veri bulunmuyor.",
            figsize=figsize,
            dpi=dpi,
        )

    fig = Figure(figsize=figsize, dpi=dpi, facecolor=theme.CARD_BG)
    ax = fig.add_subplot(111)

    days = wdf["gun_adi"].astype(str).tolist()
    saf = wdf["saf_ortalama"].astype(float).values
    kk = wdf["kk_ortalama"].astype(float).values
    tot = wdf["ortalama"].astype(float).values
    cnt = wdf["gun_sayisi"].astype(int).values
    has_kk = bool(np.any(kk > 0.01))
    x = np.arange(len(days))

    peak_idx = int(np.argmax(tot)) if np.max(tot) > 0 else -1
    bar_colors = []
    for i, (val, c) in enumerate(zip(tot, cnt)):
        if c == 0:
            bar_colors.append(theme.BORDER)
        elif i == peak_idx:
            bar_colors.append(theme.NEON_PINK)
        elif fixed_limit > 0 and val > fixed_limit:
            bar_colors.append(theme.NEON_ORANGE)
        else:
            bar_colors.append(theme.NEON_BLUE)

    ax.bar(x, saf, color=bar_colors, width=0.54, alpha=0.92, zorder=3)
    if has_kk:
        ax.bar(
            x, kk, bottom=np.maximum(0.0, saf), color=theme.NEON_PURPLE,
            alpha=0.88, width=0.54, label="KK Payı", zorder=3,
        )
    if fixed_limit > 0:
        ax.axhline(
            fixed_limit, color=theme.NEON_ORANGE, linestyle="--", linewidth=1.6,
            label=f"Günlük Hedef ({theme.fmt_tl_axis(fixed_limit)})", zorder=4,
        )

    _apply_dark_axis(ax, y_currency=True)

    hi = float((wstats or {}).get("hafta_ici_ort", 0.0))
    hs = float((wstats or {}).get("hafta_sonu_ort", 0.0))
    subtitle = f"Hafta İçi: {theme.fmt_tl_axis(hi)}/g  ·  Hafta Sonu: {theme.fmt_tl_axis(hs)}/g"
    ax.set_title(
        "Haftanın Günlerine Göre Ortalama Harcama",
        loc="left", pad=22, color=theme.TEXT_PRIMARY, fontsize=10.2, fontweight="bold",
    )
    ax.text(
        0.0, 1.045, subtitle,
        transform=ax.transAxes, ha="left", va="bottom",
        color=theme.TEXT_SECONDARY, fontsize=8.0,
    )
    _place_header_legend(ax, ncol=2, y_anchor=1.03, fontsize=7.8)

    ax.set_xticks(x)
    ax.set_xticklabels([f"{d}\n({c}g)" for d, c in zip(days, cnt)], color=theme.TEXT_SECONDARY, fontsize=8.3)

    tops = np.maximum(0.0, saf) + kk
    max_y = max(fixed_limit, float(np.max(tops)), float(np.max(tot)), 100.0)
    min_y = min(0.0, float(np.min(saf)))
    y_top_lim = max_y * 1.32
    ax.set_ylim(min_y * 1.15 if min_y < 0 else 0.0, y_top_lim)

    # Smart anti-collision placement: if a bar label would collide with fixed_limit line, lift it cleanly above!
    band = y_top_lim * 0.085
    for xi, top_y, val, c in zip(x, tops, tot, cnt):
        if c == 0:
            continue
        lbl_y = float(top_y) + y_top_lim * 0.025
        if fixed_limit > 0 and abs(lbl_y - fixed_limit) < band:
            lbl_y = fixed_limit + y_top_lim * 0.045 if top_y >= fixed_limit * 0.72 else max(0.0, top_y - y_top_lim * 0.075)
        col = theme.NEON_PINK if xi == peak_idx else theme.TEXT_PRIMARY
        ax.text(
            xi, lbl_y, theme.fmt_tl_axis(val),
            ha="center", va="bottom", color=col, fontsize=8.0, fontweight="bold", zorder=6,
        )

    fig.subplots_adjust(left=0.13, right=0.97, top=0.80, bottom=0.17)
    return fig


# ---------------------------------------------------------------------------
# 5. SMART ANALYSIS: 3-Scenario Future Balance Forecast (Realized vs Forecast)
# ---------------------------------------------------------------------------
def build_forecast_scenarios_figure(
    timeline_df: pd.DataFrame,
    figsize: Tuple[float, float] = (9.8, 3.9),
    dpi: int = 100,
) -> Figure:
    if timeline_df is None or timeline_df.empty:
        return build_empty_figure(
            "Gelecek Bakiye Tahmini (30 Günlük Senaryolar)",
            "Bakiye tahmini oluşturmak için bakiye bilgisi içeren ekstre yükleyin.",
            figsize=figsize,
            dpi=dpi,
        )

    fig = Figure(figsize=figsize, dpi=dpi, facecolor=theme.CARD_BG)
    ax = fig.add_subplot(111)

    n = len(timeline_df)
    x = np.arange(n)
    dates = timeline_df["gun"].tolist()
    labels = [d.strftime("%d.%m") if hasattr(d, "strftime") else str(d) for d in dates]

    real = timeline_df["gerceklesen"].values
    exp = timeline_df["beklenen"].values
    opt = timeline_df["iyimser"].values
    cons = timeline_df["temkinli"].values

    real_mask = pd.notna(real)
    fore_mask = pd.notna(exp)

    if np.any(real_mask):
        ax.plot(
            x[real_mask], real[real_mask].astype(float),
            color=theme.NEON_BLUE, linewidth=2.4, label="Gerçekleşen", zorder=5,
        )
        ax.fill_between(
            x[real_mask], 0, real[real_mask].astype(float),
            color=theme.NEON_BLUE, alpha=0.06, zorder=1,
        )

    if np.any(fore_mask):
        fx = x[fore_mask]
        f_exp = exp[fore_mask].astype(float)
        f_opt = opt[fore_mask].astype(float)
        f_cons = cons[fore_mask].astype(float)

        # Divider between realized and forecast
        anchor_x = int(fx[0])
        ax.axvline(anchor_x, color=theme.BORDER_LIGHT, linestyle=":", linewidth=1.2, zorder=2)

        ax.fill_between(fx, f_cons, f_opt, color=theme.NEON_TURQUOISE, alpha=0.08, zorder=2)
        ax.plot(fx, f_opt, color=theme.NEON_GREEN, linewidth=1.9, linestyle="--", label="İyimser", zorder=4)
        ax.plot(fx, f_exp, color=theme.NEON_TURQUOISE, linewidth=2.4, linestyle="--", label="Beklenen", zorder=5)
        ax.plot(fx, f_cons, color=theme.NEON_ORANGE, linewidth=1.9, linestyle="--", label="Temkinli", zorder=4)

        # End markers
        ax.scatter([fx[-1]] * 3, [f_opt[-1], f_exp[-1], f_cons[-1]],
                   color=[theme.NEON_GREEN, theme.NEON_TURQUOISE, theme.NEON_ORANGE],
                   s=28, zorder=6)

    all_nums = []
    for arr in (real, exp, opt, cons):
        vals = arr[pd.notna(arr)]
        if len(vals):
            all_nums.extend(vals.astype(float).tolist())

    y_min = min(all_nums) if all_nums else 0.0
    y_max = max(all_nums) if all_nums else 1000.0
    span = max(200.0, y_max - y_min)
    if y_min <= span * 0.15:
        ax.axhline(0, color=theme.NEON_RED, linewidth=1.1, linestyle="-", alpha=0.65, zorder=2)

    _apply_dark_axis(ax, y_currency=True)
    ax.set_title(
        "Gelecek Bakiye Tahmini (30G)" if figsize[0] < 8.5 else "Gelecek Bakiye Tahmini  (Gerçekleşen Düz · Tahmin Kesikli)",
        loc="left", pad=16, color=theme.TEXT_PRIMARY, fontsize=10.5, fontweight="bold",
    )
    _place_header_legend(ax, ncol=4, y_anchor=1.03, fontsize=8.0)

    max_ticks = 9 if figsize[0] >= 8.0 else 6
    tick_idx = _sparse_tick_indices(n, max_ticks=max_ticks)
    ax.set_xticks(tick_idx)
    ax.set_xticklabels([labels[i] for i in tick_idx], color=theme.TEXT_SECONDARY, fontsize=8.3)

    # Reserve subtle right padding for clean deconflicted scenario value badges
    extra_x = max(2.5, n * 0.16)
    ax.set_xlim(-0.5, n - 0.5 + extra_x)
    ax.set_ylim(y_min - span * 0.16, y_max + span * 0.18)

    if np.any(fore_mask):
        end_vals = [float(f_opt[-1]), float(f_exp[-1]), float(f_cons[-1])]
        end_cols = [theme.NEON_GREEN, theme.NEON_TURQUOISE, theme.NEON_ORANGE]
        min_gap = (ax.get_ylim()[1] - ax.get_ylim()[0]) * 0.11
        safe_ys = _deconflict_y_positions(end_vals, min_gap)
        for sy, val, col in zip(safe_ys, end_vals, end_cols):
            ax.text(
                fx[-1] + max(0.8, n * 0.02),
                sy,
                theme.fmt_tl_axis(val),
                ha="left", va="center",
                color=col, fontsize=8.2, fontweight="bold",
                zorder=8,
            )

    fig.subplots_adjust(left=0.105 if figsize[0] >= 7.5 else 0.15, right=0.97, top=0.84, bottom=0.15)

    annot = _create_tooltip_artist(ax)

    def on_hover(event):
        if event.inaxes != ax or event.xdata is None:
            if annot.get_visible():
                annot.set_visible(False)
                fig.canvas.draw_idle()
            return
        idx = int(round(event.xdata))
        if 0 <= idx < n:
            lines = [dates[idx].strftime("%d.%m.%Y") if hasattr(dates[idx], "strftime") else str(dates[idx])]
            anchor_y = 0.0
            if pd.notna(real[idx]):
                anchor_y = float(real[idx])
                lines.append(f"Gerçekleşen: {theme.fmt_tl(anchor_y)}")
            if pd.notna(exp[idx]):
                anchor_y = float(exp[idx])
                lines.append(f"İyimser: {theme.fmt_tl(float(opt[idx]))}")
                lines.append(f"Beklenen: {theme.fmt_tl(float(exp[idx]))}")
                lines.append(f"Temkinli: {theme.fmt_tl(float(cons[idx]))}")
            _position_tooltip(ax, annot, idx, anchor_y, "\n".join(lines))
            fig.canvas.draw_idle()

    fig._nova_hover_cb = on_hover
    return fig


# ---------------------------------------------------------------------------
# 6. GOALS / RUNWAY: Period Balance Projection Chart (Zero Clipped Dates)
# ---------------------------------------------------------------------------
def build_runway_projection_figure(
    projection_df: pd.DataFrame,
    target_day: Optional[date] = None,
    figsize: Tuple[float, float] = (9.6, 3.6),
    dpi: int = 100,
) -> Figure:
    if projection_df is None or projection_df.empty:
        return build_empty_figure(
            "Dönem Sonu Bakiye Projeksiyonu",
            "Projeksiyon grafiği için dönem verisi gerekiyor.",
            figsize=figsize,
            dpi=dpi,
        )

    fig = Figure(figsize=figsize, dpi=dpi, facecolor=theme.CARD_BG)
    ax = fig.add_subplot(111)

    n = len(projection_df)
    x = np.arange(n)
    days = projection_df["gun"].tolist()
    labels = [d.strftime("%d.%m") if hasattr(d, "strftime") else str(d) for d in days]

    real = projection_df["gerceklesen_bakiye"].values if "gerceklesen_bakiye" in projection_df else np.full(n, np.nan)
    proj = projection_df["tahmini_bakiye"].values if "tahmini_bakiye" in projection_df else np.full(n, np.nan)
    proj7 = projection_df["tahmini_bakiye_son7"].values if "tahmini_bakiye_son7" in projection_df else np.full(n, np.nan)

    r_mask = pd.notna(real)
    p_mask = pd.notna(proj)
    p7_mask = pd.notna(proj7)

    if np.any(r_mask):
        ax.plot(x[r_mask], real[r_mask].astype(float), color=theme.NEON_TURQUOISE, linewidth=2.3,
                marker="o", markersize=3.2, label="Gerçekleşen", zorder=5)
        ax.fill_between(x[r_mask], 0, real[r_mask].astype(float), color=theme.NEON_TURQUOISE, alpha=0.07, zorder=1)
    if np.any(p_mask):
        ax.plot(x[p_mask], proj[p_mask].astype(float), color=theme.NEON_ORANGE, linewidth=2.1,
                linestyle="--", label="Dönem Ortalaması", zorder=4)
    if np.any(p7_mask):
        ax.plot(x[p7_mask], proj7[p7_mask].astype(float), color=theme.NEON_PURPLE, linewidth=1.8,
                linestyle=":", label="Son 7 Gün Hızı", zorder=4)

    ax.axhline(0, color=theme.NEON_RED, linewidth=1.1, linestyle="-", alpha=0.7, label="0 TL Eşiği", zorder=2)

    if target_day is not None and target_day in days:
        t_idx = days.index(target_day)
        ax.axvline(t_idx, color=theme.NEON_BLUE, linewidth=1.2, linestyle="--", alpha=0.75, label="Hedef Gün", zorder=2)

    _apply_dark_axis(ax, y_currency=True)
    ax.set_title(
        "Dönem Sonu Bakiye Projeksiyonu",
        loc="left", pad=16, color=theme.TEXT_PRIMARY, fontsize=10.5, fontweight="bold",
    )
    _place_header_legend(ax, ncol=5, y_anchor=1.03, fontsize=7.6)

    max_ticks = 9 if figsize[0] >= 8.0 else 6
    tick_idx = _sparse_tick_indices(n, max_ticks=max_ticks)
    ax.set_xticks(tick_idx)
    ax.set_xticklabels([labels[i] for i in tick_idx], color=theme.TEXT_SECONDARY, fontsize=8.3)
    ax.set_xlim(-0.4, max(0.4, n - 0.6))

    all_vals = []
    for arr in (real, proj, proj7):
        v = arr[pd.notna(arr)]
        if len(v):
            all_vals.extend(v.astype(float).tolist())
    y_min = min([0.0] + all_vals)
    y_max = max([100.0] + all_vals)
    span = max(100.0, y_max - y_min)
    ax.set_ylim(y_min - span * 0.14, y_max + span * 0.16)

    fig.subplots_adjust(left=0.105 if figsize[0] >= 7.5 else 0.15, right=0.975, top=0.83, bottom=0.16)
    return fig


# ---------------------------------------------------------------------------
# 7 & 8. INVESTMENTS: Distribution & Cumulative Value Over Time
# ---------------------------------------------------------------------------
def build_investment_distribution_figure(
    dist_df: pd.DataFrame,
    label_col: str,
    value_col: str,
    title: str = "Portföy Dağılımı",
    figsize: Tuple[float, float] = (5.8, 3.8),
    dpi: int = 100,
) -> Figure:
    if dist_df is None or dist_df.empty:
        return build_empty_figure(
            title,
            "Bu görünümde yatırım hareketi bulunmuyor.",
            figsize=figsize,
            dpi=dpi,
        )

    plot_df = dist_df.copy().reset_index(drop=True)
    if len(plot_df) > 8:
        top = plot_df.iloc[:7].copy()
        rest = round(float(plot_df.iloc[7:][value_col].sum()), 2)
        plot_df = pd.concat([top, pd.DataFrame([{label_col: "Diğer", value_col: rest}])], ignore_index=True)

    names = [theme.truncate_text(str(x), 18) for x in plot_df[label_col].tolist()]
    vals = plot_df[value_col].astype(float).tolist()
    n = len(names)

    fig = Figure(figsize=figsize, dpi=dpi, facecolor=theme.CARD_BG)
    ax = fig.add_subplot(111)
    y = np.arange(n)
    colors = [theme.NEON_PURPLE if v >= 0 else theme.NEON_RED for v in vals]
    ax.barh(y, vals, color=colors, height=0.56, zorder=3)
    ax.axvline(0, color=theme.BORDER_LIGHT, linewidth=1.0, zorder=2)
    ax.set_yticks(y)
    ax.set_yticklabels(names, color=theme.TEXT_PRIMARY, fontsize=8.7)
    ax.invert_yaxis()

    _apply_dark_axis(ax, y_currency=False, x_grid=True)
    ax.yaxis.grid(False)
    ax.xaxis.set_major_locator(MaxNLocator(nbins=4))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: theme.fmt_tl_axis(v)))
    ax.set_title(title, loc="left", pad=14, color=theme.TEXT_PRIMARY, fontsize=10.2, fontweight="bold")

    min_v = min(0.0, min(vals))
    max_v = max(0.0, max(vals))
    span = max(100.0, max_v - min_v)
    ax.set_xlim(min_v - span * 0.30 if min_v < 0 else 0.0, max_v + span * 0.36)

    for i, v in enumerate(vals):
        ha = "left" if v >= 0 else "right"
        dx = 6 if v >= 0 else -6
        ax.annotate(
            theme.fmt_tl(v, decimals=0),
            xy=(v, i), xytext=(dx, 0), textcoords="offset points",
            va="center", ha=ha, color=theme.TEXT_PRIMARY, fontsize=8.2, fontweight="bold",
        )

    longest = max((len(s) for s in names), default=8)
    left_m = min(0.36, max(0.22, 0.10 + longest * 0.0115))
    fig.subplots_adjust(left=left_m, right=0.95, top=0.86, bottom=0.14)
    return fig


def build_investment_timeline_figure(
    timeline_df: pd.DataFrame,
    figsize: Tuple[float, float] = (6.6, 3.8),
    dpi: int = 100,
) -> Figure:
    if timeline_df is None or timeline_df.empty:
        return build_empty_figure(
            "Zaman İçinde Net Yatırım Değişimi",
            "Yatırım zaman serisi için ekstrede yatırım işlemi bulunmalıdır.",
            figsize=figsize,
            dpi=dpi,
        )

    fig = Figure(figsize=figsize, dpi=dpi, facecolor=theme.CARD_BG)
    ax = fig.add_subplot(111)

    n = len(timeline_df)
    x = np.arange(n)
    labels = timeline_df["etiket"].astype(str).tolist()
    vals = timeline_df["kumulatif_net"].astype(float).values

    ax.plot(
        x, vals, color=theme.NEON_PURPLE, linewidth=2.4,
        marker="o", markersize=4.0 if n <= 20 else 2.6,
        markerfacecolor=theme.CARD_BG, markeredgewidth=1.6,
        label="Kümülatif Net Yatırım", zorder=4,
    )
    ax.fill_between(x, 0, vals, color=theme.NEON_PURPLE, alpha=0.12, zorder=2)
    if float(np.min(vals)) < 0:
        ax.axhline(0, color=theme.NEON_RED, linewidth=0.9, linestyle=":", alpha=0.7)

    _apply_dark_axis(ax, y_currency=True)
    ax.set_title(
        "Zaman İçinde Net Yatırım Değeri",
        loc="left", pad=15, color=theme.TEXT_PRIMARY, fontsize=10.2, fontweight="bold",
    )
    _place_header_legend(ax, ncol=1, y_anchor=1.03, fontsize=7.9)

    tick_idx = _sparse_tick_indices(n, max_ticks=7)
    ax.set_xticks(tick_idx)
    ax.set_xticklabels([labels[i] for i in tick_idx], color=theme.TEXT_SECONDARY, fontsize=8.3)
    ax.set_xlim(-0.35, max(0.35, n - 0.65))

    y_min = min(0.0, float(np.min(vals)))
    y_max = max(100.0, float(np.max(vals)))
    span = max(100.0, y_max - y_min)
    ax.set_ylim(y_min - span * 0.12 if y_min < 0 else 0.0, y_max + span * 0.18)

    fig.subplots_adjust(left=0.14, right=0.97, top=0.84, bottom=0.15)
    return fig


# ---------------------------------------------------------------------------
# Memory-Safe, Auto-Resizing Tk Canvas Host
# ---------------------------------------------------------------------------
if ctk is not None:
    class ChartHost(ctk.CTkFrame):
        """Embeds a Matplotlib Figure cleanly inside a NOVA card with zero memory leaks."""

        def __init__(self, master, min_height: int = 280, dpi: int = 100, **kwargs):
            kwargs.setdefault("fg_color", theme.CARD_BG)
            kwargs.setdefault("corner_radius", theme.CARD_RADIUS)
            kwargs.setdefault("border_width", 1)
            kwargs.setdefault("border_color", theme.BORDER)
            kwargs.setdefault("height", min_height)
            super().__init__(master, **kwargs)
            self.pack_propagate(False)
            self._min_height = min_height
            self._dpi = dpi
            self._mpl_fig: Optional[Figure] = None
            self._mpl_canvas = None
            self._builder: Optional[Callable[[Tuple[float, float], int], Figure]] = None
            self._resize_job = None
            self._last_size: Tuple[int, int] = (0, 0)
            self.bind("<Configure>", self._on_resize)

        def set_builder(self, builder_fn: Callable[[Tuple[float, float], int], Figure]) -> None:
            self._builder = builder_fn
            self.render()

        def clear(self) -> None:
            if self._mpl_canvas is not None:
                try:
                    self._mpl_canvas.get_tk_widget().destroy()
                except Exception:
                    pass
                self._mpl_canvas = None
            if self._mpl_fig is not None:
                try:
                    plt.close(self._mpl_fig)
                except Exception:
                    pass
                self._mpl_fig = None

        def _compute_figsize(self) -> Tuple[float, float]:
            w = max(self.winfo_width(), 420)
            h = max(self.winfo_height(), self._min_height)
            # Subtract inner card padding
            fig_w = max(4.2, min(16.0, (w - 16) / float(self._dpi)))
            fig_h = max(2.6, min(10.0, (h - 16) / float(self._dpi)))
            return (round(fig_w, 2), round(fig_h, 2))

        def render(self) -> None:
            if self._builder is None:
                return
            try:
                if not self.winfo_exists():
                    return
            except Exception:
                return
            self.clear()
            figsize = self._compute_figsize()
            fig = self._builder(figsize, self._dpi)
            self._mpl_fig = fig
            canvas = FigureCanvasTkAgg(fig, master=self)
            self._mpl_canvas = canvas

            if hasattr(fig, "_nova_hover_cb"):
                canvas.mpl_connect("motion_notify_event", fig._nova_hover_cb)
            if hasattr(fig, "_nova_pick_cb"):
                canvas.mpl_connect("pick_event", fig._nova_pick_cb)
            if hasattr(fig, "_nova_click_cb"):
                canvas.mpl_connect("button_press_event", fig._nova_click_cb)

            canvas.draw()
            widget = canvas.get_tk_widget()
            widget.configure(bg=theme.CARD_BG, highlightthickness=0, bd=0)
            if hasattr(fig, "_nova_click_cb") or hasattr(fig, "_nova_pick_cb"):
                widget.configure(cursor="hand2")
            widget.pack(fill="both", expand=True, padx=8, pady=8)

        def _on_resize(self, event) -> None:
            if event.widget is not self:
                return
            new_size = (event.width, event.height)
            if abs(new_size[0] - self._last_size[0]) < 24 and abs(new_size[1] - self._last_size[1]) < 24:
                return
            self._last_size = new_size
            if self._resize_job is not None:
                try:
                    self.after_cancel(self._resize_job)
                except Exception:
                    pass
            if self._builder is not None and event.width > 120 and event.height > 120:
                self._resize_job = self.after(220, self.render)

        def destroy(self):
            self.clear()
            super().destroy()
