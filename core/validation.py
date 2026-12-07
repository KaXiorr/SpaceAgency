"""Opis pól formularza (FieldSpec) i walidacja – jedno źródło prawdy dla GUI, serwisów i importu CSV."""
import math
from datetime import datetime

from core.errors import ValidationError


class FieldSpec:
    """Specyfikacja jednego pola: typ, wymagalność, zakres, lista wartości."""

    KINDS = ("text", "longtext", "password", "int", "float", "date", "choice", "ref", "bool")

    def __init__(self, name, label, kind="text", required=True, minimum=None, maximum=None,
                 choices=None, default=None, max_length=120, hint=""):
        if kind not in self.KINDS:
            raise ValueError(f"Nieznany typ pola: {kind}")
        self.name = name
        self.label = label
        self.kind = kind
        self.required = required
        self.minimum = minimum
        self.maximum = maximum
        self.choices = list(choices) if choices else []
        self.default = default
        self.max_length = max_length
        self.hint = hint

    def get_default(self):
        return self.default() if callable(self.default) else self.default

    # ------------------------------------------------------------------ parsowanie
    def parse(self, raw):
        """Zamienia surową wartość (zwykle tekst z formularza/CSV) na typ docelowy lub zgłasza ValidationError."""
        kind = self.kind
        if kind == "bool":
            return 1 if raw in (True, 1, "1", "true", "True", "tak", "Tak") else 0
        if raw is None:
            text = ""
        else:
            text = str(raw) if kind == "password" else str(raw).strip()
        if text == "":
            if self.required:
                raise ValidationError(f"Pole „{self.label}” jest wymagane.")
            return "" if kind in ("text", "longtext", "choice", "password") else None

        if kind in ("text", "longtext", "password"):
            if len(text) > self.max_length:
                raise ValidationError(f"Pole „{self.label}” może mieć maksymalnie {self.max_length} znaków.")
            if self.minimum is not None and len(text) < self.minimum:
                raise ValidationError(f"Pole „{self.label}” musi mieć co najmniej {int(self.minimum)} znaków.")
            return text
        if kind == "choice":
            if text not in self.choices:
                raise ValidationError(f"Pole „{self.label}”: wybierz jedną z dostępnych wartości.")
            return text
        if kind == "date":
            try:
                return datetime.strptime(text, "%Y-%m-%d").date().isoformat()
            except ValueError:
                raise ValidationError(f"Pole „{self.label}” musi być datą w formacie RRRR-MM-DD.") from None
        if kind in ("int", "ref"):
            try:
                value = int(text)
            except ValueError:
                try:
                    as_float = float(text.replace(",", "."))
                    if not as_float.is_integer():
                        raise ValueError
                    value = int(as_float)
                except ValueError:
                    raise ValidationError(f"Pole „{self.label}” musi być liczbą całkowitą.") from None
            return self._check_range(value) if kind == "int" else value
        if kind == "float":
            try:
                value = float(text.replace(",", ".").replace(" ", ""))
            except ValueError:
                raise ValidationError(f"Pole „{self.label}” musi być liczbą (np. 1250,5).") from None
            if not math.isfinite(value):
                raise ValidationError(f"Pole „{self.label}” musi być liczbą skończoną.")
            return self._check_range(value)
        raise ValueError(kind)  # pragma: no cover

    def _check_range(self, value):
        lo, hi = self.minimum, self.maximum
        if lo is not None and value < lo or hi is not None and value > hi:
            if lo is not None and hi is not None:
                msg = f"musi mieścić się w zakresie {lo:g}–{hi:g}"
            elif lo is not None:
                msg = f"musi być nie mniejsze niż {lo:g}"
            else:
                msg = f"musi być nie większe niż {hi:g}"
            raise ValidationError(f"Pole „{self.label}” {msg}.")
        return value


def validate_record(specs, raw):
    """Waliduje cały rekord. Zbiera błędy wszystkich pól i zgłasza jeden ValidationError."""
    data, errors = {}, {}
    for spec in specs:
        try:
            data[spec.name] = spec.parse(raw.get(spec.name))
        except ValidationError as exc:
            errors[spec.name] = str(exc)
    if errors:
        raise ValidationError("\n".join(errors.values()), errors)
    return data
