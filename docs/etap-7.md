# Etap 7: Trening dla każdego

Specyfikacja: `docs/DOKUMENTACJA.md`, rozdział 5 (5.8 „Wiele planów i tryb ogólny”, 5.9 „Kreator planu”) i rozdział 7 (zadania AI).

Cel: zakładka Trening przestaje być tylko trackerem planu AMP 2027. Użytkownik może mieć kilka planów (np. plan trójbojowy i plan ogólny na redukcję), przełączać aktywny i prowadzić plan bez zawodów, maksów treningowych i podejść. Kierunek z wizji produktu: asystent zdrowia także dla osób, które nie startują w trójboju.

Krok 1A (wygląd OLED Treningu, 14.12.2026) był przed tym etapem.

| Krok | Zakres | Stan |
|---|---|---|
| 1B | Wiele planów w bazie (aktywny, zapisane, archiwum), tryb `general` bez zawodów i TM, podpowiedź progresji, objętość tygodnia na partie i rekordy ćwiczeń, przełącznik planu i widok „Postęp” | kod gotowy 14.12.2026; sprawdzony w Chrome na zmyślonych danych, nie na iPhonie |
| 2 | Kreator: wybór metody, kwestionariusz w 4 krokach z podpowiedziami z Profilu, deterministyczny silnik gotowych planów ogólnych bez AI (`source = "preset"`), podgląd i zapis, „+ Nowy plan” w przełączniku | kod gotowy 15.12.2026; sprawdzony w Chrome (390×844) na pustej bazie, nie na iPhonie |
| 3 | AI: szkic planu z kwestionariusza (`source = "ai"`); model zwraca strukturę zgodną ze schematem, liczby (serie, zakresy, progresję) sprawdza i poprawia kod; plan zatwierdza użytkownik | kod gotowy 15.12.2026; sprawdzony w Chrome (390×844) z prawdziwym modelem Gemini na zmyślonym kwestionariuszu, nie na iPhonie |
| 4 | Plan własny „Ułożę sam” (`source = "manual"`): dni i ćwiczenia z katalogu albo własne, deterministyczna analiza planu w kodzie (czas, serie na partię, proporcje, regeneracja), opcjonalna ocena AI przed zapisem | kod gotowy 17.12.2026; sprawdzony w Chrome (390×844) na pustej bazie z prawdziwym modelem Gemini (zmyślony plan), nie na iPhonie |

## Krok 1B: wiele planów i tryb general

1. **Baza.** Tabela `plan` dostaje `mode` (`powerlifting` | `general`), `source` (`import` | `preset` | `ai` | `manual`), `is_active`, `created_at`, `archived_at` (migracja `0024`; istniejący plan staje się aktywny). Dziennik, przełożenia, ustawienia i analizy wideo już były przypisane do planu (`plan_id`), więc każdy plan ma własne.
2. **Aktywny plan.** Wszystkie widoki (Trening, Dziś, Coach, cel płynów, masa ciała z sesji) czytają aktywny plan. Import pliku z nazwą istniejącego planu aktualizuje go w miejscu, jak dotąd plan AMP 2027 (dziennik, TM i przełożenia zostają); plik z inną nazwą tworzy nowy plan i robi go aktywnym. Żaden import nie kasuje innych planów ani ich dzienników.
3. **API:** `GET /api/training/plans` (plany z postępem), `PUT /api/training/plans/{id}/activate`, `DELETE /api/training/plans/{id}` (archiwizacja: plan znika z listy, wiersz i dziennik zostają w bazie), `GET /api/training/progress` (objętość tygodni na partie, rekordy ćwiczeń).
4. **Tryb general** (`meta.mode = "general"` w pliku planu): bez dat testu i zawodów, bez `training_max` i `attempts`. Ćwiczenia mają partię (`muscle_group`) i zakres powtórzeń z RPE (np. `8-10`, RPE `7-8`).
5. **Podpowiedź progresji** (`core/progression.py`, podwójna progresja): po ostatnim wpisie tego ćwiczenia kod podpowiada dobicie powtórzeń w zakresie albo dołożenie ciężaru po górnej granicy przy RPE w normie.
6. **Frontend:** pigułka „Nazwa planu ▾” nad przełącznikiem widoków (lista planów, zmiana aktywnego, archiwizacja; miejsce na „+ Nowy plan” w kroku 2). Plan ogólny ma widoki Sesja · Plan · Postęp · Zasady, bez odliczania do zawodów, z prostą osią tygodni w „Plan”, objętością na partie (świecące paski) i rekordami w „Postęp”, a na karcie ćwiczenia partię i podpowiedź progresji. Plan trójbojowy wygląda jak po kroku 1A.

Zmiana aktywnego planu i archiwizacja wymagają sieci (jak import pliku): po przełączeniu cały Trening wczytuje się na nowo. Dopóki w kolejce offline czekają zapisy treningu albo analizy wideo, przełączenie, archiwizacja i wybór pliku planu są zablokowane, bo te zapisy trafiają do aktywnego planu. Poprawki po przeglądzie (14.12.2026): import wraca do sesji zamiast do tygodnia poprzedniego planu, a Coach, Waga na start, cel płynów i historia wideo odświeżają się po każdej zmianie planu.

## Co sprawdzić na iPhonie (krok 1B)

1. „Nowa wersja aplikacji” → Trening wygląda jak wcześniej, nad przełącznikiem widoków jest pigułka z nazwą planu AMP. Dziennik, TM, przełożenia i zapisane analizy wideo są na miejscu.
2. Wgraj plik planu AMP jeszcze raz (Plan → „Wczytaj plan z pliku”): na liście planów nadal jest jeden plan AMP, dziennik zostaje.
3. Wgraj plik planu ogólnego (przykład w `docs/DOKUMENTACJA.md`, 5.8): staje się aktywny. Widoki to Sesja · Plan · Postęp · Zasady, nie ma odliczania do zawodów. Na karcie ćwiczenia jest partia, po pierwszym wpisie w kolejnym tygodniu pojawia się podpowiedź progresji.
4. Odhacz ćwiczenia w trybie samolotowym, zamknij aplikację, otwórz z siecią: wpisy się wysyłają, a „Postęp” pokazuje serie tej partii.
5. Pigułka planu → wybierz plan AMP: wraca trójbojowy Trening z dziennikiem. Dziś i Coach pokazują treningi aktywnego planu.
6. Odhacz ćwiczenie w trybie samolotowym i otwórz pigułkę planu: lista mówi, że czekają zapisy, nie da się przełączyć planu ani wybrać pliku (także w Profilu). Po włączeniu sieci zapisy się wysyłają i wszystko działa. To samo po zapisaniu analizy wideo bez sieci.
7. Pigułka planu → „Archiwizuj” przy planie ogólnym: znika z listy, plan AMP zostaje aktywny.
8. Otwórz Tydzień 9 planu AMP i wgraj z listy planów krótszy plan ogólny: lista się zamyka, Trening pokazuje sesję nowego planu (bez błędu i bez starego tygodnia).
9. Przełącz z planu ogólnego na AMP i otwórz Coacha, Zdrowie → Waga na start i Dietę → Płyny: pokazują dane planu AMP (zawody, tydzień startowy, cel płynów z treningu AMP).

## Krok 2: kreator planu z gotowych schematów

1. **Katalog ćwiczeń** (`core/exercise_catalog.py`, 83 ćwiczenia): nazwa, partia, wzorzec ruchu, wymagany sprzęt, ograniczenia, przy których odpada, krok ciężaru, czy wielostawowe, wskazówka techniki.
2. **Silnik** (`core/plan_builder.py`, czysty, bez AI): 11 układów (FBW 2×/3×, Góra / Dół 4×, Push / Pull 4×, PPL + Góra / Dół 5×, PPL 6×, Powerbuilding 4×, Siła SBD 3×/4×, Siła pod inny sport 2×/3×), serie skalowane stażem, celem, innym sportem i priorytetem, przycinanie do czasu sesji (najpierw akcesoria), zamienniki przy sprzęcie i ograniczeniach z ostrzeżeniem, dni tygodnia z dala od innego sportu, rozładowanie przy 8 i 12 tygodniach, zasady planu. Testy: macierz celów × dni × sprzętu × ograniczeń, każdy plan przechodzi `plan_errors` i `build_season`.
3. **API:** `POST /api/training/builder/preset/preview` (podgląd, nic nie zapisuje) i `POST /api/training/builder/commit` (zawsze nowy aktywny plan, unikalna nazwa z „(2)”).
4. **Frontend** (`web/src/features/training/builder/`, style w `web/src/styles/builder.css`): ekran wyboru metody (gotowe działa, AI i własny „Wkrótce”, import pliku), kwestionariusz w stanie komponentu (adres się nie zmienia), podgląd z nazwą, dopasowaniami, ostrzeżeniami, seriami na partię i dniami pierwszego tygodnia. Kreator jest na pustym Treningu i pod „+ Nowy plan” w liście planów.
5. **Poprawka:** po zmianie planu (import, przełączenie, kreator) Trening nie pyta już o tydzień pod indeksem poprzedniego planu (przejściowe 404): `resetAfterPlanChange` najpierw usuwa tygodnie z pamięci, a widok wraca do sesji przed odświeżeniem.

## Co sprawdzić na iPhonie (krok 2)

1. „Nowa wersja aplikacji” → Trening → pigułka planu: pod listą jest zielone „+ Nowy plan”. Stuknij: ekran „Nowy plan” z trzema kartami i linkiem „Wczytaj plan z pliku JSON”. Karty „Ułóż z AI” i „Ułożę sam” nie reagują.
2. „Dopasuj z gotowych”: krok 1 z 4, napis „Podpowiedziane z Profilu — możesz zmienić”, a cel, liczba i długość treningów zgadzają się z Profilem. Przejdź wszystkie kroki: nic nie wychodzi poza ekran w poziomie, przyciski „Wstecz” / „Dalej” są zawsze widoczne na dole i nic nie prześwituje pod nimi.
3. W kroku 2 zaznacz 2 dni przy 3 treningach: „Dalej” jest wyłączone z żółtym komunikatem; odznacz albo dobierz trzeci dzień. Wybierz inny sport i jego dni.
4. W kroku 4 stuknij datę startu: otwiera się systemowy wybór daty iOS, wybrana data zostaje.
5. „Pokaż plan”: podgląd z nazwą, liczbami, „Co dopasowaliśmy”, paskami serii i dniami do rozwinięcia. „Zmień odpowiedzi” wraca z zachowanymi odpowiedziami.
6. Zmień nazwę i „Zapisz i aktywuj plan”: Trening pokazuje sesję nowego planu bez błędu, pigułka ma nową nazwę, poprzedni plan jest na liście z dziennikiem. Profil się nie zmienił.
7. Odhacz ćwiczenie w trybie samolotowym, otwórz pigułkę: „+ Nowy plan” jest wyłączony; w podglądzie kreatora „Zapisz i aktywuj plan” też, z komunikatem o czekających zapisach. Po włączeniu sieci wszystko działa.
8. W trybie samolotowym „Pokaż plan” od razu pokazuje „Brak połączenia z serwerem.” (nic nie czeka w tle), a aplikacja nie pyta ponownie o kamerę przy przechodzeniu między krokami (adres się nie zmienia).
9. Na pustej bazie Trening od razu pokazuje „Ułóż pierwszy plan”.

## Krok 3: „Ułóż z AI”

1. **Zasada:** model nie generuje 12 tygodni, nie zwraca identyfikatorów z bazy i nie omija sprzętu ani ograniczeń. Kod liczy ograniczenia (`compute_constraints`) i daje modelowi tylko dozwolone klucze katalogu; model zwraca szkic jednego tygodnia z uzasadnieniem; kod (`compile_ai_blueprint`) sprawdza, poprawia i rozwija go w plan.
2. **Warstwa AI:** zadanie `Task.PLAN_BUILD` (Claude Sonnet, zapasowo Gemini Flash-Lite, potem Flash), schemat `AiPlanBlueprint` (`ai/schemas.py`), polecenie `ai/plan_prompts.py`: uwagi i prośba o poprawkę jako oznaczone dane użytkownika, po polsku, bez diagnoz medycznych.
3. **Kompilator** (`core/plan_builder.py`): klucze spoza katalogu odpadają, niedozwolone ćwiczenia są zamieniane na ten sam wzorzec ruchu (albo odpadają), powtórki w dniu odpadają, serie 2–5, błędne powtórzenia dostają domyślne, partie ponad tygodniowe maksimum tracą serie, za długie dni są skracane jak w gotowych planach, dni tygodnia z odpowiedzi wygrywają, `day_offset` od daty startu, realne minuty, rozładowanie, zasady z uzasadnieniem. Zła liczba dni albo pusty dzień → błąd 502. Wspólny ogon z gotowymi planami (`_assemble`), więc oba źródła dają ten sam format.
4. **API:** `POST /api/training/builder/ai/preview` (`async def`, licznik kosztów przez `run_logged`; 429 / 503 / 502 z komunikatem po polsku, który proponuje gotowe plany), `commit` przyjmuje `source: "ai"`.
5. **Frontend:** karta „Ułóż z AI” działa i otwiera ten sam kwestionariusz w trybie AI (fioletowe uwagi z podpowiedzią, przycisk „Ułóż plan z AI”, „AI układa plan…”), przy błędzie „Ułóż z gotowych zamiast AI”; podgląd z kartą „Dlaczego taki plan” i sekcją „Popraw z AI”. Zapis jak w kroku 2 (blokada przy zapisach w kolejce), zużycie AI w Profilu ma pozycję „Plan treningowy z AI”.
6. **Poprawka przy okazji:** plakietka „niewysłane” w nagłówku liczy tylko zapisy kolejki offline (z `mutationKey`). Wcześniej czekanie na model pokazywało „niewysłane: 1”, choć nic nie czekało w kolejce.

Dni planu z AI zostają przy dniach tygodnia, które wybrał model (o ile nie kolidują z innym sportem), więc przy starcie w środku tygodnia pierwszy trening (kod A) może mieć tytuł drugiego dnia szkicu.

Poprawki po przeglądzie (15.12.2026): akcje wymagające sieci (kreator, plan z AI, import, zmiana i archiwizacja planu, data startu) mają `ONLINE_MUTATION` (`retry: false`), więc brak sieci albo błąd 502/503 od razu daje komunikat zamiast ponowień (przy AI także kolejnych płatnych wywołań); „Wstecz” jest wyłączone w trakcie wywołania, a zmiana kroku chowa błąd i przycisk „Ułóż z gotowych zamiast AI”.

## Co sprawdzić na iPhonie (krok 3)

1. „Nowa wersja aplikacji” → Trening → pigułka planu → „+ Nowy plan”: karta „Ułóż z AI” jest fioletowa, bez „Wkrótce”, i reaguje; „Ułożę sam” nadal ma „Wkrótce”.
2. „Ułóż z AI” → krok 3: pole uwag ma fioletową ramkę i podpowiedź „AI weźmie te uwagi pod uwagę…”. Wpisz np. ulubione i nielubiane ćwiczenie.
3. Krok 4: fioletowy przycisk „Ułóż plan z AI”. Po stuknięciu „AI układa plan…” i „To trwa zwykle kilkanaście sekund.”; w nagłówku nie pojawia się „niewysłane”.
4. Podgląd: nagłówek „Podgląd planu z AI”, fioletowa karta „Dlaczego taki plan” odnosi się do uwag, nic nie wychodzi poza ekran w poziomie.
5. „Popraw z AI”: wpisz prośbę (np. „Więcej pleców, mniej ramion.”) i „Popraw plan”: przyciski na dole są wyłączone na czas poprawki, potem podgląd pokazuje poprawiony plan.
6. W trybie samolotowym „Ułóż plan z AI” pokazuje błąd i przycisk „Ułóż z gotowych zamiast AI”; po włączeniu sieci ten przycisk daje gotowy plan z tych samych odpowiedzi (zielony podgląd bez karty AI).
7. Odhacz ćwiczenie w trybie samolotowym, wróć do podglądu planu z AI: „Zapisz i aktywuj plan” jest wyłączony z komunikatem o czekających zapisach. Po włączeniu sieci zapis działa.
8. „Zapisz i aktywuj plan”: Trening pokazuje sesję nowego planu, pigułka ma jego nazwę, poprzedni plan jest na liście z dziennikiem; na karcie ćwiczenia jest wskazówka z planu.
9. Profil → zużycie AI: jest pozycja „Plan treningowy z AI” z wywołaniami z tego testu.
10. W trybie samolotowym „Ułóż plan z AI”, zmiana planu w pigułce i „Wczytaj plan z pliku” od razu pokazują „Brak połączenia z serwerem.” (bez kręcenia się w nieskończoność). Po błędzie AI „Wstecz” chowa komunikat i przycisk „Ułóż z gotowych zamiast AI”; w trakcie „AI układa plan…” „Wstecz” jest wyłączone.

## Krok 4: „Ułożę sam”

1. **Zasada:** całe układanie i liczby działają bez AI (pod przyszłą wersję darmową). Kod liczy czas każdej sesji, serie na partię i ostrzeżenia o układzie; opcjonalna ocena AI dostaje te fakty i tylko je komentuje (AGENTS.md, zasady 1, 2 i 8).
2. **Silnik** (`core/plan_builder.py`): `compile_manual_plan` (`ManualPlanInput` → ten sam format co gotowe plany i plan z AI przez `_assemble`; błędy jako `ManualPlanInvalid` z komunikatem po polsku), `analyze_manual_plan` (ponad 20 serii na partię, dzień ponad 90 min, duża partia bez serii, pchanie wobec przyciągania, przód wobec tyłu uda, ta sama grupa dzień po dniu także Nd → Pn) i `manual_spec_from_plan` (plan z podglądu z powrotem w dane wejściowe, żeby ocena liczyła wszystko od nowa). Własne ćwiczenia mają partię z listy albo „Inne” (nowa pozycja w seriach na partię).
3. **AI:** zadanie `Task.PLAN_REVIEW` (Claude Sonnet, zapasowo Gemini Flash-Lite, potem Flash), schemat `AiPlanReview` (werdykt, zdanie, do 3 mocnych stron, do 4 poprawek), polecenie `plan_review_prompt` w `ai/plan_prompts.py` (fakty z kodu, tydzień i własne nazwy jako dane użytkownika, zakaz przeliczania i diagnoz).
4. **API:** `GET /api/training/builder/catalog`, `POST /api/training/builder/manual/preview` (422 przy błędnym planie), `POST /api/training/builder/manual/review` (`async def`, `release` + `run_logged`, 429/503/502 z komunikatem, że plan można zapisać bez oceny), `commit` przyjmuje `source: "manual"`.
5. **Frontend:** karta „Ułożę sam” działa (wszystkie trzy metody aktywne). `ManualBuilder.tsx` (nazwa, długość bloku, data startu, zwijane „Cel i staż”, karty dni z dniami tygodnia, ćwiczenia z polami Serie / Powt. / RPE i przyciskami ↑ ↓ ×), `ExercisePicker.tsx` (szukanie bez polskich znaków, pigułki partii, własne ćwiczenie), podgląd w istniejącym `PlanPreview.tsx` z „Wróć do edycji” i fioletową kartą „Oceń plan z AI”. Podgląd i ocena używają `ONLINE_MUTATION`. Zużycie AI w Profilu ma pozycję „Ocena własnego planu (AI)”.

## Co sprawdzić na iPhonie (krok 4)

1. „Nowa wersja aplikacji” → Trening → pigułka planu → „+ Nowy plan”: trzy aktywne karty, „Ułożę sam” bez „Wkrótce”.
2. „Ułożę sam”: ekran „Własny plan” z dwoma dniami (Pn, Cz). Nic nie wychodzi poza ekran w poziomie, przycisk „Pokaż podgląd” jest na dole i jest wyłączony z komunikatem „„Dzień 1” nie ma ćwiczeń.”.
3. Stuknij datę startu: systemowy wybór daty iOS. Rozwiń „Cel i staż”, wybierz cel i staż.
4. „+ Dodaj ćwiczenie”: wpisz „wioslowanie” (bez polskich znaków) i przewiń pigułki partii w bok palcem. Stuknij dwa ćwiczenia: przy obu pojawia się „Dodane”, wybór zostaje otwarty. Dodaj własne ćwiczenie z partią „Plecy”, potem „Gotowe”: ekran wraca do tego samego dnia. Wpisanie jako własnego ćwiczenia nazwy już dodanej z katalogu pokazuje „To ćwiczenie już jest w tym dniu.”
5. W karcie dnia zmień serie (klawiatura numeryczna) i RPE (zwykła klawiatura, da się wpisać zakres 7-8), przesuń ćwiczenie strzałkami ↑ / ↓, usuń jedno ×. Przyciski łatwo trafić kciukiem.
6. Zmień dzień tygodnia drugiego dnia: dzień zajęty przez pierwszy jest przekreślony i nie da się go wybrać. „+ Dodaj dzień” dodaje dzień w wolnym dniu tygodnia.
7. „Pokaż podgląd”: „Podgląd własnego planu”, serie na partię, szacunek minut i ostrzeżenia (np. brak pośladków).
8. „Oceń plan z AI”: „AI ocenia plan…”, potem werdykt z kolorem, zdanie, „Mocne strony” i „Do poprawy”. W nagłówku nie pojawia się „niewysłane”.
9. „Wróć do edycji”: plan jest taki, jak był. Popraw coś i „Pokaż podgląd”: stara ocena zniknęła, można ocenić ponownie.
10. W trybie samolotowym „Pokaż podgląd” i „Oceń plan z AI” od razu pokazują „Brak połączenia z serwerem.” (bez kręcenia się); plan w edycji zostaje.
11. Odhacz ćwiczenie w trybie samolotowym, wróć do podglądu: „Zapisz i aktywuj plan” jest wyłączony z komunikatem o czekających zapisach. Po włączeniu sieci zapis działa.
12. „Zapisz i aktywuj plan”: Trening pokazuje sesję nowego planu, własne ćwiczenie ma kartę (bez wskazówki techniki), poprzedni plan jest na liście z dziennikiem. Profil → zużycie AI ma „Ocena własnego planu (AI)”.
