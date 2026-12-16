"""N03 KROK 3 (table before/after) and KROK 4 (4a-4d): P2026b_fill against P2026b and against the 2025 release.

Reads only the xlsx outputs and the 2025/2026 lane summaries; writes CSV files to porownanie_P2026b_fill_wewn.
"""
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
A2 = Path(r"C:\projects\narzedzia_tsd_fwd\dane_siec\A2_korekta")
OLD, NEW = A2 / "xlsx_B1510off_P2026b_wewn", A2 / "xlsx_B1510off_P2026b_fill_wewn"
CMP = A2 / "porownanie 2025_2026"
OUT = A2 / "porownanie_P2026b_fill_wewn"
D0, LAT, LON = "D0 [µm]FWD", "Latitude [dd.dddd]", "Longitude [dd.dddd]"
LANES = ("jppp", "jlpp")


def q(v):
    v = pd.Series(v, dtype=float).dropna()
    if v.empty:
        return {"n": 0}
    return {"n": len(v), "mediana": v.median(), "p25": v.quantile(.25), "p75": v.quantile(.75), "min": v.min(), "max": v.max()}


def load_trips():
    out, mism = [], {"wierszy_P": 0, "rozne_komorki_P": 0, "R_W_z_wartoscia_w_P2026b": 0, "puste_z_wartoscia_w_P2026b": 0}
    for path in sorted(NEW.glob("*.xlsx")):
        name = path.name.split(".")[0]
        n = pd.read_excel(path)
        o = pd.read_excel(OLD / path.name)
        assert len(n) == len(o) and np.allclose(n["Chainage [m]"].fillna(-1), o["Chainage [m]"].fillna(-1)), name
        lvl = n["Wypełnienie"].fillna("").astype(str)
        cols = [c for c in o.columns if str(c).endswith(("]Tkor", "]FWD")) or c in ("SCI300_FWD", "BB_max")
                or (str(c).startswith("D") and str(c).endswith("[µm]"))] + ["Goodness of fit", "T12 [°C]"]
        p = lvl == "P"
        a, b = n.loc[p, cols].astype(float).to_numpy(), o.loc[p, cols].astype(float).to_numpy()
        mism["wierszy_P"] += int(p.sum())
        mism["rozne_komorki_P"] += int((~np.isclose(a, b, rtol=0, atol=1e-9, equal_nan=True)).sum())
        mism["R_W_z_wartoscia_w_P2026b"] += int(o.loc[lvl.isin(["R", "W"]), D0].notna().sum())
        mism["puste_z_wartoscia_w_P2026b"] += int(o.loc[lvl == "", D0].notna().sum())
        ch = pd.to_numeric(n["Chainage [m]"], errors="coerce")
        road = ch.iloc[len(ch) // 2] < 400                      # road km, otherwise the trip counter in metres
        # some originals start with the trip counter [m] in a road-km file: keep only rows 0.01 km from a neighbour
        step = ch.diff().abs().sub(0.01).abs() < 0.0015
        road_km = ch.where((step | step.shift(-1, fill_value=False)) & (ch < 400)) if road else ch
        out.append(pd.DataFrame({
            "przejazd": name, "chainage": road_km, "km": np.arange(len(n)) // 100, "pikietaz": "drogowy [km]" if road else "licznik [m]",
            "dt": pd.to_datetime(n["DateTime"], errors="coerce").dt.floor("s"), "lat": n[LAT].round(5), "lon": n[LON].round(5),
            "poziom": lvl, "fill": n[D0].astype(float), "old": o[D0].astype(float)}))
    return pd.concat(out, ignore_index=True), mism


def main():
    OUT.mkdir(exist_ok=True)
    d, mism = load_trips()

    # KROK 3: share of windows by level, before and after
    t = d.assign(przed_z_wartoscia=d.old.notna()).groupby("przejazd")
    k3 = pd.DataFrame({"okna": t.size(), "przed_puste_pct": 100 * (1 - t.przed_z_wartoscia.mean())})
    for code, label in (("P", "P"), ("R", "R"), ("W", "W"), ("", "puste")):
        k3[f"po_{label}_pct"] = 100 * t.poziom.apply(lambda s: (s == code).mean())
    total = {"okna": len(d), "przed_puste_pct": 100 * d.old.isna().mean(),
             **{f"po_{label}_pct": 100 * (d.poziom == code).mean() for code, label in (("P", "P"), ("R", "R"), ("W", "W"), ("", "puste"))}}
    k3.loc["razem"] = total
    k3.to_csv(OUT / "k3_okna_przed_po.csv", encoding="utf-8-sig")
    print(k3.round(1).to_string())

    # 4a
    print("\n4a", mism)
    pd.Series(mism).to_csv(OUT / "k4a_kontrola_P.csv", header=False, encoding="utf-8-sig")
    lv = pd.DataFrame([{"poziom": k, "przejazd": "razem", **q(g.fill)} for k, g in d[d.poziom != ""].groupby("poziom")]
                      + [{"poziom": k, "przejazd": n, **q(g.fill)} for (n, k), g in d[d.poziom != ""].groupby(["przejazd", "poziom"])])
    lv.to_csv(OUT / "k4a_D0FWD_wg_poziomu.csv", index=False, encoding="utf-8-sig")
    print(lv[lv.przejazd == "razem"].round(1).to_string(index=False))
    per = lv[lv.przejazd != "razem"].pivot(index="przejazd", columns="poziom", values="mediana")
    print("mediany przejazdow, iloraz R/P i W/P:", (per.R / per.P).describe().round(3).to_dict(), (per.W / per.P).describe().round(3).to_dict())

    # 4b: 1 km medians fill / P2026b (km = block of 100 rows of the 10 m layout, counted along the trip)
    g = d[d.groupby(["przejazd", "km"]).km.transform("size") >= 20].groupby(["przejazd", "km"])
    km = pd.DataFrame({"okna": g.size(), "P2026b": g.old.median(), "fill": g.fill.median()}).reset_index()
    km["iloraz"] = km.fill / km.P2026b
    km.to_csv(OUT / "k4b_km.csv", index=False, encoding="utf-8-sig")
    rows = []
    for name, sub in [("razem", km)] + list(km.groupby("przejazd")):
        v = sub.iloraz.dropna()
        rows.append({"przejazd": name, **q(v), "udzial_poza_5pct": float((abs(v - 1) > 0.05).mean()),
                     "udzial_poza_10pct": float((abs(v - 1) > 0.10).mean())})
    k4b = pd.DataFrame(rows)
    k4b.to_csv(OUT / "k4b_iloraz_km.csv", index=False, encoding="utf-8-sig")
    print("\n4b\n", k4b.round(3).to_string(index=False))

    # 4c: 2025 release on the right lanes
    key = ["dt", "lat", "lon"]
    x = d.dropna(subset=["dt", "lat", "lon"])
    print("\n4c powtorzone klucze xlsx:", int(x.duplicated(key).sum()))
    x = x.drop_duplicates(key)
    res, series, matched_all = [], [], []
    for lane in LANES:
        a26 = pd.read_excel(CMP / "zestawienie_pasy_A2_2026.xlsx", sheet_name=lane)
        a25 = pd.read_excel(CMP / "zestawienie_pasy_A2_2025.xlsx", sheet_name=lane)
        z = pd.DataFrame({"dt": pd.to_datetime(a26["DateTime"], errors="coerce").dt.floor("s"), "lat": a26[LAT].round(5),
                          "lon": a26[LON].round(5), "ch": a26["Chainage [m]"], "w2026": pd.to_numeric(a26[D0], errors="coerce")})
        z = z.merge(x[key + ["fill", "old", "poziom", "przejazd"]], on=key, how="left")
        z["ck"] = (z.ch * 100).round()
        b = pd.DataFrame({"ck": (a25["Chainage [m]"] * 100).round(), "w2025": pd.to_numeric(a25[D0], errors="coerce")})
        z = z.merge(b, on="ck", how="left")
        z["pas"] = lane
        matched_all.append(z)
        found = z.przejazd.notna().mean()
        for label, col in (("P2026b_fill", "fill"), ("P2026b", "old"), ("wydanie_2026", "w2026")):
            m = z[(z[col] > 0) & (z.w2025 > 0)]
            r = m[col] / m.w2025
            grp = m.assign(r=r, km=np.floor(m.ch)).groupby("km")
            # primary: km medians of each year taken separately (this reproduces the reference numbers of the order)
            own = z[z[col] > 0].groupby(np.floor(z.ch))[col].median() / z[z.w2025 > 0].groupby(np.floor(z.ch)).w2025.median()
            for how, v in (("mediany km osobno w kazdym roku", own.dropna()), ("iloraz median km na wspolnych wierszach", grp[col].median() / grp.w2025.median())):
                res.append({"pas": lane, "seria": label, "miara": f"1 km: {how}", **q(v)})
            res.append({"pas": lane, "seria": label, "miara": "wiersze 10 m", **q(r)})
        res.append({"pas": lane, "seria": "udzial wierszy zestawienia 2026", "miara": "znalezione w xlsx", "n": len(z), "mediana": found})
        res.append({"pas": lane, "seria": "udzial wierszy zestawienia 2026", "miara": "z wartoscia P2026b_fill", "n": len(z),
                    "mediana": z["fill"].notna().mean()})
        res.append({"pas": lane, "seria": "udzial wierszy zestawienia 2026", "miara": "z wartoscia P2026b", "n": len(z),
                    "mediana": z["old"].notna().mean()})
        for label, frame, col, ch in (("wydanie 2025", a25.assign(v=pd.to_numeric(a25[D0], errors="coerce")), "v", "Chainage [m]"),
                                      ("wydanie 2026", z, "w2026", "ch"), ("P2026b_fill", z, "fill", "ch")):
            f = frame[frame[col] > 0]
            for k, v in f.groupby(np.floor(f[ch] / 5) * 5)[col]:
                series.append({"pas": lane, "seria": label, "km_od": k, "mediana": v.median(), "n": len(v)})
    res = pd.DataFrame(res)
    res.to_csv(OUT / "k4c_wobec_2025.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(series).to_csv(OUT / "k4c_mediany_5km.csv", index=False, encoding="utf-8-sig")
    print(res.round(3).to_string(index=False))

    # extra: the same ratio by fill level (independent check of the filled windows)
    m = pd.concat(matched_all)
    m = m[(m["fill"] > 0) & (m.w2025 > 0)]
    ex = pd.DataFrame([{"pas": lane, "poziom": k, **q(g["fill"] / g.w2025)} for (lane, k), g in m.groupby(["pas", "poziom"])])
    # the same windows grouped by the fill level, but with the 2026 release as the numerator (no filling involved)
    ex26 = pd.DataFrame([{"pas": lane, "poziom": k, **q(g.w2026 / g.w2025)} for (lane, k), g in m.groupby(["pas", "poziom"])])
    ex = ex.merge(ex26[["pas", "poziom", "mediana"]].rename(columns={"mediana": "wydanie2026_wobec_2025"}), on=["pas", "poziom"])
    m26 = pd.concat(matched_all)
    m26 = m26[(m26["fill"] > 0) & (m26.w2026 > 0)]
    r26 = (m26["fill"] / m26.w2026).groupby([m26.pas, m26.poziom]).median().rename("fill_wobec_2026").reset_index()
    ex = ex.merge(r26, on=["pas", "poziom"])
    ex.to_csv(OUT / "k4c_wg_poziomu.csv", index=False, encoding="utf-8-sig")
    print("\nwg poziomu\n", ex.round(3).to_string(index=False))

    # 4d
    d["w_lub_puste"] = d.poziom.isin(["W", ""])
    for name, keys, least in (("k4d_przejazdy", ["przejazd"], 1), ("k4d_odcinki_1km", ["przejazd", "km"], 50)):
        g = d.groupby(keys)
        lst = pd.DataFrame({"pikietaz": g.pikietaz.first(), "okna": g.size(), "chainage_od": g.chainage.min(), "chainage_do": g.chainage.max(),
                            "W_pct": 100 * g.poziom.apply(lambda s: (s == "W").mean()),
                            "puste_pct": 100 * g.poziom.apply(lambda s: (s == "").mean()), "W_i_puste_pct": 100 * g.w_lub_puste.mean()})
        lst["wiersze_bez_km"] = g.chainage.apply(lambda s: int(s.isna().sum()))
        lst = lst[lst.okna >= least].sort_values("W_i_puste_pct", ascending=False).head(10).reset_index()
        lst.to_csv(OUT / f"{name}.csv", index=False, encoding="utf-8-sig")
        print("\n" + name + "\n", lst.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
