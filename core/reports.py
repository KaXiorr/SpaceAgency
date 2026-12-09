"""Tworzy pliki PDF z podsumowaniem danych agencji."""
import os
from datetime import datetime
from xml.sax.saxutils import escape

from core.errors import BusinessError

try:
    from reportlab.graphics.charts.barcharts import VerticalBarChart
    from reportlab.graphics.shapes import Drawing
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    REPORTLAB_OK = True
except ImportError:  # pragma: no cover
    REPORTLAB_OK = False

_FONT_CANDIDATES = [
    (r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\arialbd.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ("/Library/Fonts/Arial.ttf", "/Library/Fonts/Arial Bold.ttf"),
    ("/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
    (os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "DejaVuSans.ttf"),
     os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "DejaVuSans-Bold.ttf")),
]
_PL = str.maketrans("ąćęłńóśźżĄĆĘŁŃÓŚŹŻ", "acelnoszzACELNOSZZ")


def money(value):
    """Formatuje kwotę do pokazania w raporcie."""
    return f"{value:,.0f} $".replace(",", " ")


class PdfReport:
    """Buduje raport PDF z podsumowaniem danych agencji."""
    SCOPES = {"full": "Raport pełny", "missions": "Raport misji", "finance": "Raport finansowy"}

    def __init__(self, services):
        if not REPORTLAB_OK:
            raise BusinessError("Do generowania PDF wymagana jest biblioteka reportlab:\n  pip install reportlab")
        self.s = services
        self.font, self.font_bold, self.unicode_ok = self._register_font()

    @staticmethod
    def _register_font():
        for regular, bold in _FONT_CANDIDATES:
            if os.path.exists(regular) and os.path.exists(bold):
                try:
                    pdfmetrics.registerFont(TTFont("SA-Font", regular))
                    pdfmetrics.registerFont(TTFont("SA-Font-Bold", bold))
                    return "SA-Font", "SA-Font-Bold", True
                except Exception:  # noqa: BLE001 – uszkodzona czcionka -> próbujemy następną
                    continue
        return "Helvetica", "Helvetica-Bold", False   # brak czcionki z polskimi znakami -> transliteracja

    def _t(self, value):
        text = "" if value is None else str(value)
        return escape(text if self.unicode_ok else text.translate(_PL))

    # ------------------------------------------------------------------ budowanie dokumentu
    def generate(self, path, scope="full", include_chart=True):
        """Zapisuje wybrany rodzaj raportu do wskazanego pliku."""
        if scope not in self.SCOPES:
            raise BusinessError("Nieznany zakres raportu.")
        styles = self._styles()
        story = [Paragraph(self._t("SpaceAgency – " + self.SCOPES[scope]), styles["title"]),
                 Paragraph(self._t(f"Wygenerowano: {datetime.now():%Y-%m-%d %H:%M} • użytkownik: "
                                   f"{self.s.db.current_user}"), styles["small"]), Spacer(1, 6 * mm)]
        story += self._summary(styles)
        if scope in ("full", "missions"):
            story += self._missions(styles, include_chart)
        if scope == "full":
            story += self._rockets(styles) + self._employees(styles) + self._contracts(styles)
        if scope in ("full", "finance"):
            story += self._finance(styles)
        doc = SimpleDocTemplate(path, pagesize=landscape(A4), leftMargin=15 * mm, rightMargin=15 * mm,
                                topMargin=15 * mm, bottomMargin=15 * mm, title="SpaceAgency – raport",
                                author="SpaceAgency")
        try:
            doc.build(story, onFirstPage=self._footer, onLaterPages=self._footer)
        except OSError as exc:
            raise BusinessError(f"Nie można zapisać pliku PDF: {exc}") from exc
        return path

    def _footer(self, canvas, doc):
        canvas.saveState()
        canvas.setFont(self.font, 8)
        canvas.setFillColor(colors.grey)
        text = "SpaceAgency • strona %d" % doc.page
        canvas.drawRightString(doc.pagesize[0] - 15 * mm, 8 * mm, text)
        canvas.restoreState()

    def _styles(self):
        base = getSampleStyleSheet()["Normal"]
        return {
            "title": ParagraphStyle("t", parent=base, fontName=self.font_bold, fontSize=20, leading=24,
                                    textColor=colors.HexColor("#14284b")),
            "h2": ParagraphStyle("h2", parent=base, fontName=self.font_bold, fontSize=13, leading=16,
                                 spaceBefore=10, spaceAfter=4, textColor=colors.HexColor("#1f3a68")),
            "small": ParagraphStyle("s", parent=base, fontName=self.font, fontSize=9, textColor=colors.grey),
            "cell": ParagraphStyle("c", parent=base, fontName=self.font, fontSize=8, leading=10),
            "head": ParagraphStyle("hd", parent=base, fontName=self.font_bold, fontSize=8, leading=10,
                                   textColor=colors.white),
        }

    def _table(self, styles, headers, rows, widths=None):
        data = [[Paragraph(self._t(h), styles["head"]) for h in headers]]
        data += [[Paragraph(self._t(c), styles["cell"]) for c in row] for row in rows]
        if len(data) == 1:
            data.append([Paragraph(self._t("Brak danych"), styles["cell"])] + [""] * (len(headers) - 1))
        table = Table(data, colWidths=widths, repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f3a68")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#eef2fa")]),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#b8c2d6")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]))
        return table

    # ------------------------------------------------------------------ sekcje
    def _summary(self, styles):
        st, balance = self.s.stats.summary(), self.s.finance.balance()
        rows = [["Saldo budżetu", money(balance)], ["Przeprowadzone misje", st["launches"]],
                ["Udane / nieudane", f"{st['successes']} / {st['failures']}"],
                ["Skuteczność misji", f"{st['success_rate']:.1f}%"], ["Łączny koszt misji", money(st["cost"])],
                ["Łączne nagrody", money(st["reward"])], ["Łączne kary", money(st["penalty"])],
                ["Wynik netto misji", money(st["profit"])]]
        return [Paragraph(self._t("Podsumowanie"), styles["h2"]),
                self._table(styles, ["Wskaźnik", "Wartość"], rows, [80 * mm, 60 * mm])]

    def _missions(self, styles, include_chart):
        out = [Paragraph(self._t("Historia misji"), styles["h2"])]
        rows = [[h["launch_date"], h["mission_name"], h["rocket_name"], h["destination"], h["outcome"],
                 money(h["cost"]), money(h["reward"]), money(h["penalty"]), money(h["profit"])]
                for h in self.s.history.list_rows()]
        out.append(self._table(styles, ["Data", "Misja", "Rakieta", "Cel", "Wynik", "Koszt", "Nagroda", "Kara",
                                        "Wynik netto"], rows,
                               [22 * mm, 40 * mm, 28 * mm, 50 * mm, 22 * mm, 25 * mm, 25 * mm, 22 * mm, 25 * mm]))
        data = self.s.stats.by_rocket()
        if include_chart and data:
            drawing = Drawing(480, 190)
            chart = VerticalBarChart()
            chart.x, chart.y, chart.width, chart.height = 40, 30, 400, 130
            chart.data = [[float(d["rate"]) for d in data]]
            chart.categoryAxis.categoryNames = [self._t(d["label"]) for d in data]
            chart.categoryAxis.labels.fontName = self.font
            chart.valueAxis.labels.fontName = self.font
            chart.valueAxis.valueMin, chart.valueAxis.valueMax = 0, 100
            chart.bars[0].fillColor = colors.HexColor("#4f8cff")
            drawing.add(chart)
            out += [Paragraph(self._t("Skuteczność misji wg rakiety [%]"), styles["h2"]), drawing]
        return out

    def _rockets(self, styles):
        rows = [[r["name"], r["fuel_type"], r["status"], r["parts_count"], f"{r['total_thrust']:,.0f}".replace(",", " "),
                 f"{r['payload_capacity']:,.0f}".replace(",", " "), f"{r['reliability']:.1f}", money(r["total_cost"])]
                for r in self.s.rockets.list_rows()]
        return [Paragraph(self._t("Rakiety"), styles["h2"]),
                self._table(styles, ["Nazwa", "Paliwo", "Status", "Części", "Ciąg [kN]", "Ładunek [kg]",
                                     "Niezawodność [%]", "Koszt budowy"], rows)]

    def _employees(self, styles):
        rows = [[f"{e['first_name']} {e['last_name']}", e["role"], e["status"], money(e["daily_rate"]),
                 e["experience_years"], e["planned_missions"]] for e in self.s.employees.list_rows()]
        return [Paragraph(self._t("Personel"), styles["h2"]),
                self._table(styles, ["Pracownik", "Stanowisko", "Status", "Stawka dzienna", "Doświadczenie [lata]",
                                     "Planowane misje"], rows)]

    def _contracts(self, styles):
        rows = [[c["client"], c["title"], c["status"], money(c["reward"]), money(c["penalty"]), c["deadline"]]
                for c in self.s.contracts.list_rows()]
        return [Paragraph(self._t("Kontrakty"), styles["h2"]),
                self._table(styles, ["Zleceniodawca", "Tytuł", "Status", "Nagroda", "Kara", "Termin"], rows)]

    def _finance(self, styles):
        rows = [[t["tx_date"], t["description"], t["category"], money(t["amount"])]
                for t in self.s.finance.list_rows()[:60]]
        return [Paragraph(self._t("Ostatnie transakcje (do 60)"), styles["h2"]),
                self._table(styles, ["Data", "Opis", "Kategoria", "Kwota"], rows,
                            [28 * mm, 120 * mm, 40 * mm, 40 * mm])]
