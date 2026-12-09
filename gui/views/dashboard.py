"""Pokazuje budżet, najbliższe misje i podsumowanie agencji."""

import tkinter as tk
from datetime import date
from tkinter import ttk

from core.errors import AppError
from gui.anim import HeroBanner, count_up
from gui.theme import C
from gui.widgets import money


class DashboardView(ttk.Frame):
    """Pokazuje najważniejsze informacje o bieżącym stanie agencji."""

    title = "Pulpit"

    def __init__(self, parent, app):
        super().__init__(parent, style="Content.TFrame")
        self.app = app
        self.vars, self.shown = {}, {}
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)
        self.hero = HeroBanner(self)
        self.hero.grid(row=0, column=0, sticky="ew", padx=24, pady=(20, 14))
        cards = ttk.Frame(self, style="Content.TFrame")
        cards.grid(row=1, column=0, sticky="ew", padx=24)
        specs = [("balance", "Saldo budżetu", C["success"], money), ("launches", "Przeprowadzone misje", C["accent"], "{:.0f}".format),
                 ("rate", "Skuteczność", C["violet"], lambda v: f"{v:.0f}%"), ("profit", "Wynik netto misji", C["warn"], money),
                 ("planned", "Misje planowane", C["accent_hover"], "{:.0f}".format)]
        self.formats = {}
        for i, (key, label, color, fmt) in enumerate(specs):
            cards.columnconfigure(i, weight=1, uniform="kpi")
            card = ttk.Frame(cards, style="Card.TFrame")
            card.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 10, 0))
            tk.Frame(card, bg=color, height=3).pack(fill="x")
            inner = ttk.Frame(card, style="Panel.TFrame", padding=(16, 12))
            inner.pack(fill="both", expand=True)
            ttk.Label(inner, text=label.upper(), style="PSmall.TLabel").pack(anchor="w")
            var = tk.StringVar(value="—")
            ttk.Label(inner, textvariable=var, style="PBig.TLabel").pack(anchor="w", pady=(4, 0))
            self.vars[key], self.formats[key] = var, fmt
        lower = ttk.Frame(self, style="Content.TFrame")
        lower.grid(row=2, column=0, sticky="nsew", padx=24, pady=16)
        lower.columnconfigure((0, 1), weight=1, uniform="half")
        lower.rowconfigure(0, weight=1)
        self.missions_tree = self._table(lower, 0, "Najbliższe misje", ("name", "date", "rocket", "cost"),
                                         ("Misja", "Start", "Rakieta", "Koszt"), (150, 90, 100, 110))
        self.contracts_tree = self._table(lower, 1, "Oferty kontraktów do decyzji", ("title", "client", "reward"),
                                          ("Tytuł", "Zleceniodawca", "Nagroda"), (200, 130, 110))
        actions = ttk.Frame(self, style="Content.TFrame")
        actions.grid(row=3, column=0, sticky="ew", padx=24, pady=(0, 18))
        for text, view, style in (("Planuj misję", "missions", "TButton"), ("Kontrakty", "contracts", "Secondary.TButton"),
                                  ("Rakiety", "rockets", "Secondary.TButton"), ("Raporty", "data", "Secondary.TButton")):
            ttk.Button(actions, text=text, style=style, command=lambda v=view: app.show_view(v)).pack(side="left",
                                                                                                    padx=(0, 10))

    def _table(self, parent, column, title, keys, headings, widths):
        frame = ttk.Frame(parent, style="Card.TFrame", padding=14)
        frame.grid(row=0, column=column, sticky="nsew", padx=(0 if column == 0 else 10, 0))
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(1, weight=1)
        ttk.Label(frame, text=title, style="PHeading.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 8))
        tree = ttk.Treeview(frame, columns=keys, show="headings", height=8, selectmode="browse")
        for key, head, width in zip(keys, headings, widths):
            tree.heading(key, text=head, anchor="w")
            tree.column(key, width=width, anchor="w", stretch=True)
        tree.grid(row=1, column=0, sticky="nsew")
        tree.tag_configure("odd", background=C["zebra"])
        return tree

    def _show(self, key, value):
        old = self.shown.get(key)
        self.shown[key] = value
        if old is None:
            old = 0
        count_up(self, self.vars[key], old, value, self.formats[key], 800, key=f"k_{key}")

    def refresh(self):
        try:
            svc = self.app.services
            stats = svc.stats.summary()
            missions = [m for m in svc.missions.list_rows() if m["status"] == "Planowana"]
            offers = [c for c in svc.contracts.list_rows() if c["status"] == "Oferta"]
            balance = svc.finance.balance()
        except AppError as exc:
            self.app.error(str(exc))
            return
        nxt = min(missions, key=lambda m: m["launch_date"]) if missions else None
        self.hero.set_text(f"Witaj, {self.app.user.username}", (
            f"Najbliższy start: {nxt['name']} • {nxt['launch_date']}" if nxt else "Brak zaplanowanych misji.")
            + f"     {date.today():%d.%m.%Y}")
        self._show("balance", balance)
        self._show("launches", stats["launches"])
        self._show("rate", stats["success_rate"])
        self._show("profit", stats["profit"])
        self._show("planned", len(missions))
        for tree in (self.missions_tree, self.contracts_tree):
            tree.delete(*tree.get_children())
        for i, m in enumerate(sorted(missions, key=lambda r: r["launch_date"])[:10]):
            self.missions_tree.insert("", "end", values=(m["name"], m["launch_date"], m["rocket_name"],
                                                         money(m["cost"])), tags=("odd" if i % 2 else "",))
        for i, c in enumerate(offers[:10]):
            self.contracts_tree.insert("", "end", values=(c["title"], c["client"], money(c["reward"])),
                                       tags=("odd" if i % 2 else "",))
        self.app.update_balance()
