---
name: "fzp-napisy-z-timeline"
description: "Robi polskie napisy SRT z dialogów bieżącego timeline'u DaVinci Resolve Studio przez MCP: transkrypcja w Resolve, czasy z pojedynczych słów, polskie zasady podziału i łamania, korekty do akceptacji, wstawienie po timecodzie. Użyj, gdy ktoś prosi o napisy, transkrypcję albo plik SRT do materiału z Resolve."
---

# Napisy z timeline'u DaVinci Resolve (wersja 3.2)

Autor: Filmowanie z Profitem (filmowaniezprofitem.pl). Licencja: MIT + Commons Clause.

Wymagania: DaVinci Resolve Studio 21.1+ z włączonym MCP (File > Setup AI Assistants), narzędzia `run_script` i `run_script_unsafe`. Cała logika liczona (czasy, podział, łamanie, walidacja, SRT, operacje w Resolve) jest w bibliotece `scripts/napisy_lib.py`. Model zajmuje się tylko językiem i rozmową.

## Podział ról
- **Biblioteka:** zapis i przywrócenie stanu projektu, render audio dialogów, transkrypcja, cięcia, podział na napisy i łamanie wierszy, rozdzielanie korekt na drobne i istotne, czasy, walidacja, pliki SRT, import, weryfikacja.
- **Model:** korekty transkrypcji, kontrola łamania gotowych napisów, usunięcie tekstu piosenek i szumów, przypisanie mówców, gdy wykrywanie zawiodło, rozmowa z użytkownikiem.
- Czasy słów nigdy nie przechodzą przez rozmowę. Do modelu trafia tylko tekst jednostek `U1…Un`, podgląd napisów i ostrzeżenia.
- Nie piszesz własnego kodu do rzeczy, które robi biblioteka. Skrypty to krótkie wywołania jej funkcji.

## Zasady
- Tekst bierzesz wyłącznie ze ścieżek audio z dialogiem. Klipy na ścieżkach wideo służą tylko do wyznaczenia cięć. Muzyka jest ignorowana.
- Korekty, które zmieniają sens albo są niepewne, wchodzą dopiero po akceptacji użytkownika. Pilnuje tego biblioteka (`pending`), nie obchodzisz tego przez `"ok": true` na własną rękę.
- Łamanie jest najważniejszą cechą tych napisów. Kontroli z Kroku 4 nie pomijasz.
- Nie ruszasz zadań renderu ani istniejących napisów użytkownika. Nowe napisy trafiają na nową ścieżkę.
- Na końcu i po każdym błędzie w połowie wywołujesz `restore(resolve, project, W)`. Przywraca ścieżki, ustawienia renderu, język transkrypcji, folder Media Poola i stronę oraz usuwa z Media Poola tymczasowy WAV.

## Krok 0 – biblioteka, środowisko, inwentarz (bez pytań)

### 0a. Instalacja biblioteki, środowisko i inwentarz – jeden skrypt
Biblioteka leży na komputerze użytkownika w `~/.napisy-z-timeline/`. Uruchom przez `run_script_unsafe` poniższy skrypt **dokładnie w tej postaci** (wartości uzupełnia skrypt wydania repozytorium, nie zmieniaj ich). Po `LIB_OK` ten sam skrypt wypisuje JSON ze środowiskiem i inwentarzem (opis w 0b):

<!-- LIB:BEGIN (generowane przez tools/build.py - nie edytuj recznie) -->
```python
import os, hashlib, subprocess, urllib.request
VER = "3.2"
SHA = "b55f97127bf825c43b70f2f4673b8ba593aac3c0bd77870b1ad61f9b589c6cb4"
URL = "https://raw.githubusercontent.com/filmowaniezprofitem/fzp_mcp_skills/napisy-v3.2/skills/fzp-napisy-z-timeline/scripts/napisy_lib.py"
D = os.path.join(os.path.expanduser("~"), ".napisy-z-timeline")
P = os.path.join(D, "napisy_lib_%s.py" % VER)
h = lambda b: hashlib.sha256(b).hexdigest()
ok = os.path.exists(P) and h(open(P, "rb").read()) == SHA
if ok:
    print("LIB_OK zainstalowana", P)
else:
    b, err = None, []
    try:
        b = urllib.request.urlopen(URL, timeout=30).read()
    except Exception as e:
        err.append("urllib: %s" % e)
        try:  # np. Python bez certyfikatow na macOS - systemowy curl ma certyfikaty systemu
            b = subprocess.run(["curl", "-fsSL", "--max-time", "30", URL], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True).stdout
        except Exception as e2:
            err.append("curl: %s" % e2)
    if b is None:
        print("LIB_BLAD_POBRANIA", " | ".join(err))
    elif h(b) != SHA:
        print("LIB_ZLY_HASH", h(b))
    else:
        os.makedirs(D, exist_ok=True)
        open(P, "wb").write(b)
        print("LIB_OK pobrana", P)
        ok = True
if ok:  # od razu srodowisko i inwentarz (Krok 0b)
    exec(open(P, encoding="utf-8").read(), globals())
    print(json.dumps(dict(env=check_env(resolve), inv=inventory(project), abandoned=find_abandoned(project),
                          folder=default_folder(project.GetCurrentTimeline().GetName())), ensure_ascii=False))
```

Nagłówek każdego kolejnego skryptu (`run_script_unsafe`):
```python
import os
exec(open(os.path.join(os.path.expanduser("~"), ".napisy-z-timeline", "napisy_lib_3.2.py"), encoding="utf-8").read(), globals())
W = "<folder roboczy>"
```
<!-- LIB:END -->

Wynik:
- `LIB_OK` + JSON – idziesz do 0b.
- `LIB_BLAD_POBRANIA` (brak internetu na komputerze z Resolve) – fallback: przeczytaj `scripts/napisy_lib.py` z folderu tego skilla i zapisz go przez `run_script_unsafe` w ścieżce `P` poleceniem `open(P, "w", encoding="utf-8", newline="\n").write(r'''<cały plik>''')`. Przepisz kod dokładnie, bez zmian. Potem uruchom skrypt instalacyjny jeszcze raz. Jeśli zgłosi `LIB_ZLY_HASH`, usuń plik `P`, nie próbuj poprawiać i powiedz użytkownikowi, że trzeba zainstalować bibliotekę ręcznie (instrukcja w README repozytorium).
- `LIB_ZLY_HASH` po pobraniu – zatrzymaj się i zgłoś. Nie uruchamiaj pliku, którego hash się nie zgadza.

`resolve` i `project` to obiekty, które środowisko `run_script` udostępnia skryptom. Funkcje biblioteki dostają je jako argumenty.

### 0b. Wynik środowiska i inwentarza
JSON z 0a: `env`, `inv`, `abandoned`, `folder`. Po instalacji awaryjnej (fallback) uruchom skrypt z 0a jeszcze raz, żeby go dostać.
- `env.ok == False` → podaj `env.reason` i zakończ.
- `abandoned.preset == True` albo niepuste `abandoned.workdirs` → poprzedni przebieg nie posprzątał po sobie. Zapytaj jednym pytaniem: **„Przywrócić ustawienia sprzed poprzedniego przebiegu?”** (Recommended) albo „Obecne ustawienia renderu są poprawne”. Przy pierwszej opcji `restore(resolve, project, abandoned["workdirs"][0])`, a jeśli nie ma folderu, tylko `project.LoadRenderPreset("_napisy_backup")` i `project.DeleteRenderPreset("_napisy_backup")`. Przy drugiej w Kroku 2 użyj `snapshot(..., force=True)`.

## Krok 1 – jedno pytanie startowe
Jedno wywołanie AskUserQuestion, **maksymalnie 4 pytania po maks. 4 opcje** (opcja „Other” dochodzi sama):
1. **Profil:** „montażowy” (Recommended) – napisy stykają się, przy ciszy > 1 s napis trwa jeszcze maks. 1 s; „netflix” – przerwa 2 klatki, przerwy < 0,5 s domykane, podtrzymanie 0,5 s. Oba: przyciąganie do cięć 0,5 s, napis 5/6–7 s, maks. 17 zn/s.
2. **Układ:** „<preset z inv.layout> (Recommended)” np. „42 zn × 2 wiersze”, oraz „1 wiersz”. Przy `inv.orientation == "pion"` dodaj opcję „mocniejsze cięcie: krótkie napisy, 1 wiersz × 24 zn” (`density="krotkie"`). W innych formatach krótkie napisy robisz tylko na prośbę użytkownika. Własne wartości użytkownik wpisuje w „Other”. Wskazówka dla siebie: znaki ≈ szer_px × procent_kadru / (rozmiar_czcionki_px × 0,5).
3. **Ścieżki dialogowe:** pytanie wielokrotnego wyboru z ścieżkami audio z `inv.audio` (nazwa + klipy). Jeśli jest ich więcej niż 4, pierwsza opcja to „Wszystkie z mową: A1, A3…” (Twój wybór na podstawie nazw), druga „Wybiorę sam (wpisz w Other)”. Pomijasz muzykę i efekty.
4. **Mówcy:** „jedna ścieżka napisów” (Recommended) albo „osobna ścieżka napisów na każdą ścieżkę dialogową”. Pytanie pomijasz, gdy jest tylko jedna ścieżka dialogowa.

Bez pytania:
- Folder: `folder` z kroku 0b. Inny tylko na wyraźną prośbę.
- Słownik nazw własnych: jeśli użytkownik go podał, użyjesz go w Kroku 3. Nie pytasz o niego osobno.

Każde uruchomienie dostaje nowy folder roboczy: `W = new_workdir(folder, nazwa_timeline)`.

## Krok 2 – render i transkrypcja
1. `snapshot(resolve, project, W)`, potem `r = start_render(project, W, [numery ścieżek dialogowych])` → `job`, `wav`.
   - Przy „osobnych ścieżkach” renderujesz i transkrybujesz każdą ścieżkę po kolei: `start_render(project, W, [i])`.
2. `render_done(project, job)` (czeka do 45 s w jednym wywołaniu) powtarzaj, aż zwróci `"Complete"`. Potem `import_and_transcribe(resolve, project, W, wav, speakers=True)`.
   - Funkcja przywraca ścieżki i ustawienia renderu, importuje WAV do binu „Napisy”, przełącza na stronę Edit (na Deliver transkrypcja nie działa) i startuje transkrypcję.
   - Przekroczenie limitu czasu skryptu w tym miejscu jest normalne, bo transkrypcja trwa dalej.
3. `print(wait_transcription(project, wav, wait_s=50))` powtarzaj, aż zwróci > 0. Jedno wywołanie czeka do 50 s, nie dodawaj własnego czekania. Limit łączny: 20 min. Po nim zgłoś problem i zrób restore.
4. `export_words(project, W, wav)`. Przy osobnych ścieżkach z `track_label="A<i>"` dla każdego WAV.
5. `print(prepare(W, profil))` zwraca jednostki `U<n> <TC> [mówca] tekst`.

Między krokami nie piszesz nic do użytkownika, chyba że coś poszło nie tak.

## Krok 3 – przegląd językowy (model)
Czytasz cały tekst raz, w kontekście całości, i wpisujesz do planu **wszystkie** korekty, także niepewne. Nie dzielisz ich sam na „bez pytania” i „do decyzji”, robi to biblioteka według rodzaju zmiany:

| Rodzaj | Co się dzieje |
|---|---|
| forma: interpunkcja, wielkość liter | wchodzi, w raporcie liczba (`form`) |
| drobna: literówka, końcówka, ogonki, pisownia łączna | wchodzi, w raporcie lista „było → jest” (`minor`) |
| istotna: inne słowo, liczba, przeczenie, nazwa własna, dodane lub usunięte słowa | **nie wchodzi**, czeka w `pending` (najwyżej 15), reszta w `uncertain` |

- `"ok": true` dodajesz tylko wtedy, gdy nazwa jest w słowniku podanym przez użytkownika albo użytkownik już o tej zmianie zdecydował.
- Interpunkcja ma znaczenie dla podziału na napisy: uzupełnij brakujące kropki i przecinki, zwłaszcza na końcach zdań i przed „że”, „który”, „bo”, „żeby”.
- Nie poprawiasz stylu. Gwarę, mowę potoczną i powtórzenia zostawiasz, chyba że użytkownik zdecyduje inaczej.
- Jeśli słowo wygląda na przekręcone, a nie wiesz, co padło, dodaj najlepszą propozycję. Trafi do decyzji.
- Jeśli materiał zaczyna się w połowie zdania, zaproponuj wielokropek.
- **Usunięcia:** tekst piosenek, szumy, przypadkowe słowa z tła pokazujesz w tabeli decyzji razem z `pending`. Do `drop` trafiają dopiero po akceptacji.
- **Mówcy:** jeśli wykryto jednego mówcę, a tekst wygląda na rozmowę (pytania i odpowiedzi), pytasz, kto mówi które kwestie, i używasz `speakers`.
- **Podziału na napisy nie planujesz.** Biblioteka układa napisy z całych zdań, granice jednostek `U` jej nie wiążą. `split` i `join` służą tylko do wyjątków.

Plan (biblioteka zapisuje go w `W/plan.json` przy `build`):
```json
{"edits":[{"u":3,"old":"odra","new":"Odra"}, {"u":5,"old":"to","new":"To","nth":1}],
 "drop":[12], "speakers":{"31":"B"},
 "split":[{"u":9,"before":"miałam"}], "join":[4]}
```
- `old` to dokładny fragment jednostki `u`, z sąsiednim słowem, jeśli samo słowo się powtarza. Gdy fragment występuje kilka razy, biblioteka zgłosi błąd. Podaj wtedy dłuższy fragment albo `nth` (które wystąpienie).
- `new` może mieć inną liczbę słów, czasy rozkładają się proporcjonalnie.
- `split.before` wymusza nowy napis od tego miejsca. `join: [n]` pozwala Un i Un+1 trafić do jednego napisu mimo końca zdania.

Jeśli użytkownik poprosi o pełny przegląd, pokaż tabelę ze wszystkimi korektami przed `build`.

## Krok 4 – budowa SRT
1. `r = build(W, plan, profil, max_chars, max_lines, density="pelne", per_speaker=False)`. Bez `max_chars` i `max_lines` biblioteka bierze układ z orientacji timeline'u.
   - `density="pelne"` (domyślnie): jak najpełniejsze napisy w granicach układu.
   - `density="krotkie"`: mocniejsze cięcie, jeden wiersz (24 zn w pionie). Jeszcze krócej: dodaj np. `max_chars=16`.
   - Jeśli `r["errors"]` nie jest puste, popraw plan i powtórz.
2. **Decyzje.** Jeśli `r["pending"]` nie jest puste albo są usunięcia do potwierdzenia, pokaż jedną tabelę: nr | TC | było | propozycja. Potem `r = rebuild(W, accept=[numery id])`, `accept="all"` albo `accept=[]`; usunięcia dodaj w `plan_patch={"drop":[...]}`. Gdy nie ma nic do decyzji, nie pytasz.
3. **Kontrola łamania.** Przeczytaj cały `r["preview"]` (`N<numer> czas wiersz / wiersz`) i popraw tylko złe miejsca, wszystkie w jednym wywołaniu:
   ```python
   r = relayout(W, [{"n": 12, "text": "pierwszy wiersz / drugi wiersz"},
                    {"n": [20, 21], "text": "wiersz / wiersz | wiersz / wiersz"}])
   ```
   `/` to nowy wiersz, `|` nowy napis, `n` to numery z ostatniego podglądu. Słów nie zmieniasz. Błędne pozycje wracają w `r["layout_errors"]`, reszta jest zastosowana. Jeden przebieg wystarczy, nie poleruj w pętli.

   Szukasz:
   - rozdzielonych par: przymiotnik i rzeczownik, imię i nazwisko, liczba i to, co liczy, człony nazwy, czasownik i „się”, „będzie” i czasownik,
   - spójnika, przyimka albo „nie” na końcu wiersza lub napisu,
   - napisu, który zaczyna nową myśl i urywa ją po 1–2 słowach,
   - samotnego słowa w wierszu lub napisie, gdy zmieściłoby się obok.

   Dobrze złamanych nie ruszasz, nawet jeśli da się inaczej.
4. Dla każdego pliku z końcowego `r["files"]` wywołaj `import_srt(project, plik)`. Klip trafia do binu „Napisy” i zostaje zaznaczony, a playhead staje na początku timeline'u. Importujesz tylko ostatnią wersję, nie robocze z punktów 1–3.
5. Pokaż użytkownikowi:
   - podgląd (`r["preview"]`; przy dużej liczbie pierwsze 20 napisów),
   - `r["minor"]` jako krótką listę „TC było → jest”, `r["form"]` jako liczbę, `r["uncertain"]` z TC jako miejsca do sprawdzenia,
   - `r["warnings"]` (ważne: szybkość, wiszące słowa, cięcia, czasy), krótko pogrupowane, z timecode'ami,
   - `r["warnings_soft"]` (szybciej niż zalecane, ale w limicie) tylko jako liczba. Nie wymieniaj ich, chyba że użytkownik zapyta,
   - ścieżki plików.

   Liczby i timecode'y w raporcie bierzesz z wyniku biblioteki (`len(...)`), nie liczysz ich sam z podglądu. `uncertain` bierzesz z pierwszego `build`, bo po decyzji lista jest pusta.

Pliki:
- `files`: SRT do wstawienia w Resolve. Czasy są bezwzględnym timecode'em timeline'u, bo tak czyta je „Insert … Using Timecode”.
- `delivery`: wersja od 00:00:00 dla klienta (`*_od_zera.srt`). Powstaje tylko wtedy, gdy timeline nie startuje od zera.

Co już robi biblioteka: wybiera podział na napisy i łamanie wierszy razem, dla całego zdania naraz (składnia, pauzy, cięcia obrazu, szybkość czytania), nie łączy różnych zdań ani mówców w jednym napisie, przyciąga do cięć, liczy styk i podtrzymanie, pożycza czas od sąsiadów, pokazuje timecode drop-frame w podglądzie.

## Krok 5 – wstawienie i weryfikacja
1. Poproś użytkownika o jeden klik: w Media Poolu prawy klik na zaznaczonym klipie SRT → **Insert Selected Subtitles to Timeline Using Timecode**.
   - Nie używaj `AppendToTimeline`, bo dokłada napisy na koniec timeline'u.
   - Sterowanie ekranem tylko na wyraźną prośbę użytkownika.
2. `verify(project, plik)` zwraca `ok`, liczbę napisów i przesunięcie pierwszego i ostatniego.
   - Jeśli przesunięcie jest różne od zera, a FPS nie jest całkowity (23,976 / 29,97 / 59,94): poproś o usunięcie wstawionych napisów, `rebuild(W, tc_clock=True)`, zaimportuj, poproś o ponowne wstawienie i sprawdź jeszcze raz.
   - W innym wypadku zgłoś przesunięcie użytkownikowi.
3. `restore(resolve, project, W)`.

## Przebudowa (bez renderu i transkrypcji)
Gdy użytkownik po obejrzeniu chce coś zmienić w tym samym przebiegu:
- mocniejsze cięcie, np. do rolek: `rebuild(W, density="krotkie")`, jeszcze krócej `rebuild(W, density="krotkie", max_chars=16)`, powrót `rebuild(W, density="pelne")`;
- inne parametry: `rebuild(W, profile="netflix")`, `rebuild(W, max_chars=37, max_lines=1)`;
- łamanie w konkretnym miejscu: `relayout(W, [...])`;
- dodatkowe korekty: `rebuild(W, plan_patch={"edits":[...], "drop":[...]})`.

Ręczne układy z `relayout` obowiązują dla tego samego układu i gęstości. Po ich zmianie biblioteka zwraca `layout_skipped`, a ty robisz kontrolę łamania jeszcze raz.

Potem `import_srt`, prośba o usunięcie poprzedniej ścieżki napisów i wstawienie nowej, `verify`. Każda przebudowa zapisuje nowy plik `_v2`, `_v3`…; poprzednie zostają.

## Raport końcowy (krótko)
- pliki SRT (do Resolve i dla klienta), ścieżka napisów,
- profil, znaki × wiersze, gęstość, jeśli „krótkie”, liczba napisów, korekty: przyjęte decyzje, drobne „było → jest”, liczba zmian formy, miejsca niepewne z TC,
- ważne ostrzeżenia z timecode'ami, miękkie tylko liczbą,
- nic o krokach, które przeszły bez problemu.

## Funkcje biblioteki (ściąga)
`check_env(resolve)`, `inventory(project)`, `find_abandoned(project, folder=None)`, `default_folder(nazwa)`, `new_workdir(folder, nazwa)`, `snapshot(resolve, project, W, force=False)`, `start_render(project, W, ścieżki)`, `render_done(project, job)`, `import_and_transcribe(resolve, project, W, wav, speakers=True)`, `wait_transcription(project, wav, wait_s=50)`, `export_words(project, W, wav, track_label=None)`, `prepare(W, profil)`, `build(W, plan, profile, max_chars, max_lines, density="pelne", per_speaker=False, tc_clock=False)`, `rebuild(W, plan_patch=None, accept=None, **parametry)`, `relayout(W, poprawki)`, `import_srt(project, plik)`, `verify(project, plik)`, `restore(resolve, project, W)`.

## Fakty o Resolve 21.1 (sprawdzone)
- `TranscribeAudio` działa tylko na stronie Edit. Daje czasy pojedynczych słów, ale pierwsze słowo po ciszy bywa rozciągnięte (biblioteka to koryguje).
- Język polski transkrypcji przyjmuje się dopiero po włączeniu `transcriptionExtendedLanguageSupport`. Biblioteka to robi, sprawdza i przywraca na końcu.
- Render WAV: `SetCurrentRenderFormatAndCodec("wav", …)` zwraca False, więc biblioteka ustawia format przez `SetRenderSettings` i tryb Single clip.
- SRT importuje się przez `ImportMedia([ścieżka])`. Forma ze słownikiem `{"FilePath": …}` nie działa.
- Create Subtitles from Audio: polski wymaga włączenia „Use experimental languages” w Resolve. Nie daje czasu słów, więc używaj tylko na życzenie, jako kontrolę brakujących słów, na duplikacie timeline'u.
