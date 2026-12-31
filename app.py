"""NOVA FINANCE — Minimalist Dark Neon Windows Personal Finance Application.

Architecture:
- Clean 6-item minimalist navigation (Genel Bakış, İşlemler, Akıllı Analiz, Planlama, Portföy, Ayarlar).
- Nakit Akışı (Sabit & Dinamik Günlük Limitler + Gelir & Gider Trendi + Gün Detayı) lives directly on Genel Bakış.
- Bulletproof statement import (fixed non-blocking modal in top header + direct inline importer in Portföy -> Banka & Kartlar).
- Preserves 100% of core.py calculations and SQLite v3 database schema.
"""

from datetime import date
import math
import webbrowser
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Dict, List, Optional

import customtkinter as ctk
import matplotlib
try:
    matplotlib.use("TkAgg")
except Exception:
    pass
import pandas as pd

import charts
import core
import theme
import ui_components as ui

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")
ctk.set_widget_scaling(1.0)
ctk.set_window_scaling(1.0)

SPEND_SORT_OPTIONS = [
    "Tarih (Yeni → Eski)",
    "Tarih (Eski → Yeni)",
    "Tutar (Yüksek → Az)",
    "Tutar (Az → Yüksek)",
    "Kategori (A → Z)",
]

TX_TYPE_OPTIONS = [
    "Tüm Türler",
    "HARCAMA",
    "ANA_GELIR",
    "DIGER_GELIR",
    "YATIRIM",
    "KREDI_KARTI",
    "ARKADAS",
    "KENDI_TRANSFER",
]

TX_TYPE_DISPLAY = {
    "HARCAMA": "Harcama",
    "ANA_GELIR": "Ana Gelir",
    "DIGER_GELIR": "Diğer Gelir",
    "YATIRIM": "Yatırım",
    "KREDI_KARTI": "Kredi Kartı",
    "ARKADAS": "Arkadaş",
    "KENDI_TRANSFER": "Kendi Transfer",
}

KK_MODE_OPTIONS = [
    ("KK: Hariç", "haric"),
    ("KK: Haftaya Yay", "hafta"),
    ("KK: Döneme Yay", "donem"),
    ("KK: Ödendiği Gün", "gun"),
]
KK_LABEL_TO_KEY = {lbl: key for lbl, key in KK_MODE_OPTIONS}
KK_KEY_TO_LABEL = {key: lbl for lbl, key in KK_MODE_OPTIONS}

PERIOD_MODE_OPTIONS = [
    ("Pencereli Gelir Birleştirme", "pencereli_gelir"),
    ("Sabit Takvim (Her Ayın Hedef Günü)", "sabit_takvim"),
]
PERIOD_LABEL_TO_KEY = {lbl: key for lbl, key in PERIOD_MODE_OPTIONS}
PERIOD_KEY_TO_LABEL = {key: lbl for lbl, key in PERIOD_MODE_OPTIONS}

GOAL_SOURCE_OPTIONS = [
    ("Tüm Dönemler Net Yatırım", "tum_yatirimlar"),
    ("Bu Dönem Net Yatırım", "donem_yatirim"),
    ("Güncel Banka Bakiyesi", "guncel_bakiye"),
    ("Güncel Bakiye + Dönem Net Yatırım", "donem_artan_ve_yatirim"),
]
GOAL_LABEL_TO_KEY = {lbl: key for lbl, key in GOAL_SOURCE_OPTIONS}
GOAL_KEY_TO_LABEL = {key: lbl for lbl, key in GOAL_SOURCE_OPTIONS}

GITHUB_URL = "https://github.com/Selampakk"

PAGE_TITLES = {
    "overview": "Genel Bakış",
    "transactions": "İşlemler",
    "smart": "Akıllı Analiz",
    "planning": "Planlama",
    "portfolio": "Portföy",
    "settings": "Ayarlar",
    "developer": "Geliştirici",
}


def fmt_tl(val: float) -> str:
    return theme.fmt_tl(val)


class NovaFinanceApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("NOVA FINANCE")
        self.geometry("1420x880")
        self.minsize(1120, 700)
        self.configure(fg_color=theme.BG_MAIN)

        self.cfg = core.load_config()
        self.db = core.BudgetDatabase()

        self.current_page = "overview"
        self.ov_cashflow_view = tk.StringVar(value="Günlük Limitler")
        self.tx_subview_var = tk.StringVar(value="Tüm İşlemler")
        self.plan_subview_var = tk.StringVar(value="Abonelikler")
        self.port_subview_var = tk.StringVar(value="Yatırım Portföyü")

        self.current_bank_filter = tk.StringVar(value="Tüm Bankalar")
        self.upload_bank_var = tk.StringVar(value=self.cfg["bankalar"][0])
        self.period_var = tk.StringVar(value="Veri yok")
        self.kk_mode_var = tk.StringVar(value=KK_MODE_OPTIONS[0][0])
        self.include_borsa_var = tk.BooleanVar(value=False)
        self.show_net_flow_var = tk.BooleanVar(value=True)

        self.search_var = tk.StringVar(value="")
        self.selected_category_var = tk.StringVar(value="Tüm Kategoriler")
        self.spend_sort_var = tk.StringVar(value=SPEND_SORT_OPTIONS[0])
        self.tx_search_var = tk.StringVar(value="")
        self.tx_category_var = tk.StringVar(value="Tüm Kategoriler")
        self.tx_type_var = tk.StringVar(value="Tüm Türler")
        self.tx_sort_var = tk.StringVar(value=SPEND_SORT_OPTIONS[0])
        self.tx_scope_var = tk.StringVar(value="Seçili Dönem")
        self.tx_page = 0
        self.tx_page_size = 50
        self.tx_total_pages = 1

        self.sim_amount_var = tk.StringVar(value="")
        self.merchant_mode_var = tk.StringVar(value="Toplam Tutar")
        self.inv_dist_mode_var = tk.StringVar(value="Bankaya Göre")

        self.editing_sub_id: Optional[int] = None
        self.sub_name_var = tk.StringVar(value="")
        self.sub_amount_var = tk.StringVar(value="")
        self.sub_day_var = tk.StringVar(value="")
        self.sub_note_var = tk.StringVar(value="")
        self.sub_match_var = tk.StringVar(value="")

        self.editing_installment_id: Optional[int] = None
        self.installment_name_var = tk.StringVar(value="")
        self.installment_total_var = tk.StringVar(value="")
        self.installment_monthly_var = tk.StringVar(value="")
        self.installment_count_var = tk.StringVar(value="")
        self.installment_start_var = tk.StringVar(value="")
        self.installment_day_var = tk.StringVar(value="")
        self.installment_note_var = tk.StringVar(value="")

        g_cfg = self.cfg.get("hedef_kumbara", core.DEFAULT_CONFIG["hedef_kumbara"])
        self.goal_name_var = tk.StringVar(value=str(g_cfg.get("ad", "Acil Durum / Hedef Fonu")))
        self.goal_target_var = tk.StringVar(value=f"{float(g_cfg.get('hedef_tutar', 25000)):.0f}")
        self.goal_start_var = tk.StringVar(value=f"{float(g_cfg.get('baslangic_birikim', 0)):.0f}")
        self.goal_source_var = tk.StringVar(
            value=GOAL_KEY_TO_LABEL.get(g_cfg.get("kaynak", "tum_yatirimlar"), GOAL_SOURCE_OPTIONS[0][0])
        )

        self.cdf = pd.DataFrame()
        self.periods: List[dict] = []
        self.selected_period_idx = 0
        self.analysis: Optional[dict] = None
        self.prev_comparison: Optional[dict] = None
        self.smart_forecast: Optional[dict] = None
        self.subscription_warnings: List[dict] = []
        self.transaction_iid_map: Dict[str, int] = {}
        self.pages: Dict[str, ctk.CTkFrame] = {}
        self._resize_after_id = None
        self._is_compact_kpi = False

        theme.configure_treeview_style()
        self._build_shell()
        self._build_all_pages()
        self._init_smooth_scrolling()
        self._show_page("overview")

        self.bind("<Configure>", self._on_window_configure)
        self.refresh_all()

        if self.db.last_auto_cleaned > 0:
            self.after(
                350,
                lambda n=self.db.last_auto_cleaned: messagebox.showinfo(
                    "Mükerrer Kayıtlar Temizlendi",
                    f"Veritabanında daha önceden oluşmuş {n} adet mükerrer (2x) işlem otomatik olarak temizlendi.",
                ),
            )

    def _build_shell(self):
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.sidebar = ui.NovaSidebar(self, on_select=self._show_page)
        self.sidebar.grid(row=0, column=0, sticky="nsew")

        self.content_shell = ctk.CTkFrame(self, fg_color=theme.BG_MAIN, corner_radius=0)
        self.content_shell.grid(row=0, column=1, sticky="nsew")
        self.content_shell.grid_columnconfigure(0, weight=1)
        self.content_shell.grid_rowconfigure(1, weight=1)

        header = ctk.CTkFrame(self.content_shell, fg_color=theme.BG_SURFACE, corner_radius=0, height=64)
        header.grid(row=0, column=0, sticky="ew")
        header.grid_columnconfigure(0, weight=1)

        self.header_title_lbl = ctk.CTkLabel(
            header, text="Genel Bakış",
            font=theme.get_font(22, "bold"), text_color=theme.TEXT_PRIMARY, anchor="w",
        )
        self.header_title_lbl.grid(row=0, column=0, sticky="w", padx=24, pady=14)

        controls = ctk.CTkFrame(header, fg_color="transparent")
        controls.grid(row=0, column=1, sticky="e", padx=20, pady=12)

        self.bank_filter_menu = ui.style_option_menu(
            controls, ["Tüm Bankalar"], self.current_bank_filter,
            command=lambda _: self.refresh_all(), width=142, height=34,
        )
        self.bank_filter_menu.pack(side="left", padx=(0, 8))

        self.period_menu = ui.style_option_menu(
            controls, ["Veri yok"], self.period_var,
            command=self.on_period_changed, width=225, height=34,
        )
        self.period_menu.pack(side="left", padx=(0, 8))

        ui.make_secondary_button(controls, "↻", self.refresh_all, width=36, height=34).pack(side="left", padx=(0, 8))

        ui.make_primary_button(
            controls, "+ Ekstre Yükle", self.open_import_dialog,
            accent="turquoise", width=128, height=34,
        ).pack(side="left")

        ctk.CTkFrame(header, height=1, fg_color=theme.BORDER, corner_radius=0).grid(
            row=1, column=0, columnspan=2, sticky="ew"
        )

        self.page_host = ctk.CTkFrame(self.content_shell, fg_color=theme.BG_MAIN, corner_radius=0)
        self.page_host.grid(row=1, column=0, sticky="nsew")
        self.page_host.grid_columnconfigure(0, weight=1)
        self.page_host.grid_rowconfigure(0, weight=1)

    def _build_all_pages(self):
        self._build_overview_page()
        self._build_transactions_page()
        self._build_smart_page()
        self._build_planning_page()
        self._build_portfolio_page()
        self._build_settings_page()
        self._build_developer_page()

    def _init_smooth_scrolling(self):
        self.scroller = ui.SmoothScrollController(
            self, get_fallback_frame=self._get_active_scrollable, pixels_per_notch=120.0
        )
        for sf in (
            self.pages["overview"],
            self.sv_spending,
            self.pages["smart"],
            self.sv_commitments,
            self.sv_goals,
            self.sv_invest,
            self.sv_accounts,
            self.pages["settings"],
            self.pages["developer"],
        ):
            self.scroller.register(sf)

    def _get_active_scrollable(self):
        if self.current_page == "overview":
            return self.pages.get("overview")
        if self.current_page == "transactions":
            return self.sv_spending if self.tx_subview_var.get() == "Harcamalar" else None
        if self.current_page == "smart":
            return self.pages.get("smart")
        if self.current_page == "planning":
            return self.sv_goals if self.plan_subview_var.get() == "Hedefler" else self.sv_commitments
        if self.current_page == "portfolio":
            return self.sv_invest if self.port_subview_var.get() == "Yatırım Portföyü" else self.sv_accounts
        if self.current_page == "settings":
            return self.pages.get("settings")
        if self.current_page == "developer":
            return self.pages.get("developer")
        return None

    def _show_page(self, key: str):
        self.current_page = key
        self.header_title_lbl.configure(text=PAGE_TITLES.get(key, "NOVA FINANCE"))
        for k, frame in self.pages.items():
            if k == key:
                frame.grid(row=0, column=0, sticky="nsew")
            else:
                frame.grid_remove()
        self.after(60, self._render_visible_page_charts)

    def _render_visible_page_charts(self):
        if self.current_page == "overview":
            if self.ov_cashflow_view.get() == "Günlük Limitler":
                self.ov_dual_chart.render()
            else:
                self.ov_trend_chart.render()
            self.ov_cat_chart.render()
        elif self.current_page == "transactions" and self.tx_subview_var.get() == "Harcamalar":
            self.sp_cat_chart.render()
            self.sp_weekday_chart.render()
        elif self.current_page == "smart":
            self.smart_forecast_chart.render()
        elif self.current_page == "planning" and self.plan_subview_var.get() == "Hedefler":
            self.goal_runway_chart.render()
        elif self.current_page == "portfolio" and self.port_subview_var.get() == "Yatırım Portföyü":
            self.inv_dist_chart.render()
            self.inv_time_chart.render()

    def _on_window_configure(self, event):
        if event.widget is not self:
            return
        if self._resize_after_id is not None:
            try:
                self.after_cancel(self._resize_after_id)
            except Exception:
                pass

        def reflow():
            self._resize_after_id = None
            compact = self.winfo_width() < 1300
            if compact != self._is_compact_kpi:
                self._is_compact_kpi = compact
                self._layout_kpi_grid(self.ov_kpi_grid, self.ov_kpi_order, self.ov_kpi_cards, compact)
                self._layout_kpi_grid(self.smart_kpi_grid, self.smart_kpi_order, self.smart_kpi_cards, compact)

        self._resize_after_id = self.after(180, reflow)

    @staticmethod
    def _layout_kpi_grid(grid_frame, keys: List[str], cards: Dict[str, ui.KPICard], compact: bool):
        for i in range(5):
            grid_frame.grid_columnconfigure(i, weight=0)
        cols = 3 if compact else 5
        for i in range(cols):
            grid_frame.grid_columnconfigure(i, weight=1, uniform="kpi")
        for idx, key in enumerate(keys):
            cards[key].grid(row=idx // cols, column=idx % cols, sticky="nsew", padx=5, pady=5)

    # =========================================================================
    # PAGE 1: GENEL BAKIŞ (MINIMALIST HOME + NAKİT AKIŞI DIRECTLY HERE!)
    # =========================================================================
    def _build_overview_page(self):
        page = ui.NovaScrollableFrame(
            self.page_host, fg_color=theme.BG_MAIN, corner_radius=0,
            scrollbar_button_color=theme.CARD_ELEVATED,
            scrollbar_button_hover_color=theme.BORDER_LIGHT,
        )
        self.pages["overview"] = page
        page.grid_columnconfigure(0, weight=1)

        self.ov_kpi_grid = ctk.CTkFrame(page, fg_color="transparent")
        self.ov_kpi_grid.grid(row=0, column=0, sticky="ew", padx=17, pady=(14, 4))
        self.ov_kpi_order = ["balance", "income", "expense", "limit", "investment"]
        self.ov_kpi_cards: Dict[str, ui.KPICard] = {}
        for key, title, color in [
            ("balance", "Güncel Bakiye", theme.NEON_BLUE),
            ("income", "Aylık Gelir", theme.NEON_GREEN),
            ("expense", "Net Harcama", theme.NEON_PINK),
            ("limit", "Günlük Limit", theme.NEON_TURQUOISE),
            ("investment", "Net Yatırım", theme.NEON_PURPLE),
        ]:
            self.ov_kpi_cards[key] = ui.KPICard(self.ov_kpi_grid, title=title, accent_color=color)
        self._layout_kpi_grid(self.ov_kpi_grid, self.ov_kpi_order, self.ov_kpi_cards, False)

        limit_strip = ctk.CTkFrame(
            page, fg_color=theme.CARD_BG, corner_radius=theme.CARD_RADIUS,
            border_width=1, border_color=theme.BORDER,
        )
        limit_strip.grid(row=1, column=0, sticky="ew", padx=22, pady=6)
        limit_strip.grid_columnconfigure(1, weight=1)

        self.ov_daily_title = ctk.CTkLabel(
            limit_strip, text="Bugün: 0,00 TL / 0,00 TL (%0)",
            font=theme.get_font(12, "bold"), text_color=theme.TEXT_PRIMARY,
        )
        self.ov_daily_title.grid(row=0, column=0, padx=(16, 14), pady=11, sticky="w")

        self.ov_daily_progress = ctk.CTkProgressBar(
            limit_strip, height=8, corner_radius=4,
            fg_color=theme.CARD_ELEVATED, progress_color=theme.NEON_TURQUOISE,
        )
        self.ov_daily_progress.grid(row=0, column=1, padx=4, pady=11, sticky="ew")
        self.ov_daily_progress.set(0)

        self.ov_runway_lbl = ctk.CTkLabel(
            limit_strip, text="Dönem sonu bekleniyor",
            font=theme.get_font(12, "bold"), text_color=theme.TEXT_SECONDARY,
        )
        self.ov_runway_lbl.grid(row=0, column=2, padx=(14, 16), pady=11, sticky="e")

        cf_card = ui.SectionCard(page, title="Nakit Akışı")
        cf_card.grid(row=2, column=0, sticky="ew", padx=22, pady=8)

        ctk.CTkSegmentedButton(
            cf_card.header_right,
            values=["Günlük Limitler", "Gelir & Gider"],
            variable=self.ov_cashflow_view,
            command=lambda _: self._switch_overview_cashflow_view(),
            fg_color=theme.BG_SURFACE,
            selected_color=theme.NEON_BLUE,
            selected_hover_color=theme.HOVER_BLUE,
            unselected_color=theme.BG_SURFACE,
            height=30,
            font=theme.get_font(11, "bold"),
        ).pack(side="left", padx=(0, 10))

        ui.style_option_menu(
            cf_card.header_right,
            [lbl for lbl, _ in KK_MODE_OPTIONS],
            self.kk_mode_var,
            command=lambda _: self.refresh_analysis_only(),
            width=142, height=30,
        ).pack(side="left", padx=(0, 10))

        ctk.CTkSwitch(
            cf_card.header_right, text="Borsa Dahil",
            variable=self.include_borsa_var, command=self.refresh_analysis_only,
            progress_color=theme.NEON_PURPLE, font=theme.get_font(11), width=95,
        ).pack(side="left")

        self.ov_daily_wrap = ctk.CTkFrame(cf_card.body, fg_color="transparent")
        self.ov_daily_wrap.pack(fill="both", expand=True)

        self.ov_dual_chart = charts.ChartHost(
            self.ov_daily_wrap, min_height=385, fg_color=theme.CARD_BG, border_width=0
        )
        self.ov_dual_chart.pack(fill="both", expand=True)

        ctk.CTkFrame(self.ov_daily_wrap, height=1, fg_color=theme.BORDER).pack(fill="x", pady=(6, 10))

        day_head = ctk.CTkFrame(self.ov_daily_wrap, fg_color="transparent")
        day_head.pack(fill="x", pady=(0, 6))
        self.day_detail_title = ctk.CTkLabel(
            day_head, text="Gün Detayı — Bir günün çubuğuna tıklayın",
            font=theme.get_font(12, "bold"), text_color=theme.TEXT_SECONDARY,
        )
        self.day_detail_title.pack(side="left")
        ctk.CTkLabel(
            day_head, text="Sağ tık: Düzenle / Böl",
            font=theme.get_font(10), text_color=theme.TEXT_MUTED,
        ).pack(side="right")

        day_tree_wrap = ctk.CTkFrame(self.ov_daily_wrap, fg_color="transparent", height=148)
        day_tree_wrap.pack(fill="x")
        day_tree_wrap.grid_columnconfigure(0, weight=1)
        day_tree_wrap.grid_rowconfigure(0, weight=1)
        day_tree_wrap.grid_propagate(False)

        dcols = ("saat", "banka", "tur", "kategori", "tutar", "aciklama")
        self.day_tree = ttk.Treeview(day_tree_wrap, columns=dcols, show="headings", style="Nova.Treeview")
        for c, h, w in [
            ("saat", "Saat", 68),
            ("banka", "Banka", 120),
            ("tur", "Tür", 110),
            ("kategori", "Kategori", 145),
            ("tutar", "Tutar", 115),
            ("aciklama", "Açıklama", 420),
        ]:
            self.day_tree.heading(c, text=h)
            self.day_tree.column(c, width=w, anchor="e" if c == "tutar" else "w")
        dsb = ttk.Scrollbar(day_tree_wrap, orient="vertical", command=self.day_tree.yview)
        self.day_tree.configure(yscrollcommand=dsb.set)
        self.day_tree.grid(row=0, column=0, sticky="nsew")
        dsb.grid(row=0, column=1, sticky="ns")
        theme.apply_treeview_tags(self.day_tree)
        ui.TreeviewEnhancer(self.day_tree, tooltip_col_index=5)
        self.day_tree.bind("<Button-3>", lambda e: self._open_transaction_context(e, self.day_tree))

        self.ov_trend_wrap = ctk.CTkFrame(cf_card.body, fg_color="transparent")
        self.ov_trend_chart = charts.ChartHost(
            self.ov_trend_wrap, min_height=340, fg_color=theme.CARD_BG, border_width=0
        )
        self.ov_trend_chart.pack(fill="both", expand=True)

        lower = ctk.CTkFrame(page, fg_color="transparent")
        lower.grid(row=3, column=0, sticky="ew", padx=22, pady=(6, 22))
        lower.grid_columnconfigure(0, weight=3)
        lower.grid_columnconfigure(1, weight=2)

        cat_card = ui.SectionCard(lower, title="Kategori Özeti")
        cat_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.ov_cat_chart = charts.ChartHost(
            cat_card.body, min_height=290, fg_color=theme.CARD_BG, border_width=0
        )
        self.ov_cat_chart.pack(fill="both", expand=True)

        right_col = ctk.CTkFrame(lower, fg_color="transparent")
        right_col.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        right_col.grid_columnconfigure(0, weight=1)

        sim_card = ui.SectionCard(right_col, title="Bunu Alsam Ne Olur?")
        sim_card.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        sim_row = ctk.CTkFrame(sim_card.body, fg_color="transparent")
        sim_row.pack(fill="x", pady=(0, 6))
        self.ov_sim_entry = ui.PlaceholderEntry(
            sim_row, placeholder="Örn: 2000",
            on_change=lambda v: (self.sim_amount_var.set(v), self._update_simulator()),
            width=160, height=34,
        )
        self.ov_sim_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        ui.make_secondary_button(sim_row, "×", self.on_clear_simulator, width=34, height=34).pack(side="right")

        self.sim_result_lbl = ctk.CTkLabel(
            sim_card.body, text="Tutar yazın (örn. 2000) → yeni günlük limit hesaplansın.",
            font=theme.get_font(11), text_color=theme.TEXT_MUTED,
            justify="left", anchor="w", wraplength=340,
        )
        self.sim_result_lbl.pack(fill="x")

        recent_card = ui.SectionCard(right_col, title="Son İşlemler")
        recent_card.grid(row=1, column=0, sticky="nsew")
        ui.make_secondary_button(
            recent_card.header_right, "Tümü →",
            lambda: self.sidebar.select("transactions"), width=70, height=26,
        ).pack()
        self.ov_recent_list = ctk.CTkFrame(recent_card.body, fg_color="transparent", width=0, height=0)
        self.ov_recent_list.pack(fill="both", expand=True)

    def _switch_overview_cashflow_view(self):
        if self.ov_cashflow_view.get() == "Günlük Limitler":
            self.ov_trend_wrap.pack_forget()
            self.ov_daily_wrap.pack(fill="both", expand=True)
            self.after(40, self.ov_dual_chart.render)
        else:
            self.ov_daily_wrap.pack_forget()
            self.ov_trend_wrap.pack(fill="both", expand=True)
            self.after(40, self.ov_trend_chart.render)

    # =========================================================================
    # PAGE 2: İŞLEMLER
    # =========================================================================
    def _build_transactions_page(self):
        page = ctk.CTkFrame(self.page_host, fg_color=theme.BG_MAIN, corner_radius=0)
        self.pages["transactions"] = page
        page.grid_columnconfigure(0, weight=1)
        page.grid_rowconfigure(1, weight=1)

        subbar = ctk.CTkFrame(page, fg_color="transparent")
        subbar.grid(row=0, column=0, sticky="ew", padx=22, pady=(14, 8))
        ctk.CTkSegmentedButton(
            subbar,
            values=["Tüm İşlemler", "Harcamalar", "Arkadaşlar"],
            variable=self.tx_subview_var,
            command=lambda _: self._switch_tx_subview(),
            fg_color=theme.CARD_BG,
            selected_color=theme.NEON_BLUE,
            selected_hover_color=theme.HOVER_BLUE,
            unselected_color=theme.CARD_BG,
            height=34,
            font=theme.get_font(12, "bold"),
        ).pack(side="left")

        host = ctk.CTkFrame(page, fg_color="transparent")
        host.grid(row=1, column=0, sticky="nsew")
        host.grid_columnconfigure(0, weight=1)
        host.grid_rowconfigure(0, weight=1)

        self.sv_ledger = ctk.CTkFrame(host, fg_color="transparent")
        self.sv_ledger.grid_columnconfigure(0, weight=1)
        self.sv_ledger.grid_rowconfigure(1, weight=1)

        tb = ctk.CTkFrame(self.sv_ledger, fg_color=theme.CARD_BG, corner_radius=12, border_width=1, border_color=theme.BORDER)
        tb.grid(row=0, column=0, sticky="ew", padx=22, pady=(0, 8))

        r1 = ctk.CTkFrame(tb, fg_color="transparent")
        r1.pack(fill="x", padx=12, pady=(10, 6))
        ctk.CTkSegmentedButton(
            r1, values=["Seçili Dönem", "Tüm Kayıtlar"],
            variable=self.tx_scope_var, command=lambda _: self._reset_tx_page_and_populate(),
            fg_color=theme.BG_SURFACE, selected_color=theme.NEON_BLUE, unselected_color=theme.BG_SURFACE,
            height=32, font=theme.get_font(11, "bold"),
        ).pack(side="left", padx=(0, 8))

        self.tx_search_entry = ui.PlaceholderEntry(
            r1, placeholder="Ara: Market, Şamdan, Akbank...",
            on_change=lambda v: (self.tx_search_var.set(v), self._reset_tx_page_and_populate()),
            width=200, height=32,
        )
        self.tx_search_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self.tx_cat_menu = ui.style_option_menu(
            r1, ["Tüm Kategoriler"], self.tx_category_var,
            command=lambda _: self._reset_tx_page_and_populate(), width=155, height=32,
        )
        self.tx_cat_menu.pack(side="left", padx=(0, 8))

        self.tx_type_menu = ui.style_option_menu(
            r1, TX_TYPE_OPTIONS, self.tx_type_var,
            command=lambda _: self._reset_tx_page_and_populate(), width=135, height=32,
        )
        self.tx_type_menu.pack(side="left", padx=(0, 8))

        ui.style_option_menu(
            r1, SPEND_SORT_OPTIONS, self.tx_sort_var,
            command=lambda _: self._reset_tx_page_and_populate(), width=160, height=32,
        ).pack(side="left", padx=(0, 8))

        ui.make_secondary_button(r1, "Sıfırla", self.on_reset_tx_filters, width=68, height=32).pack(side="left")

        r2 = ctk.CTkFrame(tb, fg_color="transparent")
        r2.pack(fill="x", padx=12, pady=(0, 9))
        self.tx_summary_lbl = ctk.CTkLabel(r2, text="0 işlem", font=theme.get_font(12, "bold"), text_color=theme.NEON_TURQUOISE)
        self.tx_summary_lbl.pack(side="left")
        ctk.CTkLabel(r2, text="Sağ tıkla: Kategori değiştir · Kendi transfer · İşlemi böl · Geri al", font=theme.get_font(11), text_color=theme.TEXT_MUTED).pack(side="right")

        tcard = ctk.CTkFrame(self.sv_ledger, fg_color=theme.CARD_BG, corner_radius=14, border_width=1, border_color=theme.BORDER)
        tcard.grid(row=1, column=0, sticky="nsew", padx=22, pady=(0, 8))
        tcard.grid_columnconfigure(0, weight=1)
        tcard.grid_rowconfigure(0, weight=1)

        cols = ("tarih", "aciklama", "kategori", "tur", "tutar", "banka")
        self.tx_tree = ttk.Treeview(tcard, columns=cols, show="headings", style="Nova.Treeview")
        for c, h, w in [
            ("tarih", "Tarih", 128), ("aciklama", "Açıklama", 380), ("kategori", "Kategori", 150),
            ("tur", "Tür", 115), ("tutar", "Tutar", 125), ("banka", "Banka", 125),
        ]:
            self.tx_tree.heading(c, text=h, command=lambda col=c: self.on_tx_column_click(col))
            self.tx_tree.column(c, width=w, anchor="e" if c == "tutar" else "w")
        sb = ttk.Scrollbar(tcard, orient="vertical", command=self.tx_tree.yview)
        self.tx_tree.configure(yscrollcommand=sb.set)
        self.tx_tree.grid(row=0, column=0, sticky="nsew", padx=(10, 0), pady=10)
        sb.grid(row=0, column=1, sticky="ns", padx=(0, 6), pady=10)
        theme.apply_treeview_tags(self.tx_tree)
        ui.TreeviewEnhancer(self.tx_tree, tooltip_col_index=1)
        self.tx_tree.bind("<Button-3>", lambda e: self._open_transaction_context(e, self.tx_tree))

        pager = ctk.CTkFrame(self.sv_ledger, fg_color="transparent")
        pager.grid(row=2, column=0, sticky="ew", padx=22, pady=(0, 14))
        self.tx_prev_btn = ui.make_secondary_button(pager, "← Önceki", self._tx_prev_page, width=96, height=30)
        self.tx_prev_btn.pack(side="left")
        self.tx_page_lbl = ctk.CTkLabel(pager, text="Sayfa 1 / 1", font=theme.get_font(12), text_color=theme.TEXT_SECONDARY)
        self.tx_page_lbl.pack(side="left", padx=12)
        self.tx_next_btn = ui.make_secondary_button(pager, "Sonraki →", self._tx_next_page, width=96, height=30)
        self.tx_next_btn.pack(side="left")

        self.sv_spending = ui.NovaScrollableFrame(
            host, fg_color="transparent",
            scrollbar_button_color=theme.CARD_ELEVATED, scrollbar_button_hover_color=theme.BORDER_LIGHT,
        )
        self.sv_spending.grid_columnconfigure(0, weight=1)

        sp_top = ctk.CTkFrame(self.sv_spending, fg_color="transparent")
        sp_top.grid(row=0, column=0, sticky="ew", padx=22, pady=(0, 10))
        sp_top.grid_columnconfigure(0, weight=1)
        sp_top.grid_columnconfigure(1, weight=1)

        self.sp_cat_chart = charts.ChartHost(sp_top, min_height=340)
        self.sp_cat_chart.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        self.sp_weekday_chart = charts.ChartHost(sp_top, min_height=340)
        self.sp_weekday_chart.grid(row=0, column=1, sticky="nsew", padx=(7, 0))

        sp_bot = ctk.CTkFrame(self.sv_spending, fg_color="transparent")
        sp_bot.grid(row=1, column=0, sticky="ew", padx=22, pady=(0, 20))
        sp_bot.grid_columnconfigure(0, weight=3)
        sp_bot.grid_columnconfigure(1, weight=2)

        spend_card = ui.SectionCard(sp_bot, title="Kategori Harcamaları")
        spend_card.grid(row=0, column=0, sticky="nsew", padx=(0, 7))

        frow = ctk.CTkFrame(spend_card.body, fg_color="transparent")
        frow.pack(fill="x", pady=(0, 8))
        self.spend_search_entry = ui.PlaceholderEntry(
            frow, placeholder="Ara: Market, kahve...",
            on_change=lambda v: (self.search_var.set(v), self._populate_spend_table()),
            width=150, height=32,
        )
        self.spend_search_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))

        self.spend_cat_menu = ui.style_option_menu(
            frow, ["Tüm Kategoriler"], self.selected_category_var,
            command=self.on_category_selected, width=150, height=32,
        )
        self.spend_cat_menu.pack(side="left", padx=(0, 6))

        self.spend_sort_menu = ui.style_option_menu(
            frow, SPEND_SORT_OPTIONS, self.spend_sort_var,
            command=lambda _: self._populate_spend_table(), width=155, height=32,
        )
        self.spend_sort_menu.pack(side="left")

        info_strip = ctk.CTkFrame(spend_card.body, fg_color="transparent")
        info_strip.pack(fill="x", pady=(0, 6))
        self.spend_summary_lbl = ctk.CTkLabel(info_strip, text="0 işlem", font=theme.get_font(12, "bold"), text_color=theme.NEON_TURQUOISE)
        self.spend_summary_lbl.pack(side="left")
        self.spend_reset_btn = ui.make_secondary_button(info_strip, "× Temizle", self.on_reset_spend_filters, width=82, height=24)

        st_wrap = ctk.CTkFrame(spend_card.body, fg_color="transparent", height=290)
        st_wrap.pack(fill="both", expand=True)
        st_wrap.grid_columnconfigure(0, weight=1)
        st_wrap.grid_rowconfigure(0, weight=1)
        st_wrap.grid_propagate(False)

        scols = ("tarih", "banka", "kategori", "tutar", "aciklama")
        self.spend_tree = ttk.Treeview(st_wrap, columns=scols, show="headings", style="Nova.Treeview")
        for c, h, w in [
            ("tarih", "Tarih", 118), ("banka", "Banka", 100), ("kategori", "Kategori", 130),
            ("tutar", "Tutar", 105), ("aciklama", "Açıklama", 240),
        ]:
            self.spend_tree.heading(c, text=h, command=lambda col=c: self.on_spend_column_click(col))
            self.spend_tree.column(c, width=w, anchor="e" if c == "tutar" else "w")
        sbs = ttk.Scrollbar(st_wrap, orient="vertical", command=self.spend_tree.yview)
        self.spend_tree.configure(yscrollcommand=sbs.set)
        self.spend_tree.grid(row=0, column=0, sticky="nsew")
        sbs.grid(row=0, column=1, sticky="ns")
        theme.apply_treeview_tags(self.spend_tree)
        ui.TreeviewEnhancer(self.spend_tree, tooltip_col_index=4)
        self.spend_tree.bind("<Button-3>", lambda e: self._open_transaction_context(e, self.spend_tree))

        merch_card = ui.SectionCard(sp_bot, title="En Çok Gidilen 5 Yer")
        merch_card.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        ctk.CTkSegmentedButton(
            merch_card.header_right,
            values=["Toplam Tutar", "Ziyaret Sayısı"],
            variable=self.merchant_mode_var,
            command=lambda _: self._populate_top_merchants(),
            fg_color=theme.BG_SURFACE, selected_color=theme.NEON_ORANGE,
            selected_hover_color=theme.HOVER_ORANGE, unselected_color=theme.BG_SURFACE,
            height=26, font=theme.get_font(11, "bold"),
        ).pack()

        m_wrap = ctk.CTkFrame(merch_card.body, fg_color="transparent", height=230)
        m_wrap.pack(fill="both", expand=True, pady=(0, 6))
        m_wrap.grid_columnconfigure(0, weight=1)
        m_wrap.grid_rowconfigure(0, weight=1)
        m_wrap.grid_propagate(False)

        mcols = ("sira", "isyeri", "ziyaret", "toplam", "ortalama")
        self.merchant_tree = ttk.Treeview(m_wrap, columns=mcols, show="headings", style="Nova.Treeview", height=5)
        for c, h, w in [
            ("sira", "#", 32), ("isyeri", "İşyeri", 165), ("ziyaret", "Adet", 50),
            ("toplam", "Toplam", 98), ("ortalama", "Ort.", 82),
        ]:
            self.merchant_tree.heading(c, text=h)
            self.merchant_tree.column(c, width=w, anchor="e" if c in ("ziyaret", "toplam", "ortalama") else ("center" if c == "sira" else "w"))
        self.merchant_tree.grid(row=0, column=0, sticky="nsew")
        theme.apply_treeview_tags(self.merchant_tree)
        ui.TreeviewEnhancer(self.merchant_tree, tooltip_col_index=1)

        self.merchant_note_lbl = ctk.CTkLabel(
            merch_card.body, text="", font=theme.get_font(11), text_color=theme.TEXT_MUTED, anchor="w", wraplength=360, justify="left"
        )
        self.merchant_note_lbl.pack(fill="x")

        self.sv_friends = ctk.CTkFrame(host, fg_color="transparent")
        self.sv_friends.grid_columnconfigure(0, weight=1)
        self.sv_friends.grid_rowconfigure(1, weight=1)

        fstrip = ctk.CTkFrame(self.sv_friends, fg_color="transparent")
        fstrip.grid(row=0, column=0, sticky="ew", padx=17, pady=(0, 8))
        for i in range(4):
            fstrip.grid_columnconfigure(i, weight=1, uniform="fr")
        self.friend_kpis = {}
        for idx, (k, title, col) in enumerate([
            ("kisi", "Kişi", theme.NEON_BLUE),
            ("giden", "Giden", theme.NEON_PINK),
            ("gelen", "Gelen", theme.NEON_GREEN),
            ("net", "Net Fark", theme.NEON_TURQUOISE),
        ]):
            c = ui.KPICard(fstrip, title=title, accent_color=col)
            c.grid(row=0, column=idx, sticky="nsew", padx=5)
            self.friend_kpis[k] = c

        fcard = ui.SectionCard(self.sv_friends, title="Kişi Bazlı Netleştirme")
        fcard.grid(row=1, column=0, sticky="nsew", padx=22, pady=(0, 18))
        fwrap = ctk.CTkFrame(fcard.body, fg_color="transparent")
        fwrap.pack(fill="both", expand=True)
        fwrap.grid_columnconfigure(0, weight=1)
        fwrap.grid_rowconfigure(0, weight=1)

        fcols = ("kisi", "adet", "giden", "gelen", "net", "durum")
        self.friends_tree = ttk.Treeview(fwrap, columns=fcols, show="headings", style="Nova.Treeview")
        for c, h, w in [
            ("kisi", "Kişi", 220), ("adet", "İşlem", 70), ("giden", "Giden (-)", 130),
            ("gelen", "Gelen (+)", 130), ("net", "Net", 140), ("durum", "Bütçe Etkisi", 280),
        ]:
            self.friends_tree.heading(c, text=h)
            self.friends_tree.column(c, width=w, anchor="e" if c in ("adet", "giden", "gelen", "net") else "w")
        fsb = ttk.Scrollbar(fwrap, orient="vertical", command=self.friends_tree.yview)
        self.friends_tree.configure(yscrollcommand=fsb.set)
        self.friends_tree.grid(row=0, column=0, sticky="nsew")
        fsb.grid(row=0, column=1, sticky="ns")
        theme.apply_treeview_tags(self.friends_tree)

        self._switch_tx_subview()

    def _switch_tx_subview(self):
        v = self.tx_subview_var.get()
        for name, frame in [("Tüm İşlemler", self.sv_ledger), ("Harcamalar", self.sv_spending), ("Arkadaşlar", self.sv_friends)]:
            if name == v:
                frame.grid(row=0, column=0, sticky="nsew")
            else:
                frame.grid_remove()
        if v == "Harcamalar":
            self.after(50, lambda: (self.sp_cat_chart.render(), self.sp_weekday_chart.render()))

    # =========================================================================
    # PAGE 3: AKILLI ANALİZ
    # =========================================================================
    def _build_smart_page(self):
        page = ui.NovaScrollableFrame(
            self.page_host, fg_color=theme.BG_MAIN, corner_radius=0,
            scrollbar_button_color=theme.CARD_ELEVATED, scrollbar_button_hover_color=theme.BORDER_LIGHT,
        )
        self.pages["smart"] = page
        page.grid_columnconfigure(0, weight=1)

        self.smart_kpi_grid = ctk.CTkFrame(page, fg_color="transparent")
        self.smart_kpi_grid.grid(row=0, column=0, sticky="ew", padx=17, pady=(14, 6))
        self.smart_kpi_order = ["balance", "income", "spend", "commitments", "expected"]
        self.smart_kpi_cards: Dict[str, ui.KPICard] = {}
        for key, title, color in [
            ("balance", "Güncel Bakiye", theme.NEON_BLUE),
            ("income", "Tahmini 30G Gelir", theme.NEON_GREEN),
            ("spend", "Tahmini 30G Gider", theme.NEON_PINK),
            ("commitments", "Sabit Ödeme Yükü", theme.NEON_ORANGE),
            ("expected", "Beklenen Ay Sonu", theme.NEON_TURQUOISE),
        ]:
            self.smart_kpi_cards[key] = ui.KPICard(self.smart_kpi_grid, title=title, accent_color=color)
        self._layout_kpi_grid(self.smart_kpi_grid, self.smart_kpi_order, self.smart_kpi_cards, False)

        fc_card = ui.SectionCard(page, title="30 Günlük Bakiye Tahmini")
        fc_card.grid(row=1, column=0, sticky="ew", padx=22, pady=6)
        self.smart_forecast_chart = charts.ChartHost(
            fc_card.body, min_height=330, fg_color=theme.CARD_BG, border_width=0
        )
        self.smart_forecast_chart.pack(fill="both", expand=True)

        lower = ctk.CTkFrame(page, fg_color="transparent")
        lower.grid(row=2, column=0, sticky="ew", padx=22, pady=(6, 22))
        lower.grid_columnconfigure(0, weight=1)
        lower.grid_columnconfigure(1, weight=1)

        left_card = ui.SectionCard(lower, title="Harcama İçgörüleri & Senaryolar")
        left_card.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        self.smart_insights_container = ctk.CTkFrame(left_card.body, fg_color="transparent", width=0, height=0)
        self.smart_insights_container.pack(fill="x", pady=(0, 12))

        scen_row = ctk.CTkFrame(left_card.body, fg_color="transparent")
        scen_row.pack(fill="x")
        for i in range(3):
            scen_row.grid_columnconfigure(i, weight=1, uniform="sc")
        self.smart_scen_labels = {}
        for idx, (skey, title, col, bg) in enumerate([
            ("optimistic", "İyimser", theme.NEON_GREEN, theme.TINT_GREEN),
            ("expected", "Beklenen", theme.NEON_TURQUOISE, theme.TINT_TURQUOISE),
            ("conservative", "Temkinli", theme.NEON_ORANGE, theme.TINT_ORANGE),
        ]):
            box = ctk.CTkFrame(scen_row, fg_color=bg, corner_radius=10)
            box.grid(row=0, column=idx, sticky="nsew", padx=4)
            ctk.CTkLabel(box, text=title, font=theme.get_font(11, "bold"), text_color=col).pack(anchor="w", padx=12, pady=(8, 1))
            vl = ctk.CTkLabel(box, text="Veri yok", font=theme.get_font(15, "bold"), text_color=theme.TEXT_PRIMARY)
            vl.pack(anchor="w", padx=12, pady=(0, 8))
            self.smart_scen_labels[skey] = vl

        right_card = ui.SectionCard(lower, title="Akıllı Uyarılar")
        right_card.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        self.smart_alerts_frame = ctk.CTkFrame(right_card.body, fg_color="transparent", width=0, height=0)
        self.smart_alerts_frame.pack(fill="both", expand=True, pady=(0, 10))

        self.smart_method_lbl = ctk.CTkLabel(
            right_card.body, text="", font=theme.get_font(11),
            text_color=theme.TEXT_MUTED, justify="left", anchor="w", wraplength=480,
        )
        self.smart_method_lbl.pack(fill="x", pady=(4, 0))

    # =========================================================================
    # PAGE 4: PLANLAMA
    # =========================================================================
    def _build_planning_page(self):
        page = ctk.CTkFrame(self.page_host, fg_color=theme.BG_MAIN, corner_radius=0)
        self.pages["planning"] = page
        page.grid_columnconfigure(0, weight=1)
        page.grid_rowconfigure(1, weight=1)

        subbar = ctk.CTkFrame(page, fg_color="transparent")
        subbar.grid(row=0, column=0, sticky="ew", padx=22, pady=(14, 8))
        ctk.CTkSegmentedButton(
            subbar,
            values=["Abonelikler", "Taksitler", "Hedefler"],
            variable=self.plan_subview_var,
            command=lambda _: self._switch_plan_subview(),
            fg_color=theme.CARD_BG,
            selected_color=theme.NEON_BLUE,
            selected_hover_color=theme.HOVER_BLUE,
            unselected_color=theme.CARD_BG,
            height=34,
            font=theme.get_font(12, "bold"),
        ).pack(side="left")

        host = ctk.CTkFrame(page, fg_color="transparent")
        host.grid(row=1, column=0, sticky="nsew")
        host.grid_columnconfigure(0, weight=1)
        host.grid_rowconfigure(0, weight=1)

        self.sv_commitments = ui.NovaScrollableFrame(
            host, fg_color="transparent",
            scrollbar_button_color=theme.CARD_ELEVATED, scrollbar_button_hover_color=theme.BORDER_LIGHT,
        )
        self.sv_commitments.grid_columnconfigure(0, weight=1)

        self.subscription_warning_panel = ctk.CTkFrame(
            self.sv_commitments, fg_color=theme.TINT_ORANGE, corner_radius=12,
            border_width=1, border_color=theme.NEON_ORANGE, height=0,
        )
        self.subscription_warning_panel.grid(row=0, column=0, sticky="ew", padx=22, pady=(0, 8))
        self.subscription_warning_panel.grid_remove()

        kpi_strip = ctk.CTkFrame(self.sv_commitments, fg_color="transparent")
        kpi_strip.grid(row=1, column=0, sticky="ew", padx=17, pady=(0, 8))
        for i in range(4):
            kpi_strip.grid_columnconfigure(i, weight=1, uniform="subk")
        self.sub_cards: Dict[str, ui.KPICard] = {}
        for idx, (k, title, col) in enumerate([
            ("toplam", "Aylık Toplam", theme.NEON_BLUE),
            ("odenen", "Ödenen", theme.NEON_GREEN),
            ("kalan", "Bekleyen", theme.NEON_PINK),
            ("sonrasi_limit", "Sabitler Sonrası", theme.NEON_TURQUOISE),
        ]):
            c = ui.KPICard(kpi_strip, title=title, accent_color=col)
            c.grid(row=0, column=idx, sticky="nsew", padx=5)
            self.sub_cards[k] = c

        cal_card = ui.SectionCard(self.sv_commitments, title="Ödeme Takvimi & Gelecek 3 Ay")
        cal_card.grid(row=2, column=0, sticky="ew", padx=22, pady=5)
        self.forecast_frame = ctk.CTkFrame(cal_card.body, fg_color="transparent", width=0, height=0)
        self.forecast_frame.pack(fill="x", pady=(0, 8))
        self.calendar_timeline_frame = ctk.CTkFrame(cal_card.body, fg_color="transparent", width=0, height=0)
        self.calendar_timeline_frame.pack(fill="x")

        self.mgmt_card = ui.SectionCard(self.sv_commitments, title="Kayıtlar")
        self.mgmt_card.grid(row=3, column=0, sticky="ew", padx=22, pady=(5, 18))

        # --- Abonelik Formu (Silik örnek metinli) ---
        self.sub_form_box = ctk.CTkFrame(self.mgmt_card.body, fg_color=theme.BG_SURFACE, corner_radius=10, height=0)
        sf = ctk.CTkFrame(self.sub_form_box, fg_color="transparent", width=0, height=0)
        sf.pack(fill="x", padx=10, pady=(10, 4))
        self.sub_name_field = ui.LabeledEntry(sf, "Üyelik Adı", self.sub_name_var, width=155, placeholder="Örn: Spotify")
        self.sub_name_field.pack(side="left", padx=(0, 8))
        self.sub_amount_field = ui.LabeledEntry(sf, "Tutar (TL)", self.sub_amount_var, width=95, placeholder="Örn: 55")
        self.sub_amount_field.pack(side="left", padx=(0, 8))
        self.sub_day_field = ui.LabeledEntry(sf, "Ödeme Günü", self.sub_day_var, width=82, placeholder="Örn: 1")
        self.sub_day_field.pack(side="left", padx=(0, 8))
        self.sub_match_field = ui.LabeledEntry(sf, "Eşleştirme Kelimesi", self.sub_match_var, width=165, placeholder="Örn: SPOTIFY")
        self.sub_match_field.pack(side="left", padx=(0, 8))
        self.sub_note_field = ui.LabeledEntry(sf, "Not", self.sub_note_var, width=130, placeholder="Örn: Öğrenci paketi")
        self.sub_note_field.pack(side="left", fill="x", expand=True, padx=(0, 8))
        sbtns = ctk.CTkFrame(sf, fg_color="transparent", width=0, height=0)
        sbtns.pack(side="right", anchor="s", pady=(16, 0))
        self.sub_save_btn = ui.make_primary_button(sbtns, "+ Ekle", self.on_save_subscription, accent="turquoise", width=92, height=34)
        self.sub_save_btn.pack(side="left", padx=(0, 4))
        self.sub_cancel_btn = ui.make_secondary_button(sbtns, "İptal", self.on_cancel_sub_edit, width=58, height=34)

        ctk.CTkLabel(
            self.sub_form_box,
            text="İpucu: Ödeme Günü her ay çekildiği gündür (1–31). Eşleştirme kelimesi ekstrede geçerse ödeme otomatik 'Ödendi' işaretlenir.",
            font=theme.get_font(10), text_color=theme.TEXT_MUTED, anchor="w", justify="left",
        ).pack(fill="x", padx=12, pady=(0, 8))

        # --- Taksit Formu (Silik örnek metinli + Başlangıç & Gün açıklamalı) ---
        self.installment_form_box = ctk.CTkFrame(self.mgmt_card.body, fg_color=theme.BG_SURFACE, corner_radius=10, height=0)
        inf = ctk.CTkFrame(self.installment_form_box, fg_color="transparent", width=0, height=0)
        inf.pack(fill="x", padx=10, pady=(10, 4))
        self.inst_name_field = ui.LabeledEntry(
            inf, "Taksit Adı", self.installment_name_var, width=185,
            placeholder="Örn: Hepsiburada Nemlendirici",
        )
        self.inst_name_field.pack(side="left", padx=(0, 6))
        self.inst_total_field = ui.LabeledEntry(
            inf, "Toplam (TL)", self.installment_total_var, width=94,
            placeholder="Örn: 600", on_change=lambda _: self._update_installment_monthly(),
        )
        self.inst_total_field.pack(side="left", padx=(0, 6))
        self.inst_monthly_field = ui.LabeledEntry(
            inf, "Aylık (TL)", self.installment_monthly_var, width=94,
            placeholder="Örn: 200",
        )
        self.inst_monthly_field.pack(side="left", padx=(0, 6))
        self.inst_count_field = ui.LabeledEntry(
            inf, "Taksit (Ay)", self.installment_count_var, width=82,
            placeholder="Örn: 3", on_change=lambda _: self._update_installment_monthly(),
        )
        self.inst_count_field.pack(side="left", padx=(0, 6))
        self.inst_start_field = ui.LabeledEntry(
            inf, "Başlangıç", self.installment_start_var, width=82,
            placeholder="Örn: 1",
        )
        self.inst_start_field.pack(side="left", padx=(0, 6))
        self.inst_day_field = ui.LabeledEntry(
            inf, "Ödeme Günü", self.installment_day_var, width=82,
            placeholder="Örn: 15",
        )
        self.inst_day_field.pack(side="left", padx=(0, 6))
        self.inst_note_field = ui.LabeledEntry(
            inf, "Kart / Not", self.installment_note_var, width=110,
            placeholder="Örn: Axess · Kişisel bakım",
        )
        self.inst_note_field.pack(side="left", fill="x", expand=True, padx=(0, 6))
        ibtns = ctk.CTkFrame(inf, fg_color="transparent", width=0, height=0)
        ibtns.pack(side="right", anchor="s", pady=(16, 0))
        self.installment_save_btn = ui.make_primary_button(ibtns, "+ Ekle", self.on_save_installment, accent="purple", width=92, height=34)
        self.installment_save_btn.pack(side="left", padx=(0, 4))
        self.installment_cancel_btn = ui.make_secondary_button(ibtns, "İptal", self.on_cancel_installment_edit, width=58, height=34)

        ctk.CTkLabel(
            self.installment_form_box,
            text="Örnek: 600 TL'lik 3 taksitli ürün için Toplam: 600, Taksit (Ay): 3 (Aylık 200 TL otomatik dolar).  •  Başlangıç: Şu an kaçıncı taksitteysen (yeni aldıysan 1, 2. taksitteysen 2).  •  Ödeme Günü: Her ay karttan çekildiği gün (1–31).",
            font=theme.get_font(10), text_color=theme.TEXT_MUTED, anchor="w", justify="left", wraplength=980,
        ).pack(fill="x", padx=12, pady=(0, 8))

        self.subs_list_frame = ctk.CTkFrame(self.mgmt_card.body, fg_color="transparent", width=0, height=0)
        self.subs_list_frame.pack(fill="both", expand=True, pady=(8, 0))

        self.sv_goals = ui.NovaScrollableFrame(
            host, fg_color="transparent",
            scrollbar_button_color=theme.CARD_ELEVATED, scrollbar_button_hover_color=theme.BORDER_LIGHT,
        )
        self.sv_goals.grid_columnconfigure(0, weight=1)

        goal_card = ui.SectionCard(self.sv_goals, title="Hedef Kumbara")
        goal_card.grid(row=0, column=0, sticky="ew", padx=22, pady=(0, 8))
        self.goal_title_lbl = goal_card.title_lbl
        self.goal_pct_lbl = ctk.CTkLabel(goal_card.header_right, text="%0,0", font=theme.get_font(14, "bold"), text_color=theme.NEON_TURQUOISE)
        self.goal_pct_lbl.pack()

        self.goal_progress = ctk.CTkProgressBar(goal_card.body, height=12, corner_radius=6, fg_color=theme.CARD_ELEVATED, progress_color=theme.NEON_PURPLE)
        self.goal_progress.pack(fill="x", pady=(4, 8))
        self.goal_progress.set(0)

        self.goal_detail_lbl = ctk.CTkLabel(goal_card.body, text="", font=theme.get_font(12, "bold"), text_color=theme.TEXT_PRIMARY, anchor="w")
        self.goal_detail_lbl.pack(fill="x", pady=(0, 12))

        gf = ctk.CTkFrame(goal_card.body, fg_color=theme.BG_SURFACE, corner_radius=10)
        gf.pack(fill="x")
        gfi = ctk.CTkFrame(gf, fg_color="transparent")
        gfi.pack(fill="x", padx=10, pady=10)
        ui.LabeledEntry(gfi, "Hedef Adı", self.goal_name_var, width=185).pack(side="left", padx=(0, 8))
        ui.LabeledEntry(gfi, "Hedef (TL)", self.goal_target_var, width=110).pack(side="left", padx=(0, 8))
        ui.LabeledEntry(gfi, "Başlangıç", self.goal_start_var, width=105).pack(side="left", padx=(0, 8))
        sw = ctk.CTkFrame(gfi, fg_color="transparent")
        sw.pack(side="left", padx=(0, 8))
        ctk.CTkLabel(sw, text="Kaynak", font=theme.get_font(11), text_color=theme.TEXT_SECONDARY, anchor="w").pack(fill="x", pady=(0, 3))
        ui.style_option_menu(sw, [lbl for lbl, _ in GOAL_SOURCE_OPTIONS], self.goal_source_var, width=220, height=34).pack()
        ui.make_primary_button(gfi, "Kaydet", self.on_save_goal, accent="purple", width=96, height=34).pack(side="right", anchor="s", pady=(16, 0))

        proj_card = ui.SectionCard(self.sv_goals, title="Dönem Sonu Bakiye Projeksiyonu")
        proj_card.grid(row=1, column=0, sticky="ew", padx=22, pady=(4, 20))
        self.goal_runway_chart = charts.ChartHost(proj_card.body, min_height=330, fg_color=theme.CARD_BG, border_width=0)
        self.goal_runway_chart.pack(fill="both", expand=True)

        self._switch_plan_subview()

    def _switch_plan_subview(self):
        v = self.plan_subview_var.get()
        if v == "Hedefler":
            self.sv_commitments.grid_remove()
            self.sv_goals.grid(row=0, column=0, sticky="nsew")
            self.after(50, self.goal_runway_chart.render)
        else:
            self.sv_goals.grid_remove()
            self.sv_commitments.grid(row=0, column=0, sticky="nsew")
            self._populate_subs_tab()

    # =========================================================================
    # PAGE 5: PORTFÖY
    # =========================================================================
    def _build_portfolio_page(self):
        page = ctk.CTkFrame(self.page_host, fg_color=theme.BG_MAIN, corner_radius=0)
        self.pages["portfolio"] = page
        page.grid_columnconfigure(0, weight=1)
        page.grid_rowconfigure(1, weight=1)

        subbar = ctk.CTkFrame(page, fg_color="transparent")
        subbar.grid(row=0, column=0, sticky="ew", padx=22, pady=(14, 8))
        ctk.CTkSegmentedButton(
            subbar,
            values=["Yatırım Portföyü", "Banka & Kartlar"],
            variable=self.port_subview_var,
            command=lambda _: self._switch_port_subview(),
            fg_color=theme.CARD_BG,
            selected_color=theme.NEON_BLUE,
            selected_hover_color=theme.HOVER_BLUE,
            unselected_color=theme.CARD_BG,
            height=34,
            font=theme.get_font(12, "bold"),
        ).pack(side="left")

        host = ctk.CTkFrame(page, fg_color="transparent")
        host.grid(row=1, column=0, sticky="nsew")
        host.grid_columnconfigure(0, weight=1)
        host.grid_rowconfigure(0, weight=1)

        self.sv_invest = ui.NovaScrollableFrame(
            host, fg_color="transparent",
            scrollbar_button_color=theme.CARD_ELEVATED, scrollbar_button_hover_color=theme.BORDER_LIGHT,
        )
        self.sv_invest.grid_columnconfigure(0, weight=1)

        ikrow = ctk.CTkFrame(self.sv_invest, fg_color="transparent")
        ikrow.grid(row=0, column=0, sticky="ew", padx=17, pady=(0, 8))
        for i in range(4):
            ikrow.grid_columnconfigure(i, weight=1, uniform="invk")
        self.inv_kpis: Dict[str, ui.KPICard] = {}
        for idx, (k, title, col) in enumerate([
            ("period_net", "Dönem Net Yatırım", theme.NEON_PURPLE),
            ("all_net", "Tüm Dönemler Net", theme.NEON_BLUE),
            ("inflow", "Dönem Yatırılan", theme.NEON_GREEN),
            ("outflow", "Dönem Çekilen", theme.NEON_ORANGE),
        ]):
            c = ui.KPICard(ikrow, title=title, accent_color=col)
            c.grid(row=0, column=idx, sticky="nsew", padx=5)
            self.inv_kpis[k] = c

        icharts = ctk.CTkFrame(self.sv_invest, fg_color="transparent")
        icharts.grid(row=1, column=0, sticky="ew", padx=22, pady=6)
        icharts.grid_columnconfigure(0, weight=1)
        icharts.grid_columnconfigure(1, weight=1)

        dcard = ui.SectionCard(icharts, title="Portföy Dağılımı")
        dcard.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        ctk.CTkSegmentedButton(
            dcard.header_right, values=["Bankaya Göre", "Yatırım Kanalı"],
            variable=self.inv_dist_mode_var, command=lambda _: self._draw_investment_charts(),
            fg_color=theme.BG_SURFACE, selected_color=theme.NEON_PURPLE, unselected_color=theme.BG_SURFACE,
            height=26, font=theme.get_font(11, "bold"),
        ).pack()
        self.inv_dist_chart = charts.ChartHost(dcard.body, min_height=300, fg_color=theme.CARD_BG, border_width=0)
        self.inv_dist_chart.pack(fill="both", expand=True)

        tcard = ui.SectionCard(icharts, title="Zaman İçinde Yatırım Değeri")
        tcard.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        self.inv_time_chart = charts.ChartHost(tcard.body, min_height=300, fg_color=theme.CARD_BG, border_width=0)
        self.inv_time_chart.pack(fill="both", expand=True)

        itbl = ui.SectionCard(self.sv_invest, title="Yatırım Hareketleri")
        itbl.grid(row=2, column=0, sticky="ew", padx=22, pady=(6, 20))
        iwrap = ctk.CTkFrame(itbl.body, fg_color="transparent", height=250)
        iwrap.pack(fill="both", expand=True)
        iwrap.grid_columnconfigure(0, weight=1)
        iwrap.grid_rowconfigure(0, weight=1)
        iwrap.grid_propagate(False)

        icols = ("tarih", "banka", "yon", "tutar", "aciklama")
        self.inv_tree = ttk.Treeview(iwrap, columns=icols, show="headings", style="Nova.Treeview")
        for c, h, w in [
            ("tarih", "Tarih", 128), ("banka", "Banka", 120), ("yon", "Yön", 105),
            ("tutar", "Net Etki", 120), ("aciklama", "Açıklama", 420),
        ]:
            self.inv_tree.heading(c, text=h)
            self.inv_tree.column(c, width=w, anchor="e" if c == "tutar" else "w")
        isb = ttk.Scrollbar(iwrap, orient="vertical", command=self.inv_tree.yview)
        self.inv_tree.configure(yscrollcommand=isb.set)
        self.inv_tree.grid(row=0, column=0, sticky="nsew")
        isb.grid(row=0, column=1, sticky="ns")
        theme.apply_treeview_tags(self.inv_tree)
        ui.TreeviewEnhancer(self.inv_tree, tooltip_col_index=4)

        self.sv_accounts = ui.NovaScrollableFrame(
            host, fg_color="transparent",
            scrollbar_button_color=theme.CARD_ELEVATED, scrollbar_button_hover_color=theme.BORDER_LIGHT,
        )
        self.sv_accounts.grid_columnconfigure(0, weight=1)

        imp_card = ui.SectionCard(self.sv_accounts, title="Hızlı Ekstre Yükle (CSV / XLSX)")
        imp_card.grid(row=0, column=0, sticky="ew", padx=22, pady=(0, 8))
        imp_row = ctk.CTkFrame(imp_card.body, fg_color="transparent")
        imp_row.pack(fill="x")
        ctk.CTkLabel(imp_row, text="Banka:", font=theme.get_font(12), text_color=theme.TEXT_SECONDARY).pack(side="left", padx=(0, 8))
        self.inline_bank_menu = ui.style_option_menu(
            imp_row, self.cfg["bankalar"], self.upload_bank_var, width=200, height=34
        )
        self.inline_bank_menu.pack(side="left", padx=(0, 10))
        ui.make_primary_button(
            imp_row, "+ Dosya Seç ve Aktar", self.on_direct_upload_file,
            accent="turquoise", width=185, height=34,
        ).pack(side="left")

        bank_sec = ui.SectionCard(self.sv_accounts, title="Banka Hesapları")
        bank_sec.grid(row=1, column=0, sticky="ew", padx=22, pady=6)
        self.bank_cards_container = ctk.CTkFrame(bank_sec.body, fg_color="transparent", width=0, height=0)
        self.bank_cards_container.pack(fill="x")

        kk_sec = ui.SectionCard(self.sv_accounts, title="Kredi Kartı Ödemeleri")
        kk_sec.grid(row=2, column=0, sticky="ew", padx=22, pady=(6, 20))
        self.kk_cards_container = ctk.CTkFrame(kk_sec.body, fg_color="transparent", width=0, height=0)
        self.kk_cards_container.pack(fill="x")

        self._switch_port_subview()

    def _switch_port_subview(self):
        v = self.port_subview_var.get()
        if v == "Yatırım Portföyü":
            self.sv_accounts.grid_remove()
            self.sv_invest.grid(row=0, column=0, sticky="nsew")
            self.after(50, lambda: (self.inv_dist_chart.render(), self.inv_time_chart.render()))
        else:
            self.sv_invest.grid_remove()
            self.sv_accounts.grid(row=0, column=0, sticky="nsew")

    # =========================================================================
    # PAGE 6: AYARLAR
    # =========================================================================
    def _build_settings_page(self):
        page = ui.NovaScrollableFrame(
            self.page_host, fg_color=theme.BG_MAIN, corner_radius=0,
            scrollbar_button_color=theme.CARD_ELEVATED, scrollbar_button_hover_color=theme.BORDER_LIGHT,
        )
        self.pages["settings"] = page
        page.grid_columnconfigure(0, weight=1)

        dt_cfg = self.cfg["donem_tetikleyici"]
        sec1 = ui.SectionCard(page, title="Dönem ve Gelir Kuralları")
        sec1.grid(row=0, column=0, sticky="ew", padx=22, pady=(14, 8))

        self.cfg_period_mode = tk.StringVar(
            value=PERIOD_KEY_TO_LABEL.get(dt_cfg.get("donem_modu", "pencereli_gelir"), PERIOD_MODE_OPTIONS[0][0])
        )
        ctk.CTkLabel(sec1.body, text="Dönem Başlatma Modu", font=theme.get_font(11), text_color=theme.TEXT_SECONDARY).pack(anchor="w", pady=(0, 4))
        ui.style_option_menu(sec1.body, [lbl for lbl, _ in PERIOD_MODE_OPTIONS], self.cfg_period_mode, width=340, height=34).pack(anchor="w", pady=(0, 10))

        g1 = ctk.CTkFrame(sec1.body, fg_color="transparent")
        g1.pack(fill="x", pady=(0, 10))
        self.cfg_min_tutar = tk.StringVar(value=str(dt_cfg["min_aylik_tutar"]))
        self.cfg_window_days = tk.StringVar(value=str(dt_cfg.get("birlestirme_pencere_gun", 5)))
        self.cfg_hedef_gun = tk.StringVar(value=str(dt_cfg["varsayilan_hedef_gun"]))
        ui.LabeledEntry(g1, "Min. Aylık Gelir (TL)", self.cfg_min_tutar, width=185).pack(side="left", padx=(0, 12))
        ui.LabeledEntry(g1, "Birleştirme Penceresi (Gün)", self.cfg_window_days, width=185).pack(side="left", padx=(0, 12))
        ui.LabeledEntry(g1, "Hedef Gün (1–31)", self.cfg_hedef_gun, width=140).pack(side="left")

        self.cfg_devreden_dahil = tk.BooleanVar(value=bool(dt_cfg.get("devreden_bakiye_hedefe_dahil", False)))
        ctk.CTkCheckBox(sec1.body, text="Devreden bakiyeyi Sabit Günlük Hedefe dahil et", variable=self.cfg_devreden_dahil, fg_color=theme.NEON_TURQUOISE, font=theme.get_font(12)).pack(anchor="w", pady=(4, 6))

        self.cfg_gond_aktif = tk.BooleanVar(value=bool(dt_cfg["gonderici_filtresi_aktif"]))
        ctk.CTkCheckBox(sec1.body, text="Sadece aşağıdaki göndericilerden gelenleri dönem geliri say", variable=self.cfg_gond_aktif, fg_color=theme.NEON_TURQUOISE, font=theme.get_font(12)).pack(anchor="w", pady=(0, 8))

        self.cfg_gondericiler = tk.StringVar(value=", ".join(dt_cfg["gonderici_filtreleri"]))
        ui.LabeledEntry(sec1.body, "Gönderici İsimleri (virgülle)", self.cfg_gondericiler, width=540).pack(fill="x")

        sec2 = ui.SectionCard(page, title="Anahtar Kelimeler & Bankalar")
        sec2.grid(row=1, column=0, sticky="ew", padx=22, pady=6)
        self.cfg_kendi = tk.StringVar(value=", ".join(self.cfg["kendi_isimlerim"]))
        self.cfg_yatirim = tk.StringVar(value=", ".join(self.cfg["yatirim_anahtar_kelimeleri"]))
        self.cfg_kk = tk.StringVar(value=", ".join(self.cfg["kredi_karti_anahtar_kelimeleri"]))
        self.cfg_bankalar = tk.StringVar(value=", ".join(self.cfg["bankalar"]))
        ui.LabeledEntry(sec2.body, "Kendi İsimlerim", self.cfg_kendi, width=560).pack(fill="x", pady=(0, 8))
        ui.LabeledEntry(sec2.body, "Yatırım Anahtar Kelimeleri", self.cfg_yatirim, width=560).pack(fill="x", pady=(0, 8))
        ui.LabeledEntry(sec2.body, "Kredi Kartı Anahtar Kelimeleri", self.cfg_kk, width=560).pack(fill="x", pady=(0, 8))
        ui.LabeledEntry(sec2.body, "Banka Listesi", self.cfg_bankalar, width=560).pack(fill="x")

        act = ctk.CTkFrame(page, fg_color="transparent")
        act.grid(row=2, column=0, sticky="ew", padx=22, pady=(8, 22))
        ui.make_primary_button(act, "Ayarları Kaydet ve Yenile", self.on_save_settings, accent="turquoise", width=220, height=38).pack(side="left", padx=(0, 10))
        ui.make_secondary_button(act, "Mükerrer (2x) Kayıtları Temizle", self.on_manual_dedup, width=210, height=38).pack(side="left")

    # =========================================================================
    # PAGE 7: GELİŞTİRİCİ
    # =========================================================================
    def _build_developer_page(self):
        page = ui.NovaScrollableFrame(
            self.page_host, fg_color=theme.BG_MAIN, corner_radius=0,
            scrollbar_button_color=theme.CARD_ELEVATED,
            scrollbar_button_hover_color=theme.BORDER_LIGHT,
        )
        self.pages["developer"] = page
        page.grid_columnconfigure(0, weight=1)

        hero = ui.SectionCard(page, title="Geliştirici Bilgileri")
        hero.grid(row=0, column=0, sticky="ew", padx=22, pady=(14, 10))

        inner = ctk.CTkFrame(hero.body, fg_color=theme.BG_SURFACE, corner_radius=12)
        inner.pack(fill="x", pady=(4, 6))

        ctk.CTkLabel(
            inner, text="◈  NOVA FINANCE",
            font=theme.get_font(22, "bold"), text_color=theme.NEON_TURQUOISE,
        ).pack(pady=(22, 4))

        ctk.CTkLabel(
            inner, text=f"Sürüm {theme.APP_VERSION} · Kişisel Bütçe & Nakit Akışı Yönetimi",
            font=theme.get_font(12), text_color=theme.TEXT_SECONDARY,
        ).pack(pady=(0, 14))

        ctk.CTkLabel(
            inner, text="Geliştirici: Selampakk",
            font=theme.get_font(15, "bold"), text_color=theme.TEXT_PRIMARY,
        ).pack(pady=(0, 6))

        ctk.CTkLabel(
            inner,
            text="Python, CustomTkinter, Matplotlib, Pandas ve SQLite kullanılarak geliştirilmiştir.\n"
                 "Güncellemeler, kaynak kodları ve diğer projeler için GitHub profilimi ziyaret edebilirsiniz.",
            font=theme.get_font(12), text_color=theme.TEXT_MUTED,
            justify="center", wraplength=540,
        ).pack(padx=20, pady=(0, 18))

        ui.make_primary_button(
            inner,
            text="🌐  GitHub Profilini Aç (@Selampakk)",
            command=lambda: webbrowser.open(GITHUB_URL),
            accent="turquoise",
            width=260,
            height=40,
        ).pack(pady=(0, 10))

        ctk.CTkLabel(
            inner, text=GITHUB_URL,
            font=theme.get_font(11), text_color=theme.TEXT_MUTED,
        ).pack(pady=(0, 20))

    # =========================================================================
    # CORE REFRESH PIPELINE
    # =========================================================================
    def _get_active_period_key(self) -> str:
        if self.periods:
            return self.periods[self.selected_period_idx]["key"]
        return f"varsayilan_{date.today().strftime('%Y-%m')}"

    def _get_kk_mode_key(self) -> str:
        return KK_LABEL_TO_KEY.get(self.kk_mode_var.get(), "haric")

    def refresh_all(self):
        self.sidebar.update_db_status(core.get_database_status(self.db))
        banks = self.db.get_banks_in_db()
        filter_opts = ["Tüm Bankalar"] + banks
        self.bank_filter_menu.configure(values=filter_opts)
        if self.current_bank_filter.get() not in filter_opts:
            self.current_bank_filter.set("Tüm Bankalar")

        raw_df = self.db.load_all(self.current_bank_filter.get())
        if raw_df.empty:
            self.cdf = pd.DataFrame()
            self.periods = []
            self.analysis = None
            self.prev_comparison = None
            self.smart_forecast = None
            self.period_menu.configure(values=["Veri yok"])
            self.period_var.set("Veri yok")
            self._render_empty_states()
            return

        self.cdf = core.classify_transactions(raw_df, self.cfg)
        self.cdf = core.apply_overrides_and_splits(self.cdf, self.db)
        self.periods = core.detect_periods(self.cdf, self.cfg)
        labels = [p["label"] for p in self.periods]
        self.period_menu.configure(values=labels)
        if self.selected_period_idx >= len(self.periods) or self.period_var.get() not in labels:
            self.selected_period_idx = len(self.periods) - 1
        self.period_var.set(labels[self.selected_period_idx])

        self.refresh_analysis_only()

    def refresh_analysis_only(self):
        self.sidebar.update_db_status(core.get_database_status(self.db))
        if not self.periods:
            self._render_empty_states()
            return

        period = self.periods[self.selected_period_idx]
        p_after = self.cdf.iloc[period["start_idx"] : period["end_idx"] + 1]
        p_after = p_after[p_after["islem_turu"] != "ANA_GELIR"]
        if "haric_tut" in p_after:
            p_after = p_after[~p_after["haric_tut"]]
        self.subscription_warnings = core.auto_match_subscriptions(p_after, period["key"], self.db)

        subs = self.db.get_subscriptions_for_period(period["key"])
        installments = self.db.get_installments_for_period(period["key"])
        carryover = bool(self.cfg["donem_tetikleyici"].get("devreden_bakiye_hedefe_dahil", False))

        self.analysis = core.analyze_period(
            self.cdf, period,
            kk_mode=self._get_kk_mode_key(),
            include_borsa_in_balance=bool(self.include_borsa_var.get()),
            subscriptions=subs,
            installments=installments,
            goal_cfg=self.cfg.get("hedef_kumbara"),
            include_carryover_in_fixed=carryover,
        )
        self.prev_comparison = core.compute_period_comparison(
            self.cdf, self.periods, self.selected_period_idx,
            kk_mode=self._get_kk_mode_key(),
            include_borsa_in_balance=bool(self.include_borsa_var.get()),
            db=self.db, cfg=self.cfg,
        )
        self.smart_forecast = core.build_smart_forecast(self.cdf, self.db, horizon_days=30)

        self._sync_category_options()
        self._update_overview_page()
        self._populate_transactions_table()
        self._update_spending_page()
        self._populate_friends_table()
        self._update_smart_page()
        self._populate_subs_tab()
        self._update_goals_page()
        self._update_investments_page()
        self._update_accounts_page()
        self._update_simulator()

    def _render_empty_states(self):
        for c in self.ov_kpi_cards.values():
            c.set_data("Veri yok", "Ekstre yükleyin")
        self.ov_daily_title.configure(text="Bugün: Veri yok")
        self.ov_daily_progress.set(0)
        self.ov_runway_lbl.configure(text="Başlamak için '+ Ekstre Yükle' butonuna tıklayın", text_color=theme.TEXT_MUTED)
        self.ov_dual_chart.set_builder(lambda fs, dpi: charts.build_dual_daily_figure(pd.DataFrame(), figsize=fs, dpi=dpi))
        self.ov_trend_chart.set_builder(lambda fs, dpi: charts.build_income_expense_figure(pd.DataFrame(), figsize=fs, dpi=dpi))
        self.ov_cat_chart.set_builder(lambda fs, dpi: charts.build_category_bar_figure(pd.DataFrame(), figsize=fs, dpi=dpi))
        self._clear_container(self.ov_recent_list)
        ctk.CTkLabel(self.ov_recent_list, text="Henüz işlem yok.", font=theme.get_font(12), text_color=theme.TEXT_MUTED).pack(anchor="w", pady=8)

        self._update_smart_page()
        self.sp_cat_chart.set_builder(lambda fs, dpi: charts.build_category_bar_figure(pd.DataFrame(), figsize=fs, dpi=dpi))
        self.sp_weekday_chart.set_builder(lambda fs, dpi: charts.build_weekday_figure(pd.DataFrame(), figsize=fs, dpi=dpi))
        self.goal_runway_chart.set_builder(lambda fs, dpi: charts.build_runway_projection_figure(pd.DataFrame(), figsize=fs, dpi=dpi))
        self.inv_dist_chart.set_builder(lambda fs, dpi: charts.build_investment_distribution_figure(pd.DataFrame(), "banka", "net_tutar", figsize=fs, dpi=dpi))
        self.inv_time_chart.set_builder(lambda fs, dpi: charts.build_investment_timeline_figure(pd.DataFrame(), figsize=fs, dpi=dpi))
        for tree in (self.day_tree, self.tx_tree, self.spend_tree, self.merchant_tree, self.friends_tree, self.inv_tree):
            for iid in tree.get_children():
                tree.delete(iid)
        self._update_accounts_page()
        self._populate_subs_tab()
        self._update_goal_card()
        self._update_simulator()

    @staticmethod
    def _clear_container(container):
        for w in container.winfo_children():
            w.destroy()

    @staticmethod
    def _delta_badge(current: float, previous: Optional[float], invert_good: bool = False):
        if previous is None or abs(previous) < 0.01:
            return ("", theme.TEXT_MUTED, theme.CARD_ELEVATED)
        pct = ((current - previous) / abs(previous)) * 100.0
        txt = f"{'▲' if pct >= 0 else '▼'} {theme.fmt_pct(abs(pct))}"
        good = (pct <= 0) if invert_good else (pct >= 0)
        return (txt, theme.NEON_GREEN if good else theme.NEON_RED, theme.TINT_GREEN if good else theme.TINT_RED)

    def _update_overview_page(self):
        k = self.analysis["kpi"]
        prev = self.prev_comparison

        b_t, b_c, b_bg = self._delta_badge(k["guncel_bakiye"], prev["guncel_bakiye"] if prev else None)
        self.ov_kpi_cards["balance"].set_data(
            theme.fmt_tl(k["guncel_bakiye"]),
            f"Borsa dahil · {k['kalan_gun']}g" if (k["borsa_bakiyeye_dahil"] and k["borsa_eklenen"] > 0) else f"Hedefe kalan: {k['kalan_gun']} gün",
            b_t, b_c, b_bg, value_color=theme.TEXT_PRIMARY,
        )

        i_t, i_c, i_bg = self._delta_badge(k["aylik_gelir"], prev["aylik_gelir"] if prev else None)
        self.ov_kpi_cards["income"].set_data(
            theme.fmt_tl(k["aylik_gelir"]),
            f"Dönem: {k['toplam_donem_gun']} gün",
            i_t, i_c, i_bg, value_color=theme.NEON_GREEN,
        )

        e_t, e_c, e_bg = self._delta_badge(k["toplam_net_harcama"], prev["toplam_net_harcama"] if prev else None, invert_good=True)
        self.ov_kpi_cards["expense"].set_data(
            theme.fmt_tl(k["toplam_net_harcama"]),
            f"Günlük ort: {theme.fmt_tl(k['gunluk_ortalama'], decimals=0)}",
            e_t, e_c, e_bg, value_color=theme.NEON_PINK,
        )

        commitments = k["odenmemis_uyelik"] + k.get("odenmemis_taksit", 0.0)
        lim_sub = (
            f"Sabitler sonrası: {theme.fmt_tl(k['sabitler_sonrasi_gunluk_limit'], decimals=0)}/g"
            if commitments > 0
            else f"Sabit hedef: {theme.fmt_tl(k['sabit_gunluk_limit'], decimals=0)}/g"
        )
        self.ov_kpi_cards["limit"].set_data(
            f"{theme.fmt_tl(k['yeni_dinamik_limit'])} /g",
            lim_sub, "", value_color=theme.NEON_TURQUOISE,
        )

        inv_t, inv_c, inv_bg = self._delta_badge(k["toplam_yatirim"], prev["toplam_yatirim"] if prev else None)
        self.ov_kpi_cards["investment"].set_data(
            theme.fmt_tl(k["toplam_yatirim"]),
            f"Tüm dönemler: {theme.fmt_tl(k['tum_donem_net_yatirim'], decimals=0)}",
            inv_t, inv_c, inv_bg, value_color=theme.NEON_PURPLE,
        )

        oran = k["aktif_gun_oran"]
        yuzde = int(round(oran * 100))
        gun_tag = "Bugün" if k["aktif_gun_bugun_mu"] else k["aktif_gun_tarih"]
        self.ov_daily_title.configure(
            text=f"{gun_tag}: {theme.fmt_tl(k['aktif_gun_harcama'], decimals=0)} / {theme.fmt_tl(k['aktif_gun_limit'], decimals=0)} (%{yuzde})"
        )
        self.ov_daily_progress.set(min(1.0, max(0.0, oran)))
        bar_col = theme.NEON_RED if k["aktif_gun_kalan"] < 0 else (theme.NEON_ORANGE if oran >= 0.8 else theme.NEON_TURQUOISE)
        self.ov_daily_progress.configure(progress_color=bar_col)

        proj = self.analysis.get("projection", {})
        end_bal = float(proj.get("tahmini_donem_sonu_bakiye", 0.0))
        if end_bal >= 0:
            self.ov_runway_lbl.configure(text=f"Dönem Sonu Tahmini: {theme.fmt_tl(end_bal)}", text_color=theme.NEON_GREEN)
        elif proj.get("sifirlanma_tarihi"):
            self.ov_runway_lbl.configure(
                text=f"Uyarı: {proj['sifirlanma_tarihi'].strftime('%d.%m')} sıfırlanma (-{theme.fmt_tl(proj['gereken_gunluk_kesinti'], decimals=0)}/g)",
                text_color=theme.NEON_RED,
            )
        else:
            self.ov_runway_lbl.configure(text=f"Dönem Sonu: {theme.fmt_tl(end_bal)}", text_color=theme.NEON_ORANGE)

        ddf = self.analysis["daily_df"]
        kk_lbl = KK_KEY_TO_LABEL.get(self.analysis["kk_mode"], "").replace("KK: ", "")
        sub_s = self.analysis["sub_summary"]
        borsa_in = bool(k["borsa_bakiyeye_dahil"])

        self.ov_dual_chart.set_builder(
            lambda fs, dpi: charts.build_dual_daily_figure(
                ddf, kk_mode_label=kk_lbl, sub_summary=sub_s,
                borsa_included=borsa_in, on_day_click=self._show_day_detail,
                figsize=fs, dpi=dpi,
            )
        )
        cf_df = core.compute_cashflow_series(self.analysis)
        self.ov_trend_chart.set_builder(
            lambda fs, dpi: charts.build_income_expense_figure(cf_df, show_net=True, figsize=fs, dpi=dpi)
        )
        cat_df = self.analysis["cat_summary"]
        self.ov_cat_chart.set_builder(
            lambda fs, dpi: charts.build_category_bar_figure(
                cat_df, selected_category="Tüm Kategoriler",
                on_category_click=self._jump_to_category_spend,
                max_categories=6, figsize=fs, dpi=dpi,
            )
        )

        if not ddf.empty:
            p_after = self.analysis["p_after"]
            target_d = p_after["gun"].max() if not p_after.empty else ddf.iloc[-1]["gun"]
            self._show_day_detail(target_d)

        self._populate_recent_overview_list()

    def _jump_to_category_spend(self, cat: str):
        self.selected_category_var.set(cat)
        self.tx_subview_var.set("Harcamalar")
        self.sidebar.select("transactions")
        self._switch_tx_subview()
        self._update_spending_page()

    def _populate_recent_overview_list(self):
        self._clear_container(self.ov_recent_list)
        if not self.analysis or self.analysis["p_df"].empty:
            ctk.CTkLabel(self.ov_recent_list, text="Bu dönemde işlem yok.", text_color=theme.TEXT_MUTED).pack(pady=8)
            return
        recent = self.analysis["p_df"].sort_values("dt", ascending=False).head(5)
        for _, r in recent.iterrows():
            row = ctk.CTkFrame(self.ov_recent_list, fg_color=theme.BG_SURFACE, corner_radius=8)
            row.pack(fill="x", pady=2)
            amt = float(r["tutar"])
            col = theme.NEON_TURQUOISE if amt > 0 else (theme.NEON_PURPLE if r["islem_turu"] == "YATIRIM" else theme.NEON_PINK)

            left = ctk.CTkFrame(row, fg_color="transparent")
            left.pack(side="left", fill="x", expand=True, padx=10, pady=5)
            ctk.CTkLabel(
                left, text=theme.truncate_text(str(r["aciklama"]), 28),
                font=theme.get_font(12), text_color=theme.TEXT_PRIMARY, anchor="w",
            ).pack(anchor="w")
            ctk.CTkLabel(
                left, text=f"{r['dt'].strftime('%d.%m')} · {r['kategori']}",
                font=theme.get_font(10), text_color=theme.TEXT_MUTED, anchor="w",
            ).pack(anchor="w")
            ctk.CTkLabel(
                row, text=theme.fmt_tl(amt, signed=True),
                font=theme.get_font(12, "bold"), text_color=col,
            ).pack(side="right", padx=10)

    def _show_day_detail(self, target_day):
        for item in self.day_tree.get_children():
            self.day_tree.delete(item)
        if not self.analysis:
            return
        p_after = self.analysis["p_after"]
        day_rows = p_after[p_after["gun"] == target_day]
        d_matches = self.analysis["daily_df"][self.analysis["daily_df"]["gun"] == target_day]
        if d_matches.empty:
            return
        d_info = d_matches.iloc[0]

        kk_note = f"  + KK: {theme.fmt_tl(d_info['kk_payi'], decimals=0)}" if d_info["kk_payi"] > 0 else ""
        self.day_detail_title.configure(
            text=f"{target_day.strftime('%d.%m.%Y')} Detayı  ·  Harcama: {theme.fmt_tl(d_info['net_harcama'])}{kk_note}  ({len(day_rows)} işlem)"
        )
        for idx, (_, r) in enumerate(day_rows.iterrows()):
            tid = int(r["parent_islem_id"] if "parent_islem_id" in r and pd.notna(r["parent_islem_id"]) else r["id"])
            iid = f"day-{tid}-{idx}"
            self.transaction_iid_map[iid] = tid
            self.day_tree.insert(
                "", "end", iid=iid, tags=self._row_tags(idx, r),
                values=(
                    r["dt"].strftime("%H:%M"), r["banka"],
                    TX_TYPE_DISPLAY.get(r["islem_turu"], r["islem_turu"]),
                    r["kategori"], theme.fmt_tl(r["tutar"], signed=True), r["aciklama"],
                ),
            )

    @staticmethod
    def _row_tags(idx: int, row) -> tuple:
        zebra = "even" if idx % 2 == 0 else "odd"
        if bool(row.get("haric_tut", False)):
            return (zebra, "excluded")
        tur = str(row.get("islem_turu", ""))
        amt = float(row.get("tutar", 0.0))
        if tur == "YATIRIM":
            return (zebra, "invest")
        if amt > 0:
            return (zebra, "income")
        if amt < 0:
            return (zebra, "expense")
        return (zebra,)

    def _sync_category_options(self):
        if self.cdf.empty:
            opts = ["Tüm Kategoriler"]
        else:
            ordered = self.analysis["cat_summary"]["kategori"].tolist() if self.analysis else []
            all_cats = sorted(set(str(c) for c in self.cdf["kategori"].dropna().unique()))
            opts = ["Tüm Kategoriler"] + ordered + [c for c in all_cats if c not in ordered]

        self.spend_cat_menu.configure(values=opts)
        if self.selected_category_var.get() not in opts:
            self.selected_category_var.set("Tüm Kategoriler")
        self.tx_cat_menu.configure(values=opts)
        if self.tx_category_var.get() not in opts:
            self.tx_category_var.set("Tüm Kategoriler")

    def _reset_tx_page_and_populate(self):
        self.tx_page = 0
        self._populate_transactions_table()

    def _tx_prev_page(self):
        if self.tx_page > 0:
            self.tx_page -= 1
            self._populate_transactions_table()

    def _tx_next_page(self):
        if self.tx_page + 1 < self.tx_total_pages:
            self.tx_page += 1
            self._populate_transactions_table()

    def on_reset_tx_filters(self):
        self.tx_search_var.set("")
        if hasattr(self, "tx_search_entry"):
            self.tx_search_entry.set_value("")
        self.tx_category_var.set("Tüm Kategoriler")
        self.tx_type_var.set("Tüm Türler")
        self.tx_sort_var.set(SPEND_SORT_OPTIONS[0])
        self._reset_tx_page_and_populate()

    def on_tx_column_click(self, col: str):
        cur = self.tx_sort_var.get()
        if col == "tutar":
            self.tx_sort_var.set("Tutar (Az → Yüksek)" if cur == "Tutar (Yüksek → Az)" else "Tutar (Yüksek → Az)")
        elif col == "tarih":
            self.tx_sort_var.set("Tarih (Eski → Yeni)" if cur == "Tarih (Yeni → Eski)" else "Tarih (Yeni → Eski)")
        elif col == "kategori":
            self.tx_sort_var.set("Kategori (A → Z)")
        else:
            return
        self._reset_tx_page_and_populate()

    def _populate_transactions_table(self):
        for iid in self.tx_tree.get_children():
            self.tx_tree.delete(iid)
        if self.cdf.empty:
            self.tx_summary_lbl.configure(text="0 işlem")
            self.tx_page_lbl.configure(text="Sayfa 1 / 1")
            return

        df = self.analysis["p_df"].copy() if (self.tx_scope_var.get() == "Seçili Dönem" and self.analysis) else self.cdf.copy()
        cat = self.tx_category_var.get()
        if cat and cat != "Tüm Kategoriler":
            df = df[df["kategori"] == cat]
        ttype = self.tx_type_var.get()
        if ttype and ttype != "Tüm Türler":
            df = df[df["islem_turu"] == ttype]
        q = core.tr_fold(self.tx_search_var.get().strip())
        if q and not df.empty:
            df = df[df.apply(lambda r: q in core.tr_fold(f"{r['banka']} {r['kategori']} {r['islem_turu']} {r['aciklama']}"), axis=1)]

        sm = self.tx_sort_var.get()
        if not df.empty:
            if sm == "Tarih (Yeni → Eski)":
                df = df.sort_values("dt", ascending=False)
            elif sm == "Tarih (Eski → Yeni)":
                df = df.sort_values("dt", ascending=True)
            elif sm == "Tutar (Yüksek → Az)":
                df = df.assign(_a=df["tutar"].abs()).sort_values(["_a", "dt"], ascending=[False, False])
            elif sm == "Tutar (Az → Yüksek)":
                df = df.assign(_a=df["tutar"].abs()).sort_values(["_a", "dt"], ascending=[True, False])
            elif sm == "Kategori (A → Z)":
                df = df.sort_values(["kategori", "dt"], ascending=[True, False])

        total_rows = len(df)
        in_sum = float(df[df["tutar"] > 0]["tutar"].sum()) if not df.empty else 0.0
        out_sum = float(-df[df["tutar"] < 0]["tutar"].sum()) if not df.empty else 0.0
        self.tx_summary_lbl.configure(text=f"{total_rows} işlem  ·  Giriş: +{theme.fmt_tl(in_sum)}  ·  Çıkış: -{theme.fmt_tl(out_sum)}")

        self.tx_total_pages = max(1, math.ceil(total_rows / self.tx_page_size))
        self.tx_page = min(self.tx_page, self.tx_total_pages - 1)
        start = self.tx_page * self.tx_page_size
        page_df = df.iloc[start : start + self.tx_page_size]

        self.tx_page_lbl.configure(text=f"Sayfa {self.tx_page + 1} / {self.tx_total_pages}")
        self.tx_prev_btn.configure(state="normal" if self.tx_page > 0 else "disabled")
        self.tx_next_btn.configure(state="normal" if self.tx_page + 1 < self.tx_total_pages else "disabled")

        for idx, (_, r) in enumerate(page_df.iterrows()):
            tid = int(r["parent_islem_id"] if "parent_islem_id" in r and pd.notna(r["parent_islem_id"]) else r["id"])
            iid = f"tx-{tid}-{start + idx}"
            self.transaction_iid_map[iid] = tid
            self.tx_tree.insert(
                "", "end", iid=iid, tags=self._row_tags(idx, r),
                values=(
                    r["dt"].strftime("%d.%m.%Y %H:%M"), r["aciklama"], r["kategori"],
                    TX_TYPE_DISPLAY.get(r["islem_turu"], r["islem_turu"]),
                    theme.fmt_tl(r["tutar"], signed=True), r["banka"],
                ),
            )

    def _update_spending_page(self):
        if not self.analysis:
            return
        self.sp_cat_chart.set_builder(
            lambda fs, dpi: charts.build_category_bar_figure(
                self.analysis["cat_summary"], selected_category=self.selected_category_var.get(),
                on_category_click=self.on_category_selected, max_categories=10, figsize=fs, dpi=dpi,
            )
        )
        self.sp_weekday_chart.set_builder(
            lambda fs, dpi: charts.build_weekday_figure(
                self.analysis["weekday_df"], wstats=self.analysis["weekday_stats"],
                fixed_limit=float(self.analysis["kpi"]["sabit_gunluk_limit"]), figsize=fs, dpi=dpi,
            )
        )
        self._populate_spend_table()
        self._populate_top_merchants()

    def on_category_selected(self, chosen_cat: str):
        self.selected_category_var.set(chosen_cat)
        self._update_spending_page()

    def on_reset_spend_filters(self):
        self.selected_category_var.set("Tüm Kategoriler")
        self.search_var.set("")
        if hasattr(self, "spend_search_entry"):
            self.spend_search_entry.set_value("")
        self._update_spending_page()

    def on_spend_column_click(self, col: str):
        cur = self.spend_sort_var.get()
        if col == "tutar":
            self.spend_sort_var.set("Tutar (Az → Yüksek)" if cur == "Tutar (Yüksek → Az)" else "Tutar (Yüksek → Az)")
        elif col == "tarih":
            self.spend_sort_var.set("Tarih (Eski → Yeni)" if cur == "Tarih (Yeni → Eski)" else "Tarih (Yeni → Eski)")
        elif col == "kategori":
            self.spend_sort_var.set("Kategori (A → Z)")
        else:
            return
        self._populate_spend_table()

    def _populate_spend_table(self):
        for iid in self.spend_tree.get_children():
            self.spend_tree.delete(iid)
        if not self.analysis:
            return
        df = self.analysis["spend_df"].copy()
        sel = self.selected_category_var.get()
        if sel and sel != "Tüm Kategoriler":
            df = df[df["kategori"] == sel]
        q_raw = self.search_var.get().strip()
        q = core.tr_fold(q_raw)
        if q and not df.empty:
            df = df[df.apply(lambda r: q in core.tr_fold(f"{r['banka']} {r['kategori']} {r['aciklama']}"), axis=1)]

        sm = self.spend_sort_var.get()
        if not df.empty:
            if sm == "Tarih (Yeni → Eski)":
                df = df.sort_values("dt", ascending=False)
            elif sm == "Tarih (Eski → Yeni)":
                df = df.sort_values("dt", ascending=True)
            elif sm == "Tutar (Yüksek → Az)":
                df = df.assign(_p=(df["tutar"] >= 0).astype(int), _a=df["tutar"].abs()).sort_values(["_p", "_a", "dt"], ascending=[True, False, False])
            elif sm == "Tutar (Az → Yüksek)":
                df = df.assign(_p=(df["tutar"] >= 0).astype(int), _a=df["tutar"].abs()).sort_values(["_p", "_a", "dt"], ascending=[True, True, False])
            elif sm == "Kategori (A → Z)":
                df = df.assign(_p=(df["tutar"] >= 0).astype(int), _a=df["tutar"].abs()).sort_values(["kategori", "_p", "_a"], ascending=[True, True, False])

        net_total = float(-df["tutar"].sum()) if not df.empty else 0.0
        self.spend_summary_lbl.configure(text=f"{sel} · {len(df)} işlem · Net: {theme.fmt_tl(net_total)}")
        if sel != "Tüm Kategoriler" or q_raw:
            self.spend_reset_btn.pack(side="right")
        else:
            self.spend_reset_btn.pack_forget()

        for idx, (_, r) in enumerate(df.iterrows()):
            tid = int(r["parent_islem_id"] if "parent_islem_id" in r and pd.notna(r["parent_islem_id"]) else r["id"])
            iid = f"spend-{tid}-{idx}"
            self.transaction_iid_map[iid] = tid
            self.spend_tree.insert(
                "", "end", iid=iid, tags=self._row_tags(idx, r),
                values=(r["dt"].strftime("%d.%m.%Y %H:%M"), r["banka"], r["kategori"], theme.fmt_tl(r["tutar"], signed=True), r["aciklama"]),
            )

    def _populate_top_merchants(self):
        for iid in self.merchant_tree.get_children():
            self.merchant_tree.delete(iid)
        if not self.analysis:
            return
        mdf = self.analysis["merchant_summary"]
        if mdf.empty:
            self.merchant_note_lbl.configure(text="İşyeri harcaması yok.")
            return
        if self.merchant_mode_var.get() == "Ziyaret Sayısı":
            top5 = mdf.sort_values(["ziyaret", "toplam"], ascending=[False, False]).head(5)
            self.merchant_note_lbl.configure(text="En sık uğradığınız 5 yer.")
        else:
            top5 = mdf.sort_values(["toplam", "ziyaret"], ascending=[False, False]).head(5)
            self.merchant_note_lbl.configure(text="Toplam en çok harcama yapılan 5 yer.")
        for rank, (_, r) in enumerate(top5.iterrows(), start=1):
            self.merchant_tree.insert(
                "", "end", tags=("even" if rank % 2 == 0 else "odd",),
                values=(f"{rank}.", r["isyeri"], f"{int(r['ziyaret'])}x", theme.fmt_tl(r["toplam"]), theme.fmt_tl(r["ortalama"])),
            )

    def _populate_friends_table(self):
        for iid in self.friends_tree.get_children():
            self.friends_tree.delete(iid)
        fs = self.analysis["friend_summary"]
        tg = float(fs["giden"].sum()) if not fs.empty else 0.0
        tl = float(fs["gelen"].sum()) if not fs.empty else 0.0
        tn = float(fs["net"].sum()) if not fs.empty else 0.0
        self.friend_kpis["kisi"].set_data(str(len(fs)), "Aktif kişi")
        self.friend_kpis["giden"].set_data(theme.fmt_tl(tg), "Toplam giden", value_color=theme.NEON_PINK)
        self.friend_kpis["gelen"].set_data(theme.fmt_tl(tl), "Toplam gelen", value_color=theme.NEON_GREEN)
        self.friend_kpis["net"].set_data(theme.fmt_tl(tn, signed=True), "Net fark", value_color=theme.NEON_TURQUOISE if tn >= 0 else theme.NEON_RED)
        for idx, (_, r) in enumerate(fs.iterrows()):
            net = float(r["net"])
            durum = "Bakiyede mevcut (çift eklenmez)" if net > 0 else ("Eşitlendi" if net == 0 else "Net harcamaya dahil")
            tag = ("even" if idx % 2 == 0 else "odd", "income" if net > 0 else ("expense" if net < 0 else "odd"))
            self.friends_tree.insert(
                "", "end", tags=tag,
                values=(r["kisi"], int(r["islem_sayisi"]), theme.fmt_tl(r["giden"]), theme.fmt_tl(r["gelen"]), theme.fmt_tl(net, signed=True), durum),
            )

    def _update_smart_page(self):
        self._clear_container(self.smart_insights_container)
        self._clear_container(self.smart_alerts_frame)
        if self.cdf.empty or not self.smart_forecast:
            for c in self.smart_kpi_cards.values():
                c.set_data("Veri yok", "Ekstre yükleyin")
            for lbl in self.smart_scen_labels.values():
                lbl.configure(text="Veri yok")
            self.smart_forecast_chart.set_builder(lambda fs, dpi: charts.build_forecast_scenarios_figure(pd.DataFrame(), figsize=fs, dpi=dpi))
            self.smart_method_lbl.configure(text="Tahmin için en az 15–30 günlük ekstre verisi önerilir.")
            return

        res = self.smart_forecast
        insights = core.compute_smart_insights(self.cdf, self.analysis, res, self.db)

        self.smart_kpi_cards["balance"].set_data(theme.fmt_tl(res["current_balance"]), "Son banka bakiyeleri")
        self.smart_kpi_cards["income"].set_data(theme.fmt_tl(res.get("expected_income", 0.0)), f"Ort: {theme.fmt_tl(res['income_monthly_avg'], decimals=0)}/ay", value_color=theme.NEON_GREEN)
        self.smart_kpi_cards["spend"].set_data(theme.fmt_tl(res.get("expected_spend", 0.0)), f"30g: {theme.fmt_tl(res['spend_daily_30'], decimals=0)}/g", value_color=theme.NEON_PINK)
        self.smart_kpi_cards["commitments"].set_data(theme.fmt_tl(res["commitments"]), "Abonelik + taksit", value_color=theme.NEON_ORANGE)
        eb = res["expected_balance"]
        self.smart_kpi_cards["expected"].set_data(theme.fmt_tl(eb), "30 gün sonu", value_color=theme.NEON_TURQUOISE if (eb is not None and eb >= 0) else theme.NEON_RED)

        self.smart_scen_labels["optimistic"].configure(text=theme.fmt_tl(res["optimistic_balance"]))
        self.smart_scen_labels["expected"].configure(text=theme.fmt_tl(res["expected_balance"]))
        self.smart_scen_labels["conservative"].configure(text=theme.fmt_tl(res["conservative_balance"]))

        top_cat, top_val = insights["top_category"]
        grow = insights["fastest_growing_category"]
        grow_txt = f"{grow['kategori']} ({theme.fmt_pct(grow['change_pct'], signed=True) if grow['change_pct'] is not None else 'Yeni'})" if grow else "Belirgin artış yok"
        sr_txt = theme.fmt_pct(insights["savings_rate"]) if insights["savings_rate"] is not None else "—"

        for k_txt, v_txt, col in [
            ("En Yüksek Kategori", f"{top_cat} ({theme.fmt_tl(top_val, decimals=0)})", theme.NEON_PINK),
            ("En Çok Artan", grow_txt, theme.NEON_ORANGE),
            ("Günlük Ortalama", f"{theme.fmt_tl(insights['daily_avg_spend'])} /g", theme.NEON_BLUE),
            ("Tasarruf Oranı", f"{sr_txt} ({theme.fmt_tl(insights['net_savings'], signed=True, decimals=0)})", theme.NEON_TURQUOISE),
        ]:
            row = ctk.CTkFrame(self.smart_insights_container, fg_color=theme.BG_SURFACE, corner_radius=8)
            row.pack(fill="x", pady=3)
            ctk.CTkLabel(row, text=k_txt, font=theme.get_font(12), text_color=theme.TEXT_SECONDARY).pack(side="left", padx=12, pady=7)
            ctk.CTkLabel(row, text=v_txt, font=theme.get_font(12, "bold"), text_color=col).pack(side="right", padx=12, pady=7)

        alerts = insights["smart_alerts"]
        if not alerts:
            ctk.CTkLabel(self.smart_alerts_frame, text="Kritik harcama uyarısı yok.", font=theme.get_font(12), text_color=theme.TEXT_MUTED).pack(anchor="w", pady=8)
        else:
            smap = {
                "danger": (theme.TINT_RED, theme.NEON_RED, "●"),
                "warning": (theme.TINT_ORANGE, theme.NEON_ORANGE, "▲"),
                "success": (theme.TINT_GREEN, theme.NEON_GREEN, "✓"),
                "info": (theme.TINT_BLUE, theme.NEON_BLUE, "i"),
            }
            for al in alerts:
                bg, fg, ic = smap.get(al["level"], (theme.BG_SURFACE, theme.TEXT_SECONDARY, "•"))
                pill = ctk.CTkFrame(self.smart_alerts_frame, fg_color=bg, corner_radius=8)
                pill.pack(fill="x", pady=3)
                ctk.CTkLabel(pill, text=f"{ic}  {al['text']}", font=theme.get_font(12), text_color=fg, justify="left", anchor="w", wraplength=460).pack(fill="x", padx=12, pady=8)

        self.smart_method_lbl.configure(text=insights["reliability_note"])
        tl_df = core.build_forecast_timeline(self.cdf, res, history_days=30)
        self.smart_forecast_chart.set_builder(lambda fs, dpi: charts.build_forecast_scenarios_figure(tl_df, figsize=fs, dpi=dpi))

    def _populate_subs_tab(self):
        period_key = self._get_active_period_key()
        subs = self.db.get_subscriptions_for_period(period_key)
        installments = self.db.get_installments_for_period(period_key)

        if self.analysis:
            ss = self.analysis["sub_summary"]
            rem_days = self.analysis["kpi"]["kalan_gun"]
        else:
            ss = core.summarize_subscriptions(subs, 0.0, 30, 0.0, 30, installments=installments)
            rem_days = 30

        self._clear_container(self.subscription_warning_panel)
        if self.subscription_warnings:
            self.subscription_warning_panel.grid()
            for w in self.subscription_warnings:
                row = ctk.CTkFrame(self.subscription_warning_panel, fg_color="transparent")
                row.pack(fill="x", padx=12, pady=8)
                ctk.CTkLabel(
                    row, text=f"⚠ Fiyat Artışı: {w['ad']} {theme.fmt_tl(w['kayitli_tutar'])} → {theme.fmt_tl(w['gercek_tutar'])}",
                    font=theme.get_font(12, "bold"), text_color=theme.NEON_ORANGE,
                ).pack(side="left")
                ui.make_primary_button(row, "Güncelle", lambda warn=w: self.on_update_subscription_price(warn), width=96, height=28).pack(side="right")
        else:
            self.subscription_warning_panel.grid_remove()

        self._clear_container(self.forecast_frame)
        forecast = core.forecast_upcoming_commitments(self.db, 3)
        for i in range(3):
            self.forecast_frame.grid_columnconfigure(i, weight=1, uniform="fc3")
        for idx, m in enumerate(forecast):
            pill = ctk.CTkFrame(self.forecast_frame, fg_color=theme.BG_SURFACE, corner_radius=10)
            pill.grid(row=0, column=idx, sticky="nsew", padx=4)
            ctk.CTkLabel(pill, text=m["ay"], font=theme.get_font(11), text_color=theme.TEXT_MUTED).pack(anchor="w", padx=12, pady=(8, 1))
            ctk.CTkLabel(pill, text=theme.fmt_tl(m["toplam"]), font=theme.get_font(15, "bold"), text_color=theme.NEON_TURQUOISE).pack(anchor="w", padx=12)
            ctk.CTkLabel(pill, text=f"Ü: {theme.fmt_tl(m['uyelik'], decimals=0)} · T: {theme.fmt_tl(m['taksit'], decimals=0)}", font=theme.get_font(10), text_color=theme.TEXT_MUTED).pack(anchor="w", padx=12, pady=(1, 8))

        self._clear_container(self.calendar_timeline_frame)
        cal_items = [{"gun": s["odeme_gunu"], "ad": s["ad"], "tutar": s["tutar"], "tur": "Abonelik", "odendi": s["odendi"]} for s in subs]
        for inst in installments:
            if not inst["bitti"]:
                cal_items.append({"gun": inst["odeme_gunu"], "ad": inst["ad"], "tutar": inst["taksit_tutari"], "tur": f"Taksit {inst['odenen_adet']}/{inst['toplam_taksit']}", "odendi": inst["odendi"]})
        cal_items.sort(key=lambda x: (x["odendi"], x["gun"], x["ad"]))

        if not cal_items:
            ctk.CTkLabel(self.calendar_timeline_frame, text="Yaklaşan sabit ödeme yok.", font=theme.get_font(12), text_color=theme.TEXT_MUTED).pack(anchor="w", pady=4)
        else:
            for i in range(4):
                self.calendar_timeline_frame.grid_columnconfigure(i, weight=1, uniform="cal")
            for idx, item in enumerate(cal_items):
                c = ctk.CTkFrame(self.calendar_timeline_frame, fg_color=theme.TINT_GREEN if item["odendi"] else theme.BG_SURFACE, corner_radius=10)
                c.grid(row=idx // 4, column=idx % 4, sticky="nsew", padx=4, pady=4)
                top = ctk.CTkFrame(c, fg_color="transparent")
                top.pack(fill="x", padx=10, pady=(7, 1))
                ctk.CTkLabel(top, text=f"Gün {item['gun']}", font=theme.get_font(10, "bold"), text_color=theme.TEXT_SECONDARY).pack(side="left")
                ctk.CTkLabel(top, text="Ödendi" if item["odendi"] else "Bekliyor", font=theme.get_font(10, "bold"), text_color=theme.NEON_GREEN if item["odendi"] else theme.NEON_ORANGE).pack(side="right")
                ctk.CTkLabel(c, text=theme.truncate_text(item["ad"], 22), font=theme.get_font(12, "bold"), text_color=theme.TEXT_PRIMARY, anchor="w").pack(fill="x", padx=10)
                ctk.CTkLabel(c, text=f"{theme.fmt_tl(item['tutar'])} · {item['tur']}", font=theme.get_font(11), text_color=theme.TEXT_SECONDARY, anchor="w").pack(fill="x", padx=10, pady=(1, 7))

        self._clear_container(self.subs_list_frame)
        if self.plan_subview_var.get() == "Taksitler":
            self.mgmt_card.title_lbl.configure(text="Taksitli Harcamalar")
            self.sub_form_box.pack_forget()
            self.installment_form_box.pack(fill="x", before=self.subs_list_frame)
            self.sub_cards["toplam"].set_data(theme.fmt_tl(ss["toplam_taksit"]), "Dönem taksit yükü", value_color=theme.NEON_PURPLE)
            self.sub_cards["odenen"].set_data(theme.fmt_tl(ss["odenen_taksit"]), "Ödenen", value_color=theme.NEON_GREEN)
            self.sub_cards["kalan"].set_data(theme.fmt_tl(ss["odenmemis_taksit"]), "Bekleyen", value_color=theme.NEON_PINK)
            self.sub_cards["sonrasi_limit"].set_data(theme.fmt_tl(sum(i["kalan_borc"] for i in installments)), "Toplam kalan borç", value_color=theme.NEON_ORANGE)

            if not installments:
                ctk.CTkLabel(self.subs_list_frame, text="Henüz taksit eklemediniz.", font=theme.get_font(12), text_color=theme.TEXT_MUTED).pack(pady=16)
                return
            for inst in installments:
                row = ctk.CTkFrame(self.subs_list_frame, fg_color=theme.TINT_GREEN if inst["odendi"] else theme.BG_SURFACE, corner_radius=10)
                row.pack(fill="x", pady=3)
                var = tk.BooleanVar(value=inst["odendi"])
                ctk.CTkCheckBox(row, text="Ödendi" if inst["odendi"] else "Bekliyor", variable=var, width=90, fg_color=theme.NEON_GREEN, text_color=theme.NEON_GREEN if inst["odendi"] else theme.NEON_ORANGE, font=theme.get_font(12, "bold"), command=lambda iid=inst["id"], v=var: self.on_toggle_installment(iid, v)).pack(side="left", padx=10, pady=8)
                ctk.CTkLabel(row, text=inst["ad"], font=theme.get_font(12, "bold"), text_color=theme.TEXT_PRIMARY).pack(side="left", padx=(0, 8))
                pb = ctk.CTkProgressBar(row, width=96, height=8, progress_color=theme.NEON_PURPLE, fg_color=theme.CARD_ELEVATED)
                pb.set(min(1.0, inst["odenen_adet"] / max(1, inst["toplam_taksit"])))
                pb.pack(side="left", padx=6)
                ctk.CTkLabel(row, text=f"{inst['odenen_adet']}/{inst['toplam_taksit']} · Gün {inst['odeme_gunu']}", font=theme.get_font(11), text_color=theme.TEXT_MUTED).pack(side="left", padx=6)
                ui.make_danger_button(row, "Sil", lambda i=inst: self.on_delete_installment(i), width=46, height=26).pack(side="right", padx=(4, 10))
                ui.make_secondary_button(row, "Düzenle", lambda i=inst: self.on_edit_installment(i), width=66, height=26).pack(side="right", padx=4)
                ctk.CTkLabel(row, text=f"{theme.fmt_tl(inst['taksit_tutari'])}/ay", font=theme.get_font(12, "bold"), text_color=theme.NEON_ORANGE).pack(side="right", padx=10)
            return

        self.mgmt_card.title_lbl.configure(text="Sabit Abonelikler")
        self.installment_form_box.pack_forget()
        self.sub_form_box.pack(fill="x", before=self.subs_list_frame)
        self.sub_cards["toplam"].set_data(theme.fmt_tl(ss["toplam_uyelik"]), f"{ss['toplam_adet']} abonelik")
        self.sub_cards["odenen"].set_data(theme.fmt_tl(ss["odenen_uyelik"]), f"{ss['odenen_adet']} ödendi", value_color=theme.NEON_GREEN)
        self.sub_cards["kalan"].set_data(theme.fmt_tl(ss["odenmemis_uyelik"]), f"{ss['odenmemis_adet']} bekliyor", value_color=theme.NEON_PINK)
        self.sub_cards["sonrasi_limit"].set_data(
            f"{theme.fmt_tl(ss['sabitler_sonrasi_gunluk_limit'])} /g" if self.analysis else "—",
            f"Kalan: {theme.fmt_tl(ss['sabitler_sonrasi_bakiye'], decimals=0)} ({rem_days}g)" if self.analysis else "Ekstre bekleniyor",
            value_color=theme.NEON_TURQUOISE,
        )

        if not subs:
            ctk.CTkLabel(self.subs_list_frame, text="Henüz abonelik eklemediniz.", font=theme.get_font(12), text_color=theme.TEXT_MUTED).pack(pady=16)
            return
        for s in subs:
            paid = s["odendi"]
            row = ctk.CTkFrame(self.subs_list_frame, fg_color=theme.TINT_GREEN if paid else theme.BG_SURFACE, corner_radius=10)
            row.pack(fill="x", pady=3)
            var = tk.BooleanVar(value=paid)
            ctk.CTkCheckBox(row, text="Ödendi" if paid else "Bekliyor", variable=var, width=90, fg_color=theme.NEON_GREEN, text_color=theme.NEON_GREEN if paid else theme.NEON_ORANGE, font=theme.get_font(12, "bold"), command=lambda sid=s["id"], v=var: self.on_toggle_subscription(sid, v)).pack(side="left", padx=10, pady=8)
            ctk.CTkLabel(row, text=s["ad"], font=theme.get_font(12, "bold"), text_color=theme.TEXT_SECONDARY if paid else theme.TEXT_PRIMARY).pack(side="left", padx=(0, 8))
            ctk.CTkLabel(row, text=f"Gün {s['odeme_gunu']}", font=theme.get_font(11), text_color=theme.TEXT_MUTED).pack(side="left", padx=(0, 8))
            if s["notlar"]:
                ctk.CTkLabel(row, text=s["notlar"], font=theme.get_font(11), text_color=theme.TEXT_MUTED).pack(side="left", padx=(0, 8))
            ui.make_danger_button(row, "Sil", lambda sub=s: self.on_delete_subscription(sub), width=46, height=26).pack(side="right", padx=(4, 10))
            ui.make_secondary_button(row, "Düzenle", lambda sub=s: self.on_edit_subscription(sub), width=66, height=26).pack(side="right", padx=4)
            ctk.CTkLabel(row, text=theme.fmt_tl(s["tutar"]), font=theme.get_font(13, "bold"), text_color=theme.NEON_GREEN if paid else theme.NEON_PINK).pack(side="right", padx=12)

    def _update_goals_page(self):
        self._update_goal_card()
        if not self.analysis:
            return
        self.goal_runway_chart.set_builder(
            lambda fs, dpi: charts.build_runway_projection_figure(
                self.analysis.get("projection", {}).get("projection_df"),
                target_day=self.analysis["period"].get("end_date"),
                figsize=fs, dpi=dpi,
            )
        )

    def _update_goal_card(self):
        gs = self.analysis["goal_status"] if self.analysis else core.compute_goal_status(
            self.cfg.get("hedef_kumbara", core.DEFAULT_CONFIG["hedef_kumbara"]), 0.0, 0.0, 0.0
        )
        self.goal_title_lbl.configure(text=f"Hedef Kumbara · {gs['ad']}")
        self.goal_progress.set(min(1.0, max(0.0, gs["oran"])))
        col = theme.NEON_GREEN if gs["oran"] >= 1.0 else (theme.NEON_TURQUOISE if gs["oran"] >= 0.6 else theme.NEON_PURPLE)
        self.goal_progress.configure(progress_color=col)
        self.goal_pct_lbl.configure(text=f"%{gs['yuzde']:.1f}", text_color=col)
        eta = f" · ~{gs['tahmini_donem']} dönem" if gs["tahmini_donem"] is not None else ""
        self.goal_detail_lbl.configure(text=f"Biriken: {theme.fmt_tl(gs['mevcut'])} / {theme.fmt_tl(gs['hedef_tutar'])}  ·  Kalan: {theme.fmt_tl(gs['kalan'])}{eta}")

    def _update_investments_page(self):
        for iid in self.inv_tree.get_children():
            self.inv_tree.delete(iid)
        if not self.analysis:
            return
        k = self.analysis["kpi"]
        inv_df = self.analysis["inv_df"].sort_values("dt", ascending=False)
        self.inv_kpis["period_net"].set_data(theme.fmt_tl(k["toplam_yatirim"]), f"{len(inv_df)} işlem", value_color=theme.NEON_PURPLE)
        self.inv_kpis["all_net"].set_data(theme.fmt_tl(k["tum_donem_net_yatirim"]), "Kümülatif net")
        self.inv_kpis["inflow"].set_data(theme.fmt_tl(k["yatirilan_toplam"]), "Yatırılan", value_color=theme.NEON_GREEN)
        self.inv_kpis["outflow"].set_data(theme.fmt_tl(k["cekilen_toplam"]), "Çekilen", value_color=theme.NEON_ORANGE)
        for idx, (_, r) in enumerate(inv_df.iterrows()):
            w = float(r["tutar"]) > 0
            self.inv_tree.insert(
                "", "end", tags=("even" if idx % 2 == 0 else "odd", "warning" if w else "invest"),
                values=(r["dt"].strftime("%d.%m.%Y %H:%M"), r["banka"], "Çekim (-)" if w else "Yatırım (+)",
                        f"-{theme.fmt_tl(r['tutar'])}" if w else f"+{theme.fmt_tl(abs(r['tutar']))}", r["aciklama"]),
            )
        self._draw_investment_charts()

    def _draw_investment_charts(self):
        meta = core.compute_investment_timeline(self.cdf)
        if self.inv_dist_mode_var.get() == "Yatırım Kanalı":
            ddf, lcol, title = meta["by_channel"], "kanal", "Yatırım Kanalına Göre"
        else:
            ddf, lcol, title = meta["by_bank"], "banka", "Bankaya Göre"
        self.inv_dist_chart.set_builder(lambda fs, dpi: charts.build_investment_distribution_figure(ddf, lcol, "net_tutar", title, figsize=fs, dpi=dpi))
        self.inv_time_chart.set_builder(lambda fs, dpi: charts.build_investment_timeline_figure(meta["timeline"], figsize=fs, dpi=dpi))

    def _update_accounts_page(self):
        self._clear_container(self.bank_cards_container)
        self._clear_container(self.kk_cards_container)
        bcards = core.get_bank_account_cards(self.cdf)
        if not bcards:
            ctk.CTkLabel(self.bank_cards_container, text="Yüklü banka hesabı yok.", font=theme.get_font(12), text_color=theme.TEXT_MUTED).pack(anchor="w", pady=8)
        else:
            for i in range(3):
                self.bank_cards_container.grid_columnconfigure(i, weight=1, uniform="bc")
            for idx, b in enumerate(bcards):
                c = ctk.CTkFrame(self.bank_cards_container, fg_color=theme.BG_SURFACE, corner_radius=12)
                c.grid(row=idx // 3, column=idx % 3, sticky="nsew", padx=5, pady=5)
                top = ctk.CTkFrame(c, fg_color="transparent")
                top.pack(fill="x", padx=14, pady=(12, 2))
                ctk.CTkLabel(top, text=b["banka"], font=theme.get_font(13, "bold"), text_color=theme.TEXT_PRIMARY).pack(side="left")
                ui.make_danger_button(top, "Sil", lambda bn=b["banka"]: self.on_delete_bank(bn), width=42, height=24).pack(side="right")
                ctk.CTkLabel(c, text=theme.fmt_tl(b["bakiye"]), font=theme.get_font(20, "bold"), text_color=theme.NEON_BLUE, anchor="w").pack(fill="x", padx=14, pady=(2, 4))
                ctk.CTkLabel(c, text=f"Son: {b['son_tarih']} · {b['islem_sayisi']} işlem", font=theme.get_font(11), text_color=theme.TEXT_MUTED, anchor="w").pack(fill="x", padx=14, pady=(0, 12))

        period = self.periods[self.selected_period_idx] if self.periods else None
        kks = core.get_credit_card_summary(self.cdf, period)
        if not kks["kartlar"]:
            ctk.CTkLabel(self.kk_cards_container, text="Ekstrelerde kredi kartı ödemesi tespit edilmedi.", font=theme.get_font(12), text_color=theme.TEXT_MUTED).pack(anchor="w", pady=8)
        else:
            for i in range(3):
                self.kk_cards_container.grid_columnconfigure(i, weight=1, uniform="kc")
            for idx, kinfo in enumerate(kks["kartlar"]):
                c = ctk.CTkFrame(self.kk_cards_container, fg_color=theme.BG_SURFACE, corner_radius=12)
                c.grid(row=idx // 3, column=idx % 3, sticky="nsew", padx=5, pady=5)
                ctk.CTkLabel(c, text=kinfo["kart_adi"], font=theme.get_font(13, "bold"), text_color=theme.TEXT_PRIMARY, anchor="w").pack(fill="x", padx=14, pady=(12, 2))
                ctk.CTkLabel(c, text=theme.fmt_tl(kinfo["donem_odeme"]), font=theme.get_font(19, "bold"), text_color=theme.NEON_PURPLE, anchor="w").pack(fill="x", padx=14, pady=(2, 4))
                ctk.CTkLabel(c, text=f"Son ödeme: {kinfo['son_odeme_tarihi']} · Toplam: {theme.fmt_tl(kinfo['toplam_odeme'], decimals=0)}", font=theme.get_font(11), text_color=theme.TEXT_MUTED, anchor="w").pack(fill="x", padx=14, pady=(0, 12))

    # =========================================================================
    # FILE IMPORT (BOTH MODAL & DIRECT 1-CLICK) + CRUD EVENTS
    # =========================================================================
    def open_import_dialog(self):
        ui.ImportStatementDialog(
            self,
            banks=self.cfg["bankalar"],
            default_bank=self.upload_bank_var.get(),
            on_import=self._handle_file_import,
        )

    def on_direct_upload_file(self):
        bank = self.upload_bank_var.get()
        filepath = filedialog.askopenfilename(
            parent=self,
            title=f"{bank} Hesap Hareketleri Seç",
            filetypes=[("Banka Ekstreleri", "*.csv *.xlsx *.xls"), ("Tüm Dosyalar", "*.*")],
        )
        if filepath:
            self._handle_file_import(filepath, bank)

    def _handle_file_import(self, filepath: str, bank_name: str):
        self.upload_bank_var.set(bank_name)
        try:
            df = core.parse_bank_file(filepath, bank_name)
            added, skipped = self.db.insert_dataframe(df)
            messagebox.showinfo(
                "Aktarım Tamamlandı",
                f"{bank_name} dosyası işlendi.\n\nYeni eklenen işlem: {added}\nMükerrer (atlanan): {skipped}",
                parent=self,
            )
            self.refresh_all()
        except Exception as exc:
            messagebox.showerror("Dosya Okuma Hatası", f"Dosya okunamadı:\n{exc}", parent=self)

    def on_period_changed(self, chosen_label: str):
        for i, p in enumerate(self.periods):
            if p["label"] == chosen_label:
                self.selected_period_idx = i
                break
        self.refresh_analysis_only()

    def on_delete_bank(self, bank_name: str):
        if messagebox.askyesno("Banka Verisini Sil", f"'{bank_name}' bankasına ait tüm işlemler silinsin mi?", parent=self):
            self.db.delete_bank(bank_name)
            if self.current_bank_filter.get() == bank_name:
                self.current_bank_filter.set("Tüm Bankalar")
            self.refresh_all()

    def on_clear_simulator(self):
        self.sim_amount_var.set("")
        if hasattr(self, "ov_sim_entry"):
            self.ov_sim_entry.set_value("")
        self._update_simulator()

    def _update_simulator(self):
        if not self.analysis:
            self.sim_result_lbl.configure(text="Simülasyon için ekstre yükleyin.", text_color=theme.TEXT_MUTED)
            return
        raw = self.sim_amount_var.get().strip()
        if not raw:
            self.sim_result_lbl.configure(text="Tutar yazın (örn. 2000) → yeni günlük limit hesaplansın.", text_color=theme.TEXT_MUTED)
            return
        try:
            sim_spend = abs(core.parse_tr_number(raw))
        except Exception:
            self.sim_result_lbl.configure(text="Geçerli bir tutar yazın.", text_color=theme.NEON_RED)
            return
        if sim_spend <= 0:
            self.sim_result_lbl.configure(text="0 TL'den büyük tutar yazın.", text_color=theme.TEXT_MUTED)
            return

        k = self.analysis["kpi"]
        rem = max(1, int(k["kalan_gun"]))
        new_bal = float(k["guncel_bakiye"]) - sim_spend
        new_lim = new_bal / rem
        diff = new_lim - float(k["yeni_dinamik_limit"])
        lines = [f"Yeni Limit: {theme.fmt_tl(new_lim)}/g ({theme.fmt_tl(diff, signed=True, decimals=0)}/g · {rem}g)", f"Kalan Bakiye: {theme.fmt_tl(new_bal)}"]
        comm = float(k["odenmemis_uyelik"]) + float(k.get("odenmemis_taksit", 0.0))
        if comm > 0:
            lines.append(f"Sabitler Sonrası: {theme.fmt_tl((new_bal - comm) / rem)}/g")
        col = theme.NEON_RED if new_bal < 0 else (theme.NEON_ORANGE if new_lim < k["sabit_gunluk_limit"] * 0.65 else theme.NEON_TURQUOISE)
        if new_bal < 0:
            lines.insert(0, "UYARI: Bakiye eksiye düşüyor!")
        self.sim_result_lbl.configure(text="\n".join(lines), text_color=col)

    def on_save_goal(self):
        ad = self.goal_name_var.get().strip() or "Hedef Kumbara"
        try:
            hedef = core.parse_tr_number(self.goal_target_var.get())
            if hedef <= 0:
                raise ValueError("Hedef 0'dan büyük olmalı.")
            bas = max(0.0, core.parse_tr_number(self.goal_start_var.get() or "0"))
        except Exception as exc:
            messagebox.showerror("Hatalı Giriş", str(exc), parent=self)
            return
        self.cfg["hedef_kumbara"] = {"ad": ad, "hedef_tutar": round(hedef, 2), "baslangic_birikim": round(bas, 2), "kaynak": GOAL_LABEL_TO_KEY.get(self.goal_source_var.get(), "tum_yatirimlar")}
        core.save_config(self.cfg)
        self.refresh_analysis_only() if self.periods else self._update_goal_card()

    def on_save_subscription(self):
        ad = self.sub_name_field.get_value().strip()
        if not ad:
            messagebox.showwarning("Eksik Bilgi", "Üyelik adı yazın (örn: Spotify).", parent=self)
            return
        try:
            tutar_raw = self.sub_amount_field.get_value().strip()
            if not tutar_raw:
                raise ValueError("Lütfen geçerli bir tutar yazın (örn: 55).")
            tutar = core.parse_tr_number(tutar_raw)
            gun = int(self.sub_day_field.get_value().strip() or "1")
            if tutar <= 0 or gun < 1 or gun > 31:
                raise ValueError("Tutar 0'dan büyük, ödeme günü 1–31 arasında olmalı.")
        except Exception as exc:
            messagebox.showerror("Hatalı Giriş", str(exc), parent=self)
            return
        notlar = self.sub_note_field.get_value().strip()
        match_kw = self.sub_match_field.get_value().strip()
        if self.editing_sub_id is None:
            self.db.add_subscription(ad, tutar, gun, notlar, match_kw)
        else:
            self.db.update_subscription(self.editing_sub_id, ad, tutar, gun, notlar, match_kw)
        self.on_cancel_sub_edit()
        self._refresh_after_subscription_change()

    def on_edit_subscription(self, sub: dict):
        self.editing_sub_id = sub["id"]
        tutar_str = f"{sub['tutar']:.2f}".replace(".", ",")
        self.sub_name_var.set(sub["ad"])
        self.sub_amount_var.set(tutar_str)
        self.sub_day_var.set(str(sub["odeme_gunu"]))
        self.sub_note_var.set(sub["notlar"])
        self.sub_match_var.set(sub.get("eslestirme_kelimeleri", ""))
        self.sub_name_field.set_value(sub["ad"])
        self.sub_amount_field.set_value(tutar_str)
        self.sub_day_field.set_value(str(sub["odeme_gunu"]))
        self.sub_note_field.set_value(sub["notlar"])
        self.sub_match_field.set_value(sub.get("eslestirme_kelimeleri", ""))
        self.sub_save_btn.configure(text="Kaydet", fg_color=theme.NEON_ORANGE, hover_color=theme.HOVER_ORANGE)
        self.sub_cancel_btn.pack(side="left")

    def on_cancel_sub_edit(self):
        self.editing_sub_id = None
        for v in (self.sub_name_var, self.sub_amount_var, self.sub_day_var, self.sub_note_var, self.sub_match_var):
            v.set("")
        for fld in (self.sub_name_field, self.sub_amount_field, self.sub_day_field, self.sub_note_field, self.sub_match_field):
            fld.set_value("")
        self.sub_save_btn.configure(text="+ Ekle", fg_color=theme.NEON_TURQUOISE, hover_color=theme.HOVER_TURQUOISE)
        self.sub_cancel_btn.pack_forget()

    def on_toggle_subscription(self, sub_id: int, var: tk.BooleanVar):
        self.db.set_subscription_paid(sub_id, self._get_active_period_key(), bool(var.get()))
        self._refresh_after_subscription_change()

    def on_update_subscription_price(self, warning: dict):
        sub_id = int(warning["uyelik_id"])
        sub = next((s for s in self.db.get_subscriptions_for_period(self._get_active_period_key()) if s["id"] == sub_id), None)
        if sub:
            self.db.update_subscription(sub_id, sub["ad"], float(warning["gercek_tutar"]), sub["odeme_gunu"], sub["notlar"], sub.get("eslestirme_kelimeleri", ""))
        self.subscription_warnings = [w for w in self.subscription_warnings if w["uyelik_id"] != sub_id]
        self._refresh_after_subscription_change()

    def on_delete_subscription(self, sub: dict):
        if messagebox.askyesno("Üyeliği Sil", f"'{sub['ad']}' silinsin mi?", parent=self):
            self.db.delete_subscription(sub["id"])
            if self.editing_sub_id == sub["id"]:
                self.on_cancel_sub_edit()
            self._refresh_after_subscription_change()

    def _update_installment_monthly(self):
        try:
            tot_raw = self.inst_total_field.get_value().strip()
            cnt_raw = self.inst_count_field.get_value().strip()
            if not tot_raw or not cnt_raw:
                return
            tot = core.parse_tr_number(tot_raw)
            cnt = int(cnt_raw)
            if tot > 0 and cnt > 0:
                monthly_txt = f"{tot / cnt:.2f}".replace(".", ",")
                self.installment_monthly_var.set(monthly_txt)
                self.inst_monthly_field.set_value(monthly_txt)
        except Exception:
            pass

    def on_save_installment(self):
        ad = self.inst_name_field.get_value().strip()
        if not ad:
            messagebox.showwarning("Eksik Bilgi", "Taksit adı yazın (örn: Hepsiburada Nemlendirici).", parent=self)
            return
        try:
            tot_raw = self.inst_total_field.get_value().strip()
            cnt_raw = self.inst_count_field.get_value().strip()
            if not tot_raw or not cnt_raw:
                raise ValueError("Lütfen Toplam (TL) ve Taksit (Ay) alanlarını doldurun (örn: 600 ve 3).")
            tot = core.parse_tr_number(tot_raw)
            cnt = int(cnt_raw)
            mon_raw = self.inst_monthly_field.get_value().strip()
            mon = core.parse_tr_number(mon_raw) if mon_raw else round(tot / cnt, 2)
            st = int(self.inst_start_field.get_value().strip() or "1")
            day = int(self.inst_day_field.get_value().strip() or "1")
            if tot <= 0 or mon <= 0 or cnt < 1 or st < 1 or st > cnt or day < 1 or day > 31:
                raise ValueError("Toplam/aylık > 0, başlangıç 1 ile taksit sayısı arasında, gün 1–31 olmalı.")
        except Exception as exc:
            messagebox.showerror("Hatalı Giriş", str(exc), parent=self)
            return
        note = self.inst_note_field.get_value().strip()
        if self.editing_installment_id is None:
            self.db.add_installment(ad, tot, mon, cnt, st, day, note)
        else:
            self.db.update_installment(self.editing_installment_id, ad, tot, mon, cnt, st, day, note)
        self.on_cancel_installment_edit()
        self._refresh_after_subscription_change()

    def on_edit_installment(self, inst: dict):
        self.editing_installment_id = inst["id"]
        tot_s = f"{inst['toplam_tutar']:.2f}".replace(".", ",")
        mon_s = f"{inst['taksit_tutari']:.2f}".replace(".", ",")
        self.installment_name_var.set(inst["ad"])
        self.installment_total_var.set(tot_s)
        self.installment_monthly_var.set(mon_s)
        self.installment_count_var.set(str(inst["toplam_taksit"]))
        self.installment_start_var.set(str(inst["baslangic_taksit_no"]))
        self.installment_day_var.set(str(inst["odeme_gunu"]))
        self.installment_note_var.set(inst["kart_not"])
        self.inst_name_field.set_value(inst["ad"])
        self.inst_total_field.set_value(tot_s)
        self.inst_monthly_field.set_value(mon_s)
        self.inst_count_field.set_value(str(inst["toplam_taksit"]))
        self.inst_start_field.set_value(str(inst["baslangic_taksit_no"]))
        self.inst_day_field.set_value(str(inst["odeme_gunu"]))
        self.inst_note_field.set_value(inst["kart_not"])
        self.installment_save_btn.configure(text="Kaydet", fg_color=theme.NEON_ORANGE, hover_color=theme.HOVER_ORANGE)
        self.installment_cancel_btn.pack(side="left")

    def on_cancel_installment_edit(self):
        self.editing_installment_id = None
        for v in (
            self.installment_name_var, self.installment_total_var, self.installment_monthly_var,
            self.installment_count_var, self.installment_start_var, self.installment_day_var, self.installment_note_var,
        ):
            v.set("")
        for fld in (
            self.inst_name_field, self.inst_total_field, self.inst_monthly_field,
            self.inst_count_field, self.inst_start_field, self.inst_day_field, self.inst_note_field,
        ):
            fld.set_value("")
        self.installment_save_btn.configure(text="+ Ekle", fg_color=theme.NEON_PURPLE, hover_color=theme.HOVER_PURPLE)
        self.installment_cancel_btn.pack_forget()

    def on_toggle_installment(self, iid: int, var: tk.BooleanVar):
        self.db.set_installment_paid(iid, self._get_active_period_key(), bool(var.get()))
        self._refresh_after_subscription_change()

    def on_delete_installment(self, inst: dict):
        if messagebox.askyesno("Taksiti Sil", f"'{inst['ad']}' silinsin mi?", parent=self):
            self.db.delete_installment(inst["id"])
            self._refresh_after_subscription_change()

    def _refresh_after_subscription_change(self):
        self.refresh_analysis_only() if self.periods else self._populate_subs_tab()

    def on_save_settings(self):
        try:
            split_clean = lambda s: [x.strip() for x in s.split(",") if x.strip()]
            dt_cfg = self.cfg["donem_tetikleyici"]
            dt_cfg["donem_modu"] = PERIOD_LABEL_TO_KEY.get(self.cfg_period_mode.get(), "pencereli_gelir")
            dt_cfg["min_aylik_tutar"] = core.parse_tr_number(self.cfg_min_tutar.get())
            dt_cfg["birlestirme_pencere_gun"] = max(0, int(self.cfg_window_days.get().strip() or "5"))
            dt_cfg["varsayilan_hedef_gun"] = min(31, max(1, int(self.cfg_hedef_gun.get())))
            dt_cfg["devreden_bakiye_hedefe_dahil"] = bool(self.cfg_devreden_dahil.get())
            dt_cfg["gonderici_filtresi_aktif"] = bool(self.cfg_gond_aktif.get())
            dt_cfg["gonderici_filtreleri"] = split_clean(self.cfg_gondericiler.get())
            self.cfg["kendi_isimlerim"] = split_clean(self.cfg_kendi.get())
            self.cfg["yatirim_anahtar_kelimeleri"] = split_clean(self.cfg_yatirim.get())
            self.cfg["kredi_karti_anahtar_kelimeleri"] = split_clean(self.cfg_kk.get())
            new_banks = split_clean(self.cfg_bankalar.get())
            if new_banks:
                self.cfg["bankalar"] = new_banks
                self.inline_bank_menu.configure(values=new_banks)
                if self.upload_bank_var.get() not in new_banks:
                    self.upload_bank_var.set(new_banks[0])
            core.save_config(self.cfg)
            messagebox.showinfo("Kaydedildi", "config.json güncellendi.", parent=self)
            self.refresh_all()
        except Exception as exc:
            messagebox.showerror("Hata", f"Ayarlar kaydedilemedi:\n{exc}", parent=self)

    def on_manual_dedup(self):
        removed = self.db.deduplicate_existing()
        messagebox.showinfo("Mükerrer Temizleme", f"{removed} adet mükerrer işlem temizlendi." if removed > 0 else "Mükerrer kayıt bulunamadı.", parent=self)
        if removed > 0:
            self.refresh_all()

    def _open_transaction_context(self, event, tree: ttk.Treeview):
        iid = tree.identify_row(event.y)
        if not iid:
            return
        tree.selection_set(iid)
        tid = self.transaction_iid_map.get(iid)
        if not tid:
            return
        menu = tk.Menu(tree, tearoff=0, bg=theme.CARD_ELEVATED, fg=theme.TEXT_PRIMARY, activebackground=theme.NEON_BLUE, activeforeground=theme.TEXT_PRIMARY, bd=1, relief="solid")
        menu.add_command(label="Kategoriyi / Türü Değiştir...", command=lambda: ui.EditTransactionDialog(self, self.db, self.cfg, self.cdf, tid, self.refresh_all))
        menu.add_command(label="Kendi Transferim Olarak İşaretle", command=lambda: self._mark_as_own_transfer(tid))
        menu.add_command(label="İşlemi Böl (Split)...", command=lambda: ui.SplitTransactionDialog(self, self.db, self.cdf, tid, self.refresh_all))
        menu.add_separator()
        state = self.db.get_transaction_state(tid)
        if state["override"] or state["splits"]:
            menu.add_command(label="Düzenlemeyi / Bölmeyi Geri Al", command=lambda: self._reset_transaction(tid))
        else:
            menu.add_command(label="Düzenlemeyi / Bölmeyi Geri Al", state="disabled")
        menu.tk_popup(event.x_root, event.y_root)

    def _mark_as_own_transfer(self, transaction_id: int):
        self.db.set_transaction_override(
            transaction_id,
            ozel_tur="KENDI_TRANSFER",
            ozel_kategori="Hesaplarım Arası",
            haric_tut=False,
        )
        self.refresh_all()

    def _reset_transaction(self, transaction_id: int):
        self.db.clear_transaction_override(transaction_id)
        self.refresh_all()


BudgetApp = NovaFinanceApp


if __name__ == "__main__":
    app = NovaFinanceApp()
    app.mainloop()