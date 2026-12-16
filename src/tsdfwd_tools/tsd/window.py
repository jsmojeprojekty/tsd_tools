"""Mediany w oknie wzdluz przejazdu (+-5 m, dopuszczalnie 10 m) i agregacja do 50/100 m.

zrodlo: C:\\projects\\sql_tsd_fwd\\bak\\e2a_autc_1b.py (window_medians: |s - s_punkt| <= half, przedzial domkniety),
e2b2_values.py (mediana CALEK w oknie, nie calka z mediany; MIN_WINDOW_N), e1_sref.py (biny = floor(s/10 m)), stan c67f7fe /
2026-10-19. GoF >= 0,5 jest ATRYBUTEM okna (udzial i mediana), nie filtrem wiersza (raport 6.2). Wspolrzedna: pikietaz pliku
(chainage_m) albo wspolrzedna korytarza, gdy dostarczona (kolumna `s_corridor_m`)."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from .constants import GOF_MIN


def _stats(sub: pd.DataFrame, value_cols, d0_col: str, gof_col: str, gof_min: float, min_rows: int) -> dict:
    d0 = sub[d0_col].to_numpy(float)
    n_valid = int((np.isfinite(d0) & (d0 > 0)).sum())
    gof = sub[gof_col].to_numpy(float)
    gfin = np.isfinite(gof)
    row = {"n_rows": int(len(sub)), "n_valid_d0": n_valid,
           "gof_share_ge05": float(np.mean(gof[gfin] >= gof_min)) if gfin.any() else float("nan"),
           "gof_median": float(np.nanmedian(gof)) if gfin.any() else float("nan")}
    ok = n_valid >= min_rows
    for c in value_cols:
        v = sub[c].to_numpy(float)
        row[c] = float(np.nanmedian(v)) if ok and np.isfinite(v).any() else float("nan")
    row["window_ok"] = bool(ok)
    return row


FILL_FULL, FILL_SPARSE, FILL_WIDE, FILL_EMPTY = "P", "R", "W", ""


def select_window(pos, valid, center: float, half_m: float, min_rows: int, fill=None,
                  closed_right: bool = True) -> tuple[np.ndarray, str]:
    """Wiersze okna i poziom wypelnienia (wspolne dla XML i xlsx). `pos` rosnaco; `valid` = wazne d0 (> 0, nie odrzucone przez Hampla).
    Okno standardowe: [center - half_m, center + half_m] (closed_right=False: bez prawego konca). Poziomy:
    P: >= min_rows waznych w oknie standardowym -> wszystkie jego wiersze (jak bez wypelniania);
    R: min_rows_sparse .. min_rows-1 waznych -> tylko wazne wiersze okna standardowego;
    W: 0 waznych w oknie standardowym i >= min_rows_wide waznych w oknie +-wide_half_m -> tylko wazne wiersze okna szerokiego;
    "": okno puste (zwracane wiersze okna standardowego). `fill` None lub enabled=False: tylko P albo ""."""
    def span(half):
        lo = np.searchsorted(pos, center - half, side="left")
        hi = np.searchsorted(pos, center + half, side="right" if closed_right else "left")
        return np.arange(lo, hi)

    std = span(half_m)
    good = std[valid[std]]
    if len(good) >= min_rows:
        return std, FILL_FULL
    if fill is None or not fill.enabled:
        return std, FILL_EMPTY
    if len(good) >= fill.min_rows_sparse:
        return good, FILL_SPARSE
    if len(good) == 0:
        wide = span(fill.wide_half_m)
        wide = wide[valid[wide]]
        if len(wide) >= fill.min_rows_wide:
            return wide, FILL_WIDE
    return std, FILL_EMPTY


def window_medians(df: pd.DataFrame, centers, half_m: float, value_cols, pos_col: str = "chainage_m",
                   d0_col: str = "d0_20", gof_col: str = "gof", gof_min: float = GOF_MIN, min_rows: int = 3,
                   fill=None) -> pd.DataFrame:
    """Dla kazdego srodka okna: mediany kolumn `value_cols` z wierszy |pos - srodek| <= half_m (domkniete), liczba wierszy,
    liczba wierszy z waznym d0, udzial GoF >= gof_min i mediana GoF. Mediany puste (NaN), gdy waznych d0 < min_rows.
    Z `fill.enabled` okna rzadkie i puste sa wypelniane wg `select_window` (kolumny `fill`, `n_used`); n_rows i n_valid_d0
    dotycza zawsze okna standardowego, a mediany i GoF - wierszy uzytych."""
    pos = df[pos_col].to_numpy(float)
    order = np.argsort(pos, kind="stable")
    d = df.iloc[order].reset_index(drop=True)
    pos = d[pos_col].to_numpy(float)
    d0 = d[d0_col].to_numpy(float)
    valid = np.isfinite(d0) & (d0 > 0)
    filling = fill is not None and fill.enabled
    rows = []
    for c in np.asarray(centers, float):
        idx, level = select_window(pos, valid, c, half_m, min_rows, fill)
        filled = level in (FILL_SPARSE, FILL_WIDE)
        row = {"center_m": float(c)}
        row.update(_stats(d.iloc[idx], value_cols, d0_col, gof_col, gof_min, 1 if filled else min_rows))
        if filling:
            if filled:                                            # liczniki wierszy: zawsze okno standardowe
                lo = np.searchsorted(pos, c - half_m, side="left")
                hi = np.searchsorted(pos, c + half_m, side="right")
                row["n_rows"], row["n_valid_d0"] = int(hi - lo), int(valid[lo:hi].sum())
            row["fill"] = level
            row["n_used"] = len(idx) if level else 0
        rows.append(row)
    return pd.DataFrame(rows)


def aggregate_bins(df: pd.DataFrame, step_m: float, value_cols, pos_col: str = "chainage_m", d0_col: str = "d0_20",
                   gof_col: str = "gof", gof_min: float = GOF_MIN, min_rows: int = 3) -> pd.DataFrame:
    """Agregacja do przedzialow [k*step, (k+1)*step): bin = floor(pos/step); mediany jak w oknie."""
    pos = df[pos_col].to_numpy(float)
    ok = np.isfinite(pos)
    d = df[ok]
    bin_id = np.floor(d[pos_col].to_numpy(float) / step_m).astype(int)
    rows = []
    for b in np.unique(bin_id):
        sub = d[bin_id == b]
        row = {"bin_id": int(b), "s_from_m": float(b * step_m), "s_to_m": float((b + 1) * step_m)}
        row.update(_stats(sub, value_cols, d0_col, gof_col, gof_min, min_rows))
        rows.append(row)
    return pd.DataFrame(rows)
