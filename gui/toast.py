"""Pokazuje krótkie komunikaty w oknie programu."""
import tkinter as tk

from gui.anim import tween
from gui.theme import C, FF, FONT

_STYLE = {"success": (C["success"], "✓"), "warning": (C["warn"], "!"), "error": (C["danger"], "✕"),
          "info": (C["accent"], "i")}


class ToastManager:
    """Wyświetla krótkie komunikaty o powodzeniu, błędach i ostrzeżeniach."""

    OFFSCREEN = 380.0
    MAX = 4

    def __init__(self, root):
        self.root, self.items = root, []

    def show(self, message, kind="info", duration=3800):
        color, glyph = _STYLE.get(kind, _STYLE["info"])
        frame = tk.Frame(self.root, bg=color)                       # 1 px ramka w kolorze typu
        inner = tk.Frame(frame, bg=C["panel2"])
        inner.pack(padx=1, pady=1)
        tk.Frame(inner, bg=color, width=5).pack(side="left", fill="y")
        tk.Label(inner, text=glyph, bg=C["panel2"], fg=color, font=(FF, 14, "bold"), padx=12).pack(side="left")
        tk.Label(inner, text=message, bg=C["panel2"], fg=C["text"], font=FONT, wraplength=340, justify="left",
                 pady=13).pack(side="left", padx=(0, 18))
        item = {"frame": frame, "offset": self.OFFSCREEN, "dead": False}
        for widget in (frame, inner, *inner.winfo_children()):
            widget.bind("<Button-1>", lambda _e, it=item: self._dismiss(it))
        self.items.append(item)
        while len(self.items) > self.MAX:
            self._remove(self.items[0])
        self._layout()
        tween(frame, 340, lambda t: self._set_offset(item, self.OFFSCREEN * (1 - t)), key="in")
        frame.after(duration, lambda: self._dismiss(item))

    def _set_offset(self, item, value):
        item["offset"] = value
        self._layout()

    def _layout(self):
        y = -26
        for item in reversed(self.items):
            frame = item["frame"]
            frame.update_idletasks()
            frame.place(relx=1.0, rely=1.0, anchor="se", x=-26 + item["offset"], y=y)
            frame.lift()
            y -= frame.winfo_reqheight() + 10

    def _dismiss(self, item):
        if item["dead"]:
            return
        item["dead"] = True
        start = item["offset"]
        tween(item["frame"], 260, lambda t: self._set_offset(item, start + (self.OFFSCREEN - start) * t),
              done=lambda: self._remove(item), key="in")

    def _remove(self, item):
        item["dead"] = True
        if item in self.items:
            self.items.remove(item)
        try:
            item["frame"].destroy()
        except tk.TclError:
            pass
        self._layout()
