"""Zapisuje dane do plików CSV i wczytuje je z powrotem."""
import csv

from core.errors import AppError, ValidationError


class ImportResult:
    """Zbiera liczbę zaimportowanych wierszy i błędy z pliku CSV."""

    def __init__(self):
        self.imported = 0
        self.errors = []     # komunikaty z numerem wiersza

    @property
    def ok(self):
        return not self.errors


def export_csv(service, path):
    """Zapisuje całą tabelę serwisu do pliku. Zwraca liczbę wierszy."""
    rows = service.list()
    columns = list(rows[0].keys()) if rows else ["id"] + [f.name for f in service.fields]
    with open(path, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, delimiter=";", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


def import_csv(service, path):
    """Importuje rekordy; każdy wiersz jest walidowany tak jak formularz. Błędne wiersze są pomijane."""
    if not getattr(service, "importable", False):
        raise ValidationError("Import dla tej tabeli nie jest dostępny.")
    result = ImportResult()
    try:
        with open(path, newline="", encoding="utf-8-sig") as handle:
            sample = handle.readline()
            handle.seek(0)
            delimiter = ";" if sample.count(";") >= sample.count(",") else ","
            reader = csv.DictReader(handle, delimiter=delimiter)
            if not reader.fieldnames:
                raise ValidationError("Plik CSV jest pusty.")
            header = [h.strip() for h in reader.fieldnames]
            missing = [f.name for f in service.fields if f.required and f.name not in header]
            if missing:
                raise ValidationError("W pliku brakuje wymaganych kolumn: " + ", ".join(missing))
            for number, row in enumerate(reader, start=2):
                clean = {(k or "").strip(): (v or "").strip() for k, v in row.items()}
                if not any(clean.values()):
                    continue
                try:
                    service.create(clean)
                    result.imported += 1
                except AppError as exc:
                    result.errors.append(f"Wiersz {number}: " + str(exc).replace("\n", " | "))
    except OSError as exc:
        raise ValidationError(f"Nie można odczytać pliku: {exc}") from exc
    except UnicodeDecodeError:
        raise ValidationError("Plik musi być zapisany w kodowaniu UTF-8.") from None
    return result
