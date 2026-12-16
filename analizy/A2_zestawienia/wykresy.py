"""Charts for the team: release 2026 against P2026b on the A2 main carriageways. Reads the CSV files of statystyki.py.

Run with an interpreter with matplotlib.
"""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

OUT = Path(r"C:\projects\narzedzia_tsd_fwd\dane_siec\A2_korekta\prezentacja_2026_P2026b")
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
OLD, NEW = "#eb6834", "#2a78d6"          # release 2026, P2026b: the same everywhere
NAMES = ("wydanie 2026", "P2026b")
MARK = "PORÓWNANIE WEWNĘTRZNE — NIE DO WYDANIA"
SLIDES = "--slajdy" in sys.argv       # variant for slajdy.py: no figure titles, size = the place on the slide, larger text
# file name prefix -> (width, height [inch], text scale)
SLIDE_SIZE = {"0_": (12.3, 5.3, 1.2), "1_": (9.1, 5.95, 1.15), "2_": (12.3, 5.8, 1.1), "3_": (12.3, 5.8, 1.05),
              "4_": (12.3, 5.3, 1.2), "5_": (9.1, 5.95, 1.15)}
CARRIAGEWAYS = {"jezdnia prawa": ("JP", ["pas prawy", "pas lewy", "pas 3"]), "jezdnia lewa": ("JL", ["pas prawy", "pas lewy", "pas 3"])}


def style(ax, grid="y"):
    ax.grid(axis=grid, color=GRID, lw=0.7)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.tick_params(colors=INK2, labelsize=9)


def finish(fig, name, title, note, bottom=0.0):
    if SLIDES:
        width, height, scale = SLIDE_SIZE[name[:2]]
        fig.set_size_inches(width, height)
        for text in fig.findobj(matplotlib.text.Text):
            text.set_fontsize(text.get_fontsize() * scale)
        fig.tight_layout(rect=(0, bottom / height, 1, 1 - 0.34 / height))
        (OUT / "slajdy_png").mkdir(exist_ok=True)
        fig.savefig(OUT / "slajdy_png" / name, dpi=170)
        plt.close(fig)
        return
    h = fig.get_figheight()
    fig.text(0.012, 1 - 0.14 / h, title, color=INK, fontsize=13, ha="left", va="top")
    fig.text(0.012, 1 - 0.44 / h, f"{note}   |   {MARK}", color=INK2, fontsize=9, ha="left", va="top")
    fig.tight_layout(rect=(0, bottom / h, 1, 1 - 0.72 / h))
    fig.savefig(OUT / name, dpi=150)
    plt.close(fig)
    print("zapisano", name)


def handles():
    return [plt.Line2D([], [], color=c, lw=2.4, label=n) for c, n in zip((OLD, NEW), NAMES)]


def legend(fig):
    fig.legend(handles=handles(), loc="upper right", bbox_to_anchor=(0.99, 1 - 0.12 / fig.get_figheight()), ncol=2, frameon=False,
               fontsize=10, labelcolor=INK2)


def profile(d, steps, jezdnia, code, lanes, quantity, label, ymax):
    fig, axes = plt.subplots(3, 1, figsize=(13, 9), sharex=True, sharey=True)
    for ax, pas in zip(axes, lanes):
        g = d[(d.jezdnia == jezdnia) & (d.pas == pas)].assign(seg=lambda x: np.floor(x.km))
        for col, colour in ((f"{quantity}_wyd", OLD), (f"{quantity}_new", NEW)):
            k = g.groupby("seg")[col]
            q = pd.DataFrame({"med": k.median(), "lo": k.quantile(.25), "hi": k.quantile(.75), "n": k.count()})
            q = q[q.n >= 50].reindex(np.arange(g.seg.min(), g.seg.max() + 1))          # gaps stay gaps
            ax.fill_between(q.index + 0.5, q.lo, q.hi, color=colour, alpha=0.18, lw=0)
            ax.plot(q.index + 0.5, q.med, color=colour, lw=1.6)
        for km in steps[(steps.jezdnia == jezdnia) & (steps.pas == pas)].km:
            ax.axvline(km, color="#9a9a9a", lw=0.9, ls=(0, (2, 3)), zorder=0)
        ax.set_title(pas, loc="left", color=INK, fontsize=10)
        ax.set_ylabel(f"{label} [µm]", color=INK2, fontsize=9)
        style(ax)
    axes[0].set_ylim(0, ymax)
    axes[0].set_xlim(d.km.min(), d.km.max())
    axes[2].set_xlabel("pikietaż drogowy [km]", color=INK2)
    legend(fig)
    finish(fig, f"1_profil_{quantity}_{code}.png", f"A2, {jezdnia}: {label} wzdłuż drogi", "linia: mediana 1 km; pasmo: połowa wyników (P25–P75); pionowe kropkowane: zmiana przejazdu")


def distribution(d, jezdnia, code, lanes):
    fig, axes = plt.subplots(3, 2, figsize=(13, 9.5), sharex=True)
    bins = np.arange(0, 310, 10)
    for row, pas in zip(axes, lanes):
        g = d[(d.jezdnia == jezdnia) & (d.pas == pas)].dropna(subset=["D0_wyd", "D0_new"])
        for col, colour in (("D0_wyd", OLD), ("D0_new", NEW)):
            v = np.sort(g[col].to_numpy())
            share = 100 * np.histogram(np.clip(v, 0, bins[-1] - 1), bins)[0] / len(v)
            row[0].stairs(share, bins, color=colour, lw=1.6, fill=True, alpha=0.18)
            row[0].stairs(share, bins, color=colour, lw=1.6)
            row[0].axvline(np.median(v), color=colour, lw=1.2, ls=(0, (4, 3)))
            row[1].plot(v, 100 * np.arange(1, len(v) + 1) / len(v), color=colour, lw=2)
            p85 = np.quantile(v, .85)
            row[1].plot(p85, 85, "o", color=colour, ms=6, mec="white", mew=1.2)
            row[1].annotate(f"P85 = {p85:.0f}", (p85, 85), xytext=(8, -12), textcoords="offset points", fontsize=8.5, color=INK2)
        row[0].set_title(f"{pas}: rozkład (przerywana = mediana)", loc="left", color=INK, fontsize=10)
        row[1].set_title(f"{pas}: rozkład skumulowany", loc="left", color=INK, fontsize=10)
        row[0].set_ylabel("% odcinków 10 m", color=INK2, fontsize=9)
        row[1].set_ylabel("% odcinków ≤ D0", color=INK2, fontsize=9)
        row[1].set_ylim(0, 101)
        for ax in row:
            style(ax)
    axes[0, 0].set_xlim(0, 300)
    for ax in axes[2]:
        ax.set_xlabel("D0 FWD [µm] (ostatni przedział: 290 i więcej)" if ax is axes[2, 0] else "D0 FWD [µm]", color=INK2)
    legend(fig)
    finish(fig, f"2_rozklad_D0_{code}.png", f"A2, {jezdnia}: rozkład D0 FWD", "odcinki 10 m z wartością w obu wersjach")


def agreement(k, jezdnia, code, lanes):
    fig, axes = plt.subplots(2, 3, figsize=(13, 9.4), sharex="row", sharey="row")
    for row, quantity, label in zip(axes, ("D0", "SCI300"), ("D0 FWD", "SCI300 FWD")):
        for ax, pas in zip(row, lanes):
            g = k[(k.jezdnia == jezdnia) & (k.pas == pas) & (k.wielkosc == quantity)]
            top_w, top_n = g.wyd >= g.wyd.quantile(.9), g.new >= g.new.quantile(.9)
            both = top_w & top_n
            ax.scatter(g.wyd[~(top_w | top_n)], g.new[~(top_w | top_n)], s=16, color="#b9b9b9", lw=0)
            ax.scatter(g.wyd[top_w & ~top_n], g.new[top_w & ~top_n], s=30, color=OLD, lw=0)
            ax.scatter(g.wyd[top_n & ~top_w], g.new[top_n & ~top_w], s=30, color=NEW, lw=0)
            ax.scatter(g.wyd[both], g.new[both], s=34, color=INK, lw=0)
            rho = g.wyd.rank().corr(g.new.rank())
            ax.set_title(f"{label}, {pas}\nkorelacja rang {rho:.2f}\nwspólne z 10% najsłabszych: {int(both.sum())} z {int(top_w.sum())} km",
                         loc="left", color=INK, fontsize=9.5)
            style(ax, "both")
        lim = np.quantile(k[(k.jezdnia == jezdnia) & (k.wielkosc == quantity)][["wyd", "new"]].to_numpy(), 1.0) * 1.05
        for ax in row:
            ax.set_xlim(0, lim)
            ax.set_ylim(0, lim)
            ax.plot([0, lim], [0, lim], color=INK2, lw=0.8)
        row[0].set_ylabel(f"P2026b: {label} [µm]", color=INK2, fontsize=9)
    for ax in axes[1]:
        ax.set_xlabel("wydanie 2026 [µm]", color=INK2, fontsize=9)
    for ax in axes[0]:
        ax.set_xlabel("wydanie 2026 [µm]", color=INK2, fontsize=9)
    h = [plt.Line2D([], [], marker="o", ls="", color=c, label=t) for c, t in
         ((INK, "najsłabsze 10% w obu wersjach"), (OLD, "tylko w wydaniu"), (NEW, "tylko w P2026b"), ("#b9b9b9", "pozostałe km"))]
    fig.legend(handles=h, loc="lower center", bbox_to_anchor=(0.5, 0.005), ncol=4, frameon=False, fontsize=9, labelcolor=INK2)
    finish(fig, f"3_najslabsze_km_{code}.png", f"A2, {jezdnia}: czy obie wersje wskazują te same słabe miejsca?",
           "punkt = mediana 1 km; linia ukośna = równe wartości", bottom=0.4)


def boxes(d, jezdnia, code, lanes):
    fig, axes = plt.subplots(1, 3, figsize=(13, 5.2))
    for ax, quantity in zip(axes, ("D0", "D300", "SCI300")):
        for i, pas in enumerate(lanes):
            g = d[(d.jezdnia == jezdnia) & (d.pas == pas)].dropna(subset=[f"{quantity}_wyd", f"{quantity}_new"])
            for off, col, colour in ((-0.18, f"{quantity}_wyd", OLD), (0.18, f"{quantity}_new", NEW)):
                q = g[col].quantile([.05, .25, .5, .75, .95]).to_numpy()
                ax.plot([i + off] * 2, q[[0, 4]], color=colour, lw=1.2)
                ax.add_patch(plt.Rectangle((i + off - 0.14, q[1]), 0.28, q[3] - q[1], facecolor=colour, alpha=0.35, edgecolor=colour))
                ax.plot([i + off - 0.14, i + off + 0.14], [q[2]] * 2, color=colour, lw=2.6)
                ax.annotate(f"{q[2]:.0f}", (i + off, q[4]), xytext=(0, 3), textcoords="offset points", ha="center", fontsize=8.5, color=INK2)
        ax.set_xticks(range(3), lanes)
        ax.set_xlim(-0.55, 2.55)
        ax.autoscale(axis="y")
        ax.set_ylim(0, ax.get_ylim()[1] * 1.05)
        ax.set_title(f"{quantity} FWD [µm]", loc="left", color=INK, fontsize=10)
        style(ax)
    legend(fig)
    finish(fig, f"4_pasy_D0_D300_SCI300_{code}.png", f"A2, {jezdnia}: porównanie pasów",
           "kreska = mediana (liczba nad wąsem), prostokąt P25–P75, wąsy P5–P95; D300 i SCI300 niezweryfikowane")


def boundary_steps(steps):
    g = steps.assign(o=steps["skok wydanie [%]"].abs(), n=steps["skok P2026b [%]"].abs()).sort_values("o").reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(13, 6.4))
    for y, r in g.iterrows():
        ax.plot([r.n, r.o], [y, y], color="#c9c9c9", lw=1.4, zorder=1)
    ax.scatter(g.o, g.index, color=OLD, s=64, zorder=2)
    ax.scatter(g.n, g.index, color=NEW, s=64, zorder=3)
    for value, colour, level in ((g.o.median(), OLD, 0.15), (g.n.median(), NEW, -0.55)):
        ax.axvline(value, color=colour, lw=1.2, ls=(0, (4, 3)))
        ax.annotate(f"mediana {value:.0f} %", (value, len(g) + level), xytext=(4, 0), textcoords="offset points", fontsize=9, color=INK2)
    ax.set_yticks(g.index, [f"{'JP' if r.jezdnia == 'jezdnia prawa' else 'JL'} {r.pas}, km {r.km:.1f}" for r in g.itertuples()])
    ax.set_xlim(0, g[["o", "n"]].to_numpy().max() * 1.08)
    ax.set_ylim(-0.6, len(g) + 0.7)
    ax.set_xlabel("skok mediany D0 FWD na zmianie przejazdu [%, wartość bezwzględna]", color=INK2)
    style(ax, "x")
    legend(fig)
    finish(fig, "5_skoki_na_granicach_przejazdow.png", "A2: jak bardzo wynik zmienia się, gdy zaczyna się inny przejazd?",
           "mediana 2 km przed i 2 km za miejscem zmiany przejazdu; skok obejmuje też rzeczywiste zmiany nawierzchni (te same w obu wersjach)")


def overview(d):
    lanes = [(j, p) for j, (_, ps) in CARRIAGEWAYS.items() for p in ps]
    labels = [f"{CARRIAGEWAYS[j][0]} {p}" for j, p in lanes]
    fig, axes = plt.subplots(1, 3, figsize=(13, 5.2), sharey=True)
    for ax, quantity in zip(axes, ("D0", "D300", "SCI300")):
        for i, (j, p) in enumerate(lanes):
            g = d[(d.jezdnia == j) & (d.pas == p)].dropna(subset=[f"{quantity}_wyd", f"{quantity}_new"])
            a, b = g[f"{quantity}_wyd"].median(), g[f"{quantity}_new"].median()
            y = len(lanes) - 1 - i
            ax.annotate("", (b, y), (a, y), arrowprops={"arrowstyle": "-|>", "color": "#9a9a9a", "lw": 1.4, "shrinkA": 6, "shrinkB": 6})
            ax.plot(a, y, "o", color=OLD, ms=9)
            ax.plot(b, y, "o", color=NEW, ms=9)
            ax.annotate(f"{100 * (b / a - 1):+.0f} %", ((a + b) / 2, y), xytext=(0, 6), textcoords="offset points", ha="center", fontsize=9, color=INK)
        ax.set_yticks(range(len(lanes)), labels[::-1])
        ax.set_title(f"{quantity} FWD [µm], mediana", loc="left", color=INK, fontsize=10)
        ax.set_xlim(0, ax.get_xlim()[1] * 1.08)
        style(ax, "x")
    legend(fig)
    finish(fig, "0_przeglad_mediany.png", "A2: co się zmienia po przejściu z wydania 2026 na P2026b", "JP = jezdnia prawa, JL = jezdnia lewa")


def main():
    d = pd.read_csv(OUT / "dane_10m.csv", encoding="utf-8-sig")
    k = pd.read_csv(OUT / "odcinki_1km.csv", encoding="utf-8-sig")
    steps = pd.read_csv(OUT / "granice_przejazdow.csv", encoding="utf-8-sig")
    overview(d)
    boundary_steps(steps)
    for jezdnia, (code, lanes) in CARRIAGEWAYS.items():
        profile(d, steps, jezdnia, code, lanes, "D0", "D0 FWD", 300)
        profile(d, steps, jezdnia, code, lanes, "SCI300", "SCI300 FWD", 70)
        distribution(d, jezdnia, code, lanes)
        agreement(k, jezdnia, code, lanes)
        boxes(d, jezdnia, code, lanes)


if __name__ == "__main__":
    main()
