"""tsd_dsn: katalog przejazdow B_1510off -> N2 (probki z pliku TSD, meteo z cache) -> N3 -> XML DSN w skali FWD."""

import importlib.util
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from tsdfwd_tools.cli.main import main
from tsdfwd_tools.common.config import ConfigError
from tsdfwd_tools.common.config_dsn import build_dsn_config
from tsdfwd_tools.dsn.package import parse_package, season_multiplier, zero_set_check
from tsdfwd_tools.dsn.pipeline import build_survey, find_files, read_trips
from tsdfwd_tools.tsd.io import read_b1510off

UNIT = Path(__file__).resolve().parent


def _load(name):
    spec = importlib.util.spec_from_file_location(name, UNIT / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


N2H = _load("test_n2_units")                 # make_om, write_cache (syntetyczne meteo)
N3H = _load("test_n3_units")                 # _txt_to_sheet (arkusz o ukladzie eksportu XLS)

TRIP_HEADER = "plik,kod_oddz,rok,droga,jezdnia,pas,km_start,km_direction,chainage_start_m,date_override\n"


def _trips(tmp_path, lines, header=TRIP_HEADER):
    p = tmp_path / "przejazdy.csv"
    p.write_text(header + "".join(lines), encoding="utf-8")
    return p


def _t(**over):
    from tsdfwd_tools.common.config_dsn import DsnTemperature
    return DsnTemperature(**{"meteo_cache_dir": "x", **over})


# --- tabela przejazdow ---
def test_read_trips_parses_types_and_optional_columns(tmp_path):
    p = _trips(tmp_path, ["T4202504230012.raw.sup.txt,ZZ,2025,TEST,1,2,\"40,5\",decreasing,10,2025-04-23\n", "t4202504230013,WA,2025,50,1,1,0,,,\n"])
    t = read_trips(p)
    a = t["t4202504230012"]
    assert a == {"kod_oddz": "ZZ", "rok": 2025, "droga": "TEST", "jezdnia": 1, "pas": 2, "km_start": 40.5, "km_direction": "decreasing",
                 "chainage_start_m": 10.0, "date_override": "2025-04-23"}
    assert t["t4202504230013"] == {"kod_oddz": "WA", "rok": 2025, "droga": "50", "jezdnia": 1, "pas": 1, "km_start": 0.0}


@pytest.mark.parametrize("lines, header, msg", [
    (["a,ZZ,2025,T,1,1,0,,,\n"], "plik,kod_oddz,rok\n", "brak kolumn"),
    (["a,ZZ,2025,T,1,1,0,,,\n", "A.raw.sup.txt,ZZ,2025,T,1,1,0,,,\n"], TRIP_HEADER, "wiecej niz raz"),
    (["a,ZZ,2025,,1,1,0,,,\n"], TRIP_HEADER, "puste pola"),
    (["a,ZZ,rok,T,1,1,0,,,\n"], TRIP_HEADER, "niepoprawna"),
])
def test_read_trips_errors(tmp_path, lines, header, msg):
    with pytest.raises(ConfigError, match=msg):
        read_trips(_trips(tmp_path, lines, header))


def test_read_trips_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        read_trips(tmp_path / "brak.csv")


# --- probki temperatury z pliku TSD ---
def test_survey_samples_ends_and_utc_to_local(make_tsd):
    run = read_b1510off(make_tsd(n=250))                       # 250 m, GPS 10:16:40 + i s (UTC), 23.04.2025 = czas letni (+2 h)
    s = build_survey(run, _t(sample_m=100.0, window_m=5.0))
    assert s.chainage_m.tolist() == [0.0, 100.0, 200.0, 249.0]               # koniec przejazdu zawsze jest probka
    assert s.measured_at_local.iloc[0].startswith("2025-04-23 12:16:")        # 10:16:40 UTC -> 12:16 lokalnie
    assert s.t_surface.eq(30.0).all() and s.t_air.eq(20.0).all()
    assert s.latitude.between(51.99, 52.01).all()
    loc = build_survey(run, _t(gps_time_basis="local"))
    assert loc.measured_at_local.iloc[0].startswith("2025-04-23 10:16:")      # bez zamiany


def test_survey_winter_time_is_plus_one_hour(make_tsd):
    run = read_b1510off(make_tsd(name="T4202501150001.raw.sup.txt", n=60))
    assert build_survey(run, _t()).measured_at_local.iloc[0].startswith("2025-01-15 11:16:")


def test_survey_unwraps_midnight_and_needs_date_and_gps_time(make_tsd):
    run = read_b1510off(make_tsd(n=100))
    run.data["gps_time_s"] = (np.arange(100) * 1.0 + 86400 - 50) % 86400                  # 23:59:10 ... 00:00:48
    s = build_survey(run, _t(sample_m=60.0, gps_time_basis="local"))
    stamps = pd.to_datetime(s.measured_at_local)
    assert stamps.is_monotonic_increasing and stamps.iloc[-1].day == 24
    run.data["gps_time_s"] = np.nan
    with pytest.raises(ConfigError, match="GPS time"):
        build_survey(run, _t())
    run2 = read_b1510off(make_tsd(name="plik_bez_daty.raw.sup.txt", n=30))
    with pytest.raises(ConfigError, match="daty"):
        build_survey(run2, _t())
    assert build_survey(run2, _t(), "2025-05-01").measured_at_local.iloc[0].startswith("2025-05-01")


# --- pakiet metody ---
SETS = {
    "A": {"1510": -223.6, "0910": 42.0, "0610": -276.2, "0460": -11.0, "0310": -443.4, "0210": 401.9, "0110": 290.8, "m200": -162.1, "m300": -394.8, "m450": 69.0},
    "B": {"1510": -244.3, "0910": -5.6, "0610": -278.2, "0460": -17.7, "0310": -453.1, "0210": 346.7, "0110": 245.7, "m200": -220.1, "m300": -383.1, "m450": 60.1},
    "C": {"1510": -188.0, "0910": 71.5, "0610": -184.5, "0460": 86.0, "0310": -337.5, "0210": 471.5, "0110": 449.5, "m200": -80.0, "m300": -242.0, "m450": 167.0},
}
MD5 = "0123456789abcdef0123456789abcdef"
SLOPE_TO_CH = {"Slope 1.510": "1510", "Slope 0.910": "0910", "Slope 0.610": "0610", "Slope 0.460": "0460", "Slope 0.310": "0310",
               "Slope 0.210": "0210", "Slope 0.110": "0110", "Slope -0.200": "m200", "Slope -0.300": "m300", "Slope -0.450": "m450"}


def _col_channel(col: str):
    return SLOPE_TO_CH.get(col.split(" [")[0])


def _pkg_dict(**over):
    d = {"id": "P2026", "reference_file": {"name": "t4202405210001.raw.pg2", "md5": MD5}, "zero_sets": SETS, "base_set": "B",
         "zero_1510_urad": -388.0, "zero_check_max_diff_um_m": 15.0, "beta_pct": 1.60, "range_c": [5, 30], "multiplier": 1.62,
         "multiplier_interval": [1.54, 1.68], "micro_reference": 1.54, "micro_tolerance": 0.10}
    d.update(over)
    return d


def test_package_set_has_1510_off_and_base_b_zeros():
    pkg = parse_package(_pkg_dict())
    assert pkg.zero_set["1510"] == -388.0 and pkg.zero_set["0110"] == SETS["B"]["0110"] and pkg.zero_set["m450"] == SETS["B"]["m450"]
    assert pkg.season == 1.62 and pkg.season_status == "bez_kontroli" and pkg.beta_pct == 1.60 and pkg.range_c == (5.0, 30.0)


def test_season_multiplier_rule():
    assert season_multiplier(1.62, None, 1.54, 0.10) == (1.62, "bez_kontroli")
    assert season_multiplier(1.62, 1.54 * 1.10, 1.54, 0.10) == (1.62, "w_tolerancji")                   # na granicy tolerancji
    v, st = season_multiplier(1.62, 1.80, 1.54, 0.10)
    assert st == "poza_tolerancja" and v == pytest.approx(1.62 * 1.80 / 1.54)
    v2, st2 = season_multiplier(1.62, 1.30, 1.54, 0.10)
    assert st2 == "poza_tolerancja" and v2 == pytest.approx(1.62 * 1.30 / 1.54)
    ok = parse_package(_pkg_dict(spring_check={"date": "2027-04-20", "ratio": 1.80, "decision": "poza_tolerancja", "season_multiplier": 1.62 * 1.80 / 1.54}))
    assert ok.season == pytest.approx(1.62 * 1.80 / 1.54) and ok.spring_date == "2027-04-20"


@pytest.mark.parametrize("patch,msg", [
    ({"id": None}, "id: wymagane"), ({"multiplier": 1.9}, "poza przedzialem"), ({"base_set": "Z"}, "base_set"),
    ({"reference_file": {"name": "x", "md5": "zly"}}, "md5"), ({"reference_file": {"name": "x"}}, "oczekiwano"),
    ({"zero_sets": {"B": {"1510": 1}}}, "kanaly"), ({"zero_sets": {"B": {**SETS["B"], "0110": "x"}}}, "liczby"),
    ({"zero_sets": {"B": {**{(int(k) if k == "1510" else k): v for k, v in SETS["B"].items()}}}}, "cudzyslowie"),
    ({"range_c": [30, 5]}, "range_c"), ({"nieznany": 1}, "nieznane"), ({"beta_pct": None}, "beta_pct: wymagane"),
    ({"spring_check": {"date": "2027-04-20", "ratio": 1.80, "decision": "w_tolerancji"}}, "daje 'poza_tolerancja'"),
    ({"spring_check": {"date": "2027-04-20", "ratio": 1.80, "season_multiplier": 1.62}}, "regula pakietu"),
    ({"spring_check": {"ratio": 1.54}}, "date: wymagane"), ({"spring_check": {"decision": "w_tolerancji"}}, "bez ilorazu"),
    ({"spring_check": {"ratio": 1.5, "date": "2027-04-20", "decision": "moze"}}, "dozwolone")])
def test_package_validation(patch, msg):
    with pytest.raises(ConfigError, match=msg):
        parse_package(_pkg_dict(**patch))


def _shift_slopes(path, shifts, drop_recal=False):
    """Przesuwa nachylenia w pliku txt: shifts = {kanal: delta [um/m]}; drop_recal czysci 'Re-calibrationfile' (eksport nominalny)."""
    lines = path.read_text(encoding="utf-8").splitlines()
    di = lines.index("Data:")
    cols = lines[di + 1].split(", ")
    idx = {j: shifts[_col_channel(c)] for j, c in enumerate(cols) if _col_channel(c) in shifts}
    for i, ln in enumerate(lines):
        if drop_recal and ln.startswith("Re-calibrationfile"):
            lines[i] = "Re-calibrationfile: "
        elif i > di + 1:
            v = ln.split(", ")
            for j, d in idx.items():
                v[j] = f"{float(v[j]) + d:.6f}"
            lines[i] = ", ".join(v)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _nominal_from(b_txt, dst, nominal_set, pkg):
    """Eksport nominalny 'o znanym zestawie': nachylenia = nachylenia B_1510off - (zero pakietu - zero zestawu nominalnego), pusty Re-calibrationfile."""
    dst.write_text(b_txt.read_text(encoding="utf-8"), encoding="utf-8")
    _shift_slopes(dst, {ch: -(pkg.zero_set[ch] - SETS[nominal_set][ch]) for ch in pkg.zero_set}, drop_recal=True)


def _pair(make_tsd, tmp_path, name, nominal_set="B", **kw):
    pkg = parse_package(_pkg_dict())
    b = make_tsd(name=f"tsd/{name}", **kw)
    (tmp_path / "nominal").mkdir(exist_ok=True)
    _nominal_from(b, tmp_path / "nominal" / name, nominal_set, pkg)
    return b, pkg


def test_zero_check_finds_nominal_set_and_matches_package(make_tsd, tmp_path):
    (tmp_path / "tsd").mkdir()
    for ns in ("A", "B", "C"):
        b, pkg = _pair(make_tsd, tmp_path, "T4202504230012.raw.sup.txt", nominal_set=ns, n=120)
        zc = zero_set_check(read_b1510off(b), read_b1510off(tmp_path / "nominal" / b.name), pkg)
        assert zc["ok"] and zc["nominal_set_found"] == ns and zc["max_abs_diff_um_m"] < 1e-3 and zc["common_offset_um_m"] == pytest.approx(0, abs=1e-3)
        assert zc["candidates_within_threshold"] == [ns]


def test_zero_check_tolerates_common_offset_but_not_one_channel_shift(make_tsd, tmp_path):
    (tmp_path / "tsd").mkdir()
    b, pkg = _pair(make_tsd, tmp_path, "T4202504230012.raw.sup.txt", n=120)
    nom = tmp_path / "nominal" / b.name
    _shift_slopes(nom, {ch: 20.0 for ch in pkg.zero_set if ch != "1510"})                      # skladnik wspolny +20 um/m (jak w danych 2024-2025)
    assert zero_set_check(read_b1510off(b), read_b1510off(nom), pkg)["ok"]
    _shift_slopes(nom, {"0110": 40.0})                                                          # jeden czujnik inaczej = inny zestaw zer
    zc = zero_set_check(read_b1510off(b), read_b1510off(nom), pkg)
    assert not zc["ok"] and zc["nominal_set_found"] is None and zc["max_abs_diff_um_m"] > 15


# --- konfiguracja ---
def _cfg_dict(tmp_path, **over):
    d = {"input": {"tsd_dir": str(tmp_path / "tsd"), "trips_csv": str(tmp_path / "przejazdy.csv"), "nominal_dir": str(tmp_path / "nominal")},
         "temperature": {"meteo_cache_dir": str(tmp_path / "cache"), "meteo_offline": True},
         "method_package": _pkg_dict(), "qc": {"gps_gyro": False},
         "output": {"dir": str(tmp_path / "out"), "overwrite": True, "label": "TEST: dane testowe"}}
    for k, v in over.items():
        d[k] = {**d.get(k, {}), **v} if isinstance(v, dict) else v
    return d


def test_dsn_config_validation(tmp_path):
    cfg = build_dsn_config(_cfg_dict(tmp_path))
    assert cfg.temperature.sample_m == 100.0 and cfg.package.id == "P2026"
    for patch, msg in [({"input": {"tsd_dir": None}}, "dokladnie jedno"), ({"input": {"trips_csv": None}}, "trips_csv"),
                       ({"input": {"tsd_files": ["a"]}}, "dokladnie jedno"), ({"input": {"nominal_dir": None}}, "nominal_dir"),
                       ({"temperature": {"gps_time_basis": "x"}}, "gps_time_basis"),
                       ({"temperature": {"sample_m": 0}}, "dodatnie"), ({"temperature": {"meteo_cache_dir": None}}, "meteo_cache_dir"),
                       ({"method_package": None}, "wymagany pakiet"), ({"fwd_scale": {"to_fwd_multiplier": 1.6}}, "nieznane"),
                       ({"processing": {"to_fwd_multiplier": 1.6}}, "pakiet metody"), ({"processing": {"correction": {"beta_pct": 1.5}}}, "pakiet metody"),
                       ({"xml": {"scale": "tsd"}}, "xml:"), ({"nieznany": 1}, "nieznane")]:
        with pytest.raises(ConfigError, match=msg):
            build_dsn_config(_cfg_dict(tmp_path, **patch))


def test_find_files_patterns_and_duplicates(tmp_path, make_tsd):
    d = tmp_path / "tsd"
    d.mkdir()
    for n in ("T4202504230012.raw.sup.txt", "T4202504230013.raw.sup.txt"):
        (d / n).write_text("x", encoding="utf-8")
    (d / "~$T4202504230099.raw.sup.xlsx").write_text("x", encoding="utf-8")
    (d / "inny.csv").write_text("x", encoding="utf-8")
    cfg = build_dsn_config(_cfg_dict(tmp_path))
    assert [f.name for f in find_files(cfg)] == ["T4202504230012.raw.sup.txt", "T4202504230013.raw.sup.txt"]
    (d / "T4202504230012.raw.sup.xls").write_text("x", encoding="utf-8")
    with pytest.raises(ConfigError, match="kilku plikach"):
        find_files(cfg)
    empty = tmp_path / "pusty"
    empty.mkdir()
    with pytest.raises(ConfigError, match="zadnych plikow"):
        find_files(build_dsn_config(_cfg_dict(tmp_path, input={"tsd_dir": str(empty)})))


# --- potok end-to-end (meteo z cache, bez sieci) ---
@pytest.fixture
def setup(tmp_path, make_tsd):
    (tmp_path / "tsd").mkdir()
    _pair(make_tsd, tmp_path, "T4202504230012.raw.sup.txt", nominal_set="A", n=250)                    # B_1510off (.txt), nominalny o zestawie A
    b2, _ = _pair(make_tsd, tmp_path, "T4202504230013.raw.sup.txt", nominal_set="C", n=250)            # arkusz .xlsx, nominalny o zestawie C
    nom2 = tmp_path / "nominal" / b2.name
    N3H._txt_to_sheet(b2, tmp_path / "tsd" / "T4202504230013.raw.sup.xlsx", inline=True)
    N3H._txt_to_sheet(nom2, tmp_path / "nominal" / "T4202504230013.raw.sup.xlsx", inline=True)
    b2.unlink()
    nom2.unlink()
    N2H.write_cache(tmp_path / "cache", N2H.make_om("2025-03-01", "2025-05-31"), lat=52.0, lon=21.0, start="2025-03-01", end="2025-05-31")
    return tmp_path


def _write_cfg(tmp_path, **over):
    p = tmp_path / "dsn.yaml"
    p.write_text(yaml.safe_dump(_cfg_dict(tmp_path, **over)), encoding="utf-8")
    return p


def _first_record(path):
    return {c.tag: c.text for c in ET.parse(path).getroot()[1]}


def test_dsn_end_to_end_two_trips_txt_and_xlsx(setup):
    tmp = setup
    _trips(tmp, ["T4202504230012,ZZ,2025,TEST,1,1,40.0,,,\n", "T4202504230013,ZZ,2025,TEST,1,2,41.0,,,\n"])
    cfg = _write_cfg(tmp)
    assert main(["tsd_dsn", "--config", str(cfg), "--dry-run"]) == 0
    assert not (tmp / "out").exists()
    assert main(["tsd_dsn", "--config", str(cfg)]) == 0
    out = tmp / "out"
    s = pd.read_csv(out / "batch_summary.csv")
    assert s.status.tolist() == ["ok", "ok"] and s.n_xml_records.gt(0).all() and s.n2_samples.tolist() == [4, 4]
    assert s.n2_valid_t12.tolist() == [4, 4] and s.fwd_factor.eq(1.62).all() and s.fwd_source.eq("pakiet P2026").all()
    assert s.package_id.eq("P2026").all() and s.nominal_set_found.tolist() == ["A", "C"] and s.zero_max_abs_diff_um_m.lt(0.01).all()
    meta = json.loads((out / "batch_meta.json").read_text(encoding="utf-8"))
    assert meta["n_ok"] == 2 and meta["n_error"] == 0 and meta["temperature"]["gps_time_basis"] == "utc" and meta["label"].startswith("TEST")
    mp = meta["method_package"]
    assert mp["id"] == "P2026" and mp["reference_file"]["md5"] == MD5 and mp["multiplier"] == 1.62 and mp["beta_pct"] == 1.60
    assert mp["zero_set"]["1510"] == -388.0 and mp["spring_check"]["status"] == "bez_kontroli"
    t = meta["trips"]["T4202504230012.raw.sup.txt"]
    assert t["package_id"] == "P2026" and t["re_calibrationfile"]["header"] == "t4202405210001.raw.pg2" and t["re_calibrationfile"]["name_matches_package"]
    assert t["multiplier"] == 1.62 and t["beta_pct"] == 1.60 and t["zero_set"]["check"]["nominal_set_found"] == "A" and t["label"].startswith("TEST")
    assert meta["trips"]["T4202504230013.raw.sup.xlsx"]["zero_set"]["check"]["nominal_set_found"] == "C"
    n2 = json.loads((out / "T4202504230012" / "n2" / "layer_temp_meta.json").read_text(encoding="utf-8"))
    assert n2["meteo"]["n_requests_made"] == 0 and n2["n_valid_t_layer"] == 4
    xml1 = out / "T4202504230012" / "n3" / "UC_T4202504230012.xml"
    r1, r2 = _first_record(xml1), _first_record(out / "T4202504230013" / "n3" / "UC_T4202504230013.xml")
    assert r1["DROGA"] == "TEST" and r1["PAS"] == "1" and r2["PAS"] == "2" and r1["DATA"] == "2025-04-23"
    assert r1["D_0"] == r2["D_0"] and float(r1["D_0"]) > 250                                   # skala FWD (1,62 x d0 ok. 180 po korekcie)
    assert float(r1["KM"]) == pytest.approx(40.02, abs=1e-6) and float(r2["KM"]) == pytest.approx(41.02, abs=1e-6)
    x = json.loads((out / "T4202504230012" / "n3" / "T4202504230012_n3_meta.json").read_text(encoding="utf-8"))
    assert x["xml_uc"]["scale"] == "fwd" and x["xml_uc"]["fwd_scale"]["factor"] == 1.62 and x["correction"]["beta_pct"] == 1.60
    assert x["correction"]["range_c"] == [5, 30]
    text = xml1.read_text(encoding="utf-8")
    assert "<!-- OZNACZENIE: TEST: dane testowe -->" in text and "pakiet metody P2026" in text and "[1.54; 1.68]" in text
    assert "--" not in text.replace("<!--", "").replace("-->", "")
    from tsdfwd_tools.tsd.uc_export import validate_uc_structure
    assert validate_uc_structure(xml1) == []                                                   # komentarz nie narusza struktury


def test_dsn_stops_when_zero_set_differs_from_package(setup, make_tsd):
    tmp = setup
    b, pkg = _pair(make_tsd, tmp, "T4202504230016.raw.sup.txt", nominal_set="A", n=120)
    _shift_slopes(tmp / "nominal" / b.name, {"0210": -60.0})                                    # eksport liczony innym zestawem zer (jeden czujnik)
    _trips(tmp, ["T4202504230012,ZZ,2025,TEST,1,1,40.0,,,\n", "T4202504230016,ZZ,2025,TEST,1,1,41.0,,,\n"])
    files = [str(tmp / "tsd" / "T4202504230012.raw.sup.txt"), str(b)]
    assert main(["tsd_dsn", "--config", str(_write_cfg(tmp, input={"tsd_files": files, "tsd_dir": None}))]) == 1
    s = pd.read_csv(tmp / "out" / "batch_summary.csv").set_index("file")
    assert s.loc["T4202504230012.raw.sup.txt", "status"] == "ok"
    bad = s.loc["T4202504230016.raw.sup.txt"]
    assert bad.status == "error" and "zestaw zer eksportu rozni sie od zestawu pakietu P2026" in bad.message and "narzedzie nie przelicza" in bad.message
    assert not (tmp / "out" / "T4202504230016").exists()                                       # zatrzymany przed N2 i XML
    meta = json.loads((tmp / "out" / "batch_meta.json").read_text(encoding="utf-8"))
    assert meta["trips"]["T4202504230016.raw.sup.txt"]["zero_set"]["determined"] == "niezgodny z pakietem"


def test_dsn_missing_nominal_companion_is_an_error_row(setup, make_tsd):
    tmp = setup
    make_tsd(name="tsd/T4202504230017.raw.sup.txt", n=60)                                      # bez eksportu nominalnego
    _trips(tmp, ["T4202504230012,ZZ,2025,TEST,1,1,40.0,,,\n", "T4202504230017,ZZ,2025,TEST,1,1,42.0,,,\n"])
    files = [str(tmp / "tsd" / "T4202504230012.raw.sup.txt"), str(tmp / "tsd" / "T4202504230017.raw.sup.txt")]
    assert main(["tsd_dsn", "--config", str(_write_cfg(tmp, input={"tsd_files": files, "tsd_dir": None}))]) == 1
    s = pd.read_csv(tmp / "out" / "batch_summary.csv").set_index("file")
    assert s.loc["T4202504230017.raw.sup.txt", "status"] == "error" and "brak eksportu nominalnego" in s.loc["T4202504230017.raw.sup.txt", "message"]
    assert s.loc["T4202504230012.raw.sup.txt", "status"] == "ok"


def test_dsn_reference_file_md5_checked_when_path_given(setup):
    tmp = setup
    ref = tmp / "ref.pg2"
    ref.write_bytes(b"to nie jest plik odniesienia")
    _trips(tmp, ["T4202504230012,ZZ,2025,TEST,1,1,40.0,,,\n", "T4202504230013,ZZ,2025,TEST,1,2,41.0,,,\n"])
    bad = _write_cfg(tmp, method_package={"reference_file": {"name": "t4202405210001.raw.pg2", "md5": MD5, "path": str(ref)}})
    assert main(["tsd_dsn", "--config", str(bad)]) == 1                                         # MD5 niezgodne: caly przebieg zatrzymany
    assert not (tmp / "out").exists()
    import hashlib
    md5 = hashlib.md5(ref.read_bytes()).hexdigest()
    good = _write_cfg(tmp, method_package={"reference_file": {"name": "t4202405210001.raw.pg2", "md5": md5, "path": str(ref)}})
    assert main(["tsd_dsn", "--config", str(good)]) == 0
    meta = json.loads((tmp / "out" / "batch_meta.json").read_text(encoding="utf-8"))
    assert meta["method_package"]["reference_file"]["md5_verified_against_file"] is True
    assert meta["trips"]["T4202504230012.raw.sup.txt"]["re_calibrationfile"]["package_md5_verified_against_file"] is True


def test_dsn_header_name_differs_is_recorded_but_zero_check_decides(setup, make_tsd):
    tmp = setup
    b, _ = _pair(make_tsd, tmp, "T4202504230018.raw.sup.txt", nominal_set="B", n=120, recal="inny_plik.raw.pg2")
    _trips(tmp, ["T4202504230018,ZZ,2025,TEST,1,1,43.0,,,\n"])
    assert main(["tsd_dsn", "--config", str(_write_cfg(tmp, input={"tsd_files": [str(b)], "tsd_dir": None}))]) == 0   # inna nazwa, zgodny zestaw zer
    meta = json.loads((tmp / "out" / "batch_meta.json").read_text(encoding="utf-8"))
    rc = meta["trips"]["T4202504230018.raw.sup.txt"]["re_calibrationfile"]
    assert rc["header"] == "inny_plik.raw.pg2" and rc["name_matches_package"] is False


def test_dsn_one_bad_trip_does_not_stop_the_rest(setup, make_tsd, capsys):
    tmp = setup
    make_tsd(name="tsd/T4202504230014.raw.sup.txt", n=60, recal="")                          # eksport nominalny
    make_tsd(name="tsd/T4202504230015.raw.sup.txt", n=60)                                    # brak wpisu w tabeli przejazdow
    _trips(tmp, ["T4202504230012,ZZ,2025,TEST,1,1,40.0,,,\n", "T4202504230013,ZZ,2025,TEST,1,2,41.0,,,\n",
                 "T4202504230014,ZZ,2025,TEST,1,1,42.0,,,\n"])
    assert main(["tsd_dsn", "--config", str(_write_cfg(tmp))]) == 1                            # kod 1, ale wyniki dobrych sa
    err = capsys.readouterr().err
    assert "T4202504230014" in err and "nominalny" in err and "T4202504230015" in err and "brak wpisu" in err
    s = pd.read_csv(tmp / "out" / "batch_summary.csv").set_index("file")
    assert s.loc["T4202504230012.raw.sup.txt", "status"] == "ok" and s.loc["T4202504230013.raw.sup.xlsx", "status"] == "ok"
    assert s.loc["T4202504230014.raw.sup.txt", "status"] == s.loc["T4202504230015.raw.sup.txt", "status"] == "error"
    assert not (tmp / "out" / "T4202504230014").exists()                                       # nominalny: bez N2 i bez XML
    assert (tmp / "out" / "T4202504230012" / "n3" / "UC_T4202504230012.xml").is_file()


def test_dsn_without_meteo_gives_error_row_not_crash(setup):
    tmp = setup
    _trips(tmp, ["T4202504230012,ZZ,2025,TEST,1,1,40.0,,,\n", "T4202504230013,ZZ,2025,TEST,1,2,41.0,,,\n"])
    import shutil
    shutil.rmtree(tmp / "cache")
    (tmp / "cache").mkdir()
    assert main(["tsd_dsn", "--config", str(_write_cfg(tmp))]) == 1
    s = pd.read_csv(tmp / "out" / "batch_summary.csv")
    assert s.status.eq("error").all() and s.message.str.len().gt(10).all()


def test_dsn_overwrite_protection(setup):
    tmp = setup
    _trips(tmp, ["T4202504230012,ZZ,2025,TEST,1,1,40.0,,,\n", "T4202504230013,ZZ,2025,TEST,1,2,41.0,,,\n"])
    cfg = _write_cfg(tmp, output={"overwrite": False})
    assert main(["tsd_dsn", "--config", str(cfg)]) == 0
    assert main(["tsd_dsn", "--config", str(cfg)]) == 1                                         # batch_summary.csv istnieje
    assert main(["tsd_dsn", "--config", str(_write_cfg(tmp, output={"overwrite": True}))]) == 0


def test_example_config_loads_and_has_documented_package():
    from tsdfwd_tools.common.config_dsn import load_dsn_config
    cfg = load_dsn_config(Path(__file__).resolve().parents[2] / "configs" / "tsd_dsn_example.yaml")
    p = cfg.package
    # P2026b (D-N1, N01): beta i mnoznik z P078 (punkty A), poprzednio P2026: 1,60 i 1,62 [1,54; 1,68]
    assert p.id == "P2026b" and p.zero_1510_urad == -388.0 and p.beta_pct == 1.4154 and p.range_c == (5.0, 30.0)
    assert p.multiplier == 1.5895 and p.multiplier_interval == (1.5101, 1.6571) and p.micro_reference == 1.54 and p.micro_tolerance == 0.10
    assert p.zero_set["1510"] == -388.0 and p.zero_set["0110"] == 245.7 and p.season == 1.5895 and p.reference_file_md5.startswith("3365ef55")
    assert p.spring_date == "2026-03-19" and p.spring_ratio == 1.5346 and p.spring_decision == "w_tolerancji" and p.season_status == "w_tolerancji"
