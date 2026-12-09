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

## Struktura plików

Każdy skrypt `.py` zaczyna się krótkim opisem swojej roli. Poniżej znajduje się mapa plików:

- `main.py` — uruchamia program.
- `core/` — logika, dane i zasady działania aplikacji:
  - `__init__.py` — opis wspólnych modułów.
  - `auth.py` — zakładanie kont i logowanie.
  - `calculator.py` — koszt i szansa powodzenia misji.
  - `csv_io.py` — zapisywanie i wczytywanie plików CSV.
  - `database.py` — baza danych, przykładowe dane i historia zmian.
  - `errors.py` — błędy i komunikaty aplikacji.
  - `models.py` — rakiety, części i pracownicy.
  - `reports.py` — tworzenie raportów PDF.
  - `schemas.py` — opcje i pola formularzy.
  - `services.py` — zapisywanie i pobieranie danych oraz zasady misji.
  - `validation.py` — sprawdzanie danych wpisanych w formularzach.
- `gui/` — okna i elementy interfejsu:
  - `__init__.py` — pakiet interfejsu.
  - `anim.py` — animacje tła i elementów ekranów.
  - `app.py` — główne okno, logowanie i przełączanie ekranów.
  - `crud.py` — wspólna obsługa list, wyszukiwania, filtrów i edycji.
  - `dialogs.py` — okna z komunikatami i pytaniami.
  - `launch.py` — animacja startu rakiety.
  - `nav.py` — menu boczne.
  - `theme.py` — kolory i wygląd elementów.
  - `toast.py` — krótkie komunikaty w oknie programu.
  - `widgets.py` — formularze, wykresy i formatowanie tekstu.
  - `views/` — osobne ekrany aplikacji:
    - `__init__.py` — pakiet ekranów.
    - `audit.py` — dziennik zmian.
    - `contracts.py` — kontrakty.
    - `dashboard.py` — pulpit agencji.
    - `data_exchange.py` — raporty PDF i pliki CSV.
    - `employees.py` — personel.
    - `finance.py` — budżet i transakcje.
    - `history.py` — historia misji.
    - `missions.py` — planowanie, załoga i starty.
    - `parts.py` — silniki i moduły.
    - `rockets.py` — rakiety.
    - `statistics.py` — podsumowania i wykresy.
- `tests/` — pliki sprawdzające działanie programu:
  - `__init__.py` — pakiet testów.
  - `test_core.py` — sprawdzanie logiki i zapisu danych.
  - `smoke_gui_fake.py` — sprawdzanie ekranów bez otwierania okna programu.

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
