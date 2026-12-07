"""Główne okno: logowanie z animowanym tłem, nawigacja boczna, przejścia między widokami, toasty."""
import logging
import math
import tkinter as tk
from tkinter import ttk

from core.database import Database
from core.errors import AppError, ValidationError
from core.schemas import USER_FIELDS
from core.services import ServiceHub
from gui.anim import Starfield, count_up, tween
from gui.dialogs import ask_yes_no, show_error
from gui.nav import NavItem
from gui.theme import C, FF, apply_theme, mix
from gui.toast import ToastManager
from gui.views.audit import AuditView
from gui.views.contracts import ContractsView
from gui.views.dashboard import DashboardView
from gui.views.data_exchange import DataExchangeView
from gui.views.employees import EmployeesView
from gui.views.finance import FinanceView
from gui.views.history import HistoryView
from gui.views.missions import MissionsView
from gui.views.parts import PartsView
from gui.views.rockets import RocketsView
from gui.views.statistics import StatisticsView
from gui.widgets import FormDialog, money

NAV = [
    ("dashboard", "Pulpit", "dashboard", DashboardView),
    ("rockets", "Rakiety", "rockets", RocketsView),
    ("parts", "Silniki i moduły", "parts", PartsView),
    ("missions", "Misje", "missions", MissionsView),
    ("employees", "Personel", "employees", EmployeesView),
    ("contracts", "Kontrakty", "contracts", ContractsView),
    ("finance", "Budżet", "finance", FinanceView),
    ("history", "Historia misji", "history", HistoryView),
    ("stats", "Statystyki", "stats", StatisticsView),
    ("data", "Raporty i dane", "data", DataExchangeView),
    ("audit", "Dziennik zmian", "audit", AuditView),
]


def draw_logo(canvas, cx, cy, size=1.0):
    """Logo: rakieta w świecącym kole."""
    for i in range(8):
        r = (34 - i * 2.5) * size
        canvas.create_oval(cx - r, cy - r, cx + r, cy + r, outline="", fill=mix("#0e1630", C["accent_dark"], i / 9))
    s = size
    canvas.create_polygon(cx, cy - 18 * s, cx + 7 * s, cy - 4 * s, cx + 7 * s, cy + 9 * s, cx - 7 * s, cy + 9 * s,
                          cx - 7 * s, cy - 4 * s, fill="#e9efff", outline="")
    canvas.create_polygon(cx - 7 * s, cy + 2 * s, cx - 14 * s, cy + 13 * s, cx - 7 * s, cy + 9 * s, fill=C["accent"],
                          outline="")
    canvas.create_polygon(cx + 7 * s, cy + 2 * s, cx + 14 * s, cy + 13 * s, cx + 7 * s, cy + 9 * s, fill=C["accent"],
                          outline="")
    canvas.create_oval(cx - 3 * s, cy - 6 * s, cx + 3 * s, cy, fill=C["accent"], outline="")
    canvas.create_polygon(cx - 4 * s, cy + 10 * s, cx, cy + 19 * s, cx + 4 * s, cy + 10 * s, fill="#ff9f1a", outline="")


class LoginFrame(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, style="Content.TFrame")
        self.app, self._dy, self._dx = app, 46.0, 0.0
        self.sky = Starfield(self)
        self.sky.place(x=0, y=0, relwidth=1, relheight=1)
        card = ttk.Frame(self.sky, style="Card.TFrame", padding=(40, 32))
        self._win = self.sky.create_window(0, 0, window=card, anchor="center")
        self.sky.bind("<Configure>", lambda _e: self._center(), add="+")

        logo = tk.Canvas(card, width=76, height=76, bg=C["panel"], highlightthickness=0)
        draw_logo(logo, 38, 38)
        logo.grid(row=0, column=0, columnspan=2)
        ttk.Label(card, text="SpaceAgency", style="PTitle.TLabel").grid(row=1, column=0, columnspan=2, pady=(6, 0))
        ttk.Label(card, text="Menedżer prywatnej agencji kosmicznej", style="PMuted.TLabel").grid(
            row=2, column=0, columnspan=2, pady=(0, 22))
        self.user_var, self.pass_var = tk.StringVar(value="admin"), tk.StringVar()
        ttk.Label(card, text="Użytkownik", style="Panel.TLabel").grid(row=3, column=0, columnspan=2, sticky="w")
        user = ttk.Entry(card, textvariable=self.user_var, width=34)
        user.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(3, 12))
        ttk.Label(card, text="Hasło", style="Panel.TLabel").grid(row=5, column=0, columnspan=2, sticky="w")
        pwd = ttk.Entry(card, textvariable=self.pass_var, show="•", width=34)
        pwd.grid(row=6, column=0, columnspan=2, sticky="ew", pady=(3, 6))
        self.error = ttk.Label(card, text="", style="PDanger.TLabel", wraplength=320)
        self.error.grid(row=7, column=0, columnspan=2, sticky="w")
        ttk.Button(card, text="Zaloguj", command=self.login).grid(row=8, column=0, sticky="ew", pady=(14, 0),
                                                                 padx=(0, 6))
        ttk.Button(card, text="Utwórz konto", style="Secondary.TButton", command=self.register).grid(
            row=8, column=1, sticky="ew", pady=(14, 0))
        ttk.Label(card, text="Konto demo:  admin / admin123", style="PMuted.TLabel").grid(
            row=9, column=0, columnspan=2, pady=(16, 0))
        card.columnconfigure((0, 1), weight=1)
        for widget in (user, pwd):
            widget.bind("<Return>", lambda _e: self.login())
        pwd.focus_set()
        tween(self.sky, 800, self._intro, key="intro")

    def _intro(self, t):
        self._dy = 46 * (1 - t)
        self._center()

    def _center(self):
        w, h = self.sky.winfo_width(), self.sky.winfo_height()
        self.sky.coords(self._win, w / 2 + self._dx, h / 2 + self._dy)

    def _shake(self):
        def step(t):
            self._dx = math.sin(t * math.pi * 7) * 12 * (1 - t)
            self._center()
        tween(self.sky, 420, step, key="shake", ease=lambda t: t)

    def login(self):
        try:
            user = self.app.services.auth.authenticate(self.user_var.get(), self.pass_var.get())
        except AppError as exc:
            self.error.configure(text=str(exc))
            self.pass_var.set("")
            self._shake()
            return
        self.app.show_main(user)

    def register(self):
        def submit(raw):
            if raw.get("password") != raw.get("password2"):
                raise ValidationError("Hasła nie są identyczne.", {"password2": "Hasła nie są identyczne."})
            self.app.services.auth.register(raw["username"], raw["password"], raw["password2"])
            self.user_var.set(raw["username"].strip())
            self.pass_var.set("")
            self.error.configure(text="")
            self.app.toast("Konto zostało utworzone – możesz się zalogować.", "success")

        FormDialog(self.winfo_toplevel(), "Nowe konto", USER_FIELDS, submit, submit_text="Utwórz konto")


class SpaceAgencyApp:
    def __init__(self, root, db_path):
        self.root = root
        root.title("SpaceAgency – Menedżer prywatnej agencji kosmicznej")
        root.geometry("1400x840")
        root.minsize(1200, 720)
        apply_theme(root)
        self.user, self.views, self.nav_items, self.current_key = None, {}, {}, None
        self._balance = None
        self.toasts = ToastManager(root)
        self.db = Database(db_path)
        try:
            self.db.connect()
        except AppError as exc:
            show_error(root, "Błąd bazy danych", str(exc))
            root.destroy()
            raise SystemExit(1) from exc
        self.services = ServiceHub(self.db)
        self.container = ttk.Frame(root, style="Content.TFrame")
        self.container.pack(fill="both", expand=True)
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.report_callback_exception = self._unhandled
        self.show_login()
        try:                                              # płynne pojawienie się okna
            root.attributes("-alpha", 0.0)
            tween(root, 500, lambda t: root.attributes("-alpha", t), key="boot")
        except tk.TclError:
            pass

    @property
    def is_admin(self):
        return bool(self.user and self.user.is_admin)

    # ---------------------------------------------------------------- ekrany
    def _clear(self):
        for child in self.container.winfo_children():
            child.destroy()
        self.views, self.nav_items, self.current_key, self._balance = {}, {}, None, None
        self.container.columnconfigure(0, weight=0)
        self.container.columnconfigure(1, weight=0)

    def show_login(self):
        self._clear()
        self.user = None
        self.db.current_user = "system"
        LoginFrame(self.container, self).pack(fill="both", expand=True)

    def show_main(self, user):
        self.user = user
        self.db.current_user = user.username
        self._clear()
        self.container.columnconfigure(1, weight=1)
        self.container.rowconfigure(0, weight=1)

        side = ttk.Frame(self.container, style="Sidebar.TFrame", width=236)
        side.grid(row=0, column=0, sticky="ns")
        side.grid_propagate(False)
        brand = ttk.Frame(side, style="Sidebar.TFrame")
        brand.pack(fill="x", padx=16, pady=(20, 12))
        logo = tk.Canvas(brand, width=44, height=44, bg=C["side"], highlightthickness=0)
        draw_logo(logo, 22, 22, 0.62)
        logo.pack(side="left")
        ttk.Label(brand, text="SpaceAgency", style="SideBrand.TLabel").pack(side="left", padx=(8, 0))

        money_box = tk.Frame(side, bg=C["panel"], highlightthickness=1, highlightbackground=C["border"])
        money_box.pack(fill="x", padx=16, pady=(0, 14))
        tk.Label(money_box, text="BUDŻET AGENCJI", bg=C["panel"], fg=C["muted"], font=(FF, 8, "bold")).pack(
            anchor="w", padx=12, pady=(10, 0))
        self.balance_var = tk.StringVar(value="—")
        tk.Label(money_box, textvariable=self.balance_var, bg=C["panel"], fg=C["success"],
                 font=(FF, 15, "bold")).pack(anchor="w", padx=12, pady=(0, 10))
        self.balance_box = money_box

        for key, text, icon, _cls in NAV:
            item = NavItem(side, key, text, icon, lambda k=key: self.show_view(k))
            item.pack(fill="x", pady=1)
            self.nav_items[key] = item

        bottom = ttk.Frame(side, style="Sidebar.TFrame")
        bottom.pack(side="bottom", fill="x", padx=16, pady=16)
        row = ttk.Frame(bottom, style="Sidebar.TFrame")
        row.pack(fill="x", pady=(0, 10))
        avatar = tk.Canvas(row, width=36, height=36, bg=C["side"], highlightthickness=0)
        avatar.create_oval(1, 1, 35, 35, fill=C["accent_dark"], outline="")
        avatar.create_text(18, 18, text=user.username[:1].upper(), fill="#ffffff", font=(FF, 13, "bold"))
        avatar.pack(side="left")
        info = ttk.Frame(row, style="Sidebar.TFrame")
        info.pack(side="left", padx=(10, 0))
        ttk.Label(info, text=user.username, style="SideBrand.TLabel", font=(FF, 10, "bold")).pack(anchor="w")
        ttk.Label(info, text="administrator" if user.is_admin else "operator", style="Side.TLabel").pack(anchor="w")
        ttk.Button(bottom, text="Wyloguj", style="Secondary.TButton", command=self.logout).pack(fill="x")

        self.content = ttk.Frame(self.container, style="Content.TFrame")
        self.content.grid(row=0, column=1, sticky="nsew")
        self.update_balance()
        self.show_view("dashboard")
        self.toast(f"Witaj, {user.username}!", "info")

    def show_view(self, key, preset=None):
        try:
            if key not in self.views:
                cls = next(c for k, _t, _i, c in NAV if k == key)
                self.views[key] = cls(self.content, self)
            view = self.views[key]
            if preset and hasattr(view, "preset_filters"):
                view.preset_filters(preset)
        except Exception as exc:  # noqa: BLE001 – zły widok nie może zostawić pustego ekranu
            logging.exception("Nie można otworzyć widoku %s", key)
            self.error(f"Nie można otworzyć widoku „{key}”:\n{type(exc).__name__}: {exc}")
            return
        previous = self.views.get(self.current_key)
        if previous is not None and previous is not view:
            previous.place_forget()
        same = previous is view
        view.place(x=0 if same else 44, y=0, relwidth=1, relheight=1)
        view.lift()
        if not same:
            tween(view, 300, lambda t: view.place_configure(x=int(44 * (1 - t))), key="slide")
        self.current_key = key
        for k, item in self.nav_items.items():
            item.set_active(k == key)
        try:
            view.refresh()
        except AppError as exc:
            self.error(str(exc))

    def logout(self):
        if ask_yes_no(self.root, "Wylogowanie", "Czy na pewno chcesz się wylogować?", yes="Wyloguj", no="Zostań"):
            self.show_login()

    def close(self):
        self.db.close()
        self.root.destroy()

    # ---------------------------------------------------------------- komunikaty
    def update_balance(self):
        try:
            new = self.services.finance.balance()
        except (AppError, AttributeError):
            return
        if not hasattr(self, "balance_var") or not self.nav_items:
            return
        old = self._balance
        self._balance = new
        if old is None or old == new:
            self.balance_var.set(money(new))
        else:
            count_up(self.balance_box, self.balance_var, old, new, money, 900, key="balance")

    def _dialog_parent(self):
        return self.root.grab_current() or self.root

    def toast(self, message, kind="info"):
        self.toasts.show(message, kind)

    def success(self, message):
        self.toast(message, "success")
        self.update_balance()

    def warn(self, message):
        self.toast(message, "warning")

    def error(self, message):
        show_error(self._dialog_parent(), "Błąd", message)

    def _unhandled(self, exc_type, exc, tb):
        logging.error("Nieobsłużony wyjątek", exc_info=(exc_type, exc, tb))
        try:
            show_error(self._dialog_parent(), "Nieoczekiwany błąd",
                       f"{exc_type.__name__}: {exc}\n\nSzczegóły zapisano w pliku spaceagency.log.")
        except tk.TclError:
            pass
