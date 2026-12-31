"""NOVA FINANCE — Minimalist Dark Neon Glassmorphism UI Components."""

import re
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Callable, Dict, List, Optional, Tuple

import customtkinter as ctk

import core
import theme


def make_primary_button(master, text: str, command: Callable, accent: str = "blue", width: int = 0, height: int = 34, **kwargs):
    fg = theme.NEON_TURQUOISE if accent == "turquoise" else (theme.NEON_PURPLE if accent == "purple" else theme.NEON_BLUE)
    hover = theme.HOVER_TURQUOISE if accent == "turquoise" else (theme.HOVER_PURPLE if accent == "purple" else theme.HOVER_BLUE)
    text_col = theme.BG_DEEP if accent == "turquoise" else theme.TEXT_PRIMARY
    opts = dict(
        text=text,
        command=command,
        fg_color=fg,
        hover_color=hover,
        text_color=text_col,
        corner_radius=theme.BUTTON_RADIUS,
        height=height,
        font=theme.get_font(12, "bold"),
    )
    if width > 0:
        opts["width"] = width
    opts.update(kwargs)
    return ctk.CTkButton(master, **opts)


def make_secondary_button(master, text: str, command: Callable, width: int = 0, height: int = 34, **kwargs):
    opts = dict(
        text=text,
        command=command,
        fg_color=theme.CARD_ELEVATED,
        hover_color=theme.HOVER_SECONDARY,
        text_color=theme.TEXT_PRIMARY,
        border_width=1,
        border_color=theme.BORDER_LIGHT,
        corner_radius=theme.BUTTON_RADIUS,
        height=height,
        font=theme.get_font(12, "normal"),
    )
    if width > 0:
        opts["width"] = width
    opts.update(kwargs)
    return ctk.CTkButton(master, **opts)


def make_danger_button(master, text: str, command: Callable, width: int = 0, height: int = 30, **kwargs):
    opts = dict(
        text=text,
        command=command,
        fg_color=theme.TINT_RED,
        hover_color=theme.HOVER_RED,
        text_color=theme.NEON_RED,
        border_width=1,
        border_color="#5B2129",
        corner_radius=theme.BUTTON_RADIUS,
        height=height,
        font=theme.get_font(12, "bold"),
    )
    if width > 0:
        opts["width"] = width
    opts.update(kwargs)
    return ctk.CTkButton(master, **opts)


def style_option_menu(master, values: List[str], variable: tk.StringVar, command: Optional[Callable] = None, width: int = 155, height: int = 34):
    safe_values = values if values else ["Seçenek yok"]
    return ctk.CTkOptionMenu(
        master,
        values=safe_values,
        variable=variable,
        command=command,
        width=width,
        height=height,
        corner_radius=theme.INPUT_RADIUS,
        fg_color=theme.CARD_ELEVATED,
        button_color=theme.BORDER_LIGHT,
        button_hover_color=theme.NEON_BLUE,
        dropdown_fg_color=theme.CARD_BG,
        dropdown_hover_color=theme.CARD_ELEVATED,
        dropdown_text_color=theme.TEXT_PRIMARY,
        text_color=theme.TEXT_PRIMARY,
        font=theme.get_font(12),
    )


def style_entry(master, textvariable: Optional[tk.StringVar] = None, placeholder: str = "", width: int = 0, height: int = 34, **kwargs):
    opts = dict(
        fg_color=theme.CARD_ELEVATED,
        border_color=theme.BORDER_LIGHT,
        border_width=1,
        text_color=theme.TEXT_PRIMARY,
        placeholder_text_color=theme.TEXT_MUTED,
        corner_radius=theme.INPUT_RADIUS,
        height=height,
        font=theme.get_font(12),
    )
    if textvariable is not None:
        opts["textvariable"] = textvariable
    if placeholder and textvariable is None:
        opts["placeholder_text"] = placeholder
    if width > 0:
        opts["width"] = width
    opts.update(kwargs)
    return ctk.CTkEntry(master, **opts)


class PlaceholderEntry(ctk.CTkEntry):
    """CTkEntry with faded example text that disappears the instant typing starts.

    Avoids CustomTkinter's placeholder_text/textvariable conflict completely.
    get_value() always returns "" when the faded example text is shown.
    """

    def __init__(
        self,
        master,
        placeholder: str = "",
        initial_value: str = "",
        on_change: Optional[Callable[[str], None]] = None,
        width: int = 140,
        height: int = 34,
        **kwargs,
    ):
        kwargs.setdefault("fg_color", theme.CARD_ELEVATED)
        kwargs.setdefault("border_color", theme.BORDER_LIGHT)
        kwargs.setdefault("border_width", 1)
        kwargs.setdefault("text_color", theme.TEXT_PRIMARY)
        kwargs.setdefault("corner_radius", theme.INPUT_RADIUS)
        kwargs.setdefault("font", theme.get_font(12))
        kwargs.pop("textvariable", None)
        kwargs.pop("placeholder_text", None)
        super().__init__(master, width=width, height=height, **kwargs)

        self._nova_ph_text = str(placeholder or "")
        self._nova_ph_active = False
        self._nova_on_change = on_change

        self.bind("<FocusIn>", self._on_focus_in, add="+")
        self.bind("<FocusOut>", self._on_focus_out, add="+")
        self.bind("<ButtonRelease-1>", self._on_click, add="+")
        self.bind("<KeyPress>", self._on_key_press, add="+")
        self.bind("<KeyRelease>", self._on_key_release, add="+")
        self.bind("<<Paste>>", self._on_paste, add="+")
        self.bind("<Control-v>", self._on_paste, add="+")
        self.bind("<Control-V>", self._on_paste, add="+")

        self.set_value(initial_value, notify=False)

    def _show_placeholder(self) -> None:
        super().delete(0, "end")
        if self._nova_ph_text:
            super().insert(0, self._nova_ph_text)
            self.configure(text_color=theme.TEXT_MUTED)
            self._nova_ph_active = True
        else:
            self.configure(text_color=theme.TEXT_PRIMARY)
            self._nova_ph_active = False

    def _clear_placeholder(self) -> None:
        if self._nova_ph_active:
            super().delete(0, "end")
            self.configure(text_color=theme.TEXT_PRIMARY)
            self._nova_ph_active = False

    def _on_focus_in(self, _event=None):
        if self._nova_ph_active:
            try:
                self.icursor(0)
                self.select_clear()
            except Exception:
                pass

    def _on_click(self, _event=None):
        if self._nova_ph_active:
            try:
                self.icursor(0)
                self.select_clear()
            except Exception:
                pass

    def _on_focus_out(self, _event=None):
        if not self._nova_ph_active and super().get() == "":
            self._show_placeholder()

    def _on_paste(self, _event=None):
        self._clear_placeholder()
        if self._nova_on_change is not None:
            self.after(10, lambda: self._nova_on_change(self.get_value()))

    def _on_key_press(self, event):
        if not self._nova_ph_active:
            return None
        keysym = getattr(event, "keysym", "")
        char = getattr(event, "char", "")
        if keysym in ("Tab", "ISO_Left_Tab", "Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R", "Escape"):
            return None
        if keysym in ("BackSpace", "Delete", "Left", "Right", "Up", "Down", "Home", "End"):
            try:
                self.icursor(0)
            except Exception:
                pass
            return "break"
        if char and ord(char) >= 32:
            self._clear_placeholder()
            return None
        return None

    def _on_key_release(self, _event=None):
        if not self._nova_ph_active and self._nova_on_change is not None:
            self._nova_on_change(self.get_value())

    def get_value(self) -> str:
        if self._nova_ph_active:
            return ""
        return super().get()

    def set_value(self, text: str, notify: bool = False) -> None:
        val = str(text or "")
        self._nova_ph_active = False
        super().delete(0, "end")
        if val == "":
            self._show_placeholder()
        else:
            self.configure(text_color=theme.TEXT_PRIMARY)
            super().insert(0, val)
        if notify and self._nova_on_change is not None:
            self._nova_on_change(self.get_value())


class LabeledEntry(ctk.CTkFrame):
    def __init__(
        self,
        master,
        label: str,
        variable: Optional[tk.StringVar] = None,
        width: int = 140,
        placeholder: str = "",
        on_change: Optional[Callable[[str], None]] = None,
        **kwargs,
    ):
        super().__init__(master, fg_color="transparent", width=0, height=0)
        ctk.CTkLabel(
            self, text=label, font=theme.get_font(11),
            text_color=theme.TEXT_SECONDARY, anchor="w",
        ).pack(fill="x", pady=(0, 3))
        if placeholder:
            init_val = variable.get() if variable is not None else ""
            def _handle_change(val: str):
                if variable is not None:
                    variable.set(val)
                if on_change is not None:
                    on_change(val)
            self.entry = PlaceholderEntry(
                self, placeholder=placeholder, initial_value=init_val,
                on_change=_handle_change, width=width, **kwargs,
            )
            self.entry.pack(fill="x")
        else:
            self.entry = style_entry(self, textvariable=variable, width=width, **kwargs)
            self.entry.pack(fill="x")

    def get_value(self) -> str:
        if isinstance(self.entry, PlaceholderEntry):
            return self.entry.get_value()
        return self.entry.get()

    def set_value(self, text: str, notify: bool = False) -> None:
        if isinstance(self.entry, PlaceholderEntry):
            self.entry.set_value(text, notify=notify)
        else:
            self.entry.delete(0, "end")
            if text:
                self.entry.insert(0, str(text))


class KPICard(ctk.CTkFrame):
    def __init__(self, master, title: str, accent_color: str, **kwargs):
        super().__init__(
            master,
            fg_color=theme.CARD_BG,
            corner_radius=theme.CARD_RADIUS,
            border_width=1,
            border_color=theme.BORDER,
            height=104,
            **kwargs,
        )
        self.grid_propagate(False)
        self.pack_propagate(False)
        self._accent = accent_color

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=16, pady=12)

        top_row = ctk.CTkFrame(body, fg_color="transparent")
        top_row.pack(fill="x")

        dot = ctk.CTkLabel(
            top_row, text="●", font=theme.get_font(9),
            text_color=accent_color, width=12,
        )
        dot.pack(side="left", padx=(0, 5))

        self.title_lbl = ctk.CTkLabel(
            top_row, text=title,
            font=theme.get_font(12),
            text_color=theme.TEXT_SECONDARY,
            anchor="w",
        )
        self.title_lbl.pack(side="left", fill="x", expand=True)

        self.badge_lbl = ctk.CTkLabel(
            top_row, text="",
            font=theme.get_font(10, "bold"),
            text_color=accent_color,
            fg_color="transparent",
            corner_radius=6,
            padx=5, pady=1,
        )
        self.badge_lbl.pack(side="right")

        self.value_lbl = ctk.CTkLabel(
            body, text="0,00 TL",
            font=theme.get_font(20, "bold"),
            text_color=theme.TEXT_PRIMARY,
            anchor="w",
        )
        self.value_lbl.pack(fill="x", pady=(6, 2))

        self.sub_lbl = ctk.CTkLabel(
            body, text="Veri bekleniyor",
            font=theme.get_font(11),
            text_color=theme.TEXT_MUTED,
            anchor="w",
        )
        self.sub_lbl.pack(fill="x")

        for widget in (self, body, top_row, dot, self.title_lbl, self.value_lbl, self.sub_lbl):
            widget.bind("<Enter>", self._on_enter)
            widget.bind("<Leave>", self._on_leave)

    def _on_enter(self, _event=None):
        self.configure(fg_color=theme.CARD_HOVER, border_color=theme.BORDER_LIGHT)

    def _on_leave(self, _event=None):
        self.configure(fg_color=theme.CARD_BG, border_color=theme.BORDER)

    def set_data(
        self,
        value_text: str,
        sub_text: str = "",
        badge_text: str = "",
        badge_color: Optional[str] = None,
        badge_bg: Optional[str] = None,
        value_color: Optional[str] = None,
    ) -> None:
        self.value_lbl.configure(text=value_text, text_color=value_color or theme.TEXT_PRIMARY)
        self.sub_lbl.configure(text=sub_text)
        if badge_text:
            self.badge_lbl.configure(
                text=badge_text,
                text_color=badge_color or self._accent,
                fg_color=badge_bg or theme.CARD_ELEVATED,
            )
        else:
            self.badge_lbl.configure(text="", fg_color="transparent")


class SectionCard(ctk.CTkFrame):
    def __init__(self, master, title: str = "", subtitle: str = "", **kwargs):
        kwargs.setdefault("fg_color", theme.CARD_BG)
        kwargs.setdefault("corner_radius", theme.CARD_RADIUS)
        kwargs.setdefault("border_width", 1)
        kwargs.setdefault("border_color", theme.BORDER)
        kwargs.setdefault("height", 0)
        super().__init__(master, **kwargs)

        self.header_frame = None
        self.header_right = None
        if title:
            self.header_frame = ctk.CTkFrame(self, fg_color="transparent", width=0, height=0)
            self.header_frame.pack(fill="x", padx=16, pady=(12, 8))

            left = ctk.CTkFrame(self.header_frame, fg_color="transparent", width=0, height=0)
            left.pack(side="left", fill="x", expand=True)
            self.title_lbl = ctk.CTkLabel(
                left, text=title, font=theme.get_font(14, "bold"),
                text_color=theme.TEXT_PRIMARY, anchor="w",
            )
            self.title_lbl.pack(anchor="w")
            if subtitle:
                self.subtitle_lbl = ctk.CTkLabel(
                    left, text=subtitle, font=theme.get_font(11),
                    text_color=theme.TEXT_MUTED, anchor="w",
                )
                self.subtitle_lbl.pack(anchor="w", pady=(1, 0))

            # width=0, height=0 eliminates CustomTkinter's 200px default blank gap!
            self.header_right = ctk.CTkFrame(self.header_frame, fg_color="transparent", width=0, height=0)
            self.header_right.pack(side="right")

        self.body = ctk.CTkFrame(self, fg_color="transparent", width=0, height=0)
        self.body.pack(fill="both", expand=True, padx=16, pady=(0, 12))


NAV_ITEMS: List[Tuple[str, str, str]] = [
    ("overview", "◈", "Genel Bakış"),
    ("transactions", "≡", "İşlemler"),
    ("smart", "✦", "Akıllı Analiz"),
    ("planning", "◷", "Planlama"),
    ("portfolio", "▲", "Portföy"),
    ("settings", "⚙", "Ayarlar"),
    ("developer", "★", "Geliştirici"),
]

NAV_SECTIONS = [("MENÜ", NAV_ITEMS)]


class NovaSidebar(ctk.CTkFrame):
    def __init__(self, master, on_select: Callable[[str], None]):
        super().__init__(
            master,
            width=theme.SIDEBAR_WIDTH,
            corner_radius=0,
            fg_color=theme.BG_DEEP,
        )
        self.grid_propagate(False)
        self.pack_propagate(False)
        self._on_select = on_select
        self._buttons: Dict[str, Tuple[ctk.CTkFrame, ctk.CTkFrame, ctk.CTkButton]] = {}
        self._active_key: str = "overview"

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        brand = ctk.CTkFrame(self, fg_color="transparent")
        brand.grid(row=0, column=0, sticky="ew", padx=18, pady=(22, 18))

        ctk.CTkLabel(
            brand, text="◈", font=theme.get_font(20, "bold"),
            text_color=theme.NEON_TURQUOISE,
        ).pack(side="left", padx=(0, 9))

        ctk.CTkLabel(
            brand, text="NOVA",
            font=theme.get_font(17, "bold"), text_color=theme.TEXT_PRIMARY,
        ).pack(side="left")

        ctk.CTkLabel(
            brand, text="FINANCE",
            font=theme.get_font(11, "bold"), text_color=theme.TEXT_MUTED,
        ).pack(side="left", padx=(6, 0), pady=(3, 0))

        nav_box = ctk.CTkFrame(self, fg_color="transparent")
        nav_box.grid(row=1, column=0, sticky="new", padx=10)

        for key, icon, label in NAV_ITEMS:
            row = ctk.CTkFrame(nav_box, fg_color="transparent", corner_radius=9, height=40)
            row.pack(fill="x", pady=3)
            row.pack_propagate(False)

            indicator = ctk.CTkFrame(row, width=3, fg_color="transparent", corner_radius=2)
            indicator.pack(side="left", fill="y", padx=(2, 4), pady=8)

            btn = ctk.CTkButton(
                row,
                text=f"  {icon}   {label}",
                anchor="w",
                fg_color="transparent",
                hover_color=theme.CARD_BG,
                text_color=theme.TEXT_SECONDARY,
                corner_radius=8,
                height=38,
                font=theme.get_font(13, "normal"),
                command=lambda k=key: self.select(k),
            )
            btn.pack(side="left", fill="both", expand=True)
            self._buttons[key] = (row, indicator, btn)

        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.grid(row=2, column=0, sticky="ew", padx=16, pady=(8, 16))

        self.db_dot_lbl = ctk.CTkLabel(
            footer, text="● SQLite Bağlı",
            font=theme.get_font(11), text_color=theme.NEON_GREEN, anchor="w",
        )
        self.db_dot_lbl.pack(fill="x")

        self.db_meta_lbl = ctk.CTkLabel(
            footer, text=f"0 işlem · {theme.APP_VERSION}",
            font=theme.get_font(10), text_color=theme.TEXT_MUTED, anchor="w",
        )
        self.db_meta_lbl.pack(fill="x", pady=(1, 0))

        sep = ctk.CTkFrame(self, width=1, fg_color=theme.BORDER, corner_radius=0)
        sep.grid(row=0, column=1, rowspan=3, sticky="ns")

        self._refresh_nav_styles()

    def select(self, key: str) -> None:
        if key not in self._buttons:
            return
        self._active_key = key
        self._refresh_nav_styles()
        self._on_select(key)

    def _refresh_nav_styles(self) -> None:
        for key, (row, indicator, btn) in self._buttons.items():
            if key == self._active_key:
                row.configure(fg_color=theme.CARD_BG)
                indicator.configure(fg_color=theme.NEON_TURQUOISE)
                btn.configure(
                    fg_color=theme.CARD_BG,
                    hover_color=theme.CARD_BG,
                    text_color=theme.TEXT_PRIMARY,
                    font=theme.get_font(13, "bold"),
                )
            else:
                row.configure(fg_color="transparent")
                indicator.configure(fg_color="transparent")
                btn.configure(
                    fg_color="transparent",
                    hover_color=theme.CARD_BG,
                    text_color=theme.TEXT_SECONDARY,
                    font=theme.get_font(13, "normal"),
                )

    def update_db_status(self, status: dict) -> None:
        if status.get("connected"):
            self.db_dot_lbl.configure(text="● SQLite Bağlı", text_color=theme.NEON_GREEN)
        else:
            self.db_dot_lbl.configure(text="● Bağlantı Hatası", text_color=theme.NEON_RED)
        cnt = status.get("total_transactions", 0)
        last_d = status.get("last_tx_date", "-")
        self.db_meta_lbl.configure(text=f"{cnt:,} işlem · {last_d} · {theme.APP_VERSION}".replace(",", "."))


class TreeviewEnhancer:
    def __init__(self, tree: ttk.Treeview, tooltip_col_index: int = -1):
        self.tree = tree
        self.tooltip_col_index = tooltip_col_index
        self._last_hover_iid = None
        self._tip_win: Optional[tk.Toplevel] = None
        self._tip_job = None
        tree.bind("<Motion>", self._on_motion, add="+")
        tree.bind("<Leave>", self._on_leave, add="+")

    def _hide_tip(self):
        if self._tip_job is not None:
            try:
                self.tree.after_cancel(self._tip_job)
            except Exception:
                pass
            self._tip_job = None
        if self._tip_win is not None:
            try:
                self._tip_win.destroy()
            except Exception:
                pass
            self._tip_win = None

    def _on_motion(self, event):
        iid = self.tree.identify_row(event.y)
        if iid != self._last_hover_iid:
            self._hide_tip()
            self._last_hover_iid = iid
            if iid and self.tooltip_col_index >= 0:
                vals = self.tree.item(iid, "values")
                if vals and len(vals) > self.tooltip_col_index:
                    text = str(vals[self.tooltip_col_index])
                    if len(text) > 42:
                        self._tip_job = self.tree.after(
                            420, lambda t=text, x=event.x_root, y=event.y_root: self._show_tip(t, x, y)
                        )

    def _show_tip(self, text: str, x_root: int, y_root: int):
        self._hide_tip()
        win = tk.Toplevel(self.tree)
        win.wm_overrideredirect(True)
        win.wm_geometry(f"+{x_root + 14}+{y_root + 16}")
        win.configure(bg=theme.BORDER_LIGHT)
        lbl = tk.Label(
            win, text=text, bg=theme.CARD_ELEVATED, fg=theme.TEXT_PRIMARY,
            font=(theme.FONT_FAMILY, 9), padx=10, pady=6, wraplength=420, justify="left",
        )
        lbl.pack(padx=1, pady=1)
        self._tip_win = win

    def _on_leave(self, _event=None):
        self._last_hover_iid = None
        self._hide_tip()


def _center_dialog(dialog, master, width: int, height: int) -> None:
    try:
        master.update_idletasks()
        mx = master.winfo_rootx()
        my = master.winfo_rooty()
        mw = master.winfo_width()
        mh = master.winfo_height()
        x = max(40, mx + (mw - width) // 2)
        y = max(40, my + (mh - height) // 2)
        dialog.geometry(f"{width}x{height}+{x}+{y}")
    except Exception:
        dialog.geometry(f"{width}x{height}")

    def bring_front():
        try:
            dialog.lift()
            dialog.focus_force()
        except Exception:
            pass

    dialog.after(50, bring_front)


class ImportStatementDialog(ctk.CTkToplevel):
    def __init__(self, master, banks: List[str], default_bank: str, on_import: Callable[[str, str], None]):
        super().__init__(master)
        self._owner = master
        self._on_import = on_import
        self.title("NOVA FINANCE — Ekstre Yükle")
        self.minsize(440, 270)
        self.configure(fg_color=theme.BG_MAIN)
        self.transient(master)
        _center_dialog(self, master, 470, 295)

        safe_banks = banks if banks else ["Akbank", "Ziraat Bankası", "Diğer"]
        initial = default_bank if default_bank in safe_banks else safe_banks[0]
        self.bank_var = tk.StringVar(value=initial)

        wrap = ctk.CTkFrame(
            self, fg_color=theme.CARD_BG, corner_radius=14,
            border_width=1, border_color=theme.BORDER,
        )
        wrap.pack(fill="both", expand=True, padx=18, pady=18)

        ctk.CTkLabel(
            wrap, text="Banka Ekstresi Yükle (CSV / XLSX)",
            font=theme.get_font(15, "bold"), text_color=theme.TEXT_PRIMARY, anchor="w",
        ).pack(fill="x", padx=18, pady=(18, 2))

        ctk.CTkLabel(
            wrap, text="Bankayı seçin ve hesap hareketleri dosyasını açın. Mükerrer kayıtlar atlanır.",
            font=theme.get_font(11), text_color=theme.TEXT_MUTED, anchor="w", wraplength=400, justify="left",
        ).pack(fill="x", padx=18, pady=(0, 14))

        ctk.CTkLabel(
            wrap, text="Banka", font=theme.get_font(12, "bold"),
            text_color=theme.TEXT_SECONDARY, anchor="w",
        ).pack(fill="x", padx=18, pady=(0, 4))

        self.bank_menu = style_option_menu(wrap, safe_banks, self.bank_var, width=380, height=38)
        self.bank_menu.pack(fill="x", padx=18, pady=(0, 18))

        btn_row = ctk.CTkFrame(wrap, fg_color="transparent")
        btn_row.pack(fill="x", padx=18, pady=(0, 16))
        make_secondary_button(btn_row, "Vazgeç", self.destroy, width=96, height=38).pack(side="right", padx=(8, 0))
        make_primary_button(
            btn_row, "+ Dosya Seç ve Aktar", self._choose_file,
            accent="turquoise", width=190, height=38,
        ).pack(side="right")

    def _choose_file(self):
        bank = self.bank_var.get()
        self.withdraw()
        try:
            self._owner.update_idletasks()
        except Exception:
            pass
        filepath = filedialog.askopenfilename(
            parent=self._owner,
            title=f"{bank} Hesap Hareketleri Seç",
            filetypes=[("Banka Ekstreleri", "*.csv *.xlsx *.xls"), ("Tüm Dosyalar", "*.*")],
        )
        try:
            self.destroy()
        except Exception:
            pass
        if filepath:
            self._on_import(filepath, bank)


def extract_rule_keyword(description: str) -> str:
    _, clean = core.normalize_merchant_name(description)
    words = [w for w in re.split(r"[\s\-/.,]+", clean) if len(w) >= 3 and not w.isdigit()]
    return " ".join(words[:2]) if words else clean[:20]


class EditTransactionDialog(ctk.CTkToplevel):
    def __init__(self, master, db: core.BudgetDatabase, cfg: dict, cdf, transaction_id: int, on_saved: Callable[[], None]):
        super().__init__(master)
        self.title("NOVA FINANCE — İşlem Düzenle")
        self.minsize(500, 520)
        self.configure(fg_color=theme.BG_MAIN)
        self.transient(master)
        _center_dialog(self, master, 540, 550)

        matches = cdf[cdf["id"] == transaction_id]
        if matches.empty:
            self.destroy()
            return
        row = matches.iloc[0]
        state = db.get_transaction_state(transaction_id)
        override = state["override"] or {}

        card = SectionCard(
            self,
            title="İşlem Kategori / Tür Düzenleme",
            subtitle=theme.truncate_text(str(row["aciklama"]), 68),
        )
        card.pack(fill="both", expand=True, padx=16, pady=16)

        categories = sorted(set([str(x) for x in cdf["kategori"].dropna().tolist()] + ["Yeni Kategori"]))
        cat_var = tk.StringVar(value=override.get("ozel_kategori") or str(row["kategori"]))
        new_cat_var = tk.StringVar(value="")

        ctk.CTkLabel(card.body, text="Kategori", font=theme.get_font(11, "bold"), text_color=theme.TEXT_SECONDARY).pack(anchor="w")
        style_option_menu(card.body, categories, cat_var, width=460).pack(fill="x", pady=(3, 6))
        LabeledEntry(card.body, "Yeni Kategori Adı (opsiyonel)", new_cat_var, width=460).pack(fill="x", pady=(0, 8))

        type_var = tk.StringVar(value=override.get("ozel_tur") or str(row["islem_turu"]))
        ctk.CTkLabel(card.body, text="İşlem Türü", font=theme.get_font(11, "bold"), text_color=theme.TEXT_SECONDARY).pack(anchor="w")
        style_option_menu(
            card.body,
            ["HARCAMA", "ARKADAS", "YATIRIM", "KREDI_KARTI", "KENDI_TRANSFER", "DIGER_GELIR"],
            type_var, width=460,
        ).pack(fill="x", pady=(3, 8))

        desc_var = tk.StringVar(value=override.get("ozel_aciklama") or str(row["aciklama"]))
        LabeledEntry(card.body, "Açıklama", desc_var, width=460).pack(fill="x", pady=(0, 10))

        excl_var = tk.BooleanVar(value=bool(override.get("haric_tut", False)))
        ctk.CTkCheckBox(
            card.body, text="Analizden Hariç Tut", variable=excl_var,
            fg_color=theme.NEON_ORANGE, font=theme.get_font(12),
        ).pack(anchor="w", pady=(0, 8))

        rule_var = tk.BooleanVar(value=False)
        rule_kw_var = tk.StringVar(value=extract_rule_keyword(str(row["aciklama"])))
        ctk.CTkCheckBox(
            card.body, text="Bu anahtar kelimeyi config.json kategorisine kural olarak ekle",
            variable=rule_var, fg_color=theme.NEON_TURQUOISE, font=theme.get_font(12),
        ).pack(anchor="w", pady=(0, 4))
        style_entry(card.body, textvariable=rule_kw_var, width=280).pack(anchor="w", pady=(0, 14))

        def save():
            chosen_cat = new_cat_var.get().strip() if cat_var.get() == "Yeni Kategori" else cat_var.get()
            if not chosen_cat:
                chosen_cat = str(row["kategori"])
            db.set_transaction_override(
                transaction_id,
                ozel_tur=type_var.get(),
                ozel_kategori=chosen_cat,
                ozel_aciklama=desc_var.get().strip(),
                haric_tut=excl_var.get(),
            )
            if rule_var.get() and rule_kw_var.get().strip():
                core.add_category_keyword_rule(cfg, chosen_cat, rule_kw_var.get().strip(), core.CONFIG_PATH)
            self.destroy()
            on_saved()

        btn_row = ctk.CTkFrame(card.body, fg_color="transparent")
        btn_row.pack(fill="x", pady=(4, 0))
        make_secondary_button(btn_row, "İptal", self.destroy, width=90).pack(side="right", padx=(8, 0))
        make_primary_button(btn_row, "Kaydet", save, accent="turquoise", width=140).pack(side="right")


class SplitTransactionDialog(ctk.CTkToplevel):
    def __init__(self, master, db: core.BudgetDatabase, cdf, transaction_id: int, on_saved: Callable[[], None]):
        super().__init__(master)
        all_df = db.load_all()
        matches = all_df[all_df["id"] == transaction_id]
        if matches.empty:
            self.destroy()
            return
        row = matches.iloc[0]
        original = float(row["tutar"])

        self.title("NOVA FINANCE — İşlemi Böl (Split)")
        self.minsize(620, 500)
        self.configure(fg_color=theme.BG_MAIN)
        self.transient(master)
        _center_dialog(self, master, 660, 540)

        card = SectionCard(
            self,
            title="İşlemi Parçalara Böl (Split)",
            subtitle=f"Orijinal Tutar: {theme.fmt_tl(original)}  ·  {theme.truncate_text(str(row['aciklama']), 50)}",
        )
        card.pack(fill="both", expand=True, padx=16, pady=16)

        parts_scroll = NovaScrollableFrame(card.body, fg_color=theme.BG_SURFACE, corner_radius=10, height=250)
        parts_scroll.pack(fill="both", expand=True, pady=(0, 10))

        rem_lbl = ctk.CTkLabel(card.body, text="", font=theme.get_font(12, "bold"), anchor="w")
        rem_lbl.pack(fill="x", pady=(0, 10))

        categories = sorted([str(x) for x in cdf["kategori"].dropna().unique()]) or ["Diğer"]
        parts = []

        def update_remaining(*_):
            total = 0.0
            for p in parts:
                try:
                    val = abs(core.parse_tr_number(p["amount"].get()))
                    if original < 0:
                        val = -val
                    total += val
                except Exception:
                    pass
            rem = round(original - total, 2)
            ok = abs(rem) <= 0.01
            rem_lbl.configure(
                text=f"Kalan Eşleştirilmemiş Tutar: {theme.fmt_tl(rem)}" + ("  ✓ Eşleşti" if ok else ""),
                text_color=theme.NEON_GREEN if ok else theme.NEON_ORANGE,
            )

        def add_part(default_amt: str = ""):
            frame = ctk.CTkFrame(parts_scroll, fg_color=theme.CARD_BG, corner_radius=8)
            frame.pack(fill="x", padx=6, pady=4)
            cat_var = tk.StringVar(value=categories[0])
            amt_var = tk.StringVar(value=default_amt)
            note_var = tk.StringVar(value="")

            style_option_menu(frame, categories, cat_var, width=170, height=32).pack(side="left", padx=6, pady=6)
            style_entry(frame, textvariable=amt_var, width=110, height=32).pack(side="left", padx=6)
            style_entry(frame, textvariable=note_var, width=200, height=32).pack(side="left", padx=6, fill="x", expand=True)
            amt_var.trace_add("write", update_remaining)

            part = {"frame": frame, "category": cat_var, "amount": amt_var, "note": note_var}

            def remove():
                frame.destroy()
                if part in parts:
                    parts.remove(part)
                update_remaining()

            make_danger_button(frame, "×", remove, width=32, height=30).pack(side="right", padx=6)
            parts.append(part)
            update_remaining()

        add_part()
        add_part()

        btn_row = ctk.CTkFrame(card.body, fg_color="transparent")
        btn_row.pack(fill="x")
        make_secondary_button(btn_row, "+ Parça Ekle", lambda: add_part(), width=120).pack(side="left")

        def save():
            splits = []
            for p in parts:
                try:
                    val = abs(core.parse_tr_number(p["amount"].get()))
                    if original < 0:
                        val = -val
                    splits.append({
                        "islem_turu": "HARCAMA" if original < 0 else "DIGER_GELIR",
                        "kategori": p["category"].get(),
                        "tutar": round(val, 2),
                        "aciklama": p["note"].get().strip() or str(row["aciklama"]),
                    })
                except Exception:
                    messagebox.showerror("Hatalı Giriş", "Bölüm tutarlarında geçersiz sayı var.", parent=self)
                    return
            try:
                db.replace_transaction_splits(transaction_id, splits)
            except Exception as exc:
                messagebox.showerror("Toplam Eşleşmiyor", str(exc), parent=self)
                return
            self.destroy()
            on_saved()

        make_secondary_button(btn_row, "İptal", self.destroy, width=90).pack(side="right", padx=(8, 0))
        make_primary_button(btn_row, "Bölmeleri Kaydet", save, accent="purple", width=165).pack(side="right")


# ---------------------------------------------------------------------------
# Silky-Smooth Scrollable Frame & Global Mouse-Wheel / Touchpad Controller
# ---------------------------------------------------------------------------
class NovaScrollableFrame(ctk.CTkScrollableFrame):
    """CTkScrollableFrame with CustomTkinter's sluggish wheel hook disabled.

    Scrolling is handled globally by SmoothScrollController so mouse wheel and
    Windows precision touchpads work smoothly everywhere — including over
    Matplotlib charts, tables, cards, and scrollbars.
    """

    def __init__(self, master, **kwargs):
        kwargs.setdefault("scrollbar_button_color", theme.BORDER_LIGHT)
        kwargs.setdefault("scrollbar_button_hover_color", theme.NEON_TURQUOISE)
        super().__init__(master, **kwargs)
        try:
            self._scrollbar.configure(width=12)
        except Exception:
            pass

    def _mouse_wheel_all(self, _event=None):
        return None


class SmoothScrollController:
    """Pixel-accurate global scroll controller for Windows mouse wheels & touchpads."""

    def __init__(
        self,
        root,
        get_fallback_frame: Optional[Callable[[], Optional[object]]] = None,
        pixels_per_notch: float = 115.0,
    ):
        self.root = root
        self.get_fallback_frame = get_fallback_frame
        self.pixels_per_notch = float(pixels_per_notch)
        self._registered_frames: List[object] = []
        self._canvas_lookup: Dict[object, object] = {}
        self._tree_accum: float = 0.0

        root.bind_all("<MouseWheel>", self._on_mousewheel, add="+")
        root.bind_all("<Button-4>", lambda e: self._dispatch_scroll(e, 120.0), add="+")
        root.bind_all("<Button-5>", lambda e: self._dispatch_scroll(e, -120.0), add="+")
        root.bind_all("<Prior>", lambda e: self._on_page_key(e, 1.0), add="+")
        root.bind_all("<Next>", lambda e: self._on_page_key(e, -1.0), add="+")

    def register(self, scrollable_frame) -> None:
        if scrollable_frame not in self._registered_frames:
            self._registered_frames.append(scrollable_frame)
        canvas = getattr(scrollable_frame, "_parent_canvas", None)
        parent = getattr(scrollable_frame, "_parent_frame", None)
        scrollbar = getattr(scrollable_frame, "_scrollbar", None)
        if canvas is not None:
            self._canvas_lookup[scrollable_frame] = canvas
            self._canvas_lookup[canvas] = canvas
            if parent is not None:
                self._canvas_lookup[parent] = canvas
            if scrollbar is not None:
                self._canvas_lookup[scrollbar] = canvas

    def _on_mousewheel(self, event):
        delta = getattr(event, "delta", 0)
        if not delta:
            return None
        return self._dispatch_scroll(event, float(delta))

    def _on_page_key(self, event, direction: float):
        # Don't hijack PageUp/PageDown while typing in an input box
        widget = getattr(event, "widget", None)
        if widget is not None and widget.winfo_class() in ("Entry", "Text", "TEntry"):
            return None
        fallback = self.get_fallback_frame() if self.get_fallback_frame else None
        if fallback is not None:
            canvas = getattr(fallback, "_parent_canvas", None)
            if canvas is not None:
                try:
                    view_h = max(240.0, float(canvas.winfo_height()))
                except Exception:
                    view_h = 480.0
                # Convert page jump to equivalent delta
                equiv_delta = direction * (view_h * 0.72 / self.pixels_per_notch) * 120.0
                if self._scroll_canvas(canvas, equiv_delta):
                    return "break"
        return None

    def _widget_under_cursor(self, event):
        try:
            w = self.root.winfo_containing(event.x_root, event.y_root)
            if w is not None:
                return w
        except Exception:
            pass
        return getattr(event, "widget", None)

    @staticmethod
    def _is_popup_widget(widget) -> bool:
        w = widget
        while w is not None:
            cls_name = type(w).__name__
            if cls_name in ("DropdownMenu", "Menu"):
                return True
            try:
                if w.winfo_class() in ("Menu", "ComboboxPopdown"):
                    return True
            except Exception:
                pass
            w = getattr(w, "master", None)
        return False

    def _dispatch_scroll(self, event, delta: float):
        target = self._widget_under_cursor(event)
        if target is None or self._is_popup_widget(target):
            return None

        # Walk up widget tree: Treeview (if scrollable in direction) -> ScrollableFrame
        w = target
        while w is not None:
            if isinstance(w, ttk.Treeview):
                if self._scroll_treeview(w, delta):
                    return "break"
            canvas = self._canvas_lookup.get(w)
            if canvas is None and hasattr(w, "_parent_canvas"):
                canvas = getattr(w, "_parent_canvas", None)
            if canvas is not None:
                if self._scroll_canvas(canvas, delta):
                    return "break"
            w = getattr(w, "master", None)

        # Fallback: scroll the currently active page's scrollable frame
        # (ensures scrolling ALWAYS works even over embedded Matplotlib canvases)
        try:
            top = target.winfo_toplevel()
        except Exception:
            top = self.root
        if top is self.root and self.get_fallback_frame is not None:
            fallback = self.get_fallback_frame()
            if fallback is not None:
                canvas = getattr(fallback, "_parent_canvas", None)
                if canvas is not None and self._scroll_canvas(canvas, delta):
                    return "break"
        return None

    def _scroll_treeview(self, tree: ttk.Treeview, delta: float) -> bool:
        try:
            first, last = tree.yview()
            if first <= 0.0001 and last >= 0.9999:
                return False
            if delta > 0 and first <= 0.0001:
                return False
            if delta < 0 and last >= 0.9999:
                return False
            # 3 rows per standard wheel notch; accumulate small touchpad deltas cleanly
            self._tree_accum += -(delta / 120.0) * 3.0
            steps = int(self._tree_accum)
            if steps != 0:
                self._tree_accum -= steps
                tree.yview_scroll(steps, "units")
            return True
        except Exception:
            return False

    def _scroll_canvas(self, canvas, delta: float) -> bool:
        try:
            if not canvas.winfo_exists() or not canvas.winfo_ismapped():
                return False
            content_h = 0.0
            sr = canvas.cget("scrollregion")
            if sr:
                parts = [float(p) for p in str(sr).split()]
                if len(parts) == 4:
                    content_h = parts[3] - parts[1]
            if content_h <= 0.0:
                bbox = canvas.bbox("all")
                if not bbox:
                    return False
                content_h = float(bbox[3] - bbox[1])
            view_h = float(canvas.winfo_height())
            if content_h <= view_h + 2.0:
                return False
            first, _last = canvas.yview()
            px_move = -(float(delta) / 120.0) * self.pixels_per_notch
            frac_delta = px_move / content_h
            max_top = max(0.0, 1.0 - (view_h / content_h))
            new_top = max(0.0, min(max_top, float(first) + frac_delta))
            if abs(new_top - float(first)) < 1e-6:
                return False
            canvas.yview_moveto(new_top)
            return True
        except Exception:
            return False
