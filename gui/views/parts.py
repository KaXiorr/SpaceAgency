"""Pozwala zarządzać silnikami i modułami rakiet."""

from gui.crud import CrudView
from gui.widgets import Column, money, number


class PartsView(CrudView):
    """Pozwala zarządzać silnikami i modułami przypisanymi do rakiet."""

    title = "Silniki i moduły"
    subtitle = "Silniki i moduły składające się na każdą rakietę."
    service_name = "parts"
    entity_name = "część rakiety"
    columns = [
        Column("rocket_name", "Rakieta", 130), Column("name", "Nazwa części", 190),
        Column("part_type", "Typ", 70), Column("quantity", "Szt.", 50, "center"),
        Column("mass_kg", "Masa szt. [kg]", 100, "e", number), Column("thrust_kn", "Ciąg szt. [kN]", 100, "e", number),
        Column("payload_kg", "Ładunek [kg]", 95, "e", number), Column("reliability", "Niezaw. [%]", 85, "e"),
        Column("cost", "Koszt szt.", 105, "e", money), Column("total_cost", "Koszt razem", 115, "e", money),
    ]
    filters = [("Rakieta", "rocket_name"), ("Typ", "part_type")]

    def ref_options(self):
        return {"rocket_id": [(r["id"], r["name"]) for r in self.app.services.rockets.list()]}

    def default_values(self):
        name = self.filter_vars[0].get()
        match = next((r for r in self.app.services.rockets.list() if r["name"] == name), None)
        return {"rocket_id": match["id"]} if match else {}
