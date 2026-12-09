"""Pozwala planować misje, wybierać załogę i przeprowadzać starty."""

import tkinter as tk
from tkinter import ttk

from core.errors import AppError
from gui.crud import CrudView
from gui.dialogs import ask_yes_no, fade_in, place_over, restore_grab
from gui.launch import LaunchDialog
from gui.theme import C
from gui.widgets import Column, money, number, themed_listbox


class CrewDialog(tk.Toplevel):
    """Okno wyboru aktywnych pracowników do załogi misji."""

    def __init__(self, parent, mission, employees, current_ids, on_save):
        top = parent.winfo_toplevel()
        super().__init__(top)
        self.withdraw()
        self.title(f"Załoga – {mission['name']}")
        self.configure(bg=C["panel"])
        self.transient(top)
        self.on_save = on_save
        self._ids = []
        self._initial = set(current_ids)
        tk.Frame(self, bg=C["accent"], height=3).pack(fill="x")
        body = ttk.Frame(self, style="Panel.TFrame", padding=(24, 20))
        body.pack(fill="both", expand=True)
        ttk.Label(body, text=f"Załoga misji „{mission['name']}”", style="PHeading.TLabel").pack(anchor="w")
        ttk.Label(body, text="Zaznacz pracowników (Ctrl/Shift = wiele osób). Max 8 osób.",
                  style="PMuted.TLabel").pack(anchor="w", pady=(2, 8))
        self.listbox = themed_listbox(body, height=12, selectmode="multiple")
        self.listbox.pack(fill="both", expand=True)
        for emp in employees:
            self._ids.append(emp["id"])
            self.listbox.insert("end", f"{emp['last_name']} {emp['first_name']} — {emp['role']} "
                                       f"({emp['experience_years']} l., {emp['status']})")
            if emp["id"] in self._initial:
                self.listbox.selection_set("end")
        self.error = ttk.Label(body, text="", style="PDanger.TLabel", wraplength=420, justify="left")
        self.error.pack(anchor="w", pady=(8, 0))
        buttons = ttk.Frame(body, style="Panel.TFrame")
        buttons.pack(anchor="e", pady=(12, 0))
        ttk.Button(buttons, text="Anuluj", style="Secondary.TButton", command=self.cancel).pack(side="left", padx=6)
        ttk.Button(buttons, text="Zapisz załogę", command=self.save).pack(side="left")
        self.bind("<Escape>", lambda _e: self.cancel())
        self.protocol("WM_DELETE_WINDOW", self.cancel)
        place_over(self, top, 0.2)
        self._prev = top.grab_current()
        self.deiconify()
        self.wait_visibility()
        self.grab_set()
        fade_in(self)

    def selected_ids(self):
        return [self._ids[i] for i in self.listbox.curselection()]

    def save(self):
        try:
            self.on_save(self.selected_ids())
        except AppError as exc:
            self.error.configure(text=str(exc))
            return
        self._close()

    def cancel(self):
        if set(self.selected_ids()) != self._initial:
            if not ask_yes_no(self, "Anulowanie", "Zmiany w załodze nie zostały zapisane. Odrzucić je?",
                              kind="warning", yes="Odrzuć", no="Wróć", danger=True):
                return
        self._close()

    def _close(self):
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()
        restore_grab(self._prev)


class MissionsView(CrudView):
    """Pozwala planować misje oraz obsługiwać ich start i anulowanie."""

    title = "Misje kosmiczne"
    subtitle = "Planuj misje, przydzielaj załogę i wykonuj starty."
    service_name = "missions"
    entity_name = "misja"
    columns = [
        Column("name", "Misja", 150), Column("rocket_name", "Rakieta", 100), Column("destination", "Cel", 190),
        Column("launch_date", "Start", 90), Column("duration_days", "Dni", 45, "center"),
        Column("payload_kg", "Ładunek [kg]", 90, "e", number), Column("crew_count", "Załoga", 55, "center"),
        Column("status", "Status", 130), Column("cost", "Koszt", 110, "e", money),
        Column("contract_title", "Kontrakt", 190),
    ]
    filters = [("Status", "status"), ("Rakieta", "rocket_name")]
    side_width = 350

    def row_tag(self, row):
        return {"Zakończona sukcesem": "ok", "Nieudana": "bad", "Anulowana": "muted"}.get(row["status"])

    def ref_options(self):
        svc = self.app.services
        selected = self.selected_rows()
        keep = selected[0]["contract_id"] if len(selected) == 1 else None   # aktualny kontrakt zawsze na liście
        contracts = [(c["id"], f"{c['title']} ({c['client']})") for c in svc.contracts.list()
                     if c["status"] == "Przyjęty" or c["id"] == keep]
        return {"rocket_id": [(r["id"], r["name"]) for r in svc.rockets.list()], "contract_id": contracts}

    def edit(self):
        rows = self.selected_rows()
        if len(rows) == 1 and rows[0]["status"] != "Planowana":
            self.app.warn("Edytować można tylko misje planowane.")
            return
        super().edit()

    def delete_message(self, rows):
        return super().delete_message(rows) + "\n\nWpisy w historii misji zostaną zachowane."

    # ---- panel boczny
    def build_side(self, parent):
        ttk.Label(parent, text="Analiza misji", style="PHeading.TLabel").pack(anchor="w", padx=14, pady=(14, 2))
        self.lbl_title = ttk.Label(parent, text="Zaznacz misję na liście.", style="PMuted.TLabel", wraplength=320)
        self.lbl_title.pack(anchor="w", padx=14)
        ttk.Label(parent, text="Załoga", style="PMuted.TLabel").pack(anchor="w", padx=14, pady=(10, 2))
        self.crew_list = themed_listbox(parent, height=4)
        self.crew_list.pack(fill="x", padx=14)
        ttk.Label(parent, text="Kalkulacja kosztów", style="PMuted.TLabel").pack(anchor="w", padx=14, pady=(10, 2))
        self.cost_frame = ttk.Frame(parent, style="Panel.TFrame")
        self.cost_frame.pack(fill="x", padx=14)
        self.cost_frame.columnconfigure(0, weight=1)
        ttk.Label(parent, text="Szansa powodzenia", style="PMuted.TLabel").pack(anchor="w", padx=14, pady=(10, 2))
        prob = ttk.Frame(parent, style="Panel.TFrame")
        prob.pack(fill="x", padx=14)
        prob.columnconfigure(0, weight=1)
        self.prob_bar = ttk.Progressbar(prob, maximum=100, style="Good.Horizontal.TProgressbar")
        self.prob_bar.grid(row=0, column=0, sticky="ew")
        self.prob_lbl = ttk.Label(prob, text="—", style="Panel.TLabel", width=6, anchor="e")
        self.prob_lbl.grid(row=0, column=1, padx=(8, 0))
        self.issues_lbl = ttk.Label(parent, text="", style="PWarn.TLabel", wraplength=320, justify="left")
        self.issues_lbl.pack(anchor="w", padx=14, pady=(8, 0))
        actions = ttk.Frame(parent, style="Panel.TFrame")
        actions.pack(side="bottom", fill="x", padx=14, pady=14)
        actions.columnconfigure((0, 1), weight=1)
        self.btn_crew = ttk.Button(actions, text="Przydziel załogę", style="Secondary.TButton", command=self.assign_crew)
        self.btn_crew.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        self.btn_launch = ttk.Button(actions, text="Start misji ▶", style="Success.TButton", command=self.launch)
        self.btn_launch.grid(row=1, column=0, sticky="ew", padx=(0, 3))
        self.btn_cancel = ttk.Button(actions, text="Anuluj misję", style="Secondary.TButton", command=self.cancel_mission)
        self.btn_cancel.grid(row=1, column=1, sticky="ew", padx=(3, 0))
        self._current = None
        self._set_actions(False)

    def _set_actions(self, enabled):
        for btn in (self.btn_crew, self.btn_launch, self.btn_cancel):
            btn.state(["!disabled"] if enabled else ["disabled"])

    def on_select(self, row):
        self._current = row
        self.crew_list.delete(0, "end")
        for child in self.cost_frame.winfo_children():
            child.destroy()
        self.prob_bar["value"] = 0
        self.prob_lbl.configure(text="—")
        self.issues_lbl.configure(text="")
        if not row:
            self.lbl_title.configure(text="Zaznacz misję na liście.")
            self._set_actions(False)
            return
        self.lbl_title.configure(text=f"{row['name']} • {row['status']}")
        self._set_actions(row["status"] == "Planowana")
        try:
            analysis = self.service.analyze(row["id"])
        except AppError as exc:
            self.issues_lbl.configure(text=str(exc))
            return
        for member in analysis.crew:
            self.crew_list.insert("end", f"{member.full_name} — {member.role}")
        if not analysis.crew:
            self.crew_list.insert("end", "(brak załogi)")
        for i, (label, value) in enumerate(analysis.breakdown.items()):
            ttk.Label(self.cost_frame, text=label, style="PMuted.TLabel").grid(row=i, column=0, sticky="w")
            ttk.Label(self.cost_frame, text=money(value), style="Panel.TLabel").grid(row=i, column=1, sticky="e")
        n = len(analysis.breakdown.items())
        ttk.Separator(self.cost_frame).grid(row=n, column=0, columnspan=2, sticky="ew", pady=3)
        ttk.Label(self.cost_frame, text="RAZEM", style="PHeading.TLabel").grid(row=n + 1, column=0, sticky="w")
        ttk.Label(self.cost_frame, text=money(analysis.cost), style="PHeading.TLabel").grid(row=n + 1, column=1,
                                                                                            sticky="e")
        pct = analysis.probability * 100
        self.prob_bar.configure(style="Good.Horizontal.TProgressbar" if pct >= 85 else
                                "Mid.Horizontal.TProgressbar" if pct >= 65 else "Bad.Horizontal.TProgressbar")
        self.prob_bar["value"] = pct
        self.prob_lbl.configure(text=f"{pct:.0f}%")
        if row["status"] == "Planowana" and analysis.issues:
            self.issues_lbl.configure(text="Przeszkody przed startem:\n• " + "\n• ".join(analysis.issues))

    # ---- akcje
    def assign_crew(self):
        row = self._current
        if not row:
            return
        employees = [e for e in self.app.services.employees.list_rows()
                     if e["status"] == "Aktywny" or e["id"] in self.service.crew_ids(row["id"])]

        def save(ids):
            self.service.set_crew(row["id"], ids)
            self.app.success(f"Zapisano załogę misji „{row['name']}” ({len(ids)} os.).")
            self.refresh()

        CrewDialog(self.winfo_toplevel(), row, employees, self.service.crew_ids(row["id"]), save)

    def launch(self):
        row = self._current
        if not row:
            return
        try:
            analysis = self.service.analyze(row["id"])
        except AppError as exc:
            self.app.error(str(exc))
            return
        if analysis.issues:
            self.app.error("Nie można wystartować:\n• " + "\n• ".join(analysis.issues))
            return
        if not ask_yes_no(
                self, "Start misji", f"Wystartować misję „{row['name']}”?\n\nKoszt: {money(analysis.cost)}\n"
                                     f"Szansa powodzenia: {analysis.probability * 100:.0f}%\n\n"
                                     "Operacja jest nieodwracalna – środki zostaną pobrane z budżetu.",
                yes="Start!", no="Anuluj"):
            return
        try:
            result = self.service.launch(row["id"])
        except AppError as exc:
            self.app.error(str(exc))
            return
        lines = [("Koszt misji", money(result.cost)), ("Nagroda za kontrakt", money(result.reward)),
                 ("Kara umowna", money(result.penalty)), ("Bilans misji", money(result.profit)),
                 ("Szansa powodzenia", f"{result.probability * 100:.0f}%")]
        LaunchDialog(self.winfo_toplevel(), row["name"], row["rocket_name"], row["destination"], result.success,
                     lines).show()
        self.app.toast(f"Misja „{row['name']}” – wynik zapisano w historii.", "success" if result.success else "warning")
        self.refresh()
        self.app.update_balance()

    def cancel_mission(self):
        row = self._current
        if not row:
            return
        if ask_yes_no(self, "Anulowanie misji", f"Anulować misję „{row['name']}”?\n\nOperacji nie można cofnąć.",
                      kind="warning", yes="Anuluj misję", no="Wróć", danger=True):
            self.run_action(lambda: self.service.cancel(row["id"]), f"Anulowano misję „{row['name']}”.")
