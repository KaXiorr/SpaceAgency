"""Animacja startu rakiety: odliczanie, wznoszenie z dymem i płomieniem, wejście na orbitę lub eksplozja."""
import math
import random
import time
import tkinter as tk
from tkinter import ttk

from gui.anim import ease_out_cubic, tween
from gui.dialogs import fade_in, place_over, restore_grab
from gui.theme import C, FF, mix

W, H = 580, 340
COUNTDOWN = 2.4        # s – do chwili startu
FAIL_AT = 1.5          # s po starcie – moment awarii
END_OK, END_FAIL = 4.6, 4.2


class LaunchDialog(tk.Toplevel):
    """Modalne okno animacji. `lines` = [(etykieta, wartość)], `positive` – czy misja się udała."""

    def __init__(self, parent, mission_name, rocket_name, destination, positive, lines):
        top = parent.winfo_toplevel()
        super().__init__(top)
        self.withdraw()
        self.title(f"Start misji – {mission_name}")
        self.configure(bg=C["panel"])
        self.transient(top)
        self.resizable(False, False)
        self.positive, self.lines = positive, lines
        self.mission_name, self.rocket_name, self.destination = mission_name, rocket_name, destination
        self._alive, self._finished = True, False
        self._smoke = []
        self._last = None
        self._boom = [(random.uniform(0, 6.283), random.uniform(60, 190), random.uniform(3, 8),
                       random.choice(("#ff9f1a", "#ffd166", "#ff5c7a", "#ffffff"))) for _ in range(46)]

        self.canvas = tk.Canvas(self, width=W, height=H, bg=C["bg"], highlightthickness=0)
        self.canvas.pack()
        self.stars = []
        for _ in range(90):
            x, y, s = random.uniform(0, W), random.uniform(0, H - 60), random.choice((1, 1, 2))
            self.stars.append([self.canvas.create_oval(x, y, x + s, y + s, fill=mix(C["bg"], "#ffffff", random.uniform(
                0.35, 1)), outline="", tags="star"), x, y, s])

        panel = tk.Frame(self, bg=C["panel"], padx=24, pady=14)
        panel.pack(fill="x")
        panel.columnconfigure(1, weight=1)
        self.headline = tk.Label(panel, text=f"{rocket_name}  →  {destination}", bg=C["panel"], fg=C["muted"],
                                 font=(FF, 13, "bold"), anchor="w")
        self.headline.grid(row=0, column=0, columnspan=2, sticky="w")
        self.detail_labels = []
        for i, (label, value) in enumerate(lines):
            left = tk.Label(panel, text=label, bg=C["panel"], fg=C["panel"], font=(FF, 10), anchor="w")
            right = tk.Label(panel, text=value, bg=C["panel"], fg=C["panel"], font=(FF, 10, "bold"), anchor="e")
            left.grid(row=1 + i, column=0, sticky="w", pady=1)
            right.grid(row=1 + i, column=1, sticky="e", pady=1)
            self.detail_labels.append((left, right))
        bar = ttk.Frame(panel, style="Panel.TFrame")
        bar.grid(row=1 + len(lines), column=0, columnspan=2, sticky="e", pady=(12, 0))
        self.skip_btn = ttk.Button(bar, text="Pomiń animację", style="Secondary.TButton", command=self._skip)
        self.skip_btn.pack(side="left", padx=(0, 8))
        self.close_btn = ttk.Button(bar, text="Zamknij", command=self._close)
        self.close_btn.pack(side="left")
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.bind("<Escape>", lambda _e: self._close())

        place_over(self, top, 0.15)
        self._prev = top.grab_current()
        self.deiconify()
        self.wait_visibility()
        self.grab_set()
        fade_in(self)
        self.t0 = time.perf_counter()
        self.after(30, self._tick)

    # ------------------------------------------------------------------ sterowanie
    def show(self):
        self.wait_window(self)

    def _skip(self):
        self.t0 -= 100
        self.skip_btn.state(["disabled"])

    def _close(self):
        self._alive = False
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()
        restore_grab(self._prev)

    # ------------------------------------------------------------------ rysowanie elementów
    def _rocket(self, cx, cy, flame):
        c = self.canvas
        body = "#e8eefc"
        c.create_polygon(cx - 12, cy - 6, cx - 24, cy + 20, cx - 12, cy + 14, fill="#c23a55", outline="", tags="dyn")
        c.create_polygon(cx + 12, cy - 6, cx + 24, cy + 20, cx + 12, cy + 14, fill="#c23a55", outline="", tags="dyn")
        c.create_polygon(cx, cy - 40, cx + 13, cy - 14, cx + 13, cy + 22, cx - 13, cy + 22, cx - 13, cy - 14,
                         fill=body, outline="#9fb3e8", width=1, tags="dyn", smooth=False)
        c.create_polygon(cx, cy - 40, cx + 13, cy - 14, cx - 13, cy - 14, fill="#ff5c7a", outline="", tags="dyn")
        c.create_oval(cx - 6, cy - 8, cx + 6, cy + 4, fill=C["accent"], outline="#9fb3e8", width=2, tags="dyn")
        if flame > 0:
            length = flame * random.uniform(0.8, 1.25)
            c.create_polygon(cx - 9, cy + 22, cx, cy + 22 + length, cx + 9, cy + 22, fill="#ff9f1a", outline="",
                             tags="dyn")
            c.create_polygon(cx - 5, cy + 22, cx, cy + 22 + length * 0.6, cx + 5, cy + 22, fill="#fff3b0",
                             outline="", tags="dyn")

    def _ground(self, offset):
        c, gy = self.canvas, H - 50 + offset
        c.create_rectangle(0, gy, W, H + 200, fill="#0f1a38", outline="", tags="dyn")
        c.create_rectangle(0, gy, W, gy + 3, fill="#2a3f7a", outline="", tags="dyn")
        c.create_rectangle(W / 2 + 50, gy - 120, W / 2 + 58, gy, fill="#3a4a78", outline="", tags="dyn")
        for k in range(1, 6):
            c.create_line(W / 2 + 28, gy - k * 22, W / 2 + 58, gy - k * 22, fill="#3a4a78", tags="dyn")

    def _text(self, x, y, text, size, color, bold=True):
        self.canvas.create_text(x, y, text=text, fill=color, font=(FF, size, "bold" if bold else "normal"), tags="dyn")

    # ------------------------------------------------------------------ pętla
    def _tick(self):
        if not self._alive:
            return
        try:
            now = time.perf_counter()
            t = now - self.t0
            dt = 0.033 if self._last is None else min(0.1, now - self._last)
            self._last = now
            c = self.canvas
            c.delete("dyn")
            cx, pad_y = W / 2, H - 50 - 22
            if t < COUNTDOWN:
                step = int(t / 0.8)
                frac = (t % 0.8) / 0.8
                jitter = random.uniform(-1.2, 1.2) if t > 1.6 else 0
                self._ground(0)
                self._rocket(cx + jitter, pad_y, 14 if t > 1.6 else 0)
                self._text(120, 120, str(3 - step), int(66 - 22 * frac), mix(C["accent_hover"], C["bg"], frac ** 3))
                self._text(W - 150, 36, "COUNTDOWN", 10, C["muted"], False)
            else:
                lt = t - COUNTDOWN
                ground_off = lt * lt * 90
                self._ground(ground_off)
                for star in self.stars:                         # kamera: gwiazdy opadają
                    star[2] += dt * (40 + lt * 90)
                    if star[2] > H - 55:
                        star[2] -= H - 60
                    c.coords(star[0], star[1], star[2], star[1] + star[3], star[2] + star[3])
                ry = pad_y - 58 * lt * lt
                exploded = (not self.positive) and lt >= FAIL_AT
                if not exploded:
                    if lt < 3.0:
                        self._smoke.append([cx + random.uniform(-6, 6), ry + 30, 0.0])
                    self._draw_smoke(dt)
                    self._rocket(cx + random.uniform(-0.8, 0.8), ry, 30 + lt * 20)
                else:
                    self._explosion(cx, pad_y - 58 * FAIL_AT * FAIL_AT, lt - FAIL_AT)
                if self.positive and lt > 2.2:
                    self._orbit(lt - 2.2)
                if lt >= (END_OK if self.positive else END_FAIL) and not self._finished:
                    self._finish()
            self.after(33, self._tick)
        except tk.TclError:
            pass

    def _draw_smoke(self, dt):
        alive = []
        for p in self._smoke:
            p[2] += dt / 1.1
            if p[2] < 1:
                r = 5 + p[2] * 20
                self.canvas.create_oval(p[0] - r, p[1] - r + p[2] * 40, p[0] + r, p[1] + r + p[2] * 40, outline="",
                                        fill=mix("#aab4cc", C["bg"], p[2] ** 0.8), tags="dyn")
                alive.append(p)
        self._smoke = alive

    def _explosion(self, x, y, e):
        c = self.canvas
        if e < 0.6:
            r = 130 * ease_out_cubic(e / 0.6)
            c.create_oval(x - r, y - r, x + r, y + r, outline="", fill=mix("#ffd166", C["bg"], e / 0.6), tags="dyn")
        for angle, speed, size, color in self._boom:
            px, py = x + math.cos(angle) * speed * e, y + math.sin(angle) * speed * e + 40 * e * e
            r = max(0.5, size * (1 - e / 2.4))
            c.create_oval(px - r, py - r, px + r, py + r, outline="", fill=mix(color, C["bg"], min(1, e / 2.4)),
                          tags="dyn")
        if e > 0.5:
            self._text(W / 2, 60, "AWARIA RAKIETY", 22, mix(C["bg"], C["danger"], min(1, (e - 0.5) * 2)))

    def _orbit(self, e):
        c, cx, cy = self.canvas, W / 2, 130
        fade = min(1.0, e)
        for i in range(3):
            phase = (e * 0.7 + i / 3) % 1
            r = 24 + phase * 120
            c.create_oval(cx - r, cy - r, cx + r, cy + r, outline=mix(C["success"], C["bg"], phase), width=2,
                          tags="dyn")
        c.create_oval(cx - 18, cy - 18, cx + 18, cy + 18, outline=mix(C["bg"], C["accent"], fade), width=2, tags="dyn")
        a = e * 3
        sx, sy = cx + 46 * math.cos(a), cy + 18 * math.sin(a)
        c.create_oval(sx - 4, sy - 4, sx + 4, sy + 4, fill="#ffffff", outline="", tags="dyn")
        self._text(cx, 52, "ORBITA OSIĄGNIĘTA", 20, mix(C["bg"], C["success"], fade))

    def _finish(self):
        self._finished = True
        self.skip_btn.state(["disabled"])
        color = C["success"] if self.positive else C["danger"]
        title = "MISJA UDANA" if self.positive else "MISJA NIEUDANA"
        self.headline.configure(text=f"{title} – {self.mission_name}")

        def step(t):
            self.headline.configure(fg=mix(C["muted"], color, t))
            for left, right in self.detail_labels:
                left.configure(fg=mix(C["panel"], C["muted"], t))
                right.configure(fg=mix(C["panel"], C["text"], t))
        tween(self, 450, step, key="reveal")
        self.close_btn.focus_set()
