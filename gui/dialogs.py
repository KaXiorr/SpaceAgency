"""Tworzy okna z komunikatami i pytaniami do użytkownika."""
import tkinter as tk
from tkinter import ttk

from gui.anim import tween
from gui.theme import C, FF, mix

_KINDS = {"info": (C["accent"], "i"), "success": (C["success"], "✓"), "warning": (C["warn"], "!"),
          "error": (C["danger"], "✕"), "question": (C["accent"], "?")}


def place_over(win, parent, vertical_ratio=0.33):
    """Ustawia okno dialogowe na środku wskazanego okna."""
    win.update_idletasks()
    w, h = win.winfo_reqwidth(), win.winfo_reqheight()
    x = parent.winfo_rootx() + (parent.winfo_width() - w) // 2
    y = parent.winfo_rooty() + int((parent.winfo_height() - h) * vertical_ratio)
    win.geometry(f"+{max(0, x)}+{max(0, y)}")


def fade_in(win, duration=170):
    """Pokazuje okno stopniowo, jeśli animacje są dostępne."""
    def step(t):
        win.attributes("-alpha", t)
    try:
        win.attributes("-alpha", 0.0)
        tween(win, duration, step, key="fade")
    except tk.TclError:
        pass


def restore_grab(prev):
    """Przywraca obsługę kliknięć do poprzedniego okna."""
    try:
        if prev is not None and prev.winfo_exists():
            prev.grab_set()
    except tk.TclError:
        pass


class MessageDialog(tk.Toplevel):
    """Wyświetla własne okno z komunikatem i przyciskami."""

    def __init__(self, parent, title, message, kind="info", buttons=None, default=0, cancel_value=None):
        top = parent.winfo_toplevel()
        super().__init__(top)
        self.withdraw()
        self.result, self._cancel = cancel_value, cancel_value
        self.title(title)
        self.configure(bg=C["panel"])
        self.transient(top)
        self.resizable(False, False)
        color, glyph = _KINDS.get(kind, _KINDS["info"])
        buttons = buttons or [("OK", True, "TButton")]

        tk.Frame(self, bg=color, height=3).pack(fill="x")
        body = ttk.Frame(self, style="Panel.TFrame", padding=(26, 22, 26, 20))
        body.pack(fill="both", expand=True)
        icon = tk.Canvas(body, width=52, height=52, bg=C["panel"], highlightthickness=0)
        icon.create_oval(3, 3, 49, 49, outline=color, width=2)
        icon.create_oval(8, 8, 44, 44, fill=mix(C["panel"], color, 0.22), outline="")
        icon.create_text(26, 26, text=glyph, fill=color, font=(FF, 19, "bold"))
        icon.grid(row=0, column=0, rowspan=2, sticky="n", padx=(0, 18))
        ttk.Label(body, text=title, style="PHeading.TLabel").grid(row=0, column=1, sticky="w")
        ttk.Label(body, text=message, style="PText.TLabel", wraplength=430, justify="left").grid(
            row=1, column=1, sticky="w", pady=(6, 0))
        bar = ttk.Frame(body, style="Panel.TFrame")
        bar.grid(row=2, column=0, columnspan=2, sticky="e", pady=(22, 0))
        self._buttons = []
        for i, (text, value, style) in enumerate(buttons):
            btn = ttk.Button(bar, text=text, style=style, command=lambda v=value: self._close(v))
            btn.pack(side="left", padx=(10 if i else 0, 0))
            self._buttons.append(btn)
        self._default = self._buttons[min(default, len(self._buttons) - 1)]

        self.bind("<Return>", lambda _e: self._default.invoke())
        self.bind("<Escape>", lambda _e: self._close(self._cancel))
        self.protocol("WM_DELETE_WINDOW", lambda: self._close(self._cancel))
        place_over(self, top)
        self._prev = top.grab_current()
        self.deiconify()
        self.wait_visibility()
        self.grab_set()
        self._default.focus_set()
        fade_in(self)

    def _close(self, value):
        self.result = value
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()
        restore_grab(self._prev)

    def show(self):
        self.wait_window(self)
        return self.result


def ask_yes_no(parent, title, message, kind="question", yes="Tak", no="Nie", danger=False):
    """Pyta użytkownika o potwierdzenie i zwraca jego wybór."""
    dlg = MessageDialog(parent, title, message, kind,
                        [(no, False, "Secondary.TButton"), (yes, True, "Danger.TButton" if danger else "TButton")],
                        default=0 if danger else 1, cancel_value=False)
    return dlg.show()


def _simple(kind):
    """Przygotowuje prostą funkcję do pokazywania wybranego rodzaju komunikatu."""
    def show(parent, title, message):
        return MessageDialog(parent, title, message, kind, cancel_value=True).show()
    return show


show_info, show_success = _simple("info"), _simple("success")
show_warning, show_error = _simple("warning"), _simple("error")


class BusyDialog(tk.Toplevel):
    """Okno z animowanym paskiem postępu (operacje w tle, np. instalacja pakietu)."""

    def __init__(self, parent, title, message):
        top = parent.winfo_toplevel()
        super().__init__(top)
        self.withdraw()
        self.title(title)
        self.configure(bg=C["panel"])
        self.transient(top)
        self.resizable(False, False)
        self.protocol("WM_DELETE_WINDOW", lambda: None)
        tk.Frame(self, bg=C["accent"], height=3).pack(fill="x")
        body = ttk.Frame(self, style="Panel.TFrame", padding=24)
        body.pack()
        ttk.Label(body, text=title, style="PHeading.TLabel").pack(anchor="w")
        ttk.Label(body, text=message, style="PMuted.TLabel", wraplength=380, justify="left").pack(anchor="w", pady=8)
        self.bar = ttk.Progressbar(body, mode="indeterminate", length=380)
        self.bar.pack(fill="x", pady=(6, 0))
        self.bar.start(12)
        place_over(self, top)
        self._prev = top.grab_current()
        self.deiconify()
        self.wait_visibility()
        self.grab_set()
        fade_in(self)

    def close(self):
        try:
            self.bar.stop()
            self.grab_release()
            self.destroy()
        except tk.TclError:
            pass
        restore_grab(self._prev)
