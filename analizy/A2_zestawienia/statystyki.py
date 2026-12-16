"""A2 main carriageways: release 2026 against P2026b - descriptive statistics and data for the charts (junctions left out).

Rows of the two workbooks are the same rows; every comparison uses the rows where both versions have a value of that quantity.
Output: statystyki_opisowe.xlsx and CSV files for wykresy.py, in a new directory.
"""
import warnings
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill

import zestawienia as Z

warnings.filterwarnings("ignore")
A2 = Path(r"C:\projects\narzedzia_tsd_fwd\dane_siec\A2_korekta")
OLD = A2 / "porownanie 2025_2026" / "zestawienie_pasy_A2_2026.xlsx"
NEW = A2 / "zestawienia_P2026b_fill_d0500_wewn" / "zestawienie_pasy_A2_2026_P2026b.xlsx"
OUT = A2 / "prezentacja_2026_P2026b"
LANES = {"jppp": ("jezdnia prawa", "pas prawy"), "jppl": ("jezdnia prawa", "pas lewy"), "jp_3pas": ("jezdnia prawa", "pas 3"),
         "jlpp": ("jezdnia lewa", "pas prawy"), "jlpl": ("jezdnia lewa", "pas lewy"), "jl_3pas": ("jezdnia lewa", "pas 3")}
QUANT = {"D0": "D0 [µm]FWD", "D300": "D300 [µm]FWD", "SCI300": "SCI300_FWD", "BB_max": "BB_max"}
CH = "Chainage [m]"


def load() -> pd.DataFrame:
    a, b = pd.read_excel(OLD, sheet_name=None), pd.read_excel(NEW, sheet_name=None)
    out = []
    for s, (jezdnia, pas) in LANES.items():
        x, y = a[s], b[s]
        assert len(x) == len(y) and np.allclose(x[CH].fillna(-1), y[CH].fillna(-1)), s
        d = pd.DataFrame({"arkusz": s, "jezdnia": jezdnia, "pas": pas, "km": pd.to_numeric(x[CH], errors="coerce"),
                          "wypelnienie": y["Wypełnienie"].fillna("")})
        for name, col in QUANT.items():
            d[f"{name}_wyd"] = pd.to_numeric(x[col], errors="coerce")
            d[f"{name}_new"] = pd.to_numeric(y[col], errors="coerce")
        out.append(d[d.km.notna()])
    return pd.concat(out, ignore_index=True)


def describe(v: pd.Series) -> dict:
    q = v.quantile([.05, .15, .25, .5, .75, .85, .95])
    return {"n": int(len(v)), "średnia": v.mean(), "odch. std": v.std(), "wsp. zmienności [%]": 100 * v.std() / v.mean() if v.mean() else np.nan,
            "min": v.min(), "P5": q[.05], "P15": q[.15], "P25": q[.25], "mediana": q[.5], "P75": q[.75], "P85": q[.85],
            "P95": q[.95], "max": v.max()}


def groups(d):
    for s, (jezdnia, pas) in LANES.items():
        yield jezdnia, pas, d[d.arkusz == s]
    for jezdnia in ("jezdnia prawa", "jezdnia lewa"):
        yield jezdnia, "wszystkie pasy", d[d.jezdnia == jezdnia]


def trip_boundaries() -> pd.DataFrame:
    """D0 FWD median over 2 km before and after each change of trip along a lane, in both versions."""
    trip = {}
    for path in sorted(Z.NEW.glob("*.xlsx")):
        for r in pd.read_excel(path)[["DateTime", Z.LAT, Z.LON]].itertuples(index=False):
            if pd.notna(r[1]) and (k := Z.key(r[0], r[1], r[2])):
                trip[k] = path.name.split(".")[0]
    a, b = pd.read_excel(OLD, sheet_name=None), pd.read_excel(NEW, sheet_name=None)
    out = []
    for s, (jezdnia, pas) in LANES.items():
        x, y = a[s], b[s]
        m = x[CH].notna() & x[Z.LAT].notna() & x["DateTime"].notna()
        d = pd.DataFrame({"km": x.loc[m, CH].astype(float),
                          "t": [trip[Z.key(r[0], r[1], r[2])] for r in x.loc[m, ["DateTime", Z.LAT, Z.LON]].itertuples(index=False)],
                          "w": pd.to_numeric(x.loc[m, QUANT["D0"]], errors="coerce"),
                          "n": pd.to_numeric(y.loc[m, QUANT["D0"]], errors="coerce")}).sort_values("km")
        runs = d.groupby((d.t != d.t.shift()).cumsum()).agg(t=("t", "first"), od=("km", "min"), rows=("km", "size"))
        runs = runs[runs.rows >= 50].reset_index(drop=True)          # ignore stray rows
        for i in range(1, len(runs)):
            c = runs.od[i]
            before, after = d[(d.km >= c - 2) & (d.km < c)], d[(d.km >= c) & (d.km < c + 2)]
            out.append({"jezdnia": jezdnia, "pas": pas, "arkusz": s, "km": c, "przejazd przed": runs.t[i - 1], "przejazd za": runs.t[i],
                        "D0 wydanie przed": before.w.median(), "D0 wydanie za": after.w.median(),
                        "skok wydanie [%]": 100 * (after.w.median() / before.w.median() - 1),
                        "D0 P2026b przed": before.n.median(), "D0 P2026b za": after.n.median(),
                        "skok P2026b [%]": 100 * (after.n.median() / before.n.median() - 1)})
    return pd.DataFrame(out)


def main():
    OUT.mkdir(exist_ok=True)
    d = load()
    d.to_csv(OUT / "dane_10m.csv", index=False, encoding="utf-8-sig")

    desc, paired, km_rows = [], [], []
    for name in QUANT:
        for jezdnia, pas, g in groups(d):
            c = g[g[f"{name}_wyd"].notna() & g[f"{name}_new"].notna()]
            for label, col in (("wydanie 2026", f"{name}_wyd"), ("P2026b", f"{name}_new")):
                desc.append({"wielkość": name, "jezdnia": jezdnia, "pas": pas, "wersja": label, **describe(c[col])})
            m = c[c[f"{name}_wyd"] > 0]
            r = m[f"{name}_new"] / m[f"{name}_wyd"]
            row = {"wielkość": name, "jezdnia": jezdnia, "pas": pas, "n par 10 m": len(m), "iloraz mediana": r.median(), "iloraz P5": r.quantile(.05),
                   "iloraz P25": r.quantile(.25), "iloraz P75": r.quantile(.75), "iloraz P95": r.quantile(.95),
                   "różnica median [µm]": c[f"{name}_new"].median() - c[f"{name}_wyd"].median(),
                   "korelacja Spearmana 10 m": c[f"{name}_wyd"].rank().corr(c[f"{name}_new"].rank())}
            # 1 km segments per lane (pooled rows mix lanes, so the segment key keeps the lane)
            k = c.assign(seg=np.floor(c.km)).groupby(["arkusz", "seg"])
            seg = pd.DataFrame({"n": k.size(), "wyd": k[f"{name}_wyd"].median(), "new": k[f"{name}_new"].median()})
            seg = seg[seg.n >= 50]                                     # at least half of the kilometre
            top_w, top_n = seg.wyd >= seg.wyd.quantile(.9), seg.new >= seg.new.quantile(.9)
            row.update({"odcinki 1 km": len(seg), "korelacja Spearmana 1 km": seg.wyd.rank().corr(seg.new.rank()),
                        "10% najsłabszych km wydania obecnych w 10% P2026b [%]": 100 * (top_w & top_n).sum() / max(top_w.sum(), 1)})
            paired.append(row)
            if pas != "wszystkie pasy":
                km_rows.append(seg.reset_index().assign(wielkosc=name, jezdnia=jezdnia, pas=pas))
    cover = []
    for jezdnia, pas, g in groups(d):
        lv = g.wypelnienie
        cover.append({"jezdnia": jezdnia, "pas": pas, "odcinki 10 m": len(g), "km od": g.km.min(), "km do": g.km.max(),
                      "z D0 w wydaniu [%]": 100 * g.D0_wyd.notna().mean(), "z D0 w P2026b [%]": 100 * g.D0_new.notna().mean(),
                      "P [%]": 100 * (lv == "P").mean(), "R [%]": 100 * (lv == "R").mean(), "W [%]": 100 * (lv == "W").mean(),
                      "puste [%]": 100 * (lv == "").mean()})
    desc, paired, cover = pd.DataFrame(desc), pd.DataFrame(paired), pd.DataFrame(cover)
    pd.concat(km_rows).to_csv(OUT / "odcinki_1km.csv", index=False, encoding="utf-8-sig")
    desc.to_csv(OUT / "statystyki_opisowe.csv", index=False, encoding="utf-8-sig")

    steps = trip_boundaries()
    steps.to_csv(OUT / "granice_przejazdow.csv", index=False, encoding="utf-8-sig")
    print("granice przejazdow:", len(steps), "| mediana |skoku| [%]: wydanie", round(steps["skok wydanie [%]"].abs().median(), 1),
          "P2026b", round(steps["skok P2026b [%]"].abs().median(), 1))
    notes = [["PORÓWNANIE WEWNĘTRZNE — NIE DO WYDANIA"],
             ["A2, jezdnie główne (bez węzłów PZ i PW): wydanie 2026 i P2026b (wypełnianie okien, próg d0 500 µm). Wartości w skali FWD, wiersze co 10 m."],
             ["Statystyki liczone na wierszach, w których obie wersje mają wartość. Iloraz = P2026b / wydanie 2026."],
             ["D300, SCI300 i BB_max: mnożnik i korekta temperaturowa zweryfikowane tylko dla D0."],
             ["jp = jezdnia prawa, jl = jezdnia lewa; pp = pas prawy, pl = pas lewy. Odcinki 1 km: co najmniej 50 wierszy."]]
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Opis"
    for line in notes:
        ws.append(line)
    ws.column_dimensions["A"].width = 140
    for title, frame in (("Statystyka opisowa", desc), ("Porównanie parami", paired), ("Pokrycie danymi", cover), ("Granice przejazdów", steps)):
        ws = wb.create_sheet(title)
        ws.append(list(frame.columns))
        for rec in frame.itertuples(index=False):
            ws.append([None if isinstance(v, float) and not np.isfinite(v) else (float(v) if isinstance(v, np.floating) else v) for v in rec])
        for cell in ws[1]:
            cell.font, cell.fill = Font(bold=True), PatternFill("solid", fgColor="E8E8E8")
            cell.alignment = Alignment(wrap_text=True, vertical="top")
            ws.column_dimensions[cell.column_letter].width = 15
        for row in ws.iter_rows(min_row=2):
            for cell in row:
                head = ws.cell(1, cell.column).value
                if isinstance(cell.value, float):
                    cell.number_format = "0.00" if ("iloraz" in head or "korelacja" in head) else "0.0"
        ws.freeze_panes = "E2" if title == "Statystyka opisowa" else "D2"
        ws.auto_filter.ref = ws.dimensions
    wb.save(OUT / "statystyki_opisowe.xlsx")

    pd.set_option("display.width", 250)
    show = desc[desc.pas != "wszystkie pasy"]
    print(show[show["wielkość"] == "D0"].round(1).to_string(index=False))
    print(desc[desc.pas == "wszystkie pasy"][["wielkość", "jezdnia", "wersja", "n", "średnia", "mediana", "P85", "wsp. zmienności [%]"]].round(1).to_string(index=False))
    print(paired[paired.pas == "wszystkie pasy"].round(3).T.to_string())
    print(cover.round(1).to_string(index=False))


if __name__ == "__main__":
    main()
