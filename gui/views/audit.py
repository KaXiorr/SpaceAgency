"""Pokazuje historię zmian zapisanych w bazie danych."""

from gui.crud import CrudView
from gui.widgets import Column


class AuditView(CrudView):
    """Pokazuje, kto i kiedy wykonał operacje na danych."""

    title = "Dziennik zmian"
    subtitle = "Kto, kiedy i co zmienił w bazie danych."
    service_name = "audit"
    entity_name = "wpis dziennika"
    can_add = can_edit = can_delete = False
    columns = [
        Column("ts", "Czas", 150), Column("username", "Użytkownik", 110), Column("action", "Operacja", 130),
        Column("entity", "Obiekt", 120), Column("details", "Szczegóły", 480),
    ]
    filters = [("Użytkownik", "username"), ("Obiekt", "entity")]
