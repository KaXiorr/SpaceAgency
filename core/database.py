"""Połączenie z SQLite, schemat, dane demonstracyjne, dziennik zmian."""
import os
import sqlite3
from contextlib import contextmanager

from core.auth import hash_password
from core.errors import BusinessError, DatabaseError

SCHEMA = """
CREATE TABLE IF NOT EXISTS Users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'operator',
    created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE TABLE IF NOT EXISTS Rockets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    fuel_type TEXT NOT NULL,
    stages INTEGER NOT NULL CHECK (stages BETWEEN 1 AND 5),
    fuel_mass_kg REAL NOT NULL DEFAULT 0 CHECK (fuel_mass_kg >= 0),
    status TEXT NOT NULL DEFAULT 'Prototyp',
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (date('now','localtime'))
);
CREATE TABLE IF NOT EXISTS RocketParts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    rocket_id INTEGER NOT NULL REFERENCES Rockets(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    part_type TEXT NOT NULL CHECK (part_type IN ('Silnik','Moduł')),
    quantity INTEGER NOT NULL DEFAULT 1 CHECK (quantity > 0),
    mass_kg REAL NOT NULL CHECK (mass_kg > 0),
    cost REAL NOT NULL CHECK (cost >= 0),
    reliability REAL NOT NULL CHECK (reliability BETWEEN 0 AND 100),
    thrust_kn REAL NOT NULL DEFAULT 0 CHECK (thrust_kn >= 0),
    payload_kg REAL NOT NULL DEFAULT 0 CHECK (payload_kg >= 0)
);
CREATE TABLE IF NOT EXISTS Employees (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    first_name TEXT NOT NULL,
    last_name TEXT NOT NULL,
    role TEXT NOT NULL,
    daily_rate REAL NOT NULL CHECK (daily_rate > 0),
    experience_years INTEGER NOT NULL DEFAULT 0 CHECK (experience_years >= 0),
    status TEXT NOT NULL DEFAULT 'Aktywny',
    hire_date TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS Contracts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    client TEXT NOT NULL,
    title TEXT NOT NULL,
    reward REAL NOT NULL CHECK (reward >= 0),
    penalty REAL NOT NULL DEFAULT 0 CHECK (penalty >= 0),
    required_payload_kg REAL NOT NULL DEFAULT 0 CHECK (required_payload_kg >= 0),
    deadline TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Oferta'
);
CREATE TABLE IF NOT EXISTS Missions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    rocket_id INTEGER NOT NULL REFERENCES Rockets(id) ON DELETE RESTRICT,
    contract_id INTEGER REFERENCES Contracts(id) ON DELETE SET NULL,
    destination TEXT NOT NULL,
    payload_kg REAL NOT NULL DEFAULT 0 CHECK (payload_kg >= 0),
    duration_days INTEGER NOT NULL CHECK (duration_days > 0),
    launch_date TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Planowana',
    cost REAL NOT NULL DEFAULT 0,
    notes TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS MissionCrew (
    mission_id INTEGER NOT NULL REFERENCES Missions(id) ON DELETE CASCADE,
    employee_id INTEGER NOT NULL REFERENCES Employees(id) ON DELETE CASCADE,
    PRIMARY KEY (mission_id, employee_id)
);
CREATE TABLE IF NOT EXISTS MissionHistory (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mission_id INTEGER REFERENCES Missions(id) ON DELETE SET NULL,
    mission_name TEXT NOT NULL,
    rocket_name TEXT NOT NULL,
    destination TEXT NOT NULL,
    launch_date TEXT NOT NULL,
    outcome TEXT NOT NULL,
    cost REAL NOT NULL DEFAULT 0,
    reward REAL NOT NULL DEFAULT 0,
    penalty REAL NOT NULL DEFAULT 0,
    profit REAL NOT NULL DEFAULT 0,
    success_probability REAL NOT NULL DEFAULT 0,
    crew_size INTEGER NOT NULL DEFAULT 0,
    notes TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS Transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tx_date TEXT NOT NULL,
    description TEXT NOT NULL,
    category TEXT NOT NULL,
    amount REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS AuditLog (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    username TEXT NOT NULL DEFAULT 'system',
    action TEXT NOT NULL,
    entity TEXT NOT NULL,
    details TEXT NOT NULL DEFAULT ''
);
"""


class Database:
    """Cienka warstwa nad sqlite3: parametryzowane zapytania, transakcje, tłumaczenie błędów."""

    def __init__(self, path=":memory:"):
        self._path = path
        self._conn = None
        self._depth = 0
        self.current_user = "system"

    # ------------------------------------------------------------ połączenie
    def connect(self, seed=True):
        try:
            if self._path != ":memory:":
                os.makedirs(os.path.dirname(os.path.abspath(self._path)), exist_ok=True)
            self._conn = sqlite3.connect(self._path, check_same_thread=False)
            self._conn.row_factory = sqlite3.Row
            self._conn.execute("PRAGMA foreign_keys = ON")
            self._conn.executescript(SCHEMA)
            self._conn.commit()
            if seed and self.query_one("SELECT COUNT(*) AS n FROM Users")["n"] == 0:
                self._seed_demo_data()
        except sqlite3.Error as exc:
            raise DatabaseError(f"Nie można otworzyć bazy danych: {exc}") from exc
        return self

    def close(self):
        if self._conn:
            self._conn.close()
            self._conn = None

    # ------------------------------------------------------------ zapytania
    @staticmethod
    def _translate(exc):
        text = str(exc)
        if isinstance(exc, sqlite3.IntegrityError):
            if "UNIQUE" in text:
                return BusinessError("Rekord o takiej nazwie/wartości już istnieje.")
            if "FOREIGN KEY" in text:
                return BusinessError("Operacja narusza powiązania między danymi "
                                     "(rekord jest używany albo nie istnieje).")
            if "CHECK" in text:
                return BusinessError("Dane naruszają ograniczenia bazy (niedozwolony zakres wartości).")
        return DatabaseError(f"Błąd bazy danych: {text}")

    def execute(self, sql, params=()):
        try:
            cur = self._conn.execute(sql, params)
            if self._depth == 0:
                self._conn.commit()
            return cur
        except sqlite3.Error as exc:
            if self._depth == 0:
                self._conn.rollback()
            raise self._translate(exc) from exc

    def query(self, sql, params=()):
        try:
            return [dict(row) for row in self._conn.execute(sql, params).fetchall()]
        except sqlite3.Error as exc:
            raise DatabaseError(f"Błąd odczytu z bazy: {exc}") from exc

    def query_one(self, sql, params=()):
        rows = self.query(sql, params)
        return rows[0] if rows else None

    @contextmanager
    def transaction(self):
        """Transakcja (zagnieżdżone wywołania łączą się z zewnętrzną)."""
        self._depth += 1
        try:
            yield self
        except BaseException:
            self._depth -= 1
            if self._depth == 0:
                self._conn.rollback()
            raise
        else:
            self._depth -= 1
            if self._depth == 0:
                try:
                    self._conn.commit()
                except sqlite3.Error as exc:
                    self._conn.rollback()
                    raise self._translate(exc) from exc

    def audit(self, action, entity, details="", username=None):
        self.execute("INSERT INTO AuditLog(username, action, entity, details) VALUES (?, ?, ?, ?)",
                     (username or self.current_user, action, entity, details))

    # ------------------------------------------------------------ dane demo
    def _seed_demo_data(self):
        with self.transaction():
            ex = self.execute
            ex("INSERT INTO Users(username, password_hash, role) VALUES (?, ?, 'admin')",
               ("admin", hash_password("admin123")))

            rockets = [
                ("Sokół-9", "RP-1 / LOX", 2, 400_000, "Gotowa", "Główna rakieta średniej klasy."),
                ("Orion Lite", "Metan / LOX", 2, 30_000, "Gotowa", "Mała rakieta na satelity."),
                ("Atlas Heavy", "LH2 / LOX", 3, 1_000_000, "Prototyp", "Rakieta ciężka – w testach."),
            ]
            ex_many = lambda sql, rows: [ex(sql, r) for r in rows]  # noqa: E731
            ex_many("INSERT INTO Rockets(name, fuel_type, stages, fuel_mass_kg, status, notes) VALUES (?,?,?,?,?,?)",
                    rockets)
            parts = [  # rocket_id, name, type, qty, mass, cost, reliability, thrust, payload
                (1, "Merlin-X", "Silnik", 9, 470, 1_000_000, 97, 845, 0),
                (1, "Vacuum-1", "Silnik", 1, 550, 1_500_000, 96, 934, 0),
                (1, "Zbiornik I stopnia", "Moduł", 1, 22_000, 3_000_000, 98, 0, 0),
                (1, "Owiewka ładunkowa", "Moduł", 1, 1_800, 2_000_000, 99, 0, 15_000),
                (2, "Rutherford-X", "Silnik", 4, 35, 400_000, 94, 200, 0),
                (2, "Zbiornik kompozytowy", "Moduł", 1, 2_000, 600_000, 96, 0, 0),
                (2, "Kapsuła ładunkowa", "Moduł", 1, 150, 350_000, 97, 0, 300),
                (3, "Raptor-H", "Silnik", 12, 1_600, 2_000_000, 93, 2_200, 0),
                (3, "Zbiornik LH2 – I stopień", "Moduł", 1, 80_000, 12_000_000, 95, 0, 0),
                (3, "Ładownia ciężka", "Moduł", 1, 6_000, 8_000_000, 96, 0, 50_000),
            ]
            ex_many("INSERT INTO RocketParts(rocket_id, name, part_type, quantity, mass_kg, cost, reliability,"
                    " thrust_kn, payload_kg) VALUES (?,?,?,?,?,?,?,?,?)", parts)

            employees = [
                ("Anna", "Kowalska", "Astronauta", 1800, 8, "Aktywny", "2018-03-01"),
                ("Piotr", "Nowak", "Pilot", 2200, 12, "Aktywny", "2016-06-15"),
                ("Marta", "Wiśniewska", "Inżynier", 1400, 6, "Aktywny", "2020-01-10"),
                ("Jan", "Zieliński", "Kontroler lotu", 1300, 9, "Aktywny", "2019-09-01"),
                ("Ewa", "Lewandowska", "Astronauta", 1700, 5, "Aktywny", "2021-02-20"),
                ("Tomasz", "Kamiński", "Pilot", 2000, 10, "Aktywny", "2017-11-05"),
                ("Karolina", "Dąbrowska", "Inżynier", 1500, 4, "Aktywny", "2022-04-12"),
                ("Marek", "Wójcik", "Kontroler lotu", 1250, 3, "Urlop", "2023-07-03"),
                ("Oskar", "Mazur", "Astronauta", 1600, 2, "Aktywny", "2024-05-27"),
            ]
            ex_many("INSERT INTO Employees(first_name, last_name, role, daily_rate, experience_years, status,"
                    " hire_date) VALUES (?,?,?,?,?,?,?)", employees)

            contracts = [  # client, title, reward, penalty, payload, deadline, status
                ("Nova Constellation", "Wyniesienie 4 satelitów Nova", 18_000_000, 3_000_000, 3000, "2027-03-31", "Przyjęty"),
                ("ESA Partner", "Dostawa zaopatrzenia na ISS", 25_000_000, 5_000_000, 2000, "2027-06-30", "Przyjęty"),
                ("LunarTech", "Lądownik księżycowy – demonstrator", 95_000_000, 15_000_000, 12000, "2027-12-31", "Oferta"),
                ("AgroSat Sp. z o.o.", "Satelita obserwacji Ziemi", 4_500_000, 800_000, 250, "2027-02-15", "Przyjęty"),
                ("TelecomOne", "Satelita telekomunikacyjny GEO", 32_000_000, 6_000_000, 5000, "2026-09-30", "Zrealizowany"),
                ("OrbitalLab", "Eksperyment mikrograwitacji", 6_000_000, 1_000_000, 150, "2026-05-30", "Zrealizowany"),
                ("ESA Partner", "CRS-1 – zaopatrzenie ISS", 14_000_000, 2_000_000, 2000, "2026-07-31", "Zrealizowany"),
                ("StartupSat", "Satelita testowy", 8_000_000, 2_000_000, 3000, "2026-10-30", "Nieudany"),
            ]
            ex_many("INSERT INTO Contracts(client, title, reward, penalty, required_payload_kg, deadline, status)"
                    " VALUES (?,?,?,?,?,?,?)", contracts)

            missions = [  # name, rocket, contract, dest, payload, days, date, status, cost
                ("Lab-1", 2, 6, "Niska orbita okołoziemska (LEO)", 150, 7, "2026-05-20", "Zakończona sukcesem", 1_050_000),
                ("ISS Resupply-1", 1, 7, "Stacja ISS", 2000, 8, "2026-07-08", "Zakończona sukcesem", 9_800_000),
                ("Nova-0 / GEO-Telecom", 1, 5, "Orbita geostacjonarna (GEO)", 5000, 10, "2026-09-12", "Zakończona sukcesem", 16_200_000),
                ("StartupSat-1", 1, 8, "Niska orbita okołoziemska (LEO)", 3000, 5, "2026-10-25", "Nieudana", 6_300_000),
                ("Aurora-0", 3, None, "Księżyc", 10000, 20, "2026-11-02", "Anulowana", 0),
                ("AgroSat-1", 2, 4, "Niska orbita okołoziemska (LEO)", 250, 5, "2027-01-20", "Planowana", 0),
                ("Nova-1", 1, 1, "Niska orbita okołoziemska (LEO)", 3000, 10, "2027-02-10", "Planowana", 0),
                ("ISS Resupply-2", 1, 2, "Stacja ISS", 2000, 7, "2027-03-05", "Planowana", 0),
            ]
            ex_many("INSERT INTO Missions(name, rocket_id, contract_id, destination, payload_kg, duration_days,"
                    " launch_date, status, cost) VALUES (?,?,?,?,?,?,?,?,?)", missions)
            crews = {6: (3, 4, 2), 7: (1, 2, 3, 4), 8: (1, 6, 7, 4)}
            for mission_id, members in crews.items():
                ex_many("INSERT INTO MissionCrew(mission_id, employee_id) VALUES (?,?)",
                        [(mission_id, e) for e in members])

            history = [  # mission_id, name, rocket, dest, date, outcome, cost, reward, penalty, prob, crew
                (1, "Lab-1", "Orion Lite", "Niska orbita okołoziemska (LEO)", "2026-05-20", "Sukces", 1_050_000, 6_000_000, 0, 0.93, 3),
                (2, "ISS Resupply-1", "Sokół-9", "Stacja ISS", "2026-07-08", "Sukces", 9_800_000, 14_000_000, 0, 0.91, 4),
                (3, "Nova-0 / GEO-Telecom", "Sokół-9", "Orbita geostacjonarna (GEO)", "2026-09-12", "Sukces", 16_200_000, 32_000_000, 0, 0.88, 4),
                (4, "StartupSat-1", "Sokół-9", "Niska orbita okołoziemska (LEO)", "2026-10-25", "Porażka", 6_300_000, 0, 2_000_000, 0.86, 3),
                (5, "Aurora-0", "Atlas Heavy", "Księżyc", "2026-11-02", "Anulowana", 0, 0, 0, 0, 0),
            ]
            for h in history:
                ex("INSERT INTO MissionHistory(mission_id, mission_name, rocket_name, destination, launch_date,"
                   " outcome, cost, reward, penalty, profit, success_probability, crew_size)"
                   " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (*h[:9], h[7] - h[6] - h[8], h[9], h[10]))

            txs = [("2026-01-02", "Kapitał założycielski", "Kapitał", 150_000_000),
                   ("2026-04-15", "Zakup stanowiska testowego", "Sprzęt", -3_000_000),
                   ("2026-09-30", "Wynagrodzenia – III kwartał", "Pensje", -1_200_000)]
            for h in history[:4]:
                txs.append((h[4], f"Koszt misji {h[1]}", "Misja", -h[6]))
                if h[7]:
                    txs.append((h[4], f"Nagroda za kontrakt – {h[1]}", "Kontrakt", h[7]))
                if h[8]:
                    txs.append((h[4], f"Kara umowna – {h[1]}", "Kontrakt", -h[8]))
            ex_many("INSERT INTO Transactions(tx_date, description, category, amount) VALUES (?,?,?,?)", txs)
            ex("INSERT INTO AuditLog(username, action, entity, details) VALUES ('system','Inicjalizacja','Baza',"
               "'Wczytano dane demonstracyjne')")
