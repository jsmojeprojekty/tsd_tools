"""tsd_dsn: dla kazdego przejazdu TSD z katalogu (B_1510off) -> probki pirometru z pliku -> N2 (temperatura warstwy 12 cm) -> N3 -> XML DSN.

To nakladka na N2 i N3 (bez nowych metod obliczen). Nowe sa tylko: dobor probek temperatury z pliku TSD, tabela przejazdow z danymi opisowymi
odcinka (bez wartosci domyslnych) i zapis wynikow per przejazd. Przejazd z bledem (np. eksport nominalny, brak wpisu w tabeli, brak pogody) nie
przerywa pozostalych; powod jest w `batch_summary.csv`.

Zalozenia do potwierdzenia: kolumna 'GPS time' jest w UTC (konfiguracja: temperature.gps_time_basis); temperatura warstwy jest liczona dla probek
co `sample_m` (mediana pirometru w oknie +-`window_m`) i interpolowana liniowo wzdluz pikietazu przez N3."""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from .. import __version__
from ..common.config import ConfigError, resolve_path
from ..common.config_dsn import DsnConfig
from ..common.config_n2 import build_n2_config
from ..common.config_n3 import build_n3_config
from ..layer_temp.meteo import MeteoError
from ..layer_temp.pipeline import run_n2
from ..tsd.flags import TsdFlag
from ..tsd.fwd_scale import fwd_factor
from ..tsd.io import read_b1510off
from ..tsd.pipeline import run_n3
from .package import (package_meta, reference_name_matches, verify_reference_file, xml_comment_lines,
                      zero_set_check)

log = logging.getLogger(__name__)

REQUIRED_TRIP_COLS = ("plik", "kod_oddz", "rok", "droga", "jezdnia", "pas", "km_start")
CAUGHT = (ConfigError, FileNotFoundError, ValueError, KeyError, RuntimeError, MeteoError)


def _key(name: str) -> str:
    return name.split(".")[0].strip().lower()


def find_files(cfg: DsnConfig) -> list[Path]:
    i = cfg.input
    if i.tsd_files:
        files = [resolve_path(f, cfg.base_dir) for f in i.tsd_files]
    else:
        d = resolve_path(i.tsd_dir, cfg.base_dir)
        if not d.is_dir():
            raise FileNotFoundError(f"brak katalogu z przejazdami: {d}")
        files = sorted({p for pat in i.patterns for p in d.glob(pat) if not p.name.startswith("~$")})
    if not files:
        raise ConfigError("nie znaleziono zadnych plikow przejazdow TSD (sprawdz input.tsd_dir i input.patterns)")
    keys = [_key(f.name) for f in files]
    dup = sorted({k for k in keys if keys.count(k) > 1})
    if dup:
        raise ConfigError(f"ten sam przejazd w kilku plikach (rozne rozszerzenia?): {dup}")
    return files


def read_trips(path) -> dict:
    """Tabela przejazdow: wymagane kolumny plik, kod_oddz, rok, droga, jezdnia, pas, km_start; opcjonalne km_direction, chainage_start_m,
    date_override. Klucz = nazwa pliku do pierwszej kropki (bez rozszerzenia i wielkosci liter)."""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"brak tabeli przejazdow: {path}")
    df = pd.read_csv(path, encoding="utf-8-sig", dtype=str, keep_default_na=False)
    df.columns = [c.strip() for c in df.columns]
    miss = [c for c in REQUIRED_TRIP_COLS if c not in df.columns]
    if miss:
        raise ConfigError(f"{path.name}: brak kolumn {miss} (wymagane: {list(REQUIRED_TRIP_COLS)})")
    trips: dict = {}
    for _, r in df.iterrows():
        k = _key(r["plik"])
        if not k:
            continue
        if k in trips:
            raise ConfigError(f"{path.name}: przejazd {k!r} wystepuje wiecej niz raz")
        empty = [c for c in REQUIRED_TRIP_COLS if not str(r[c]).strip()]
        if empty:
            raise ConfigError(f"{path.name}: przejazd {k!r}: puste pola {empty} (dane odcinka nie maja wartosci domyslnych)")
        try:
            xml = {"kod_oddz": str(r["kod_oddz"]).strip(), "rok": int(r["rok"]), "droga": str(r["droga"]).strip(),
                   "jezdnia": int(r["jezdnia"]), "pas": int(r["pas"]), "km_start": float(str(r["km_start"]).replace(",", "."))}
            if "km_direction" in df.columns and str(r["km_direction"]).strip():
                xml["km_direction"] = str(r["km_direction"]).strip()
            if "chainage_start_m" in df.columns and str(r["chainage_start_m"]).strip():
                xml["chainage_start_m"] = float(str(r["chainage_start_m"]).replace(",", "."))
            if "date_override" in df.columns and str(r["date_override"]).strip():
                xml["date_override"] = str(r["date_override"]).strip()
        except ValueError as exc:
            raise ConfigError(f"{path.name}: przejazd {k!r}: niepoprawna wartosc ({exc})") from exc
        trips[k] = xml
    return trips


def build_survey(run, t, date_override: str | None = None) -> pd.DataFrame:
    """Probki do N2: co `sample_m` wzdluz pikietazu (z koncami przejazdu); w kazdej mediana pirometru, powietrza i polozenia w oknie
    +-window_m oraz czas (UTC z 'GPS time' zamieniany na lokalny Europe/Warsaw z DST)."""
    d = run.data
    date = pd.Timestamp(date_override) if date_override else (pd.Timestamp(run.date) if run.date else None)
    if date is None:
        raise ConfigError("brak daty przejazdu (nazwa pliku T4RRRRMMDDNNNN albo date_override w tabeli przejazdow)")
    chain = d["chainage_m"].to_numpy(float)
    sec = d["gps_time_s"].to_numpy(float)
    ok_t = np.isfinite(sec) & (sec > 0)
    if not ok_t.any():
        raise ConfigError("brak czasu w kolumnie 'GPS time' - nie da sie wyznaczyc godziny pomiaru dla temperatury warstwy")
    sec_tot = sec.copy()
    idx = np.flatnonzero(ok_t)
    jumps = np.concatenate([[0], (np.diff(sec[idx]) < -43200).cumsum()])           # przejscie przez polnoc
    sec_tot[idx] = sec[idx] + 86400.0 * jumps
    lat, lon = d["lat"].to_numpy(float), d["lon"].to_numpy(float)
    ir, air = d["temp_road"].to_numpy(float), d["temp_air"].to_numpy(float)
    c0, c1 = np.nanmin(chain), np.nanmax(chain)
    centers = np.unique(np.concatenate([[c0], np.arange(c0 + t.sample_m, c1, t.sample_m), [c1]]))
    rows = []
    for c in centers:
        m = (np.abs(chain - c) <= t.window_m) & ok_t & np.isfinite(lat) & np.isfinite(lon)
        if not m.any():
            continue
        rows.append({"sec": float(np.median(sec_tot[m])), "latitude": float(np.median(lat[m])), "longitude": float(np.median(lon[m])),
                     "t_surface": float(np.nanmedian(ir[m])) if np.isfinite(ir[m]).any() else np.nan,
                     "t_air": float(np.nanmedian(air[m])) if np.isfinite(air[m]).any() else np.nan, "chainage_m": float(c)})
    if not rows:
        raise ConfigError("brak wierszy z czasem i polozeniem GPS - nie da sie policzyc temperatury warstwy")
    s = pd.DataFrame(rows)
    stamp = date.normalize() + pd.to_timedelta(s.pop("sec"), unit="s")
    if t.gps_time_basis == "utc":
        stamp = stamp.dt.tz_localize("UTC").dt.tz_convert("Europe/Warsaw").dt.tz_localize(None)
    s.insert(0, "measured_at_local", stamp.dt.strftime("%Y-%m-%d %H:%M:%S"))
    return s


def _count_flags(series: pd.Series) -> str:
    cnt: dict = {}
    for v in series.dropna().astype(str):
        for tok in re.split(r"[;, ]+", v):
            if tok:
                cnt[tok] = cnt.get(tok, 0) + 1
    return ";".join(f"{k}={v}" for k, v in sorted(cnt.items()))


def _nominal_check(run, name: str) -> None:
    if run.file_flags & int(TsdFlag.FILE_NOT_RECALIBRATED):
        raise ConfigError(f"{name}: eksport nominalny (pusty 'Re-calibrationfile'); wymagany eksport B_1510off "
                          "(d0 przeliczone z 9 czujnikow nachylen, bez czujnika 1,51 m)")


def find_nominal(cfg: DsnConfig, path: Path) -> Path:
    """Eksport nominalny tego samego przejazdu w `input.nominal_dir` (ta sama nazwa do pierwszej kropki)."""
    d = resolve_path(cfg.input.nominal_dir, cfg.base_dir)
    if not d.is_dir():
        raise FileNotFoundError(f"brak katalogu z eksportami nominalnymi: {d}")
    key = _key(path.name)
    hits = sorted({p for pat in cfg.input.patterns for p in d.glob(pat) if _key(p.name) == key and not p.name.startswith("~$")})
    if not hits:
        raise ConfigError(f"{path.name}: brak eksportu nominalnego tego przejazdu w {d} (potrzebny do kontroli zestawu zer eksportu z danych)")
    if len(hits) > 1:
        raise ConfigError(f"{path.name}: kilka eksportow nominalnych tego przejazdu w {d}: {[h.name for h in hits]}")
    return hits[0]


def package_check(cfg: DsnConfig, path: Path, run, md5_verified) -> tuple:
    """Kontrola eksportu wzgledem pakietu metody. Zwraca (meta przejazdu, komunikat bledu albo None). Zestaw zer wyznaczany z danych
    (porownanie median nachylen z eksportem nominalnym), a nie z nazwy pliku rekalibracji."""
    pkg = cfg.package
    header = str(run.meta.get("Re-calibrationfile", "")).strip()
    meta = {"package_id": pkg.id,
            "re_calibrationfile": {"header": header, "name_matches_package": reference_name_matches(pkg, header),
                                   "package_md5": pkg.reference_file_md5, "package_md5_verified_against_file": md5_verified},
            "multiplier": pkg.season, "multiplier_status": pkg.season_status, "multiplier_interval": list(pkg.multiplier_interval),
            "beta_pct": pkg.beta_pct, "range_c": list(pkg.range_c), "label": cfg.output.label}
    nom_path = find_nominal(cfg, path)
    nom = read_b1510off(nom_path)
    if not nom.file_flags & int(TsdFlag.FILE_NOT_RECALIBRATED):
        raise ConfigError(f"{nom_path.name}: w katalogu eksportow nominalnych jest eksport z wypelnionym 'Re-calibrationfile' (to nie eksport nominalny)")
    zc = zero_set_check(run, nom, pkg)
    meta["nominal_file"] = nom_path.name
    meta["zero_set"] = {"package_set": pkg.zero_set, "check": zc,
                        "determined": (f"{pkg.base_set} z zerem 1,51 m = {pkg.zero_1510_urad:g} urad (zgodny z pakietem)" if zc["ok"] else "niezgodny z pakietem")}
    if zc["ok"]:
        return meta, None
    per = ", ".join(f"{k}: {v:.1f}" for k, v in zc["per_candidate_max_abs_diff"].items())
    return meta, (f"{path.name}: zestaw zer eksportu rozni sie od zestawu pakietu {pkg.id} ({pkg.base_set}, zero 1,51 m = {pkg.zero_1510_urad:g} urad): "
                  f"najmniejsze max|reszta roznicowa| {zc['max_abs_diff_um_m']:.1f} um/m (kandydat {zc['best_candidate']}) > prog "
                  f"{zc['threshold_um_m']:g} um/m (wg kandydatow: {per}); przelicz przejazd plikiem odniesienia pakietu - narzedzie nie przelicza "
                  "na wszelki wypadek")


def process_file(cfg: DsnConfig, path: Path, trip: dict, out_dir: Path, *, http_get=None, run=None) -> dict:
    run = run if run is not None else read_b1510off(path)
    _nominal_check(run, path.name)
    stem = path.name.split(".")[0]
    t = cfg.temperature
    survey = build_survey(run, t, trip.get("date_override"))
    work = out_dir / stem
    n2dir, n3dir = work / "n2", work / "n3"
    n2dir.mkdir(parents=True, exist_ok=True)
    survey_path = n2dir / f"{stem}_survey.csv"
    if survey_path.exists() and not cfg.output.overwrite:
        raise ConfigError(f"{survey_path} istnieje (output.overwrite: false)")
    survey["file"] = stem
    survey.to_csv(survey_path, index=False, encoding="utf-8")

    n2cfg = build_n2_config({
        "tool": "layer_temp",
        "input": {"survey_csv": str(survey_path), "passthrough": ["chainage_m", "file"], "air_column": "t_air"},
        "model": {"depth_cm": t.depth_cm, "calibration": t.calibration},
        "meteo": {"cache_dir": str(resolve_path(t.meteo_cache_dir, cfg.base_dir)), "offline": t.meteo_offline},
        "output": {"dir": str(n2dir), "overwrite": cfg.output.overwrite}}, base_dir=cfg.base_dir)
    n2 = run_n2(n2cfg, http_get=http_get)
    n2_csv = n2dir / f"{n2cfg.output.name}.csv"

    pkg = cfg.package
    proc = {**cfg.processing, "to_fwd_multiplier": pkg.season, "correction": {"beta_pct": pkg.beta_pct, "range_c": list(pkg.range_c)}}
    xml = {**cfg.xml, **trip, "enabled": True, "scale": "fwd", "comment_lines": xml_comment_lines(pkg, cfg.output.label, __version__)}
    n3cfg = build_n3_config({
        "tool": "tsd_network",
        "input": {"tsd_files": [str(path)]},
        "layer_temp": {"source": "csv", "csv": str(n2_csv), "column": "t12_c", "pos_column": "chainage_m", "file_column": "file"},
        "processing": proc, "qc": dict(cfg.qc), "xml_uc": xml,
        "output": {"dir": str(n3dir), "overwrite": cfg.output.overwrite}}, base_dir=cfg.base_dir)
    n3 = run_n3(n3cfg)
    res = n3["runs"][0]
    s = res["summary"]
    ff = fwd_factor(n3cfg)
    xml_path = next((str(p) for p in n3["outputs"] if Path(p).name.startswith("UC_")), "")
    return {"date": s["date"], "n_rows": s["n_rows"], "n_valid_d0": s["n_valid_d0"], "n2_samples": len(n2["table"]),
            "n2_valid_t12": int(n2["meta"]["n_valid_t_layer"]), "n2_flags": _count_flags(n2["table"]["flags_text"]),
            "n_xml_records": int(len(res["xml_records"])), "fwd_factor": ff["factor"] if ff else None,
            "fwd_source": f"pakiet {pkg.id}", "xml": xml_path,
            **{k: s[k] for k in ("n_windows_p", "n_windows_r", "n_windows_w", "n_windows_empty") if k in s}}


def run_dsn(cfg: DsnConfig, dry_run: bool = False, *, http_get=None) -> dict:
    files = find_files(cfg)
    trips = read_trips(resolve_path(cfg.input.trips_csv, cfg.base_dir))
    out_dir = resolve_path(cfg.output.dir, cfg.base_dir)
    summary_path = out_dir / "batch_summary.csv"
    if not dry_run and summary_path.exists() and not cfg.output.overwrite:
        raise ConfigError(f"{summary_path} istnieje (output.overwrite: false)")
    unused = sorted(set(trips) - {_key(f.name) for f in files})
    if unused:
        log.warning("w tabeli przejazdow sa wpisy bez pliku: %s", unused)
    pkg = cfg.package
    md5_verified = verify_reference_file(pkg, cfg.base_dir)
    if md5_verified is False:
        raise ConfigError(f"method_package {pkg.id}: MD5 pliku odniesienia pod reference_file.path rozni sie od md5 w pakiecie "
                          f"({pkg.reference_file_md5}); zatrzymano - to nie jest plik odniesienia tego pakietu")
    rows, trip_meta = [], {}
    for f in files:
        row = {"file": f.name, "status": "ok", "message": "", "package_id": pkg.id, "multiplier": pkg.season, "beta_pct": pkg.beta_pct,
               "label": cfg.output.label or ""}
        try:
            trip = trips.get(_key(f.name))
            if trip is None:
                raise ConfigError(f"{f.name}: brak wpisu w tabeli przejazdow (kolumna 'plik'); dane odcinka nie maja wartosci domyslnych")
            run = read_b1510off(f)
            _nominal_check(run, f.name)
            pm, err = package_check(cfg, f, run, md5_verified)
            trip_meta[f.name] = pm
            zc = pm["zero_set"]["check"]
            row.update({"nominal_set_found": zc["nominal_set_found"] or "", "zero_max_abs_diff_um_m": round(zc["max_abs_diff_um_m"], 2)})
            if err:
                raise ConfigError(err)
            if dry_run:
                survey = build_survey(run, cfg.temperature, trip.get("date_override"))
                row.update({"status": "dry_run_ok", "date": str(run.date), "n_rows": len(run.data), "n2_samples": len(survey)})
            else:
                log.info("przejazd %s", f.name)
                row.update(process_file(cfg, f, trip, out_dir, http_get=http_get, run=run))
        except CAUGHT as exc:
            msg = str(exc) if f.name in str(exc) else f"{f.name}: {exc}"
            row.update({"status": "error", "message": msg})
            trip_meta.setdefault(f.name, {})["error"] = msg
            log.error("%s", msg)
        rows.append(row)
    table = pd.DataFrame(rows)
    outputs: list = []
    if not dry_run:
        out_dir.mkdir(parents=True, exist_ok=True)
        table.to_csv(summary_path, index=False, encoding="utf-8")
        meta = {"tool": "tsd_dsn", "version": __version__, "created_at": datetime.now().isoformat(timespec="seconds"),
                "label": cfg.output.label,
                "n_files": len(files), "n_ok": int((table["status"] == "ok").sum()), "n_error": int((table["status"] == "error").sum()),
                "temperature": {k: getattr(cfg.temperature, k) for k in ("sample_m", "window_m", "gps_time_basis", "depth_cm", "calibration")},
                "method_package": package_meta(pkg, md5_verified), "trips": trip_meta}
        if cfg.processing.get("window_fill"):
            meta["window_fill"] = dict(cfg.processing["window_fill"])
        meta_path = out_dir / "batch_meta.json"
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        outputs = [summary_path, meta_path]
    return {"table": table, "outputs": outputs, "n_ok": int(table["status"].isin(["ok", "dry_run_ok"]).sum()),
            "n_error": int((table["status"] == "error").sum())}
