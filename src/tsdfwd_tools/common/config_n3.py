"""Konfiguracja narzedzia tsd_network (N3): przetwarzanie eksportu TSD B_1510off na sieci i eksport XML DSN (UC)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .config import ConfigError, _build, _choice, load_yaml
from .constants import T_REF_C


@dataclass
class N3Input:
    tsd_files: list = field(default_factory=list)       # *.raw.sup.txt (eksport B_1510off)
    format: str = "b1510off_txt"
    expected_step_m: float = 1.0                         # krok pikietazu (kontrola skali)


@dataclass
class N3LayerTemp:
    source: str = "csv"                                  # csv (wynik N2 / model) | constant | none
    csv: str | None = None                               # kolumny: chainage_m, t12_c [, file]
    column: str = "t12_c"
    pos_column: str = "chainage_m"
    file_column: str = "file"
    constant_c: float | None = None
    allow_uncorrected: bool = False                      # source: none -> d0 bez korekty (flaga T_MISSING)


@dataclass
class N3Hampel:
    enabled: bool = True
    window_m: float = 10.0                               # +-10 m (21 wierszy przy kroku 1 m)
    k: float = 3.0                                       # prog = k * 1,4826 * MAD okna


@dataclass
class N3Correction:
    beta_pct: float | None = None                        # domyslnie beta D0 z zestawu e2a3_full (1,41542 %/C)
    range_c: list = field(default_factory=lambda: [5.0, 30.0])
    t_ref_c: float = T_REF_C


@dataclass
class N3WindowFill:
    """Wypelnianie okien z mala liczba waznych d0 (domyslnie wylaczone). Wartosci domyslne to wybor projektu (zlecenie N03), nie norma."""
    enabled: bool = False
    min_rows_sparse: int = 1                             # poziom R: od tylu waznych d0 w oknie standardowym
    wide_half_m: float = 10.0                            # poziom W: polowka okna rozszerzonego (od srodka okna)
    min_rows_wide: int = 2                               # poziom W: min. waznych d0 w oknie rozszerzonym


@dataclass
class N3Processing:
    integral_step_m: float = 0.001
    window_m: float = 5.0                                # +-5 m (dopuszczalnie 10)
    min_rows_in_window: int = 3
    d0_max_um: float | None = 1000.0                     # d0 (przed korekta) > progu = blad pomiaru, odrzut calej czaszy; A/S: 500; null = bez progu
    gof_threshold: float = 0.5                           # atrybut okna (udzial czasz GoF >= 0,5)
    aggregate_m: list = field(default_factory=lambda: [50, 100])
    position_offset_m: float = 0.0                       # lag polozenia ugiec (konwencja projektu: -4,8 => pos = pikietaz + 4,8 m); domyslnie 0 (decyzja Jacka)
    window_fill: N3WindowFill = field(default_factory=N3WindowFill)
    hampel: N3Hampel = field(default_factory=N3Hampel)
    correction: N3Correction = field(default_factory=N3Correction)
    to_fwd_scale_enabled: bool = False                   # dodatkowe kolumny d0_fwd20 w CSV (wymaga przelicznika)
    to_fwd_multiplier: float | None = None               # przelicznik TSD -> FWD (zmienia sie po kazdej kalibracji; brak wartosci domyslnej)
    to_fwd_conversion_csv: str | None = None             # albo conversion.csv z N4 (funkcja proporcjonalna) dla okresu kalibracji


@dataclass
class N3QC:
    gps_gyro: bool = True
    r_min: float = 0.5
    omega_std_min: float = 0.0017
    window_rows: list = field(default_factory=lambda: [-10, -2])


@dataclass
class N3Xml:
    enabled: bool = False
    profile: str = "dsn_h42"                             # dsn_h42 (zal. H p. 4.2, 21 pol)
    kod_oddz: str | None = None                          # wymagane przy enabled
    rok: str | int | None = None
    droga: str | int | None = None
    jezdnia: str | int | None = None
    pas: str | int | None = None
    step_m: int = 10
    km_start: float | None = None                        # KM w punkcie chainage_start_m (wymagane przy enabled)
    km_direction: str = "increasing"                     # increasing | decreasing (KM wraz z pikietazem)
    chainage_start_m: float = 0.0
    schema_location: str = "UC_Schema.xsd"
    scale: str = "fwd"                                   # fwd (domyslnie, wymaga przelicznika) | tsd (skala TSD, np. diagnostyka)
    date_override: str | None = None                     # RRRR-MM-DD, gdy brak daty w nazwie pliku
    comment_lines: list = field(default_factory=list)    # linie komentarza XML przed elementem glownym (np. deklarowana niepewnosc pakietu, oznaczenie testu)


@dataclass
class N3Output:
    dir: str = "wyniki"
    rows_csv: bool = False
    windows_csv: bool = True
    overwrite: bool = False


@dataclass
class N3Config:
    tool: str = "tsd_network"
    schema_version: int = 1
    log_level: str = "INFO"
    input: N3Input = field(default_factory=N3Input)
    layer_temp: N3LayerTemp = field(default_factory=N3LayerTemp)
    processing: N3Processing = field(default_factory=N3Processing)
    qc: N3QC = field(default_factory=N3QC)
    xml_uc: N3Xml = field(default_factory=N3Xml)
    output: N3Output = field(default_factory=N3Output)
    base_dir: str = "."


def build_n3_config(data: dict, base_dir=".") -> N3Config:
    cfg = _build(N3Config, data, "config")
    cfg.base_dir = str(base_dir)
    _choice(cfg.tool, ("tsd_network", "n3"), "tool")
    _choice(cfg.input.format, ("b1510off_txt",), "input.format")
    if not cfg.input.tsd_files:
        raise ConfigError("input.tsd_files: podaj co najmniej jeden plik eksportu B_1510off")
    lt = cfg.layer_temp
    _choice(lt.source, ("csv", "constant", "none"), "layer_temp.source")
    if lt.source == "csv" and not lt.csv:
        raise ConfigError("layer_temp.csv jest wymagane przy layer_temp.source: csv (temperatura warstwy 12 cm z N2/modelu)")
    if lt.source == "constant" and lt.constant_c is None:
        raise ConfigError("layer_temp.constant_c jest wymagane przy layer_temp.source: constant")
    if lt.source == "none" and not lt.allow_uncorrected:
        raise ConfigError("layer_temp.source: none wymaga allow_uncorrected: true (d0 bez korekty temperaturowej, flaga T_MISSING); "
                          "temperatura pirometru (Temp Road) NIE jest temperatura warstwy")
    p = cfg.processing
    if p.window_m <= 0 or p.hampel.window_m <= 0 or p.integral_step_m <= 0:
        raise ConfigError("processing: szerokosci okien i krok calkowania musza byc dodatnie")
    if p.min_rows_in_window < 1:
        raise ConfigError("processing.min_rows_in_window >= 1")
    if p.d0_max_um is not None and not p.d0_max_um > 0:
        raise ConfigError("processing.d0_max_um musi byc dodatni (null = bez progu)")
    f = p.window_fill
    if f.enabled and not (1 <= f.min_rows_sparse <= p.min_rows_in_window and f.min_rows_wide >= 1 and f.wide_half_m >= p.window_m):
        raise ConfigError("processing.window_fill: 1 <= min_rows_sparse <= min_rows_in_window, min_rows_wide >= 1, wide_half_m >= window_m")
    if len(p.correction.range_c) != 2 or not p.correction.range_c[0] < p.correction.range_c[1]:
        raise ConfigError("processing.correction.range_c: oczekiwano [dolna, gorna]")
    for a in p.aggregate_m:
        if a <= 0:
            raise ConfigError("processing.aggregate_m: dodatnie kroki [m]")
    _choice(cfg.xml_uc.profile, ("dsn_h42",), "xml_uc.profile")
    _choice(cfg.xml_uc.km_direction, ("increasing", "decreasing"), "xml_uc.km_direction")
    _choice(cfg.xml_uc.scale, ("tsd", "fwd"), "xml_uc.scale")
    x = cfg.xml_uc
    if p.to_fwd_multiplier is not None and p.to_fwd_conversion_csv:
        raise ConfigError("processing: podaj albo to_fwd_multiplier, albo to_fwd_conversion_csv (nie oba)")
    if p.to_fwd_multiplier is not None and not p.to_fwd_multiplier > 0:
        raise ConfigError("processing.to_fwd_multiplier musi byc dodatni")
    has_factor = p.to_fwd_multiplier is not None or bool(p.to_fwd_conversion_csv)
    if p.to_fwd_scale_enabled and not has_factor:
        raise ConfigError("processing.to_fwd_scale_enabled wymaga to_fwd_multiplier albo to_fwd_conversion_csv (przelicznik zmienia sie po kazdej kalibracji)")
    if x.enabled:
        missing = [k for k in ("kod_oddz", "rok", "droga", "jezdnia", "pas", "km_start") if getattr(x, k) in (None, "")]
        if missing:
            raise ConfigError(f"xml_uc: wymagane w konfiguracji (bez wartosci domyslnych): {missing}")
        if x.step_m <= 0:
            raise ConfigError("xml_uc.step_m musi byc dodatnie")
    if x.enabled and x.scale == "fwd" and not has_factor:
        raise ConfigError("xml_uc.scale: fwd (domyslne) wymaga processing.to_fwd_multiplier albo processing.to_fwd_conversion_csv "
                          "(przelicznik TSD->FWD z N4 dla okresu kalibracji; zmienia sie po kazdej kalibracji, nie ma wartosci domyslnej); "
                          "skala TSD: xml_uc.scale: tsd")
    return cfg


def load_n3_config(path) -> N3Config:
    path = Path(path)
    return build_n3_config(load_yaml(path), base_dir=path.resolve().parent)
