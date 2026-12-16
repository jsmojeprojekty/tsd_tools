Pracujesz w projekcie narzedzia_tsd_fwd, katalog C:\projects\narzedzia_tsd_fwd. Komputer: PC. Środowisko C:\ENV\narzedzia_tsd_fwd.
Zlecenie z DOKTORAT (Cowork, 2026-12-16), ciąg dalszy N01 (raport `dane_siec\A2_korekta\RAPORT_A2_P2026b.md`).
Bezpieczeństwo jak w N01: źródła, pliki wydane, wyniki 16.12 i projekty sql_tsd_fwd / DOKTORAT tylko do odczytu; nowe pliki w nowych katalogach; nic nie wysyłasz.

ZLECENIE: KROK 3–4 z N01 wykonać mimo STOP, jako porównanie WEWNĘTRZNE (nie do wydania). Zakres 28 przejazdów jak w N01.

Ocena Cowork wyników N01 (kontekst, nie do powtarzania):
- Warunek (b) jest zakłócony: d0 nominalne zależy od zestawu zer producenta, a B_1510off ma stały plik odniesienia, więc iloraz B/nom różni się między latami
  samej sieci (0,23–0,94) i nie mierzy poziomu B_1510off. Nie traktujemy go jako argumentu.
- Istotny jest warunek (c): B_1510off nie daje d0 częściej przy małych ugięciach, więc mediany okien są zawyżone (A2 +35 % mierzone zastępczo
  na d0 nominalnym). To samo występuje w danych, na których wyznaczono mnożnik (2024 +39 %, 2025 +62 %, 2026 +2 %). Pytanie: czy mnożnik
  1,5895 tę selekcję kompensuje i czy kompensuje ją w stopniu właściwym dla A2.

CZĘŚĆ A — przeliczenie wewnętrzne (KROK 3–4 z N01, bez zmian w treści):
 KROK 3: `tsd_dsn` z `tsd_dsn_A2_P2026b.yaml` → `wyniki_A2_P2026b_wewn\`; `make_xlsx_P2026b.py` → `xlsx_B1510off_P2026b_wewn\`.
         W arkuszu „Opis” i w komentarzu XML dopisz: „PORÓWNANIE WEWNĘTRZNE — NIE DO WYDANIA”.
 KROK 4: porównanie wydanie / P2026 / P2026b i rozkład różnicy na czynniki (poziom surowy, temperatura, mnożnik), jak w N01 KROK 4.
         Dodatkowo czwarty czynnik: selekcja — dla każdego okna 10 m iloraz mediany d0 nominalnego w wierszach z ważnym d0 B_1510off do mediany
         we wszystkich wierszach (jak w N01 (c)); pokaż, jaka część różnicy wydanie → P2026b przypada na selekcję.

CZĘŚĆ B — czy mnożnik kompensuje selekcję (dane par mnożnika z P065/P073 w sql_tsd_fwd, tylko odczyt; w razie braku potrzebnej kolumny napisz to wprost):
 B1. Dla każdej z 5511 par (36 sesji FWD) wyznacz w oknie TSD pary: udział wierszy z ważnym d0 B_1510off oraz wskaźnik selekcji jak w A/KROK 4
     (mediana d0 nominalnego w wierszach z ważnym B wobec wszystkich), jeżeli eksporty nominalne tych przejazdów są dostępne.
 B2. Zależność ilorazu FWD/TSD (po korekcie, β 1,4154) od udziału ważnych d0 i od wskaźnika selekcji: wykres, nachylenie log(ilorazu) względem
     log(wskaźnika selekcji) z przedziałem (bootstrap po sesjach FWD, 1000), także w podziale na grupy aparat × rok z P065.
     Hipoteza: jeśli mnożnik kompensuje selekcję, iloraz FWD/TSD maleje, gdy wskaźnik selekcji rośnie (nachylenie ≈ −1).
 B3. Mnożnik warunkowy dla warunków A2: mediana ilorazu FWD/TSD w parach o udziale ważnych d0 i wskaźniku selekcji zbliżonym do A2
     (A2: udział 0,41, wskaźnik ok. 1,35 na okno; podaj przedział tolerancji, który przyjąłeś, i liczbę par), z przedziałem bootstrap.
     Porównaj z mnożnikiem pakietu 1,5895 [1,5101; 1,6571].
 B4. Bez zmian w pakiecie i bez nowego przeliczenia A2 — tylko liczby i wykresy.

KROK 5 — dopisz do `RAPORT_A2_P2026b.md` sekcje „Część A” i „Część B” (po polsku), wpis w DZIENNIK, commit skryptów i dokumentów, push.
W podsumowaniu odpowiedz wprost: (1) ile wynosi D0 FWD z P2026b względem wydania (mediana, IQR, per przejazd); (2) jaka część różnicy to
selekcja; (3) czy mnożnik pakietu jest właściwy dla warunków A2 w świetle B2–B3.
