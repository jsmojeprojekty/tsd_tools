"""N02 czesc B: wykresy (iloraz FWD/TSD od wskaznika selekcji i od udzialu waznych d0; mnoznik warunkowy). Interpreter z matplotlib."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

OUT = Path(r"C:\projects\narzedzia_tsd_fwd\dane_siec\A2_korekta\porownanie_P2026b_wewn")
BLUE, GREY, INK, INK2, BAND = "#257de0", "#8a8a8a", "#191919", "#666666", "#cde2f8"
MULT, LO, HI = 1.5895, 1.5101, 1.6571
rng = np.random.default_rng(20261216)

d = pd.read_csv(OUT / "B_pary.csv", encoding="utf-8-sig")
groups = [("wszystkie pary", d)] + [(g, s) for g, s in d.groupby("group")]


def binned(s, key):
    """Mediana ilorazu w przedziale z przedzialem 95% (losowanie sesji); przedzialy z co najmniej 30 parami."""
    rows = []
    for _, b in s.groupby(key):
        if len(b) < 30:
            continue
        parts = [g.iloraz.to_numpy() for _, g in b.groupby("session")]
        meds = [np.median(np.concatenate([parts[i] for i in rng.integers(0, len(parts), len(parts))])) for _ in range(400)]
        rows.append((b.x.median(), b.iloraz.median(), *np.percentile(meds, [2.5, 97.5])))
    return np.array(rows)


def grid(column, edges, xlabel, title, name, reference):
    fig, axes = plt.subplots(2, 3, figsize=(11, 7), dpi=150, sharex=True, sharey=True)
    for ax, (label, s) in zip(axes.ravel(), groups):
        s = s[np.isfinite(s[column])].copy()
        s["x"] = s[column]
        key = pd.cut(s.x, edges) if edges is not None else s.x.round(2)
        r = binned(s, s.assign(k=key).k)
        ax.vlines(r[:, 0], r[:, 2], r[:, 3], color=BLUE, lw=1.2, alpha=0.6)
        ax.plot(r[:, 0], r[:, 1], color=BLUE, lw=2, marker="o", ms=5)
        ax.axhline(MULT, color=INK, lw=0.8)
        if reference:                                          # hipoteza kompensacji: iloraz ~ 1/S, przez punkt (mediana S, mediana ilorazu)
            xx = np.linspace(r[:, 0].min(), r[:, 0].max(), 100)
            ax.plot(xx, s.iloraz.median() * s.x.median() / xx, color=GREY, lw=1.2, ls="--")
        ax.set_title(f"{label} (n = {len(s)}, sesji {s.session.nunique()})", fontsize=9, color=INK, loc="left")
        ax.grid(axis="y", color="#e6e6e6", lw=0.7)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        ax.tick_params(colors=INK2, labelsize=8)
    axes[0, 0].set_ylim(0.8, 2.6)
    for ax in axes[1]:
        ax.set_xlabel(xlabel, color=INK2, fontsize=9)
    for ax in axes[:, 0]:
        ax.set_ylabel("FWD / TSD (mediana)", color=INK2, fontsize=9)
    note = "niebieskie: mediana i przedział 95 %; czarna linia: mnożnik pakietu 1,5895"
    if reference:
        note += "; przerywana: tak wyglądałaby pełna kompensacja (nachylenie −1)"
    fig.suptitle(title, x=0.01, ha="left", fontsize=11, color=INK)
    fig.text(0.01, 0.01, note, fontsize=8.5, color=INK2)
    fig.tight_layout(rect=(0, 0.03, 1, 0.96))
    fig.savefig(OUT / name)
    plt.close(fig)


grid("S", [0, 0.8, 0.95, 1.05, 1.2, 1.4, 1.7, 2.2, 3.0, np.inf], "wskaźnik selekcji S", "Iloraz FWD/TSD od wskaźnika selekcji (5511 par mnożnika)",
     "B2_iloraz_od_S.png", True)
grid("udzial", None, "udział ważnych d0 w oknie", "Iloraz FWD/TSD od udziału ważnych d0 B_1510off (5511 par mnożnika)", "B2_iloraz_od_udzialu.png", False)

b = pd.read_csv(OUT / "B3_mnoznik_warunkowy.csv", encoding="utf-8-sig").dropna(subset=["mnoznik"])
fig, ax = plt.subplots(figsize=(10, 4.6), dpi=150)
y = np.arange(len(b))[::-1]
ax.axvspan(LO, HI, color=BAND, alpha=0.6, lw=0)
ax.axvline(MULT, color=INK, lw=0.9)
ax.hlines(y, b.lo, b.hi, color=BLUE, lw=2)
ax.plot(b.mnoznik, y, "o", color=BLUE, ms=7)
for yy, r in zip(y, b.itertuples()):
    ax.text(r.hi + 0.005, yy, f"{r.mnoznik:.3f}".replace(".", ",") + f"  (n = {r.par})", va="center", fontsize=8.5, color=INK2)
ax.set_yticks(y)
pl = lambda w: w.replace(".", ",").replace("udzial", "udział").replace("przewazenie", "przeważenie").replace("rozkladu", "rozkładu")
ax.set_yticklabels([pl(w) for w in b.wariant], fontsize=8.5, color=INK)
ax.set_xlim(1.48, 1.82)
ax.set_xlabel("mnożnik FWD/TSD (mediana, przedział 95 % z losowania sesji); pas i linia: pakiet 1,5895 [1,5101; 1,6571]", color=INK2, fontsize=9)
ax.set_title("Mnożnik w parach podobnych do warunków A2", fontsize=11, color=INK, loc="left")
for side in ("top", "right", "left"):
    ax.spines[side].set_visible(False)
ax.tick_params(colors=INK2)
fig.tight_layout()
fig.savefig(OUT / "B3_mnoznik_warunkowy.png")
print("zapisano 3 wykresy w", OUT)
