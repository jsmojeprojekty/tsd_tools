"""Team presentation: A2 main carriageways, release 2026 against P2026b.

Needs python-pptx. Run statystyki.py, then "wykresy.py --slajdy", then this script.
"""
import copy
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd
from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_THEME_COLOR as TC
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

OUT = Path(r"C:\projects\narzedzia_tsd_fwd\dane_siec\A2_korekta\prezentacja_2026_P2026b")
PNG = OUT / "slajdy_png"
DECK = OUT / "A2_wydanie2026_vs_P2026b.pptx"
MARK = "PORÓWNANIE WEWNĘTRZNE — NIE DO WYDANIA"
# accent1 = P2026b, accent2 = release 2026: the same colours as in the charts
THEME = {"dk1": "191919", "lt1": "FFFFFF", "dk2": "14213D", "lt2": "F2F4F7", "accent1": "2A78D6", "accent2": "EB6834",
         "accent3": "666666", "accent4": "9A9A9A", "accent5": "C9C9C9", "accent6": "E6E6E6", "hlink": "2A78D6", "folHlink": "666666"}
LANES = [("jezdnia prawa", "pas prawy", "JP prawy"), ("jezdnia prawa", "pas lewy", "JP lewy"), ("jezdnia prawa", "pas 3", "JP pas 3"),
         ("jezdnia lewa", "pas prawy", "JL prawy"), ("jezdnia lewa", "pas lewy", "JL lewy"), ("jezdnia lewa", "pas 3", "JL pas 3")]


def numbers():
    desc = pd.read_csv(OUT / "statystyki_opisowe.csv", encoding="utf-8-sig")
    wb = openpyxl.load_workbook(OUT / "statystyki_opisowe.xlsx", read_only=True)
    frames = {}
    for name in ("Porównanie parami", "Pokrycie danymi"):
        rows = list(wb[name].values)
        frames[name] = pd.DataFrame(rows[1:], columns=rows[0])
    steps = pd.read_csv(OUT / "granice_przejazdow.csv", encoding="utf-8-sig")
    return desc, frames["Porównanie parami"], frames["Pokrycie danymi"], steps


def pick(desc, quantity, jezdnia, pas, version, column):
    r = desc[(desc["wielkość"] == quantity) & (desc.jezdnia == jezdnia) & (desc.pas == pas) & (desc.wersja == version)]
    assert len(r) == 1, (quantity, jezdnia, pas, version)
    return float(r[column].iloc[0])


def paired(table, quantity, jezdnia, column):
    r = table[(table["wielkość"] == quantity) & (table.jezdnia == jezdnia) & (table.pas == "wszystkie pasy")]
    assert len(r) == 1
    return float(r[column].iloc[0])


# ---------------------------------------------------------------- theme and layouts
def set_theme(prs):
    part = prs.slide_master.part.part_related_by(RT.THEME)
    root = etree.fromstring(part.blob)
    scheme = root.find(f".//{qn('a:clrScheme')}")
    scheme.set("name", "A2")
    for name, value in THEME.items():
        node = scheme.find(qn(f"a:{name}"))
        for child in list(node):
            node.remove(child)
        etree.SubElement(node, qn("a:srgbClr"), val=value)
    for font in ("a:majorFont", "a:minorFont"):
        root.find(f".//{qn(font)}/{qn('a:latin')}").set("typeface", "Calibri")
    part._blob = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def place(shape, x, y, w, h):
    shape.left, shape.top, shape.width, shape.height = Inches(x), Inches(y), Inches(w), Inches(h)


def style_placeholder(shape, size, colour, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.MIDDLE, bold=True):
    tf = shape.text_frame
    tf.vertical_anchor, tf.word_wrap = anchor, True
    body = shape._element.txBody
    lst = body.find(qn("a:lstStyle"))
    for child in list(lst):
        lst.remove(child)
    lvl = etree.SubElement(lst, qn("a:lvl1pPr"), algn={PP_ALIGN.LEFT: "l", PP_ALIGN.CENTER: "ctr"}[align], indent="0", marL="0")
    etree.SubElement(lvl, qn("a:buNone"))
    rpr = etree.SubElement(lvl, qn("a:defRPr"), sz=str(int(size * 100)), b="1" if bold else "0")
    fill = etree.SubElement(rpr, qn("a:solidFill"))
    etree.SubElement(fill, qn("a:schemeClr"), val=colour)


def layout_footer(prs, layout):
    """Internal-use mark and slide number on the layout (built on a scratch slide, then moved)."""
    scratch = prs.slides.add_slide(prs.slide_layouts[6])
    mark = text_box(scratch, 0.5, 7.08, 8.0, 0.3, [MARK], size=10, colour=TC.ACCENT_3)
    number = text_box(scratch, 11.83, 7.08, 1.0, 0.3, ["#"], size=10, colour=TC.ACCENT_3, align=PP_ALIGN.RIGHT)
    para = number.text_frame.paragraphs[0]._p
    run = para.find(qn("a:r"))
    field = etree.Element(qn("a:fld"), id="{B6F15528-21DE-4FAA-801E-634DDDAF4B2B}", type="slidenum")
    field.append(copy.deepcopy(run.find(qn("a:rPr"))))
    etree.SubElement(field, qn("a:t")).text = "#"
    run.addprevious(field)
    para.remove(run)
    for i, shape in enumerate((mark, number)):
        element = copy.deepcopy(shape._element)
        element.find(f".//{qn('p:cNvPr')}").set("id", str(90 + i))
        layout.shapes._spTree.append(element)
    ids = prs.slides._sldIdLst
    last = list(ids)[-1]
    prs.part.drop_rel(last.get(qn("r:id")))
    ids.remove(last)


def setup():
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    set_theme(prs)
    title_layout, content = prs.slide_layouts[0], prs.slide_layouts[5]
    for master_shape in prs.slide_master.placeholders:
        kind = master_shape.placeholder_format.type
        name = str(kind)
        if "TITLE" in name:
            place(master_shape, 0.5, 0.25, 12.33, 0.95)
        elif "BODY" in name:
            place(master_shape, 0.5, 1.45, 12.33, 5.45)
    for shape in content.placeholders:
        if shape.placeholder_format.idx == 0:
            place(shape, 0.5, 0.25, 12.33, 0.95)
            style_placeholder(shape, 28, "tx2")
        else:
            shape._element.getparent().remove(shape._element)
    for shape in list(title_layout.placeholders):
        idx = shape.placeholder_format.idx
        if idx == 0:
            place(shape, 0.9, 1.9, 11.5, 1.9)
            style_placeholder(shape, 40, "bg1", anchor=MSO_ANCHOR.BOTTOM)
        elif idx == 1:
            place(shape, 0.9, 4.1, 11.5, 1.5)
            style_placeholder(shape, 20, "bg2", anchor=MSO_ANCHOR.TOP, bold=False)
        else:
            shape._element.getparent().remove(shape._element)
    title_layout.background.fill.solid()
    title_layout.background.fill.fore_color.theme_color = TC.TEXT_2
    layout_footer(prs, content)
    return prs, title_layout, content


# ---------------------------------------------------------------- shapes
def text_box(slide, x, y, w, h, paragraphs, size=15, colour=TC.TEXT_1, align=PP_ALIGN.LEFT, space=10):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, item in enumerate(paragraphs):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment, para.space_after = align, Pt(space)
        head, body = item if isinstance(item, tuple) else (None, item)
        for text, bold in ((head, True), (body, False)):
            if text:
                run = para.add_run()
                run.text = text + (" " if bold and body else "")
                run.font.size, run.font.bold = Pt(size), bold
                run.font.color.theme_color = colour
    return box


def new_slide(prs, layout, title, notes):
    slide = prs.slides.add_slide(layout)
    slide.shapes.title.text = title
    slide.notes_slide.notes_text_frame.text = notes
    return slide


def picture(slide, name, x, y, w, alt):
    pic = slide.shapes.add_picture(str(PNG / name), Inches(x), Inches(y), width=Inches(w))
    pic._element.nvPicPr.cNvPr.set("descr", alt)
    return pic


def chart_slide(prs, layout, title, png, notes, side=None):
    slide = new_slide(prs, layout, title, notes)
    if side:
        picture(slide, png, 0.35, 1.25, 8.9, title)          # 9.1 x 5.95 in figure -> 5.82 in high
        text_box(slide, 9.55, 1.6, 3.3, 5.2, side, size=15, space=16)
    else:
        picture(slide, png, 0.52, 1.3, 12.3, title)
    return slide


def table(slide, x, y, widths, rows, size=14, row_h=0.42, head_rows=1):
    shape = slide.shapes.add_table(len(rows), len(widths), Inches(x), Inches(y), Inches(sum(widths)), Inches(row_h * len(rows)))
    grid = shape.table
    grid.first_row, grid.horz_banding = True, False
    for i, width in enumerate(widths):
        grid.columns[i].width = Inches(width)
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            cell = grid.cell(r, c)
            cell.margin_left = cell.margin_right = Inches(0.08)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            cell.fill.fore_color.theme_color = TC.TEXT_2 if r < head_rows else (TC.BACKGROUND_2 if r % 2 == 0 else TC.BACKGROUND_1)
            para = cell.text_frame.paragraphs[0]
            para.alignment = PP_ALIGN.LEFT if c == 0 else PP_ALIGN.CENTER
            run = para.add_run()
            run.text = value
            run.font.size, run.font.bold = Pt(size), r < head_rows
            run.font.color.theme_color = TC.BACKGROUND_1 if r < head_rows else TC.TEXT_1
    return grid


def card(slide, x, y, w, h, heading, big, detail):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.adjustments[0] = 0.04
    shape.fill.solid()
    shape.fill.fore_color.theme_color = TC.BACKGROUND_2
    shape.line.fill.background()
    shape.shadow.inherit = False
    text_box(slide, x + 0.3, y + 0.3, w - 0.6, 0.8, [(heading, "")], size=18, colour=TC.TEXT_2)
    top = y + 1.25
    for label, value in big:
        text_box(slide, x + 0.3, top, w - 0.6, 0.3, [label], size=14, colour=TC.ACCENT_3, space=0)
        text_box(slide, x + 0.3, top + 0.32, w - 0.6, 0.65, [(value, "")], size=36, colour=TC.TEXT_2, space=0)
        top += 1.15
    text_box(slide, x + 0.3, y + h - 1.15, w - 0.6, 1.0, [detail], size=14, space=0)


# ---------------------------------------------------------------- deck
def build():
    desc, pairs, cover, steps = numbers()
    R, L, ALL, W, N = "jezdnia prawa", "jezdnia lewa", "wszystkie pasy", "wydanie 2026", "P2026b"
    med = lambda q, j, p, v: pick(desc, q, j, p, v, "mediana")                     # noqa: E731
    pct = lambda q, j: 100 * (med(q, j, ALL, N) / med(q, j, ALL, W) - 1)           # noqa: E731
    weak = lambda q, j: paired(pairs, q, j, "10% najsłabszych km wydania obecnych w 10% P2026b [%]")   # noqa: E731
    old_step, new_step = steps["skok wydanie [%]"].abs(), steps["skok P2026b [%]"].abs()
    smaller, total = int((new_step < old_step).sum()), len(steps)
    lane_pct = {q: [100 * (med(q, j, p, N) / med(q, j, p, W) - 1) for j, p, _ in LANES] for q in ("D0", "SCI300")}
    fmt = lambda v: f"{v:.0f}".replace("-", "−")                                   # noqa: E731

    prs, title_layout, layout = setup()

    s = prs.slides.add_slide(title_layout)
    s.shapes.title.text = "A2: wydanie 2026 a przeliczenie P2026b"
    s.placeholders[1].text = f"Ugięcia TSD na jezdniach głównych, bez węzłów PZ i PW\nIBDiM, Zakład Diagnostyki Nawierzchni, 16.12.2026\n{MARK}"

    s = new_slide(prs, layout, "Trzy wyniki, które warto omówić",
                  "Liczby dla jezdni liczone łącznie dla wszystkich pasów. Najsłabsze 10% to kilometry o największej medianie D0. "
                  "Skok: mediana D0 w 2 km przed i 2 km za miejscem, gdzie zaczyna się inny przejazd.")
    card(s, 0.5, 1.5, 3.9, 5.2, "Inny poziom", [("D0, mediana: JP / JL", f"{fmt(pct('D0', R))}% / {fmt(pct('D0', L))}%"),
                                                ("SCI300, mediana: JP / JL", f"+{fmt(pct('SCI300', R))}% / +{fmt(pct('SCI300', L))}%")],
         "To nie jest samo przeskalowanie: D0 spada, a SCI300 rośnie.")
    card(s, 4.72, 1.5, 3.9, 5.2, "Inne słabe miejsca D0", [("wspólne słabe km, jezdnia prawa", f"{fmt(weak('D0', R))}%"),
                                                           ("jezdnia lewa", f"{fmt(weak('D0', L))}%")],
         f"Słabe km: 10% o największym D0 w wydaniu. Dla SCI300 wspólnych jest więcej: {fmt(weak('SCI300', R))}% i {fmt(weak('SCI300', L))}%.")
    card(s, 8.94, 1.5, 3.9, 5.2, "Mniejsze skoki", [("mediana skoku D0, wydanie 2026", f"{old_step.median():.0f}%"),
                                                    ("P2026b", f"{new_step.median():.0f}%")],
         f"Na zmianach przejazdów skok jest mniejszy w {smaller} z {total} miejsc.")

    s = new_slide(prs, layout, "Porównujemy te same odcinki 10 m z dwóch wersji obliczeń",
                  "P, R, W to jakość okna 10 m w P2026b. P: co najmniej 3 ważne wyniki D0; R: 1–2; W: brak w oknie, "
                  "co najmniej 2 w promieniu 10 m od środka.")
    text_box(s, 0.5, 1.5, 5.3, 5.3, [
        ("Wydanie 2026:", "wydane zestawienie pasów (zestawienie_pasy_A2_2026)."),
        ("P2026b:", "eksport B_1510off, korekta temperaturowa β 1,4154 %/°C do 20 °C, mnożnik TSD→FWD 1,5895."),
        ("Luki w oknach 10 m", "uzupełniane w dwóch stopniach (R i W)."),
        ("Próg d0 500 µm:", "wyższe wskazania traktowane jako błąd pomiaru."),
        ("Zakres:", f"A2 km {cover['km od'].min():.0f}–{cover['km do'].max():.0f}, obie jezdnie, pasy prawy, lewy i 3; wartości w skali FWD."),
    ], size=16, space=16)
    rows = [["Pas", "P [%]", "R [%]", "W [%]", "brak [%]"]]
    for j, p, label in LANES:
        c = cover[(cover.jezdnia == j) & (cover.pas == p)].iloc[0]
        rows.append([label, f"{c['P [%]']:.0f}", f"{c['R [%]']:.0f}", f"{c['W [%]']:.1f}".replace(".", ","),
                     f"{c['puste [%]']:.1f}".replace(".", ",")])
    text_box(s, 6.4, 1.5, 6.4, 0.3, [("Jakość okien 10 m w P2026b", "")], size=16, colour=TC.TEXT_2)
    table(s, 6.4, 1.95, [2.4, 1.0, 1.0, 1.0, 1.0], rows)

    chart_slide(prs, layout, f"D0 spada o {-max(lane_pct['D0']):.0f}–{-min(lane_pct['D0']):.0f}%, a SCI300 rośnie o "
                             f"{min(lane_pct['SCI300']):.0f}–{max(lane_pct['SCI300']):.0f}% na każdym pasie", "0_przeglad_mediany.png",
                "Mediany odcinków 10 m. JP: jezdnia prawa, JL: jezdnia lewa. Mnożnik i korekta temperaturowa są zweryfikowane tylko dla D0.")

    s = new_slide(prs, layout, "Statystyka opisowa: różnica występuje na każdym pasie",
                  "P85: wartość, poniżej której leży 85% odcinków 10 m. Pełna statystyka (średnia, odchylenie, percentyle, "
                  "D300, BB_max) jest w pliku statystyki_opisowe.xlsx.")
    rows = [["Pas", "n (10 m)", "D0 mediana\nwydanie", "D0 mediana\nP2026b", "D0 P85\nwydanie", "D0 P85\nP2026b", "SCI300 med.\nwydanie",
             "SCI300 med.\nP2026b"]]
    for j, p, label in LANES:
        rows.append([label, f"{pick(desc, 'D0', j, p, W, 'n'):,.0f}".replace(",", " ")] +
                    [f"{pick(desc, q, j, p, v, col):.0f}" for q, col in (("D0", "mediana"), ("D0", "P85"), ("SCI300", "mediana")) for v in (W, N)])
    table(s, 0.5, 1.6, [2.13, 1.3] + [1.48] * 6, rows, size=16, row_h=0.62)
    text_box(s, 0.5, 6.35, 12.3, 0.4, ["Wartości w µm, skala FWD. Liczone na odcinkach, na których obie wersje mają wynik."], size=14,
             colour=TC.ACCENT_3)

    chart_slide(prs, layout, "D0, jezdnia prawa: P2026b jest niżej i równiej wzdłuż drogi", "1_profil_D0_JP.png",
                "Linia: mediana 1 km, pasmo: P25–P75. Pionowe kropkowane linie pokazują zmianę przejazdu.",
                [("Km 158–172:", "podwyższone ugięcia widać w obu wersjach."),
                 ("Km 176, pas prawy:", "zmiana przejazdu; wydanie +70%, P2026b +15%."),
                 ("Od km 209, pas prawy:", "obie wersje rosną o około 1/4."),
                 ("Km 227, pas lewy:", "zmiana przejazdu; wydanie +41%, P2026b +10%.")])
    chart_slide(prs, layout, "D0, jezdnia lewa: odcinek km 158–172 widać w obu wersjach", "1_profil_D0_JL.png",
                "Linia: mediana 1 km, pasmo: P25–P75. Pionowe kropkowane linie pokazują zmianę przejazdu.",
                [("Km 158–172:", "wyraźnie wyższe ugięcia, najmocniej na pasie lewym."),
                 ("Km 172–181, pas prawy:", "osobny przejazd; wydanie pokazuje tu wyższy poziom niż dalej, P2026b prawie nie."),
                 ("Od km 209:", "wzrost w obu wersjach, w wydaniu większy w µm.")])
    chart_slide(prs, layout, "SCI300, jezdnia prawa: głęboki zapad na km 176–209 jest tylko w wydaniu", "1_profil_SCI300_JP.png",
                "SCI300 = D0 − D300. Dla SCI300 mnożnik i korekta temperaturowa nie są zweryfikowane.",
                [("Km 176–209, pas prawy:", "w wydaniu mediany spadają nawet do kilku µm; w P2026b zostają około 25 µm."),
                 ("Km 158–172:", "wzrost w obu wersjach, najmocniej na pasie lewym."),
                 ("Uwaga:", "SCI300 nie jest zweryfikowane.")])
    chart_slide(prs, layout, "SCI300, jezdnia lewa: kształt podobny, P2026b wyżej o około 8–9 µm", "1_profil_SCI300_JL.png",
                "SCI300 = D0 − D300. Różnica 8–9 µm to różnica median dla pasów.",
                [("Km 158–172:", "wzrost w obu wersjach na pasie lewym."),
                 ("Km 172–181, pas prawy:", "w wydaniu zapad poniżej 10 µm, w P2026b płytszy."),
                 ("Uwaga:", "SCI300 nie jest zweryfikowane.")])

    chart_slide(prs, layout, "Jezdnia prawa: rozkład D0 jest niższy i węższy", "2_rozklad_D0_JP.png",
                "Węższy w µm. Względnie (odchylenie / średnia) rozrzut w P2026b jest większy niż w wydaniu.")
    chart_slide(prs, layout, "Jezdnia lewa: rozkład D0 jest niższy i węższy", "2_rozklad_D0_JL.png",
                "Węższy w µm. Względnie (odchylenie / średnia) rozrzut w P2026b jest większy niż w wydaniu.")
    for code, name in (("JP", "prawa"), ("JL", "lewa")):
        chart_slide(prs, layout, f"Jezdnia {name}: w D0 większość najsłabszych km to inne miejsca", f"3_najslabsze_km_{code}.png",
                    "Punkt to 1 km. Czarne punkty są w 10% najsłabszych w obu wersjach. Tu próg 10% liczony osobno dla pasa, "
                    "na slajdzie z wynikami łącznie dla jezdni.")
    chart_slide(prs, layout, "Na zmianach przejazdów P2026b skacze zwykle mniej", "5_skoki_na_granicach_przejazdow.png",
                "To argument pośredni: skok zawiera też rzeczywiste zmiany nawierzchni, takie same dla obu wersji.",
                [("Mediana skoku:", f"{old_step.median():.0f}% w wydaniu, {new_step.median():.0f}% w P2026b."),
                 ("Mniejszy w P2026b:", f"{smaller} z {total} miejsc."),
                 ("Ostrożnie:", "różnica dwóch 2-km median obejmuje też prawdziwe zmiany konstrukcji.")])

    s = new_slide(prs, layout, "Co z tego wynika, a czego jeszcze nie wiemy", "Slajd do dyskusji.")
    columns = [("Można powiedzieć", ["P2026b daje inny poziom ugięć niż wydanie 2026 na wszystkich pasach.",
                                     "Ranking słabych miejsc według D0 jest w obu wersjach inny.",
                                     "Na zmianach przejazdów P2026b jest zwykle bardziej ciągłe."]),
               ("Nie można powiedzieć", ["Która wersja jest bliżej rzeczywistości: to rozstrzygnie porównanie z FWD.",
                                         "Nic pewnego o D300, SCI300 i BB_max: mnożnik i korekta są sprawdzone tylko dla D0."]),
               ("Propozycja do dyskusji", ["FWD na kilometrach, które tylko jedna wersja wskazuje jako słabe.",
                                           "Decyzja, co dalej z wydaniem 2026."])]
    for i, (head, items) in enumerate(columns):
        x = 0.5 + i * 4.22
        shape = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(1.5), Inches(3.9), Inches(5.2))
        shape.adjustments[0] = 0.04
        shape.fill.solid()
        shape.fill.fore_color.theme_color = TC.BACKGROUND_2
        shape.line.fill.background()
        shape.shadow.inherit = False
        text_box(s, x + 0.3, 1.8, 3.3, 0.4, [(head, "")], size=20, colour=TC.TEXT_2)
        text_box(s, x + 0.3, 2.55, 3.3, 3.9, items, size=16, space=18)

    for code, name in (("JP", "prawa"), ("JL", "lewa")):
        chart_slide(prs, layout, f"Załącznik: pasy, jezdnia {name}", f"4_pasy_D0_D300_SCI300_{code}.png",
                    "Kreska: mediana, prostokąt P25–P75, wąsy P5–P95. D300 i SCI300 niezweryfikowane.")
    prs.save(DECK)
    print("zapisano", DECK, "| slajdow:", len(prs.slides))


if __name__ == "__main__":
    np.seterr(all="ignore")
    build()
