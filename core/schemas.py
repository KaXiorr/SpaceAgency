"""Zawiera dostępne opcje i opisy pól używanych w formularzach."""
from datetime import date

from core.validation import FieldSpec

ROCKET_STATUSES = ["Prototyp", "Gotowa", "Wycofana"]
FUEL_TYPES = ["RP-1 / LOX", "LH2 / LOX", "Metan / LOX", "Hipergoliczne", "Stałe"]
PART_TYPES = ["Silnik", "Moduł"]
ROLES = ["Astronauta", "Pilot", "Inżynier", "Kontroler lotu"]
EMPLOYEE_STATUSES = ["Aktywny", "Urlop", "Zwolniony"]
CONTRACT_STATUSES = ["Oferta", "Przyjęty", "Zrealizowany", "Nieudany", "Anulowany"]
MISSION_PLANNED, MISSION_OK, MISSION_FAILED, MISSION_CANCELLED = (
    "Planowana", "Zakończona sukcesem", "Nieudana", "Anulowana")
MISSION_STATUSES = [MISSION_PLANNED, MISSION_OK, MISSION_FAILED, MISSION_CANCELLED]
OUTCOMES = ["Sukces", "Porażka", "Anulowana"]
TX_CATEGORIES = ["Kapitał", "Misja", "Kontrakt", "Pensje", "Sprzęt", "Inne"]

# cel misji -> mnożnik trudności/kosztu
DESTINATIONS = {
    "Niska orbita okołoziemska (LEO)": 1.0,
    "Stacja ISS": 1.4,
    "Orbita geostacjonarna (GEO)": 2.2,
    "Księżyc": 5.0,
    "Mars": 15.0,
}


def _today():
    """Zwraca dzisiejszą datę w formacie używanym w formularzach."""
    return date.today().isoformat()


ROCKET_FIELDS = [
    FieldSpec("name", "Nazwa", "text", max_length=60),
    FieldSpec("fuel_type", "Rodzaj paliwa", "choice", choices=FUEL_TYPES, default=FUEL_TYPES[0]),
    FieldSpec("stages", "Liczba stopni", "int", minimum=1, maximum=5, default=2),
    FieldSpec("fuel_mass_kg", "Masa paliwa [kg]", "float", minimum=0, maximum=5_000_000, default=0),
    FieldSpec("status", "Status", "choice", choices=ROCKET_STATUSES, default="Prototyp"),
    FieldSpec("notes", "Notatki", "longtext", required=False, max_length=500),
]

PART_FIELDS = [
    FieldSpec("rocket_id", "Rakieta", "ref"),
    FieldSpec("name", "Nazwa części", "text", max_length=60),
    FieldSpec("part_type", "Typ", "choice", choices=PART_TYPES, default="Silnik"),
    FieldSpec("quantity", "Ilość sztuk", "int", minimum=1, maximum=50, default=1),
    FieldSpec("mass_kg", "Masa jednej sztuki [kg]", "float", minimum=0.1, maximum=2_000_000, default=100),
    FieldSpec("cost", "Koszt jednej sztuki [$]", "float", minimum=0, maximum=1e10, default=0),
    FieldSpec("reliability", "Niezawodność [%]", "float", minimum=0, maximum=100, default=95),
    FieldSpec("thrust_kn", "Ciąg [kN] (silniki)", "float", required=False, minimum=0, maximum=100_000,
              default=0, hint="Tylko dla silników"),
    FieldSpec("payload_kg", "Pojemność ładunku [kg] (moduły)", "float", required=False, minimum=0,
              maximum=500_000, default=0, hint="Tylko dla modułów"),
]

EMPLOYEE_FIELDS = [
    FieldSpec("first_name", "Imię", "text", max_length=40),
    FieldSpec("last_name", "Nazwisko", "text", max_length=60),
    FieldSpec("role", "Stanowisko", "choice", choices=ROLES, default=ROLES[0]),
    FieldSpec("daily_rate", "Stawka dzienna [$]", "float", minimum=100, maximum=100_000, default=1000),
    FieldSpec("experience_years", "Doświadczenie [lata]", "int", minimum=0, maximum=50, default=0),
    FieldSpec("status", "Status", "choice", choices=EMPLOYEE_STATUSES, default="Aktywny"),
    FieldSpec("hire_date", "Data zatrudnienia", "date", default=_today, hint="RRRR-MM-DD"),
]

CONTRACT_FIELDS = [
    FieldSpec("client", "Zleceniodawca", "text", max_length=80),
    FieldSpec("title", "Tytuł kontraktu", "text", max_length=120),
    FieldSpec("reward", "Nagroda [$]", "float", minimum=0, maximum=1e10, default=0),
    FieldSpec("penalty", "Kara za porażkę [$]", "float", minimum=0, maximum=1e10, default=0),
    FieldSpec("required_payload_kg", "Wymagany ładunek [kg]", "float", minimum=0, maximum=500_000, default=0),
    FieldSpec("deadline", "Termin", "date", default=_today, hint="RRRR-MM-DD"),
    FieldSpec("status", "Status", "choice", choices=CONTRACT_STATUSES, default="Oferta"),
]

MISSION_FIELDS = [
    FieldSpec("name", "Nazwa misji", "text", max_length=60),
    FieldSpec("rocket_id", "Rakieta", "ref"),
    FieldSpec("contract_id", "Kontrakt", "ref", required=False),
    FieldSpec("destination", "Cel misji", "choice", choices=list(DESTINATIONS), default="Niska orbita okołoziemska (LEO)"),
    FieldSpec("payload_kg", "Masa ładunku [kg]", "float", minimum=0, maximum=500_000, default=0),
    FieldSpec("duration_days", "Czas trwania [dni]", "int", minimum=1, maximum=1000, default=7),
    FieldSpec("launch_date", "Data startu", "date", default=_today, hint="RRRR-MM-DD"),
    FieldSpec("notes", "Notatki", "longtext", required=False, max_length=500),
]

TX_FIELDS = [
    FieldSpec("tx_date", "Data", "date", default=_today, hint="RRRR-MM-DD"),
    FieldSpec("description", "Opis", "text", max_length=120),
    FieldSpec("category", "Kategoria", "choice", choices=TX_CATEGORIES, default="Inne"),
    FieldSpec("amount", "Kwota [$]", "float", minimum=-1e10, maximum=1e10, default=0,
              hint="Wpływ: dodatnia, wydatek: ujemna"),
]

HISTORY_FIELDS = [FieldSpec("notes", "Notatki", "longtext", required=False, max_length=500)]

USER_FIELDS = [
    FieldSpec("username", "Nazwa użytkownika", "text", minimum=3, max_length=30),
    FieldSpec("password", "Hasło", "password", minimum=6, max_length=64, hint="Min. 6 znaków"),
    FieldSpec("password2", "Powtórz hasło", "password", minimum=6, max_length=64),
]
