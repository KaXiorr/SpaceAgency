"""Pozwala tworzyć raporty PDF oraz wymieniać dane CSV."""

import importlib
import os
import subprocess
import sys
import threading
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, ttk

from core import reports
from core.csv_io import export_csv, import_csv
from core.errors import AppError
from gui.dialogs import BusyDialog, ask_yes_no, show_error
from gui.theme import C, style_text_widget


def open_file(path):
    """Otwiera wskazany plik w domyślnej aplikacji systemu."""
    try:
        if sys.platform.startswith("win"):
            os.startfile(path)  # noqa: S606
        elif sys.platform == "darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
    except OSError:
        pass


class DataExchangeView(ttk.Frame):
    """Obsługuje eksport i import CSV oraz generowanie raportów PDF."""

    title = "Raporty i dane"

    def __init__(self, parent, app):
        super().__init__(parent, style="Content.TFrame")
        self.app = app
        self.columnconfigure((0, 1), weight=1, uniform="c")
        self.rowconfigure(1, weight=1)
        head = ttk.Frame(self, style="Content.TFrame")
        head.grid(row=0, column=0, columnspan=2, sticky="w", padx=24, pady=(20, 12))
        ttk.Label(head, text="Raporty PDF i wymiana danych", style="Title.TLabel").pack(anchor="w")
        ttk.Label(head, text="Generuj raporty oraz eksportuj i importuj tabele w formacie CSV.",
                  style="Muted.TLabel").pack(anchor="w", pady=(2, 0))

        # ---- raport PDF
        pdf = self._card(0, "Raport PDF", C["accent"], (24, 10))
        ttk.Label(pdf, text="Zakres raportu", style="PSmall.TLabel").pack(anchor="w", pady=(12, 4))
        self.scope = tk.StringVar(value="full")
        for value, text in (("full", "Pełny (misje, rakiety, personel, kontrakty, finanse)"),
                            ("missions", "Tylko historia misji i statystyki"), ("finance", "Tylko finanse")):
            ttk.Radiobutton(pdf, text=text, value=value, variable=self.scope, style="Panel.TRadiobutton").pack(
                anchor="w", pady=2)
        ttk.Label(pdf, text="Opcje", style="PSmall.TLabel").pack(anchor="w", pady=(14, 4))
        self.chart_var, self.open_var = tk.BooleanVar(value=True), tk.BooleanVar(value=True)
        ttk.Checkbutton(pdf, text="Dołącz wykres skuteczności misji", variable=self.chart_var,
                        style="Panel.TCheckbutton").pack(anchor="w")
        ttk.Checkbutton(pdf, text="Otwórz plik po wygenerowaniu", variable=self.open_var,
                        style="Panel.TCheckbutton").pack(anchor="w")
        ttk.Button(pdf, text="Generuj raport PDF", command=self.make_pdf).pack(anchor="w", pady=(20, 0))

        # ---- CSV
        csv_card = self._card(1, "Eksport / import CSV", C["violet"], (10, 24))
        csv_card.columnconfigure(0, weight=1)
        csv_card.rowconfigure(6, weight=1)
        ttk.Label(csv_card, text="Tabela", style="PSmall.TLabel").pack(anchor="w", pady=(12, 4))
        self.tables = {
            "Rakiety": "rockets", "Części rakiet": "parts", "Pracownicy": "employees", "Kontrakty": "contracts",
            "Misje": "missions", "Transakcje": "finance", "Historia misji": "history", "Dziennik zmian": "audit",
        }
        self.table_var = tk.StringVar(value="Pracownicy")
        ttk.Combobox(csv_card, textvariable=self.table_var, values=list(self.tables), state="readonly").pack(fill="x")
        buttons = ttk.Frame(csv_card, style="Panel.TFrame")
        buttons.pack(anchor="w", pady=12)
        ttk.Button(buttons, text="Eksportuj do CSV", command=self.export).pack(side="left", padx=(0, 8))
        ttk.Button(buttons, text="Importuj z CSV", style="Secondary.TButton", command=self.import_).pack(side="left")
        ttk.Label(csv_card, text="Wynik operacji", style="PSmall.TLabel").pack(anchor="w", pady=(4, 4))
        self.log = tk.Text(csv_card, height=10)
        style_text_widget(self.log)
        self.log.pack(fill="both", expand=True)
        self.log.configure(state="disabled")

    def _card(self, column, title, color, pad):
        outer = ttk.Frame(self, style="Card.TFrame")
        outer.grid(row=1, column=column, sticky="nsew", padx=(pad[0], pad[1]), pady=(0, 20))
        tk.Frame(outer, bg=color, height=3).pack(fill="x")
        inner = ttk.Frame(outer, style="Panel.TFrame", padding=22)
        inner.pack(fill="both", expand=True)
        ttk.Label(inner, text=title, style="PHeading.TLabel").pack(anchor="w")
        return inner

    def refresh(self):
        pass

    def _log(self, text):
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.insert("1.0", text)
        self.log.configure(state="disabled")

    # ---- PDF + automatyczna instalacja reportlab
    def make_pdf(self):
        if not reports.REPORTLAB_OK:
            if ask_yes_no(self, "Brak biblioteki reportlab",
                          "Do generowania PDF potrzebna jest biblioteka reportlab.\n\nZainstalować ją teraz "
                          "automatycznie (pip install reportlab)?", yes="Zainstaluj", no="Anuluj"):
                self._install_reportlab()
            return
        default = f"raport_spaceagency_{datetime.now():%Y%m%d_%H%M}.pdf"
        path = filedialog.asksaveasfilename(parent=self.winfo_toplevel(), title="Zapisz raport PDF",
                                            defaultextension=".pdf", initialfile=default,
                                            filetypes=[("Plik PDF", "*.pdf")])
        if not path:
            return
        try:
            reports.PdfReport(self.app.services).generate(path, self.scope.get(), self.chart_var.get())
        except AppError as exc:
            self.app.error(str(exc))
            return
        self.app.success(f"Wygenerowano raport: {os.path.basename(path)}")
        self.app.services.db.audit("Raport PDF", "Raport", os.path.basename(path))
        if self.open_var.get():
            open_file(path)

    def _install_reportlab(self):
        busy = BusyDialog(self, "Instalowanie reportlab…",
                          "Pobieranie i instalacja pakietu reportlab (pip). To potrwa kilkanaście sekund.")
        result = {}

        def work():
            try:
                kwargs = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform.startswith("win") else {}
                proc = subprocess.run([sys.executable, "-m", "pip", "install", "reportlab"], capture_output=True,
                                      text=True, timeout=600, stdin=subprocess.DEVNULL, **kwargs)
                result["code"], result["out"] = proc.returncode, (proc.stdout + proc.stderr)[-700:]
            except Exception as exc:  # noqa: BLE001
                result["code"], result["out"] = -1, str(exc)

        thread = threading.Thread(target=work, daemon=True)
        thread.start()

        def poll():
            if thread.is_alive():
                self.after(250, poll)
                return
            busy.close()
            importlib.invalidate_caches()
            if result.get("code") == 0:
                importlib.reload(reports)
            if reports.REPORTLAB_OK:
                self.app.success("Zainstalowano reportlab – możesz wygenerować raport.")
                self.make_pdf()
            else:
                show_error(self, "Instalacja nie powiodła się",
                           "Nie udało się zainstalować reportlab. Uruchom w terminalu:\n\n    pip install reportlab\n\n"
                           + (result.get("out") or ""))
        poll()

    # ---- CSV
    def _service(self):
        return getattr(self.app.services, self.tables[self.table_var.get()])

    def export(self):
        name = self.table_var.get()
        path = filedialog.asksaveasfilename(parent=self.winfo_toplevel(), title=f"Eksport: {name}",
                                            defaultextension=".csv", initialfile=f"{self.tables[name]}.csv",
                                            filetypes=[("Plik CSV", "*.csv")])
        if not path:
            return
        try:
            count = export_csv(self._service(), path)
        except (AppError, OSError) as exc:
            self.app.error(f"Eksport nie powiódł się: {exc}")
            return
        self._log(f"Wyeksportowano {count} wierszy tabeli „{name}”.\nPlik: {path}")
        self.app.success(f"Wyeksportowano {count} wierszy do CSV.")
        self.app.services.db.audit("Eksport CSV", name, f"{count} wierszy")

    def import_(self):
        name, service = self.table_var.get(), self._service()
        if not service.importable:
            self.app.warn(f"Import do tabeli „{name}” nie jest dostępny (dane tylko do odczytu).")
            return
        path = filedialog.askopenfilename(parent=self.winfo_toplevel(), title=f"Import: {name}",
                                          filetypes=[("Plik CSV", "*.csv"), ("Wszystkie pliki", "*.*")])
        if not path:
            return
        if not ask_yes_no(self, "Import CSV", f"Zaimportować dane z pliku do tabeli „{name}”?\n\n"
                          "Każdy wiersz zostanie sprawdzony; błędne wiersze zostaną pominięte.",
                          yes="Importuj", no="Anuluj"):
            return
        try:
            result = import_csv(service, path)
        except AppError as exc:
            self.app.error(str(exc))
            self._log(str(exc))
            return
        lines = [f"Zaimportowano wierszy: {result.imported}", f"Odrzucono wierszy: {len(result.errors)}"]
        lines += ["", *result.errors] if result.errors else []
        self._log("\n".join(lines))
        self.app.services.db.audit("Import CSV", name, f"{result.imported} ok, {len(result.errors)} błędów")
        if result.errors:
            self.app.warn(f"Import zakończony: {result.imported} OK, {len(result.errors)} błędnych wierszy.")
        else:
            self.app.success(f"Zaimportowano {result.imported} wierszy.")
