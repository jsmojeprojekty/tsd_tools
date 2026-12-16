"""N02 czesc A: wydanie / P2026 / P2026b na wierszach 10 m i rozklad roznicy na czynniki (porownanie WEWNETRZNE, nie do wydania).

Wejscia tylko do odczytu: dane_przekazne (pliki wydane), xlsx_B1510off (P2026 z 16.12), xlsx_B1510off_P2026b_wewn, eksporty 1 m B i nominalny.
Czynniki wydanie -> P2026b dla D0 FWD (iloczyn = iloraz koncowy z definicji):
  poziom    = d0 B (10 m, nasze) / mediana d0 nominalnego w tych samych wierszach z waznym B
  selekcja  = mediana d0 nominalnego w wierszach z waznym B / mediana we wszystkich wierszach okna (jak N01 (c))
  agregacja = mediana d0 nominalnego 1 m we wszystkich wierszach / d0 w pliku wydanym (10 m)
  temperatura = (Tkor/d0) nowe / (Tkor/d0) wydane
  mnoznik     = (FWD/Tkor) nowe / (FWD/Tkor) wydane
"""
import re
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, r"C:\projects\narzedzia_tsd_fwd\src")
A2 = Path(r"C:\projects\narzedzia_tsd_fwd\dane_siec\A2_korekta")
sys.path.insert(0, str(A2))
import make_xlsx_P2026b as mx  # noqa: E402
from tsdfwd_tools.tsd.io import read_b1510off  # noqa: E402

warnings.filterwarnings("ignore")
OUT = A2 / "porownanie_P2026b_wewn"
VERSIONS = {"wyd": A2 / "dane_przekazne", "p26": A2 / "xlsx_B1510off", "p26b": A2 / "xlsx_B1510off_P2026b_wewn"}
COLS = {"d0": "D0 [µm]", "tkor": "D0 [µm]Tkor", "fwd": "D0 [µm]FWD", "d300": "D300 [µm]FWD", "sci": "SCI300_FWD", "bb": "BB_max", "ch": "Chainage [m]"}


def load(path):
    o = pd.read_excel(path, sheet_name=0)
    o.columns = [re.sub(r"\[.m\]", "[µm]", str(c)) for c in o.columns]
    return o


def one(name):
    o = load(VERSIONS["wyd"] / f"{name}.pgc.ibdim.xlsx")
    b = read_b1510off(A2 / "siec_b1510off" / f"{name}.raw.sup.xls").data
    n = read_b1510off(A2 / "siec_nominalne" / f"{name}.raw.sup.xls").data
    assert len(b) == len(n) and np.allclose(b.chainage_m, n.chainage_m), name
    s = b.chainage_m.to_numpy(float)
    xy = np.c_[b.lat.to_numpy(float) * 111_320, b.lon.to_numpy(float) * 111_320 * np.cos(np.radians(52.3))]
    X, _, step, _ = mx.trip_positions(o, (s, xy))
    take = np.ones(len(o), bool) if step == 10 else np.array([np.isfinite(x) and x % 10 == 0 for x in X])
    idx = np.where(take)[0]
    t = pd.DataFrame({"przejazd": name, "wiersz": idx, "x_m": X[idx], "km_przejazdu": np.floor(X[idx] / 1000)})
    for v, folder in VERSIONS.items():
        f = o if v == "wyd" else load(folder / f"{name}.B1510off.xlsx")
        if v != "wyd":
            assert len(f) == len(idx), (name, v, len(f), len(idx))
            f.index = idx
        for key, col in COLS.items():
            t[f"{v}_{key}"] = pd.to_numeric(f[col], errors="coerce").reindex(idx).to_numpy(float)
    assert np.allclose(t.wyd_ch, t.p26b_ch, equal_nan=True), f"{name}: chainage of rows differs"

    d0b, d0n = b.d0.to_numpy(float), n.d0.to_numpy(float)
    vb, vn = np.isfinite(d0b) & (d0b > 0), np.isfinite(d0n) & (d0n > 0)
    sel, allm, n_vb = np.full(len(t), np.nan), np.full(len(t), np.nan), np.zeros(len(t), int)
    udz = np.full(len(t), np.nan)
    for k, x in enumerate(t.x_m.to_numpy()):
        if not np.isfinite(x):
            continue
        lo, hi = np.searchsorted(s, [x, x + 10])
        if hi <= lo:
            continue
        n_vb[k] = vb[lo:hi].sum()
        udz[k] = vb[lo:hi].mean()
        a, c = d0n[lo:hi][vn[lo:hi]], d0n[lo:hi][vn[lo:hi] & vb[lo:hi]]
        if len(a):
            allm[k] = np.median(a)
        if len(c):
            sel[k] = np.median(c)
    t["nom_sel"], t["nom_all"], t["n_wazne_B"], t["udzial_B"] = sel, allm, n_vb, udz
    return t.drop(columns=["wyd_ch", "p26_ch"])


def q(x):
    return pd.Series({"n": len(x), "mediana": x.median(), "q25": x.quantile(.25), "q75": x.quantile(.75), "geom": np.exp(np.log(x).mean())})


def ratios(t, num, den, key):
    a, b = t[f"{num}_{key}"], t[f"{den}_{key}"]
    ok = (a > 0) & (b > 0) & (t.wyd_fwd < 3000)          # wartosci odstajace w plikach wydanych (jak w make_xlsx)
    return (a / b)[ok]


def main():
    OUT.mkdir(exist_ok=True)
    names = sorted(p.name.split(".")[0] for p in VERSIONS["p26b"].glob("*.B1510off.xlsx"))
    with ProcessPoolExecutor(max_workers=6) as ex:
        t = pd.concat(list(ex.map(one, names)), ignore_index=True)

    f = pd.DataFrame(index=t.index)
    f["koncowy"] = t.p26b_fwd / t.wyd_fwd
    f["poziom"] = t.p26b_d0 / t.nom_sel
    f["selekcja"] = t.nom_sel / t.nom_all
    f["agregacja"] = t.nom_all / t.wyd_d0
    f["temperatura"] = (t.p26b_tkor / t.p26b_d0) / (t.wyd_tkor / t.wyd_d0)
    f["mnoznik"] = (t.p26b_fwd / t.p26b_tkor) / (t.wyd_fwd / t.wyd_tkor)
    ok = (np.isfinite(f) & (f > 0)).all(axis=1) & (t.wyd_fwd < 3000) & (t.n_wazne_B >= mx.MIN_ROWS)
    fac = f[ok]
    parts = ["poziom", "selekcja", "agregacja", "temperatura", "mnoznik"]
    assert np.allclose(fac[parts].prod(axis=1), fac.koncowy), "iloczyn czynnikow != iloraz koncowy"
    t = t.join(f.add_prefix("cz_"))
    t["cz_wspolne"] = ok
    t.to_csv(OUT / "porownanie_10m.csv", index=False, encoding="utf-8-sig", float_format="%.4f")

    rows = []
    for grp, g in [("razem", t)] + list(t.groupby("przejazd")):
        for key, label in (("fwd", "D0_FWD"), ("d300", "D300_FWD"), ("sci", "SCI300_FWD"), ("bb", "BB_max")):
            for num, den in (("p26", "wyd"), ("p26b", "wyd"), ("p26b", "p26")):
                rows.append({"przejazd": grp, "wielkosc": label, "porownanie": f"{num}/{den}", **q(ratios(g, num, den, key))})
    pd.DataFrame(rows).to_csv(OUT / "ilorazy.csv", index=False, encoding="utf-8-sig", float_format="%.4f")

    rows = []
    for grp, g in [("razem", t)] + list(t.groupby("przejazd")):
        wyd, p26, p26b = g.wyd_fwd.notna(), g.p26_fwd.notna(), g.p26b_fwd.notna()
        rows.append({"przejazd": grp, "wiersze": len(g), "puste_wyd": 1 - wyd.mean(), "puste_p26": 1 - p26.mean(), "puste_p26b": 1 - p26b.mean(),
                     "puste_p26b_gdy_wyd_ma": (wyd & ~p26b).mean(), "p26b_ma_gdy_wyd_puste": (~wyd & p26b).mean(), "udzial_d0_B_na_okno": g.udzial_B.mean()})
    pd.DataFrame(rows).to_csv(OUT / "puste.csv", index=False, encoding="utf-8-sig", float_format="%.4f")

    rows = []
    for grp, g in [("razem", t[ok])] + list(t[ok].groupby("przejazd")):
        total = np.log(g.cz_koncowy).mean()
        for p in parts + ["koncowy"]:
            x = g[f"cz_{p}"]
            rows.append({"przejazd": grp, "czynnik": p, **q(x), "sr_log": np.log(x).mean(), "udzial_w_sr_log": np.log(x).mean() / total})
    pd.DataFrame(rows).to_csv(OUT / "czynniki.csv", index=False, encoding="utf-8-sig", float_format="%.4f")

    rows = []
    for (name, km), g in t.groupby(["przejazd", "km_przejazdu"]):
        row = {"przejazd": name, "km": int(km)}
        for num in ("p26", "p26b"):
            c = g[(g[f"{num}_fwd"] > 0) & (g.wyd_fwd > 0) & (g.wyd_fwd < 3000)]
            row[f"n_{num}"] = len(c)
            row[f"{num}_do_wyd"] = c[f"{num}_fwd"].median() / c.wyd_fwd.median() if len(c) >= 10 else np.nan      # min. 10 wierszy (100 m) na km
        rows.append(row)
    pd.DataFrame(rows).to_csv(OUT / "iloraz_per_km.csv", index=False, encoding="utf-8-sig", float_format="%.4f")

    # mnoznik uzyty w plikach wydanych: zalezy od poziomu ugiecia
    c = t[(t.wyd_tkor > 0) & (t.wyd_fwd > 0) & (t.wyd_fwd < 3000)]
    r = c.wyd_fwd / c.wyd_tkor
    hi = c.wyd_tkor >= 30                                   # ponizej: zaokraglenie do 1 um dominuje
    e, k = np.polyfit(np.log(c.wyd_tkor[hi]), np.log(r[hi]), 1)
    res = np.log(r[hi]) - (k + e * np.log(c.wyd_tkor[hi]))
    bands = pd.qcut(c.wyd_tkor, 5)
    tab = pd.DataFrame({"tkor": c.wyd_tkor, "mn_wyd": r}).groupby(bands, observed=True).agg(n=("mn_wyd", "size"), tkor_med=("tkor", "median"), mn_wyd_med=("mn_wyd", "median"))
    tab.to_csv(OUT / "mnoznik_w_wydaniu.csv", encoding="utf-8-sig", float_format="%.4f")
    print(f"mnoznik w wydaniu: mediana {r.median():.4f}; FWD/Tkor = {np.exp(k):.3f} * Tkor^{e:.4f}, sd log reszt {res.std():.4f}, n {hi.sum()}")
    print(tab.to_string())
    for name in ("ilorazy", "puste", "czynniki"):
        d = pd.read_csv(OUT / f"{name}.csv", encoding="utf-8-sig")
        print(d[d.przejazd == "razem"].to_string(index=False))
    d = pd.read_csv(OUT / "ilorazy.csv", encoding="utf-8-sig")
    d = d[(d.przejazd != "razem") & (d.wielkosc == "D0_FWD") & (d.porownanie == "p26b/wyd")]
    print("per przejazd, mediana D0 FWD p26b/wyd: min %.3f med %.3f max %.3f" % (d.mediana.min(), d.mediana.median(), d.mediana.max()))
    print("wiersze z kompletem czynnikow:", int(ok.sum()), "z", len(t))


if __name__ == "__main__":
    main()
