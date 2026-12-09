"""Oblicza koszt misji, szansę powodzenia i gotowość do startu."""
from core.models import G  # noqa: F401  (stała używana pośrednio w Rocket)
from core.schemas import DESTINATIONS


class CostBreakdown:
    """Przechowuje koszty misji rozdzielone na kilka prostych pozycji."""

    def __init__(self, refurbishment, fuel, payload_handling, crew, ground):
        self.refurbishment = refurbishment
        self.fuel = fuel
        self.payload_handling = payload_handling
        self.crew = crew
        self.ground = ground

    @property
    def total(self):
        return self.refurbishment + self.fuel + self.payload_handling + self.crew + self.ground

    def items(self):
        return [
            ("Zużycie/odnowienie rakiety", self.refurbishment),
            ("Paliwo", self.fuel),
            ("Obsługa ładunku", self.payload_handling),
            ("Załoga", self.crew),
            ("Naziemna obsługa misji", self.ground),
        ]


class MissionCalculator:
    """Oblicza koszt misji, szansę powodzenia i warunki startu."""
    REFURBISHMENT_RATE = 0.06       # % kosztu budowy rakiety zużywane w jednej misji
    FUEL_PRICE_PER_KG = 2.0
    PAYLOAD_RATE_PER_KG = 1200.0    # razy mnożnik celu
    GROUND_BASE = 200_000.0
    GROUND_PER_DAY = 25_000.0
    MIN_THRUST_TO_WEIGHT = 1.2
    MAX_CREW = 8
    OPERATIONAL_RISK = 0.03         # stałe ryzyko operacyjne każdego startu

    @staticmethod
    def destination_factor(destination):
        """Zwraca mnożnik kosztu i trudności dla wybranego celu misji."""
        return DESTINATIONS.get(destination, 1.0)

    def breakdown(self, rocket, payload_kg, destination, duration_days, crew):
        """Przygotowuje zestawienie kosztów planowanej misji."""
        factor = self.destination_factor(destination)
        return CostBreakdown(
            refurbishment=rocket.total_cost * self.REFURBISHMENT_RATE,
            fuel=rocket.fuel_mass_kg * self.FUEL_PRICE_PER_KG,
            payload_handling=payload_kg * self.PAYLOAD_RATE_PER_KG * factor,
            crew=sum(member.mission_cost(duration_days) for member in crew),
            ground=self.GROUND_BASE + self.GROUND_PER_DAY * duration_days,
        )

    def success_probability(self, rocket, destination, crew):
        """Szacuje szansę powodzenia na podstawie rakiety, celu i doświadczenia."""
        base = rocket.reliability / 100.0
        penalty = min(0.40, 0.025 * (self.destination_factor(destination) - 1))
        avg_experience = sum(m.experience_years for m in crew) / len(crew) if crew else 0
        bonus = min(0.03, avg_experience * 0.003)
        return max(0.05, min(0.98, base - self.OPERATIONAL_RISK - penalty + bonus))

    def launch_issues(self, rocket, payload_kg, crew):
        """Lista przeszkód uniemożliwiających start (pusta = można startować)."""
        issues = []
        if rocket.status != "Gotowa":
            issues.append(f"Rakieta „{rocket.name}” ma status „{rocket.status}” (wymagany: Gotowa).")
        if rocket.total_thrust <= 0:
            issues.append("Rakieta nie ma żadnego silnika.")
        elif rocket.thrust_to_weight(payload_kg) < self.MIN_THRUST_TO_WEIGHT:
            issues.append(f"Za mały stosunek ciągu do masy ({rocket.thrust_to_weight(payload_kg):.2f} < "
                          f"{self.MIN_THRUST_TO_WEIGHT}).")
        if payload_kg > rocket.payload_capacity:
            issues.append(f"Ładunek {payload_kg:,.0f} kg przekracza pojemność rakiety "
                          f"({rocket.payload_capacity:,.0f} kg).".replace(",", " "))
        if not crew:
            issues.append("Nie przydzielono żadnego pracownika.")
        elif len(crew) > self.MAX_CREW:
            issues.append(f"Załoga przekracza limit {self.MAX_CREW} osób.")
        inactive = [m.full_name for m in crew if not m.is_active]
        if inactive:
            issues.append("Nieaktywni pracownicy w załodze: " + ", ".join(inactive) + ".")
        return issues
