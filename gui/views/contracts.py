"""Pokazuje listę kontraktów i pozwala zmieniać ich status."""

from gui.crud import CrudView
from gui.widgets import Column, money, number


class ContractsView(CrudView):
    """Pozwala sprawdzać oferty oraz zmieniać status kontraktów."""

    title = "Kontrakty i nagrody"
    subtitle = "Oferty, przyjęte zlecenia oraz nagrody i kary umowne."
    service_name = "contracts"
    entity_name = "kontrakt"
    columns = [
        Column("title", "Tytuł", 250), Column("client", "Zleceniodawca", 150), Column("status", "Status", 100),
        Column("reward", "Nagroda", 115, "e", money), Column("penalty", "Kara", 105, "e", money),
        Column("required_payload_kg", "Ładunek [kg]", 100, "e", number), Column("deadline", "Termin", 95),
        Column("missions_count", "Misje", 55, "center"),
    ]
    filters = [("Status", "status"), ("Zleceniodawca", "client")]

    def row_tag(self, row):
        return {"Zrealizowany": "ok", "Nieudany": "bad", "Anulowany": "muted"}.get(row["status"])

    def extra_buttons(self):
        return [("Przyjmij ✓", lambda: self._change("Przyjęty"), "Success.TButton"),
                ("Anuluj kontrakt", lambda: self._change("Anulowany"), "Secondary.TButton")]

    def _change(self, status):
        rows = self.selected_rows()
        if not rows:
            self.app.warn("Zaznacz kontrakt.")
            return
        self.run_action(lambda: [self.service.set_status(r["id"], status) for r in rows],
                        f"Zmieniono status na „{status}”.")
