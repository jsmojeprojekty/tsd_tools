Pracujesz w projekcie narzedzia_tsd_fwd, katalog C:\projects\narzedzia_tsd_fwd. Komputer: PC. Środowisko C:\ENV\narzedzia_tsd_fwd.
Zlecenie z DOKTORAT (Cowork, 2026-12-17): AUDYT narzędzi wobec ustaleń DOKTORAT, PROJEKT mechanizmu aktualności metody i PLAN DZIAŁAŃ.
To zlecenie nie zmienia kodu, konfiguracji, pakietów ani danych. Powstają wyłącznie dokumenty.

Bezpieczeństwo: źródła danych, wyniki A2 (`dane_siec\A2_korekta\…`), sql_tsd_fwd — tylko odczyt (bazy `mode=ro`).
Folder `docs\z_DOKTORAT\` prowadzi Cowork — czytasz, nie edytujesz. Nic nie wysyłasz klientom.

WEJŚCIE
- `docs\z_DOKTORAT\REJESTR_ustalen_DOKTORAT.md` — rejestr ustaleń DOKTORAT dla narzędzi (R-001…R-028, statusy OBOWIĄZUJE / OTWARTE /
  INFORMACYJNE). Nie masz dostępu do DOKTORAT: rejestr jest jedynym źródłem wiedzy o ustaleniach stamtąd. Tam, gdzie rejestr wskazuje plik
  w sql_tsd_fwd, sprawdź go (wartość, MD5) i zgłoś każdą rozbieżność.
- Własna dokumentacja: PROJEKT.md, INWENTARZ.md, INSTRUKCJA_*.md, ODTWARZALNOSC.md, DZIENNIK.md, zlecenia N01–N03, raporty A2.
- Kontekst: przypadek A2 pokazał, że narzędzia zbudowane 13–15.11 nie znały ustaleń z P076–P078 i że wydanie dla klienta mogło powstać poza
  narzędziami. Celem jest, żeby to się nie powtórzyło po wiośnie 2027, gdy nowe dane mogą zmienić metodę.

CZĘŚĆ A — AUDYT (docs\AUDYT_2026-12-17.md)
 A1. Tabela zgodności z rejestrem: dla każdego wpisu R-xxx — czego dotyczy w narzędziach (moduł, funkcja, konfiguracja, instrukcja, test),
     stan (ZGODNE / NIEZGODNE / CZĘŚCIOWO / NIE DOTYCZY / BRAK W NARZĘDZIACH), dowód (plik:wiersz, test, commit), skutek niezgodności dla wyniku
     (gdzie da się, liczbowo z istniejących wyników — bez nowych przeliczeń). Dla wpisów OTWARTE: obecne zachowanie narzędzi i pytanie do Jacka,
     z wariantami i ich skutkami; nic nie rozstrzygasz.
 A2. Inwentarz stałych metody: każda liczba, która wpływa na wynik (β, mnożniki, przedziały, progi, zakresy, okna, parametry filtrów,
     domyślne wartości w dataclassach konfiguracji, stałe w skryptach poza pakietem, np. `make_xlsx*.py`, `BB_PER_FWD`), z miejscem występowania,
     źródłem (plik SQL + MD5, wpis rejestru, decyzja Jacka w dzienniku) albo oznaczeniem „BRAK ŹRÓDŁA”. Wskaż duplikaty tej samej stałej
     w kilku miejscach i miejsca, gdzie stała jest wpisana na sztywno zamiast czytana z pakietu.
 A3. Logika poza pakietem: co z procesu wydania A2 istnieje tylko jako skrypt roboczy w `dane_siec\` lub `analizy\` (np. budowa xlsx,
     zestawienia pasów, porównanie z poprzednim wydaniem) i powinno trafić do narzędzi, żeby następne wydanie nie powstawało ręcznie.
 A4. Zgodność dokumentacji z kodem (instrukcje, PROJEKT, ODTWARZALNOSC) — przykład z N03: stara β w INSTRUKCJA_N3.
 A5. Testy: które ustalenia z rejestru są chronione testem, a które nie (lista braków).
 A6. Krótko: ryzyka, które widzisz poza rejestrem (np. zależność od wersji oprogramowania producenta, formaty plików, ścieżki na sztywno).

CZĘŚĆ B — PROJEKT mechanizmu aktualności metody (docs\PROJEKT_aktualnosc_metody.md; bez kodu)
 Decyzja Jacka 2026-12-17: kanał DOKTORAT → narzędzia ma działać bez polegania na pamięci. Trzy warstwy do zaprojektowania:
 B1. Pakiet ze źródłami: każda stała pakietu wskazuje plik źródłowy (sql_tsd_fwd) i jego MD5 albo wpis rejestru. Przy każdym przebiegu narzędzie
     sprawdza, czy źródło się zmieniło lub czy pojawiła się jego nowsza wersja — zaproponuj, jak to wykrywać (konwencja nazw, manifest w SQL,
     coś innego; co musiałby robić projekt sql_tsd_fwd, napisz osobno jako prośbę do SQL). Skutek: pakiet „nieaktualny”.
 B2. Potwierdzanie rejestru: gdzie i jak narzędzia zapisują, do którego wpisu rejestr przejrzano i jak rozstrzygnięto każdy wpis
     (zgodne / wdrożone / nie dotyczy / czeka na decyzję). Nowy, nieprzejrzany wpis rejestru ma zatrzymać wydanie. Rejestru nie edytujesz —
     potwierdzenia mieszkają poza `docs\z_DOKTORAT\`.
 B3. Bramka wydania: jedno polecenie uruchamiane obowiązkowo przed każdym wydaniem klientowi, dające protokół dołączany do wydania.
     Co najmniej: aktualność pakietu (B1), stan rejestru (B2), kontrola wiosenna bieżącego sezonu, wariant eksportu B_1510off i MD5 pliku
     odniesienia, wersja oprogramowania producenta w eksporcie, przejazdy wykluczone z uzasadnieniem, udział okien pustych i wypełnionych (R/W),
     zakres temperatury T12 (udział poza zakresem korekty), porównanie z poprzednim wydaniem tej samej drogi, jeśli istnieje (iloraz median km,
     próg do decyzji Jacka; A2: ×2,0–2,5 musi zatrzymać). Dla każdej kontroli: co sprawdza, skąd dane, próg (propozycja + „decyzja Jacka”),
     skutek (STOP / OSTRZEŻENIE). Zaproponuj, jak przechowywać poprzednie wydania, żeby porównanie było możliwe.
 B4. Cykl sezonu: jak z wiosennej kontroli 2027 powstaje pakiet P2027 (R-014, R-028) i co się dzieje, gdy w trakcie sezonu zmieni się źródło
     (zasada kompletu R-013: β + model temperatury + mnożnik).

CZĘŚĆ C — PLAN DZIAŁAŃ (docs\PLAN_dzialan_2026-12.md)
 Lista zadań z priorytetami:
  P0 — musi być gotowe przed wiosenną kontrolą 2027 i pierwszym wydaniem sezonu (w tym wdrożenie B1–B3),
  P1 — ważne, w trakcie sezonu 2027,
  P2 — później / po kampanii 2027 (np. przelicznik pozycji z pomiarów równoczesnych, R-015, R-027).
 Dla każdego zadania: cel, wpis(y) rejestru, zakres zmian (moduły), test akceptacyjny, szacunek pracy (S/M/L), zależności, potrzebna decyzja Jacka.
 Na końcu „Pytania do Jacka” — ponumerowane, każde z proponowaną odpowiedzią domyślną i skutkiem alternatywy, najważniejsze najpierw.

KONIEC
- Wpis w docs\DZIENNIK.md (odebrano N04; gdzie są trzy dokumenty; liczba wpisów rejestru ZGODNE / NIEZGODNE / OTWARTE).
- Commit + push wyłącznie dokumentów (docs\AUDYT_2026-12-17.md, docs\PROJEKT_aktualnosc_metody.md, docs\PLAN_dzialan_2026-12.md, DZIENNIK,
  kopia tego zlecenia w docs\zlecenia\).
- Podaj mi na koniec: liczbę niezgodności z rejestrem (z numerami R), listę zadań P0 i pytania do Jacka.
