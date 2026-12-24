# Etap 8: wielu użytkowników

Specyfikacja: `docs/DOKUMENTACJA.md`, rozdział 3.5 („Logowanie i bezpieczeństwo”) i 8 (model danych).

Cel: BarbellOS przestaje być aplikacją jednej osoby. Konta zakłada się wyłącznie z kodem zaproszenia, każde konto widzi tylko swoje dane, a liczba płatnych wywołań AI zależy od planu konta (`free` / `pro`). Dotychczasowy właściciel przechodzi na konto #1 bez utraty danych i bez ponownego logowania na iPhonie. Kierunek z wizji produktu: ogólny asystent zdrowia, konta i subskrypcje później.

| Krok | Zakres | Stan |
|---|---|---|
| 1 | Tabele `app_user` i `invite_code`, logowanie e-mailem i hasłem, rejestracja z kodem zaproszenia, przeniesienie właściciela na konto #1 (`pro`, admin), wylogowanie czyszczące pamięć telefonu i IndexedDB, karty „Konto” i „Zaproszenia” w Profilu | kod gotowy 20.12.2026; sprawdzony w Chrome (390×844) na pustej bazie, nie na iPhonie |
| 2 | Izolacja Treningu, Zdrowia, Coacha i `ai_run`: `user_id` w tabelach, każde zapytanie filtrowane po zalogowanym koncie, testy izolacji między dwoma kontami | kod gotowy 24.12.2026; migracja sprawdzona na SQLite i Postgresie 17, nie na iPhonie |
| 3 | Izolacja Diety i Profilu: `user_id` w dzienniku, posiłkach, celach i profilu; `user_food_favorite` zamiast `food.favorite_at`; hybrydowa baza `food`: produkty z OFF i USDA wspólne, własne produkty i szacunki AI prywatne (`owner_id`) | kod gotowy 24.12.2026; migracja sprawdzona na SQLite i Postgresie 17, nie na iPhonie |
| 4 | Twarde limity AI według planu `free` / `pro`, liczone w kodzie; osobny token Skrótów na konto (`ingest_token_hash`), a obecny `INGEST_TOKEN` dalej działa dla konta #1 | kod gotowy 24.12.2026; migracja sprawdzona na SQLite i Postgresie 17, ekrany w Chrome (390×844), nie na iPhonie |

**Stan po kroku 4: etap 8 jest domknięty w kodzie.** Każde konto widzi i zmienia tylko swoje dane, ma limit wywołań AI według planu i własny token Skrótów. Zostaje sprawdzenie na iPhonie (listy na końcu kroków).

## Krok 1: konta, zaproszenia i konto właściciela

1. **Baza** (migracja `0026`). `app_user`: e-mail (małymi literami, unikalny), hash hasła `scrypt$…`, plan `free` | `pro`, `is_admin`, `ingest_token_hash` (pod krok 4), `created_at`, `disabled_at`. `invite_code`: kod `XXXX-XXXX-XXXX` (bez znaków 0/O, 1/I/L), plan nadawany zaproszonemu, notatka dla admina, autor, daty utworzenia, wygaśnięcia i użycia, konto, które go użyło.
2. **Konto #1.** Migracja zostawia tabele puste. Konto właściciela (`pro`, admin) zakłada aplikacja przy pierwszym żądaniu, logowaniu albo `python -m app.tools.seed` (`app/accounts.py`, `ensure_owner_user`): e-mail z `OWNER_EMAIL` (domyślnie `owner@barbellos.local`), hasło z `APP_PASSWORD_HASH`. Gdy później wpiszesz swój e-mail w `OWNER_EMAIL`, konto #1 przejmie go przy kolejnym starcie lub logowaniu. Hasła zmienionego w aplikacji zmienna nigdy nie nadpisuje.
3. **Sesja.** Ciasteczko trzyma `user_id`. Stare ciasteczko z iPhone'a (`user = True`, sprzed etapu 8) oznacza konto #1 i od razu dostaje `user_id`: telefon nie wymaga ponownego logowania. Lokalnie bez hasła (`auth_disabled`) każde żądanie należy do konta #1. Konto zablokowane (`disabled_at`) traci sesję przy następnym żądaniu.
4. **API** (`/api/auth`):
   - `GET /me`: `authenticated`, `auth_required` i `user` (`id`, `email`, `tier`, `is_admin`).
   - `POST /login`: e-mail i hasło. Ten sam komunikat dla złego hasła i nieistniejącego konta, a porównanie hasła trwa tyle samo w obu przypadkach. Limit 5 nieudanych prób na 15 minut z adresu IP i osobno na e-mail. Logowanie bez e-maila (stary klient) dotyczy konta #1.
   - `POST /register`: kod zaproszenia, e-mail, hasło (10–128 znaków, nie same spacje). Kod musi istnieć, być nieużyty i niewygasły. Konto dostaje plan z kodu; kod jest oznaczany jako użyty w tej samej transakcji (dwie rejestracje tym samym kodem naraz: przejdzie jedna). Zgadywanie kodów ma ten sam limit prób.
   - `POST /password`: zmiana hasła (obecne + nowe). `POST /logout`: koniec sesji.
   - Tylko admin: `GET /invites` (lista od najnowszych, z e-mailem konta, które użyło kodu), `POST /invites` (plan, notatka, ważność, domyślnie 14 dni), `DELETE /invites/{kod}` (nieużyty; użyty → 409).
5. **Telefon.** Ekran logowania ma przełącznik „Zaloguj się” | „Mam zaproszenie” (stan, nie adres). Wylogowanie (`logoutAndClear` w `web/src/lib/offline.ts`) najpierw kończy sesję na serwerze, potem usuwa dane w pamięci, kolejkę zapisów i kopię w IndexedDB, a na koniec przeładowuje aplikację. Bez sieci wylogowanie się nie udaje i niczego nie usuwa (ciasteczko jest HttpOnly, więc bez serwera sesja zostałaby, a dane pobrałyby się z powrotem). Telefon pamięta, czyje dane trzyma (`localStorage`, `barbellos-account`): gdy zaloguje się inne konto, dane i niewysłane zapisy poprzedniego znikają przed pierwszym pobraniem, żeby nie poszły na serwer z cudzą sesją. Dane bez zapamiętanego konta pochodzą sprzed etapu 8, więc zostają tylko przy koncie #1, a przy każdym innym znikają (23.12.2026). Zakładki i dolny pasek pojawiają się dopiero przy znanej sesji, z IndexedDB albo z serwera.
6. **Profil.** Karta „Konto”: e-mail, plan (Free / Pro), zwijana zmiana hasła i „Wyloguj”. Przy niewysłanych zapisach zwykłe wylogowanie jest zablokowane z ostrzeżeniem; drugi przycisk po potwierdzeniu wylogowuje i usuwa kolejkę. Karta „Zaproszenia” (tylko admin): nowy kod Free albo Pro z notatką, lista z „Kopiuj” i „Usuń” dla nieużytych oraz e-mailem i datą dla użytych.

Ograniczenie: sesje są w podpisanym ciasteczku, więc zmiana hasła nie wylogowuje innych urządzeń. Natychmiastowe odcięcie konta daje `disabled_at`.

### Wdrożenie (krok 1)

1. Render: dodaj zmienną `OWNER_EMAIL` ze swoim adresem (nieobowiązkowe od razu: bez niej konto #1 ma `owner@barbellos.local`, a po dodaniu przejmie Twój adres). `APP_PASSWORD_HASH` zostaje: to hasło startowe konta #1.
2. Po zielonym CI Render wdraża nową wersję i uruchamia migrację `0026`. Konto #1 powstaje przy pierwszym żądaniu z iPhone'a.

## Co sprawdzić na iPhonie (krok 1)

1. „Nowa wersja aplikacji” → aplikacja otwiera się bez logowania (stare ciasteczko należy do konta #1). Dziennik, trening i kolejka niewysłanych zapisów są na miejscu.
2. Profil → „Konto”: e-mail z `OWNER_EMAIL` (albo `owner@barbellos.local`) i plakietka „Pro”. Jest karta „Zaproszenia”.
3. Zaproszenia → wybierz „Free”, wpisz notatkę → „Utwórz kod” → „Kopiuj”: kod trafia do schowka (wklej w Notatkach).
4. W trybie samolotowym zapisz serię, a potem otwórz Profil → „Konto”: jest ostrzeżenie o niewysłanych zapisach, zwykłe „Wyloguj” jest zablokowane. Włącz sieć, poczekaj na wysłanie: wraca „Wyloguj”.
5. „Wyloguj”: pojawia się ekran logowania. Zamknij aplikację z przełącznika i otwórz ponownie bez sieci: nadal ekran logowania, nie widać żadnych danych z poprzedniej sesji.
6. „Zaloguj się” e-mailem i hasłem: iOS proponuje zapisane hasło (pola `username` i `current-password`), aplikacja wczytuje dane od nowa.
7. Zmień hasło w karcie „Konto”, wyloguj się i zaloguj nowym hasłem.
8. (Na koncie testowym.) „Mam zaproszenie” z utworzonym kodem: konto powstaje z planem z kodu, nie ma karty „Zaproszenia”. Po wylogowaniu i zalogowaniu na konto #1 kod na liście ma e-mail i datę użycia.
9. Na ekranie logowania nie ma dolnego paska ani przycisku Profil; pojawiają się po zalogowaniu.
10. Zalogowany: zamknij aplikację z przełącznika, włącz tryb samolotowy i otwórz ją. Zakładki i dane są od razu, bez zatrzymania na „Wczytywanie…”.

## Krok 2: osobne dane treningu, zdrowia, Coacha i licznika AI

1. **Baza** (migracja `0027`). `user_id` z kluczem obcym do `app_user` (`ON DELETE CASCADE`) w dziesięciu tabelach:
   - nowa kolumna: `plan`, `caffeine_dose`, `ai_run`, `coach_note` (jeden komentarz na konto, dzień i zakres);
   - część klucza głównego: `health_sample`, `body_weight`, `meet_week_check`;
   - klucz główny zamiast `id = 1`: `training_settings`, `coach_settings`, `meet_week`.

   `plan_settings`, `session_log`, `session_move`, `set_log` i `technique_result` należą do konta przez `plan_id`.
2. **Dotychczasowe dane** przechodzą na konto #1. Gdy `0026` i `0027` idą jednym `alembic upgrade head`, konto #1 jeszcze nie istnieje, więc migracja zakłada je bez hasła (`owner@barbellos.local`, `pro`, admin), a `ensure_owner_user` uzupełnia e-mail i hasło przy starcie. Cofnięcie do `0026` zostawia dane konta #1 i usuwa dane pozostałych (stary klucz z samej daty nie mieści dwóch osób).
3. **Zasada w kodzie:** `user_id` pochodzi wyłącznie z sesji (`current_user_id` w `app/api/deps.py`). Funkcje w `app/db/repo.py` i `app/services/` dostają go jako drugi parametr. Zadanie w tle (witaminy po dodaniu wpisu) dostaje go w parametrze, bo nie ma żądania.
4. **Cudzy rekord = 404**, bez zmiany i bez usunięcia: plan (przełączenie, archiwizacja), analiza wideo i dawka kofeiny, także gdy telefon wyśle UUID zajęty na innym koncie. Przełączanie, import i archiwizacja planu dotyczą tylko planów konta. Wpis dziennika zapamięta `ai_run_id` tylko własnego wywołania.
5. **Apple Zdrowie:** `POST /api/health/ingest` ma jeden token, więc zapisuje na konto #1, niezależnie od ciasteczka. Osobne tokeny: krok 4.
6. **Odczyty między działami:** profil (trend masy i kroki), cel płynów i Coach biorą pomiary i plan zalogowanego konta.
7. **Frontend** bez zmian: kształt odpowiedzi API jest ten sam, `CACHE_VERSION` też.
8. **`copy_db`** odmawia przeniesienia, gdy źródło ma konta, których nie ma w bazie docelowej.

Testy: `backend/tests/test_isolation_step2.py` (dwa zalogowane konta) i migracja `0027` na bazie z danymi, z kontem #1 i bez niego (`test_migrations.py`, w CI także na Postgresie).

## Co sprawdzić na iPhonie (krok 2)

1. Po wdrożeniu otwórz aplikację bez logowania: plan, dziennik serii, przełożenia, analizy wideo, masa ciała, szablon tygodnia startowego i komentarze Coacha są na miejscu. Profil → „Trening” pokazuje to samo ustawienie siłowni.
2. Tryb samolotowy: zapisz serię, wagę i tabletkę kofeiny, zamknij aplikację z przełącznika, otwórz ją i włącz sieć. Licznik niewysłanych spada do zera, a wpisy zostają.
3. Uruchom ręcznie automatyzację Skrótów: „Zdrowie” pokazuje nowe kroki i sen (konto #1), a powtórka niczego nie dubluje.
4. Profil → zużycie AI: licznik miesiąca jest taki sam jak przed wdrożeniem i rośnie po wywołaniu Coacha.
5. (Konto testowe.) Zaloguj się na drugie konto: „Trening” zaprasza do wyboru planu, „Zdrowie” jest puste, Coach nie ma komentarzy, zużycie AI to 0. Dodaj plan i wagę, wróć na konto #1: Twoje dane się nie zmieniły.

## Krok 3: osobna dieta, profil i produkty

1. **Baza** (migracja `0028`). `user_id` z kluczem obcym do `app_user` (`ON DELETE CASCADE`):
   - nowa kolumna: `meal_entry` (indeks `(user_id, date)`), `meal_template`, `supplement`;
   - część klucza głównego: `daily_target`; klucz główny zamiast `id = 1`: `user_profile`.

   Składniki posiłku, skład suplementu i odhaczenia należą do konta przez rekord nadrzędny.
2. **Produkty (`food.owner_id`).** Puste oznacza wspólny katalog, wypełnione produkt prywatny:

   | Wspólne | Prywatne |
   |---|---|
   | Open Food Facts i USDA | własny produkt bez kodu kreskowego |
   | każdy produkt z kodem kreskowym, także wpisany ręcznie | szacunek AI ze zdjęcia lub opisu |
   | woda i wbudowane napoje z kofeiną | |

   Cudzy prywatny produkt daje 404 wszędzie: w karcie, edycji, dopasowaniu USDA, ulubionych, dzienniku i zapisanych posiłkach. Nie ma go też w wyszukiwarce i w szkicu AI.
3. **Ulubione** są w tabeli `user_food_favorite` (kolumna `food.favorite_at` znika). Dotychczasowe gwiazdki z datami przechodzą na konto #1.
4. **Dotychczasowe dane** przechodzą na konto #1, z tym samym zabezpieczeniem co w `0027`. Cofnięcie do `0027` zostawia dane konta #1 i produkty wspólne.
5. **Cudzy rekord = 404**, bez zmiany i bez usunięcia: wpis dziennika, kopiowany wpis (`copy_of`), produkt we wpisie, zapisany posiłek, wpisy dla posiłku (`entry_ids`), suplement. Usunięcie własnego rekordu, którego już nie ma, dalej kończy się powodzeniem (powtórka z kolejki offline).
6. **Produkt wspólny, wpisy osobne.** Dopasowanie do USDA, kofeina z formularza i automat witamin uzupełniają wpisy tylko zalogowanego konta. Zapis dnia suplementów nie rusza odhaczeń innych kont.
7. **Usunięcie konta w bazie** (`DELETE FROM app_user`) usuwa komplet jego danych. Trzy klucze obce dostały regułę: `meal_entry.ai_run_id` i `invite_code.used_by` (`SET NULL`; kod dalej jest zużyty, bo decyduje `used_at`) oraz `meal_template_item.food_id` (`CASCADE`: bez niej Postgres, zależnie od kolejności kluczy, zatrzymuje się na posiłku z prywatnym produktem).
8. **Frontend** bez zmian: kształt odpowiedzi API jest ten sam, `CACHE_VERSION` też.

Ograniczenie: produkt wspólny (np. zeskanowany serek albo woda) może poprawić każde konto, a zmiana dotyczy przyszłych wpisów wszystkich. Zapisane wpisy są zamrożone, więc historia się nie zmienia.

Testy: `backend/tests/test_isolation_step3.py` (dwa zalogowane konta, w tym przegląd wszystkich endpointów `GET`) i migracja `0028` na bazie z danymi we wszystkich tabelach diety (`test_migrations.py`, w CI także na Postgresie).

## Co sprawdzić na iPhonie (krok 3)

1. Po wdrożeniu otwórz aplikację bez logowania. W Diecie są dzisiejsze i wcześniejsze wpisy, „Ostatnie”, „Ulubione” z gwiazdkami i „Dania”, a w kafelku Suplementy lista z odhaczeniami i serią dni.
2. Cele dzienne i Profil (plan kalorii, zapotrzebowanie z wagi i dziennika) pokazują to samo co przed wdrożeniem. Cel płynów też.
3. Tryb samolotowy: dodaj wpis z „Ostatnich”, odhacz suplement, zmień gwiazdkę, zapisz własny produkt i danie. Zamknij aplikację z przełącznika, otwórz ją i włącz sieć: licznik niewysłanych spada do zera, a wszystko zostaje.
4. Zeskanuj produkt, dodaj go, a potem zrób zdjęcie posiłku i dodaj szkic: oba wpisy są w dniu, a składnik ze zdjęcia jest w wyszukiwarce.
5. Zaloguj się na konto testowe: Dieta jest pusta, w kafelku Płyny jest „Woda”, nie ma ulubionych, dań, suplementów, celów ani profilu. Wyszukiwarka nie znajduje Twojego własnego produktu bez kodu, a zeskanowany serek znajduje.
6. Na koncie testowym dodaj wpis, gwiazdkę i suplement, odhacz go i odznacz. Wróć na konto #1: dzień, gwiazdki i odhaczenia są bez zmian.

## Krok 4: limity AI i token Skrótów na konto

1. **Limity AI** (`backend/app/core/ai_limits.py`, czysta logika). Udane wywołania w miesiącu kalendarzowym, w strefie użytkownika:

   | Grupa | Free | Pro |
   |---|---|---|
   | Posiłki i etykiety (zdjęcie i opis posiłku, etykieta produktu i suplementu) | 10 | 300 |
   | Coach (dzień i tydzień razem) | 2 | 100 |
   | Plan treningowy AI (układanie i ocena razem) | tylko Pro | 30 |
   | Tłumaczenia nazw do tabel USDA (bez licznika na ekranie) | 60 | 500 |

2. **Egzekwowanie** w jednym miejscu, `ai_slot` w `services/ai_calls.py`, przed wywołaniem modelu. Odmowa nie kosztuje ani jednego zapytania i nie zostawia wiersza w `ai_run`. Limit 0 → 403, wykorzystany → 429, z komunikatem dla użytkownika. Bramka liczy też wywołania w toku, więc dwa żądania naraz nie przejdą na ostatnim wolnym miejscu.
3. **Co nie zabiera limitu:** awaria modelu, odrzucony komentarz Coacha i szkic planu odrzucony przez kod (od tego kroku zapisywany w `ai_run` jako `invalid`).
4. **Tłumaczenia po limicie** kończą się po cichu: zapis w dzienniku i wyszukiwarka działają, witaminy uzupełnią się w kolejnym miesiącu.
5. **`GET /api/ai/usage`** zwraca też `tier` i `limits` (trzy widoczne grupy).
6. **Token Skrótów.** `POST /api/auth/ingest-token` tworzy token `bos_…` i zwraca go tylko raz (poprzedni przestaje działać), `DELETE` usuwa, `GET /api/auth/me` ma `has_ingest_token`. Baza trzyma SHA-256.
7. **Import** (`POST /api/health/ingest`): token konta → to konto; wspólny `INGEST_TOKEN` → konto #1, jak dotąd; zablokowane konto, brak i zły token → 401.
8. **Migracja `0029`:** unikalny indeks `ux_app_user_ingest_token_hash` (konta bez tokenu nie kolidują) i `ON DELETE SET NULL` na `meal_entry.food_id` (usunięcie produktu nie rusza wpisu, bo nazwa i wartości są we wpisie). Cofnięcie do `0028` zostawia dane.
9. **Telefon.** Profil: paski limitów w karcie „AI w tym miesiącu”, karta „Apple Zdrowie (Skróty)” z tworzeniem, jednorazowym pokazaniem, kopiowaniem i usunięciem tokenu. Kreator planu na koncie Free: plakietka Pro z wyjaśnieniem przy „Ułóż z AI” i ocenie planu.
10. **`CACHE_VERSION` 7 → 8:** zmienił się kształt `/api/ai/usage` i `/api/auth/me`. Telefon odrzuca starą kopię danych **razem z kolejką niewysłanych zapisów**, więc przed aktualizacją licznik „niewysłane” ma pokazywać zero.

Ograniczenie: plan konta zmienia się na razie tylko w bazie (`app_user.tier`); nie ma ekranu ani płatności.

Testy: `backend/tests/test_ai_limits.py`, `backend/tests/test_ingest_tokens.py`, migracja `0029` w `test_migrations.py` (w CI także na Postgresie), `web/src/lib/aiLimits.test.ts` i `web/src/features/profile/profileCards.test.tsx`.

### Wdrożenie (krok 4)

1. **Zanim przyjmiesz „Nową wersję aplikacji”** na iPhonie: otwórz aplikację z siecią i poczekaj, aż zniknie licznik niewysłanych zapisów.
2. Nowych zmiennych środowiskowych nie ma. `INGEST_TOKEN` na Renderze zostaje.

## Co sprawdzić na iPhonie (krok 4)

1. Po wdrożeniu i odświeżeniu do nowej wersji aplikacja otwiera się bez logowania, a dane są na miejscu.
2. **Stary skrót bez żadnych zmian:** uruchom „BarbellOS Sync”. Zdrowie → „Dane z Apple Health” pokazuje świeże dane. Sprawdź też automatyzację po zamknięciu OKOK.
3. Profil → „AI w tym miesiącu”: trzy paski z limitami Pro (300, 100, 30). Opisz posiłek przez AI i wróć do Profilu: „Posiłki i etykiety” rośnie o 1.
4. Konto testowe Free → Profil → „Apple Zdrowie (Skróty)” → „Wygeneruj token” → „Kopiuj token”: wklejony w Notatkach jest cały i zaczyna się od `bos_`. „Kopiuj adres” kończy się na `/api/health/ingest`.
5. Wyjdź z Profilu i wróć: tokenu już nie widać, jest „Twój token jest aktywny”.
6. Zduplikuj skrót, w kopii podmień token po słowie `Bearer` w każdej akcji „Pobierz zawartość URL” i uruchom: dane pojawiają się w Zdrowiu konta testowego, a na koncie #1 nic się nie zmienia.
7. „Wygeneruj nowy token” pyta o potwierdzenie; kopia skrótu ze starym tokenem dostaje `401`. „Usuń token” wyłącza też nowy. Stary skrót właściciela dalej działa.
8. Konto Free → Trening → nowy plan: „Ułóż z AI” ma plakietkę Pro i nie otwiera kwestionariusza; „Dopasuj z gotowych” i „Ułożę sam” działają, a w podglądzie własnego planu ocena AI jest opisana jako Pro.
9. Konto Free: trzeci komentarz Coacha w miesiącu pokazuje komunikat o limicie (2/2), a poprzedni komentarz zostaje.
10. Tryb samolotowy: „Wygeneruj token” od razu pokazuje błąd połączenia i nic nie trafia do kolejki.
