"""N03 KROK 2: does gap filling shift the values? Simulated gaps on A2 windows that have full data (28 trips).

Rows: the 1 m B_1510off export through the N3 step of package P2026b (temperature correction, Hampel), as in the xlsx script.
Windows: [X, X+10) of the file chainage (the xlsx windows); wide window [X-5, X+15).
T1 (level R): windows with >= 5 valid d0, k = 1 and 2 random valid rows, 20 draws; median(k rows) / median(all valid).
T2 (level W): windows with >= 3 valid d0, the whole standard window masked; median(valid rows of the ring) / median(standard window).
T3: T1 and T2 ratios by quartile of the window d0_20.
T3b (added): the same by quartile of an independent level, median d0_20 of rows 5-30 m beyond the wide window. T3 bins by the
    denominator of the ratio, so part of its trend is regression to the mean.
T4: real W windows (no valid B d0, >= 2 in the wide window); nominal d0 in ring rows with valid B / nominal d0 of all rows of the window.
"""
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
A2 = Path(r"C:\projects\narzedzia_tsd_fwd\dane_siec\A2_korekta")
sys.path.insert(0, str(A2))
sys.path.insert(0, r"C:\projects\narzedzia_tsd_fwd\src")
sys.dont_write_bytecode = True
import make_xlsx_P2026b as X  # noqa: E402
from tsdfwd_tools.tsd.io import read_b1510off  # noqa: E402

OUT = A2 / "porownanie_P2026b_fill_wewn"
SEED, DRAWS, LIMIT = 20261216, 20, 0.03


def stats(v):
    v = np.asarray(v, float)
    if not len(v):
        return {"n": 0}
    q = np.percentile(v, [50, 25, 75, 5, 95])
    return {"n": int(len(v)), "mediana": q[0], "p25": q[1], "p75": q[2], "p5": q[3], "p95": q[4]}


def one_trip(name, rng):
    rows = X.process(A2 / "siec_b1510off" / f"{name}.raw.sup.xls", name)
    ch, d0 = rows.chainage_m.to_numpy(float), rows.d0_20.to_numpy(float)
    assert np.all(np.diff(ch) >= 0), name
    valid = np.isfinite(d0) & (d0 > 0)
    nom = read_b1510off(A2 / "siec_nominalne" / f"{name}.raw.sup.xls").data
    aligned = len(nom) == len(rows) and np.allclose(nom.chainage_m.to_numpy(float), ch)
    dn = nom.d0.to_numpy(float) if aligned else np.full(len(ch), np.nan)
    nv = np.isfinite(dn) & (dn > 0)

    t1, t2, t4 = [], [], []
    for x in np.arange(np.floor(ch[0] / 10) * 10, ch[-1] + 1e-9, 10.0):
        lo, hi, wlo, whi = np.searchsorted(ch, [x, x + 10, x - 5, x + 15])
        std = np.arange(lo, hi)
        good = std[valid[std]]
        ring = np.r_[np.arange(wlo, lo), np.arange(hi, whi)]
        ring = ring[valid[ring]]
        full = np.median(d0[good]) if len(good) >= 3 else np.nan
        a, b, c, e = np.searchsorted(ch, [x - 35, x - 5, x + 15, x + 45])
        far = np.r_[np.arange(a, b), np.arange(c, e)]
        far = far[valid[far]]
        level = np.median(d0[far]) if len(far) >= 3 else np.nan
        if len(good) >= 5:
            for k in (1, 2):
                for _ in range(DRAWS):
                    s = rng.choice(good, k, replace=False)
                    t1.append((name, x, k, full, level, np.median(d0[s]) / full))
        if len(good) >= 3 and len(ring) >= 2:
            t2.append((name, x, full, level, np.median(d0[ring]) / full))
        if aligned and nv[std].sum() >= 3 and nv[ring].any() and len(ring) >= 2 and (len(good) == 0 or len(good) >= 3):
            ratio = np.median(dn[ring[nv[ring]]]) / np.median(dn[std[nv[std]]])
            t4.append((name, x, "W" if len(good) == 0 else "P", ratio))
    return (pd.DataFrame(t1, columns=["przejazd", "x", "k", "d0_okna", "d0_dalej", "iloraz"]),
            pd.DataFrame(t2, columns=["przejazd", "x", "d0_okna", "d0_dalej", "iloraz"]),
            pd.DataFrame(t4, columns=["przejazd", "x", "poziom", "iloraz"]), aligned)


def main():
    OUT.mkdir(exist_ok=True)
    names = sorted(n for p in (A2 / "siec_b1510off").glob("*.raw.sup.xls") if (n := p.name.split(".")[0]) not in X.DROPPED)
    rng = np.random.default_rng(SEED)
    parts = []
    for n in names:
        parts.append(one_trip(n, rng))
        print(n, "1:1 nominal" if parts[-1][3] else "nominal NOT aligned", flush=True)
    t1, t2, t4 = (pd.concat([p[i] for p in parts], ignore_index=True) for i in range(3))

    res = []
    for label, frame, keys in (("T1 k=1", t1[t1.k == 1], None), ("T1 k=2", t1[t1.k == 2], None), ("T2", t2, None),
                               ("T4 okna W", t4[t4.poziom == "W"], None), ("T4 okna pelne (odniesienie)", t4[t4.poziom == "P"], None)):
        res.append({"test": label, "przejazd": "razem", "okna": frame[["przejazd", "x"]].drop_duplicates().shape[0], **stats(frame.iloc[:, -1])})
        for name, g in frame.groupby("przejazd"):
            res.append({"test": label, "przejazd": name, "okna": g.x.nunique(), **stats(g.iloc[:, -1])})
    res = pd.DataFrame(res)
    res.to_csv(OUT / "krok2_T1_T2_T4.csv", index=False, encoding="utf-8-sig")

    t3 = []
    for by, col in (("okno (T3)", "d0_okna"), ("dalsze wiersze (T3b)", "d0_dalej")):
        edges = np.nanquantile(t2[col], [0.25, 0.5, 0.75])
        for label, frame in (("T1 k=1", t1[t1.k == 1]), ("T1 k=2", t1[t1.k == 2]), ("T2", t2)):
            frame = frame[frame[col].notna()]
            q = np.searchsorted(edges, frame[col].to_numpy(), side="right") + 1
            for i in range(1, 5):
                g = frame[q == i]
                t3.append({"poziom_wg": by, "test": label, "kwartyl": i, "d0_od": g[col].min(), "d0_do": g[col].max(), **stats(g.iloc[:, -1])})
    t3 = pd.DataFrame(t3)
    t3.to_csv(OUT / "krok2_T3.csv", index=False, encoding="utf-8-sig")

    total = res[res.przejazd == "razem"].set_index("test")
    print(total.round(4).to_string())
    print(t3.round(3).to_string(index=False))
    per = res[(res.przejazd != "razem") & res.test.isin(["T1 k=1", "T1 k=2", "T2"])]
    print(per.groupby("test").mediana.describe().round(4).to_string())
    for label in ("T1 k=2", "T2"):
        dev = total.loc[label, "mediana"] - 1
        print(f"KRYTERIUM {label}: mediana-1 = {dev:+.4f} -> {'SPELNIONE' if abs(dev) <= LIMIT else 'PRZEKROCZONE'}")
    print("seed", SEED)


if __name__ == "__main__":
    main()
