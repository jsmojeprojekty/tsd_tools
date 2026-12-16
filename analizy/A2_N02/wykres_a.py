"""N02 czesc A: iloraz D0 FWD P2026b / wydanie po kilometrach przejazdu (wszystkie przejazdy). Uruchamiac interpreterem z matplotlib."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

OUT = Path(r"C:\projects\narzedzia_tsd_fwd\dane_siec\A2_korekta\porownanie_P2026b_wewn")
BLUE, GREY, INK, INK2 = "#257de0", "#b9b9b9", "#191919", "#666666"

d = pd.read_csv(OUT / "iloraz_per_km.csv", encoding="utf-8-sig").dropna(subset=["p26b_do_wyd"])
fig, ax = plt.subplots(figsize=(11, 5.2), dpi=150)
for _, g in d.groupby("przejazd"):
    g = g.set_index("km").p26b_do_wyd.reindex(range(int(g.km.min()), int(g.km.max()) + 1))       # przerwy zostaja przerwami
    ax.plot(g.index + 0.5, g.values, color=GREY, lw=0.8, alpha=0.8)
m = d.groupby("km").p26b_do_wyd.agg(["median", "size"])
m = m[m["size"] >= 5]["median"].reindex(range(int(m.index.min()), int(m.index.max()) + 1))
ax.plot(m.index + 0.5, m.values, color=BLUE, lw=2.2, label="mediana przejazdów (km z co najmniej 5 przejazdami)")
ax.plot([], [], color=GREY, lw=0.8, label="pojedyncze przejazdy")
ax.axhline(1.0, color=INK, lw=1)
ax.text(0.2, 1.015, "1,0 = jak w wydaniu", color=INK2, fontsize=9, va="bottom")
ax.set_ylim(0, max(1.15, d.p26b_do_wyd.quantile(0.995) * 1.05))
ax.set_xlim(0, d.km.max() + 1)
ax.set_xlabel("kilometr przejazdu (od początku przejazdu)", color=INK2)
ax.set_ylabel("D0 FWD: P2026b / wydanie", color=INK2)
ax.set_title("A2, 28 przejazdów: D0 FWD z P2026b względem wydania (mediana na 1 km)\nPORÓWNANIE WEWNĘTRZNE — NIE DO WYDANIA", color=INK, fontsize=11, loc="left")
ax.grid(axis="y", color="#e6e6e6", lw=0.7)
for side in ("top", "right"):
    ax.spines[side].set_visible(False)
ax.tick_params(colors=INK2)
ax.legend(frameon=False, loc="upper right", fontsize=9, labelcolor=INK2)
fig.tight_layout()
fig.savefig(OUT / "iloraz_D0_FWD_per_km.png")
print("zapisano", OUT / "iloraz_D0_FWD_per_km.png", "max iloraz", round(d.p26b_do_wyd.max(), 2), "km", int(d.km.max()))
