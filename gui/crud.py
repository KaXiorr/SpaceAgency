"""Bazowy widok tabelaryczny CRUD: wyszukiwanie, filtry, sortowanie, dodawanie/edycja/usuwanie."""
import tkinter as tk
from tkinter import ttk

from core.errors import AppError
from gui.dialogs import ask_yes_no
from gui.theme import C
from gui.widgets import Column, FormDialog

ALL = "Wszystkie"


class CrudView(ttk.Frame):
    """Szkielet widoku. Podklasy ustawiają `service_name`, `columns`, `filters` i nadpisują hooki."""
    title = ""
    subtitle = ""
    service_name = ""
    entity_name = "rekord"
    columns = []              # list[Column]
    filters = []              # [(etykieta, klucz_kolumny)] – max 2-3 filtry
    side_width = 0            # >0 => panel boczny po prawej
    can_add = can_edit = can_delete = True

    def __init__(self, parent, app):
        super().__init__(parent, style="Content.TFrame")
        self.app = app
        self.service = getattr(app.services, self.service_name)
        self.rows, self.visible, self._by_id = [], [], {}
        self.sort_key, self.sort_desc = None, False
        self.search_var = tk.StringVar()
        self.filter_vars = [tk.StringVar(value=ALL) for _ in self.filters]
        self.filter_boxes = []
        self.side = None
        self._build()

    # ------------------------------------------------------------------ hooki
    def load_rows(self):
        return self.service.list_rows()

    def ref_options(self):
        return {}

    def default_values(self):
        return {}

    def row_tag(self, row):
        return None

    def extra_buttons(self):
        """[(tekst, funkcja, styl)] – dodatkowe przyciski w pasku narzędzi."""
        return []

    def build_header_extra(self, parent):
        pass

    def build_side(self, parent):
        pass

    def on_select(self, row):
        pass

    def after_refresh(self):
        pass

    def delete_message(self, rows):
        if len(rows) == 1:
            return f"Czy na pewno usunąć: {self.row_label(rows[0])}?\n\nOperacja jest nieodwracalna."
        return f"Czy na pewno usunąć zaznaczone rekordy ({len(rows)})?\n\nOperacja jest nieodwracalna."

    # ------------------------------------------------------------------ budowa
    def _build(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)
        header = ttk.Frame(self, style="Content.TFrame")
        header.grid(row=0, column=0, sticky="ew", padx=24, pady=(20, 10))
        titles = ttk.Frame(header, style="Content.TFrame")
        titles.pack(side="left")
        ttk.Label(titles, text=self.title, style="Title.TLabel").pack(anchor="w")
        if self.subtitle:
            ttk.Label(titles, text=self.subtitle, style="Muted.TLabel").pack(anchor="w", pady=(2, 0))
        extra = ttk.Frame(header, style="Content.TFrame")
        extra.pack(side="right")
        self.build_header_extra(extra)

        bar = ttk.Frame(self, style="Card.TFrame", padding=(14, 10))
        bar.grid(row=1, column=0, sticky="ew", padx=24, pady=(0, 12))
        ttk.Label(bar, text="Szukaj", style="PMuted.TLabel").pack(side="left")
        search = ttk.Entry(bar, textvariable=self.search_var, width=24)
        search.pack(side="left", padx=(8, 16))
        self.search_var.trace_add("write", lambda *_a: self._apply())
        for (label, _key), var in zip(self.filters, self.filter_vars):
            ttk.Label(bar, text=label, style="PMuted.TLabel").pack(side="left")
            box = ttk.Combobox(bar, textvariable=var, state="readonly", width=17, values=[ALL])
            box.pack(side="left", padx=(8, 16))
            box.bind("<<ComboboxSelected>>", lambda _e: self._apply())
            self.filter_boxes.append(box)
        ttk.Button(bar, text="Wyczyść", style="Secondary.TButton", command=self.clear_filters).pack(side="left")

        buttons = ttk.Frame(bar, style="Panel.TFrame")
        buttons.pack(side="right")
        self.btn_add = self.btn_edit = self.btn_delete = None
        if self.can_add:
            self.btn_add = ttk.Button(buttons, text="+  Dodaj", command=self.add)
            self.btn_add.pack(side="left", padx=3)
        if self.can_edit:
            self.btn_edit = ttk.Button(buttons, text="Edytuj", style="Secondary.TButton", command=self.edit)
            self.btn_edit.pack(side="left", padx=3)
        if self.can_delete:
            self.btn_delete = ttk.Button(buttons, text="Usuń", style="Danger.TButton", command=self.delete)
            self.btn_delete.pack(side="left", padx=3)
        for text, callback, style in self.extra_buttons():
            ttk.Button(buttons, text=text, style=style, command=callback).pack(side="left", padx=3)

        body = ttk.Frame(self, style="Content.TFrame")
        body.grid(row=2, column=0, sticky="nsew", padx=24)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)
        frame = ttk.Frame(body, style="Card.TFrame")
        frame.grid(row=0, column=0, sticky="nsew")
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)
        keys = [c.key for c in self.columns]
        self.tree = ttk.Treeview(frame, columns=keys, show="headings", selectmode="extended")
        for col in self.columns:
            self.tree.heading(col.key, text=col.text, anchor="w" if col.anchor == "w" else col.anchor,
                              command=lambda k=col.key: self.sort_by(k))
            self.tree.column(col.key, width=col.width, minwidth=50, anchor=col.anchor, stretch=True)
        vsb = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew", padx=1, pady=1)
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        for tag, color in (("odd", C["zebra"]), ("even", C["panel"])):
            self.tree.tag_configure(tag, background=color)
        self.tree.tag_configure("ok", foreground=C["success"])
        self.tree.tag_configure("bad", foreground=C["danger"])
        self.tree.tag_configure("warn", foreground=C["warn"])
        self.tree.tag_configure("muted", foreground=C["muted"])
        self.empty_label = ttk.Label(frame, text="Brak rekordów spełniających kryteria.", style="PMuted.TLabel")
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._on_tree_select())
        self.tree.bind("<Double-1>", lambda _e: self.edit() if self.can_edit else None)
        self.tree.bind("<Delete>", lambda _e: self.delete() if self.can_delete else None)
        if self.side_width:
            self.side = ttk.Frame(body, style="Card.TFrame", width=self.side_width)
            self.side.grid(row=0, column=1, sticky="ns", padx=(14, 0))
            self.side.grid_propagate(False)
            self.build_side(self.side)
        self.count_var = tk.StringVar()
        ttk.Label(self, textvariable=self.count_var, style="Muted.TLabel").grid(row=3, column=0, sticky="w",
                                                                                padx=26, pady=(8, 12))
        self._update_buttons()

    # ------------------------------------------------------------------ dane
    def refresh(self):
        selected = set(self.tree.selection())
        try:
            self.rows = self.load_rows()
        except AppError as exc:
            self.rows = []
            self.app.error(str(exc))
        self._update_filter_values()
        self._apply(reselect=selected)
        self.after_refresh()

    def preset_filters(self, mapping):
        for (_label, key), var in zip(self.filters, self.filter_vars):
            if key in mapping:
                var.set(mapping[key])

    def clear_filters(self):
        self.search_var.set("")
        for var in self.filter_vars:
            var.set(ALL)
        self._apply()

    def _update_filter_values(self):
        for (_label, key), var, box in zip(self.filters, self.filter_vars, self.filter_boxes):
            values = sorted({str(r.get(key, "")) for r in self.rows})
            box.configure(values=[ALL] + values)
            if var.get() not in values:
                var.set(ALL)

    def _apply(self, reselect=None):
        text = self.search_var.get().strip().lower()
        result = []
        for row in self.rows:
            if any(var.get() != ALL and str(row.get(key, "")) != var.get()
                   for (_l, key), var in zip(self.filters, self.filter_vars)):
                continue
            if text and not any(text in col.render(row).lower() for col in self.columns):
                continue
            result.append(row)
        if self.sort_key:
            result.sort(key=lambda r: self._sort_value(r.get(self.sort_key)), reverse=self.sort_desc)
        self.visible = result
        self._by_id = {str(r["id"]): r for r in result}
        self.tree.delete(*self.tree.get_children())
        for index, row in enumerate(result):
            tag = self.row_tag(row) or ("odd" if index % 2 else "even")
            self.tree.insert("", "end", iid=str(row["id"]), tags=(tag,),
                             values=[col.render(row) for col in self.columns])
        if reselect:
            keep = [i for i in reselect if i in self._by_id]
            if keep:
                self.tree.selection_set(keep)
        if result:
            self.empty_label.place_forget()
        else:
            self.empty_label.place(relx=0.5, rely=0.5, anchor="center")
        self._update_headings()
        self.count_var.set(f"Rekordów: {len(result)} z {len(self.rows)}")
        self._on_tree_select()

    @staticmethod
    def _sort_value(value):
        if value is None:
            return (0, 0, "")
        if isinstance(value, (int, float)):
            return (1, value, "")
        return (2, 0, str(value).lower())

    def sort_by(self, key):
        self.sort_desc = (not self.sort_desc) if self.sort_key == key else False
        self.sort_key = key
        self._apply(reselect=set(self.tree.selection()))

    def _update_headings(self):
        for col in self.columns:
            arrow = ""
            if col.key == self.sort_key:
                arrow = "  ▼" if self.sort_desc else "  ▲"
            self.tree.heading(col.key, text=col.text + arrow)

    # ------------------------------------------------------------------ zaznaczenie
    def selected_rows(self):
        return [self._by_id[i] for i in self.tree.selection() if i in self._by_id]

    def row_label(self, row):
        return self.columns[0].render(row) if self.columns else str(row.get("id"))

    def _on_tree_select(self):
        rows = self.selected_rows()
        self._update_buttons()
        self.on_select(rows[0] if len(rows) == 1 else None)

    def _update_buttons(self):
        count = len(self.tree.selection())
        if self.btn_edit:
            self.btn_edit.state(["!disabled"] if count == 1 else ["disabled"])
        if self.btn_delete:
            self.btn_delete.state(["!disabled"] if count >= 1 else ["disabled"])

    # ------------------------------------------------------------------ CRUD
    def add(self):
        FormDialog(self.winfo_toplevel(), f"Nowy rekord – {self.entity_name}", self.service.fields,
                   on_submit=self._submit_new, initial=self.default_values(), ref_options=self.ref_options())

    def _submit_new(self, raw):
        self.service.create(raw)
        self.app.success(f"Dodano: {self.entity_name}.")
        self.refresh()

    def edit(self):
        rows = self.selected_rows()
        if len(rows) != 1:
            self.app.warn("Zaznacz dokładnie jeden rekord, aby go edytować.")
            return
        row = rows[0]
        FormDialog(self.winfo_toplevel(), f"Edycja – {self.entity_name}", self.service.fields,
                   on_submit=lambda raw: self._submit_edit(row["id"], raw), initial=row,
                   ref_options=self.ref_options())

    def _submit_edit(self, rec_id, raw):
        self.service.update(rec_id, raw)
        self.app.success(f"Zapisano zmiany: {self.entity_name}.")
        self.refresh()

    def delete(self):
        rows = self.selected_rows()
        if not rows:
            self.app.warn("Zaznacz rekord(y) do usunięcia.")
            return
        if not self.app.is_admin:
            self.app.error("Usuwanie danych wymaga konta administratora.")
            return
        if not ask_yes_no(self, "Potwierdzenie usunięcia", self.delete_message(rows), kind="warning",
                          yes="Usuń", no="Anuluj", danger=True):
            return
        done, errors = 0, []
        for row in rows:
            try:
                self.service.delete(row["id"])
                done += 1
            except AppError as exc:
                errors.append(f"{self.row_label(row)}: {exc}")
        self.refresh()
        if errors:
            self.app.error("Nie wszystkie rekordy udało się usunąć:\n\n" + "\n".join(errors))
        if done:
            self.app.success(f"Usunięto rekordów: {done}.")

    def run_action(self, func, success_message=None):
        """Wykonuje akcję serwisu z obsługą błędów i odświeżeniem tabeli."""
        try:
            func()
        except AppError as exc:
            self.app.error(str(exc))
            return False
        if success_message:
            self.app.success(success_message)
        self.refresh()
        return True
