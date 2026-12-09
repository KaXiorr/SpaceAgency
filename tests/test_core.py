"""Sprawdza obliczenia, zapisywanie danych, konta i import plików."""

import os
import tempfile
import unittest

from core.auth import hash_password, verify_password
from core.csv_io import export_csv, import_csv
from core.database import Database
from core.errors import BusinessError, NotFoundError, ValidationError
from core.reports import PdfReport, REPORTLAB_OK
from core.services import ServiceHub


class FixedRng:
    """Generator zwracający stały wynik, przydatny w testach startu."""

    def __init__(self, value):
        self.value = value

    def random(self):
        return self.value


class CoreTests(unittest.TestCase):
    """Zestaw testów dla najważniejszych funkcji aplikacji."""

    def setUp(self):
        self.db = Database(":memory:").connect()
        self.s = ServiceHub(self.db)

    # ---------------- auth
    def test_password_hashing(self):
        h = hash_password("tajne123")
        self.assertNotIn("tajne123", h)
        self.assertTrue(verify_password("tajne123", h))
        self.assertFalse(verify_password("inne", h))
        self.assertNotEqual(h, hash_password("tajne123"))   # losowa sól

    def test_register_and_login(self):
        self.s.auth.register("ola", "haslo123", "haslo123")
        self.assertEqual(self.s.auth.authenticate("OLA", "haslo123").username, "ola")
        with self.assertRaises(BusinessError):
            self.s.auth.authenticate("ola", "zle")
        with self.assertRaises(ValidationError):
            self.s.auth.register("ola", "haslo123", "haslo123")
        with self.assertRaises(ValidationError):
            self.s.auth.register("x", "123", "123")
        self.assertTrue(self.s.auth.authenticate("admin", "admin123").is_admin)

    # ---------------- CRUD + walidacja
    def test_rocket_crud(self):
        rid = self.s.rockets.create({"name": "Test-1", "fuel_type": "RP-1 / LOX", "stages": "2",
                                     "fuel_mass_kg": "1000,5", "status": "Prototyp", "notes": ""})
        self.assertEqual(self.s.rockets.get(rid)["fuel_mass_kg"], 1000.5)
        self.s.rockets.update(rid, {"name": "Test-2", "fuel_type": "RP-1 / LOX", "stages": 3,
                                    "fuel_mass_kg": 10, "status": "Gotowa", "notes": "x"})
        self.assertEqual(self.s.rockets.get(rid)["name"], "Test-2")
        self.s.rockets.delete(rid)
        with self.assertRaises(NotFoundError):
            self.s.rockets.get(rid)

    def test_validation_errors(self):
        with self.assertRaises(ValidationError) as ctx:
            self.s.rockets.create({"name": "", "fuel_type": "x", "stages": "abc", "fuel_mass_kg": "-5",
                                   "status": "Gotowa"})
        self.assertEqual(set(ctx.exception.errors), {"name", "fuel_type", "stages", "fuel_mass_kg"})
        with self.assertRaises(BusinessError):            # unikalna nazwa
            self.s.rockets.create({"name": "sokół-9", "fuel_type": "RP-1 / LOX", "stages": 1,
                                   "fuel_mass_kg": 1, "status": "Gotowa"})
        with self.assertRaises(ValidationError):          # data
            self.s.employees.create({"first_name": "A", "last_name": "B", "role": "Pilot", "daily_rate": 500,
                                     "experience_years": 1, "status": "Aktywny", "hire_date": "2020-13-40"})

    def test_part_rules_and_cascade(self):
        with self.assertRaises(ValidationError):
            self.s.parts.create({"rocket_id": 1, "name": "X", "part_type": "Silnik", "quantity": 1,
                                 "mass_kg": 10, "cost": 1, "reliability": 90, "thrust_kn": 0})
        before = len(self.s.parts.list())
        with self.assertRaises(BusinessError):            # rakieta użyta w misjach
            self.s.rockets.delete(1)
        rid = self.s.rockets.create({"name": "Tmp", "fuel_type": "RP-1 / LOX", "stages": 1, "fuel_mass_kg": 1,
                                     "status": "Prototyp"})
        self.s.parts.create({"rocket_id": rid, "name": "E", "part_type": "Silnik", "quantity": 2, "mass_kg": 5,
                             "cost": 10, "reliability": 90, "thrust_kn": 5})
        self.s.rockets.delete(rid)                        # kasuje też części (ON DELETE CASCADE)
        self.assertEqual(len(self.s.parts.list()), before)

    def test_delete_employee_removes_crew_links(self):
        n = self.db.query_one("SELECT COUNT(*) n FROM MissionCrew WHERE employee_id = 1")["n"]
        self.assertGreater(n, 0)
        self.s.employees.delete(1)
        self.assertEqual(self.db.query_one("SELECT COUNT(*) n FROM MissionCrew WHERE employee_id = 1")["n"], 0)

    # ---------------- obliczenia
    def test_rocket_computations(self):
        rocket = self.s.rockets.load(1)
        self.assertAlmostEqual(rocket.total_thrust, 9 * 845 + 934)
        self.assertEqual(rocket.payload_capacity, 15000)
        self.assertGreater(rocket.thrust_to_weight(5000), 1.2)
        self.assertEqual(rocket.total_cost, 9_000_000 + 1_500_000 + 3_000_000 + 2_000_000)

    def test_mission_cost_polymorphism(self):
        analysis = self.s.missions.analyze(7)             # Nova-1, 10 dni
        names = {type(m).__name__ for m in analysis.crew}
        self.assertEqual(names, {"Astronaut", "Pilot", "Engineer", "FlightController"})
        astro = next(m for m in analysis.crew if type(m).__name__ == "Astronaut")
        engineer = next(m for m in analysis.crew if type(m).__name__ == "Engineer")
        self.assertEqual(astro.mission_cost(10), 1800 * 1.5 * 10)
        self.assertEqual(engineer.mission_cost(10), 1400 * 7)
        self.assertGreater(analysis.cost, 0)
        self.assertEqual(analysis.issues, [])
        self.assertTrue(0 < analysis.probability < 1)

    def test_mission_rules(self):
        base = {"name": "M", "rocket_id": 2, "contract_id": "", "destination": "Mars", "payload_kg": 5000,
                "duration_days": 5, "launch_date": "2027-05-01"}
        with self.assertRaises(ValidationError) as ctx:   # ładunek > pojemność Orion Lite (300 kg)
            self.s.missions.create(base)
        self.assertIn("payload_kg", ctx.exception.errors)
        with self.assertRaises(ValidationError):          # kontrakt w statusie Oferta
            self.s.missions.create({**base, "payload_kg": 12000, "rocket_id": 3, "contract_id": 3})

    def test_crew_rules(self):
        with self.assertRaises(BusinessError):            # pracownik na urlopie
            self.s.missions.set_crew(6, [8])
        with self.assertRaises(BusinessError):            # ta sama doba -> konflikt
            self.s.missions.create({"name": "Kolizja", "rocket_id": 2, "destination": "Mars", "payload_kg": 100,
                                    "duration_days": 5, "launch_date": "2027-01-20"})
            mid = self.db.query_one("SELECT id FROM Missions WHERE name='Kolizja'")["id"]
            self.s.missions.set_crew(mid, [2])

    # ---------------- start misji
    def test_launch_success_and_failure(self):
        balance = self.s.finance.balance()
        res = self.s.missions.launch(6, rng=FixedRng(0.0))   # AgroSat-1 – sukces
        self.assertTrue(res.success)
        self.assertAlmostEqual(self.s.finance.balance(), balance - res.cost + 4_500_000)
        self.assertEqual(self.s.contracts.get(4)["status"], "Zrealizowany")
        self.assertEqual(self.s.missions.get(6)["status"], "Zakończona sukcesem")
        hist = self.db.query_one("SELECT * FROM MissionHistory WHERE mission_id = 6")
        self.assertEqual(hist["outcome"], "Sukces")
        with self.assertRaises(BusinessError):            # nie można ponownie
            self.s.missions.launch(6)

        balance = self.s.finance.balance()
        res = self.s.missions.launch(7, rng=FixedRng(0.9999))  # Nova-1 – porażka z karą
        self.assertFalse(res.success)
        self.assertAlmostEqual(self.s.finance.balance(), balance - res.cost - 3_000_000)
        self.assertEqual(self.s.contracts.get(1)["status"], "Nieudany")

    def test_launch_blocked(self):
        self.s.missions.set_crew(8, [])
        with self.assertRaises(BusinessError) as ctx:
            self.s.missions.launch(8)
        self.assertIn("pracownika", str(ctx.exception))
        self.s.missions.set_crew(8, [1])
        self.db.execute("UPDATE Transactions SET amount = -1000000000 WHERE id = 1")   # brak środków
        with self.assertRaises(BusinessError) as ctx:
            self.s.missions.launch(8)
        self.assertIn("budżet", str(ctx.exception))

    def test_cancel_and_edit_restrictions(self):
        self.s.missions.cancel(6)
        self.assertEqual(self.s.missions.get(6)["status"], "Anulowana")
        with self.assertRaises(BusinessError):
            self.s.missions.update(6, {"name": "x", "rocket_id": 1, "destination": "Mars", "payload_kg": 1,
                                       "duration_days": 1, "launch_date": "2027-01-01"})

    # ---------------- kontrakty, statystyki, audyt
    def test_contract_status_flow(self):
        self.s.contracts.set_status(3, "Przyjęty")
        with self.assertRaises(BusinessError):
            self.s.contracts.set_status(3, "Przyjęty")
        self.s.contracts.set_status(3, "Anulowany")

    def test_stats_and_audit(self):
        st = self.s.stats.summary()
        self.assertEqual((st["launches"], st["successes"], st["failures"], st["cancelled"]), (4, 3, 1, 1))
        self.assertAlmostEqual(st["success_rate"], 75.0)
        self.assertTrue(self.s.stats.by_rocket())
        self.s.rockets.create({"name": "Audyt", "fuel_type": "RP-1 / LOX", "stages": 1, "fuel_mass_kg": 1,
                               "status": "Prototyp"})
        self.assertTrue(any(a["entity"] == "Rakieta" and a["action"] == "Dodano" for a in self.s.audit.list_rows()))

    def test_balance_matches_transactions(self):
        self.assertGreater(self.s.finance.balance(), 100_000_000)
        with self.assertRaises(ValidationError):
            self.s.finance.create({"tx_date": "2026-12-01", "description": "x", "category": "Inne", "amount": 0})

    # ---------------- CSV i PDF
    def test_csv_roundtrip_and_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "emp.csv")
            export_csv(self.s.employees, path)
            before = len(self.s.employees.list())
            res = import_csv(self.s.employees, path)       # wczytanie tych samych danych -> poprawne wiersze
            self.assertEqual(res.imported, before)
            bad = os.path.join(tmp, "bad.csv")
            with open(bad, "w", encoding="utf-8") as f:
                f.write("first_name;last_name;role;daily_rate;experience_years;status;hire_date\n"
                        "Jan;Test;Pilot;1000;2;Aktywny;2024-01-01\n"
                        "Zły;Wiersz;Wróżka;abc;2;Aktywny;2024-01-01\n")
            res = import_csv(self.s.employees, bad)
            self.assertEqual(res.imported, 1)
            self.assertEqual(len(res.errors), 1)
            self.assertIn("Wiersz 3", res.errors[0])

    @unittest.skipUnless(REPORTLAB_OK, "brak reportlab")
    def test_pdf(self):
        with tempfile.TemporaryDirectory() as tmp:
            for scope in ("full", "missions", "finance"):
                path = os.path.join(tmp, f"{scope}.pdf")
                PdfReport(self.s).generate(path, scope, include_chart=True)
                with open(path, "rb") as f:
                    self.assertTrue(f.read(5) == b"%PDF-")

    def test_persistence(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "a.db")
            db = Database(path).connect()
            ServiceHub(db).rockets.create({"name": "Trwała", "fuel_type": "RP-1 / LOX", "stages": 1,
                                           "fuel_mass_kg": 1, "status": "Prototyp"})
            db.close()
            db2 = Database(path).connect()
            self.assertTrue(any(r["name"] == "Trwała" for r in ServiceHub(db2).rockets.list()))
            db2.close()


if __name__ == "__main__":
    unittest.main()
