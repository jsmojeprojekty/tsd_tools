Pracujesz w projekcie narzedzia_tsd_fwd, katalog C:\projects\narzedzia_tsd_fwd. Komputer: PC. Środowisko C:\ENV\narzedzia_tsd_fwd.
Zlecenie z DOKTORAT (Cowork, 2026-12-16), ciąg dalszy N01/N02 (A2, pakiet P2026b).
Bezpieczeństwo jak w N01: źródła (siec_b1510off, siec_nominalne, dane_przekazne, xls_zestaw_oryginals, porownanie 2025_2026), wyniki 16.12
(wyniki_A2_P2026b_wewn, xlsx_B1510off_P2026b_wewn, porownanie_P2026b_wewn) oraz projekty sql_tsd_fwd / DOKTORAT tylko do odczytu.
Nowe pliki wyłącznie w nowych katalogach. Nic nie wysyłasz klientowi. Wszystkie wyniki: „PORÓWNANIE WEWNĘTRZNE — NIE DO WYDANIA”.

KONTEKST (ustalenia, nie do powtarzania):
- Decyzja Jacka: liczymy wszystko jak P2026b (B_1510off, β 1,4154, mnożnik sezonu 1,5895). Kontrola względem wydania 2025 (pasy prawe jppp, jlpp,
  mediany 1 km): P2026b / wydanie 2025 = 1,06 (jppp) i 1,14 (jlpp); wydanie 2026 / wydanie 2025 = 2,53 i 1,98. Poziom P2026b jest więc spójny z 2025.
- Problem do rozwiązania: puste wiersze 10 m. W P2026b pustych jest 28,7 % (7–54 % na przejazd; najgorsze T4202605130002 i T4202605130001).
  Przyczyna: producent nie dopasowuje modelu niecki (GoF < 0, d0 puste), nachylenia są w wierszach. Na T4202605130002 d0 jest w 28 % wierszy 1 m,
  czyli średnio 2,8 wiersza na okno 10 m, a okno wymaga min_rows = 3 ważnych d0 (window.py: window_medians i aggregate_bins; make_xlsx_P2026b.py: MIN_ROWS = 3).
- Starego oprogramowania NIE używamy (decyzja Jacka). Bez nowego dopasowania d0 z nachyleń, bez interpolacji wzdłuż kilometrażu przez luki,
  bez przenoszenia wartości z innego pasa. Bez zmian w pakiecie metody i w mnożniku.
- Obowiązują decyzje z 16.12: pola D200/D300/SCI jak dotąd (× mnożnik D0), N2 bez kontroli krzyżowej, wykluczone przejazdy T4202605120001,
  T4202605130008, T4202605130010, position_offset_m = 0.

ZLECENIE: łatanie luk okien 10 m metodą dwustopniową (wariant „2 + 3”), test, czy łatanie nie przesuwa wyników, i ponowne porównanie z 2025.

KROK 1 — reguła wypełniania okna (w narzędziu, jedna funkcja wspólna dla XML i xlsx)
 Dla każdego okna wydawanego co 10 m (XML: środek ±5 m; xlsx: [X, X+10) jak teraz) w kolejności:
  Poziom P (pełne):   ≥ min_rows (3) ważnych d0 w oknie standardowym → jak dotąd, bez flagi wypełnienia.
  Poziom R (rzadkie): 1–2 ważne d0 w oknie standardowym → mediana z tych wierszy (wszystkie kolumny, czynnik temperatury, GoF z tych samych wierszy,
                      jak dla poziomu P); flaga FILL_SPARSE.
  Poziom W (szerokie): 0 ważnych d0 w oknie standardowym, ≥ min_rows_wide (2) ważnych d0 w oknie rozszerzonym ±10 m od środka okna
                      (xlsx: [X−5, X+15)) → mediana z wierszy okna rozszerzonego; flaga FILL_WIDE.
  Inaczej: puste, flaga jak dotąd (WINDOW_FEW_ROWS).
 „Ważne d0” = jak dotąd: d0 > 0 i nieodrzucone przez Hampla (cała czasza). Kolumny D-450…D1500, T12, GoF zawsze z tego samego zbioru wierszy co d0.
 Parametry w konfiguracji (sekcja np. `window_fill`): enabled (domyślnie false — dotychczasowe wyniki i testy bez zmian), min_rows_sparse (1),
 wide_half_m (10), min_rows_wide (2). Wartości domyślne to wybór Cowork, nie norma; zapisz je w meta wyników.
 Flagi FILL_SPARSE i FILL_WIDE: w XML (pole flag / komentarz), w xlsx w osobnej kolumnie „Wypełnienie” (P / R / W / puste) oraz w meta liczba okien
 na poziom. W arkuszu „Opis” jedno zdanie opisu reguły.
 Testy jednostkowe: poziomy P/R/W/puste na sztucznym przejeździe, w tym granice okna (przedział domknięty jak w window_medians), oraz to, że
 enabled = false daje wyniki identyczne z obecnymi (porównanie z wyniki_A2_P2026b_wewn na 2 przejazdach). Cały zestaw testów ma przechodzić.

KROK 2 — test, czy łatanie przesuwa wyniki (na danych A2, przed przeliczeniem)
 Prawdy w lukach nie znamy, więc test robimy na oknach, które mają pełne dane, symulując luki. Ziarno losowania stałe, zapisz je.
 T1 (poziom R): okna standardowe z ≥ 5 ważnymi d0. Dla każdego losuj k = 1 i k = 2 wierszy spośród ważnych (20 losowań na okno) i licz
    iloraz d0_20(k wierszy) / d0_20(wszystkie ważne). Podaj medianę ilorazu (obciążenie), IQR, P5–P95, dla k = 1 i k = 2, łącznie i per przejazd.
 T2 (poziom W): okna standardowe z ≥ 3 ważnymi d0. Maskuj wszystkie wiersze okna standardowego i licz d0_20 z pozostałych wierszy okna rozszerzonego
    (tylko pierścień poza oknem standardowym, ≥ 2 ważne); iloraz do d0_20 okna pełnego. Te same statystyki.
 T3 (zależność od poziomu): iloraz z T1 i T2 w funkcji d0_20 okna (kwartyle d0_20) — czy błąd zależy od wielkości ugięcia.
 T4 (selekcja przestrzenna, zastępczo na d0 nominalnym z siec_nominalne, jeśli wiersze dają się zestawić 1:1 jak w N01): dla okien W iloraz mediany
    d0 nominalnego w wierszach pierścienia z ważnym B do mediany d0 nominalnego we wszystkich wierszach okna standardowego (gdzie nominalne ≥ 3).
    Pokazuje, czy luki leżą w miejscach o innym poziomie ugięć niż sąsiedztwo. Jeśli zestawienia 1:1 nie ma, napisz to i pomiń T4.
 Kryterium (wybór Cowork): |mediana ilorazu − 1| ≤ 3 % dla T1 (k = 2) i T2. Jeśli przekroczone → STOP po KROKU 2, raport, nic nie stroisz.

KROK 3 — przeliczenie z wypełnianiem (28 przejazdów jak w N01)
 Kopia konfiguracji: dane_siec\A2_korekta\tsd_dsn_A2_P2026b_fill.yaml (window_fill.enabled = true, output.dir = wyniki_A2_P2026b_fill_wewn).
 tsd_dsn → wyniki_A2_P2026b_fill_wewn\; xlsx (kopia make_xlsx_P2026b.py jako make_xlsx_P2026b_fill.py, korzystająca z funkcji z KROKU 1,
 bez powielania logiki) → xlsx_B1510off_P2026b_fill_wewn\.
 Tabela per przejazd: liczba okien 10 m, udział P / R / W / puste; przed (P2026b) i po (P2026b_fill).

KROK 4 — ocena zmian → porownanie_P2026b_fill_wewn\
 4a. P2026b_fill / P2026b na oknach poziomu P (powinno być 1,000 — kontrola), oraz rozkład wartości na poziomach R i W wobec P (mediany d0 FWD).
 4b. Mediany 1 km: P2026b_fill / P2026b (wpływ wypełnienia na poziom km), łącznie i per przejazd.
 4c. Powtórzenie kontroli z 2025 na pasach prawych (jppp, jlpp) z plików porownanie 2025_2026\zestawienie_pasy_A2_2025.xlsx i …_2026.xlsx:
     wiersze zestawienia 2026 zestaw z xlsx P2026b_fill po kluczu DateTime (do sekundy) + Latitude + Longitude (zaokrąglone do 5 miejsc),
     a dalej z 2025 po Chainage (km × 100, zaokrąglone). Podaj: iloraz D0 FWD P2026b_fill / wydanie 2025 (mediana, IQR, n wierszy 10 m) i mediany 1 km
     (mediana, IQR, min, max, liczba km), obok tych samych liczb dla P2026b bez wypełnienia (Cowork: wiersze 1,057 / 1,157; km 1,059 / 1,143)
     i udział wierszy zestawienia 2026 z wartością P2026b_fill. Wykres: mediany co 5 km, trzy serie (wydanie 2025, wydanie 2026, P2026b_fill) dla jppp i jlpp.
 4d. Lista 10 przejazdów/odcinków z największym udziałem W i pustych po wypełnieniu (kilometraż od–do), żeby Jacek mógł je obejrzeć.

RAPORT: dane_siec\A2_korekta\RAPORT_A2_P2026b_fill.md — reguła, parametry, wyniki T1–T4 z kryterium, tabela udziałów P/R/W/puste przed i po,
4a–4d, wnioski w 3–5 zdaniach, lista plików. Wpis w docs\DZIENNIK.md. Commit + push jak w N01 (kod narzędzia i testy; wyniki A2 zgodnie z dotychczasową
praktyką repozytorium). Na koniec podaj mi: czy KROK 2 spełnił kryterium, udział pustych wierszy 10 m przed i po, wynik 4b i 4c.
