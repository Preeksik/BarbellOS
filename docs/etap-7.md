# Etap 7: Trening dla każdego

Specyfikacja: `docs/DOKUMENTACJA.md`, rozdział 5 (5.8 „Wiele planów i tryb ogólny”).

Cel: zakładka Trening przestaje być tylko trackerem planu AMP 2027. Użytkownik może mieć kilka planów (np. plan trójbojowy i plan ogólny na redukcję), przełączać aktywny i prowadzić plan bez zawodów, maksów treningowych i podejść. Kierunek z wizji produktu: asystent zdrowia także dla osób, które nie startują w trójboju.

Krok 1A (wygląd OLED Treningu, 14.12.2026) był przed tym etapem.

| Krok | Zakres | Stan |
|---|---|---|
| 1B | Wiele planów w bazie (aktywny, zapisane, archiwum), tryb `general` bez zawodów i TM, podpowiedź progresji, objętość tygodnia na partie i rekordy ćwiczeń, przełącznik planu i widok „Postęp” | kod gotowy 14.12.2026; sprawdzony w Chrome na zmyślonych danych, nie na iPhonie |
| 2 | Kwestionariusz (cel, staż, dni w tygodniu, sprzęt, ograniczenia) i gotowe plany ogólne w repo (`source = "preset"`), „+ Nowy plan” w przełączniku | do zrobienia |
| 3 | AI: szkic planu z kwestionariusza (`source = "ai"`); model zwraca strukturę zgodną ze schematem, liczby (serie, zakresy, progresję) sprawdza i poprawia kod; plan zatwierdza użytkownik | do zrobienia |

## Krok 1B: wiele planów i tryb general

1. **Baza.** Tabela `plan` dostaje `mode` (`powerlifting` | `general`), `source` (`import` | `preset` | `ai` | `manual`), `is_active`, `created_at`, `archived_at` (migracja `0024`; istniejący plan staje się aktywny). Dziennik, przełożenia, ustawienia i analizy wideo już były przypisane do planu (`plan_id`), więc każdy plan ma własne.
2. **Aktywny plan.** Wszystkie widoki (Trening, Dziś, Coach, cel płynów, masa ciała z sesji) czytają aktywny plan. Import pliku z nazwą istniejącego planu aktualizuje go w miejscu, jak dotąd plan AMP 2027 (dziennik, TM i przełożenia zostają); plik z inną nazwą tworzy nowy plan i robi go aktywnym. Żaden import nie kasuje innych planów ani ich dzienników.
3. **API:** `GET /api/training/plans` (plany z postępem), `PUT /api/training/plans/{id}/activate`, `DELETE /api/training/plans/{id}` (archiwizacja: plan znika z listy, wiersz i dziennik zostają w bazie), `GET /api/training/progress` (objętość tygodni na partie, rekordy ćwiczeń).
4. **Tryb general** (`meta.mode = "general"` w pliku planu): bez dat testu i zawodów, bez `training_max` i `attempts`. Ćwiczenia mają partię (`muscle_group`) i zakres powtórzeń z RPE (np. `8-10`, RPE `7-8`).
5. **Podpowiedź progresji** (`core/progression.py`, podwójna progresja): po ostatnim wpisie tego ćwiczenia kod podpowiada dobicie powtórzeń w zakresie albo dołożenie ciężaru po górnej granicy przy RPE w normie.
6. **Frontend:** pigułka „Nazwa planu ▾” nad przełącznikiem widoków (lista planów, zmiana aktywnego, archiwizacja; miejsce na „+ Nowy plan” w kroku 2). Plan ogólny ma widoki Sesja · Plan · Postęp · Zasady, bez odliczania do zawodów, z prostą osią tygodni w „Plan”, objętością na partie (świecące paski) i rekordami w „Postęp”, a na karcie ćwiczenia partię i podpowiedź progresji. Plan trójbojowy wygląda jak po kroku 1A.

Zmiana aktywnego planu i archiwizacja wymagają sieci (jak import pliku): po przełączeniu cały Trening wczytuje się na nowo. Dopóki w kolejce offline czekają zapisy treningu, przełączenie jest zablokowane, bo wpisy trafiają do aktywnego planu.

## Co sprawdzić na iPhonie (krok 1B)

1. „Nowa wersja aplikacji” → Trening wygląda jak wcześniej, nad przełącznikiem widoków jest pigułka z nazwą planu AMP. Dziennik, TM, przełożenia i zapisane analizy wideo są na miejscu.
2. Wgraj plik planu AMP jeszcze raz (Plan → „Wczytaj plan z pliku”): na liście planów nadal jest jeden plan AMP, dziennik zostaje.
3. Wgraj plik planu ogólnego (przykład w `docs/DOKUMENTACJA.md`, 5.8): staje się aktywny. Widoki to Sesja · Plan · Postęp · Zasady, nie ma odliczania do zawodów. Na karcie ćwiczenia jest partia, po pierwszym wpisie w kolejnym tygodniu pojawia się podpowiedź progresji.
4. Odhacz ćwiczenia w trybie samolotowym, zamknij aplikację, otwórz z siecią: wpisy się wysyłają, a „Postęp” pokazuje serie tej partii.
5. Pigułka planu → wybierz plan AMP: wraca trójbojowy Trening z dziennikiem. Dziś i Coach pokazują treningi aktywnego planu.
6. Odhacz ćwiczenie w trybie samolotowym i otwórz pigułkę planu: lista mówi, że czekają zapisy treningu, i nie da się przełączyć planu. Po włączeniu sieci zapisy się wysyłają i przełączenie działa.
7. Pigułka planu → „Archiwizuj” przy planie ogólnym: znika z listy, plan AMP zostaje aktywny.
