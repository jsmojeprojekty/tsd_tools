"""A2 lane summaries (main carriageways, junctions PZ and PW) with the new deflection values, in the layout of the issued files.

Template = the issued workbook: sheets, rows, road chainage, GPS, time, events, IRI, load, temperatures and speed are kept.
Deflection columns come from the per-trip files (P2026b, window filling, d0 limit 500 um), matched by DateTime (second) +
latitude + longitude (5 decimals). Sources are read only; the output goes to a new directory.
"""
import warnings
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd

warnings.filterwarnings("ignore")
A2 = Path(r"C:\projects\narzedzia_tsd_fwd\dane_siec\A2_korekta")
SRC = A2 / "porownanie 2025_2026"
NEW = A2 / "xlsx_B1510off_P2026b_fill_d0500_wewn"
OUT = A2 / "zestawienia_P2026b_fill_d0500_wewn"
NOTE = "PORÓWNANIE WEWNĘTRZNE — NIE DO WYDANIA"
FILES = {"zestawienie_pasy_A2_2026.xlsx": "zestawienie_pasy_A2_2026_P2026b.xlsx", "PZ.xlsx": "PZ_P2026b.xlsx", "PW.xlsx": "PW_P2026b.xlsx"}
LAT, LON = "Latitude [dd.dddd]", "Longitude [dd.dddd]"
POS = ["D-450", "D-300", "D-200", "D0", "D200", "D300", "D450", "D600", "D900", "D1200", "D1500"]
VALUE_COLS = [f"{p} [µm]{s}" for s in ("", "Tkor", "FWD") for p in POS] + ["Goodness of fit", "SCI300_FWD", "BB_max"]
D0 = "D0 [µm]FWD"


def key(dt, lat, lon):
    t = pd.to_datetime(dt, errors="coerce")
    if pd.isna(t) or lat is None or lon is None:
        return None
    return t.floor("s"), round(float(lat), 5), round(float(lon), 5)


def lookup() -> dict:
    out = {}
    for path in sorted(NEW.glob("*.xlsx")):
        d = pd.read_excel(path)
        cols = VALUE_COLS + ["T12 [°C]", "Wypełnienie"]
        for rec in d[["DateTime", LAT, LON] + cols].to_dict("records"):
            k = key(rec["DateTime"], rec[LAT], rec[LON]) if pd.notna(rec[LAT]) else None
            if k is not None:
                assert k not in out, (path.name, k)
                out[k] = {c: (None if pd.isna(rec[c]) else rec[c]) for c in cols}
    return out


def main():
    new = lookup()
    OUT.mkdir(exist_ok=True)
    summary = []
    for src, dst in FILES.items():
        wb = openpyxl.load_workbook(SRC / src)
        for ws in wb.worksheets:
            head = {str(c.value): c.column for c in ws[1] if c.value is not None}
            missing = [c for c in VALUE_COLS + ["DateTime", LAT, LON, "T_XGB(120)"] if c not in head]
            assert not missing, (src, ws.title, missing)
            t_col, fill_col = head["T_XGB(120)"], ws.max_column + 1
            ws.cell(1, t_col).value = "T12 [°C]"
            ws.cell(1, fill_col).value = "Wypełnienie"
            old_v, new_v, levels, n_rows, n_formula = [], [], [], 0, 0
            for row in range(2, ws.max_row + 1):
                k = key(ws.cell(row, head["DateTime"]).value, ws.cell(row, head[LAT]).value, ws.cell(row, head[LON]).value)
                if k is None:
                    continue
                r = new[k]                                       # KeyError = a row without a recomputed value: stop
                n_rows += 1
                old = ws.cell(row, head[D0]).value
                n_formula += sum(isinstance(ws.cell(row, head[c]).value, str) and str(ws.cell(row, head[c]).value).startswith("=")
                                 for c in VALUE_COLS)
                for c in VALUE_COLS:
                    ws.cell(row, head[c]).value = r[c]
                ws.cell(row, t_col).value = r["T12 [°C]"]
                ws.cell(row, fill_col).value = r["Wypełnienie"]
                old_v.append(np.nan if not isinstance(old, (int, float)) else float(old))
                new_v.append(np.nan if r[D0] is None else float(r[D0]))
                levels.append(r["Wypełnienie"] or "")
            o, n = np.array(old_v), np.array(new_v)
            both = (o > 0) & (n > 0)
            summary.append({"plik": dst, "arkusz": ws.title, "wiersze": n_rows, "z_D0_wydanie": int(np.isfinite(o).sum()),
                            "z_D0_nowe": int(np.isfinite(n).sum()), "mediana_D0FWD_wydanie": np.nanmedian(o), "mediana_D0FWD_nowe": np.nanmedian(n),
                            "mediana_ilorazu": float(np.median(n[both] / o[both])) if both.any() else np.nan,
                            "R": levels.count("R"), "W": levels.count("W"), "puste": levels.count(""), "formuly_nadpisane": n_formula})
            print(summary[-1], flush=True)
        info = wb.create_sheet("Opis")
        for line in [["UWAGA", NOTE],
                     ["Plik", f"układ jak {src}; wartości ugięć przeliczone metodą B_1510off (pakiet P2026b)"],
                     ["Wymienione kolumny", "D-450 ... D1500 (surowe, Tkor, FWD), Goodness of fit, SCI300_FWD, BB_max; T_XGB(120) zastąpiona przez T12 [°C]"],
                     ["Przepisane z wydania", "pikietaż, GPS, czas, zdarzenia, IRI, siła, temperatury nawierzchni i powietrza, pozostałe kolumny"],
                     ["Korekta i mnożnik", "beta D0 1,4154 %/°C do 20 °C, mnożnik TSD->FWD 1,5895 (zweryfikowane dla D0; pozostałe pozycje niezweryfikowane)"],
                     ["Próg d0", "wiersze 1 m z d0 > 500 µm (przed korektą temperaturową) odrzucone w całości"],
                     ["Wypełnienie", "P: co najmniej 3 ważne D0 na 10 m; R: 1-2 ważne; W: brak ważnych na 10 m, co najmniej 2 w oknie ±10 m od środka; puste: brak wartości"]]:
            info.append(line)
        info.column_dimensions["A"].width, info.column_dimensions["B"].width = 24, 120
        wb.save(OUT / dst)
        print("zapisano", OUT / dst, flush=True)
    pd.DataFrame(summary).to_csv(OUT / "podsumowanie_arkuszy.csv", index=False, encoding="utf-8-sig")


def check():
    """Read back: non-deflection columns unchanged, D0 FWD equal to the per-trip value."""
    new = lookup()
    for src, dst in FILES.items():
        a = pd.read_excel(SRC / src, sheet_name=None)
        b = pd.read_excel(OUT / dst, sheet_name=None)
        for s, x in a.items():
            y = b[s]
            keep = [c for c in x.columns if c not in VALUE_COLS + ["T_XGB(120)"]]
            same = all(x[c].equals(y[c]) or (x[c].isna() & y[c].isna() | (x[c] == y[c])).all() for c in keep)
            m = y[LAT].notna()
            want = np.array([np.nan if (v := new[key(r["DateTime"], r[LAT], r[LON])][D0]) is None else v for r in y[m].to_dict("records")], float)
            ok = np.array_equal(want, pd.to_numeric(y.loc[m, D0]).to_numpy(float), equal_nan=True)
            print(dst, s, "kolumny przepisane bez zmian:", same, "| D0 FWD zgodne z plikami przejazdow:", ok, "| wiersze", len(x) == len(y))


if __name__ == "__main__":
    main()
    check()
