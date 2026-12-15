# Etap 7: Trening dla każdego

Specyfikacja: `docs/DOKUMENTACJA.md`, rozdział 5 (5.8 „Wiele planów i tryb ogólny”, 5.9 „Kreator planu”).

Cel: zakładka Trening przestaje być tylko trackerem planu AMP 2027. Użytkownik może mieć kilka planów (np. plan trójbojowy i plan ogólny na redukcję), przełączać aktywny i prowadzić plan bez zawodów, maksów treningowych i podejść. Kierunek z wizji produktu: asystent zdrowia także dla osób, które nie startują w trójboju.

Krok 1A (wygląd OLED Treningu, 14.12.2026) był przed tym etapem.

| Krok | Zakres | Stan |
|---|---|---|
| 1B | Wiele planów w bazie (aktywny, zapisane, archiwum), tryb `general` bez zawodów i TM, podpowiedź progresji, objętość tygodnia na partie i rekordy ćwiczeń, przełącznik planu i widok „Postęp” | kod gotowy 14.12.2026; sprawdzony w Chrome na zmyślonych danych, nie na iPhonie |
| 2 | Kreator: wybór metody, kwestionariusz w 4 krokach z podpowiedziami z Profilu, deterministyczny silnik gotowych planów ogólnych bez AI (`source = "preset"`), podgląd i zapis, „+ Nowy plan” w przełączniku | kod gotowy 15.12.2026; sprawdzony w Chrome (390×844) na pustej bazie, nie na iPhonie |
| 3 | AI: szkic planu z kwestionariusza (`source = "ai"`); model zwraca strukturę zgodną ze schematem, liczby (serie, zakresy, progresję) sprawdza i poprawia kod; plan zatwierdza użytkownik | do zrobienia |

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
