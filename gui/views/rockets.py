"""Pokazuje rakiety, ich parametry i przypisane części."""

import tkinter as tk
from tkinter import ttk

from gui.crud import CrudView
from gui.widgets import Column, decimal1, money, number, themed_listbox


class RocketsView(CrudView):
    """Pozwala zarządzać rakietami i podglądać ich części."""

    title = "Rakiety"
    subtitle = "Projektuj rakiety i sprawdzaj ich parametry techniczne."
    service_name = "rockets"
    entity_name = "rakieta"
    columns = [
        Column("name", "Nazwa", 150), Column("fuel_type", "Paliwo", 110),
        Column("stages", "Stopnie", 60, "center"), Column("status", "Status", 90),
        Column("parts_count", "Części", 60, "center"), Column("total_thrust", "Ciąg [kN]", 90, "e", number),
        Column("payload_capacity", "Ładunek [kg]", 100, "e", number),
        Column("reliability", "Niezaw. [%]", 90, "e", decimal1), Column("total_cost", "Koszt budowy", 120, "e", money),
    ]
    filters = [("Status", "status"), ("Paliwo", "fuel_type")]
    side_width = 330

    def row_tag(self, row):
        return {"Gotowa": "ok", "Wycofana": "muted"}.get(row["status"])

    def delete_message(self, rows):
        return (super().delete_message(rows) + "\n\nUsunięte zostaną także wszystkie części (silniki i moduły) "
                                               "tych rakiet.")

    # ---- panel boczny
    def build_side(self, parent):
        ttk.Label(parent, text="Szczegóły rakiety", style="PHeading.TLabel").pack(anchor="w", padx=14, pady=(14, 8))
        grid = ttk.Frame(parent, style="Panel.TFrame")
        grid.pack(fill="x", padx=14)
        grid.columnconfigure(1, weight=1)
        self.info = {}
        for i, (key, label) in enumerate([("name", "Nazwa"), ("dry", "Masa sucha"), ("fuel", "Masa paliwa"),
                                          ("thrust", "Ciąg całkowity"), ("twr", "Ciąg/masa (bez ładunku)"),
                                          ("payload", "Maks. ładunek"), ("rel", "Niezawodność"),
                                          ("cost", "Koszt budowy")]):
            ttk.Label(grid, text=label, style="PMuted.TLabel").grid(row=i, column=0, sticky="w", pady=2)
            var = tk.StringVar(value="—")
            ttk.Label(grid, textvariable=var, style="Panel.TLabel").grid(row=i, column=1, sticky="e", pady=2)
            self.info[key] = var
        ttk.Label(parent, text="Części", style="PMuted.TLabel").pack(anchor="w", padx=14, pady=(12, 2))
        self.parts_list = themed_listbox(parent, height=8)
        self.parts_list.pack(fill="both", expand=True, padx=14)
        ttk.Button(parent, text="Zarządzaj częściami →", style="Secondary.TButton",
                   command=self.open_parts).pack(fill="x", padx=14, pady=14)
        self._current_name = None

    def on_select(self, row):
        self.parts_list.delete(0, "end")
        self._current_name = row["name"] if row else None
        if not row:
            for var in self.info.values():
                var.set("—")
            return
        try:
            rocket = self.service.load(row["id"])
        except Exception:  # rekord mógł zniknąć między odświeżeniami
            return
        self.info["name"].set(rocket.name)
        self.info["dry"].set(f"{rocket.dry_mass:,.0f} kg".replace(",", " "))
        self.info["fuel"].set(f"{rocket.fuel_mass_kg:,.0f} kg".replace(",", " "))
        self.info["thrust"].set(f"{rocket.total_thrust:,.0f} kN".replace(",", " "))
        self.info["twr"].set(f"{rocket.thrust_to_weight():.2f}")
        self.info["payload"].set(f"{rocket.payload_capacity:,.0f} kg".replace(",", " "))
        self.info["rel"].set(f"{rocket.reliability:.1f}%")
        self.info["cost"].set(money(rocket.total_cost))
        for part in rocket.parts:
            self.parts_list.insert("end", part.describe())

    def open_parts(self):
        preset = {"rocket_name": self._current_name} if self._current_name else None
        self.app.show_view("parts", preset)
