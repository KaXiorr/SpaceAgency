"""Dodaje animacje tła, liczb i banerów w aplikacji."""
import math
import random
import time
import tkinter as tk
from PIL import Image, ImageTk, ImageOps
from pathlib import Path

from gui.theme import C, FF, mix

ANIMATIONS = True   # False wyłącza wszystkie animacje (stan końcowy ustawiany natychmiast)


def ease_out_cubic(t):
    """Spowalnia animację pod koniec ruchu, żeby wyglądała naturalniej."""
    return 1 - (1 - t) ** 3


def ease_in_out(t):
    """Łagodnie rozpoczyna i kończy animację."""
    return t * t * (3 - 2 * t)


def tween(widget, duration_ms, step, done=None, ease=ease_out_cubic, key=None, interval=16):
    """Wywołuje step(postęp 0..1) co ~16 ms. Nowy tween z tym samym `key` anuluje poprzedni."""
    token = object()
    if key is not None:
        widget.__dict__.setdefault("_tween_tokens", {})[key] = token
    if not ANIMATIONS or duration_ms <= 0:
        step(1.0)
        if done:
            done()
        return
    start = time.perf_counter()

    def tick():
        try:
            if not widget.winfo_exists():
                return
            if key is not None and widget.__dict__.get("_tween_tokens", {}).get(key) is not token:
                return
            t = min(1.0, (time.perf_counter() - start) * 1000 / duration_ms)
            step(ease(t))
            if t < 1.0:
                widget.after(interval, tick)
            elif done:
                done()
        except tk.TclError:
            return
    tick()


def count_up(widget, var, start, end, fmt, duration=700, key="count"):
    """Animuje liczbę w StringVar od `start` do `end`."""
    tween(widget, duration, lambda t: var.set(fmt(start + (end - start) * t)), key=key)


class Starfield(tk.Canvas):
    """Animowane gwiezdne niebo: migoczące gwiazdy, powolny dryf, poświata mgławic, spadające meteory."""

    def __init__(self, parent, count=130):
        super().__init__(parent, bg=C["bg"], highlightthickness=0, bd=0)
        self.count, self.stars, self._size, self._running = count, [], (0, 0), True
        self.bind("<Configure>", self._on_configure)
        self.bind("<Destroy>", self._on_destroy)
        self.after(40, self._tick)
        self.after(2500, self._meteor)

    def _on_destroy(self, event):
        if event.widget is self:
            self._running = False

    def _on_configure(self, event):
        if (event.width, event.height) != self._size and event.width > 10:
            self._size = (event.width, event.height)
            self._populate()

    def _glow(self, cx, cy, radius, color):
        for i in range(16):
            r = radius * (1 - i / 16)
            self.create_oval(cx - r, cy - r, cx + r, cy + r, outline="", tags=("glow", "bg"),
                             fill=mix(C["bg"], color, ((i + 1) / 16) ** 1.7 * 0.85))

    def _populate(self):
        self.delete("bg")            # nie "all" – w canvasie siedzi osadzone okno (karta logowania)
        w, h = self._size
        self.stars = []
        for _ in range(self.count):
            size = random.choice((1, 1, 1, 2, 2, 3))
            x, y = random.uniform(0, w), random.uniform(0, h)
            color = random.choice(("#ffffff", "#bcd0ff", "#ffe8c2"))
            item = self.create_oval(x, y, x + size, y + size, fill=color, outline="", tags="bg")
            self.stars.append([item, x, y, size, 0.08 + size * 0.12, random.uniform(0, 6.28), color])

    def _tick(self):
        if not self._running:
            return
        try:
            if self.winfo_ismapped() and self.stars:
                w, now = self._size[0], time.perf_counter()
                for star in self.stars:
                    item, x, y, size, speed, phase, color = star
                    x += speed
                    if x > w:
                        x = -size
                    star[1] = x
                    self.coords(item, x, y, x + size, y + size)
                    self.itemconfigure(item, fill=mix(C["bg"], color, 0.5 + 0.5 * math.sin(now * 1.6 + phase)))
            self.after(40, self._tick)
        except tk.TclError:
            pass

    def _meteor(self):
        if not self._running:
            return
        try:
            w, h = self._size
            if self.winfo_ismapped() and w > 300:
                x0, y0 = random.uniform(0.3 * w, w), random.uniform(0, 0.4 * h)
                item = self.create_line(x0, y0, x0, y0, fill="#cfe0ff", width=2, capstyle="round")

                def step(t):
                    tail = max(0.0, t - 0.3)
                    self.coords(item, x0 - 300 * tail, y0 + 190 * tail, x0 - 300 * t, y0 + 190 * t)
                    self.itemconfigure(item, fill=mix("#cfe0ff", C["bg"], t ** 2))
                tween(self, 900, step, done=lambda: self.delete(item), ease=lambda t: t)
            self.after(random.randint(3500, 8000), self._meteor)
        except tk.TclError:
            pass


class HeroBanner(tk.Canvas):
    """Baner pulpitu: gradient, gwiazdy, planeta z pierścieniem orbity i krążącym satelitą."""

    
    def __init__(self, parent, height=124):
        super().__init__(parent, height=height, bg=C["panel"], highlightthickness=1,
                        highlightbackground=C["border"], bd=0)

        assets = Path(__file__).resolve().parent.parent / "assets"

        self.background_original = Image.open(
            assets / "SpaceBackground.jpg"
        ).convert("RGB")

        self.background_image = None
        self.bind("<Configure>", self._on_configure)

        planet_img = Image.open(assets / "earth.png").convert("RGBA")
        satellite_img = Image.open(assets / "satelita.png").convert("RGBA")

        self.planet_image = ImageTk.PhotoImage(
            planet_img.resize((100, 100), Image.Resampling.LANCZOS)
        )

        self.satellite_image = ImageTk.PhotoImage(
            satellite_img.resize((32, 32), Image.Resampling.LANCZOS)
        )

        self.title, self.subtitle = "SpaceAgency", ""
        self._angle, self._geo, self._running = 0.0, None, True
        self._stars = [
            (random.random(), random.random(), random.choice((1, 2)))
            for _ in range(60)
        ]

        self.bind("<Destroy>", lambda e: setattr(self, "_running", e.widget is not self))
        self.after(40, self._tick)
    
    def _on_configure(self, event=None):
        width = self.winfo_width()
        height = self.winfo_height()

        if width <= 1 or height <= 1:
            return

        resized = ImageOps.fit(
            self.background_original,
            (width, height),
            method=Image.Resampling.LANCZOS
        )

        self.background_image = ImageTk.PhotoImage(resized)

        self._draw()

    def set_text(self, title, subtitle):
        self.title, self.subtitle = title, subtitle
        if self.winfo_width() > 10:
            self.itemconfigure("title", text=title)
            self.itemconfigure("sub", text=subtitle)

    
    def _draw(self):
        self.delete("all")

        w, h = self.winfo_width(), self.winfo_height()
        if w < 50 or self.background_image is None:
            return

        # Tło — musi być narysowane jako pierwsze
        self.create_image(
            0, 0,
            image=self.background_image,
            anchor="nw",
            tags="background"
        )

        self.create_image(
            0, 0,
            image=self.background_image,
            anchor="nw"
        )

        # Pozycja planety
        cx, cy = w - 150, h / 2

        # Orbita
        self.create_oval(
            cx - 112, cy - 24,
            cx + 112, cy + 24,
            outline=mix("#16275a", C["accent_hover"], 0.5),
            width=1,
            tags="orbit"
        )

        # Planeta
        self.planet = self.create_image(
            cx, cy,
            image=self.planet_image,
            tags="planet"
        )

        # Satelita
        self.sat = self.create_image(
            cx + 112, cy,
            image=self.satellite_image,
            tags="satellite"
        )

        self._geo = (cx, cy, 112, 24)

        # Teksty
        self.create_text(
            28, h / 2 - 14,
            text=self.title,
            anchor="w",
            fill=C["text"],
            font=(FF, 20, "bold"),
            tags="title"
        )

        self.create_text(
            28, h / 2 + 18,
            text=self.subtitle,
            anchor="w",
            fill=C["muted"],
            font=(FF, 10),
            tags="sub"
        )


        self._geo = (cx, cy, 112, 24)

    def _tick(self):
        if not self._running:
            return
        try:
            if self.winfo_ismapped() and self._geo:
                cx, cy, rx, ry = self._geo
                self._angle += 0.035
                x, y = cx + rx * math.cos(self._angle), cy + ry * math.sin(self._angle)
                self.coords(self.sat, x, y)
                if math.sin(self._angle) < 0:                    # satelita za planetą
                    self.tag_lower(self.sat, "planet")
                else:
                    self.tag_raise(self.sat)
            self.after(40, self._tick)
        except tk.TclError:
            pass
