"""Obsługuje zapisywanie danych i zasady działania misji."""
import random
from collections import defaultdict
from datetime import date

from core import schemas as S
from core.auth import AuthService
from core.calculator import MissionCalculator
from core.errors import BusinessError, NotFoundError, ValidationError
from core.models import Rocket, employee_from_row
from core.validation import validate_record


class Repository:
    """Wspólna obsługa dodawania, przeglądania, edycji i usuwania danych."""
    table = ""
    entity = ""
    fields = []
    label_keys = ("name",)
    importable = True

    def __init__(self, db):
        self.db = db

    # ---- odczyt
    def list(self):
        return self.db.query(f"SELECT * FROM {self.table} ORDER BY id")

    def list_rows(self):
        """Wiersze do wyświetlenia w tabeli (serwisy mogą dołączać kolumny wyliczane)."""
        return self.list()

    def get(self, rec_id):
        row = self.db.query_one(f"SELECT * FROM {self.table} WHERE id = ?", (rec_id,))
        if row is None:
            raise NotFoundError(f"{self.entity} o numerze {rec_id} nie istnieje (mogła zostać usunięta).")
        return row

    def describe(self, row):
        for key in self.label_keys:
            if row.get(key):
                return str(row[key])
        return ""

    # ---- hooki dla podklas
    def check(self, data, rec_id=None):
        """Reguły międzypolowe / biznesowe (może modyfikować `data`)."""

    def before_update(self, row):
        pass

    def before_delete(self, row):
        pass

    def _prepare(self, raw, rec_id=None):
        data = validate_record(self.fields, raw)
        self.check(data, rec_id)
        return data

    # ---- zapis
    def create(self, raw):
        data = self._prepare(raw)
        cols = ", ".join(data)
        marks = ", ".join("?" for _ in data)
        with self.db.transaction():
            cur = self.db.execute(f"INSERT INTO {self.table} ({cols}) VALUES ({marks})", tuple(data.values()))
            self.db.audit("Dodano", self.entity, f"#{cur.lastrowid} {self.describe(data)}")
        return cur.lastrowid

    def update(self, rec_id, raw):
        current = self.get(rec_id)
        self.before_update(current)
        data = self._prepare(raw, rec_id)
        sets = ", ".join(f"{col} = ?" for col in data)
        with self.db.transaction():
            self.db.execute(f"UPDATE {self.table} SET {sets} WHERE id = ?", (*data.values(), rec_id))
            self.db.audit("Zmieniono", self.entity, f"#{rec_id} {self.describe(data) or self.describe(current)}")

    def delete(self, rec_id):
        row = self.get(rec_id)
        self.before_delete(row)
        with self.db.transaction():
            self.db.execute(f"DELETE FROM {self.table} WHERE id = ?", (rec_id,))
            self.db.audit("Usunięto", self.entity, f"#{rec_id} {self.describe(row)}")


# ====================================================================== RAKIETY I CZĘŚCI
class RocketService(Repository):
    """Udostępnia dane rakiet razem z ich częściami."""
    table, entity, fields = "Rockets", "Rakieta", S.ROCKET_FIELDS

    def load(self, rocket_id):
        row = self.get(rocket_id)
        parts = self.db.query("SELECT * FROM RocketParts WHERE rocket_id = ? ORDER BY part_type, name", (rocket_id,))
        return Rocket.from_rows(row, parts)

    def load_all(self):
        parts_by_rocket = defaultdict(list)
        for part in self.db.query("SELECT * FROM RocketParts ORDER BY part_type, name"):
            parts_by_rocket[part["rocket_id"]].append(part)
        return [Rocket.from_rows(r, parts_by_rocket[r["id"]]) for r in self.list()]

    def list_rows(self):
        return [rocket.to_row() for rocket in self.load_all()]

    def before_delete(self, row):
        used = self.db.query_one("SELECT COUNT(*) AS n FROM Missions WHERE rocket_id = ?", (row["id"],))["n"]
        if used:
            raise BusinessError(f"Rakieta „{row['name']}” jest używana w {used} misjach. "
                                "Najpierw usuń te misje lub zmień ich rakietę.")


class PartService(Repository):
    """Obsługuje części rakiet i sprawdza ich podstawowe zasady."""
    table, entity, fields = "RocketParts", "Część", S.PART_FIELDS

    def list_rows(self):
        rows = self.db.query("SELECT p.*, r.name AS rocket_name FROM RocketParts p "
                             "JOIN Rockets r ON r.id = p.rocket_id ORDER BY r.name, p.part_type, p.name")
        for row in rows:
            row["total_thrust"] = row["thrust_kn"] * row["quantity"]
            row["total_cost"] = row["cost"] * row["quantity"]
        return rows

    def check(self, data, rec_id=None):
        errors = {}
        if not self.db.query_one("SELECT id FROM Rockets WHERE id = ?", (data["rocket_id"],)):
            errors["rocket_id"] = "Wybrana rakieta nie istnieje."
        thrust, payload = data.get("thrust_kn") or 0.0, data.get("payload_kg") or 0.0
        if data["part_type"] == "Silnik":
            if thrust <= 0:
                errors["thrust_kn"] = "Silnik musi mieć ciąg większy od 0 kN."
            if payload:
                errors["payload_kg"] = "Silnik nie ma pojemności ładunkowej (wpisz 0)."
        else:
            if thrust:
                errors["thrust_kn"] = "Moduł nie wytwarza ciągu (wpisz 0)."
        data["thrust_kn"], data["payload_kg"] = thrust, payload
        if errors:
            raise ValidationError("\n".join(errors.values()), errors)


# ====================================================================== PERSONEL I KONTRAKTY
class EmployeeService(Repository):
    """Obsługuje dane pracowników agencji."""
    table, entity, fields = "Employees", "Pracownik", S.EMPLOYEE_FIELDS
    label_keys = ("last_name",)

    def describe(self, row):
        return f"{row.get('first_name', '')} {row.get('last_name', '')}".strip()

    def list_rows(self):
        return self.db.query(
            "SELECT e.*, (SELECT COUNT(*) FROM MissionCrew mc JOIN Missions m ON m.id = mc.mission_id "
            "WHERE mc.employee_id = e.id AND m.status = 'Planowana') AS planned_missions "
            "FROM Employees e ORDER BY e.last_name, e.first_name")


class ContractService(Repository):
    """Obsługuje kontrakty i ich zmianę statusu."""
    table, entity, fields = "Contracts", "Kontrakt", S.CONTRACT_FIELDS
    label_keys = ("title",)

    def list_rows(self):
        return self.db.query("SELECT c.*, (SELECT COUNT(*) FROM Missions m WHERE m.contract_id = c.id) "
                             "AS missions_count FROM Contracts c ORDER BY c.deadline")

    def set_status(self, contract_id, new_status):
        row = self.get(contract_id)
        allowed = {"Przyjęty": ("Oferta",), "Anulowany": ("Oferta", "Przyjęty")}
        if row["status"] not in allowed.get(new_status, ()):
            raise BusinessError(f"Kontrakt „{row['title']}” ma status „{row['status']}” – "
                                f"nie można zmienić go na „{new_status}”.")
        with self.db.transaction():
            self.db.execute("UPDATE Contracts SET status = ? WHERE id = ?", (new_status, contract_id))
            self.db.audit("Zmiana statusu", self.entity, f"#{contract_id} {row['title']} → {new_status}")


# ====================================================================== FINANSE
class FinanceService(Repository):
    """Zapisuje transakcje i oblicza saldo agencji."""
    table, entity, fields = "Transactions", "Transakcja", S.TX_FIELDS
    label_keys = ("description",)

    def list_rows(self):
        return self.db.query("SELECT * FROM Transactions ORDER BY tx_date DESC, id DESC")

    def check(self, data, rec_id=None):
        if data["amount"] == 0:
            raise ValidationError("Kwota nie może być równa 0.", {"amount": "Kwota nie może być równa 0."})

    def balance(self):
        return self.db.query_one("SELECT COALESCE(SUM(amount), 0) AS b FROM Transactions")["b"]

    def post(self, description, category, amount, tx_date=None):
        """Wewnętrzny zapis księgowy (używany przy starcie misji)."""
        self.db.execute("INSERT INTO Transactions(tx_date, description, category, amount) VALUES (?,?,?,?)",
                        (tx_date or date.today().isoformat(), description, category, amount))


# ====================================================================== MISJE
class MissionAnalysis:
    """Przechowuje koszt, szansę powodzenia i załogę misji."""

    def __init__(self, breakdown, probability, issues, crew):
        self.breakdown, self.probability, self.issues, self.crew = breakdown, probability, issues, crew

    @property
    def cost(self):
        return self.breakdown.total


class LaunchResult:
    """Przechowuje wynik startu oraz jego rozliczenie finansowe."""

    def __init__(self, success, probability, roll, cost, reward, penalty):
        self.success, self.probability, self.roll = success, probability, roll
        self.cost, self.reward, self.penalty = cost, reward, penalty

    @property
    def profit(self):
        return self.reward - self.cost - self.penalty


class MissionService(Repository):
    """Zarządza misjami, załogą, startem i anulowaniem."""
    table, entity, fields = "Missions", "Misja", S.MISSION_FIELDS

    def __init__(self, db, rockets, finance):
        super().__init__(db)
        self.rockets, self.finance = rockets, finance
        self.calc = MissionCalculator()

    # ---- odczyt
    def _crew_objects(self, mission_id=None):
        sql = ("SELECT mc.mission_id, e.* FROM MissionCrew mc JOIN Employees e ON e.id = mc.employee_id")
        rows = self.db.query(sql + (" WHERE mc.mission_id = ?" if mission_id else ""),
                             (mission_id,) if mission_id else ())
        grouped = defaultdict(list)
        for row in rows:
            grouped[row["mission_id"]].append(employee_from_row(row))
        return grouped

    def crew(self, mission_id):
        return self._crew_objects(mission_id).get(mission_id, [])

    def crew_ids(self, mission_id):
        return [m.id for m in self.crew(mission_id)]

    def list_rows(self):
        rows = self.db.query(
            "SELECT m.*, r.name AS rocket_name, c.title AS contract_title, "
            "(SELECT COUNT(*) FROM MissionCrew mc WHERE mc.mission_id = m.id) AS crew_count "
            "FROM Missions m JOIN Rockets r ON r.id = m.rocket_id "
            "LEFT JOIN Contracts c ON c.id = m.contract_id ORDER BY m.launch_date DESC, m.id DESC")
        rockets = {r.id: r for r in self.rockets.load_all()}
        crews = self._crew_objects()
        for row in rows:
            row["contract_title"] = row["contract_title"] or "—"
            if row["status"] == S.MISSION_PLANNED:     # koszt planowanych liczony na bieżąco
                cost = self.calc.breakdown(rockets[row["rocket_id"]], row["payload_kg"], row["destination"],
                                           row["duration_days"], crews.get(row["id"], [])).total
                if abs(cost - row["cost"]) > 0.5:
                    self.db.execute("UPDATE Missions SET cost = ? WHERE id = ?", (cost, row["id"]))
                row["cost"] = cost
        return rows

    def analyze(self, mission_id):
        mission = self.get(mission_id)
        rocket = self.rockets.load(mission["rocket_id"])
        crew = self.crew(mission_id)
        return MissionAnalysis(
            self.calc.breakdown(rocket, mission["payload_kg"], mission["destination"],
                                mission["duration_days"], crew),
            self.calc.success_probability(rocket, mission["destination"], crew),
            self.calc.launch_issues(rocket, mission["payload_kg"], crew), crew)

    # ---- reguły CRUD
    def check(self, data, rec_id=None):
        errors = {}
        rocket_row = self.db.query_one("SELECT id FROM Rockets WHERE id = ?", (data["rocket_id"],))
        if not rocket_row:
            errors["rocket_id"] = "Wybrana rakieta nie istnieje."
        else:
            capacity = self.rockets.load(data["rocket_id"]).payload_capacity
            if data["payload_kg"] > capacity:
                errors["payload_kg"] = (f"Ładunek przekracza pojemność rakiety ({capacity:,.0f} kg)."
                                        .replace(",", " "))
        if data.get("contract_id"):
            contract = self.db.query_one("SELECT * FROM Contracts WHERE id = ?", (data["contract_id"],))
            current = self.db.query_one("SELECT contract_id FROM Missions WHERE id = ?", (rec_id,)) if rec_id else None
            if not contract:
                errors["contract_id"] = "Wybrany kontrakt nie istnieje."
            elif contract["status"] != "Przyjęty" and not (current and current["contract_id"] == contract["id"]):
                errors["contract_id"] = "Do misji można przypisać tylko kontrakt o statusie „Przyjęty”."
            elif data["payload_kg"] < contract["required_payload_kg"]:
                errors["payload_kg"] = (f"Kontrakt wymaga ładunku min. {contract['required_payload_kg']:,.0f} kg."
                                        .replace(",", " "))
        else:
            data["contract_id"] = None
        if errors:
            raise ValidationError("\n".join(errors.values()), errors)

    def before_update(self, row):
        if row["status"] != S.MISSION_PLANNED:
            raise BusinessError("Edytować można tylko misje o statusie „Planowana”.")

    # ---- załoga
    def set_crew(self, mission_id, employee_ids):
        mission = self.get(mission_id)
        if mission["status"] != S.MISSION_PLANNED:
            raise BusinessError("Załogę można zmieniać tylko w misjach planowanych.")
        ids = list(dict.fromkeys(employee_ids))
        if len(ids) > self.calc.MAX_CREW:
            raise BusinessError(f"Maksymalny rozmiar załogi to {self.calc.MAX_CREW} osób.")
        for emp_id in ids:
            emp = self.db.query_one("SELECT * FROM Employees WHERE id = ?", (emp_id,))
            if not emp:
                raise NotFoundError(f"Pracownik #{emp_id} nie istnieje.")
            if emp["status"] != "Aktywny":
                raise BusinessError(f"{emp['first_name']} {emp['last_name']} ma status „{emp['status']}”.")
            clash = self.db.query_one(
                "SELECT m.name FROM MissionCrew mc JOIN Missions m ON m.id = mc.mission_id "
                "WHERE mc.employee_id = ? AND m.id <> ? AND m.status = 'Planowana' AND m.launch_date = ?",
                (emp_id, mission_id, mission["launch_date"]))
            if clash:
                raise BusinessError(f"{emp['first_name']} {emp['last_name']} jest już przydzielony(a) do misji "
                                    f"„{clash['name']}” w tym samym dniu.")
        with self.db.transaction():
            self.db.execute("DELETE FROM MissionCrew WHERE mission_id = ?", (mission_id,))
            for emp_id in ids:
                self.db.execute("INSERT INTO MissionCrew(mission_id, employee_id) VALUES (?, ?)",
                                (mission_id, emp_id))
            self.db.audit("Zmieniono załogę", self.entity, f"#{mission_id} {mission['name']} ({len(ids)} osób)")

    # ---- start i anulowanie
    def launch(self, mission_id, rng=None):
        """Przeprowadza start i zapisuje jego wynik w historii oraz budżecie."""
        rng = rng or random
        mission = self.get(mission_id)
        if mission["status"] != S.MISSION_PLANNED:
            raise BusinessError("Wystartować można tylko misję o statusie „Planowana”.")
        analysis = self.analyze(mission_id)
        if analysis.issues:
            raise BusinessError("Nie można wystartować:\n• " + "\n• ".join(analysis.issues))
        cost = analysis.cost
        if cost > self.finance.balance():
            raise BusinessError(f"Niewystarczający budżet: koszt misji {cost:,.0f} $, "
                                f"saldo {self.finance.balance():,.0f} $.".replace(",", " "))
        roll = rng.random()
        success = roll < analysis.probability
        contract = (self.db.query_one("SELECT * FROM Contracts WHERE id = ?", (mission["contract_id"],))
                    if mission["contract_id"] else None)
        reward = contract["reward"] if contract and success else 0.0
        penalty = contract["penalty"] if contract and not success else 0.0
        result = LaunchResult(success, analysis.probability, roll, cost, reward, penalty)
        rocket_name = self.rockets.get(mission["rocket_id"])["name"]
        with self.db.transaction():
            today = date.today().isoformat()
            self.finance.post(f"Koszt misji {mission['name']}", "Misja", -cost, today)
            if reward:
                self.finance.post(f"Nagroda za kontrakt – {mission['name']}", "Kontrakt", reward, today)
            if penalty:
                self.finance.post(f"Kara umowna – {mission['name']}", "Kontrakt", -penalty, today)
            if contract:
                self.db.execute("UPDATE Contracts SET status = ? WHERE id = ?",
                                ("Zrealizowany" if success else "Nieudany", contract["id"]))
            status = S.MISSION_OK if success else S.MISSION_FAILED
            self.db.execute("UPDATE Missions SET status = ?, cost = ? WHERE id = ?", (status, cost, mission_id))
            self.db.execute(
                "INSERT INTO MissionHistory(mission_id, mission_name, rocket_name, destination, launch_date, outcome,"
                " cost, reward, penalty, profit, success_probability, crew_size) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (mission_id, mission["name"], rocket_name, mission["destination"], mission["launch_date"],
                 "Sukces" if success else "Porażka", cost, reward, penalty, result.profit,
                 analysis.probability, len(analysis.crew)))
            self.db.audit("Start misji", self.entity, f"#{mission_id} {mission['name']} → {status}")
        return result

    def cancel(self, mission_id):
        mission = self.get(mission_id)
        if mission["status"] != S.MISSION_PLANNED:
            raise BusinessError("Anulować można tylko misję o statusie „Planowana”.")
        rocket_name = self.rockets.get(mission["rocket_id"])["name"]
        with self.db.transaction():
            self.db.execute("UPDATE Missions SET status = ?, cost = 0 WHERE id = ?", (S.MISSION_CANCELLED, mission_id))
            self.db.execute(
                "INSERT INTO MissionHistory(mission_id, mission_name, rocket_name, destination, launch_date, outcome,"
                " cost, reward, penalty, profit, success_probability, crew_size) VALUES (?,?,?,?,?,'Anulowana',0,0,0,0,0,0)",
                (mission_id, mission["name"], rocket_name, mission["destination"], mission["launch_date"]))
            self.db.audit("Anulowano", self.entity, f"#{mission_id} {mission['name']}")


# ====================================================================== HISTORIA, DZIENNIK, STATYSTYKI
class HistoryService(Repository):
    """Udostępnia zakończone misje zapisane w historii."""
    table, entity, fields = "MissionHistory", "Wpis historii", S.HISTORY_FIELDS
    label_keys = ("mission_name",)
    importable = False

    def list_rows(self):
        return self.db.query("SELECT * FROM MissionHistory ORDER BY launch_date DESC, id DESC")


class AuditService(Repository):
    """Udostępnia wpisy dziennika zmian."""
    table, entity, fields = "AuditLog", "Dziennik", []
    importable = False

    def list_rows(self):
        return self.db.query("SELECT * FROM AuditLog ORDER BY id DESC LIMIT 2000")


class StatsService:
    """Przygotowuje podsumowania i dane do wykresów."""
    def __init__(self, db):
        self.db = db

    def summary(self):
        row = self.db.query_one(
            "SELECT COUNT(*) AS launches, "
            "COALESCE(SUM(outcome = 'Sukces'), 0) AS successes, COALESCE(SUM(outcome = 'Porażka'), 0) AS failures, "
            "COALESCE(SUM(cost), 0) AS cost, COALESCE(SUM(reward), 0) AS reward, "
            "COALESCE(SUM(penalty), 0) AS penalty, COALESCE(SUM(profit), 0) AS profit "
            "FROM MissionHistory WHERE outcome <> 'Anulowana'")
        row["cancelled"] = self.db.query_one(
            "SELECT COUNT(*) AS n FROM MissionHistory WHERE outcome = 'Anulowana'")["n"]
        row["success_rate"] = 100.0 * row["successes"] / row["launches"] if row["launches"] else 0.0
        return row

    def by_rocket(self):
        return self.db.query(
            "SELECT rocket_name AS label, COUNT(*) AS launches, SUM(outcome = 'Sukces') AS successes, "
            "100.0 * SUM(outcome = 'Sukces') / COUNT(*) AS rate FROM MissionHistory "
            "WHERE outcome <> 'Anulowana' GROUP BY rocket_name ORDER BY rate DESC")

    def by_destination(self):
        return self.db.query(
            "SELECT destination AS label, COUNT(*) AS launches FROM MissionHistory "
            "WHERE outcome <> 'Anulowana' GROUP BY destination ORDER BY launches DESC")

    def profit_timeline(self):
        return self.db.query("SELECT mission_name AS label, profit AS value FROM MissionHistory "
                             "WHERE outcome <> 'Anulowana' ORDER BY launch_date, id")


class ServiceHub:
    """Łączy wszystkie usługi, z których korzysta interfejs aplikacji."""

    def __init__(self, db):
        self.db = db
        self.auth = AuthService(db)
        self.rockets = RocketService(db)
        self.parts = PartService(db)
        self.employees = EmployeeService(db)
        self.contracts = ContractService(db)
        self.finance = FinanceService(db)
        self.missions = MissionService(db, self.rockets, self.finance)
        self.history = HistoryService(db)
        self.audit = AuditService(db)
        self.stats = StatsService(db)
