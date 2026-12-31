"""NOVA FINANCE — Minimalist Dark Neon Finance Design System."""

import platform
from tkinter import ttk
from typing import Optional

try:
    import customtkinter as ctk
except ImportError:
    ctk = None

BG_DEEP = "#090D18"        # Sidebar & window backdrop
BG_MAIN = "#0D1322"        # Primary content canvas
BG_SURFACE = "#111827"     # Subtle elevated panel / header surface

CARD_BG = "#141C2E"        # Standard card background
CARD_HOVER = "#192338"     # Card hover / active menu item
CARD_ELEVATED = "#1D2940"  # Inputs, badges, secondary buttons

BORDER = "#1F2A3E"         # Calm, minimalist hairline border
BORDER_LIGHT = "#2E3D59"   # Emphasized / hover border

NEON_TURQUOISE = "#00E5CC"  # Active nav, net savings, dynamic limit, income line
NEON_BLUE = "#3B82F6"       # Balance, primary actions, realized line
NEON_PURPLE = "#9B5CFF"     # Investments, installments, goals, KK layer
NEON_PINK = "#F472B6"       # Expenses
NEON_GREEN = "#22C55E"      # Income, paid, positive delta, optimistic
NEON_ORANGE = "#F59E0B"     # Warnings, pending, cautious
NEON_RED = "#EF4444"        # Danger, over-limit, delete

HOVER_TURQUOISE = "#00C9B4"
HOVER_BLUE = "#2563EB"
HOVER_PURPLE = "#8442F5"
HOVER_GREEN = "#16A34A"
HOVER_ORANGE = "#D97706"
HOVER_RED = "#DC2626"
HOVER_SECONDARY = "#25334F"

TINT_TURQUOISE = "#0E2530"
TINT_BLUE = "#12213D"
TINT_PURPLE = "#1E1938"
TINT_PINK = "#2A182D"
TINT_GREEN = "#102621"
TINT_ORANGE = "#292115"
TINT_RED = "#2A161F"

TEXT_PRIMARY = "#F8FAFC"
TEXT_SECONDARY = "#A8B3C7"
TEXT_MUTED = "#718096"

CHART_CATEGORY_PALETTE = [
    "#00E5CC", "#3B82F6", "#9B5CFF", "#F472B6", "#22C55E",
    "#F59E0B", "#38BDF8", "#FB7185", "#A78BFA", "#34D399", "#64748B",
]

SIDEBAR_WIDTH = 212
CARD_RADIUS = 14
BUTTON_RADIUS = 9
INPUT_RADIUS = 9
CARD_PAD = 16
GRID_GAP = 12
SECTION_GAP = 14
APP_VERSION = "v2.1"

FONT_FAMILY = "Segoe UI" if platform.system() == "Windows" else "DejaVu Sans"


def get_font(size: int, weight: str = "normal"):
    """Returns a CTkFont with integer size (prevents Tk fractional font crashes)."""
    int_size = max(9, int(round(size)))
    if ctk is None:
        return (FONT_FAMILY, int_size, weight)
    return ctk.CTkFont(family=FONT_FAMILY, size=int_size, weight=weight)


def fmt_tl(val: Optional[float], signed: bool = False, decimals: int = 2) -> str:
    if val is None:
        return "Veri yok"
    try:
        num = float(val)
    except (TypeError, ValueError):
        return "0,00 TL"
    if abs(num) < 1e-9:
        num = 0.0
    sign = ""
    if num < 0:
        sign = "-"
        num = abs(num)
    elif signed and num > 0:
        sign = "+"
    formatted = f"{num:,.{decimals}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{sign}{formatted} TL"


def fmt_tl_axis(val: float) -> str:
    try:
        num = float(val)
    except (TypeError, ValueError):
        return "0 ₺"
    if abs(num) < 1e-9:
        return "0 ₺"
    sign = "-" if num < 0 else ""
    a = abs(num)
    if a >= 1_000_000_000:
        s = f"{a / 1_000_000_000:.1f}".replace(".", ",")
        return f"{sign}{s} Mr ₺"
    if a >= 1_000_000:
        s = f"{a / 1_000_000:.1f}".replace(".", ",")
        return f"{sign}{s} Mn ₺"
    if a >= 10_000:
        s = f"{a / 1_000:.1f}".replace(".", ",").rstrip("0").rstrip(",")
        return f"{sign}{s} B ₺"
    formatted = f"{a:,.0f}".replace(",", ".")
    return f"{sign}{formatted} ₺"


def fmt_pct(val: Optional[float], signed: bool = False) -> str:
    if val is None:
        return "-"
    num = float(val)
    sign = "+" if signed and num > 0 else ("-" if num < 0 else "")
    s = f"{abs(num):.1f}".replace(".", ",")
    return f"{sign}%{s}"


def truncate_text(text: str, max_len: int = 24) -> str:
    s = str(text or "").strip()
    if len(s) <= max_len:
        return s
    return s[: max(3, max_len - 1)].rstrip() + "…"


def configure_treeview_style() -> None:
    style = ttk.Style()
    try:
        style.theme_use("clam")
    except Exception:
        pass

    style.configure(
        "Nova.Treeview",
        background=CARD_BG,
        foreground=TEXT_PRIMARY,
        fieldbackground=CARD_BG,
        rowheight=34,
        borderwidth=0,
        relief="flat",
        font=(FONT_FAMILY, 10),
    )
    style.configure(
        "Nova.Treeview.Heading",
        background=BG_SURFACE,
        foreground=TEXT_SECONDARY,
        relief="flat",
        borderwidth=0,
        padding=(10, 8),
        font=(FONT_FAMILY, 9, "bold"),
    )
    style.map("Nova.Treeview", background=[("selected", "#1E3A5F")], foreground=[("selected", TEXT_PRIMARY)])
    style.map("Nova.Treeview.Heading", background=[("active", CARD_HOVER)], foreground=[("active", TEXT_PRIMARY)])
    style.layout("Nova.Treeview", [("Nova.Treeview.treearea", {"sticky": "nswe"})])


def apply_treeview_tags(tree: ttk.Treeview) -> None:
    tree.tag_configure("odd", background=CARD_BG, foreground=TEXT_PRIMARY)
    tree.tag_configure("even", background="#172033", foreground=TEXT_PRIMARY)
    tree.tag_configure("hover", background=CARD_ELEVATED)
    tree.tag_configure("income", foreground=NEON_TURQUOISE)
    tree.tag_configure("expense", foreground=NEON_PINK)
    tree.tag_configure("invest", foreground=NEON_PURPLE)
    tree.tag_configure("warning", foreground=NEON_ORANGE)
    tree.tag_configure("excluded", foreground=TEXT_MUTED)
