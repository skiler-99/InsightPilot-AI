"""Fixed, in-memory vector layouts. All dynamic text comes from the masked snapshot."""

from decimal import Decimal
from fractions import Fraction
from io import BytesIO

from reportlab.pdfgen.canvas import Canvas

from insightpilot.ai.intent import QuestionError

from .snapshot import Snapshot, number, summary

INK = "#123449"
GREEN = "#087563"
LIGHT = "#E7F4F0"
SLATE = "#425E70"
PALE = "#F1F5F7"
WHITE = "#FFFFFF"
MAX_PDF = 512 * 1024


class _Pages:
    def __init__(self, data, stream):
        self.c = Canvas(stream, pagesize=(600, 820), invariant=1, pageCompression=1)
        self.c.setTitle("InsightPilot AI | Business review")
        self.c.setAuthor("InsightPilot AI")
        self.c.setCreator("InsightPilot AI")
        self.data = data
        self.pages = 3 if data["sections"] else 2

    def box(self, x, y, w, h, color):
        self.c.setFillColor(color)
        self.c.rect(x, 820 - y - h, w, h, stroke=0, fill=1)

    def text(self, x, y, s, size=10, color=INK, bold=False, width=510, right=False):
        s = str(s)
        font = "Helvetica-Bold" if bold else "Helvetica"
        size = min(size, width / max(self.c.stringWidth(s, font, 1), 1))
        if not s.isascii() or size < 6 or y > 797 or y < 10:
            raise QuestionError("Report layout limit reached. Try fewer sections.")
        self.c.setFillColor(color)
        self.c.setFont(font, size)
        draw = self.c.drawRightString if right else self.c.drawString
        draw(x, 820 - y, s)

    def para(self, y, s, width=495, size=11):
        line = ""
        for word in s.split():
            if self.c.stringWidth(line + " " + word, "Helvetica", size) > width:
                self.text(44, y, line, size, SLATE, width=width)
                y += 16
                line = ""
            line = (line + " " + word).strip()
        self.text(44, y, line, size, SLATE, width=width)

    def header(self, n, title, tag):
        self.box(0, 0, 600, 109, INK)
        self.box(0, 0, 9, 109, "#51CFAD")
        self.text(44, 34, "INSIGHTPILOT   /   AI", 10, "#8FE8CD", True)
        self.text(556, 34, tag.upper(), 9, WHITE, True, right=True)
        self.text(44, 80, title, 26, WHITE, True)
        if self.data.get("source_kind") == "synthetic_sample":
            self.text(556, 78, "SYNTHETIC SAMPLE", 11, "#8FE8CD", True, right=True)
        self.box(44, 760, 512, 1, "#C6D8DE")
        self.text(
            44,
            782,
            f"InsightPilot AI   /   v{self.data['version']}     |     {self.data['generated_utc']} UTC",
            9,
            SLATE,
        )
        self.text(
            556, 782, f"{n:02d}    /    {self.pages:02d}", 10, GREEN, True, right=True
        )

    def section(self, y, title):
        self.text(44, y, title, 14, INK, True)

    def row(self, y, label, value, shade=True):
        if shade:
            self.box(44, y - 16, 512, 24, PALE)
        self.text(54, y, label, 10, SLATE, width=212)
        self.text(546, y, value, 10, INK, True, 276, True)

    def overview(self):
        d = self.data
        q, m, c = d["quality"], d["metrics"], d["coverage"]
        self.header(1, "Business review", "Executive summary")
        span = (
            f"{c['start']}  to  {c['end']}" if c["start"] else "Date range unavailable"
        )
        self.text(
            44,
            138,
            f"{span}     /     {q['rows']:,} of {d['source_rows']:,} rows     /     {len(d['filters'])} active filters",
            11,
            GREEN,
            True,
        )
        self.para(169, summary(d))
        for i, (label, val) in enumerate(
            [
                ("REVENUE", m["revenue"]),
                ("DISTINCT ORDERS", m["distinct_orders"]),
                ("EXACT REPEATS", q["repeats"]),
            ]
        ):
            x = 44 + 174 * i
            self.box(x, 211, 164, 78, LIGHT if not i else PALE)
            self.text(x + 12, 236, label, 9, SLATE, True)
            self.text(x + 12, 270, number(val), 19, GREEN if not i else INK, True, 140)
        self.section(326, "Monthly revenue" if d["months"] else "Cell coverage")
        self.text(
            556,
            326,
            "Currency unspecified" if d["months"] else "Source cells",
            9,
            SLATE,
            right=True,
        )
        bars = [(g["month"], g["revenue"]) for g in d["months"]] or [
            ("Present", q["cells"] - q["missing"]),
            ("Missing", q["missing"]),
        ]
        scale = max(
            [abs(Decimal(v)) for _, v in bars if v is not None] + [Decimal(0)]
        ) or Decimal(1)
        negative = any(v is not None and Decimal(v) < 0 for _, v in bars)
        origin = 227 if negative else 133
        for i, (label, val) in enumerate(bars):
            y = 370 + i * 60 if len(bars) <= 2 else 360 + i * 27
            self.text(44, y, label, 10, INK, True)
            self.box(133, y - 10, 188, 11, PALE)
            if val is not None:
                length = float(Decimal(val) / scale) * (94 if negative else 188)
                self.box(
                    origin + min(0, length),
                    y - 10,
                    abs(length),
                    11,
                    GREEN if length >= 0 else "#B45231",
                )
            self.text(556, y, number(val), 11, INK, True, 225, True)
            if d["months"] and len(bars) <= 2:
                month = d["months"][i]
                self.text(
                    44,
                    y + 20,
                    f"{month['observed']} observed days    /    {month['first']} to {month['last']}    /    {month['valid']} valid revenue rows",
                    10,
                    SLATE,
                )
        self.para(
            532,
            "Latest observed months only. Coverage may be partial or unequal. Missing days are never treated as zero."
            if d["months"]
            else "No monthly revenue series available. Counts describe the selected source cells.",
        )
        self.section(592, "Quality and reconciliation")
        for i, (label, val) in enumerate(
            [
                ("Missing cells", f"{q['missing']:,} of {q['cells']:,}"),
                ("Excluded revenue measures", number(m["excluded"])),
                ("Revenue excluding exact repeats", number(m["without_repeats"])),
                ("Difference from repeats", number(m["repeat_difference"], True)),
            ]
        ):
            self.row(621 + i * 25, label, val, i % 2 == 0)
        self.text(44, 739, d["privacy"], 9, SLATE)
        self.c.showPage()

    def appendix(self):
        d = self.data
        q, m, c = d["quality"], d["metrics"], d["coverage"]
        self.header(2, "Calculation appendix", "Scope and evidence")
        self.section(145, "Selection and mapping")

        def position(key):
            n = d["mapping"][key]
            return str(n) if n else "N/A"

        items = [
            ("Rows / columns", f"{q['rows']:,} / {q['columns']}"),
            (
                "Revenue / date / order ID columns",
                " / ".join(position(k) for k in ("revenue", "date", "order_id")),
            ),
            (
                "Filters (column, count)",
                ", ".join(
                    f"{f['kind']} ({f['column']}, {f['count']})" for f in d["filters"]
                )
                or "All rows",
            ),
            (
                "Interpreted columns / failures",
                f"{len(d['interpretations'])} / {sum(i['failures'] for i in d['interpretations'])}",
            ),
            (
                "Observed days / undated rows",
                f"{c['observed']} / {number(c['undated'])}",
            ),
            (
                "Valid revenue / source nulls",
                f"{number(m['valid'])} / {number(m['missing'])}",
            ),
        ]
        for i, pair in enumerate(items):
            self.row(176 + 25 * i, *pair, i % 2 == 0)
        self.section(348, "How to reproduce these figures")
        lines = [
            "01   Apply the same field mappings, interpretations and filters to the original table. Column positions start at one. See JSON for interpretation details.",
            "02   Sum finite revenue, including zero, negative values and repeated rows. Exclusions count missing, failed and non-finite measures.",
            "03   For the separate comparison, keep the first occurrence of each exact typed source row. Difference = all revenue minus this comparison.",
            "04   Count distinct non-null order IDs by type and value. Count missing cells before interpretation. No rows are cleaned or replaced.",
            "05   Group dated revenue by calendar month. Undated rows stay in the historical total. The chart shows up to six observed months.",
        ]
        for i, s in enumerate(lines):
            self.para(378 + 42 * i, s, size=10.5)
        self.section(602, "Limits and omissions")
        notes = d["omissions"] or ["All requested calculations are included."]
        for i, note in enumerate(notes):
            self.text(44, 625 + 14 * i, "- " + note, 9, SLATE, width=510)
        self.text(
            44,
            748,
            "Filter values are withheld. Reproduction requires the original selection. These aggregates do not establish causes.",
            9,
            SLATE,
        )
        self.c.showPage()

    def optional(self):
        self.header(3, "Selected analyses", "Historical and hypothetical")
        s = self.data["sections"]
        y = 142
        if "investigation" in s:
            study = s["investigation"]
            self.section(y, "Historical comparison")
            for i, side in enumerate(("before", "after")):
                w = study[side]
                self.row(
                    y + 30 + i * 27,
                    f"{w['start']} to {w['end']}",
                    f"{number(w['revenue'])}   /   {w['rows']} rows   /   {w['repeats']} repeats",
                    not i,
                )
            self.text(
                44,
                y + 84,
                "Signed change    " + number(study["change"], True),
                11,
                GREEN,
                True,
            )
            self.text(
                44,
                y + 101,
                "Check coverage or exclusions before comparing."
                if study["coverage_warning"]
                else "Inclusive windows. Exact repeats retained.",
                9,
                SLATE,
            )
            y += 132
        if "forecast" in s:
            fc = s["forecast"]
            self.section(y, "Seven-day estimates")
            self.text(
                44,
                y + 21,
                f"{fc['method']}   /   {fc['days']} training days through {fc['through']}   /   Currency unspecified",
                10,
                SLATE,
            )
            for i, point in enumerate(fc["estimates"]):
                x = 44 + 73 * i
                self.box(x, y + 35, 70, 47, LIGHT)
                self.text(x + 5, y + 51, point["date"], 8, SLATE)
                v = Decimal(point["value"])
                self.text(
                    x + 5,
                    y + 71,
                    f"{v:,.2f}" if abs(v) < 10**9 else f"{v:.3E}",
                    10,
                    GREEN,
                    True,
                    61,
                )
            self.text(44, y + 104, "Error in daily revenue units", 10, INK, True)
            self.text(
                546,
                y + 104,
                "Validation MAE / RMSE          Holdout MAE / RMSE",
                9,
                SLATE,
                True,
                right=True,
            )
            for i, (method, pair) in enumerate(fc["scores"].items()):
                self.row(
                    y + 129 + i * 26,
                    method,
                    "          ".join(
                        f"{float(v['mae']):,.2f} / {float(v['rmse']):,.2f}"
                        for v in (pair["validation"], pair["holdout"])
                    ),
                    not i,
                )
            self.text(
                44,
                y + 181,
                "Two validation weeks select by MAE before the final week. Short histories limit reliability.",
                9,
                SLATE,
            )
            y += 213
        if "scenario" in s:
            a = s["scenario"]
            self.section(y, "Hypothetical revenue")
            self.text(
                44,
                y + 23,
                f"Uniform price {a['price']}% and volume {a['volume']}%   /   Factor {a['factor']}   /   No estimated elasticity",
                10,
                SLATE,
            )
            self.row(y + 51, "Scenario value", number(a["value"]))
            self.row(
                y + 77,
                "Change from historical revenue",
                number(a["change"], True),
                False,
            )
            y += 110
        if "alert" in s:
            a = s["alert"]
            self.section(y, "Local alert check")
            status = {True: "Triggered", False: "No alert", None: "Unavailable"}[
                a["triggered"]
            ]
            self.text(
                44,
                y + 22,
                f"{status}   /   {a['direction']} of at least {a['threshold']}% over {a['days']} days   /   Exact ratio used",
                10,
                GREEN,
                True,
            )
            for i, w in enumerate(a["windows"]):
                self.row(
                    y + 48 + i * 25,
                    f"{w['start']} to {w['end']}",
                    number(w["revenue"]),
                    not i,
                )
            rate = (
                f"Change {float(Fraction(a['percent_ratio'])):+.6f}%   /   "
                if a["percent_ratio"] is not None
                else ""
            )
            self.text(44, y + 98, rate + a["reason"], 9, SLATE)
        self.text(
            44,
            740,
            "Estimates and scenarios never change actuals or trigger alerts. See the JSON companion for exact inputs.",
            9,
            SLATE,
        )
        self.c.showPage()


def render_pdf(snapshot: Snapshot) -> bytes:
    stream = BytesIO()
    pages = _Pages(snapshot.read(), stream)
    pages.overview()
    pages.appendix()
    if pages.pages == 3:
        pages.optional()
    pages.c.save()
    if stream.tell() > MAX_PDF:
        raise QuestionError("Report exceeds the 512 KiB PDF limit.")
    return stream.getvalue()
