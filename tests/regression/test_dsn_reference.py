"""Test regresji tsd_dsn wzgledem danych referencyjnych projektu bazy (tylko odczyt): kontrola zestawu zer z danych na prawdziwym przejezdzie."""

from __future__ import annotations

from pathlib import Path

import pytest

from tsdfwd_tools.common.config_dsn import load_dsn_config
from tsdfwd_tools.dsn.package import verify_reference_file, zero_set_check
from tsdfwd_tools.tsd.io import read_b1510off

pytestmark = pytest.mark.reference

MIKRO = Path("baza_TSD_FWD_mikroodcinki_stacje_TN_Podkowa") / "mikroodcinki"
EXAMPLE = Path(__file__).resolve().parents[2] / "configs" / "tsd_dsn_example.yaml"


def test_t_d_07_real_trip_20260813_zero_set_b_found_from_data(sql_root):
    """Przejazd T4202608130006 (noc 2026-08-13, mikroodcinki): eksport B_1510off z plikiem odniesienia pakietu P2026 i eksport nominalny.
    Zestaw zer wyznaczony z danych = B (zero 1,51 m = -388 urad): max reszta roznicowa 9,1 um/m (prog 15); A i C odrzucone."""
    b = sql_root / MIKRO / "TSD" / "B_1510off" / "T4202608130006.raw.sup.xls"
    n = sql_root / MIKRO / "TSD" / "T4202608130006.raw.sup.xls"
    if not (b.is_file() and n.is_file()):
        pytest.skip("brak eksportow przejazdu T4202608130006 w projekcie zrodlowym")
    pkg = load_dsn_config_package()
    rb, rn = read_b1510off(b), read_b1510off(n)
    assert rb.meta["Re-calibrationfile"].lower().endswith("t4202405210001.raw.pg2") and rb.file_flags == 0      # B_1510off rozpoznany (klucz i wartosc w jednej komorce)
    assert rn.meta["Re-calibrationfile"] == ""                                                                     # towarzysz jest eksportem nominalnym
    zc = zero_set_check(rb, rn, pkg)
    assert zc["ok"] and zc["nominal_set_found"] == "B" and zc["candidates_within_threshold"] == ["B"]
    assert zc["max_abs_diff_um_m"] == pytest.approx(9.1, abs=0.1) and zc["common_offset_um_m"] == pytest.approx(0.6, abs=0.1)
    assert zc["per_candidate_max_abs_diff"]["A"] > 50 and zc["per_candidate_max_abs_diff"]["C"] > 90


def test_t_d_07_reference_file_md5_matches_package(sql_root):
    ref = sql_root / MIKRO / "kalibracja" / "baza_B_1510off" / "T4202405210001.raw.pg2"
    if not ref.is_file():
        pytest.skip("brak pliku odniesienia baza_B_1510off w projekcie zrodlowym")
    pkg = load_dsn_config_package()
    pkg.reference_file_path = str(ref)
    assert verify_reference_file(pkg, ".") is True


def load_dsn_config_package():
    return load_dsn_config(EXAMPLE).package
