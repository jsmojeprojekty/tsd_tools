# Instrukcja `tsd_dsn` — przejazdy TSD z sieci -> XML DSN w skali FWD

Dla inzynierow Zakladu Diagnostyki Nawierzchni. Narzedzie jest nakladka na N2 (temperatura warstwy) i N3 (przetwarzanie TSD i XML); nie wprowadza nowych metod obliczen.

## 1. Do czego sluzy
Bierze **katalog przejazdow TSD** w eksporcie B_1510off i dla kazdego przejazdu: (1) sprawdza z danych, czy eksport ma zestaw zer **pakietu metody**, (2) wybiera z pliku
probki pirometru i powietrza, (3) liczy temperature warstwy 12 cm (N2, dane pogodowe z Open-Meteo lub z cache), (4) przetwarza przejazd w N3 (korekta do 20 C, calki,
okna 10 m) i (5) zapisuje plik `UC_<nazwa>.xml` w formacie DSN, z wartosciami w **skali FWD**.

## 2. Pakiet metody (`method_package`)
Metoda ma **jeden plik odniesienia B_1510off dla wszystkich przejazdow**, niezaleznie od kalibracji producenta. Nie ma przelicznikow per przedzial kalibracji; po kontroli
wiosennej zmienia sie tylko mnoznik sezonu. Pakiet (aktualnie `P2026b`) jest wymagany w konfiguracji i nie ma wartosci domyslnych:

| Pole | Znaczenie (P2026b) |
|---|---|
| `id` | identyfikator pakietu, zapisywany przy kazdym przejezdzie |
| `reference_file` | nazwa i MD5 pliku odniesienia (kopia kalibracji z zestawem B i zerem czujnika 1,51 m = -388 urad); `path` (opcjonalnie): MD5 jest wtedy sprawdzane, niezgodne = stop |
| `zero_sets`, `base_set`, `zero_1510_urad` | znane zestawy zer producenta (A, B, C) i zestaw pakietu: B z zerem 1,51 m = -388 urad (klucze kanalow **w cudzyslowie**, np. `"0110"`) |
| `zero_check_max_diff_um_m` | prog kontroli zestawu zer: 15 um/m |
| `beta_pct`, `range_c` | beta D0 = 1,4154 %/C (P078, punkty A), zakres korekty 5-30 C |
| `multiplier`, `multiplier_interval` | mnoznik TSD->FWD 1,5895, przedzial [1,5101; 1,6571] (wyznaczony przy tej samej beta; zmieniac tylko razem) |
| `micro_reference`, `micro_tolerance` | wartosc odniesienia mikroodcinkow 1,54, tolerancja +-10 % |
| `spring_check` | wynik kontroli wiosennej: `date`, `ratio` (iloraz FWD/TSD na mikroodcinkach), `decision`, `season_multiplier` |

**Mnoznik sezonu** = mnoznik pakietu (1,5895), chyba ze kontrola wiosenna wypadla poza tolerancja (|iloraz/1,54 - 1| > 10 %); wtedy 1,5895 x iloraz / 1,54. Kontrola wiosenna 2026 (noce 2026-03-05 i 2026-03-19): iloraz 1,5346, w tolerancji. Pola `decision` i `season_multiplier` musza byc
zgodne z ta regula (inaczej blad konfiguracji). Narzedzie kontroli wiosennej to osobne, pozniejsze zadanie — na razie wpisuje sie jej wynik recznie.

## 3. Co trzeba miec
1. **Przejazdy B_1510off** w jednym katalogu: `*.raw.sup.txt`, `*.raw.sup.xls` lub `*.raw.sup.xlsx` (przeliczone programem producenta plikiem odniesienia pakietu).
   Eksport **nominalny** (puste pole `Re-calibrationfile`) jest odrzucany z komunikatem.
2. **Te same przejazdy w eksporcie nominalnym** w katalogu `input.nominal_dir` (ta sama nazwa pliku do pierwszej kropki). Sluza tylko do kontroli zestawu zer z danych;
   d0 z nich nie jest uzywane.
3. **Tabela przejazdow** (CSV): `plik, kod_oddz, rok, droga, jezdnia, pas, km_start` (wymagane, bez wartosci domyslnych) oraz opcjonalnie `km_direction`
   (`increasing`/`decreasing`), `chainage_start_m`, `date_override`. `plik` = nazwa pliku z rozszerzeniem lub bez. Wzor: `configs\przejazdy_przyklad.csv`
   (**wartosci `TEST` sa fikcyjne**).
4. **Dane pogodowe**: katalog cache Open-Meteo (`temperature.meteo_cache_dir`); przy pierwszym uruchomieniu na nowych dniach potrzebny internet
   (jedyne polaczenie sieciowe; wysylane sa tylko wspolrzedne siatki i daty), `meteo_offline: true` wymusza prace z cache.

## 4. Uruchomienie
```bash
C:\ENV\narzedzia_tsd_fwd\python.exe -m tsdfwd_tools tsd_dsn --config configs\tsd_dsn_example.yaml --dry-run
C:\ENV\narzedzia_tsd_fwd\python.exe -m tsdfwd_tools tsd_dsn --config configs\tsd_dsn_example.yaml
```
`--dry-run` sprawdza pliki, tabele przejazdow, eksport nominalny, **zestaw zer wzgledem pakietu** i probki temperatury, bez N2/N3 i bez zapisu. Kod wyjscia: 0 = wszystkie
przejazdy poprawne, 1 = co najmniej jeden przejazd z bledem (pozostale sa przetworzone) albo blad konfiguracji/MD5, 2 (`--strict`) = brak temperatury w czesci probek.
Pole `output.label` (np. `TEST ...`) oznacza przebieg w `batch_meta.json`, podsumowaniu i komentarzu XML.

## 5. Kontrola zestawu zer eksportu (z danych, nie z nazwy pliku)
Nazwa pliku w `Re-calibrationfile` nie rozstrzyga, jaki zestaw zer zastosowano (ta sama nazwa moze wskazywac plik o innych katach). Dlatego dla kazdego przejazdu liczone sa (metoda z
bazy zrodlowej, raport SQL rozdz. 16.5-16.6) mediany nachylen 9 czujnikow (bez 1,51 m) w eksporcie B_1510off i nominalnym; po odjeciu zer pakietu i skladnika wspolnego wszystkich
czujnikow (rzedu +-20 um/m, kalibracja pochylenia) reszty musza byc <= 15 um/m. Zestaw eksportu nominalnego jest wybierany sposrod A/B/C jako najlepiej pasujacy. Gdy zadne dopasowanie
nie miesci sie w progu, przejazd jest **zatrzymany z komunikatem** (przelicz go plikiem odniesienia pakietu); narzedzie nie przelicza „na wszelki wypadek”.

## 6. Jak liczona jest temperatura warstwy (zalozenia do potwierdzenia)
- Probki co `temperature.sample_m` (100 m) wzdluz pikietazu, z poczatkiem i koncem przejazdu. W kazdej: mediana pirometru (`Temp Road`) i powietrza w oknie
  +-`window_m` (5 m), polozenie GPS i czas.
- Czas z kolumny `GPS time` jest traktowany jako **UTC** i zamieniany na czas lokalny Europe/Warsaw (z czasem letnim); N2 pracuje na czasie lokalnym.
  Gdy w danych jest czas lokalny: `temperature.gps_time_basis: local`. (Pole `GODZ` w XML podaje czas z pliku bez zamiany.)
- N2 liczy temperature warstwy dla probek (z kalibracja do pirometru), a N3 interpoluje ja liniowo po pikietazie. Zastrzezenia N2 (dokladnosc 2,73 C na
  zbiorze niezaleznym, teren zacieniony, pomiary nocne) obowiazuja bez zmian — patrz `INSTRUKCJA_N2.md`.

## 7. Wyniki
W `output.dir`:
- `batch_summary.csv` — jeden wiersz na przejazd: `status` (`ok`/`error`), `message`, ID pakietu, mnoznik, beta, oznaczenie przebiegu, zestaw nominalny znaleziony z danych i
  `zero_max_abs_diff_um_m`, data, liczba wierszy i waznych D0, probki temperatury (`n2_samples`, `n2_valid_t12`, `n2_flags`), liczba rekordow XML, sciezka XML;
- `batch_meta.json` — wersja, ustawienia temperatury, caly pakiet metody (`method_package`) i **per przejazd** (`trips`): ID pakietu, `Re-calibrationfile` z naglowka z MD5 pakietu,
  zestaw zer wyznaczony z danych (reszty per czujnik i per kandydat), uzyty mnoznik i jego przedzial, beta i zakres;
- `<przejazd>/n2/` — probki (`<przejazd>_survey.csv`), `layer_temp.csv` i meta N2;
- `<przejazd>/n3/` — wyniki N3: okna 10 m, odcinki 50/100 m, `UC_<przejazd>.xml`, `*_n3_meta.json`. W XML przed elementem glownym stoja komentarze z oznaczeniem przebiegu,
  pakietem, mnoznikiem z przedzialem, odniesieniem mikroodcinkow i beta (**deklarowana niepewnosc pakietu**; format H p. 4.2 nie ma pol metadanych). Nie ma mechanizmow
  poprawiania danych wstecz.

**Prog d0.** Domyslnie 1000 um (siec DSN i nizsze kategorie). Dla autostrad i drog ekspresowych ustaw w konfiguracji przebiegu
`processing: {d0_max_um: 500}`.

**Wypelnianie okien 10 m (opcjonalne).** `processing: {window_fill: {enabled: true}}` wlacza regule P/R/W z `INSTRUKCJA_N3.md` p. 4;
`batch_summary.csv` ma wtedy liczby okien na poziom (`n_windows_p/r/w/empty`), a `batch_meta.json` parametry. Domyslnie wylaczone.

## 8. Ograniczenia
- XML jest zgodny z opisem z zalacznika H p. 4.2, ale niezweryfikowany wzgledem `UC_Schema.xsd` (schemat ma dostarczyc Jacek); po jego dostarczeniu trzeba rozstrzygnac, czy niepewnosc
  pakietu ma trafic do pol zamiast komentarza.
- Mnoznik jest zweryfikowany dla D0; dla `D_200`, `D_300` i SCI nie (patrz `INSTRUKCJA_N3.md`).
- Kontrola zestawu zer wymaga eksportu nominalnego tego samego przejazdu; kandydaci to zestawy A, B, C z konfiguracji (inny nieznany zestaw nominalnego eksportu zatrzymuje przejazd).
- Narzedzie nie przelicza eksportu nominalnego do B_1510off ani nie sprawdza, jakim plikiem naprawde przeliczono eksport poza kontrola z danych.
- Narzedzie jest sprawdzone na danych syntetycznych oraz na jednym prawdziwym przejezdzie z mikroodcinkow (T4202608130006, 13.08.2026; dane odcinka fikcyjne), nie na przejezdzie z sieci.
