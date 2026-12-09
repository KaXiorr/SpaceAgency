"""Opisuje rakiety, ich części i pracowników agencji."""
G = 9.81  # m/s^2


# ============================================================ CZĘŚCI RAKIETY
class Part:
    """Bazowa część rakiety. Podklasy Engine i Module nadpisują wkład w ciąg i ładunek."""
    part_type = "Część"

    def __init__(self, part_id, rocket_id, name, mass_kg, cost, reliability, quantity=1):
        self._id = part_id
        self._rocket_id = rocket_id
        self._name = name
        self._mass_kg = float(mass_kg)
        self._cost = float(cost)
        self._reliability = 0.0
        self._quantity = 1
        self.reliability = reliability      # settery walidują zakres
        self.quantity = quantity

    @property
    def id(self):
        return self._id

    @property
    def name(self):
        return self._name

    @property
    def quantity(self):
        return self._quantity

    @quantity.setter
    def quantity(self, value):
        if int(value) < 1:
            raise ValueError("Ilość musi być dodatnia")
        self._quantity = int(value)

    @property
    def reliability(self):
        return self._reliability

    @reliability.setter
    def reliability(self, value):
        if not 0 <= float(value) <= 100:
            raise ValueError("Niezawodność musi mieścić się w 0–100")
        self._reliability = float(value)

    @property
    def total_mass(self):
        return self._mass_kg * self._quantity

    @property
    def total_cost(self):
        return self._cost * self._quantity

    @property
    def total_thrust(self):
        return 0.0

    @property
    def payload_capacity(self):
        return 0.0

    def describe(self):
        return f"{self._quantity}× {self._name}"

    @staticmethod
    def from_row(row):
        cls = Engine if row["part_type"] == "Silnik" else Module
        common = (row["id"], row["rocket_id"], row["name"], row["mass_kg"], row["cost"],
                  row["reliability"], row["quantity"])
        if cls is Engine:
            return Engine(*common, thrust_kn=row["thrust_kn"])
        return Module(*common, payload_kg=row["payload_kg"])


class Engine(Part):
    """Część rakiety, która dodaje ciąg silników."""
    part_type = "Silnik"

    def __init__(self, *args, thrust_kn=0.0):
        super().__init__(*args)
        self._thrust_kn = float(thrust_kn)

    @property
    def total_thrust(self):
        return self._thrust_kn * self.quantity

    def describe(self):
        return f"{super().describe()} (silnik, {self.total_thrust:,.0f} kN)".replace(",", " ")


class Module(Part):
    """Część rakiety zwiększająca dostępną pojemność ładunku."""
    part_type = "Moduł"

    def __init__(self, *args, payload_kg=0.0):
        super().__init__(*args)
        self._payload_kg = float(payload_kg)

    @property
    def payload_capacity(self):
        return self._payload_kg * self.quantity

    def describe(self):
        extra = f", ładunek {self.payload_capacity:,.0f} kg" if self._payload_kg else ""
        return f"{super().describe()} (moduł{extra})".replace(",", " ")


# ============================================================ RAKIETA
class Rocket:
    """Opisuje rakietę oraz jej części i podstawowe parametry."""

    def __init__(self, rocket_id, name, fuel_type, stages, fuel_mass_kg, status,
                 notes="", created_at="", parts=None):
        self.id = rocket_id
        self.name = name
        self.fuel_type = fuel_type
        self.stages = stages
        self.fuel_mass_kg = float(fuel_mass_kg)
        self.status = status
        self.notes = notes
        self.created_at = created_at
        self._parts = list(parts or [])

    @classmethod
    def from_rows(cls, row, part_rows):
        return cls(row["id"], row["name"], row["fuel_type"], row["stages"], row["fuel_mass_kg"],
                   row["status"], row.get("notes", ""), row.get("created_at", ""),
                   [Part.from_row(p) for p in part_rows])

    @property
    def parts(self):
        return tuple(self._parts)          # enkapsulacja: lista tylko do odczytu

    def add_part(self, part):
        self._parts.append(part)

    @property
    def total_cost(self):
        return sum(p.total_cost for p in self._parts)

    @property
    def dry_mass(self):
        return sum(p.total_mass for p in self._parts)

    @property
    def total_thrust(self):
        return sum(p.total_thrust for p in self._parts)

    @property
    def payload_capacity(self):
        return sum(p.payload_capacity for p in self._parts)

    @property
    def reliability(self):
        """Niezawodność ważona kosztem części (droższe elementy mają większy wpływ)."""
        weight = sum(p.total_cost for p in self._parts)
        if weight <= 0:
            return 0.0 if not self._parts else sum(p.reliability for p in self._parts) / len(self._parts)
        return sum(p.reliability * p.total_cost for p in self._parts) / weight

    def thrust_to_weight(self, payload_kg=0.0):
        mass = self.dry_mass + self.fuel_mass_kg + payload_kg
        return 0.0 if mass <= 0 else self.total_thrust * 1000 / (G * mass)

    def to_row(self):
        return {
            "id": self.id, "name": self.name, "fuel_type": self.fuel_type, "stages": self.stages,
            "fuel_mass_kg": self.fuel_mass_kg, "status": self.status, "notes": self.notes,
            "created_at": self.created_at, "parts_count": len(self._parts),
            "total_cost": self.total_cost, "total_thrust": self.total_thrust,
            "payload_capacity": self.payload_capacity, "reliability": self.reliability,
            "twr": self.thrust_to_weight(), "dry_mass": self.dry_mass,
        }


# ============================================================ PERSONEL (polimorfizm)
class Employee:
    """Pracownik. Koszt udziału w misji zależy od roli – patrz podklasy."""
    role = "Pracownik"
    MULTIPLIER = 1.0          # dodatek za ryzyko/odpowiedzialność
    MAX_BILLABLE_DAYS = None  # None = płatne za całą misję

    def __init__(self, emp_id, first_name, last_name, daily_rate, experience_years, status="Aktywny"):
        self.id = emp_id
        self.first_name = first_name
        self.last_name = last_name
        self._daily_rate = float(daily_rate)
        self.experience_years = int(experience_years)
        self.status = status

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"

    @property
    def daily_rate(self):
        return self._daily_rate

    @property
    def is_active(self):
        return self.status == "Aktywny"

    def billable_days(self, duration_days):
        if self.MAX_BILLABLE_DAYS is None:
            return duration_days
        return min(duration_days, self.MAX_BILLABLE_DAYS)

    def mission_cost(self, duration_days):
        return self._daily_rate * self.MULTIPLIER * self.billable_days(duration_days)


class Astronaut(Employee):
    """Pracownik rozliczany według stawki dla astronautów."""
    role = "Astronauta"
    MULTIPLIER = 1.5


class Pilot(Employee):
    """Pracownik rozliczany według stawki dla pilotów."""
    role = "Pilot"
    MULTIPLIER = 1.3


class Engineer(Employee):
    """Inżynier pracujący przy starcie i pierwszych dniach misji."""
    role = "Inżynier"
    MAX_BILLABLE_DAYS = 7      # inżynierowie pracują przy starcie i pierwszych dniach lotu


class FlightController(Employee):
    """Kontroler lotu wspierający misję z centrum kontroli."""
    role = "Kontroler lotu"
    MAX_BILLABLE_DAYS = 14


ROLE_CLASSES = {c.role: c for c in (Astronaut, Pilot, Engineer, FlightController)}


def employee_from_row(row):
    """Tworzy właściwy rodzaj pracownika na podstawie wiersza z bazy."""
    cls = ROLE_CLASSES.get(row["role"], Employee)
    return cls(row["id"], row["first_name"], row["last_name"], row["daily_rate"],
               row["experience_years"], row["status"])
