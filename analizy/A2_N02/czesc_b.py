"""N02 czesc B: czy mnoznik z par (P065/P078) kompensuje selekcje d0. Wszystkie zrodla tylko do odczytu; zmian w pakiecie brak.

Para FWD-TSD: okno TSD 10 m (e2b2_pairs: win5_tsd_id_min..max, W5). Dla kazdej pary:
  udzial   = udzial wierszy okna z waznym d0 B_1510off
  S        = mediana d0 nominalnego w wierszach z waznym B / mediana we wszystkich wierszach okna (jak N01 (c))
  iloraz   = d0 FWD / d0 TSD po korekcie temperaturowej, beta pakietu (N4, main_after)
d0 nominalne: (a) eksport raw.sup tych samych przejazdow (jak N01 i A2) - wynik glowny; (b) d0 z bazy v4 (eksport pgc,
te same wiersze co okno) - kontrola.
"""
import sqlite3
import sys
import tempfile
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

sys.path.insert(0, r"C:\projects\narzedzia_tsd_fwd\src")
from tsdfwd_tools.common.config_n4 import build_n4_config  # noqa: E402
from tsdfwd_tools.compare.pipeline import run_n4  # noqa: E402
from tsdfwd_tools.tsd.io import read_b1510off  # noqa: E402

warnings.filterwarnings("ignore")
SQL = Path(r"C:\projects\sql_tsd_fwd")
NET = SQL / "baza_TSD_FWD_odcinki" / "TSD"
Z15 = Path(r"C:\WORK\DOKTORAT\wymiana\wyniki\z15\Z15_temperatury_par.csv")
A2 = Path(r"C:\projects\narzedzia_tsd_fwd\dane_siec\A2_korekta")
OUT = A2 / "porownanie_P2026b_wewn"
N_BOOT, SEED = 1000, 20261216
MULT, MULT_LO, MULT_HI = 1.5895, 1.5101, 1.6571


def ro(name):
    return sqlite3.connect(f"file:{(SQL / 'bazy' / name).as_posix()}?mode=ro", uri=True)


def pair_ratios():
    """Iloraz FWD/TSD po korekcie (beta pakietu) - tym samym narzedziem, ktore dalo mnoznik 1,5895."""
    with tempfile.TemporaryDirectory() as d:
        cfg = build_n4_config({"input": {"pairs_csv": str(Z15), "meta_csv": str(SQL / "tabele" / "e2b2_pairs.csv")},
                               "correction": {"treatments": ["none", "main_after"], "main_treatment": "main_after"},
                               "measures": {"n_boot": 1000}, "output": {"dir": d + "/w", "overwrite": True}}, base_dir=Path(d))
        p = run_n4(cfg)["pairs"]
    p = p[p.valid_pair].copy()
    p["iloraz"] = p.fwd_main_after / p.tsd_main_after
    return p[["pair_id", "session", "group", "iloraz", "fwd_main_after", "tsd"]]


def med(v):
    v = v[np.isfinite(v) & (v > 0)]
    return float(np.median(v)) if len(v) else np.nan


def windows():
    a, v, b = ro("baza_analizy_e2b.db"), ro("baza_odcinki_v4.db"), ro("baza_odcinki_b1510off_v2.db")
    pairs = pd.read_sql("select pair_id, file_id, win5_tsd_id_min lo, win5_tsd_id_max hi from e2b2_pairs", a)
    pairs = pairs[pairs.pair_id.isin(pd.read_csv(SQL / "tabele" / "z15_pary_wejscia.csv", encoding="utf-8-sig").pair_id)]
    names = dict(b.execute("select file_id, filename from b1510off_files").fetchall())
    rows, info = [], []
    for fid, g in pairs.groupby("file_id"):
        name = names[fid].split(".")[0]
        assert v.execute("select filename from tsd_files where file_id=?", (int(fid),)).fetchone()[0].startswith(name)
        B = read_b1510off(NET / "B_1510off" / f"{name}.raw.sup.txt").data
        N = read_b1510off(NET / f"{name}.raw.sup.xls").data
        # wiersz nominalny dla wiersza B: ten sam pikietaz, gdy to te same rekordy (sila na kole identyczna); inaczej najblizsze polozenie GPS
        k = B[["chainage_m", "strain_right_kg"]].merge(N[["chainage_m", "strain_right_kg"]], on="chainage_m", how="left", suffixes=("", "_n"))
        same = float((np.abs(k.strain_right_kg - k.strain_right_kg_n) < 0.01).mean())
        if same > 0.99:
            d0n = B[["chainage_m"]].merge(N[["chainage_m", "d0"]], on="chainage_m", how="left").d0.to_numpy(float)
            how, dist = "pikietaz (te same rekordy)", np.zeros(len(B))
        else:
            xy = lambda t: np.c_[t.lat.to_numpy(float) * 111_320, t.lon.to_numpy(float) * 68_000]
            ok = np.isfinite(xy(N)).all(axis=1)
            dist, j = cKDTree(xy(N)[ok]).query(np.nan_to_num(xy(B)))
            d0n = N.d0.to_numpy(float)[ok][j]
            d0n = np.where(dist <= 3.0, d0n, np.nan)
            how = "najblizsze GPS (<= 3 m)"
        nom_by_ch = pd.Series(d0n, index=B.chainage_m.to_numpy(float))
        m = pd.read_sql(f"select tsd_id, chainage_b, d_d0 from b1510off_measurements where file_id={int(fid)} and tsd_id is not null order by tsd_id", b)
        pgc = pd.read_sql(f"select tsd_id, d0 from tsd_measurements where file_id={int(fid)} order by tsd_id", v)
        m = m.merge(pgc, on="tsd_id", how="left")
        m["nom"] = nom_by_ch.reindex(m.chainage_b.to_numpy(float)).to_numpy(float)
        ids = m.tsd_id.to_numpy()
        for r in g.itertuples():
            lo, hi = np.searchsorted(ids, r.lo, "left"), np.searchsorted(ids, r.hi, "right")
            w = m.iloc[lo:hi]
            db = w.d_d0.to_numpy(float)
            vb = np.isfinite(db) & (db > 0)
            row = {"pair_id": r.pair_id, "przejazd": name, "wiersze": len(w), "udzial": vb.mean(), "d0_B_mediana": med(db)}
            for key, col in (("", "nom"), ("_pgc", "d0")):
                x = w[col].to_numpy(float)
                row[f"nom_all{key}"], row[f"nom_sel{key}"] = med(x), med(x[vb])
                row[f"S{key}"] = row[f"nom_sel{key}"] / row[f"nom_all{key}"]
            rows.append(row)
        info.append({"przejazd": name, "dopasowanie_nominalnego": how, "udzial_tych_samych_rekordow": round(same, 3),
                     "gps_mediana_m": round(float(np.median(dist)), 2), "par": len(g)})
    return pd.DataFrame(rows), pd.DataFrame(info)


class Boot:
    """Losowanie sesji FWD ze zwracaniem (te same losowania dla wszystkich miar)."""

    def __init__(self, sessions):
        self.groups = [np.where(sessions == s)[0] for s in np.unique(sessions)]
        rng = np.random.default_rng(SEED)
        self.draws = rng.integers(0, len(self.groups), size=(N_BOOT, len(self.groups)))

    def ci(self, fn):
        vals = np.array([fn(np.concatenate([self.groups[i] for i in d])) for d in self.draws], dtype=float)
        return np.nanpercentile(vals, [2.5, 97.5])


def ols_first(y, X):
    """Wspolczynnik przy pierwszej zmiennej objasniajacej (z wyrazem wolnym)."""
    return np.linalg.lstsq(np.c_[X, np.ones(len(y))], y, rcond=None)[0][0]


def demean(x, sessions):
    s = pd.Series(x)
    return (s - s.groupby(sessions).transform("mean")).to_numpy()


def slopes(d, scope, suffix):
    d = d[np.isfinite(d[f"S{suffix}"]) & (d[f"S{suffix}"] > 0)].reset_index(drop=True)
    y, ls = np.log(d.iloraz.to_numpy()), np.log(d[f"S{suffix}"].to_numpy())
    u, lvl, ses = d.udzial.to_numpy(), np.log(d[f"nom_all{suffix}"].to_numpy()), d.session.to_numpy()
    boot = Boot(ses)
    models = {
        "log S (jak w zleceniu)": (y, ls[:, None]),
        "udzial (jak w zleceniu)": (y, u[:, None]),
        "log S | udzial, poziom nominalny": (y, np.c_[ls, u, lvl]),
        "log S wewnatrz sesji": (demean(y, ses), demean(ls, ses)[:, None]),
    }
    out = []
    for label, (yy, X) in models.items():
        lo, hi = boot.ci(lambda i: ols_first(yy[i], X[i])) if len(boot.groups) >= 3 else (np.nan, np.nan)
        out.append({"zakres": scope, "nominalne": "pgc (baza)" if suffix else "raw.sup", "model": label, "par": len(d), "sesji": len(boot.groups),
                    "nachylenie": ols_first(yy, X), "lo": lo, "hi": hi})
    return out


def wmedian(v, w):
    o = np.argsort(v)
    c = np.cumsum(w[o])
    return v[o][np.searchsorted(c, 0.5 * c[-1])]


def conditional(d, label, mask, boot_all):
    r = d.iloc[np.where(mask)[0]]
    if len(r) < 20:
        return {"wariant": label, "par": len(r), "sesji": r.session.nunique()}
    b = Boot(r.session.to_numpy())
    v = r.iloraz.to_numpy()
    lo, hi = b.ci(lambda i: np.median(v[i]))
    return {"wariant": label, "par": len(r), "sesji": r.session.nunique(), "mnoznik": np.median(v), "lo": lo, "hi": hi,
            "udzial_w_parach": r.udzial.median(), "S_w_parach": r.S.median()}


def main():
    OUT.mkdir(exist_ok=True)
    p = pair_ratios()
    w, info = windows()
    d = p.merge(w, on="pair_id", how="left", validate="one_to_one")
    assert len(d) == 5511 and abs(np.median(d.iloraz) - MULT) < 1e-3, (len(d), np.median(d.iloraz))
    diff = np.abs(d.d0_B_mediana - d.tsd)
    print("par", len(d), "sesji", d.session.nunique(), "okno = d0 TSD pary:", round(float((diff < 0.51).mean()), 4), "wierszy w oknie (mediana)", d.wiersze.median())
    d.to_csv(OUT / "B_pary.csv", index=False, encoding="utf-8-sig", float_format="%.5f")
    info.to_csv(OUT / "B_dopasowanie_nominalnych.csv", index=False, encoding="utf-8-sig")
    print(info.groupby("dopasowanie_nominalnego")[["par"]].sum().to_string(), "| gps mediana (GPS):", info[info.gps_mediana_m > 0].gps_mediana_m.median())

    q = lambda x: {"n": int(x.notna().sum()), "q25": x.quantile(.25), "mediana": x.median(), "q75": x.quantile(.75), "geom": np.exp(np.log(x[x > 0]).mean())}
    rozk = pd.DataFrame([{"grupa": g, "miara": c, **q(s[c])} for g, s in [("razem", d)] + list(d.groupby("group")) for c in ("udzial", "S", "S_pgc", "iloraz")])
    rozk.to_csv(OUT / "B_rozklady.csv", index=False, encoding="utf-8-sig", float_format="%.4f")
    print(rozk[rozk.grupa == "razem"].to_string(index=False))

    res = []
    for scope, s in [("razem", d)] + list(d.groupby("group")):
        res += slopes(s, scope, "")
        res += slopes(s, scope, "_pgc")
    res = pd.DataFrame(res)
    res.to_csv(OUT / "B2_nachylenia.csv", index=False, encoding="utf-8-sig", float_format="%.4f")
    print(res[res.nominalne == "raw.sup"].to_string(index=False))
    print(res[(res.nominalne != "raw.sup") & (res.zakres == "razem")].to_string(index=False))

    # A2: te same definicje na oknach 10 m z czesci A
    a = pd.read_csv(OUT / "porownanie_10m.csv", encoding="utf-8-sig")
    a_all = a[np.isfinite(a.udzial_B)]
    a_res = a_all[(a_all.n_wazne_B >= 3) & np.isfinite(a_all.cz_selekcja)]
    a2u, a2s = a_res.udzial_B.median(), a_res.cz_selekcja.median()
    print("A2 okna: udzial sredni wszystkie %.3f; okna z wynikiem n=%d: udzial mediana %.3f srednia %.3f, S mediana %.3f geom %.3f"
          % (a_all.udzial_B.mean(), len(a_res), a2u, a_res.udzial_B.mean(), a2s, np.exp(np.log(a_res.cz_selekcja).mean())))

    d = d[np.isfinite(d.S) & (d.S > 0)].reset_index(drop=True)
    u, S = d.udzial.to_numpy(), d.S.to_numpy()
    out = [conditional(d, "wszystkie pary", np.ones(len(d), bool), None)]
    for tu, ts in ((0.10, 0.10), (0.10, 0.20), (0.20, 0.20)):
        out.append(conditional(d, f"wg zlecenia: udzial 0,41±{tu:.2f}, S 1,35±{ts:.2f}", (np.abs(u - 0.41) <= tu) & (np.abs(S - 1.35) <= ts), None))
        out.append(conditional(d, f"A2 okna z wynikiem: udzial {a2u:.2f}±{tu:.2f}, S {a2s:.2f}±{ts:.2f}", (np.abs(u - a2u) <= tu + 1e-9) & (np.abs(S - a2s) <= ts), None))
    # przewazenie par do lacznego rozkladu (udzial, S) okien A2
    ub = [0, 0.35, 0.45, 0.55, 0.65, 0.75, 0.85, 1.01]
    sb = [0, 0.8, 0.95, 1.05, 1.2, 1.4, 1.7, 2.5, np.inf]
    cell = lambda uu, ss: np.digitize(uu, ub) * 100 + np.digitize(ss, sb)
    target = pd.Series(cell(a_res.udzial_B.to_numpy(), a_res.cz_selekcja.to_numpy())).value_counts(normalize=True)
    cp = pd.Series(cell(u, S))
    wt = (cp.map(target).fillna(0) / cp.map(cp.value_counts())).to_numpy()
    v = d.iloraz.to_numpy()
    b = Boot(d.session.to_numpy())
    lo, hi = b.ci(lambda i: wmedian(v[i], wt[i]))
    out.append({"wariant": "przewazenie do rozkladu (udzial, S) okien A2", "par": int((wt > 0).sum()), "sesji": d.session[wt > 0].nunique(),
                "mnoznik": wmedian(v, wt), "lo": lo, "hi": hi, "pokrycie_A2": float(target[target.index.isin(cp)].sum())})
    out = pd.DataFrame(out)
    out.to_csv(OUT / "B3_mnoznik_warunkowy.csv", index=False, encoding="utf-8-sig", float_format="%.4f")
    print(out.to_string(index=False))


if __name__ == "__main__":
    main()
