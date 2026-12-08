# SpaceAgency – menedżer prywatnej agencji kosmicznej

Aplikacja desktopowa (Python 3.10+, **Tkinter + SQLite**) do zarządzania rakietami, misjami, personelem,
kontraktami i finansami prywatnej firmy kosmicznej.

<img width="1919" height="1013" alt="image" src="https://github.com/user-attachments/assets/43ef461f-df47-4380-8b2c-243169dd24aa" />


## Uruchomienie
```
pip install -r requirements.txt     # tylko reportlab (raporty PDF)
python main.py
```
Tkinter jest w standardowej instalacji Pythona (Linux: `sudo apt install python3-tk`).
Konto demo: **admin / admin123** (administrator – może usuwać dane). Można też utworzyć konto operatora
przyciskiem „Utwórz konto” (operator nie usuwa danych). Przy pierwszym starcie baza `data/spaceagency.db`
jest tworzona i wypełniana danymi demonstracyjnymi.

Testy logiki (bez GUI): `python -m unittest discover -s tests -v`

## Wygląd i animacje
* Logowanie na animowanym gwiezdnym niebie (migotanie, dryf, meteory); „potrząśnięcie” karty przy błędnym haśle.
* Menu boczne z ikonami wektorowymi, płynnym hoverem i animowanym wskaźnikiem aktywnego widoku.
* Płynne przejścia między widokami, powiadomienia (toast) wjeżdżające z prawej, stylizowane okna dialogowe z fade-in.
* Pulpit: baner z orbitującym satelitą, liczniki KPI „liczące” do wartości; wykresy statystyk animowane.
* Start misji: animacja odliczania, wznoszenia z dymem i płomieniem, wejścia na orbitę albo eksplozji.
* Raport PDF: jeśli brakuje `reportlab`, aplikacja proponuje jego automatyczną instalację (pip).
* Animacje wyłączysz ustawiając `ANIMATIONS = False` w `gui/anim.py`.

## Struktura
```
main.py                 punkt startowy
core/                   logika – zero zależności od GUI
  database.py           SQLite: schemat, transakcje, dane demo, dziennik zmian
  schemas.py            słowniki + specyfikacje pól (FieldSpec) wszystkich encji
  validation.py         FieldSpec.parse / validate_record (jedno źródło walidacji)
  models.py             Part -> Engine/Module, Rocket, Employee -> Astronaut/Pilot/Engineer/FlightController
  calculator.py         koszt misji, szansa powodzenia, warunki startu
  services.py           Repository (CRUD) + serwisy domenowe, start/anulowanie misji, statystyki
  auth.py               konta, hashowanie haseł PBKDF2-HMAC-SHA256 + sól
  csv_io.py             eksport/import CSV z walidacją wierszy
  reports.py            raport PDF (reportlab)
gui/
  theme.py              wspólne kolory, czcionki, style ttk
  widgets.py            FormDialog (formularz modalny), wykresy Canvas, formatowanie
  crud.py               CrudView – wspólny widok tabeli (szukanie/filtry/sortowanie/CRUD)
  app.py                logowanie, menu boczne, pasek stanu
  views/                Pulpit, Rakiety, Części, Misje, Personel, Kontrakty, Budżet, Historia,
                        Statystyki, Raporty i dane, Dziennik zmian
tests/test_core.py      19 testów jednostkowych logiki
tests/smoke_gui_fake.py uruchamia kod GUI na atrapie tkintera (do CI bez ekranu)
```

## Tabele SQLite
`Rockets`, `RocketParts`, `Missions`, `Employees`, `Contracts`, `MissionHistory` (wymagane) oraz pomocnicze:
`MissionCrew` (załoga, relacja N:M), `Transactions` (budżet), `Users`, `AuditLog`.
Klucze obce: `RocketParts→Rockets` (CASCADE), `Missions→Rockets` (RESTRICT), `Missions→Contracts` (SET NULL),
`MissionCrew→Missions/Employees` (CASCADE), `MissionHistory→Missions` (SET NULL).

## Funkcjonalności (10 z listy)
1. Rakiety – CRUD, panel szczegółów (ciąg, masa, TWR, niezawodność, koszt).
2. Silniki i moduły – CRUD części; silnik daje ciąg, moduł pojemność ładunku (dziedziczenie).
3. Misje – tworzenie z walidacją (pojemność rakiety, wymagania kontraktu), edycja, anulowanie, start.
4. Załoga – przydział pracowników (tylko aktywni, brak konfliktu terminów, max 8 osób).
5. Budżet – saldo = suma transakcji; operacje ręczne + automatyczne księgowanie misji.
6. Koszt misji – paliwo, zużycie rakiety, ładunek × cel, załoga (polimorfizm wg roli), obsługa naziemna.
7. Historia misji – wynik, koszt, nagroda, kara, wynik netto; edycja notatek.
8. Kontrakty – oferty → przyjęte → zrealizowane/nieudane; nagroda przy sukcesie, kara przy porażce.
9. Statystyki – skuteczność wg rakiety, wynik netto, podział wyników, starty wg celu.
10. Raport PDF (3 zakresy, opcjonalny wykres) + eksport/import CSV + dziennik zmian + konta z hashowaniem.

## Zasady symulacji
* Szansa powodzenia = niezawodność rakiety (ważona kosztem części) − 3% ryzyka − kara za odległy cel
  + bonus za doświadczenie załogi (max +3%), ograniczona do 5–98%.
* Start wymaga: rakieta „Gotowa”, silnik, ciąg/masa ≥ 1,2, ładunek ≤ pojemność, ≥ 1 osoba załogi i środki w budżecie.
* Koszt planowanych misji jest przeliczany na bieżąco (zmiany rakiety/załogi od razu widać w tabeli).
