# Zmiany

Format tagów: `<prefiks>-v<wersja>`, np. `napisy-v3.1` albo `narracja-v1.0` (prefiksy w `tools/release.json`). Sekcja o nazwie tagu trafia do opisu wydania na GitHubie.

## napisy-v3.2

- **Nowy podział na napisy:** biblioteka wybiera granice napisów i łamanie wierszy razem, dla całego zdania, zamiast ciąć po każdym zdaniu składowym i potem sklejać. Napisy są pełniejsze i jest ich mniej.
- **Lepsze łamanie:** trzyma razem przymiotnik z rzeczownikiem, liczebniki, nazwy własne, „się”, „będzie” z czasownikiem; pilnuje też wiszących słów na końcu napisu, nie tylko wiersza.
- **Gęstość:** `density="pelne"` (domyślnie) i `density="krotkie"` (mocniejsze cięcie, jeden wiersz, na życzenie, głównie do pionu).
- **Kontrola łamania:** `relayout()` poprawia układ wskazanych napisów bez zmiany słów; poprawki przetrwają późniejsze korekty tekstu.
- **Korekty według rodzaju zmiany:** forma i drobne wchodzą od razu (drobne z listą „było → jest”), istotne czekają na decyzję, najwyżej 15 naraz.
- **Powtórzone słowa (błąd):** korekta trafiała w pierwsze pasujące słowo jednostki. Teraz niejednoznaczny fragment jest błędem, a wystąpienie można wskazać przez `nth`.
- **Język transkrypcji (błąd):** polski mógł po cichu się nie ustawić. Biblioteka włącza obsługę języków rozszerzonych, sprawdza wynik i przywraca ustawienia.

## narracja-v1.1

Poprawki po pierwszym użyciu na materiale produkcyjnym (relacja z rajdu, 8 subclipów z dwóch nagrań, ok. 15 min wypowiedzi) i nowy przebieg pracy.

- **Stopklatki na subclipach (błąd 1.0):** `build_timeline` podawał `AppendToTimeline` klatki liczone od początku subclipu, a Resolve 21.1 liczy je od początku pliku. Fragmenty spod In subclipu były dociskane do In i stawały się stopklatkami o poprawnej długości. Teraz przesunięcie jest brane z timeline'u źródłowego albo kalibrowane próbnym wstawieniem, a po każdym wstawieniu sprawdzany jest zakres źródła (ostrzeżenie „stopklatka?”).
- **Język transkrypcji:** polski da się ustawić tylko po włączeniu `transcriptionExtendedLanguageSupport` (experimental languages); w 1.0 `SetSetting` po cichu zawodził i zostawało `auto`, które rozpoznawało polski jako angielski. Biblioteka włącza obsługę języków rozszerzonych, sprawdza, czy język się przyjął, a transkrypcje w innym języku czyści i robi od nowa. `restore` przywraca oba ustawienia.
- **Subclipy:** Resolve 21.1.2 transkrybuje tylko zakres subclipu, więc każdy klip jest transkrybowany osobno (w 1.0 plik współdzielony był transkrybowany raz i pozostałe subclipy zostawały bez tekstu).
- **Materiał z timeline'u:** nowe `inventory_timeline()` bierze wypowiedzi z timeline'u w kolejności na osi czasu, z zakresem użytym na timeline'ie. `inventory()` z binu sortuje domyślnie po dacie nagrania (`order="date"`, też `tc`, `name`). Krok 0 zwraca listę timeline'ów.
- **Nowy przebieg w SKILL.md:** pytanie o język (domyślnie polski) → transkrypcja → pytanie o pełną transkrypcję → wątki w kolejności materiału → narracja jako zarys albo pełna treść → poprawki → timeline.
- **Bez markerów:** `build_timeline` domyślnie nie stawia markerów sekcji (`markers=True`, żeby je przywrócić).

## katalog-v1.0

Pierwsze wydanie skilla **fzp-katalog-wypowiedzi**: katalog wypowiedzi dla reżysera i zwrotka z wypełnionego dokumentu.

- Katalog: osoby i tematy w metadanych (`Keywords` dopisywane, `Description` tylko w pustym polu albo zamiast automatycznego „Bwf”), markery z ID na klipach źródłowych (ponowne uruchomienie wymienia tylko własne markery), opcjonalnie IntelliSearch z twarzami.
- Dokument DOCX generowany na komputerze z Resolve bez dodatkowych bibliotek: przegląd, cytaty pogrupowane po tematach, aneks z pełnym zapisem; kolumna „Kol.” do wpisywania kolejności.
- Zwrotka: odczyt kolejności, uwag i skreśleń (także śledzenia zmian) z odesłanego DOCX, podgląd z czasami, nowy timeline z zakresów „Klip / TC” z zapasami i markerami sekcji.

Przetestowane w Resolve 21.1.2 na 4 subclipach jednego nagrania: 16 cytatów i markerów, zwrotka z 6 wybranych pozycji (w tym 2 z aneksu, skreślenie i uwaga „tylko pierwsze zdanie”) → 5 fragmentów, 31,2 s, bez dziur.

## narracja-v1.0

Pierwsze wydanie skilla **fzp-szybka-narracja**: gotowa narracja z wypowiedzi (A-roll) według briefu.

- Brief i założenia na wejściu; pytania tylko o brakujące rzeczy (bin, długość, cel).
- Transkrypcja brakujących klipów z czekaniem na status Resolve; plik współdzielony przez subclipy transkrybowany raz, jednostki przycinane do In/Out klipu.
- Narracja tekstowa do akceptacji: sekcje, cytaty z mówcą, klipem, timecode'em i czasem, suma liczona z klatek, braki względem briefu.
- Po akceptacji nowy timeline o nazwie podanej przez użytkownika: cięcia na granicach słów, zapasy 0,3/0,4 s bez wchodzenia na sąsiednie słowa, łączenie kolejnych fragmentów jednego klipu, markery sekcji, kontrola dziur, nakładek i długości.
- Poprawki zawsze jako nowa wersja timeline'u.

Przetestowane w Resolve 21.1.2 na subclipach z jednego nagrania (4 osoby, 25 fps): 6 fragmentów, 41,6 s, bez dziur i nakładek.

## napisy-v3.1.1

Poprawki po pierwszym teście na materiale produkcyjnym.

- Ostrzeżenia o szybkości 15–17 zn/s (normalne tempo mowy) trafiają do osobnej listy `warnings_soft` i w raporcie pojawiają się tylko jako liczba. Indywidualnie pokazywane są napisy powyżej 17 zn/s i pozostałe problemy (łamanie, cięcia, czasy). Liczby w raporcie pochodzą z wyniku `build`, a nie z liczenia przez model.
- Instalacja biblioteki, sprawdzenie środowiska i inwentarz timeline'u w jednym skrypcie: o jedno wywołanie mniej na starcie.

## napisy-v3.1

Pierwsze publiczne wydanie skilla **fzp-napisy-z-timeline**.

- Biblioteka instalowana z GitHuba z weryfikacją SHA-256. Model nie przepisuje już kodu z pamięci; jest to tylko awaryjny tryb dla komputerów bez internetu, też sprawdzany hashem.
- Wykrywanie porzuconego przebiegu (preset `_napisy_backup` i niezamknięty `state.json`) i propozycja przywrócenia. Wcześniej nowy przebieg kasował kopię oryginalnych ustawień renderu.
- `wait_transcription()` czeka do 50 s w jednym wywołaniu zamiast odpytywania co 30 s przez model.
- `build()` zapisuje `plan.json` i `params.json`, a nowe `rebuild()` przebudowuje napisy z innymi parametrami lub dodatkowymi korektami bez ponownego renderu i transkrypcji.
- Timecode drop-frame (29,97 / 59,94 DF) poprawnie wyświetlany w jednostkach, podglądzie i ostrzeżeniach.
- `check_env()` sprawdza wersję Resolve Studio przed startem.
- Pulpit na Windows wykrywany także przy przekierowaniu przez OneDrive. Bezpieczne nazwy folderów roboczych.
- Cięcia liczone bez tytułów, Text+, generatorów i klipów dopasowujących.
- Krok startowy mieści się w jednym oknie pytań (maks. 4 pytania). Domyślny tryb szybki przeglądu korekt: oczywiste poprawki bez pytania, do decyzji tylko niepewne.
- Poprawka w `verify()` (kolejność warunków przy wyszukiwaniu ścieżki napisów).
- Jawne kodowanie UTF-8 przy wszystkich plikach roboczych (Windows).

Do sprawdzenia w Resolve przed szerszym udostępnieniem: pomijanie tytułów przy cięciach (`GetMediaPoolItem()`), Windows z OneDrive, timeline 29,97 DF.

## napisy-v3.0

Wersja wewnętrzna (biblioteka osadzona w SKILL.md).
