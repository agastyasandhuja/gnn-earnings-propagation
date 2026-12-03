"""Builds docs/earnings_propagation_results.pdf (needs reportlab; not part of the project venv).
Numbers are copied from data/*.txt outputs of the pipeline run on 2026-11-16."""
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.graphics.shapes import Drawing, Line, Rect, String
from reportlab.platypus import (KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

OUT = Path(__file__).with_name("earnings_propagation_results.pdf")
NAVY = colors.HexColor("#1F3A5F")
GREY = colors.HexColor("#6B7280")
LIGHT = colors.HexColor("#EEF2F7")
RED = colors.HexColor("#B42318")
GREEN = colors.HexColor("#1B7F4B")

ss = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=ss["Heading1"], textColor=NAVY, fontSize=15, spaceBefore=14, spaceAfter=6)
H2 = ParagraphStyle("H2", parent=ss["Heading2"], textColor=NAVY, fontSize=12, spaceBefore=10, spaceAfter=4)
B = ParagraphStyle("B", parent=ss["BodyText"], fontSize=9.6, leading=13.4, spaceAfter=5)
BUL = ParagraphStyle("BUL", parent=B, leftIndent=14, bulletIndent=4, spaceAfter=2.5)
CAP = ParagraphStyle("CAP", parent=B, fontSize=8.3, leading=11, textColor=GREY, spaceAfter=8)
CELL = ParagraphStyle("CELL", parent=B, fontSize=8.4, leading=10.5, spaceAfter=0)
CELLB = ParagraphStyle("CELLB", parent=CELL, fontName="Helvetica-Bold")
TITLE = ParagraphStyle("T", parent=ss["Title"], textColor=NAVY, fontSize=20, leading=24, alignment=TA_LEFT, spaceAfter=4)
SUB = ParagraphStyle("S", parent=B, fontSize=10.5, textColor=GREY, spaceAfter=12)
BOX = ParagraphStyle("BOX", parent=B, fontSize=9.8, leading=13.8, spaceAfter=0)


def P(t, s=B):
    return Paragraph(t, s)


H1.keepWithNext = True
H2.keepWithNext = True


def bullets(items):
    return [Paragraph(i, BUL, bulletText="•") for i in items]


def table(rows, widths, note=None, bold_rows=()):
    data = [[Paragraph(str(c), CELLB if r == 0 or r in bold_rows else CELL) for c in row] for r, row in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), LIGHT),
        ("LINEBELOW", (0, 0), (-1, 0), 0.8, NAVY),
        ("LINEBELOW", (0, -1), (-1, -1), 0.5, GREY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#FAFBFC")]),
    ]))
    out = [t]
    if note:
        out.append(Spacer(1, 3))
        out.append(P(note, CAP))
    return out


def callout(text, color=NAVY):
    t = Table([[Paragraph(text, BOX)]], colWidths=[6.9 * inch])
    t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.9, color), ("BACKGROUND", (0, 0), (-1, -1), LIGHT),
                           ("LEFTPADDING", (0, 0), (-1, -1), 9), ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                           ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
    return t


def placebo_chart():
    """Horizontal bars: share of random graphs the real graph beats. 95% line = conventional bar."""
    items = [
        ("15 firms, all links (original)", 96.6),
        ("39 firms, all links", 53.2),
        ("39 firms, same-group control", 21.8),
        ("Chip-chip, same-group control", 96.8),
        ("Chip news -> customers", 87.6),
        ("Small supplier news -> chip", 12.4),
        ("Options surprise, all links", 59.4),
        ("Options surprise, chip-chip", 90.8),
        ("H1 early -> late reporters", 19.8),
        ("H2 monthly network momentum", 75.0),
        ("H3 volatility spillover", 34.0),
    ]
    W, rowh, left = 6.9 * inch, 17, 2.35 * inch
    Hh = rowh * len(items) + 34
    d = Drawing(W, Hh)
    plotw = W - left - 30
    y0 = Hh - 22
    x95 = left + plotw * 0.95
    x50 = left + plotw * 0.50
    d.add(Line(x95, 8, x95, y0, strokeColor=RED, strokeWidth=0.9, strokeDashArray=[3, 2]))
    d.add(Line(x50, 8, x50, y0, strokeColor=GREY, strokeWidth=0.6, strokeDashArray=[1, 2]))
    d.add(String(x95, y0 + 4, "95% (significance bar)", fontName="Helvetica", fontSize=7.5, fillColor=RED, textAnchor="middle"))
    d.add(String(x50, y0 + 4, "50% (pure chance)", fontName="Helvetica", fontSize=7.5, fillColor=GREY, textAnchor="middle"))
    for k, (lab, v) in enumerate(items):
        y = y0 - (k + 1) * rowh
        d.add(String(left - 6, y + 4, lab, fontName="Helvetica", fontSize=8, textAnchor="end", fillColor=colors.black))
        c = GREEN if v >= 95 else (colors.HexColor("#8FA3BF") if v >= 50 else colors.HexColor("#C9D3E0"))
        d.add(Rect(left, y + 1, plotw * v / 100, rowh - 5, fillColor=c, strokeColor=None))
        lx = left + plotw * v / 100 + 4
        d.add(Rect(lx - 1, y + 2, 30, 10, fillColor=colors.white, strokeColor=None))
        d.add(String(lx, y + 4, f"{v:.1f}%", fontName="Helvetica", fontSize=7.5))
    return d


def footer(c, doc):
    c.saveState()
    c.setFont("Helvetica", 7.5)
    c.setFillColor(GREY)
    c.drawString(0.8 * inch, 0.5 * inch, "UMass Quant | GNN Earnings Propagation | Results report, 16 Nov 2026")
    c.drawRightString(7.7 * inch, 0.5 * inch, f"Page {doc.page}")
    c.restoreState()


s = []
s.append(P("Do Earnings Surprises Spread Through the Tech Supply Chain?", TITLE))
s.append(P("Results report on the original idea: extending Cohen &amp; Frazzini (2008), “Economic Links and "
           "Predictable Returns”, to semiconductors and their customers and suppliers, 2018–2025", SUB))

s.append(callout(
    "<b>Bottom line.</b> With the first 15 chip firms there was a borderline signal: after a firm reported, its "
    "supply-chain partners did about 0.8% better over the next month per 10% move in the reporter's stock "
    "(t = 1.94; beats 96.6% of random graphs). <b>It did not survive expansion and stricter testing.</b> On 39 firms "
    "the effect is zero (beats 53% of random graphs); it is absent for customers and small suppliers; the only "
    "remnant (chip-to-chip links) is borderline and cannot be traded because the whole sector reverses after "
    "announcements. A walk-forward model with link terms predicts no better than one without them."))
s.append(Spacer(1, 8))

s.append(P("1. The idea", H1))
s.append(P("When a company reports earnings, investors react to that company quickly, but may be slow to update the "
           "prices of its economically linked firms. Cohen &amp; Frazzini (2008) showed this for US customer-supplier "
           "pairs in 1980–2004: news about customers predicted suppliers’ returns the following month, most "
           "strongly for small, less-followed suppliers. Our plan was to test whether this holds for the AI-era "
           "semiconductor supply chain, and if so, model the propagation with a graph neural network (GNN)."))
s.append(P("<b>Hypothesis.</b> After firm A reports, the stock of a supply-chain partner B drifts in the direction of "
           "A’s earnings reaction over the next 2–21 trading days, more than unlinked firms do."))

s.append(P("2. Data and method", H1))
s += table([
    ["Item", "Choice"],
    ["Universe", "39 firms: 15 semiconductors (NVDA, AMD, INTC, TSM, AVGO, QCOM, MU, AMAT, LRCX, KLAC, ASML, MRVL, TXN, "
                 "ADI, GFS), 9 data-center/system customers (MSFT, AMZN, GOOGL, META, AAPL, ORCL, CSCO, DELL, SMCI), "
                 "15 smaller suppliers (AMKR, ASX, ENTG, TER, FORM, ONTO, COHU, KLIC, MKSI, UCTT, ICHR, ACLS, CAMT, AEHR, PLAB)"],
    ["Returns", "CRSP daily (dsf_v2) 2016–2025; abnormal return = stock minus SPY"],
    ["Earnings dates", "Compustat quarterly report date (rdq); day 0 = first trading day on or after it; 1,514 announcements"],
    ["Surprise", "The reporter’s own 2-day abnormal return (days 0–1), “EAR”. Year-over-year EPS surprise "
                 "was tested and rejected (rank correlation with the stock reaction 0.05–0.09); no analyst consensus (IBES) access"],
    ["Graph", "FactSet Revere supply chain via WRDS: 319 supplier-customer links (241 active 2018–2025), 115 competitor "
              "pairs; links used only while active (point in time)"],
    ["Outcome", "Partner’s abnormal return on days 2–6 and 2–21 after the announcement"],
    ["Main test", "Event-level: one observation per announcement (linked-firm average minus unlinked average), regressed on "
                  "the reporter’s EAR. Avoids the overstated t-stats from counting each firm pair separately"],
    ["Placebo", "500 random relabelings of the graph; report the share of random graphs the real one beats"],
], [1.25 * inch, 5.65 * inch])

s.append(P("3. Results", H1))
s.append(P("3.1 First pass: 15 chip firms", H2))
s += table([
    ["Test (days 2–21, linked minus unlinked)", "Events", "Slope", "t", "Beats random"],
    ["All links, 2018–2025", "443", "0.078", "1.94", "96.6%"],
    ["2018–2021", "221", "0.102", "1.67", ""],
    ["2022–2025", "222", "0.064", "1.18", ""],
    ["Partner is supplier of reporter", "292", "0.061", "1.28", ""],
    ["Partner is customer of reporter", "263", "0.102", "1.74", ""],
    ["Days 2–6, all links", "443", "−0.003", "−0.14", ""],
], [3.0 * inch, 0.8 * inch, 0.9 * inch, 0.9 * inch, 1.3 * inch],
    "Slope 0.078 = about 0.8% partner outperformance per 10% reporter move. Borderline; one AI-driven cycle; "
    "direction (customer side stronger) is the reverse of Cohen &amp; Frazzini.")

s.append(P("3.2 Expanded to 39 firms", H2))
s += table([
    ["Test (days 2–21, linked minus unlinked)", "Events", "Slope", "t", "Beats random"],
    ["All links, 2018 onward", "1,127", "0.004", "0.22", "53.2%"],
    ["Before 2022", "554", "0.001", "0.04", ""],
    ["2022 onward", "573", "0.007", "0.35", ""],
    ["Partner is supplier of reporter", "782", "−0.014", "−0.48", ""],
    ["Partner is customer of reporter", "935", "0.030", "1.38", ""],
    ["Original 15 firms re-run on the new data", "443", "0.078", "1.94", ""],
], [3.0 * inch, 0.8 * inch, 0.9 * inch, 0.9 * inch, 1.3 * inch],
    "The last row shows the drop comes from the 24 added firms, not from refreshed data.")

s.append(P("3.3 Where it holds and where it does not: by link segment, with a fair control", H2))
s.append(P("Comparing linked firms with <i>all</i> unlinked firms mixes up two things: a supply link, and simply being in "
           "a group (e.g. big tech) that moves with chip news. The fair version compares linked customers with unlinked "
           "customers, linked chips with unlinked chips, and so on, and shuffles the placebo graph within groups."))
s += table([
    ["Segment (days 2–21)", "Events", "Plain slope (t)", "Beats random", "Same-group slope (t)", "Beats random"],
    ["Chip ↔ chip", "443", "0.061 (1.57)", "94.2%", "0.078 (1.94)", "96.8%"],
    ["Chip news → customers", "321", "0.152 (2.64)", "85.2%", "0.088 (1.43)", "87.6%"],
    ["Customer news → chips", "263", "−0.033 (−0.80)", "25.6%", "−0.036 (−0.87)", "18.8%"],
    ["Chip news → small suppliers", "431", "−0.071 (−1.33)", "26.0%", "−0.049 (−0.94)", "14.6%"],
    ["Small supplier news → chips", "384", "−0.002 (−0.07)", "29.8%", "−0.031 (−1.16)", "12.4%"],
    ["All links", "1,127", "0.004 (0.22)", "53.2%", "−0.014 (−0.81)", "21.8%"],
], [1.95 * inch, 0.6 * inch, 1.15 * inch, 0.85 * inch, 1.3 * inch, 0.85 * inch],
    "The chip-news-to-customers t of 2.64 disappears under the fair control: chip news moves all of big tech, linked or not.")

s.append(P("3.4 Can it be predicted or traded?", H2))
s.append(P("Walk-forward by year (2019–2025), trained only on past years, on 54,915 (announcement, firm) pairs with "
           "links taken from quarterly point-in-time graph snapshots. Backtest: after the reporter’s 2-day reaction, "
           "long linked firms if it was positive, short if negative, hold days 2–21, returns vs SPY, 10 bp per side."))
s += table([
    ["Model / strategy (2019–2025)", "Result"],
    ["Model with link terms: out-of-sample R²", "1.17%"],
    ["Same model without any link terms", "1.23% (links add nothing)"],
    ["Follow the reaction, linked firms", "Sharpe −0.90, −0.38% per trade"],
    ["Follow the reaction, unlinked firms (control)", "Sharpe −0.94, −0.45% per trade"],
    ["Follow the reaction, chip-chip links only", "Sharpe −0.76, −0.53% per trade"],
    ["“Model” strategy", "Sharpe 0.74, but it went long 100% of the time: identical to simply always holding "
                                    "linked firms (these stocks beat SPY in 2019–2025). Not a signal."],
], [3.0 * inch, 3.9 * inch])

s.append(P("3.5 A better surprise measure did not rescue it", H2))
s.append(P("Surprise was redefined as the 2-day move divided by the move the options market priced in beforehand "
           "(OptionMetrics, term-structure method; median priced move 6.6% for chips and big tech, 8.8% for small "
           "suppliers). Same 966 announcements for both measures:"))
s += table([
    ["Test", "Old surprise (raw move)", "Options-scaled surprise"],
    ["All links, beats random graphs", "66.6%", "59.4%"],
    ["Chip ↔ chip, beats random graphs", "97.6%", "90.8%"],
    ["Model R² with / without links", "1.01% / 1.09%", "1.11% / 1.17%"],
    ["Backtest, only moves bigger than options expected", "", "Linked Sharpe −0.30; unlinked −0.99"],
], [3.0 * inch, 1.95 * inch, 1.95 * inch], "A real effect should get stronger with a cleaner surprise measure. It got weaker.")


s.append(P("4. All tests at a glance", H1))
s.append(P("Share of random graphs each real-graph result beats. Green bars clear the conventional 95% bar."))
s.append(placebo_chart())
s.append(P("Only two results reach about 95%, both on chip-to-chip links, and neither is robust: the first is the "
           "original 15-firm sample, and the second weakens to 90.8% with the better surprise measure.", CAP))

s.append(P("5. Where the idea failed", H1))
s += bullets([
    "<b>It did not generalize beyond chip-to-chip links.</b> The theory predicts the strongest effect for small, "
    "less-followed suppliers. Those links show nothing in either direction (beats 12–30% of random graphs).",
    "<b>The apparent customer effect was co-movement, not links.</b> Chip earnings move all of big tech. Once linked "
    "customers are compared with unlinked customers, the effect drops to noise.",
    "<b>The remaining chip-to-chip effect is relative, not tradeable.</b> Linked chip firms do slightly better than "
    "unlinked chip firms, but after an announcement the whole sector gives back part of its move, so following "
    "the news loses money for linked and unlinked firms alike.",
    "<b>It fails out of sample.</b> Walk-forward models gain nothing from link terms; a cleaner surprise measure "
    "weakens it; the sector reversal itself did not replicate on the 24 added firms (t = −0.79 vs −3.26 on the original 15).",
    "<b>Likely reasons.</b> (1) These are among the most-watched stocks in the world, and supplier relationships like "
    "TSMC→NVIDIA are public knowledge, so the limited-attention mechanism behind the 2008 result is weak here. "
    "(2) Published anomalies tend to shrink after publication. (3) 2018–2025 is essentially one AI-driven cycle, "
    "so 15 chip stocks moving together can mimic a network effect.",
])

s.append(P("6. Follow-up ideas tested (also null)", H1))
s.append(P("Each was specified in writing before running, with the same controls."))
s += table([
    ["Hypothesis", "Result"],
    ["H1: early reporters’ news predicts later partners’ own earnings reaction (Thomas &amp; Zhang 2008)",
     "Slope −0.05 (t −0.72); beats 19.8% of random graphs; trading Sharpe 0.05"],
    ["H2: monthly network momentum (original Cohen &amp; Frazzini form)", "t 0.72; beats 75.0%; long-short Sharpe −0.29"],
    ["H3: volatility spillover (partners’ big moves predict bigger-than-priced moves)", "t −0.25; beats 34.0%"],
    ["Graph for volatility forecasting (correlation, supply, random)", "Market-wide volatility helps (R² 21% → 28.7%, "
     "t −3.69); no graph adds anything beyond it"],
], [3.9 * inch, 3.0 * inch])

s.append(P("7. Caveats", H1))
s += bullets([
    "About 20 tests were run in total, so one or two |t| near 2 are expected by chance alone.",
    "No analyst consensus data (IBES), so surprise is measured from the stock’s own reaction.",
    "Compustat report dates have no time of day; a 2-day window (days 0–1) handles after-close reports.",
    "Revere link start dates are when FactSet recorded the link; links starting 2003-04-03 are the database start. "
    "NVIDIA link dates have not yet been spot-checked against its 10-Ks.",
    "Sample is 2018–2025, mostly one semiconductor cycle; options data ends 2025-08-29.",
])

s.append(P("8. Reproducing these results", H1))
s.append(P("Everything runs from the project folder: <font face='Courier'>python run.py pull</font> (WRDS, one Duo "
           "push), <font face='Courier'>python run.py build</font>, <font face='Courier'>python run.py test</font>. The "
           "universe and settings live in <font face='Courier'>config.py</font>. Outputs are in "
           "<font face='Courier'>data/</font> (WRDS-licensed; not for public repositories)."))

doc = SimpleDocTemplate(str(OUT), pagesize=letter, leftMargin=0.8 * inch, rightMargin=0.8 * inch,
                        topMargin=0.75 * inch, bottomMargin=0.8 * inch,
                        title="Earnings Propagation Results", author="UMass Quant")
doc.build(s, onFirstPage=footer, onLaterPages=footer)
print("wrote", OUT)
