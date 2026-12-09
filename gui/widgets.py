"""Zawiera elementy używane na wielu ekranach, np. formularze i wykresy."""
import logging
import tkinter as tk
from tkinter import ttk

from core.errors import AppError, ValidationError
from gui.anim import tween
from gui.dialogs import ask_yes_no, fade_in, place_over, restore_grab
from gui.theme import C, FF, FONT_BOLD, mix, style_text_widget


# ----------------------------------------------------------------------------- formatowanie
def money(value):
    """Formatuje liczbę jako kwotę w dolarach."""
    return "" if value is None else f"{value:,.0f} $".replace(",", " ")


def number(value):
    """Formatuje liczbę całkowitą z odstępami między tysiącami."""
    return "" if value is None else f"{value:,.0f}".replace(",", " ")


def decimal1(value):
    """Formatuje liczbę z jednym miejscem po przecinku."""
    return "" if value is None else f"{value:.1f}"


def percent(value):
    """Formatuje liczbę jako procent."""
    return "" if value is None else f"{value * 100:.0f}%"


class Column:
    """Opis kolumny tabeli."""

    def __init__(self, key, text, width=100, anchor="w", fmt=None):
        self.key, self.text, self.width, self.anchor, self.fmt = key, text, width, anchor, fmt

    def render(self, row):
        value = row.get(self.key)
        if self.fmt:
            return self.fmt(value)
        return "" if value is None else str(value)


# ----------------------------------------------------------------------------- formularz modalny
class FormDialog(tk.Toplevel):
    """Modalny formularz zbudowany z listy FieldSpec.

    `on_submit(raw_dict)` wykonuje zapis; wyjątki AppError są pokazywane w oknie (formularz zostaje otwarty).
    Anulowanie z niezapisanymi zmianami wymaga potwierdzenia.
    """

    def __init__(self, parent, title, fields, on_submit, initial=None, ref_options=None,
                 submit_text="Zapisz"):
        top = parent.winfo_toplevel()
        super().__init__(top)
        self.withdraw()
        self.title(title)
        self.configure(bg=C["panel"])
        self.transient(top)
        self.resizable(False, False)
        self.fields, self.on_submit = fields, on_submit
        self.ref_options = ref_options or {}
        self._inputs, self._errors, self._widgets = {}, {}, {}
        initial = initial or {}

        tk.Frame(self, bg=C["accent"], height=3).pack(fill="x")
        body = ttk.Frame(self, style="Panel.TFrame", padding=(26, 20, 26, 22))
        body.pack(fill="both", expand=True)
        body.columnconfigure(1, weight=1)
        ttk.Label(body, text=title, style="PHeading.TLabel").grid(row=0, column=0, columnspan=2, sticky="w",
                                                                   pady=(0, 4))
        ttk.Label(body, text="Pola oznaczone * są wymagane.", style="PMuted.TLabel").grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(0, 6))
        for index, spec in enumerate(fields):
            self._add_field(body, 2 + index * 2, spec, initial)
        last = 2 + len(fields) * 2
        self.general_error = ttk.Label(body, text="", style="PDanger.TLabel", wraplength=470, justify="left")
        self.general_error.grid(row=last, column=0, columnspan=2, sticky="w", pady=(8, 0))
        buttons = ttk.Frame(body, style="Panel.TFrame")
        buttons.grid(row=last + 1, column=0, columnspan=2, sticky="e", pady=(16, 0))
        ttk.Button(buttons, text="Anuluj", style="Secondary.TButton", command=self.cancel).pack(side="left",
                                                                                                padx=(0, 8))
        ttk.Button(buttons, text=submit_text, command=self.submit).pack(side="left")

        self._snapshot = self._collect()
        self.bind("<Escape>", lambda _e: self.cancel())
        self.protocol("WM_DELETE_WINDOW", self.cancel)
        place_over(self, top, 0.2)
        self._prev = top.grab_current()
        self.deiconify()
        self.wait_visibility()
        self.grab_set()
        fade_in(self)
        first = self._widgets.get(fields[0].name) if fields else None
        if first is not None:
            first.focus_set()

    # ---- budowa pól
    def _add_field(self, body, row, spec, initial):
        label = spec.label + (" *" if spec.required else "")
        ttk.Label(body, text=label, style="Panel.TLabel").grid(row=row, column=0, sticky="nw", padx=(0, 14),
                                                                pady=(8, 0))
        value = initial.get(spec.name)
        if value is None:
            value = spec.get_default()
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        value = "" if value is None else value
        kind = spec.kind
        if kind == "longtext":
            widget = tk.Text(body, width=40, height=4)
            style_text_widget(widget)
            widget.insert("1.0", str(value))
            getter = lambda w=widget: w.get("1.0", "end-1c")  # noqa: E731
        elif kind == "bool":
            var = tk.BooleanVar(value=bool(value))
            widget = ttk.Checkbutton(body, variable=var, style="Panel.TCheckbutton")
            getter = var.get
        elif kind in ("choice", "ref"):
            var = tk.StringVar()
            if kind == "choice":
                labels, mapping = spec.choices, {c: c for c in spec.choices}
            else:
                options = list(self.ref_options.get(spec.name, []))
                if not spec.required:
                    options.insert(0, (None, "— brak —"))
                labels, mapping = [lbl for _v, lbl in options], {lbl: v for v, lbl in options}
                value = next((lbl for v, lbl in options if v == value or (v is None and value in ("", None))), "")
            widget = ttk.Combobox(body, textvariable=var, values=labels, state="readonly", width=38)
            var.set(str(value) if kind == "choice" else value)
            getter = lambda v=var, m=mapping: m.get(v.get(), "")  # noqa: E731
        else:
            var = tk.StringVar(value=str(value))
            if kind == "int" and spec.minimum is not None and spec.maximum is not None:
                widget = ttk.Spinbox(body, from_=spec.minimum, to=spec.maximum, textvariable=var, width=38,
                                     format="%.0f")
            else:
                widget = ttk.Entry(body, textvariable=var, width=40, show="•" if kind == "password" else "")
            getter = var.get
        widget.grid(row=row, column=1, sticky="ew", pady=(8, 0))
        hint = ttk.Label(body, text=spec.hint, style="PMuted.TLabel", wraplength=380, justify="left")
        hint.grid(row=row + 1, column=1, sticky="w")
        self._inputs[spec.name], self._widgets[spec.name] = getter, widget
        self._errors[spec.name] = (hint, spec.hint, type(widget).__name__)

    def _collect(self):
        return {name: getter() for name, getter in self._inputs.items()}

    # ---- akcje
    def _clear_errors(self):
        self.general_error.configure(text="")
        for name, (label, hint, _kind) in self._errors.items():
            label.configure(text=hint, style="PMuted.TLabel")
            widget = self._widgets[name]
            if isinstance(widget, (ttk.Entry, ttk.Combobox, ttk.Spinbox)):
                widget.configure(style={"Entry": "TEntry", "Combobox": "TCombobox", "Spinbox": "TSpinbox"}[
                    type(widget).__name__])

    def submit(self):
        self._clear_errors()
        try:
            self.on_submit(self._collect())
        except ValidationError as exc:
            self._show_validation(exc)
        except AppError as exc:
            self.general_error.configure(text=str(exc))
        except Exception as exc:  # noqa: BLE001
            logging.exception("Nieoczekiwany błąd w formularzu")
            self.general_error.configure(text=f"Nieoczekiwany błąd: {exc}")
        else:
            self.destroy()

    def _show_validation(self, exc):
        shown_first = False
        for name, message in exc.errors.items():
            if name in self._errors:
                label, _hint, _k = self._errors[name]
                label.configure(text=message, style="PDanger.TLabel")
                widget = self._widgets[name]
                if isinstance(widget, (ttk.Entry, ttk.Combobox, ttk.Spinbox)):
                    widget.configure(style="Invalid." + {"Entry": "TEntry", "Combobox": "TCombobox",
                                                         "Spinbox": "TSpinbox"}[type(widget).__name__])
                if not shown_first:
                    widget.focus_set()
                    shown_first = True
            else:
                self.general_error.configure(text=message)
        if not exc.errors:
            self.general_error.configure(text=str(exc))

    def cancel(self):
        if self._collect() != self._snapshot:
            if not ask_yes_no(self, "Anulowanie", "Masz niezapisane zmiany.\nCzy na pewno je odrzucić?",
                              kind="warning", yes="Odrzuć zmiany", no="Wróć do formularza", danger=True):
                return
        self.destroy()

    def destroy(self):
        prev = getattr(self, "_prev", None)
        super().destroy()
        restore_grab(prev)


# ----------------------------------------------------------------------------- wykresy (Canvas)
class BarChart(tk.Canvas):
    """Wykres słupkowy na Canvas z animacją „wyrastania” słupków; wartości ujemne są czerwone."""

    def __init__(self, parent, title="", value_fmt=None):
        super().__init__(parent, bg=C["panel"], highlightthickness=1, highlightbackground=C["border"], height=220)
        self.title, self.value_fmt = title, value_fmt or (lambda v: f"{v:g}")
        self.labels, self.values, self._t = [], [], 1.0
        self.bind("<Configure>", lambda _e: self.redraw())

    def set_data(self, labels, values):
        self.labels, self.values = list(labels), list(values)

        def step(t):
            self._t = t
            self.redraw()
        tween(self, 750, step, key="grow")

    def redraw(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 60 or h < 60:
            return
        self.create_text(14, 12, text=self.title, anchor="nw", fill=C["text"], font=FONT_BOLD)
        if not self.values:
            self.create_text(w / 2, h / 2, text="Brak danych", fill=C["muted"])
            return
        top, bottom, pad = 46, 46, 16
        vmax, vmin = max(0, max(self.values)), min(0, min(self.values))
        span = (vmax - vmin) or 1
        plot_h = h - top - bottom
        y_of = lambda v: top + (vmax - v) / span * plot_h  # noqa: E731
        slot = (w - 2 * pad) / len(self.values)
        bar_w = min(64, slot * 0.58)
        zero = y_of(0)
        for k in range(1, 4):                                   # delikatna siatka
            gy = top + plot_h * k / 4
            self.create_line(pad, gy, w - pad, gy, fill=mix(C["panel"], C["border"], 0.55), dash=(2, 4))
        self.create_line(pad, zero, w - pad, zero, fill=C["border"])
        for i, (label, value) in enumerate(zip(self.labels, self.values)):
            shown = value * self._t
            x0 = pad + slot * i + (slot - bar_w) / 2
            y = y_of(shown)
            color = C["accent"] if value >= 0 else C["danger"]
            top_color = C["accent_hover"] if value >= 0 else "#ff8aa0"
            y_top, y_bot = min(y, zero), max(y, zero)
            self.create_rectangle(x0, y_top, x0 + bar_w, y_bot + 0.5, fill=color, outline="")
            self.create_rectangle(x0, y_top, x0 + bar_w, y_top + 3, fill=top_color, outline="")
            ty = y - 5 if value >= 0 else y + 5
            self.create_text(x0 + bar_w / 2, ty, text=self.value_fmt(shown), fill=C["text"], font=(FF, 8, "bold"),
                             anchor="s" if value >= 0 else "n")
            self.create_text(pad + slot * i + slot / 2, h - bottom + 8, text=str(label), fill=C["muted"],
                             font=(FF, 8), anchor="n", width=max(40, slot - 6), justify="center")


class DonutChart(tk.Canvas):
    """Wykres pierścieniowy z animowanym „domykaniem” i legendą."""

    def __init__(self, parent, title=""):
        super().__init__(parent, bg=C["panel"], highlightthickness=1, highlightbackground=C["border"], height=220)
        self.title, self.parts, self._t = title, [], 1.0
        self.bind("<Configure>", lambda _e: self.redraw())

    def set_data(self, parts):
        """parts: lista (etykieta, wartość, kolor)."""
        self.parts = [p for p in parts if p[1] > 0]

        def step(t):
            self._t = t
            self.redraw()
        tween(self, 900, step, key="sweep")

    def redraw(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 60 or h < 60:
            return
        self.create_text(14, 12, text=self.title, anchor="nw", fill=C["text"], font=FONT_BOLD)
        total = sum(p[1] for p in self.parts)
        if not total:
            self.create_text(w / 2, h / 2, text="Brak danych", fill=C["muted"])
            return
        size = min(h - 64, w * 0.45)
        x0, y0 = 24, 42 + (h - 56 - size) / 2
        start = 90
        for _label, value, color in self.parts:
            extent = max(-359.9, -360 * value / total * self._t)
            self.create_arc(x0, y0, x0 + size, y0 + size, start=start, extent=extent, fill=color,
                            outline=C["panel"], width=2)
            start += extent
        pad = size * 0.3
        self.create_oval(x0 + pad, y0 + pad, x0 + size - pad, y0 + size - pad, fill=C["panel"], outline=C["panel"])
        self.create_text(x0 + size / 2, y0 + size / 2, text=f"{total * self._t:.0f}", fill=C["text"],
                         font=(FF, 18, "bold"))
        lx, ly = x0 + size + 28, y0 + 8
        for label, value, color in self.parts:
            self.create_oval(lx, ly + 3, lx + 12, ly + 15, fill=color, outline="")
            self.create_text(lx + 20, ly, text=f"{label}: {value:g} ({100 * value / total:.0f}%)", anchor="nw",
                             fill=C["text"], font=(FF, 9))
            ly += 26


def themed_listbox(parent, height=5, selectmode="browse"):
    """Tworzy listę z kolorami pasującymi do reszty aplikacji."""
    box = tk.Listbox(parent, height=height, selectmode=selectmode, exportselection=False, font=("Segoe UI", 9))
    style_text_widget(box)
    return box
