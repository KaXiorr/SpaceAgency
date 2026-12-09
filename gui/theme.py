"""Ustawia wspólne kolory i wygląd elementów aplikacji."""
import tkinter as tk
from tkinter import ttk

C = {
    "bg": "#0a0f1f", "side": "#070b17", "panel": "#111a33", "panel2": "#18234a", "panel3": "#1d2a58",
    "border": "#25345f", "text": "#e9efff", "muted": "#8a9bc2", "accent": "#5b8cff", "accent_hover": "#7ba3ff",
    "accent_dark": "#3d6be0", "violet": "#8b6bff", "success": "#34d399", "danger": "#ff5c7a", "warn": "#fbbf24",
    "invalid_bg": "#3a1d2c", "zebra": "#141e3c",
}
FF = "Segoe UI"
FONT = (FF, 10)
FONT_BOLD = (FF, 10, "bold")
FONT_SMALL = (FF, 9)


def mix(c1, c2, t):
    """Liniowa interpolacja dwóch kolorów #rrggbb (t=0 -> c1, t=1 -> c2)."""
    t = max(0.0, min(1.0, t))
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def apply_theme(root):
    """Ustawia wspólne kolory i style widżetów aplikacji."""
    s = ttk.Style(root)
    s.theme_use("clam")
    root.configure(bg=C["bg"])
    for opt, val in (("background", C["panel2"]), ("foreground", C["text"]), ("selectBackground", C["accent"]),
                     ("selectForeground", "#ffffff"), ("font", FONT)):
        root.option_add(f"*TCombobox*Listbox.{opt}", val)

    s.configure(".", background=C["bg"], foreground=C["text"], font=FONT, bordercolor=C["border"],
                lightcolor=C["border"], darkcolor=C["border"], troughcolor=C["panel2"], focuscolor=C["bg"],
                insertcolor=C["text"])

    # --- ramki
    for name, bg in (("TFrame", C["bg"]), ("Content.TFrame", C["bg"]), ("Panel.TFrame", C["panel"]),
                     ("Sidebar.TFrame", C["side"]), ("Panel2.TFrame", C["panel2"])):
        s.configure(name, background=bg)
    s.configure("Card.TFrame", background=C["panel"], borderwidth=1, relief="solid", bordercolor=C["border"],
                lightcolor=C["border"], darkcolor=C["border"])

    # --- etykiety (bez prefiksu: tło okna, "P": tło panelu)
    for prefix, bg in (("", C["bg"]), ("P", C["panel"])):
        s.configure(f"{prefix}Text.TLabel", background=bg, foreground=C["text"])
        s.configure(f"{prefix}Title.TLabel", background=bg, foreground=C["text"], font=(FF, 20, "bold"))
        s.configure(f"{prefix}Heading.TLabel", background=bg, foreground=C["text"], font=(FF, 12, "bold"))
        s.configure(f"{prefix}Muted.TLabel", background=bg, foreground=C["muted"])
        s.configure(f"{prefix}Small.TLabel", background=bg, foreground=C["muted"], font=(FF, 8, "bold"))
        s.configure(f"{prefix}Success.TLabel", background=bg, foreground=C["success"])
        s.configure(f"{prefix}Danger.TLabel", background=bg, foreground=C["danger"])
        s.configure(f"{prefix}Warn.TLabel", background=bg, foreground=C["warn"])
        s.configure(f"{prefix}Big.TLabel", background=bg, foreground=C["text"], font=(FF, 20, "bold"))
    s.configure("TLabel", background=C["bg"], foreground=C["text"])
    s.configure("Panel.TLabel", background=C["panel"], foreground=C["text"])
    s.configure("Side.TLabel", background=C["side"], foreground=C["muted"])
    s.configure("SideSmall.TLabel", background=C["side"], foreground=C["muted"], font=(FF, 8, "bold"))
    s.configure("SideBrand.TLabel", background=C["side"], foreground=C["text"], font=(FF, 15, "bold"))
    s.configure("SideValue.TLabel", background=C["side"], foreground=C["success"], font=(FF, 14, "bold"))

    # --- przyciski
    def button(name, bg, hover, fg="#ffffff", disabled_bg=None):
        s.configure(name, background=bg, foreground=fg, borderwidth=0, padding=(16, 8), font=FONT_BOLD,
                    focusthickness=0, relief="flat")
        s.map(name, background=[("disabled", disabled_bg or C["panel2"]), ("pressed", hover), ("active", hover)],
              foreground=[("disabled", C["muted"])])

    button("TButton", C["accent"], C["accent_hover"])
    button("Secondary.TButton", C["panel3"], C["border"], C["text"], C["panel"])
    button("Danger.TButton", "#c23a55", C["danger"])
    button("Success.TButton", "#1fa97a", C["success"])
    s.configure("Nav.TButton", background=C["side"], foreground=C["muted"], anchor="w", padding=(18, 9))

    # --- pola wprowadzania
    field = dict(fieldbackground=C["panel2"], foreground=C["text"], insertcolor=C["text"], padding=7,
                 bordercolor=C["border"], arrowcolor=C["text"], background=C["panel3"], lightcolor=C["border"],
                 darkcolor=C["border"])
    for name in ("TEntry", "TCombobox", "TSpinbox"):
        s.configure(name, **field)
        s.configure(f"Invalid.{name}", **{**field, "fieldbackground": C["invalid_bg"], "bordercolor": C["danger"],
                                          "lightcolor": C["danger"], "darkcolor": C["danger"]})
        s.map(name, bordercolor=[("focus", C["accent"])], lightcolor=[("focus", C["accent"])],
              darkcolor=[("focus", C["accent"])])
    s.map("TCombobox", fieldbackground=[("readonly", C["panel2"])], foreground=[("readonly", C["text"])],
          selectbackground=[("readonly", C["panel2"])], selectforeground=[("readonly", C["text"])])
    s.map("Invalid.TCombobox", fieldbackground=[("readonly", C["invalid_bg"])],
          selectbackground=[("readonly", C["invalid_bg"])])

    # --- tabela
    s.configure("Treeview", background=C["panel"], fieldbackground=C["panel"], foreground=C["text"],
                rowheight=32, borderwidth=0, font=FONT)
    s.configure("Treeview.Heading", background=C["panel2"], foreground=C["muted"], relief="flat",
                font=(FF, 9, "bold"), padding=(10, 8), borderwidth=0)
    s.map("Treeview.Heading", background=[("active", C["panel3"])], foreground=[("active", C["text"])])
    s.map("Treeview", background=[("selected", C["accent_dark"])], foreground=[("selected", "#ffffff")])
    s.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])   # bez ramki wokół

    # --- pozostałe
    for orient in ("Vertical", "Horizontal"):
        s.configure(f"{orient}.TScrollbar", background=C["panel3"], troughcolor=C["panel"], arrowcolor=C["muted"],
                    bordercolor=C["panel"], lightcolor=C["panel3"], darkcolor=C["panel3"], gripcount=0, arrowsize=13)
        s.map(f"{orient}.TScrollbar", background=[("active", C["border"])])
    s.configure("TSeparator", background=C["border"])
    for prefix, bg in (("", C["bg"]), ("Panel.", C["panel"])):
        for kind in ("TCheckbutton", "TRadiobutton"):
            s.configure(f"{prefix}{kind}", background=bg, foreground=C["text"], indicatorcolor=C["panel2"],
                        padding=3)
            s.map(f"{prefix}{kind}", background=[("active", bg)],
                  indicatorcolor=[("selected", C["accent"]), ("active", C["border"])])
    for name, color in (("Horizontal.TProgressbar", C["accent"]), ("Good.Horizontal.TProgressbar", C["success"]),
                        ("Mid.Horizontal.TProgressbar", C["warn"]), ("Bad.Horizontal.TProgressbar", C["danger"])):
        s.configure(name, troughcolor=C["panel2"], background=color, bordercolor=C["panel2"], lightcolor=color,
                    darkcolor=color, thickness=10)
    return s


def style_text_widget(widget):
    """Kolory klasycznych widgetów tk (Text, Listbox), których ttk nie obejmuje.
    Opcje są ustawiane osobno dla każdego typu – np. Listbox nie ma opcji insertbackground."""
    widget.configure(bg=C["panel2"], fg=C["text"], relief="flat", highlightthickness=1,
                     highlightbackground=C["border"], highlightcolor=C["accent"])
    if isinstance(widget, tk.Listbox):
        widget.configure(selectbackground=C["accent_dark"], selectforeground="#ffffff", activestyle="none")
    elif isinstance(widget, tk.Text):
        widget.configure(insertbackground=C["text"], selectbackground=C["accent_dark"],
                         selectforeground="#ffffff", wrap="word", padx=8, pady=6)
