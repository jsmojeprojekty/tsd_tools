"""N03 4c: 5 km medians of D0 FWD on the right lanes - 2025 release, 2026 release, P2026b_fill. Run with an interpreter with matplotlib."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

OUT = Path(r"C:\projects\narzedzia_tsd_fwd\dane_siec\A2_korekta\porownanie_P2026b_fill_wewn")
INK, INK2 = "#191919", "#666666"
SERIES = (("wydanie 2026", "#eb6834"), ("P2026b_fill", "#1baf7a"), ("wydanie 2025", "#2a78d6"))
MIN_N = 100          # at least 100 rows of 10 m (1 km of data) in a 5 km segment

d = pd.read_csv(OUT / "k4c_mediany_5km.csv", encoding="utf-8-sig")
d = d[d.n >= MIN_N]
fig, axes = plt.subplots(2, 1, figsize=(11, 7.4), dpi=150, sharex=True, sharey=True)
for ax, lane in zip(axes, ("jppp", "jlpp")):
    for label, colour in SERIES:
        g = d[(d.pas == lane) & (d.seria == label)].set_index("km_od").mediana
        g = g.reindex(range(int(g.index.min()), int(g.index.max()) + 1, 5))          # gaps stay gaps
        ax.plot(g.index + 2.5, g.values, color=colour, lw=2, marker="o", ms=4, label=label)
        ax.annotate(label, (g.index[-1] + 2.5, g.values[-1]), xytext=(6, {"P2026b_fill": 4, "wydanie 2025": -4}.get(label, 0)), textcoords="offset points", color=INK2, fontsize=8.5, va="center")
    ax.set_title(f"pas {lane}", color=INK, fontsize=10, loc="left")
    ax.set_ylabel("D0 FWD [µm], mediana 5 km", color=INK2)
    ax.grid(axis="y", color="#e6e6e6", lw=0.7)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.tick_params(colors=INK2)
axes[0].set_ylim(0, d.mediana.max() * 1.22)
axes[0].set_xlim(d.km_od.min(), d.km_od.max() + 15)
axes[0].legend(frameon=False, ncol=3, loc="upper right", fontsize=9, labelcolor=INK2)
axes[1].set_xlabel("pikietaż drogowy [km]", color=INK2)
fig.suptitle("A2, pasy prawe: D0 FWD, wydanie 2025, wydanie 2026 i P2026b z wypełnieniem okien\nPORÓWNANIE WEWNĘTRZNE — NIE DO WYDANIA",
             color=INK, fontsize=11, x=0.01, ha="left")
fig.tight_layout()
fig.savefig(OUT / "k4c_mediany_5km.png")
print("saved", OUT / "k4c_mediany_5km.png")
