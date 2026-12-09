"""Buduje menu boczne i zaznacza wybrany ekran."""
import tkinter as tk

from gui.anim import tween
from gui.theme import C, FONT, mix


def draw_icon(cv, name, x, y, color):
    """Rysuje ikonę 20x20 w punkcie (x, y)."""
    o = dict(outline=color, width=1.8)
    ln = dict(fill=color, width=1.8, capstyle="round")
    if name == "dashboard":
        for dx, dy in ((0, 0), (11, 0), (0, 11), (11, 11)):
            cv.create_rectangle(x + dx, y + dy, x + dx + 8, y + dy + 8, **o)
    elif name == "rockets":
        cv.create_polygon(x + 10, y, x + 16, y + 8, x + 16, y + 15, x + 4, y + 15, x + 4, y + 8, fill="", **o)
        cv.create_line(x + 4, y + 12, x, y + 18, **ln)
        cv.create_line(x + 16, y + 12, x + 20, y + 18, **ln)
        cv.create_line(x + 10, y + 17, x + 10, y + 21, **ln)
    elif name == "parts":
        cv.create_oval(x + 3, y + 3, x + 17, y + 17, **o)
        cv.create_oval(x + 7.5, y + 7.5, x + 12.5, y + 12.5, **o)
        for a, b, c, d in ((10, 0, 10, 3), (10, 17, 10, 20), (0, 10, 3, 10), (17, 10, 20, 10)):
            cv.create_line(x + a, y + b, x + c, y + d, **ln)
    elif name == "missions":
        cv.create_oval(x + 3, y + 3, x + 17, y + 17, **o)
        cv.create_oval(x + 7, y + 7, x + 13, y + 13, **o)
        cv.create_line(x + 10, y, x + 10, y + 5, **ln)
    elif name == "employees":
        cv.create_oval(x + 6, y + 1, x + 14, y + 9, **o)
        cv.create_arc(x + 2, y + 11, x + 18, y + 27, start=0, extent=180, style="arc", **o)
    elif name == "contracts":
        cv.create_rectangle(x + 3, y + 1, x + 17, y + 19, **o)
        for ly in (6, 10, 14):
            cv.create_line(x + 6, y + ly, x + 14, y + ly, **ln)
    elif name == "finance":
        cv.create_oval(x + 1, y + 1, x + 19, y + 19, **o)
        cv.create_text(x + 10, y + 10, text="$", fill=color, font=("Segoe UI", 9, "bold"))
    elif name == "history":
        cv.create_oval(x + 1, y + 1, x + 19, y + 19, **o)
        cv.create_line(x + 10, y + 5, x + 10, y + 10, x + 14, y + 12, **ln)
    elif name == "stats":
        for bx, top in ((2, 10), (8, 3), (14, 7)):
            cv.create_rectangle(x + bx, y + top, x + bx + 4, y + 19, **o)
    elif name == "data":
        cv.create_line(x + 10, y, x + 10, y + 12, **ln)
        cv.create_line(x + 5, y + 8, x + 10, y + 13, x + 15, y + 8, **ln)
        cv.create_line(x + 2, y + 15, x + 2, y + 19, x + 18, y + 19, x + 18, y + 15, **ln)
    else:  # audit
        for ly in (4, 10, 16):
            cv.create_oval(x + 1, y + ly - 1.5, x + 4, y + ly + 1.5, fill=color, outline=color)
            cv.create_line(x + 8, y + ly, x + 19, y + ly, **ln)


class NavItem(tk.Canvas):
    """Rysuje przycisk menu bocznego z ikoną i zaznaczeniem aktywnego widoku."""

    HEIGHT = 42

    def __init__(self, parent, key, text, icon, command):
        super().__init__(parent, height=self.HEIGHT, bg=C["side"], highlightthickness=0, bd=0, cursor="hand2")
        self.key, self.text, self.icon, self.command = key, text, icon, command
        self.hover = self.active = 0.0
        self.bind("<Configure>", lambda _e: self.redraw())
        self.bind("<Enter>", lambda _e: self._animate("hover", 1.0))
        self.bind("<Leave>", lambda _e: self._animate("hover", 0.0))
        self.bind("<Button-1>", lambda _e: self.command())

    def _animate(self, attr, target, duration=150):
        start = getattr(self, attr)

        def step(t):
            setattr(self, attr, start + (target - start) * t)
            self.redraw()
        tween(self, duration, step, key=attr)

    def set_active(self, flag, animate=True):
        self._animate("active", 1.0 if flag else 0.0, 280 if animate else 0)

    def redraw(self):
        self.delete("all")
        w, h = self.winfo_width() or 230, self.HEIGHT
        bg = mix(mix(C["side"], C["panel2"], self.hover * 0.8), "#172a5e", self.active)
        self.create_rectangle(0, 0, w, h, fill=bg, outline="")
        bar = 24 * self.active
        if bar > 0.5:
            self.create_rectangle(0, h / 2 - bar / 2, 4, h / 2 + bar / 2, fill=C["accent"], outline="")
        strength = max(self.hover * 0.75, self.active)
        draw_icon(self, self.icon, 22, h / 2 - 10, mix(C["muted"], C["accent_hover"], strength))
        self.create_text(56, h / 2, text=self.text, anchor="w", fill=mix(C["muted"], C["text"], strength), font=FONT)
