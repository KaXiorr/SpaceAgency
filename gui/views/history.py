"""Pokazuje zakończone misje i ich wyniki."""

from gui.crud import CrudView
from gui.widgets import Column, money, percent


class HistoryView(CrudView):
    """Pokazuje historię startów wraz z kosztami i rezultatami."""

    title = "Historia misji"
    subtitle = "Zakończone i anulowane misje z wynikiem finansowym."
    service_name = "history"
    entity_name = "wpis historii (notatki)"
    can_add = False
    columns = [
        Column("launch_date", "Data", 95), Column("mission_name", "Misja", 170), Column("rocket_name", "Rakieta", 110),
        Column("destination", "Cel", 190), Column("outcome", "Wynik", 85), Column("cost", "Koszt", 110, "e", money),
        Column("reward", "Nagroda", 110, "e", money), Column("penalty", "Kara", 100, "e", money),
        Column("profit", "Wynik netto", 120, "e", money), Column("success_probability", "Szansa", 65, "e", percent),
        Column("notes", "Notatki", 160),
    ]
    filters = [("Wynik", "outcome"), ("Rakieta", "rocket_name")]

    def row_tag(self, row):
        return {"Sukces": "ok", "Porażka": "bad", "Anulowana": "muted"}.get(row["outcome"])
