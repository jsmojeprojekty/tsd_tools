"""Pakiet metody `tsd_dsn` (np. P2026b): jeden plik odniesienia B_1510off dla wszystkich przejazdow, niezaleznie od kalibracji producenta.

Pakiet zbiera ustalone wartosci metody: plik odniesienia (nazwa, MD5), zestaw zer czujnikow (zestaw B z zerem 1,51 m = -388 urad),
beta D0 i zakres temperatury, mnoznik TSD->FWD z przedzialem, wartosc odniesienia mikroodcinkow z tolerancja i pola na wynik kontroli
wiosennej. Nie ma przelicznikow per przedzial kalibracji. Narzedzie kontroli wiosennej (iloraz FWD/TSD na mikroodcinkach) to osobne
zadanie; tu sa tylko jej pola i regula wyboru mnoznika sezonu.

Kontrola zestawu zer eksportu (z danych, nie z nazwy pliku rekalibracji): metoda P046b z bazy zrodlowej (zrodlo: C:\\projects\\sql_tsd_fwd,
bak\\b1510off_v4_import.py, funkcja zero_set_check, stan 2026-10-19; raport SQL rozdz. 16.5-16.6). Dla czujnikow bez 1,51 m:
reszta_k = (mediana nachylen eksportu B_1510off - mediana nachylen eksportu nominalnego tego samego przejazdu) - (zero_pakietu_k - zero_kandydata_k);
skladnik wspolny = mediana reszt; reszta rozniczkowa = reszta_k - skladnik wspolny. Zestaw nominalnego eksportu (znany zestaw) wybiera sie
sposrod kandydatow jako ten o najmniejszym max|reszta rozniczkowa|; zestaw zer eksportu uznaje sie za zgodny z pakietem, gdy ten maksimum
nie przekracza progu (15 um/m)."""

from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from ..common.config import ConfigError

CHANNELS = ("1510", "0910", "0610", "0460", "0310", "0210", "0110", "m200", "m300", "m450")   # czujniki nachylen: odleglosc od srodka kola [mm], m = z tylu (ujemna)
CHANNELS_NO_1510 = tuple(c for c in CHANNELS if c != "1510")
DECISIONS = ("w_tolerancji", "poza_tolerancja")


@dataclass
class MethodPackage:
    id: str
    reference_file_name: str
    reference_file_md5: str
    reference_file_path: str | None
    zero_sets: dict                    # {id: {kanal: zero_urad}} - znane zestawy producenta (kandydaci dla eksportu nominalnego)
    base_set: str                      # zestaw bazowy pakietu (B)
    zero_1510_urad: float              # zero czujnika 1,51 m w pakiecie (-388): czujnik "wylaczony"
    zero_check_max_diff_um_m: float
    beta_pct: float
    range_c: tuple
    multiplier: float
    multiplier_interval: tuple
    micro_reference: float
    micro_tolerance: float             # wzgledna (0,10 = +-10 %)
    spring_date: str | None = None
    spring_ratio: float | None = None
    spring_decision: str | None = None
    spring_season_multiplier: float | None = None
    zero_set: dict = field(default_factory=dict)      # zestaw pakietu: zestaw bazowy z zerem 1,51 m
    season: float = 0.0
    season_status: str = ""


def _need(d: dict, key: str, where: str):
    if d.get(key) is None:
        raise ConfigError(f"{where}.{key}: wymagane (pakiet metody nie ma wartosci domyslnych)")
    return d[key]


def _num(v, where: str, positive: bool = False) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError) as exc:
        raise ConfigError(f"{where}: oczekiwano liczby, jest {v!r}") from exc
    if not math.isfinite(x) or (positive and not x > 0):
        raise ConfigError(f"{where}: niepoprawna wartosc {v!r}")
    return x


def _zero_set(d, where: str) -> dict:
    if not isinstance(d, dict):
        raise ConfigError(f"{where}: oczekiwano mapy kanal: zero [urad]")
    keys = {str(k) for k in d}
    if keys != set(CHANNELS) or any(not isinstance(k, str) for k in d):
        raise ConfigError(f"{where}: kanaly musza byc dokladnie {list(CHANNELS)} i zapisane w cudzyslowie (np. \"0110\": 245.7) - "
                          f"podano {sorted(map(str, d))}")
    return {k: _num(v, f"{where}[{k}]") for k, v in d.items()}


_ALLOWED = {"id", "reference_file", "zero_sets", "base_set", "zero_1510_urad", "zero_check_max_diff_um_m", "beta_pct", "range_c",
            "multiplier", "multiplier_interval", "micro_reference", "micro_tolerance", "spring_check"}


def season_multiplier(multiplier: float, ratio: float | None, micro_reference: float, micro_tolerance: float):
    """Mnoznik sezonu: = mnoznik pakietu, chyba ze kontrola wiosenna wypadla poza tolerancja; wtedy mnoznik * iloraz / odniesienie.
    Zwraca (wartosc, status): bez_kontroli | w_tolerancji | poza_tolerancja."""
    if ratio is None:
        return multiplier, "bez_kontroli"
    if abs(ratio / micro_reference - 1.0) <= micro_tolerance + 1e-9:                 # granica wlacznie (margines na zaokraglenie liczb zmiennoprzecinkowych)
        return multiplier, "w_tolerancji"
    return multiplier * ratio / micro_reference, "poza_tolerancja"


def parse_package(data) -> MethodPackage:
    w = "method_package"
    if not isinstance(data, dict) or not data:
        raise ConfigError("method_package: wymagany pakiet metody (ID, plik odniesienia, zestaw zer, beta, mnoznik ...); "
                          "wzor: configs\\tsd_dsn_example.yaml")
    unknown = sorted(set(data) - _ALLOWED)
    if unknown:
        raise ConfigError(f"nieznane klucze w sekcji {w!r}: {unknown} (dozwolone: {sorted(_ALLOWED)})")
    pid = str(_need(data, "id", w)).strip()
    if not pid:
        raise ConfigError(f"{w}.id: puste")
    rf = _need(data, "reference_file", w)
    if not isinstance(rf, dict) or sorted(set(rf) - {"path"}) != ["md5", "name"]:
        raise ConfigError(f"{w}.reference_file: oczekiwano {{name, md5}} i opcjonalnie path (sciezka do kontroli MD5)")
    md5 = str(rf["md5"]).strip().lower()
    if not re.fullmatch(r"[0-9a-f]{32}", md5):
        raise ConfigError(f"{w}.reference_file.md5: oczekiwano 32 znakow szesnastkowych")
    zs_raw = _need(data, "zero_sets", w)
    if not isinstance(zs_raw, dict) or not zs_raw:
        raise ConfigError(f"{w}.zero_sets: oczekiwano mapy {{zestaw: {{kanal: zero}}}} (znane zestawy producenta, np. A, B, C)")
    zero_sets = {str(k): _zero_set(v, f"{w}.zero_sets.{k}") for k, v in zs_raw.items()}
    base = str(_need(data, "base_set", w))
    if base not in zero_sets:
        raise ConfigError(f"{w}.base_set: {base!r} nie wystepuje w zero_sets {sorted(zero_sets)}")
    z1510 = _num(_need(data, "zero_1510_urad", w), f"{w}.zero_1510_urad")
    rng = _need(data, "range_c", w)
    if not isinstance(rng, (list, tuple)) or len(rng) != 2 or not float(rng[0]) < float(rng[1]):
        raise ConfigError(f"{w}.range_c: oczekiwano [dolna, gorna] [C]")
    mi = _need(data, "multiplier_interval", w)
    if not isinstance(mi, (list, tuple)) or len(mi) != 2:
        raise ConfigError(f"{w}.multiplier_interval: oczekiwano [dolny, gorny]")
    mult = _num(_need(data, "multiplier", w), f"{w}.multiplier", True)
    lo, hi = _num(mi[0], f"{w}.multiplier_interval[0]", True), _num(mi[1], f"{w}.multiplier_interval[1]", True)
    if not lo <= mult <= hi:
        raise ConfigError(f"{w}.multiplier {mult} poza przedzialem [{lo}; {hi}]")
    micro_ref = _num(_need(data, "micro_reference", w), f"{w}.micro_reference", True)
    micro_tol = _num(_need(data, "micro_tolerance", w), f"{w}.micro_tolerance", True)
    sc = data.get("spring_check") or {}
    if not isinstance(sc, dict) or set(sc) - {"date", "ratio", "decision", "season_multiplier"}:
        raise ConfigError(f"{w}.spring_check: dozwolone pola date, ratio, decision, season_multiplier")
    ratio = None if sc.get("ratio") is None else _num(sc["ratio"], f"{w}.spring_check.ratio", True)
    if ratio is None and any(sc.get(k) is not None for k in ("date", "decision", "season_multiplier")):
        raise ConfigError(f"{w}.spring_check: data/decyzja/mnoznik sezonu bez ilorazu (ratio)")
    if ratio is not None and sc.get("date") is None:
        raise ConfigError(f"{w}.spring_check.date: wymagane, gdy podano iloraz kontroli wiosennej")
    decision = None if sc.get("decision") is None else str(sc["decision"])
    if decision is not None and decision not in DECISIONS:
        raise ConfigError(f"{w}.spring_check.decision: {decision!r}; dozwolone {list(DECISIONS)}")
    pkg = MethodPackage(
        id=pid, reference_file_name=str(_need(rf, "name", w + ".reference_file")).strip(), reference_file_md5=md5,
        reference_file_path=(str(rf["path"]) if rf.get("path") else None), zero_sets=zero_sets, base_set=base, zero_1510_urad=z1510,
        zero_check_max_diff_um_m=_num(_need(data, "zero_check_max_diff_um_m", w), f"{w}.zero_check_max_diff_um_m", True),
        beta_pct=_num(_need(data, "beta_pct", w), f"{w}.beta_pct", True), range_c=(float(rng[0]), float(rng[1])),
        multiplier=mult, multiplier_interval=(lo, hi), micro_reference=micro_ref, micro_tolerance=micro_tol,
        spring_date=(None if sc.get("date") is None else str(sc["date"])), spring_ratio=ratio, spring_decision=decision,
        spring_season_multiplier=(None if sc.get("season_multiplier") is None else _num(sc["season_multiplier"], f"{w}.spring_check.season_multiplier", True)))
    pkg.zero_set = {**zero_sets[base], "1510": z1510}
    pkg.season, pkg.season_status = season_multiplier(mult, ratio, micro_ref, micro_tol)
    if decision is not None and decision != pkg.season_status:
        raise ConfigError(f"{w}.spring_check.decision={decision!r}, a iloraz {ratio} wzgledem {micro_ref} +-{micro_tol:.0%} daje {pkg.season_status!r}")
    if pkg.spring_season_multiplier is not None and abs(pkg.spring_season_multiplier - pkg.season) > 1e-6:
        raise ConfigError(f"{w}.spring_check.season_multiplier={pkg.spring_season_multiplier}, a regula pakietu daje {pkg.season:.6f} "
                          "(mnoznik sezonu = mnoznik pakietu; poza tolerancja: mnoznik * iloraz / odniesienie)")
    return pkg


def md5_of_file(path, chunk: int = 1 << 24) -> str:
    h = hashlib.md5()
    with Path(path).open("rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def verify_reference_file(pkg: MethodPackage, base_dir) -> bool | None:
    """True/False: MD5 pliku pod `reference_file.path` zgodny / niezgodny z pakietem; None: sciezki nie podano (nie sprawdzano)."""
    if not pkg.reference_file_path:
        return None
    from ..common.config import resolve_path
    p = resolve_path(pkg.reference_file_path, base_dir)
    if not p.is_file():
        raise ConfigError(f"method_package.reference_file.path: brak pliku {p}")
    return md5_of_file(p) == pkg.reference_file_md5


def zero_set_check(run_b, run_nominal, pkg: MethodPackage) -> dict:
    """Kontrola zestawu zer eksportu B_1510off wzgledem pakietu, z danych (patrz opis modulu). `run_b` i `run_nominal` to TsdRun tego
    samego przejazdu (eksport B_1510off i nominalny); do kontroli sluza mediany nachylen czujnikow bez 1,51 m."""
    med_b, med_n = {}, {}
    for ch in CHANNELS_NO_1510:
        col = f"slope_{ch}"
        for run, store in ((run_b, med_b), (run_nominal, med_n)):
            v = run.data[col].to_numpy(float) if col in run.data else np.array([])
            v = v[np.isfinite(v)]
            if v.size == 0:
                raise ValueError(f"brak wartosci nachylenia {ch} w {Path(run.source).name} - nie da sie sprawdzic zestawu zer")
            store[ch] = float(np.median(v))
    per_set = {}
    for sid, cand in pkg.zero_sets.items():
        res = {ch: (med_b[ch] - med_n[ch]) - (pkg.zero_set[ch] - cand[ch]) for ch in CHANNELS_NO_1510}
        common = float(np.median(list(res.values())))
        diff = {ch: res[ch] - common for ch in CHANNELS_NO_1510}
        per_set[sid] = {"common_offset": common, "max_abs_diff": max(abs(v) for v in diff.values()), "diff": diff}
    best = min(per_set, key=lambda s: per_set[s]["max_abs_diff"])
    mx = per_set[best]["max_abs_diff"]
    ok = mx <= pkg.zero_check_max_diff_um_m
    near = sorted(s for s, v in per_set.items() if v["max_abs_diff"] <= pkg.zero_check_max_diff_um_m)
    return {"ok": bool(ok), "nominal_set_found": best if ok else None, "best_candidate": best, "max_abs_diff_um_m": mx,
            "common_offset_um_m": per_set[best]["common_offset"], "threshold_um_m": pkg.zero_check_max_diff_um_m,
            "candidates_within_threshold": near, "per_candidate_max_abs_diff": {s: v["max_abs_diff"] for s, v in per_set.items()},
            "diff_um_m": per_set[best]["diff"]}


def reference_name_matches(pkg: MethodPackage, header_value: str) -> bool:
    """Nazwa pliku z 'Re-calibrationfile' (bez katalogu, bez wielkosci liter) = nazwa pliku odniesienia pakietu. To tylko informacja:
    o zgodnosci zestawu zer rozstrzyga kontrola z danych."""
    name = re.split(r"[\\/]", str(header_value).strip())[-1].lower()
    return name == pkg.reference_file_name.lower()


def package_meta(pkg: MethodPackage, md5_verified: bool | None) -> dict:
    return {"id": pkg.id, "reference_file": {"name": pkg.reference_file_name, "md5": pkg.reference_file_md5, "md5_verified_against_file": md5_verified},
            "base_set": pkg.base_set, "zero_1510_urad": pkg.zero_1510_urad, "zero_set": pkg.zero_set,
            "zero_check_max_diff_um_m": pkg.zero_check_max_diff_um_m, "beta_pct": pkg.beta_pct, "range_c": list(pkg.range_c),
            "multiplier": pkg.multiplier, "multiplier_interval": list(pkg.multiplier_interval),
            "micro_reference": pkg.micro_reference, "micro_tolerance": pkg.micro_tolerance,
            "spring_check": {"date": pkg.spring_date, "ratio": pkg.spring_ratio, "decision": pkg.spring_decision,
                             "season_multiplier": pkg.season, "status": pkg.season_status}}


def xml_comment_lines(pkg: MethodPackage, label: str | None, version: str) -> list:
    """Linie komentarza XML z deklarowana niepewnoscia pakietu (format H p. 4.2 nie ma pol metadanych; po dostarczeniu UC_Schema.xsd
    do rozstrzygniecia, czy sa na to pola). Bez podwojnych myslnikow (niedozwolone w komentarzu XML)."""
    lo, hi = pkg.multiplier_interval
    lines = [f"tsd_dsn {version}; pakiet metody {pkg.id}; plik odniesienia {pkg.reference_file_name} (MD5 {pkg.reference_file_md5})",
             f"skala FWD: mnoznik {pkg.season:.5g} (przedzial pakietu [{lo:.5g}; {hi:.5g}]; kontrola wiosenna: {pkg.season_status}); "
             f"odniesienie mikroodcinkow {pkg.micro_reference:.4g} +-{pkg.micro_tolerance:.0%}",
             f"korekta temperaturowa D0: beta {pkg.beta_pct:.5g} %/C w zakresie {pkg.range_c[0]:g}-{pkg.range_c[1]:g} C, temperatura odniesienia 20 C"]
    if label:
        lines.insert(0, f"OZNACZENIE: {label}")
    return [re.sub(r"-{2,}", "-", ln) for ln in lines]
