"""Pokazuje podsumowania i wykresy dotyczące misji."""

import tkinter as tk
from tkinter import ttk

from core.errors import AppError
from gui.anim import count_up
from gui.theme import C
from gui.widgets import BarChart, DonutChart, money


class StatisticsView(ttk.Frame):
    """Pokazuje statystyki skuteczności, kosztów i wyników misji."""

    title = "Statystyki"

    def __init__(self, parent, app):
        super().__init__(parent, style="Content.TFrame")
        self.app = app
        self.columnconfigure((0, 1), weight=1, uniform="col")
        self.rowconfigure(2, weight=1, uniform="row")
        self.rowconfigure(3, weight=1, uniform="row")
        head = ttk.Frame(self, style="Content.TFrame")
        head.grid(row=0, column=0, columnspan=2, sticky="ew", padx=20, pady=(16, 8))
        titles = ttk.Frame(head, style="Content.TFrame")
        titles.pack(side="left")
        ttk.Label(titles, text="Statystyki skuteczności misji", style="Title.TLabel").pack(anchor="w")
        ttk.Label(titles, text="Wyniki liczone z historii przeprowadzonych misji.", style="Muted.TLabel").pack(anchor="w")
        ttk.Button(head, text="Odśwież", style="Secondary.TButton", command=self.refresh).pack(side="right")

        self.kpis, self._kpi_old = {}, {}
        kpi_row = ttk.Frame(self, style="Content.TFrame")
        kpi_row.grid(row=1, column=0, columnspan=2, sticky="ew", padx=24, pady=(0, 12))
        for i, (key, label) in enumerate([("launches", "Starty"), ("rate", "Skuteczność"), ("cost", "Łączny koszt"),
                                          ("reward", "Nagrody"), ("penalty", "Kary"), ("profit", "Wynik netto")]):
            kpi_row.columnconfigure(i, weight=1, uniform="k")
            card = ttk.Frame(kpi_row, style="Card.TFrame", padding=(14, 10))
            card.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 8, 0))
            ttk.Label(card, text=label.upper(), style="PSmall.TLabel").pack(anchor="w")
            var = tk.StringVar(value="—")
            ttk.Label(card, textvariable=var, style="PHeading.TLabel").pack(anchor="w", pady=(2, 0))
            self.kpis[key] = var

        self.chart_rate = BarChart(self, "Skuteczność wg rakiety [%]", lambda v: f"{v:.0f}%")
        self.chart_profit = BarChart(self, "Wynik netto wg misji [$]", lambda v: f"{v / 1e6:.1f} M")
        self.chart_outcomes = DonutChart(self, "Wyniki misji")
        self.chart_dest = BarChart(self, "Liczba startów wg celu", lambda v: f"{v:.0f}")
        self.chart_rate.grid(row=2, column=0, sticky="nsew", padx=(24, 6), pady=(0, 6))
        self.chart_profit.grid(row=2, column=1, sticky="nsew", padx=(6, 24), pady=(0, 6))
        self.chart_outcomes.grid(row=3, column=0, sticky="nsew", padx=(24, 6), pady=(0, 16))
        self.chart_dest.grid(row=3, column=1, sticky="nsew", padx=(6, 24), pady=(0, 16))

    def refresh(self):
        try:
            stats = self.app.services.stats
            summary = stats.summary()
            by_rocket, timeline, by_dest = stats.by_rocket(), stats.profit_timeline(), stats.by_destination()
        except AppError as exc:
            self.app.error(str(exc))
            return
        formats = {"launches": "{:.0f}".format, "rate": lambda v: f"{v:.1f}%", "cost": money, "reward": money,
                   "penalty": money, "profit": money}
        values = {"launches": summary["launches"], "rate": summary["success_rate"], "cost": summary["cost"],
                  "reward": summary["reward"], "penalty": summary["penalty"], "profit": summary["profit"]}
        for key, value in values.items():
            count_up(self, self.kpis[key], self._kpi_old.get(key, 0), value, formats[key], 800, key=f"k_{key}")
            self._kpi_old[key] = value
        self.chart_rate.set_data([r["label"] for r in by_rocket], [r["rate"] for r in by_rocket])
        self.chart_profit.set_data([r["label"] for r in timeline], [r["value"] for r in timeline])
        short = lambda s: s.split("(")[-1].rstrip(")") if "(" in s else s  # noqa: E731
        self.chart_dest.set_data([short(r["label"]) for r in by_dest], [r["launches"] for r in by_dest])
        self.chart_outcomes.set_data([("Sukces", summary["successes"], C["success"]),
                                      ("Porażka", summary["failures"], C["danger"]),
                                      ("Anulowane", summary["cancelled"], C["muted"])])
