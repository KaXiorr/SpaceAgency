"""Pokazuje dane pracowników i pozwala je edytować."""

from gui.crud import CrudView
from gui.widgets import Column, money


class EmployeesView(CrudView):
    """Pozwala przeglądać i edytować personel agencji."""

    title = "Personel"
    subtitle = "Astronauci, piloci, inżynierowie i kontrolerzy lotu."
    service_name = "employees"
    entity_name = "pracownik"
    columns = [
        Column("last_name", "Nazwisko", 130), Column("first_name", "Imię", 110), Column("role", "Stanowisko", 120),
        Column("status", "Status", 90), Column("daily_rate", "Stawka dzienna", 110, "e", money),
        Column("experience_years", "Doświadczenie [lata]", 130, "center"),
        Column("planned_missions", "Planowane misje", 120, "center"), Column("hire_date", "Zatrudniony", 100),
    ]
    filters = [("Stanowisko", "role"), ("Status", "status")]

    def row_tag(self, row):
        return {"Urlop": "warn", "Zwolniony": "muted"}.get(row["status"])

    def row_label(self, row):
        return f"{row['first_name']} {row['last_name']}"

    def delete_message(self, rows):
        return (super().delete_message(rows) + "\n\nPracownik zostanie też usunięty z załóg wszystkich misji.")
