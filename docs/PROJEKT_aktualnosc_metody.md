# PROJEKT mechanizmu aktualnosci metody (zlecenie N04, czesc B)

Data: 2026-12-17. Dokument projektowy — bez kodu, nic z tego nie jest jeszcze wdrozone. Zadania wdrozeniowe: `PLAN_dzialan_2026-12.md`.
Podstawa: decyzja Jacka 2026-12-17 (kanal DOKTORAT -> narzedzia ma dzialac bez polegania na pamieci), `AUDYT_2026-12-17.md` (stan i luki), rejestr R-001...R-028.

## 0. Cel i zasady

Cel: wydanie dla klienta nie moze powstac z pakietu metody, ktorego zrodla sie zmienily, ani wbrew nieprzejrzanemu wpisowi rejestru. Mechanizm ma dzialac tak, zeby
nikt (ani Jacek, ani Claude Code w nowej sesji) nie musial pamietac, ze "cos sie zmienilo".

Zasady projektowe:
1. **Zrodlo prawdy o metodzie = pakiet w repozytorium, nie YAML przebiegu.** Pakiet jest plikiem wersjonowanym; przebieg sie do niego odwoluje (nie kopiuje wartosci).
2. **Kazda stala pakietu ma wskazane zrodlo**: plik w `sql_tsd_fwd` (sciezka wzgledna do korzenia + MD5), wpis rejestru (R-xxx) albo decyzje Jacka (data + odnosnik).
3. **Bramka jest jedna i obowiazkowa**: bez protokolu bez STOP wynik jest oznaczony jako wewnetrzny, nie jako wydanie.
4. **Narzedzia nic nie edytuja po stronie SQL i DOKTORAT.** Czytaja manifest/rejestr (tylko odczyt), a zapisuja wlasne potwierdzenia we wlasnym katalogu.
5. **Rozstrzyga Jacek.** Narzedzia wykrywaja zmiane i zatrzymuja; nie wybieraja nowej wersji same.

## B1. Pakiet ze zrodlami

### B1.1 Plik pakietu (propozycja formatu)

Plik `configs\pakiety\pakiet_<ID>.yaml` (np. `pakiet_P2026b.yaml`), w git. Przebiegi (`tsd_dsn_*.yaml`) maja tylko `method_package: {file: "pakiety/pakiet_P2026b.yaml"}` (albo `id` z wyszukaniem w katalogu pakietow).
Koniec ze szescioma kopiami zestawow zer i plikow odniesienia w YAML przebiegow (AUDYT A2.6).

Kazda stala to blok `{value, source}`:

```yaml
id: P2026b
supersedes: P2026
sezon: 2026
stale:
  beta_d0_pct:
    value: 1.41542                    # pelna precyzja z pliku (dzis pakiet ma 1.4154: zaokraglenie usuniete)
    source: {kind: sql_file, key: beta_D0_profile,
             path: "tabele/e2a3_final_k_profile_ptA.csv", md5: 0833e3a8dc6827f79993b4b672cd6f01,
             extract: {scope: lacznie, indicator: D0, column: beta_pct}, register: R-001}
  multiplier:
    value: 1.5895
    interval: [1.5101, 1.6571]
    source: {kind: sql_file, key: multiplier_conversion,
             path: "tabele/p078_k1_porownanie.csv", md5: 4f3dfcba39b5a8ec5c950443441ac7cb,
             extract: {publikacja: P065, wielkosc: "przelicznik TSD->FWD, D0, czynnik proporcjonalny L1", column: W_A}, register: R-013}
  reference_file: {name: t4202405210001.raw.pg2, md5: 3365ef55eb3634b2d295f4a429cb659d,
             source: {kind: sql_file, key: reference_file_B1510off, path: "baza_TSD_FWD_.../baza_B_1510off/T4202405210001.raw.pg2", register: R-014}}
  zero_sets: {source: {kind: sql_file, key: zero_sets, path: "tabele/kontrolne/tsd_wspolczynniki.csv", md5: 2bf4236e...}}   # wartosci czytane z pliku, nie wpisywane
  zero_1510_urad: {value: -388, source: {kind: register, id: R-014}}
  micro_reference: {value: 1.54, tolerance: 0.10, source: {kind: register, id: R-014}}
  range_c: {value: [5, 30], source: {kind: decision, ref: "DEC 2026-11-09; R-004 OTWARTE"}}
  temperature_model: {protocol: z14d_H_v2_single_shot_masa, params_sha256: 36780ba8..., source: {kind: register, id: R-008}}
komplet_hash: <sha256 z (beta, mnoznik, temperature_model.params_sha256)>      # zasada kompletu R-013
```

Nowe w stosunku do dzisiejszego pakietu: (1) `source` przy kazdej stalej; (2) wartosci **czytane z plikow zrodlowych** (kopia w repo lub bezposrednio z SQL) i porownywane z deklaracja
(blad, gdy plik daje inna liczbe niz `value`); (3) `temperature_model` jako czesc pakietu; (4) `komplet_hash`.

### B1.2 Sprawdzenie przy kazdym przebiegu

Dla kazdego bloku `source.kind: sql_file`:
1. **Plik jest dostepny** (`sources_root` w konfiguracji, domyslnie `C:\projects\sql_tsd_fwd`): policz MD5; porownaj z `md5` pakietu. Rozne -> stan `ZMIENIONE` (STOP bramki).
2. **Plik niedostepny** (inny komputer): stan `NIESPRAWDZONE` (OSTRZEZENIE; w bramce wydania STOP, chyba ze pakiet ma kopie `data\` z MD5 zgodnym — kopie pakietowe sa sprawdzane zawsze).
3. **Czy pojawila sie nowsza wersja** — patrz B1.3.
4. **Wartosc wydobyta z pliku = deklarowana `value`** (tolerancja 0): blokuje rozjazdy typu 1,4154 vs 1,41542.

Pakiet dostaje stan zbiorczy: `AKTUALNY` / `NIEAKTUALNY` (zmieniony lub zastapiony zrodlo) / `NIESPRAWDZONY`. Stan trafia do meta przebiegu i do protokolu bramki.

### B1.3 Wykrywanie nowszej wersji zrodla — propozycje

**Wariant 1 (rekomendowany): manifest po stronie SQL.** Plik `sql_tsd_fwd\tabele\MANIFEST_zrodla_narzedzi.csv`, prowadzony przez projekt SQL, kolumny:

| kolumna | znaczenie |
|---|---|
| `klucz` | logiczny klucz stalej, np. `beta_D0_profile`, `multiplier_conversion`, `reference_file_B1510off`, `zero_sets`, `spring_micro_ratio`, `temp_model_params` |
| `plik` | sciezka wzgledna do korzenia SQL |
| `md5` | MD5 tego pliku |
| `wersja` | etykieta (np. `P078-ptA`, `P2027-1`) |
| `status` | `AKTUALNE` / `ZASTAPIONE` / `ROBOCZE` |
| `zastepuje` | `md5` poprzedniej wersji (lub puste) |
| `data`, `zlecenie` | data wpisu, numer zlecenia (P0xx / D0xx) |
| `rejestr` | opcjonalnie R-xxx w rejestrze DOKTORAT |

Narzedzie (tylko odczyt): dla kazdego `klucz` z pakietu znajduje wiersze `status = AKTUALNE`; jesli `md5` rozni sie od pakietowego albo istnieje wiersz `AKTUALNE`, ktory `zastepuje` nasz `md5` -> pakiet `NIEAKTUALNY`.
Zaleta: jednoznaczne, nie zalezy od nazw ani dat plikow. Wada: wymaga dyscypliny w projekcie SQL (prosba ponizej).

**Wariant 2 (bez zmian w SQL, slabszy): konwencja nazw i skan katalogu.** Narzedzie skanuje wzorce (np. `e2a3_final_k_profile*.csv`, `p0*_k1_porownanie*.csv`, `z15_pozycje_TSD_FWD_mikro*.csv`) i data modyfikacji;
nowy plik pasujacy do wzorca, o innym MD5 niz pakietowy -> OSTRZEZENIE "mozliwa nowsza wersja" (nie STOP — nie wiadomo, czy jest nowsza).
Wada: w SQL juz dzis leza dwa pliki o wspolnym wzorcu `e2a3_final_k_profile*.csv` (stary 1,60415 `ac5f6574...` i `_ptA`, `_ptATB`); skan zglasza je jako "inne", nie rozroznia aktualnego.

**Wariant 3 (uzupelnienie): zaleznosc od rejestru.** Zmiana zrodla, ktora trafia do metody, musi miec nowy wpis rejestru "zastepuje R-0xx" (R-028). Narzedzie wykrywa nowy wpis (B2) — niezaleznie od stanu plikow. To jest zabezpieczenie na wypadek, gdy SQL nie zaktualizuje manifestu, ale DOKTORAT zapisze zmiane.

Rekomendacja: wdrozyc Wariant 3 od razu (nie wymaga niczego u SQL), Wariant 1 jako cel, Wariant 2 tylko jako ostrzezenie przejsciowe.

**Prosba do projektu SQL (do przekazania, osobno od narzedzi):**
1. Utrzymywac `tabele\MANIFEST_zrodla_narzedzi.csv` w ukladzie jak wyzej; wpis przy kazdym nowym pliku zrodlowym dla narzedzi (P0xx).
2. **Nie nadpisywac plikow pod ta sama nazwa**: nowa wersja = nowa nazwa pliku (np. `..._ptA`, `..._P2027`) i nowy wiersz manifestu; stary plik zostaje, status `ZASTAPIONE`.
3. Zachowac stary plik `e2a3_final_k_profile.csv` (MD5 `ac5f6574...`, beta 1,60415) z oznaczeniem `ZASTAPIONE` — dzis nazwa moze wprowadzic w blad (AUDYT A0).
4. Dla plikow typu `T4202405210001.raw.pg2` w kilku katalogach (rozne MD5): w manifescie wskazac jedna sciezke jako plik odniesienia.
5. Dla wyniku kontroli wiosennej: osobny plik `tabele\kontrolne\spring_<rok>.csv` + wiersz manifestu (klucz `spring_micro_ratio`), zeby iloraz z mikroodcinkow nie byl liczony recznie.

### B1.4 Skutek "pakiet nieaktualny"

- Przebieg `tsd_dsn` bez trybu wydania: ostrzezenie w logu i w `batch_meta.json` (`package_status`), wynik oznaczany `PAKIET NIEAKTUALNY`.
- Bramka wydania (B3): STOP, protokol wymienia klucze i MD5 (stary, nowy) oraz wiersz manifestu / wpis rejestru.
- Odblokowanie wylacznie przez: (a) nowy pakiet (zlecenie "Pakiet P20xx", B4), albo (b) pisemna decyzja Jacka w `DZIENNIK.md` ("pakiet P2026b zostaje mimo zmiany zrodla X, powod") — wpisywana jako `waiver` w potwierdzeniach (B2).

## B2. Potwierdzanie rejestru

### B2.1 Gdzie

Katalog `docs\potwierdzenia\` (w git; **poza** `docs\z_DOKTORAT\`, ktorego narzedzia nie edytuja), plik `POTWIERDZENIA_REJESTRU.yaml` (jeden plik, tylko dopisywany, kazdy przeglad = nowy blok z data).
Dodatkowo kopia migawki przejrzanego rejestru: `docs\potwierdzenia\rejestr_<MD5-8>.md` (brak historii rejestru w git — AUDYT A6 pkt 9).

### B2.2 Format

```yaml
przeglad:
  data: 2026-12-17
  rejestr: {plik: docs/z_DOKTORAT/REJESTR_ustalen_DOKTORAT.md, md5: <MD5 calego pliku>, liczba_wpisow: 28}
  wykonal: Claude Code (zlecenie N04)          # lub: Jacek (decyzja)
  wpisy:
    R-001: {hash_wpisu: <sha256 tresci sekcji>, status_rejestru: OBOWIAZUJE, rozstrzygniecie: zgodne,
            dowod: ["src/tsdfwd_tools/data/e2a3_final_k_profile.csv (MD5 zgodny)", "T-N1-01"], blokuje_wydanie: nie}
    R-004: {hash_wpisu: ..., status_rejestru: OTWARTE, rozstrzygniecie: czeka_na_decyzje, pytanie: "P-5 w PLAN_dzialan",
            blokuje_wydanie: nie}
    R-013: {..., rozstrzygniecie: wdrozone, dowod: ["komplet_hash", "test T-D-xx"]}
    R-017: {..., rozstrzygniecie: czeka_na_decyzje -> po wdrozeniu: wdrozone, dowod: [...]}
    R-021: {..., rozstrzygniecie: nie_dotyczy, uzasadnienie: "..."}
    # kazdy wpis rejestru ma pozycje; brak pozycji = wpis nieprzejrzany
```

Rozstrzygniecia: `zgodne` (narzedzia juz zgodne), `wdrozone` (zmiana wykonana — dowod: commit/test), `nie_dotyczy` (z uzasadnieniem), `czeka_na_decyzje` (wpis OTWARTE albo wymaga decyzji; z numerem pytania).
Pole `blokuje_wydanie` (domyslnie `nie`; `tak` ustawia Jacek, gdy otwarta decyzja uniemozliwia wydanie, np. R-025 przed wydaniem A/S).

### B2.3 Zasady

1. **Nowy lub zmieniony wpis rejestru bez potwierdzenia = STOP bramki.** Wykrywanie: parser czyta naglowki `### R-xxx — ... — STATUS` i sekcje; porownuje (a) liste identyfikatorow, (b) `hash_wpisu` (sha256 tresci sekcji), (c) status. Rejestr jest dopisywany, wiec nowy `R-0yy` jest oczywisty; zmiana statusu starego wpisu (np. na `ZASTAPIONE`) tez zmienia hash.
2. Wpis `ZASTAPIONE` — wymagane potwierdzenie wpisu zastepujacego (pole `zastepuje`) w tym samym przegladzie.
3. **Wpis `OTWARTE` z `czeka_na_decyzje`**: OSTRZEZENIE w protokole (liczba i lista), STOP tylko gdy `blokuje_wydanie: tak`.
4. Przeglad robi Claude Code **na zlecenie** (kazde zlecenie z DOKTORAT dotykajace rejestru konczy sie blokiem `przeglad`); Jacek zatwierdza rozstrzygniecia `czeka_na_decyzje -> ...` wpisem w `DZIENNIK.md` i pole `decyzja: {data, ref}`.
5. Pierwszy blok = ten audyt (N04): 28 wpisow z rozstrzygnieciami wg AUDYT A1 (9 zgodne, 3 nie_dotyczy, 5 OTWARTE i 11 wpisow z dzialaniem planowanym — oba rodzaje maja `czeka_na_decyzje`; dla 11 z nich pole `zadanie: P0-x` wskazuje plan, a po wdrozeniu stan zmienia sie na `wdrozone` z dowodem).
6. Narzedzie: `python -m tsdfwd_tools registry_check` (czesc bramki, B3 kontrola 2) wypisuje tabele: R-xxx, status rejestru, rozstrzygniecie, data, brakujace.

## B3. Bramka wydania

### B3.1 Polecenie i wynik

`python -m tsdfwd_tools release_gate --config <przebieg.yaml> --release <ID_wydania> [--previous <ID>]`
Obowiazkowe przed kazdym wydaniem klientowi. Wejscia: konfiguracja przebiegu (`tsd_dsn`), katalog wynikow (`wyniki_...\`, `batch_meta.json`, meta N3, xlsx), pakiet, rejestr, potwierdzenia, archiwum wydan (B3.4).
Wyjscie (do nowego katalogu `wydania\<ID>\bramka\`): `PROTOKOL_BRAMKI_<ID>.md` (do dolaczenia do wydania), `bramka_<ID>.json` (maszynowo), kod wyjscia: 0 = bez STOP, 1 = jest STOP, 2 = blad wykonania. Bramka niczego nie zmienia w wynikach.
Tryb `release: true` w konfiguracji: `tsd_dsn` i budowa xlsx odmawiaja zapisu wyniku bez waznego protokolu bramki (`bramka_<ID>.json` z `stop: 0`, powiazany MD5 wynikow); bez tego trybu wynik dostaje oznaczenie "PORÓWNANIE WEWNETRZNE — NIE DO WYDANIA".

### B3.2 Kontrole

Progi sa **propozycja**, kolumna "Decyzja Jacka" oznacza liczbe do zatwierdzenia (P-n w `PLAN_dzialan`). A2 jako przyklad kalibracji progow (liczby z istniejacych wynikow).

| # | Kontrola | Co sprawdza | Skad dane | Prog (propozycja) | Skutek | Decyzja Jacka |
|---|---|---|---|---|---|---|
| 1 | Aktualnosc pakietu | MD5 zrodel, nowsza wersja w manifescie, wartosci = zrodlo | pakiet + `sources_root` + manifest SQL | kazde `ZMIENIONE`/`NIEAKTUALNE` | STOP; `NIESPRAWDZONE` -> STOP w trybie wydania | zasada: tak |
| 2 | Stan rejestru | kazdy wpis przejrzany, brak zmian od przegladu | `REJESTR...md` + `POTWIERDZENIA_REJESTRU.yaml` | nowy/zmieniony wpis bez potwierdzenia | STOP; `czeka_na_decyzje` bez `blokuje_wydanie` -> OSTRZEZENIE; z `tak` -> STOP | P-10 |
| 3 | Kontrola wiosenna sezonu | `spring_check` w pakiecie: data w roku pomiarow (>= 1 marca roku sezonu), iloraz policzony z pliku mikroodcinkow, status `w_tolerancji`/`poza_tolerancja`, mnoznik sezonu = regula | pakiet + CSV kontrolny SQL (wiersz manifestu `spring_micro_ratio`) | brak `spring_check` albo data z innego sezonu; iloraz != iloraz z pliku (tol. 1e-4); `season_multiplier` != regula | STOP; `poza_tolerancja` -> OSTRZEZENIE z nowym mnoznikiem sezonu i nazwa wpisu rejestru do zaktualizowania | P-2 |
| 4 | Wariant eksportu i plik odniesienia | `Re-calibrationfile` niepusty (B_1510off, nie nominalny); nazwa = pakiet (informacja); **zestaw zer z danych** = pakiet (max reszta roznicowa <= 15 um/m); MD5 pliku odniesienia pod `path` | naglowek eksportu, nominalny towarzysz, pakiet | eksport nominalny; reszta > 15 um/m; MD5 niezgodny | STOP na przejazd; przejazd wypada z wydania tylko z wpisem w kontroli 6 | zasada: tak (dzis w `tsd_dsn`) |
| 5 | Odcisk oprogramowania producenta | z naglowka: `Model type`, `GoodNess limit`, `Result interval`; z danych: udzial waznych d0; z tabeli przejazdow: pole `soft` (wersja podana przez operatora) | naglowek, dane, `przejazdy.csv` | odcisk spoza listy dozwolonych w pakiecie (`allowed_export_profiles`); brak pola `soft`; udzial waznych d0 < 20 % na przejazd | STOP przy niezgodnym odcisku; brak pola -> OSTRZEZENIE (A6 pkt 1: wersja nie wystepuje w naglowku) | P-9 |
| 6 | Przejazdy wykluczone z uzasadnieniem | kazdy przejazd z katalogu/tabeli ma wynik lub wpis w `wykluczenia.csv` (przejazd, powod, kto, data) | katalog wejsciowy, `batch_summary.csv`, plik wykluczen | przejazd bez wyniku i bez wpisu; wpis bez powodu | STOP | zasada: tak (A2: 3 przejazdy z DEC 2026-12-16) |
| 7 | Udzial okien P / R / W / puste | per przejazd i lacznie; flaga R/W obecna w produkcie (`Wypelnienie`, pole XML) | meta N3 (`n_windows_p/r/w/empty`), xlsx | puste > 5 % przejazdu; (R+W) > 35 % przejazdu; W > 3 % przejazdu; kolumna/flaga `Wypelnienie` nieobecna przy `window_fill` | STOP (puste, brak flagi); OSTRZEZENIE (R+W, W) | P-4 |
| 8 | Zakres T12 | udzial wierszy z T12 poza 5-30 C i powyzej 25 C (wskazniki) | `layer_temp.csv` per przejazd | poza 5-30 C: > 5 % -> OSTRZEZENIE, > 20 % -> STOP; > 25 C: informacja w protokole | wg progu | P-5 (z R-004) |
| 9 | Porownanie z poprzednim wydaniem tej samej drogi | iloraz median 1 km D0 FWD (nowe / poprzednie) per jezdnia i pas (mediana, IQR, min-max, liczba km); wspolne odcinki po kilometrazie x 100 | archiwum wydan (B3.4) | mediana ilorazu poza [0,85; 1,20] -> OSTRZEZENIE; poza [0,67; 1,50] -> STOP (A2: P2026b / 2025 = 1,03-1,13 przechodzi; wydanie 2026 / 2025 = 2,0-2,5 zatrzymane) | wg progu; STOP odblokowuje tylko `waiver` Jacka z uzasadnieniem | P-1 |
| 10 | Brak poprzedniego wydania | droga bez wpisu w archiwum | archiwum | — | OSTRZEZENIE (nie STOP): "brak odniesienia", wymagany wpis uzasadnienia | P-1 |
| 11 | Zasada kompletu (R-013) | `komplet_hash` pakietu = hash(beta, mnoznik, params N2) z wynikow (meta N3 i N2) | `batch_meta.json`, `params_TN.json` | niezgodnosc | STOP | zasada: tak |
| 12 | Oznaczenia i dane testowe | `output.label` puste; tabela przejazdow bez wartosci "TEST"; w XML/xlsx zdanie R-017 | konfiguracja, tabela przejazdow, XML/xlsx | label niepusty; "TEST" w polach `droga`/`kod_oddz`; brak zdania R-017 | STOP | zasada: tak |
| 13 | Wersja narzedzi | commit i stan drzewa roboczego (`git`), liczba testow zaliczonych (zapis z ostatniego przebiegu) | `git rev-parse`, `git status` | drzewo robocze z niezatwierdzonymi zmianami w `src\`; testy nie zielone | STOP (zmiany), OSTRZEZENIE (brak zapisu testow) | zasada: tak |
| 14 | Prog d0 i okna | `d0_max_um` podany jawnie (A/S 500, siec 1000), `min_rows`, `window_fill` zapisane w meta | meta N3 | brak jawnego progu d0 w konfiguracji wydania | STOP | P-3 |
| 15 | Spojnosc xlsx-XML | liczba wierszy, pikietaz, MD5 szablonu = plik oryginalny, brak kolumn przesunietych | xlsx, szablon | niezgodnosc | STOP | zasada: tak |

### B3.3 Protokol (zawartosc)

Naglowek (ID wydania, data, pakiet z `komplet_hash`, commit narzedzi, rejestr MD5, kto uruchomil); tabela 15 kontroli: wynik (OK / OSTRZEZENIE / STOP), wartosc, prog, odnosnik do danych; lista wykluczen; tabele porownania z poprzednim wydaniem (per jezdnia/pas);
lista `waiver`; podpis decyzji ("zatwierdzil: Jacek, data") dopisywany recznie. Protokol jest dolaczany do wydania i archiwizowany (B3.4).

### B3.4 Przechowywanie poprzednich wydan (zeby porownanie bylo mozliwe)

Wydanie = niezmienny katalog (R-026), poza repo (dane), z manifestem w repo:

```
wydania\<droga>\<sezon>\<ID_wydania>\            # np. A2\2026\A2-2026-r1\
    pliki_wydane\                               # xlsx, XML, dokladnie w postaci przekazanej klientowi (+ MD5 w manifescie)
    tabela_10m.csv                              # kanoniczna: droga, jezdnia, pas, km_x100, D0_FWD, D300_FWD, SCI300_FWD, BB_max, wypelnienie, data
    pakiet_<ID>.yaml  +  konfiguracja_przebiegu.yaml  +  batch_meta.json
    bramka\PROTOKOL_BRAMKI.md, bramka.json
    WYDANIE.json                                # id, data, pakiet, commit narzedzi, MD5 plikow, poprzednie_wydanie (id), zastepuje (id), powod
wydania\indeks_wydan.csv                        # droga, sezon, id, data, status (WYDANE/ZASTAPIONE), poprzednie
```

- `tabela_10m.csv` generowana **automatycznie przy wydaniu** z przekazanych plikow (nie z wyniku posredniego), wiec porownanie dotyczy tego, co klient dostal.
- Poprawka wydania (wyjatek R-026, jak A2 2026) = nowy ID (`A2-2026-r2`) z polem `zastepuje` i `powod`; poprzedni zostaje.
- Import jednorazowy wydan historycznych z istniejacych plikow (2025: `zestawienie_pasy_A2_2025.xlsx`, wydanie 2026: `dane_przekazne\` i `zestawienie_pasy_A2_2026.xlsx`) — zadanie planu P0-8; do tego czasu porownanie dziala tylko dla A2.
- Archiwum jest poza git (dane klienta, rozmiar); manifest `WYDANIE.json` i `indeks_wydan.csv` wersjonowane w repo albo kopiowane do `docs\potwierdzenia\wydania\`. Kopia zapasowa: ta sama zasada co `dane_siec`.
- Lokalizacja i kopia zapasowa — decyzja Jacka (P-11).

## B4. Cykl sezonu

### B4.1 Jak z wiosennej kontroli 2027 powstaje pakiet P2027 (R-014, R-028)

1. **Kontrola wiosenna** (marzec/kwiecien): noce na mikroodcinkach (TSD + FWD) -> CSV z ilorazami do SQL (`tabele\kontrolne\spring_2027.csv`, wiersz manifestu `spring_micro_ratio`).
2. **Narzedzie `spring_check`** (zadanie P0-4) liczy iloraz (mediana ilorazow odcinek x noc, d0, `ratio_after`), porownuje z 1,54 +-10 % i proponuje wpis `spring_check` pakietu oraz mnoznik sezonu (regula `season_multiplier`).
3. **W tolerancji**: pakiet P2026b zostaje; `spring_check` sezonu 2027 dopisany do **nowego pliku pakietu** `pakiet_P2026b-2027.yaml` (ta sama stala metody, nowy sezon; zrodlem = wiersz manifestu) — to nie jest nowa metoda, wiec bez nowego ID metody, ale z nowym wpisem `sezon`.
4. **Poza tolerancja** (mnoznik sezonu = mnoznik x iloraz / 1,54) albo **zmiana beta/modelu temperatury/mnoznika** po danych 2027 (R-009, R-012, R-027):
   - SQL tworzy **nowy plik zrodlowy** (nowa nazwa) i wiersz manifestu `AKTUALNE`, poprzedni -> `ZASTAPIONE`;
   - DOKTORAT dopisuje wpis rejestru "zastepuje R-001 / R-008 / R-013" (R-028);
   - narzedzia: bramka (kontrole 1 i 2) zglasza `NIEAKTUALNY` i nieprzejrzany wpis -> **STOP wydan na P2026b**;
   - zlecenie "Pakiet P2027" (`Nxx`): nowy plik pakietu z nowymi zrodlami, test akceptacyjny: odtworzenie liczb zrodlowych (jak T-N1-01, T-N4-01), przeliczenie referencyjne A2 na P2026b i P2027 (wplyw w %, bez wydawania), aktualizacja testow zalezych od wartosci pakietu **swiadomie** (z odnosnikiem do wpisu rejestru), nowy blok potwierdzen (B2), odswiezenie `ODTWARZALNOSC.md`;
   - Jacek zatwierdza P2027 (`DZIENNIK`), dopiero wtedy `release_gate` przyjmuje pakiet.

### B4.2 Zasada kompletu (R-013)

- Komplet = (beta D0, model temperatury N2 i jego parametry, mnoznik). `komplet_hash` = sha256 z (`beta_d0_pct.value`, `params_sha256`, `multiplier.value`, wersja protokolu N2).
- `parse_package` odmawia pakietu, w ktorym `komplet_hash` nie zgadza sie z trzema skladnikami (zmiana jednego bez pozostalych), oraz pakietu, w ktorym `source` mnoznika nie wskazuje wiersza policzonego **przy beta i temperaturach modelu z tego samego kompletu** (pole `source.computed_with: {beta_md5, temperature_model_sha256}` w wierszu manifestu SQL albo w rejestrze).
- Zmiana beta -> mnoznik trzeba wyznaczyc ponownie: N4 `pairs` (T-N4-01) z nowa beta i temperaturami par z nowego modelu (Z15 po stronie DOKTORAT); wynik wchodzi do pakietu jako nowy `multiplier` z nowym `source`.
- Zmiana modelu temperatury -> temperatury par (Z15) licza sie na nowo (DOKTORAT) -> nowy mnoznik; N2 w narzedziach zmienia tylko razem z pakietem (test dryfu hash).
- Bramka (kontrola 11) sprawdza zgodnosc `komplet_hash` z meta N2/N3 wyniku.

### B4.3 Zmiana zrodla w trakcie sezonu

Rozwazane warianty (Jacek wybiera — P-12):

| Wariant | Opis | Zalety | Wady |
|---|---|---|---|
| **A (rekomendowany)**: zamrozenie sezonu | wydania biezacego sezonu na pakiecie sprzed zmiany; nowe zrodlo -> pakiet nastepnego sezonu; STOP dla wydan na pakiecie `NIEAKTUALNY` znosi `waiver` Jacka z uzasadnieniem | spojne wydania w sezonie; zgodne z R-026 (dane oddane sa ostateczne) | metoda "stara" w sezonie, gdy nowa jest lepsza |
| B: pakiet P2027b od daty decyzji | wydania po decyzji na nowym pakiecie; wczesniejsze bez poprawy | najlepsza metoda od zmiany | niespojnosc wewnatrz sezonu; wymaga oznaczenia na wydaniu |
| C: przeliczenie calego sezonu | wszystkie wydania sezonu przeliczone na nowy pakiet | spojnosc i najlepsza metoda | jak A2 2026 — poprawianie wydanych danych (R-026 mowi: wyjatek, nie metodyka) |

Wspolne: kazde z rozwiazan dopisuje blok potwierdzen (B2), porownanie "stary vs nowy pakiet" na danych referencyjnych (wplyw w %), wpis w DZIENNIK i `waiver`/nowy pakiet.

### B4.4 Oś czasu sezonu (schemat)

`przed sezonem`: pakiet sezonu + kontrola wiosenna (bramka kontrola 3) -> `sezon`: wydania, kazde z protokolem bramki, porownaniem z poprzednim wydaniem -> `zmiana zrodla w sezonie`: STOP, decyzja (B4.3) -> `po sezonie`: zamkniecie sezonu (archiwum wydan, indeks), przeglad rejestru (nowy blok potwierdzen), zlecenie pakietu nastepnego sezonu.

## B5. Zaleznosci miedzy warstwami i kolejnosc wdrozenia

B1 (pakiet + zrodla) jest warunkiem B3-1, B3-11; B2 (potwierdzenia) warunkiem B3-2; archiwum (B3.4) warunkiem B3-9. Najmniejszy uzyteczny zakres do wiosny 2027: B1 (Wariant 3 + MD5), B2, B3 z kontrolami 1-9, 11-13 i archiwum z importem A2.
Plan zadan i szacunki: `PLAN_dzialan_2026-12.md` (P0-1 ... P0-13).
