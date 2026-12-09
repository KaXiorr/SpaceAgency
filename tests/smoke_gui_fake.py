"""Sprawdza ekrany aplikacji bez otwierania prawdziwego okna."""

import sys, types, tempfile, os, time, random
sys.path.insert(0, "/home/claude/SpaceAgency")

EMPTY = {"selection", "get_children", "winfo_children", "curselection", "children"}
SIZES = {"winfo_width", "winfo_height", "winfo_reqwidth", "winfo_reqheight", "winfo_rootx", "winfo_rooty"}

class FakeW:
    """Prosta atrapa widgetu, która pozwala uruchomić GUI w teście."""

    def __init__(self, *a, **k):
        self.a, self.k = a, k
    def __getattr__(self, name):
        if name.startswith("__"): raise AttributeError(name)
        if name in EMPTY: return lambda *a, **k: ()
        if name in SIZES: return lambda *a, **k: 800
        if name in ("winfo_exists", "winfo_ismapped"): return lambda *a, **k: 1
        if name in ("grab_current",): return lambda *a, **k: None
        if name in ("winfo_toplevel", "master"): return lambda *a, **k: self
        if name in ("get", "cget"): return lambda *a, **k: ""
        if name in ("create_oval","create_rectangle","create_line","create_polygon","create_text","create_arc","create_window"):
            return lambda *a, **k: 1
        if name in ("after",): return lambda *a, **k: 0
        return lambda *a, **k: 0
    def __setitem__(self, k, v): pass
    def __getitem__(self, k): return 0
    def invoke(self): pass
    def bind(self, *a, **k): pass

# prawdziwy słownik atrybutów dla tween (widget.__dict__.setdefault)
class W(FakeW):
    """Atrapa widgetu z domyślną wartością tekstową."""

    pass
def mk(name):
    """Tworzy atrapę widgetu na podstawie jego nazwy."""
    return type(name, (W,), {})

class Var:
    """Zastępuje zmienną Tkinter zwykłą wartością w teście."""

    def __init__(self, *a, value=None, **k): self.v = value
    def get(self): return self.v if self.v is not None else ""
    def set(self, v): self.v = v
    def trace_add(self, *a, **k): pass

tk = types.ModuleType("tkinter"); ttk = types.ModuleType("tkinter.ttk"); fd = types.ModuleType("tkinter.filedialog")
for n in ("Tk","Toplevel","Canvas","Text","Listbox","Frame","Label"): setattr(tk, n, mk(n))
tk.TclError = type("TclError", (Exception,), {})
tk.StringVar = Var; tk.BooleanVar = Var
for n in ("Frame","Label","Button","Entry","Combobox","Spinbox","Treeview","Scrollbar","Progressbar","Separator","Checkbutton","Radiobutton","Style"):
    setattr(ttk, n, mk(n))
fd.asksaveasfilename = lambda **k: ""; fd.askopenfilename = lambda **k: ""
tk.ttk = ttk; tk.filedialog = fd
for n, m in (("tkinter", tk), ("tkinter.ttk", ttk), ("tkinter.filedialog", fd)): sys.modules[n] = m

import gui.dialogs as dialogs
from gui.app import SpaceAgencyApp, NAV, LoginFrame
import gui.views.missions as vm
import gui.anim, gui.launch
from gui.launch import LaunchDialog

root = tk.Tk()
db = os.path.join(tempfile.mkdtemp(), "t.db")
app = SpaceAgencyApp(root, db)
print("login ok")
login = app.container  # LoginFrame stworzony
user = app.services.auth.authenticate("admin", "admin123")
app.show_main(user)
for key, *_ in NAV:
    app.show_view(key)
print("widoki ok:", sorted(app.views))
# formularze CRUD
for key in ("rockets", "parts", "employees", "contracts", "finance", "missions"):
    v = app.views[key]
    v.add()
    row = v.rows[0] if v.rows else None
    v.rows = v.rows; v._apply()
    v._on_tree_select()
    v.sort_by(v.columns[0].key)
    if row:
        v.on_select(row)
print("crud ok")
# panel misji + akcje
m = app.views["missions"]; planned = [r for r in m.rows if r["status"] == "Planowana"][0]
m.on_select(planned); m.assign_crew()
vm.ask_yes_no = lambda *a, **k: True
created = []
orig_init = LaunchDialog.__init__
m.launch()
print("launch (z atrapą) ok")
# animacja startu – symulacja pętli dla obu wyników
for positive in (True, False):
    d = LaunchDialog.__new__(LaunchDialog)
    W.__init__(d)
    d.__dict__.update(dict(positive=positive, lines=[("a","1")], mission_name="X", rocket_name="R", destination="D",
        _alive=True, _finished=False, _smoke=[], _last=None, detail_labels=[(W(),W())], headline=W(), skip_btn=W(), close_btn=W(),
        canvas=W(), stars=[[1, 10.0, 10.0, 1]], _boom=[(0.1, 100, 4, "#ffffff")]*5))
    d.after = lambda *a, **k: 0
    for secs in (0.2, 1.0, 2.0, 2.6, 3.0, 3.6, 4.0, 5.5, 8.0):
        d.t0 = time.perf_counter() - secs
        d._tick()
    assert d._finished, positive
print("animacja startu ok")
# wykresy, hero, starfield, nav, toast
from gui.widgets import BarChart, DonutChart
b = BarChart(root, "t"); b.set_data(["a","b"], [3, -2]); b.redraw()
dn = DonutChart(root, "t"); dn.set_data([("a", 3, "#fff"), ("b", 0, "#000")]); dn.redraw()
dn.set_data([("a", 3, "#ffffff")]); dn.redraw()
from gui.anim import Starfield, HeroBanner
s = Starfield(root); s._size = (800, 800); s._populate(); s._tick(); s._meteor()
h = HeroBanner(root); h._draw(); h._tick(); h.set_text("a", "b")
from gui.nav import NavItem
n = NavItem(root, "k", "T", "dashboard", lambda: None); n.redraw(); n.set_active(True)
for icon in ("dashboard","rockets","parts","missions","employees","contracts","finance","history","stats","data","audit"):
    from gui.nav import draw_icon; draw_icon(W(), icon, 0, 0, "#ffffff")
app.toast("x", "success"); app.success("ok"); app.warn("w")
app.update_balance()
print("ALL OK")
