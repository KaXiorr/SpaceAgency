"""Pokazuje saldo agencji oraz listę wpływów i wydatków."""

import tkinter as tk
from tkinter import ttk

from gui.crud import CrudView
from gui.widgets import Column, money


class FinanceView(CrudView):
    """Pokazuje wpływy i wydatki oraz umożliwia ich rejestrowanie."""

    title = "Budżet agencji"
    subtitle = "Saldo agencji i wszystkie wpływy oraz wydatki."
    service_name = "finance"
    entity_name = "transakcja"
    columns = [
        Column("tx_date", "Data", 100), Column("description", "Opis", 330), Column("category", "Kategoria", 110),
        Column("amount", "Kwota", 140, "e", money),
    ]
    filters = [("Kategoria", "category")]

    def build_header_extra(self, parent):
        ttk.Label(parent, text="Saldo:", style="Muted.TLabel").pack(side="left", padx=(0, 8))
        self.balance_var = tk.StringVar(value="—")
        ttk.Label(parent, textvariable=self.balance_var, style="Big.TLabel").pack(side="left")

    def row_tag(self, row):
        return "ok" if row["amount"] > 0 else "bad"

    def after_refresh(self):
        self.balance_var.set(money(self.service.balance()))
        self.app.update_balance()
