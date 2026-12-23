# Etap 8: wielu użytkowników

Specyfikacja: `docs/DOKUMENTACJA.md`, rozdział 3.5 („Logowanie i bezpieczeństwo”) i 8 (model danych).

Cel: BarbellOS przestaje być aplikacją jednej osoby. Konta zakłada się wyłącznie z kodem zaproszenia, każde konto widzi tylko swoje dane, a liczba płatnych wywołań AI zależy od planu konta (`free` / `pro`). Dotychczasowy właściciel przechodzi na konto #1 bez utraty danych i bez ponownego logowania na iPhonie. Kierunek z wizji produktu: ogólny asystent zdrowia, konta i subskrypcje później.

| Krok | Zakres | Stan |
|---|---|---|
| 1 | Tabele `app_user` i `invite_code`, logowanie e-mailem i hasłem, rejestracja z kodem zaproszenia, przeniesienie właściciela na konto #1 (`pro`, admin), wylogowanie czyszczące pamięć telefonu i IndexedDB, karty „Konto” i „Zaproszenia” w Profilu | kod gotowy 20.12.2026; sprawdzony w Chrome (390×844) na pustej bazie, nie na iPhonie |
| 2 | Izolacja Treningu, Zdrowia, Coacha i `ai_run`: `user_id` w tabelach, każde zapytanie filtrowane po zalogowanym koncie, testy izolacji między dwoma kontami | do zrobienia |
| 3 | Izolacja Diety i Profilu: `user_id` w dzienniku, posiłkach, celach i profilu; `user_food_favorite` zamiast `food.favorite_at`; hybrydowa baza `food`: produkty z OFF i USDA wspólne, własne produkty i szacunki AI prywatne (`owner_id`) | do zrobienia |
| 4 | Twarde limity AI według planu `free` / `pro`, liczone w kodzie; osobny token Skrótów na konto (`ingest_token_hash`), a obecny `INGEST_TOKEN` dalej działa dla konta #1 | do zrobienia |

**Uwaga do czasu kroków 2 i 3:** konta są już osobne, ale dane jeszcze nie. Osoba z kontem z zaproszenia widziałaby dziennik, trening i zdrowie właściciela. Nie rozdawaj kodów, dopóki kroki 2 i 3 nie są wdrożone.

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
8. (Tylko na koncie testowym, nie rozdawaj kodów przed krokami 2 i 3.) „Mam zaproszenie” z utworzonym kodem: konto powstaje z planem z kodu, nie ma karty „Zaproszenia”. Po wylogowaniu i zalogowaniu na konto #1 kod na liście ma e-mail i datę użycia.
9. Na ekranie logowania nie ma dolnego paska ani przycisku Profil; pojawiają się po zalogowaniu.
10. Zalogowany: zamknij aplikację z przełącznika, włącz tryb samolotowy i otwórz ją. Zakładki i dane są od razu, bez zatrzymania na „Wczytywanie…”.
