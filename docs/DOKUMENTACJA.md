# BarbellOS — dokumentacja techniczna v0.72

Stan: 26.12.2026.

Zmiany w v0.72: opcjonalne imię i nazwisko na koncie (3.5, 8), w menu bocznym zamiast e-maila; ustawia się je w Profilu → „Konto i AI” (`PUT /api/auth/name`, migracja `0030`, `CACHE_VERSION` bez zmian). Dół menu stoi niżej, tuż nad kreską iPhone'a (2.1).

Zmiany w v0.71: krótkie luki w zapisie Zepp → Apple Zdrowie nie rozcinają już wykresu tętna (6.7): do 3 godzin wypełnienie jest ciągłe, a brak danych łączy przerywana kreska.

Zmiany w v0.70: poprawka układu na iPhonie (2.1): iOS nie rysował dolnych 59 px i ucinał kapsułę w połowie. W zainstalowanej aplikacji pełną wysokość ekranu ma teraz sama strona, a szkielet wypełnia okno.

Zmiany w v0.69: nowe „Dziś” i Profil, krok 3 z 3 przebudowy układu (6.5, 4.10, 2.1): para kafelków Regeneracja i Masa ciała, wpis wagi pod nimi, trening jako główna karta z mini-talerzami, jedzenie i fioletowy pasek Coacha. Kafelki otwierają właściwy widok Zdrowia. Kroki są już tylko w Zdrowiu. Profil ma trzy widoki: „Sylwetka”, „Aplikacja”, „Konto i AI”. Data jest w nagłówku aplikacji. Przełączniki w całej aplikacji mają 44 px wysokości. Bez zmian w API i bazie.

Zmiany w v0.68: nowe Zdrowie, krok 2 z 3 przebudowy układu (6.7): dwa widoki „Opaska i regeneracja” i „Waga i start”, pasek synchronizacji zamiast karty na dole, regeneracja z poświatą w kolorze stanu, kafelki Tętno, Kroki, Saturacja i Aktywne z jednym panelem szczegółów. Zdrowie zmienia dzień po północy tak jak „Dziś”. Bez zmian w API i bazie.

Zmiany w v0.67: nowa nawigacja, krok 1 z 3 przebudowy układu (2.1, 3.5, 6.5): zamiast dolnego paska z pięcioma zakładkami jest menu boczne `☰` z sekcjami i ich stanem oraz pływająca kapsuła „Dziś · Trening · Dieta”. Nagłówek pokazuje tytuł sekcji ze stanem i Profil z planem konta. Klasy poświat `.tone-*` pod kroki 2 (Zdrowie) i 3 („Dziś”, Profil). Bez zmian w API i bazie.

Zmiany w v0.66: tętno w ciągu dnia (wykres), saturacja i spalone kalorie z opaski (6.6, 6.2): karty w Zdrowiu i fakty dla Coacha (7.3). Tętno i saturacja są zapisywane jako średnie z 10 minut. Kalorie z opaski są informacją i nie zmieniają celu (6.4). Bez zmian w bazie.

Zmiany w v0.65: gryf z krążkami tygodni wrócił na górę widoku „Sesja” w planie trójbojowym (5.4, 2.1), niższy i bez karty; w „Planie” zostaje bez zmian. Plan ogólny bez zmian.

Zmiany w v0.64: wpis dzisiejszej wagi na ekranie „Dziś” (6.5, 7.4): pole w karcie „Masa ciała i kroki”, widoczne także na nowym koncie, ten sam zapis offline co w Zdrowiu. „Dziś” zmienia dzień po północy także w aplikacji zostawionej w tle, więc poranna waga nie trafia pod wczorajszą datę. Bez zmian w API i bazie.

Zmiany w v0.63: etap 8, krok 4 (koniec etapu): twarde miesięczne limity AI według planu konta (`core/ai_limits.py`, 7.2) i osobny token Skrótów na konto (3.5, 6.2). Plan `free` ma 10 posiłków i etykiet oraz 2 komentarze Coacha na miesiąc, a układanie i ocena planu przez AI są tylko w `pro`. Limit sprawdza jedno miejsce (`services/ai_calls.py`) przed wywołaniem modelu; odmowa to 403 albo 429 z polskim komunikatem. `GET /api/ai/usage` zwraca `tier` i `limits`, `GET /api/auth/me` zwraca `has_ingest_token` (`CACHE_VERSION` 8). Migracja `0029`: unikalny `app_user.ingest_token_hash` i `ON DELETE SET NULL` na `meal_entry.food_id` (8). Dotychczasowy `INGEST_TOKEN` działa bez zmian dla konta #1.

Zmiany w v0.62: etap 8, krok 3: dieta, profil i cele osobne dla każdego konta (3.5, 8), więc konta są już w pełni rozdzielone. `user_id` w dzienniku, zapisanych posiłkach, suplementach, celach i profilu (migracja `0028`; dotychczasowe dane należą do konta #1). Baza produktów jest hybrydowa: wspólny katalog (OFF, USDA, produkty z kodem, woda i wbudowane napoje) oraz prywatne produkty konta (`food.owner_id`: własne bez kodu i szacunki AI); ulubione w tabeli `user_food_favorite` zamiast `food.favorite_at` (4.2, 4.6, 4.8). Usunięcie konta z bazy usuwa komplet jego danych bez błędów kluczy obcych.

Zmiany w v0.61: etap 8, krok 2: dane osobne dla każdego konta w treningu, zdrowiu, masie ciała, Coachu i liczniku AI (3.5, 8). Kolumna `user_id` w dziesięciu tabelach (migracja `0027`; dotychczasowe dane należą do konta #1), cudzy plan, analiza wideo i dawka kofeiny zwracają 404, import z Apple Zdrowie trafia na konto #1. Dieta, cele, profil i baza produktów są wspólne do kroku 3.

Zmiany w v0.60: poprawki po przeglądzie etapu 8, krok 1 (3.5): zakładki i dolny pasek pojawiają się dopiero przy znanej sesji (koniec salwy 401 przed logowaniem), dane sprzed etapu 8 zostają w telefonie tylko dla konta #1, sesja zostaje w kopii offline także po nieudanym odświeżeniu, hasło z samych spacji jest odrzucane.

Zmiany w v0.59: etap 8, krok 1: konta na zaproszenia (3.5). Logowanie e-mailem i hasłem, rejestracja z jednorazowym kodem zaproszenia, dotychczasowy właściciel jako konto #1 (`pro`, administrator) bez ponownego logowania na iPhonie, zmiana hasła, wylogowanie czyszczące dane telefonu i IndexedDB, karty „Konto” i „Zaproszenia” w Profilu. Nowe tabele `app_user` i `invite_code` (8), nowa zmienna `OWNER_EMAIL`. Dane kont nie są jeszcze rozdzielone (kroki 2 i 3, `docs/etap-8.md`).

Zmiany w v0.58: wybór siłowni jest opcjonalny (5.4): Profil → „Trening” → „Siłownia przy treningu”, „Jedna siłownia” (domyślnie) albo „Różne siłownie”. Przy jednej siłowni sesja nie ma przycisku „Siłownia”, a „Ostatnio” to ostatni wynik bez względu na klub. Ustawienie należy do użytkownika, nie do planu (tabela `training_settings`, 8); migracja włącza „Różne siłownie”, gdy dziennik ma już co najmniej dwie różne siłownie.

Zmiany w v0.57: etap 7, krok 4: „Ułożę sam” w kreatorze planu (5.9): własne dni i ćwiczenia z katalogu albo spoza niego, serie, powtórzenia i RPE, kolejność przyciskami ↑ / ↓; kod liczy czas każdej sesji, serie na partię i ostrzeżenia o układzie (`analyze_manual_plan`) bez AI (`source = "manual"`); opcjonalna „Oceń plan z AI” w podglądzie komentuje policzone fakty (nowe zadanie AI „Ocena własnego planu”, 7). Wszystkie trzy metody kreatora są aktywne.

Zmiany w v0.56: akcje wymagające sieci (podgląd i zapis w kreatorze planu, plan z AI, import pliku planu, zmiana i archiwizacja planu, data startu) nie ponawiają się: brak sieci albo błąd serwera od razu pokazuje komunikat, zamiast ponawiać do skutku albo pięć razy przez ok. 22 s (przy błędzie modelu to były kolejne płatne wywołania AI); „Wstecz” w kwestionariuszu jest wyłączone, gdy serwer układa plan, a zmiana kroku chowa błąd poprzedniej próby (5.9).

Zmiany w v0.55: etap 7, krok 3: „Ułóż z AI” w kreatorze planu (5.9): model dostaje tylko dozwolone ćwiczenia z katalogu i układa szkic jednego tygodnia z uzasadnieniem, a kod go sprawdza i poprawia (sprzęt, ograniczenia, serie, czas, dni tygodnia) i rozwija w plan z rozładowaniem (`source = "ai"`); podgląd z kartą „Dlaczego taki plan” i poprawką „Popraw z AI”, przy błędzie AI przejście na gotowe plany; nowe zadanie AI „Plan treningowy z AI” (7). Plakietka „niewysłane” liczy tylko zapisy kolejki offline, nie trwające wywołania wymagające sieci (3.6).

Zmiany w v0.54: poprawki kreatora planu (5.9): przy starcie w inny dzień niż poniedziałek treningi zostają w wybranych dniach tygodnia (`day_offset` liczony od daty startu), priorytetowe akcesoria przy za długiej sesji najpierw tracą serie, a czas dnia w planie to szacunek z serii zamiast budżetu sesji.

Zmiany w v0.53: etap 7, krok 2: kreator planu treningowego (5.9): ekran wyboru metody, kwestionariusz w czterech krokach z podpowiedziami z Profilu i deterministyczny silnik gotowych planów ogólnych bez AI (`source = "preset"`), podgląd z możliwością zmiany nazwy, „+ Nowy plan” w liście planów i kreator na pustym Treningu. Nowe moduły `core/exercise_catalog.py` i `core/plan_builder.py`, endpointy `/api/training/builder/…` (9). Zmiana planu nie pobiera już tygodnia pod indeksem poprzedniego planu. Bez zmian schematu bazy.

Zmiany w v0.52: poprawki kroku 1B (5.8): import planu w Treningu i w liście planów wraca do sesji (wybrany tydzień poprzedniego planu nie wskazuje już tygodnia spoza krótszego planu), po zmianie, imporcie i archiwizacji planu odświeżają się też Coach, Waga na start, tydzień startowy, cel płynów i historia analiz wideo; zmianę planu i import pliku blokują także niewysłane analizy wideo.

Zmiany w v0.51: etap 7, krok 1B: wiele planów treningowych (aktywny, zapisane, archiwum) i tryb ogólny planu bez zawodów, testu, podejść i TM; podwójna progresja na karcie ćwiczenia, serie tygodnia na partię i rekordy ćwiczeń w widoku „Postęp”, pigułka przełącznika planu nad widokami Treningu (5.4, 5.8). Tabela `plan` ma `mode`, `source`, `is_active`, `created_at`, `archived_at` (migracja `0024`, 8); nowy moduł `core/progression.py` (9). Kroki: `docs/etap-7.md`.

Zmiany w v0.50: wygląd OLED, część 4: Trening ma cztery widoki (Sesja, Plan, Wyniki, Więcej) zamiast sześciu podzakładek, zwarty nagłówek tygodnia z paskiem postępu, siłownię i przełożenie jako małe przyciski, kartę ćwiczenia z ciężarem i talerzami po prawej, wskazówką w jednej linijce i narzędziami w jednym rzędzie; style Treningu w osobnym pliku `web/src/styles/training.css` (2.1, 5.4, 5.6). Kontrakty API bez zmian.

Zmiany w v0.49: usunięte nieużywane tabele `health_daily` (dane dnia liczy kod z `health_sample`) i `offline_probe` z próbą D etapu 0 (migracja `0023`); diagnostyka w Profilu pokazuje tylko serwer i instalację (8); README opisuje obecny stan aplikacji, zrzuty na danych demonstracyjnych; lista `services/` w strukturze repozytorium uzupełniona (9).

Zmiany w v0.48: wywołania modeli AI są asynchroniczne: czekanie na model (do minuty) nie zajmuje wątku serwera, więc równoległe wywołania nie blokują zwykłych zapytań; przerwa przed ponowieniem przy przeciążeniu też nie blokuje (7).

Zmiany w v0.47: wyszukiwarka dużej bazy stawia wyżej produkty z dużych sieci (Biedronka, Lidl, Kaufland i inne, także marki własne jak Pano czy Pilos), polskie nazwy i marki, które już jadłeś; marka wpisana w zapytanie („chleb tostowy pano”) zawęża wyniki do niej, a sieć („jogurt lidl”) podnosi jej produkty; przy wyniku widać sieć (4.8).

Zmiany w v0.46: rozgrzewka na karcie ćwiczenia według zasad planu: gryf, 40% × 5, 55% × 3, 65% × 2, 75% × 1 i 85% × 1 (5.4).

Zmiany w v0.45: Coach korzysta z płynów i kofeiny: płyny tygodnia wobec celu, osobno w dni treningowe i wolne, kofeina tygodnia i dnia oraz zbieżność kofeiny po 15:00 z krótszym snem następnej nocy (7.3).

Zmiany w v0.44: rozwijana „Rozgrzewka” na karcie pierwszego ćwiczenia każdego boju w sesji: od gryfu do ok. 92% ciężaru z planu, z talerzami na stronę (5.4).

Zmiany w v0.43: analiza wideo obejmuje martwy ciąg (biodra przy oderwaniu, zablokowanie u góry) i rysuje ścieżkę sztangi; wynik analizy otwartej z karty ćwiczenia zapisuje się przy nim (same liczby i małe miniatury, bez wideo) z porównaniem do poprzedniej analizy tego boju (5.7).

Zmiany w v0.42: w kafelku Kofeina wybór źródła zamiast samej tabletki: kawa, espresso, herbata, energetyk, ostatnio pite produkty z kofeiną i tabletka; napój z kafelka liczy się też do płynów i kalorii (4.14).

Zmiany w v0.41: przełożenie treningu na inny dzień, np. D1 z poniedziałku na wtorek; kolejny trening, który wypadłby tego samego dnia, przesuwa się sam (5.4). Cel płynów w dzień treningowy większy o 500 ml na godzinę treningu z planu (4.13).

Zmiany w v0.40: cel płynów z paskiem w kafelku „Płyny” (35 ml na kg masy ciała, bez celu w tygodniu startowym, 4.13); kafelek „Kofeina” pod Płynami: suma dnia z napojów i jedzenia, tabletki z kofeiną z godziną, ostatnia kofeina i granice EFSA do wiadomości (4.14).

Zmiany w v0.39: w Diecie pod każdym produktem i daniem B/W/T obok ilości, suma kcal posiłku duża jak jego nazwa (4.5); kafelek „Płyny” na dole Diety z szybkim dodawaniem napoju, a kalorie napojów liczą się do dnia (4.13).

Zmiany w v0.38: nowy wygląd „OLED” (2.1): czysta czerń, karty z zaokrągleniem 20 px, cienkie świecące paski, przyciski bez obrysów, linki bez podkreśleń, przełącznik jak w iOS; Profil w górnym pasku, na dole pięć zakładek. „Dziś” z kartami stukalnymi w całości i mini-wskaźnikami (6.5), w Diecie posiłki jako grupy wierszy jak w iOS.

Zmiany w v0.37: próba oceny techniki z wideo w Trening → Wideo: pauza na ławie i głębokość przysiadu z nagrania ze statywu (5.7).

Zmiany w v0.36: zakładka „Dziś”, pierwsza i otwierana na starcie: regeneracja, trening, jedzenie, masa ciała i kroki w jednym widoku (6.5).

Zmiany w v0.35: Coach widzi kroki z Apple Zdrowie oraz sen i regenerację z opaski, w nowym obszarze „Zdrowie” (7.3); zgoda w Profilu obejmuje masę ciała, kroki i sen.

Zmiany w v0.34 (etap 3, część 3): wskaźnik regeneracji na ekranie Zdrowie: sen, HRV i tętno spoczynkowe na noc z próbek Apple Zdrowie, stan na rano i ostatni tydzień nocy (6.3); instrukcja skrótu dla danych z opaski.

Zmiany w v0.33 (etap 3, część 2): plan kalorii łączy zapotrzebowanie ze wzoru z zapotrzebowaniem z wagi i dziennika (6.4, 4.10); dni zapisane do połowy nie zaniżają wyniku.

Zmiany w v0.32 (etap 3, część 1): kroki z Apple Zdrowie w podziale na dni, bez podwójnego liczenia urządzeń (6.2); profil liczy plan z trendu wagi i średniej kroków (4.10); nowa instrukcja skrótu (`shortcuts/README.md`); odbiornik czyta liczby ze spacją tysięcy.

Zmiany w v0.31: suplementy z porcją z etykiety, składnikami spoza słownika, jednorazowe i ze zdjęcia etykiety (4.12); odhaczenie nie kasuje historii suplementów usuniętych z listy.

Zmiany w v0.30: dania, czyli kilka wpisów jako jedna pozycja w Diecie (4.9); zakładki Ostatnie, Ulubione i Dania w dodawaniu, gwiazdka na listach i przy daniach (4.8, 4.9); brakujący składnik w szkicu AI (7.1); kolumny `meal_entry.dish_id`, `dish_name`, `meal_template.as_dish`, `favorite_at` (8).

Zmiany w v0.29: ekran „Waga na start” w zakładce „Zdrowie”: ręczna poranna waga, trend, różnica do limitu, szablon tygodnia startowego (7.4); wspólne pomiary masy ciała dla Coacha (7.3); tabele `body_weight`, `meet_week`, `meet_week_check` (8).

Zmiany w v0.28 (etap 5): zakładka „Coach” z faktami dnia i tygodnia liczonymi w kodzie, komentarz modelu z kontrolą liczb, zgoda na masę ciała (7.3); Flash-Lite przed Flashem w zadaniach Coacha (7); kolumny `coach_note` i tabela `coach_settings` (8).

Zmiany w v0.27: część 2 treningu: podzakładki Sezon, Maksy (cele, TM z sugestiami, wykres e1RM, kalkulator), Start (podejścia, rozgrzewka, data zawodów z dopasowaniem planu, wyniki) i Zasady; arkusz podejść w sesji testu i zawodów; „Zastosuj” na karcie nowego bloku; logika w `core/meet.py`, teksty osobiste w pliku planu (`notes`) (5.4, 5.6).

Zmiany w v0.26: w Profilu największy talerz na siłowni (25 albo 20 kg) i zaciski; kolumna `plan_settings.plates_25`, migracja `0014`. Animacje techniki dla bojów ze sztangą i ich wariantów (5.5).

Zmiany w v0.25: zakładka „Trening” (etap 4, część 1): oś sezonu, tydzień, dni i sesja z wpisami przez kolejkę offline; kalendarz, statusy, „ostatnio” i sugestie TM w `core/season.py`; import planu i dziennika ze starego pliku (5.3, 5.4).

Zmiany w v0.24: przy dodawaniu produktu z porcją (np. kromka 23 g) licznik porcji z − i + obok gramów; do dziennika trafiają gramy (4.5).

Zmiany w v0.23: wyszukiwarka nastawiona na rynek polski: tylko produkty sprzedawane w Polsce, od najczęściej skanowanych; kalorie z danych Nutri-Score, bo search-a-licious przestał zwracać `nutriments`; kolejność bazy zostaje, nic nie jest odrzucane (4.8).

Zmiany w v0.22: skład dawki suplementu (np. witamina D 2000 IU) liczy się do pokrycia norm w widoku tygodnia; tabela `supplement_nutrient`, migracja `0013` (4.12, 4.11).

Zmiany w v0.21: suplementacja w Diecie (przełącznik „Dzień / Tydzień / Suplementy”): lista suplementów, odhaczanie, „To co wczoraj”, seria dni i ostatni tydzień; tabele `supplement` i `supplement_intake`, migracja `0012` (4.12).

Zmiany w v0.20: „Kopiuj posiłek z innego dnia” z mini-kalendarzem (`GET /api/diary/month/{RRRR-MM}`) (4.5).

Zmiany w v0.19: zapis posiłku z wyborem produktów i od razu po szacunku AI; posiłek może wskazać wpisy (`entry_ids`) zamiast produktów, a jego zapis idzie w kolejce za wpisami dziennika (4.9).

Zmiany w v0.18: szacunek AI zakłada produkt (`origin = ai`), więc da się go zapisać w posiłku, wyszukać i dodać ponownie; dawne wpisy z AI dostały produkt w migracji `0011` (7.1, 4.9); kopiowanie posiłku z ostatnich dwóch tygodni („Poprzednie posiłki”, `copy_of`, źródło `copy`) (4.5).

Zmiany w v0.17: duża liczba w Diecie to zjedzone kcal, a nie „do celu”; strony nie da się przewinąć poza aplikację (2.1).

Zmiany w v0.16: produkty podstawowe (warzywa, mięso, kasze) w wyszukiwarce z tabel USDA, z polskimi nazwami od taniego modelu i z witaminami (4.8, 7); wyniki dużej bazy bez kalorii i bez słowa z zapytania odpadają, a reszta jest ułożona według nazwy (4.8); dolny pasek przy samym dole ekranu i nazwa u góry poza strefą rozmycia iOS (2.1).

Zmiany w v0.15: zakładka „Dieta” zamiast „Dziennik” i „Dodaj”: każdy posiłek ma przycisk „Dodaj” (4.5, 4.8); wyszukiwarka sama przeszukuje dużą bazę produktów, bez przycisku i bez nazwy źródła, a pod wynikami jest „Oszacuj … (AI)” (4.8); „Produkt bez kodu” nazywa się „Dodaj własny”; próg automatycznego dopasowania witamin 0,35 zamiast 0,5 i bez wezwań do ręcznego wyboru (4.2, 4.11, migracja `0010`); więcej koloru z przypisanym znaczeniem: zielony to akcja, fiolet to AI (2.1).

Zmiany w v0.14: wygląd aplikacji w kierunku „Kreda” (2.1): grafitowe tło, kredowobiałe przyciski, makroskładniki w kolorach talerzy, fonty Barlow w paczce aplikacji; motyw ciemny, jasny albo automatyczny do wyboru w Profilu.

Zmiany w v0.13: wdrożenie przygotowane (`docs/wdrozenie.md`): testy na Postgresie w GitHub Actions, Render wdraża tylko po zielonych testach, narzędzie `copy_db` do przeniesienia danych z lokalnej bazy (3.4); kolejność etapów: regeneracja (Apple Zdrowie) przeniesiona na koniec (10).

Zmiany w v0.12: witaminy z tabel USDA uzupełniają się automatycznie, bez zatwierdzania (decyzja właściciela, 4.2); kolumna `food.fdc_checked_at` (8); poprawka odczytu rekordu USDA pobranego osobno (pola `number`/`amount`), przez którą zatwierdzone dopasowania zapisywały się bez witamin.

Zmiany w v0.11 (etap 6, przesunięty przed etap 3): mikroskładniki z tabel USDA z dopasowaniem produktu zatwierdzanym przez użytkownika, szacunek AI jako zapas (4.2), uzupełnianie wcześniejszych wpisów jako jawna akcja, widok tygodnia z pokryciem norm (4.11), kolumny `food.fdc_id` i `food.fdc_description` (8). Tabela `generic_foods` zastąpiona dopasowaniem na żądanie.

Zmiany w v0.10 (etap 2): posiłek ze zdjęcia i z opisu (7.1), dopasowanie składników do bazy w Pythonie, drugi model Gemini jako zapas i ponowienie przy przeciążeniu (7), wpis dziennika ze źródłem wartości `macro_source` (8), licznik kosztów (7.2), kontrakt `MealEstimate` z `grams_low` i `grams_high` zamiast pary.

Zmiany w v0.9: profil użytkownika i plan kalorii oraz makroskładników z celem redukcja, utrzymanie albo masa (4.10); tabela `user_profile` (8); zakładka „Start” zastąpiona przez „Profil” (diagnostyka etapu 0 schowana pod profilem); praca bezpośrednio na `main` (11).

Zmiany w v0.8 (etap 1, kroki 4–6): cele dzienne wersjonowane datą (4.7); wyszukiwarka, ostatnie, ulubione i produkt bez kodu (4.8); zapisane posiłki (4.9); nowe kolumny i tabele (8); zakres kolejki offline (3.6).

Zmiany w v0.7 (etap 1, krok 3): zdjęcie etykiety wypełnia formularz produktu, a kod spoza Open Food Facts można dodać jako własny produkt (4.6); Gemini przez Interactions API i sprawdzone nazwy modeli (7); zakres kolejki offline (3.6); przycisk „Nowa wersja" po wdrożeniu (3.3).

Zmiany w v0.6 (etap 1, krok 2): dziennik dnia (4.5); wpis ma ilość i jednostkę g/ml zamiast samych gramów (8); kolejność zapisów dziennika, podgląd bez sieci i wygasła sesja w kolejce (3.6); znaczniki czasu nadaje aplikacja, a nie baza (8).

Zmiany w v0.5 (wyniki etapu 0, początek etapu 1): dane z Open Food Facts są szkicem, a prawdą jest etykieta (4.4); produkt ma status weryfikacji, jednostkę g/ml i datę danych w źródle (8); etap 1 podzielony na kroki (`docs/etap-1.md`); FatSecret odrzucony jako źródło (4.1).

Zmiany w v0.4 (szkielet etapu 0): nazwa projektu, jedna usługa serwująca API i frontend (3.4), wykrywanie braku połączenia po wyniku żądania i 30-dniowy czas życia kolejki (3.6), próba D (10), rzeczywista struktura repozytorium (9).

Zmiany w v0.3 (po recenzji): zimny start serwera a Skróty (3.4, 6.2), trwała kolejka zapisów offline (3.6), kontrakt AI bez identyfikatorów z bazy (7), makroskładniki jako kolumny i zamrożona historia spożycia (8), nowe zasady Coacha przy robieniu wagi (7).

Oznaczenia:

- **[ZAŁOŻENIE]** — przyjęta wartość domyślna, do zmiany na Twoje życzenie.
- **[DO WERYFIKACJI]** — trzeba sprawdzić na Twoim telefonie albo w panelu dostawcy. Najważniejsze z nich sprawdza etap 0.

---

## 0. Ustalenia

| Temat | Stan |
|---|---|
| Telefon | iPhone 16, iOS 27 |
| Mac | brak (tak rozumiem Twoją odpowiedź) → natywny Swift odpada, bo Xcode działa tylko na macOS |
| Konto Apple Developer (99 USD/rok) | nie kupujemy na start |
| Kto pisze kod | agenci (Claude Code, Antigravity); Ty przeglądasz — Python dobrze, TypeScript trochę |
| Edytor i system | VS Code na Windows 11 (Docker Desktop z WSL2 do lokalnej bazy) |
| Repozytorium | publiczne na GitHubie (zasady w 3.5) |
| Hosting | darmowy plan na start |
| Klucze AI | na start tylko darmowy klucz Gemini z Google AI Studio; płatny klucz Claude dochodzi później |
| Waga | aplikacja OKOK International |
| Opaska | Amazfit Helio Strap przez aplikację Zepp (od Świąt) |
| Plan treningowy | istnieje jako działająca aplikacja w jednym pliku HTML (patrz rozdział 5) |

## 1. Cel i zakres

Jedna aplikacja na iPhone'a dla jednego użytkownika, która łączy:

1. **Dietę** — dziennik posiłków: skan kodu kreskowego, wyszukiwarka, własne produkty, szacowanie ze zdjęcia; każdy produkt z kcal, B/T/W, tłuszczami nasyconymi, cukrami, błonnikiem, solą oraz witaminami i minerałami.
2. **Trening** — plan AMP 2027, logowanie serii, progres względem celu 600 kg.
3. **Regenerację** — sen, HRV, tętno spoczynkowe, masa ciała z Apple Health.

Nad tym **AI Coach**: podsumowanie dnia i tygodnia łączące wszystkie trzy moduły.

Poza zakresem v1: wielu użytkowników, Android, App Store, monetyzacja.

## 2. Zasady projektowe

1. **Serwer jest źródłem prawdy, telefon jest oknem.** Dane żyją w Postgresie. Telefon trzyma kopię podręczną i kolejkę zapisów na czas bez zasięgu. (Zmiana względem v0.1 — powód w 3.3.)
2. **Liczby liczy kod, LLM interpretuje.** Sumy kalorii, e1RM, trend wagi, wskaźnik regeneracji to funkcje w Pythonie z testami. Model dostaje gotowe liczby i je komentuje.
3. **Każda wartość ma źródło.** Przy składniku odżywczym zapisujemy pochodzenie: `label`, `reference`, `estimated`, `user`.
4. **AI proponuje, Ty zatwierdzasz.** Wynik ze zdjęcia to edytowalny szkic. Plan treningowy nie zmienia się sam. Wyjątek (decyzja z 18.11.2026): dopasowanie produktu do tabeli witamin USDA dzieje się samo, bo zatwierdzanie każdego produktu było zbyt uciążliwe; dopasowanie można zmienić w karcie produktu (4.2).
5. **Dostawcy i modele w konfiguracji**, nie w kodzie.
6. **Logika w Pythonie, nie w przeglądarce.** Wszystko, co da się policzyć na serwerze, liczy serwer — bo ten kod umiesz przeczytać i sprawdzić. Frontend wyświetla i zbiera dane.

### 2.1 Wygląd: kierunek „OLED” (decyzja z 07.12.2026)

Wybrany z trzech makiet (Kreda 2.0, OLED Pitch Black, Warm Matte) jako następca kierunku „Kreda” z 19.11.2026 (wybranego wtedy z makiet Kreda, Atrament, Rozmowa). Powód zmiany: stary wygląd był zbyt kanciasty (zaokrąglenie 6 px), płaski, przeładowany (sześć zakładek) i przypominał formularz WWW (podkreślone linki). Układ funkcji się nie zmienił. Źródłem prawdy są tokeny na początku `web/src/styles.css`; nowe ekrany, w tym trening, używają tych samych tokenów zamiast własnych kolorów.

- **Kolory.** Ciemny: czysta czerń `#000` pod ekran OLED (piksele wyłączone), karty `#141619`, przyciski i pola `#202328` / `#1c1f23`, tekst `#f5f5f2` (magnezja), opisy `#8e949a`. Główny przycisk jest kredowobiały z czarnym tekstem. Jasny motyw zostaje (tło `#f1f1ec`, białe karty, przycisk grafitowy), z nowymi kształtami, ale bez świecenia.
- **Kształty.** Karty z zaokrągleniem 20 px, bez obrysu; przyciski i pola 12 px. Zwykły przycisk jest tonalny (wypełniony, bez ramki), pola tekstowe bez ramki w ciemnym motywie. Drugorzędne akcje („Zmień cele”, „Zapisz jako danie”) są jaśniejszym tekstem bez podkreślenia. Przełącznik widoków (np. Dzień / Tydzień / Suplementy) wygląda jak w iOS: wybrana część jaśniejsza w ciemnej rynience.
- **Paski postępu.** Cienkie (4 px), wypełnienie świeci w swoim kolorze (`--glow`; w jasnym motywie 0). Stan regeneracji ma na „Dziś” i w Zdrowiu kolor w słowie stanu (ze świeceniem) i w poświacie karty; bez oceny karta jest neutralna.
- **Nawigacja** (od 26.12.2026, `web/src/features/shell/`, style w `web/src/styles/shell.css`; wcześniej pięć zakładek na dole). Sekcja, dodawanie jedzenia i otwarte menu są jednym stanem (`lib/nav.ts`), nigdy adresem ani wpisem w historii (zasada 11).
  - **Nagłówek:** `☰`, tytuł sekcji i pigułka stanu: na „Dziś” data, w Treningu nazwa planu, w Diecie „zostało … kcal” oglądanego dnia, w Zdrowiu stan regeneracji. Po prawej „niewysłane: N” (zastępuje wtedy pigułkę, bo na wąskim ekranie oba się nie mieszczą) i Profil jako plan konta (`Pro` żółty, `Free`), a bez logowania ikona. Plan konta otwiera w Profilu „Konto i AI”, ikona „Sylwetkę” (4.10).
  - **Menu boczne** (296 px, najwyżej 84% szerokości): konto (imię i nazwisko, a bez nich e-mail) i plan treningowy, „Codzienne” (Dziś, Trening z numerem tygodnia, Dieta z kaloriami dnia), „Analiza i ciało” (Zdrowie i opaska ze stanem regeneracji, Coach AI), „System” (Profil i ustawienia z trendem masy ciała), na dole, tuż nad kreską iPhone'a, kiedy przyszły dane z Apple Health i „↻ Skrót”. Zamykają je tło, ✕, Escape, wybór sekcji i przesunięcie w lewo; otwiera też przesunięcie od lewej krawędzi (do 20 px). Otwarte menu blokuje resztę ekranu (`inert`), a po zamknięciu fokus wraca na `☰`.
  - **Kapsuła** pływa 10 px nad dolną strefą iPhone'a i ma tylko ekrany używane codziennie: Dziś, Trening, Dieta. Aktywny jest kredowy; w Zdrowiu, Coachu i Profilu żaden nie jest aktywny. Dolny odstęp treści (`--main-end`) jest większy o jej wysokość, a przyciski kroku kreatora planu stoją nad nią.
  - **Dane plakietek** (`useShellData.ts`) mają te same klucze co ekrany. Nagłówek i zamknięte menu tylko czytają pamięć telefonu; otwarte menu dociąga to, co starsze niż 30 s. W menu czerwony stan regeneracji to krótko „Odpocznij”, na karcie nadal „Lżejszy dzień”.
- **Poświaty kart** (`.tone-green`, `.tone-red`, `.tone-blue`, `.tone-yellow`, `.tone-ai`, od 26.12.2026): kolor w prawym górnym rogu karty, w jasnym motywie delikatne równe zabarwienie. Siła jest w tokenach `--tone-glow` i `--tone-tint`; klasa ustawia też `--tone-ink`, odcień do tekstu; test pilnuje kontrastu na takiej karcie. „Dziś” (6.5): regeneracja, masa ciała i Coach. Zdrowie (6.7): stan regeneracji, wybrany kafelek z panelem i masa ciała; linia wykresu na takiej karcie ma jej kolor.
- **Kolor ma znaczenie.** Zielony (talerz 10 kg, `--green`) to akcja: przyciski „+ Dodaj”, powrót, „Dodaj własny”. Fiolet (`--ai`) to wszystko z AI: kafelki zdjęcia i opisu, znaczek „szacunek AI”, „Oszacuj (AI)”. Niebieski przy skanie kodu. Nowy kolor dochodzi tylko z nowym znaczeniem.
- **Talerze.** Kolory makroskładników pochodzą z talerzy trójbojowych: białko czerwony (25 kg), węglowodany niebieski (20 kg), tłuszcz żółty (15 kg). Kolor nigdy nie jest jedyną informacją: obok paska zawsze stoi liczba.
- **Typografia.** Barlow Condensed do liczb i nagłówków, Barlow do tekstu. Fonty są w paczce aplikacji (`@fontsource`), więc działają bez sieci i nie odpytują Google.
- **Dieta.** Na górze wielka liczba zjedzonych kcal z celem obok drobniej („337 / 2230”) i podpisem „Zostało …” (do 19.11.2026 duża była liczba „do celu”, co na pierwszy rzut oka myliło), pod nią cienkie świecące paski B/W/T (od 07.12.2026; tło paska zabarwione kolorem talerza, więc widać go także przy zerze), niżej drobne cele w dwóch kolumnach. Pod spodem wszystkie posiłki dnia (od 07.12.2026 jak grupowana lista w iOS): nad grupą nazwa posiłku z sumą kcal tej samej wielkości (od 08.12.2026; wcześniej drobna i szara) i literami B/W/T w kolorach talerzy, w grupie wpisy (nazwa, pod nią ilość i B/W/T z kolorowymi literami, kcal po prawej) z podziałem wciętym od lewej, na końcu wiersz z zielonym „+ Dodaj” i „Zapisz jako danie”. Na samym dole kafelek „Płyny” (4.13). Sąsiednie puste posiłki dzielą jedną grupę: wiersz z nazwą i samym kółkiem „+” (kolejność posiłków się nie zmienia). Strzałki dnia bez tła, przy B/W/T świecąca kropka w kolorze talerza.
- **Trening** (od 14.12.2026, część 4 wyglądu OLED). Na górze przełącznik czterech widoków: Sesja, Plan, Wyniki (w środku Maksy i Start), Więcej (Zasady i Wideo). W planie trójbojowym Sesja zaczyna się niskim gryfem z krążkami tygodni prosto na tle (od 26.12.2026, 5.4). Pod nim (w planie ogólnym od razu) jest zwarty nagłówek tygodnia („‹ Tydz. 1 · Akumulacja I ›”, pod nim daty i cel tygodnia w najwyżej dwóch linijkach), jedną linijką odliczania do testu i zawodów i cienkim zielonym świecącym paskiem postępu tygodnia z liczbą zrobionych sesji („3/4”). Dni tygodnia to niskie kafelki; zrobiony ma świecącą zieloną kreskę u dołu. Tytuł sesji stoi prosto na czerni, bez karty, a siłownia („Siłownia: … ▾”) i „Przełóż ▾” to dwa małe zaokrąglone przyciski, które rozwijają wybór (najwyżej jeden naraz). Karta ćwiczenia: po lewej etykieta (Bój, Wariant, Akcesorium), nazwa i zalecenie, po prawej duża liczba ciężaru, a tuż pod nią talerze na kawałku gryfu i podpis „25+20 /str.”. Wskazówka techniczna to jedna linijka pod spodem, dłuższa ucięta z „więcej”. Narzędzia (Rozgrzewka ▾, Technika ▾, Wideo) to jeden rząd tonalnych pigułek; rozwinięte panele leżą na czerni w karcie. Wpis to jeden rząd pól bez ramek (kg, Powt., RPE) i kwadratowy przycisk ✓, który po odhaczeniu świeci na zielono; zrobione ćwiczenie ma świecącą zieloną kropkę przy etykiecie zamiast wyblakłej karty. Masa ciała i notatka są w jednej karcie na dole sesji. Pierwszy tydzień fazy ma niebieską kropkę przy tytule zamiast kolorowej krawędzi. Style Treningu są w osobnym pliku `web/src/styles/training.css` (importowanym po `styles.css`); test `styles.test.ts` pilnuje, żeby nie nadpisywały klas innych ekranów i nie wracały obrysy „Kredy”.
- **Pasek stanu iOS.** Szkielet aplikacji (`.app`) jest przypięty do okna (`position: fixed; inset: 0`), a strona pod nim się nie przewija; przewija się tylko treść. Z paskiem stanu „black-translucent” iOS uruchamia zainstalowaną aplikację z oknem niższym o pasek stanu i nie rysuje niczego poniżej ([pomiary](https://github.com/LivingSparks10/ios-pwa-status-bar-gap)). Okno rośnie do całego ekranu dopiero, gdy `html` i `body` mają `100vh` (tylko w `display-mode: standalone`). Do 26.12.2026 pełną wysokość (`100lvh`) miał sam szkielet, więc kapsuła była ucięta w połowie. Gdyby okno zostało niższe, kapsuła stoi wyżej, ale jest cała. Tytuł w nagłówku stoi 22 px pod paskiem stanu, bo iOS rozmywa treść tuż pod nim; tego rozmycia w zainstalowanej aplikacji nie da się wyłączyć w CSS, a zmiana stylu paska wymagałaby ponownego dodania ikony.
- **Motyw.** Ciemny, jasny albo automatyczny (jak w telefonie), do wyboru w Profilu → „Aplikacja”. Wybór żyje w pamięci telefonu (`localStorage`), nie na serwerze. Nagłówek i góra menu bocznego są czarne w obu motywach (do 07.12.2026 grafitowe), bo na iOS tekst paska stanu nad zainstalowaną aplikacją jest biały. Kapsuła i reszta menu mają kolor kart motywu. `theme-color` i kolory w manifeście też są czarne.
- **Dostępność.** Kontrast tekstu co najmniej 4,5:1 w obu motywach (sprawdzony przy wyborze kolorów), cele dotyku co najmniej 44 px.

## 3. Architektura

```
┌────────────── iPhone ──────────────┐        ┌──────────── Serwer (HTTPS) ────────────┐
│ PWA (ikona na ekranie głównym)     │        │ FastAPI (Python)                       │
│  React + TypeScript + Vite         │  JSON  │  api/      endpointy                   │
│  Dieta│Trening│Regeneracja│Coach   │◄──────►│  core/     obliczenia + testy          │
│  aparat: skan kodów, zdjęcia       │        │  ai/       router Gemini / Claude      │
│  kopia podręczna + kolejka zapisów │        │  off/      klient Open Food Facts      │
└────────────────────────────────────┘        │  Postgres  jedyne źródło prawdy        │
┌────────────── iPhone ──────────────┐  POST  │                                        │
│ Skróty (automatyzacja)             │───────►│  /api/health/ingest                    │
│  czyta Apple Health                │        └───────┬───────────────┬────────────────┘
│  ← Zepp (opaska), OKOK (waga)      │                │               │
└────────────────────────────────────┘        Open Food Facts   Gemini API / Claude API
```

### 3.1 Stack

| Warstwa | Wybór | Dlaczego |
|---|---|---|
| Frontend | React + TypeScript + Vite, `vite-plugin-pwa` | Najlepiej wspierany przez agentów; działa i testuje się w zwykłej przeglądarce |
| Dane w UI | TanStack Query + trwały zapis w IndexedDB | Kopia podręczna i kolejka zapisów offline; trwałość wymaga jawnej konfiguracji (3.6) |
| Skaner kodów | biblioteka WebAssembly, np. `zxing-wasm` | Safari nie ma wbudowanego API do kodów kreskowych |
| Backend | FastAPI + SQLAlchemy + Alembic + Pydantic | Python, który znasz; schematy Pydantic są jednocześnie kontraktem API |
| Baza | PostgreSQL | Jedna baza na wszystko |
| Testy | pytest (backend), Vitest (frontend) | Agenci uruchamiają je bez telefonu |
| Dane zdrowotne | automatyzacja w aplikacji Skróty → `POST` na backend | Jedyna droga do Apple Health bez aplikacji natywnej |
| Klucze API | zmienne środowiskowe na serwerze | Nie trafiają do przeglądarki |

### 3.2 Dlaczego nie aplikacja natywna

| | PWA + FastAPI + Skróty (wybrane) | Expo + EAS + konto Apple |
|---|---|---|
| Mac | niepotrzebny | niepotrzebny, ale debugowanie bez niego jest uciążliwe |
| Koszt stały | hosting: 0 zł do ok. 30 zł/mies. | 99 USD/rok + hosting, jeśli chcesz kopię danych |
| Wdrożenie zmiany | `git push`, odświeżasz aplikację | budowanie w chmurze i ponowna instalacja przy zmianach natywnych |
| Testowanie przez agentów | w przeglądarce, od razu | agent nie uruchomi buildu iOS |
| Apple Health | przez Skróty: działa, ale tylko przy odblokowanym telefonie | natywnie, także w tle |
| Aparat | działa, z drobnymi dziwactwami iOS | natywny |

Decyduje pętla zwrotna: skoro kod piszą agenci, to wersja, którą agent sam uruchomi i przetestuje w przeglądarce, powstanie wielokrotnie szybciej. Droga odwrotu istnieje — backend zostaje bez zmian, a frontend można kiedyś opakować w aplikację natywną, jeśli most przez Skróty okaże się za słaby.

### 3.3 Ograniczenia PWA na iOS (sprawdzone)

- **Instalacja:** tylko ręcznie — Safari → Udostępnij → „Do ekranu początkowego". W UE działa normalnie (Apple wycofał się z planu wyłączenia PWA w UE w 2024 r.).
- **Aparat:** dostęp do kamery (`getUserMedia`) działa w zainstalowanej PWA. Znany kłopot: iOS potrafi ponownie pytać o zgodę na kamerę przy zmianie adresu wewnątrz aplikacji. Skaner trzymamy więc na jednym ekranie bez zmiany trasy. Zdjęcia posiłków robimy prostszą drogą: `<input type="file" accept="image/*" capture="environment">`.
- **Kody kreskowe:** Safari nie obsługuje Barcode Detection API, stąd biblioteka WebAssembly.
- **HTTPS jest wymagany** do kamery i instalacji. Test na telefonie wymaga więc wdrożenia albo tunelu (np. Cloudflare Tunnel) — sam adres w sieci domowej nie wystarczy.
- **Pamięć:** zainstalowana PWA nie podlega 7-dniowemu czyszczeniu danych, które dotyczy stron w Safari, ale iOS nie daje gwarancji trwałości. Dlatego telefon nie jest jedynym miejscem przechowywania.
- **Brak pracy w tle.** Aplikacja nie zsynchronizuje niczego, gdy jest zamknięta. Dane zdrowotne dosyła automatyzacja Skrótów, nie PWA.
- **Aktualizacja po wdrożeniu.** Service worker podaje aplikację z pamięci telefonu, więc po wdrożeniu telefon nadal pokazuje starą wersję, a nowa pobiera się w tle. Gdy jest gotowa, pod nagłówkiem pojawia się przycisk „Nowa wersja aplikacji": stuknięcie przełącza kod i wczytuje aplikację ponownie. Przełączenie nie dzieje się samo, żeby nie skasować formularza w trakcie wpisywania. Aplikacja sprawdza nową wersję przy starcie i przy każdym powrocie z tła (iOS wznawia ją bez ponownego wczytania). Datę zbudowania widać na zakładce „Start". Kod: `web/src/lib/appUpdate.ts`.

### 3.4 Hosting

„0 zł" jest możliwe, ale ma cenę w wygodzie. Stan na 2026 **[DO WERYFIKACJI — darmowe plany często się zmieniają]**:

| Opcja | Koszt | Uwaga |
|---|---|---|
| Render (darmowy plan) + darmowy Postgres w Neon | 0 zł | Usługa zasypia po 15 min bez ruchu; wybudzenie trwa około minuty. Baza w Neon, bo darmowy Postgres na Renderze wygasa po 30 dniach |
| Google Cloud Run + Neon | 0 zł w ramach limitu | Wymaga konta rozliczeniowego z kartą; szybsze wybudzanie |
| Mały VPS | ok. 20–30 zł/mies. | Zawsze włączony, Postgres na tej samej maszynie, pełna kontrola |

**Ustalone:** zaczynamy od darmowego planu. Jeśli usypianie będzie irytować przy logowaniu posiłków kilka razy dziennie, przenosimy na VPS — to zmiana konfiguracji, nie kodu (całość w Dockerze).

**Zimny start a Skróty.** Uśpiony serwer budzi się około minuty, a akcja „Pobierz zawartość URL" w Skrótach ma nieudokumentowany limit czasu — relacje mówią o 25–60 s **[DO WERYFIKACJI w próbie B]**. Poranna wysyłka danych zdrowotnych trafiałaby więc regularnie w śpiący serwer. W Skrótach nieudane żądanie zwykle przerywa cały skrót, więc nie da się tego obejść ponowieniem po stronie telefonu. Zabezpieczenia:

1. **Podtrzymanie.** Zewnętrzny harmonogram (np. cron-job.org) co 14 minut woła `GET /api/healthz` w godzinach 6:00–23:00. Endpoint nie dotyka bazy i musi być prawdziwą trasą aplikacji. Jedna usługa mieści się w darmowym limicie 750 godzin miesięcznie; druga na tym samym koncie już nie.
2. **Idempotentny import ostatnich 7 dni** (6.2): nieudana wysyłka niczego nie gubi, bo kolejna udana uzupełnia braki.
3. **Baza:** Neon na darmowym planie usypia po 5 minutach, ale budzi się w czasie od kilkuset milisekund do kilku sekund — nie wymaga podtrzymania.
4. **Jeśli to nie wystarczy:** Cloud Run (zimny start liczony w sekundach, wymaga karty) albo płatna instancja Render bez usypiania (7 USD/mies.).

Podtrzymanie rozwiązuje przy okazji minutowe czekanie przy otwieraniu aplikacji w ciągu dnia.

**Wdrożenie krok po kroku:** `docs/wdrozenie.md`. Render wdraża nową wersję tylko po zielonych testach w GitHub Actions (`autoDeployTrigger: checksPass`), a jedno z zadań CI uruchamia migracje i główne zapisy na prawdziwym Postgresie (`backend/tests/test_postgres.py`), bo lokalne testy działają na SQLite. Dane z lokalnej bazy przenosi `python -m app.tools.copy_db` (tylko do pustej bazy, bez łączenia dwóch historii). Połączenie z Neon bez poolingu: jeden serwer i tak trzyma własną pulę.

**Jedna usługa.** Ten sam proces FastAPI serwuje API i zbudowany frontend (jeden obraz Dockera, katalog `web/dist`). Dzięki temu jest jedna darmowa usługa do podtrzymywania, frontend i API mają ten sam adres, a ciasteczko sesji nie wymaga konfiguracji CORS.

### 3.5 Logowanie i bezpieczeństwo

- Aplikacja jest w publicznym internecie i trzyma dane zdrowotne, więc wymaga logowania: e-mail i hasło (scrypt), ciasteczko sesji ustawiane przez serwer (`HttpOnly`, `Secure`) z identyfikatorem konta.
- **Konta (od etapu 8, 20.12.2026)** zakłada się tylko z jednorazowym kodem zaproszenia (`XXXX-XXXX-XXXX`, domyślnie ważny 14 dni), który tworzy administrator w Profilu → „Konto i AI” → „Zaproszenia”. Kod decyduje o planie konta: `free` albo `pro`. Hasło ma 10–128 znaków (nie same spacje), e-mail jest zapisywany małymi literami. Logowanie i rejestracja mają limit 5 nieudanych prób na 15 minut (z adresu IP i osobno na e-mail); zły e-mail i złe hasło dają ten sam komunikat w tym samym czasie.
- **Konto #1** to dotychczasowy właściciel (`pro`, administrator). Zakłada je aplikacja przy pustej tabeli kont: e-mail z `OWNER_EMAIL` (domyślnie `owner@barbellos.local`; po wpisaniu własnego adresu konto go przejmuje), hasło startowe z `APP_PASSWORD_HASH`. Hasło zmienione w aplikacji ma pierwszeństwo przed zmienną. Ciasteczko sprzed kont należy do konta #1, więc iPhone właściciela nie musi logować się ponownie. Lokalnie bez hasła wszystko należy do konta #1.
- **Imię i nazwisko** (od 26.12.2026) jest opcjonalne, do 60 znaków, i zmienia się je w Profilu → „Konto i AI” → „Konto”. Widzi je tylko właściciel konta, w menu zamiast e-maila. Logowanie dalej jest e-mailem, a imię nie trafia do modeli AI.
- **Wylogowanie** kończy sesję na serwerze i usuwa z telefonu dane, kolejkę zapisów offline i kopię w IndexedDB; przy niewysłanych zapisach jest zablokowane (wymuszenie po potwierdzeniu odrzuca kolejkę). Gdy na telefonie zaloguje się inne konto niż to, którego dane są w pamięci, dane i zapisy poprzedniego znikają przed pierwszym pobraniem. Dane bez zapamiętanego konta (sprzed etapu 8) należą do właściciela, więc zostają tylko przy koncie #1. Zablokowane konto (`disabled_at`) traci sesję przy następnym żądaniu.
- **Sekcje, `☰`, menu boczne, kapsuła i przycisk Profil** pojawiają się dopiero przy znanej sesji: z kopii w IndexedDB (także offline) albo z `/api/auth/me`. Wcześniej widać „Wczytywanie…”, brak połączenia albo błąd z „Spróbuj ponownie”. Dzięki temu bez sesji nie idzie ani jedno zapytanie o dane.
- **Dane osobne dla konta (etap 8, kroki 2 i 3, 24.12.2026):** wszystkie dane użytkownika: dziennik posiłków, zapisane posiłki, suplementy, cele, profil, ulubione, trening, zdrowie, masa ciała, tydzień startowy, kofeina z tabletek, Coach i licznik AI. Serwer bierze `user_id` wyłącznie z sesji (`current_user_id` w `backend/app/api/deps.py`), nigdy z adresu ani treści żądania, i filtruje nim każde zapytanie. Rekord innego konta wygląda jak nieistniejący: 404, bez zmiany i bez usunięcia (także gdy UUID z telefonu już jest na innym koncie). Dziennik, TM, przełożenia i analizy wideo należą do konta przez swój plan; każde konto ma własny aktywny plan.
- **Produkty są hybrydowe:** konto widzi wspólny katalog i swoje prywatne produkty (`food.owner_id`, 8). Cudzy prywatny produkt daje 404 w karcie, wyszukiwarce, dzienniku, posiłku i ulubionych, a jego nazwa nie trafia do modelu AI. Produkt wspólny może poprawić każde konto: zmiana dotyczy przyszłych wpisów wszystkich, ale zapisanych wpisów innych kont nigdy nie rusza (także przy uzupełnianiu witamin i kofeiny).
- **Token Skrótów (od etapu 8, krok 4)** jest osobny dla konta i pozwala wyłącznie dopisywać próbki zdrowotne (`Authorization: Bearer …`). Tworzy go Profil → „Konto i AI” → „Apple Zdrowie (Skróty)”: `POST /api/auth/ingest-token` zwraca token `bos_…` (256 losowych bitów) tylko raz, z `Cache-Control: no-store`, a baza trzyma jego SHA-256 (`app_user.ingest_token_hash`, unikalny). Nowy token od razu unieważnia poprzedni, `DELETE /api/auth/ingest-token` usuwa go, a `GET /api/auth/me` mówi tylko, czy token jest (`has_ingest_token`). Telefon nie zapisuje tokenu w IndexedDB.
- **Kto jest kim przy imporcie** (`require_ingest_token` w `deps.py`): najpierw konto o pasującym hashu, potem wspólny `INGEST_TOKEN` z serwera, który dalej oznacza konto #1 (automatyzacja właściciela sprzed etapu 8). Zablokowane konto, brak i zły token dają ten sam 401. Ciasteczko sesji nie ma przy imporcie znaczenia.
- Kopia zapasowa bazy: codzienny zrzut (`pg_dump`) poza serwer. Eksport wszystkich danych do JSON z poziomu aplikacji.

**Repozytorium jest publiczne**, więc obowiązują cztery reguły:

1. Żadnych sekretów w repo. Klucze API, hasło, token Skrótów, adres bazy i e-mail właściciela (`OWNER_EMAIL`) są w pliku `.env` (wpisanym do `.gitignore`) oraz w panelu hostingu. W repo leży tylko `.env.example` z pustymi wartościami.
2. Żadnych danych osobistych w repo: zrzutów bazy, eksportów dziennika, zdjęć posiłków, danych zdrowotnych.
3. `seed/plan_amp_2027.json` zawiera Twoje maksy treningowe i cele. To jedyny osobisty plik, który świadomie publikujemy — jeśli wolisz, trzymamy go poza repo i wgrywamy przez ekran importu.
4. Commity podpisujesz adresem `noreply` z GitHuba, żeby prywatny e-mail nie trafił do publicznej historii.

### 3.6 Zapisy offline (wymóg twardy, trafia do `AGENTS.md`)

TanStack Query domyślnie trzyma wstrzymane zapisy tylko w pamięci. Jeśli iOS ubije aplikację w tle (zablokowany telefon, przejście do innej aplikacji), niewysłana seria znika. Dlatego:

1. Klient jest opakowany w `PersistQueryClientProvider` z persisterem zapisującym do **IndexedDB** (własny persister na `idb-keyval` według dokumentacji TanStack albo `@tanstack/query-async-storage-persister`). Persister `query-sync-storage-persister` jest do `localStorage` i tu się nie nadaje.
2. Każdy zapis, który może trafić do kolejki, ma `mutationKey`, a jego `mutationFn` jest zarejestrowana globalnie przez `queryClient.setMutationDefaults`. Bez tego po restarcie aplikacji nie ma funkcji, którą dałoby się wznowić.
3. Po odtworzeniu stanu wywoływane jest `queryClient.resumePausedMutations()`.
4. Zapisy są idempotentne: `PUT` z kluczem naturalnym (seria: plan + sesja + indeks ćwiczenia) albo z identyfikatorem UUID nadanym na telefonie (wpis posiłku). Powtórzona wysyłka nie tworzy duplikatu.
5. Interfejs pokazuje licznik niewysłanych zapisów. Liczy tylko zapisy kolejki (mutacje z `mutationKey`, filtr `UNSENT_FILTER` w `web/src/lib/offline.ts`), nie trwające wywołania wymagające sieci, np. „Ułóż z AI”.

6. O braku połączenia decyduje wynik prawdziwego żądania, a nie przeglądarka. Telefon w sieci Wi-Fi bez internetu (częste na siłowni) zgłasza się jako „online", więc nieudane żądanie samo przełącza aplikację w tryb offline, a lekki `GET /api/healthz` jest odpytywany, aż serwer znów odpowie (`web/src/lib/connectivity.ts`).
7. Utrwalany stan ma czas życia 30 dni. Domyślne 24 godziny skasowałyby kolejkę po dniu bez otwierania aplikacji. Czas trzymania nieużywanych danych w pamięci (`gcTime`) to 20 dni i nie może przekroczyć ok. 24,8 dnia: przeglądarka liczy opóźnienia na 32 bitach, większa wartość przepełnia licznik i dane znikają natychmiast.
8. Wznowienie kolejki po starcie nie może blokować interfejsu: offline trwa ono do powrotu sieci.
9. Zapisy dziennika mają wspólny `scope`, więc idą do serwera pojedynczo, w kolejności wykonania (dodanie przed zmianą, zmiana przed usunięciem).
10. Zmiana jest widoczna od razu jako podgląd policzony na telefonie (`web/src/lib/diary.ts`). To jedyny wyjątek od zasady, że liczy serwer: po wysłaniu ostatniego zapisu z kolejki dzień jest pobierany z serwera i podgląd znika.
11. Odpowiedź 401 nie usuwa zapisu z kolejki. Aplikacja pokazuje logowanie, a zapis ponawia się po zalogowaniu.

Zakres kolejki: logowanie serii, wpisy posiłków z produktów, które telefon już zna (także dodanie zapisanego posiłku), poprawka i zapis własnego produktu (z kodem i bez), ulubione, cele dzienne oraz zapisanie i usunięcie posiłku. Wyszukiwanie wymaga sieci; listy „Ostatnie”, „Ulubione” i „Posiłki” są w pamięci telefonu. Skan nowego kodu i funkcje AI (odczyt etykiety) wymagają sieci: odczyt jest zwykłym żądaniem, nie zapisem w kolejce, więc bez połączenia od razu pokazuje błąd, a formularz da się wypełnić ręcznie.

Test akceptacyjny na prawdziwym iPhonie: tryb samolotowy → zapis serii → zamknięcie aplikacji z przełącznika aplikacji → otwarcie z siecią → seria jest w bazie.

## 4. Moduł 1 — Dieta

### 4.1 Źródła danych

| Źródło | Co daje | Licencja | Rola |
|---|---|---|---|
| **Open Food Facts (OFF)** | Produkty paczkowane po kodzie kreskowym; wartości z etykiet | ODbL | Skan kodu, wyszukiwarka |
| **USDA FoodData Central (FDC)** | Produkty podstawowe z pełnym profilem mikroskładników | CC0 | Witaminy i minerały |
| **Własne produkty** | To, czego nie ma w OFF | — | Ręcznie lub ze zdjęcia etykiety |

Nie kopiujemy bazy Fitatu. Funkcje można odtworzyć, danych nie.

OFF odpytuje **backend**, nie przeglądarka: ustawia wymagany nagłówek `User-Agent`, zapisuje wynik w Postgresie i przy kolejnym skanie odpowiada z własnej bazy.

```
GET https://world.openfoodfacts.org/api/v2/product/{EAN}
    ?fields=code,product_name,brands,quantity,serving_size,nutriments,categories_tags
```

Czytane pola `nutriments` (na 100 g): `energy-kcal_100g`, `proteins_100g`, `fat_100g`, `saturated-fat_100g`, `carbohydrates_100g`, `sugars_100g`, `fiber_100g`, `salt_100g`, `sodium_100g` oraz — jeśli są — `vitamin-*_100g`, `calcium_100g`, `iron_100g`, `magnesium_100g` itd. Każde pole jest opcjonalne.

### 4.2 Mikroskładniki — trzy poziomy pewności

**Poziom A — z etykiety.** Kcal, białko, tłuszcz, **kwasy nasycone**, węglowodany, cukry, **sól**: obowiązkowe na etykietach w UE (rozporządzenie 1169/2011). Błonnik dobrowolny, ale częsty.

**Poziom B — z tabel składu (`reference`).** Witaminy i minerały z USDA FoodData Central (zbiory Foundation i SR Legacy, domena publiczna). Zamiast budować z góry tabelę `generic_foods`, produkt dopasowuje się do rekordu USDA na żądanie, z karty produktu („Witaminy i minerały" → „Dopasuj do tabeli USDA"):

1. AI tłumaczy nazwę na zapytanie w stylu USDA („Płatki owsiane" → „Oats, rolled", „Serek wiejski lekki" → „Cheese, cottage, low fat"). Tłumaczenie jest zapamiętywane w `food.name_en`. Zapytanie można poprawić ręcznie.
2. Wyszukiwarka USDA zwraca kandydatów. Kod ustala kolejność (`core/micros.py`, `fdc_score`): najważniejsza jest zgodność pierwszego słowa opisu („Oats, …"), a słowa porównywane są w całości z liczbą mnogą. Powód: w teście z 18.11.2026 USDA postawiło na pierwszym miejscu „Rolls, dinner, oat bran" dla zapytania o płatki, a porównanie po początkach słów myliło „rolled" z „rolls".
3. **Od 18.11.2026 dopasowanie jest automatyczne** (decyzja właściciela: zatwierdzanie każdego produktu było zbyt uciążliwe). Rekord jest przyjmowany bez pytania, gdy ma ocenę od 0,35 (do 19.11.2026: 0,5), a jego kalorie nie różnią się od produktu więcej niż 2,5 raza w żadną stronę (`core/micros.py`, `auto_match`). 0,35 przepuszcza te same słowa w innej kolejności („Iceberg lettuce” przy „Lettuce, iceberg…”, ok. 0,4), a odrzuca jedno wspólne słowo („Apple juice” przy „Pineapple juice”, ok. 0,25). Migracja `0010` zdjęła znacznik `fdc_checked_at` z produktów odrzuconych przy starym progu, żeby spróbowały jeszcze raz. Produkt bez wyniku zostaje bez witamin; aplikacja nie prosi o ręczny wybór (decyzja z 19.11.2026: to szacunek, a nie pomiar), choć dopasowanie można zmienić w karcie produktu.
4. Zapis kopiuje mikroskładniki rekordu do `food_nutrient` (wartości z etykiety mają pierwszeństwo) i od razu uzupełnia brakujące mikroskładniki wpisów tego produktu (tylko w dzienniku zalogowanego konta).

Kiedy automat działa (`backend/app/services/micros_fill.py`):

- **przy dodaniu wpisu do dziennika**, w tle po odpowiedzi (`BackgroundTasks`), jeśli produkt nie ma danych; błąd w tle trafia tylko do logu i nie psuje zapisu wpisu; wyłącznik `MICROS_AUTOFILL` w konfiguracji,
- **przy otwarciu widoku tygodnia** (`POST /api/diary/week/{dzień}/autofill`) dla produktów z tygodnia bez danych.

Produkt sprawdzony bez pewnego wyniku dostaje `fdc_checked_at` i nie jest wyszukiwany ponownie (oszczędza limit USDA i wywołania modelu); po błędzie sieci albo limicie próba powtarza się przy następnej okazji. Ręczne usunięcie dopasowania też ustawia `fdc_checked_at`, więc automat nie przywraca go wbrew decyzji. Ręczny wybór w karcie produktu działa jak dotąd i również uzupełnia wpisy.

**Poziom C — przybliżenie (`estimated`).** Produkt paczkowany (z kodem) dopasowany do rekordu USDA dziedziczy wartości produktu podstawowego, który go przypomina, więc dostaje `estimated`, a nie `reference`. Składnik ze zdjęcia lub opisu posiłku bez produktu w bazie ma szacunek mikroskładników od modelu (7.1).

**Jak dokładne są te źródła** (test z 18.11.2026: 5 produktów, 8 składników, tani Gemini pytany dwa razy): dla prostych, surowych produktów (banan, szpinak) model podawał liczby identyczne z USDA, bo nauczył się tabel. Dla potraw przygotowanych rozjeżdżał się (żelazo w pieczonym kurczaku: 0,5 i 0,8 mg przy 1,04 w USDA) i dawał różne liczby przy kolejnych pytaniach. Przewaga tabeli to stała liczba ze znanym źródłem, co liczy się przy trendach. Ryzykiem tabeli jest złe dopasowanie (proste wyszukiwanie „oats" trafiło w „Oil, oat"), stąd zatwierdzanie przez człowieka. Obie metody dają średnią, nie skład Twojego talerza, a dane USDA uwzględniają amerykańskie wzbogacanie żywności (mąka, mleko).

**Limit USDA:** klucz demonstracyjny (`DEMO_KEY`, gdy `FDC_API_KEY` jest pusty) pozwala na ok. 10 zapytań na godzinę. Własny darmowy klucz (https://fdc.nal.usda.gov/api-key-signup): 1000. Jedno wyszukiwanie zwraca komplet składników kandydatów, który serwer trzyma godzinę w pamięci, więc zatwierdzenie nie zużywa kolejnego zapytania.

**Wcześniejsze wpisy** mają zamrożone kalorie i makro z chwili dodania. Dopasowanie dopisuje im tylko brakujące mikroskładniki (`POST /api/foods/{id}/micros/backfill` robi to samo ręcznie); kalorie i makro się nie zmieniają, a mikroskładnik już zapisany we wpisie zostaje. Od 18.11.2026 dzieje się to razem z dopasowaniem, z decyzji właściciela, zamiast jako osobna akcja z rozdziału 8.

W interfejsie: makro, sól i nasycone jako liczby; mikroskładniki jako pokrycie normy z informacją, skąd pochodzą dane (4.11). To wystarcza do wykrycia stałego niedoboru, nie do liczenia miligramów.

Lista **[ZAŁOŻENIE]**: witaminy A, D, E, K, C, B1, B2, B3, B6, B12, foliany; wapń, żelazo, magnez, cynk, potas, sód, fosfor, selen, jod.

### 4.12 Suplementacja (od 23.11.2026)

Trzecia opcja przełącznika w Diecie: „Dzień / Tydzień / Suplementy”. Suplement to pozycja z listy (nazwa i dawka tekstem, np. „2000 IU”, „5 g”), a nie produkt w dzienniku: nie liczy się do kalorii.

- **Odhaczanie:** duże pole przy każdym suplemencie. Stan dnia zapisuje się w całości (`PUT /api/supplements/day/{dzień}` z listą wziętych), więc powtórka z kolejki niczego nie psuje. Zapis dotyczy tylko suplementów widocznych tego dnia na liście; odhaczenia usuniętych zostają.
- **„To co wczoraj”** (`POST /api/supplements/day/{dzień}/as-yesterday`): odhacza to, co wzięte dzień wcześniej, niczego nie odznaczając (`core/supplements.py`, `as_yesterday`). Przycisk pokazuje, ile doda, i jest nieaktywny, gdy nie ma czego dodać.
- **Nawyk:** przy każdym suplemencie 7 kropek z ostatniego tygodnia i seria „X dni z rzędu” (`streak`, `last_days`). Rano, zanim dzisiejszy jest odhaczony, seria liczy się do wczoraj, żeby nie pokazywać zera. U góry „ile z ilu” na dany dzień.
- **Lista:** `PUT /api/supplements/{uuid}` dodaje albo zmienia (UUID z telefonu), `DELETE` usuwa z listy, ale historia odhaczeń zostaje (`archived_at`); ponowne dodanie z tym samym identyfikatorem przywraca suplement.
- **Offline:** cztery zapisy (`supplementPut`, `supplementDelete`, `supplementDay`, `supplementYesterday`) są w `web/src/lib/offline.ts` w jednej kolejce, żeby odhaczenie nowego suplementu dotarło po jego dodaniu. Podgląd do czasu odpowiedzi: `web/src/lib/supplements.ts`; serię i tydzień po zapisie liczy serwer.
- **Skład dawki** (od 24.11.2026): przy dodawaniu albo w „Edytuj listę” → „Zmień” można podać składniki jednej dawki z opakowania (`supplement_nutrient`, w jednostce słownika). Jednostki: mg, µg, a dla witaminy D także IU (1 µg = 40 IU, `core/supplements.py`, `to_native`); IU dla witamin A i E nie przyjmujemy, bo przelicznik zależy od formy. Dawka powyżej `MICRO_LIMITS` jest odrzucana jako literówka.
- **Porcja z etykiety** (od 30.11.2026): skład wpisuje się tak jak na etykiecie (np. na 20 g) i podaje, ile się bierze (5 g); serwer liczy dawkę (`portion_ratio`) i pamięta ilość z etykiety (`label_amount`), więc zmiana „biorę” liczy od nowa z etykiety. Pusty opis dawki wypełnia się sam („5 g”). Zmiana dawki działa też wstecz w widoku tygodnia, bo odhaczenie nie zamraża składu.
- **Inne składniki** (kolagen, MSM): nazwa, ilość i jednostka spoza słownika witamin (`supplement.extras`). Są do wiadomości: nie mają normy i nie liczą się do kalorii ani białka.
- **Jednorazowe** (`only_on`): suplement jest na liście tylko swojego dnia, od razu odhaczony, liczy się do witamin, a „To co wczoraj” go nie powtarza. Ostatnie pięć różnych jest pod listą do dodania jednym stuknięciem. Można go zmienić na stały; usunięty znika razem z odhaczeniem.
- **Zdjęcie etykiety** (`POST /api/ai/supplement/label`): model przepisuje tabelę, a kod dopasowuje nazwy do słownika (`match_nutrient`, tylko cała nazwa: „cytrynian magnezu” to masa związku, nie magnezu). Wynik wypełnia formularz i niczego nie zapisuje.
- **W tygodniu** (4.11) każde odhaczenie z 7 dni dodaje dawkę; suma dzielona przez 7, a nie przez dni z zapisanym jedzeniem (`supplement_daily`), bo suplement brany codziennie daje pełną dawkę także w dniach bez wpisów. Średnia z suplementów dodaje się do średniej z jedzenia, nie zmienia udziałów kalorii; pole `supplement_amount` daje dopisek „w tym z suplementów … dziennie”. Składnik pokryty w całości przez suplementy nie dostaje oznaczenia „za mało danych”. Liczą się też suplementy usunięte z listy (historia odhaczeń).

### 4.13 Płyny (od 08.12.2026)

Kafelek na samym dole Diety (widok „Dzień”): u góry suma wypitych płynów dużą liczbą (do litra w ml, potem w litrach), pod nią napoje dnia, a na dole szybkie dodawanie: napój (domyślnie woda), ilość i „+ Dodaj”, z przyciskami 200, 250, 330 i 500 ml.

- **Napój to zwykły wpis dziennika** w posiłku `drinks` („Napoje”), więc ma zamrożone wartości, działa bez sieci (ta sama kolejka co wpisy), a jego kalorie i makro liczą się do sumy dnia, tygodnia i Coacha. Kafelek pokazuje „w tym X kcal z napojów”. Wybrano to zamiast osobnej tabeli płynów, bo napój z kaloriami i tak musi być w dzienniku.
- **Suma płynów** (`fluids_ml` w `GET /api/diary/{dzień}`) to suma ilości z „Napojów” (`core/fluids.py`). Napój zapisany w gramach liczy się jak mililitry. Napoje dopisane do posiłku (np. kawa przy śniadaniu) się nie liczą; można je przenieść do „Napojów” w edycji wpisu.
- **Woda** to produkt zakładany przez serwer przy pierwszym otwarciu listy (`repo.water_food`, stały `client_id`, więc nigdy dwa razy): 0 kcal i 0 makro, sól 0,01 g na 100 ml jak woda z kranu w tabelach USDA (`reference`). Ma ustawione `fdc_checked_at`, więc automat witamin jej nie szuka; wpisy bez kalorii nie trafiają też na listę braków witamin w tygodniu (`micro_gaps`).
- **Lista napojów** (`GET /api/foods/drinks`): woda zawsze pierwsza, potem do 7 ostatnio pitych napojów, każdy raz, z ilością z ostatniego razu, która staje się podpowiedzią. „Inny napój…” otwiera zwykłe dodawanie (wyszukiwarka, skan kodu, opis AI) do „Napojów”; taki napój jest potem na liście. Przy produktach w ml przyciski szybkiej ilości to 200, 250, 330 i 500.
- **Wiersze:** ten sam napój wypity kilka razy to jeden wiersz („4 × · 1,33 l”); stuknięcie rozwija pojedyncze wpisy z godziną, a stuknięcie wpisu otwiera zmianę ilości, przeniesienie albo usunięcie. Po dodaniu jest „Cofnij”.
- **Cel płynów** (od 08.12.2026, `GET /api/diary/fluid-goal/{dzień}`): 35 ml na kg masy ciała, zaokrąglone do 100 ml (`core/fluids.py`, `fluid_goal_ml`). Masa to trend z pomiarów z 35 dni do tego dnia, jak w Profilu (6.4); bez pomiarów masa z Profilu, a bez niej celu nie ma i kafelek prosi o ważenie. W kafelku: „1,58 l / 3 l”, pasek do celu i „Zostało X” albo „Cel osiągnięty”, z dopiskiem, skąd cel. Osobny endpoint, bo masa i treningi dnia wymagają wczytania planu, a dziennik ma zostać lekki.
- **Dzień treningowy** (od 08.12.2026, decyzja właściciela: inna potrzeba niż w dzień wolny): do celu dochodzi 500 ml na godzinę treningu z planu (pole `minutes`, sesja bez czasu liczy się jak godzina), zaokrąglone do 50 ml (`training_extra_ml`; pole `training_ml` w odpowiedzi). Przy 86 kg: dzień wolny 3 l, trening 85 min 3,7 l. 500 ml na godzinę to dolna granica zwykłych zaleceń uzupełniania potu (ok. 0,5–1 l na godzinę), bo trening siłowy poci mniej niż bieg. Który dzień jest treningowy, mówi kalendarz z przełożeniami (5.4): niezapisany trening liczy się w dniu z kalendarza, a zapisany w dniu, w którym go zrobiono (`core/season.py`, `training_on`). Dopisek w kafelku zaczyna się od „Dzień treningowy” albo „Dzień bez treningu”. Po przełożeniu albo zapisie treningu cel odświeża się sam.
- **Tydzień startowy** (7 dni przed startem i dzień startu, jak w 7.4): celu nie ma, bo woda w tym tygodniu to protokół, a zasada 9 zabrania go liczyć. Kafelek pokazuje tekst „Płyny” z szablonu `meet_week` na ten dzień, a gdy pole jest puste, odsyła do szablonu.

### 4.14 Kofeina (od 08.12.2026)

Kafelek pod Płynami (widok „Dzień”): suma kofeiny dnia w mg z paskiem do 400 mg, godzina ostatniej kofeiny („Ostatnia o 16:30, 2 h temu”), lista źródeł z godzinami i szybkie dodanie kofeiny.

- **Dodawanie z kafelka** (od 09.12.2026, decyzja właściciela: sama tabletka to za mało): pole „Źródło” z listą, ilość, „+ Dodaj” i szybkie ilości (30/60 ml dla espresso, 250/330/500 ml dla reszty, 100/200 mg dla tabletki). Pod spodem „ok. X mg kofeiny”. Lista (`GET /api/foods/caffeine-sources`, `core/caffeine.py`, `caffeine_sources`): najpierw do 8 ostatnio pitych albo jedzonych produktów z kofeiną, z ilością z ostatniego razu, potem wbudowane napoje, na końcu „Tabletka z kofeiną” i „Inny produkt…” (zwykłe dodawanie do Napojów). Telefon pamięta ostatnio wybrane źródło. Napój z kafelka to zwykły wpis w „Napojach” (ta sama kolejka offline co Płyny), więc liczy się też do płynów i kalorii; tabletka to dawka z godziną (niżej).
- **Wbudowane napoje** zakłada serwer przy pierwszym otwarciu listy (`repo.builtin_caffeine_foods`, stałe `client_id` jak woda, bez automatu witamin), na 100 ml: kawa czarna parzona 40 mg kofeiny i 1 kcal, espresso 212 mg i 9 kcal, herbata czarna 20 mg i 1 kcal (USDA SR Legacy 14209, 14210, 14355, źródło `reference`) oraz napój energetyczny 32 mg, 46 kcal i 11 g cukru (typowa etykieta w UE, np. Monster i Red Bull, źródło `estimated`; własną puszkę lepiej zeskanować). Typowe porcje: 250 ml, 30 ml, 250 ml, 500 ml.

- **Kofeina w produkcie** to składnik słownika `caffeine` (mg na 100 g lub 100 ml, grupa `other`, bez normy). Dzięki temu idzie tą samą drogą co mikroskładniki: zapisuje się we wpisie (`meal_entry.micros`) i jest zamrożona, skaluje się przy zmianie ilości, kopiuje się z daniem, a nowa wartość w produkcie uzupełnia wcześniejsze wpisy bez kofeiny (jak witaminy w 4.2). Wpis bez danych o kofeinie ma `caffeine_mg = null` i nie liczy się jako zero.
- **Skąd wartość:** Open Food Facts (`caffeine_100g`, g → mg), USDA (składnik 262), szacunek modelu dla posiłku ze zdjęcia lub opisu (pole `caffeine`; 0, gdy składnik jej nie ma) oraz pole „Kofeina” w „Popraw według etykiety” (źródło `label`; puste pole usuwa wartość). Napoje energetyczne podają kofeinę na etykiecie, zwykle 32 mg na 100 ml.
- **Tabletki** to osobna tabela `caffeine_dose` z godziną wzięcia, bo tabletka nie ma kalorii i nie jest produktem: `PUT /api/diary/caffeine/{uuid}` (UUID z telefonu, powtórka niczego nie psuje) i `DELETE` (usunięcie nieistniejącej też zwraca 204, a dawka innego konta 404). Dawka od 0 do 1000 mg (granica literówki), godzina zawsze ze strefą. Formularz pamięta ostatnią dawkę na telefonie, ma przyciski 100 i 200 mg, godzinę domyślnie „teraz” i „Cofnij” po dodaniu. Zapisy są w kolejce offline (`caffeinePut`, `caffeineDelete`), z podglądem do czasu odpowiedzi (`web/src/lib/diary.ts`).
- **Suma i ostatnia kofeina** liczy serwer (`core/caffeine.py`, `caffeine_day`), pole `caffeine` w `GET /api/diary/{dzień}`. Godzina wpisu to chwila jego dodania, więc liczy się tylko wtedy, gdy wpis dodano tego samego dnia (czas lokalny); kawa dopisana do wczoraj liczy się do sumy wczoraj, ale nie ustawia godziny.
- **Granice EFSA** (opinia z 2015 r., zdrowi dorośli): do 400 mg dziennie i do 200 mg naraz; kafelek pokazuje przekroczenie na żółto. To informacja, nie zalecenie dawki: aplikacja nie podpowiada, ile wziąć.
- Kofeina nie jest witaminą: nie ma jej w widoku tygodnia (4.11) ani w składzie suplementów (`repo.micro_nutrients` bierze tylko witaminy i minerały). W karcie produktu jest osobnym wierszem tabeli na 100 g. Coach ma ją w osobnych faktach (od 11.12.2026, 7.3).

### 4.11 Widok tygodnia

Dziennik ma przełącznik „Dzień / Tydzień (7 dni)". `GET /api/diary/week/{dzień}` zwraca 7 dni do wskazanego włącznie (`backend/app/core/week.py`):

- sumę każdego dnia i średnią dzienną **z dni z wpisami** (dzień bez wpisów to zwykle dzień niezalogowany, a nie głodówka), zestawioną z celami,
- dla każdego z 20 mikroskładników: średnią dzienną, procent referencyjnego spożycia z etykiet UE (RWS, nie indywidualna norma; dla sodu to górna granica) oraz udział kalorii tygodnia z wpisów z danymi z tabel lub etykiet, z szacunku i bez danych.

Nad listą jest karta „Dane o witaminach": przy otwarciu tygodnia aplikacja sama uzupełnia produkty bez danych (do 8 z tygodnia, od największych kalorii; wpis z mniej niż 5 mikroskładnikami liczy się jako brak, bo sam sód z etykiety nie mówi nic o witaminach) i pokazuje „Uzupełniono: …". Produkty, których tabela nie zna (`GET /api/diary/week/{dzień}/gaps`), są wymienione jednym zdaniem jako niewliczone do norm, bez odsyłania do wyboru ręcznego. Wpisy z AI bez produktu sprzed 18.11.2026 są podane jako udział, którego nie da się uzupełnić.

Podpisy źródeł: „dokładne" (etykieta albo tabela dla tego samego produktu: `label`, `reference`, `user`) i „przybliżone" (`estimated`: podobny produkt z tabeli albo szacunek AI). Gdy ponad połowa kalorii nie ma danych o składniku, pasek jest szary z dopiskiem „za mało danych": niski procent znaczy wtedy brak danych, a nie niedobór. Poniżej 50% normy przy wystarczających danych pasek jest żółty.

### 4.3 Przepływy

1. **Skan kodu** → baza własna → OFF → karta produktu ze statusem weryfikacji (4.4) → „dodaj produkt", gdy nigdzie go nie ma.
2. **Zdjęcie etykiety → produkt.** Model przepisuje tabelę wartości odżywczych do JSON-a, Ty zatwierdzasz. Zatyka dziury w OFF dla polskich produktów.
3. **Wyszukiwarka** — najpierw ostatnie, ulubione i podstawowe; potem OFF.
4. **Zdjęcie posiłku → szkic.** Zdjęcie + opcjonalny opis → lista składników z gramaturą i przedziałem niepewności → backend dopasowuje każdy składnik do własnej bazy (rozdział 7) → edytujesz, także dopasowanie → zapis ze źródłem `estimated`.
5. **Opis tekstowy** → ta sama ścieżka bez obrazu.
6. **Posiłki i przepisy** — zestawy do dodania jednym dotknięciem.

Model dobrze rozpoznaje, co jest na talerzu, gorzej — ile. Dla posiłków domowych źródłem prawdy zostaje waga kuchenna i kod kreskowy.

### 4.4 Baza daje szkic, etykieta jest prawdą

Wynik etapu 0: zeskanowane produkty są w Open Food Facts, ale wartości bywają nieaktualne albo niepełne (np. śmietanka: 18 g węglowodanów w bazie, 10 g na etykiecie). OFF wypełniają użytkownicy, a producenci zmieniają receptury. Dlatego:

- Każdy produkt z zewnętrznego źródła jest **niezweryfikowany**, dopóki nie porównasz go z etykietą. Karta produktu pokazuje status i miesiąc ostatniej zmiany danych w źródle.
- **„Zgadza się z etykietą"** oznacza produkt jako zweryfikowany bez zmiany wartości.
- **„Popraw"** otwiera formularz ośmiu wartości. Zapis ustawia `macro_source = 'user'` i weryfikuje produkt. Oryginał ze źródła zostaje w `raw`.
- Zweryfikowany produkt nie jest nadpisywany danymi ze źródła.
- Reguły pewne, liczone w kodzie: tłuszcz 0 g oznacza kwasy nasycone 0 g, węglowodany 0 g oznaczają cukry 0 g. Nasycone nie mogą przekraczać tłuszczu, cukry węglowodanów. Wartości niemożliwe są odrzucane.
- Ostrzeżenie (nie blokuje zapisu): energia odbiega o ponad 20% od wyliczonej z makroskładników. Najczęściej to literówka.
- Zdjęcie etykiety wypełnia ten sam formularz, a użytkownik zatwierdza (4.6).

Źródła są wymienne (osobny adapter na źródło), więc przy skanie można docelowo pokazać kilku kandydatów obok siebie. **FatSecret Platform API odrzucony:** darmowe warianty obejmują tylko dane z USA, a warunki pozwalają przechowywać wyłącznie identyfikatory produktów, co wyklucza własną bazę i zamrożoną historię.

### 4.5 Dziennik dnia (zakładka „Dieta”)

**Poprzednie posiłki** (od 22.11.2026): na ekranie „Dodaj do: [posiłek]” lista posiłków z ostatnich 14 dni (`GET /api/diary/recent-meals/{dzień}`, najwyżej 10, najnowszy dzień pierwszy). Stuknięcie kopiuje cały posiłek do wybranego; „Cofnij” usuwa kopie. Każda kopia to zwykły wpis z nowym UUID i polem `copy_of` (źródło `copy`): serwer bierze zamrożone wartości z oryginalnego wpisu, a nie z produktu, więc kopia jest dokładnie tym, co zjedzono, także gdy produkt poprawiono później. Działa bez sieci jak każdy wpis.

**Kopiuj posiłek z innego dnia** (od 22.11.2026): przycisk na ekranie dodawania otwiera mini-kalendarz miesiąca (tydzień od poniedziałku, `web/src/lib/calendar.ts`). Dni z wpisami podaje `GET /api/diary/month/{RRRR-MM}` (dzień, liczba wpisów, kcal) i tylko one są do wyboru, z kropką. Po wyborze dnia widać jego posiłki z kcal i produktami; stuknięcie kopiuje posiłek tak samo jak „Poprzednie posiłki” (`copy_of`), z „Cofnij”. Kalendarz i lista posiłków dnia wymagają sieci, chyba że dzień jest w pamięci telefonu; sama kopia idzie przez kolejkę offline.

Dzień składa się z pięciu posiłków: śniadanie, II śniadanie, obiad, podwieczorek, kolacja, a od 08.12.2026 także z „Napojów” (`drinks`, w Diecie kafelek „Płyny”, 4.13). Wpis to produkt, ilość (g albo ml) i posiłek. Pod nazwą wpisu i dania jest ilość oraz białko, węglowodany i tłuszcz w gramach (od 08.12.2026, litery w kolorach talerzy; brak danych to kreska). Od 19.11.2026 wszystkie posiłki są zawsze widoczne (pusty jako jedna linijka) i każdy ma przycisk „+ Dodaj”, który otwiera dodawanie od razu do tego posiłku. Osobnej zakładki „Dodaj” nie ma; dodawanie jest stanem zakładki „Dieta”, nie adresem (AGENTS.md, zasada 11).

- `PUT /api/diary/entries/{id}` dodaje wpis albo go zmienia. Identyfikator UUID nadaje telefon, więc powtórzona wysyłka nie tworzy duplikatu.
- **Liczba porcji** (od 24.11.2026): gdy produkt ma porcję (`serving_g`), pod polem ilości jest licznik „Porcje po 23 g” z − i + oraz polem do wpisania, np. 6 kromek zamiast 138 g. Licznik i gramy są połączone w obie strony, przyciski przechodzą do całych porcji i nie schodzą poniżej jednej, a wpisać można też pół porcji. Do dziennika trafia ilość w gramach, więc serwer i wpis się nie zmieniają (`web/src/lib/portions.ts`).
- Przy dodaniu wartości porcji są liczone z produktu i zamrażane. Przy zmianie ilości zamrożone wartości są **skalowane**, a nie liczone od nowa: wpis nadal odpowiada produktowi z chwili dodania.
- `DELETE /api/diary/entries/{id}` usuwa wpis; usunięcie nieistniejącego wpisu też kończy się powodzeniem.
- `GET /api/diary/{data}` zwraca wpisy, sumę dnia i sumy posiłków. Brak danych we wpisie liczy się w sumie jak zero.
- Dzień to data według zegara telefonu, nie UTC: wpis dodany po północy trafia do nowego dnia.
- Logika: `backend/app/core/diary.py`.

### 4.6 Zdjęcie etykiety i własny produkt

Formularz produktu (ten sam co „Popraw") ma przycisk „Zdjęcie etykiety". Zdjęcie niczego nie zapisuje: wypełnia pola, a zapis następuje dopiero po „Zapisz".

- Telefon zmniejsza zdjęcie do JPEG-a o dłuższym boku 2000 px i wysyła je w treści żądania `POST /api/foods/label`. Serwer rozpoznaje format po zawartości pliku (JPEG, PNG, WebP, HEIC) i odrzuca pliki powyżej 8 MB.
- Model **przepisuje** tabelę: wartości z kolumny „na 100 g" albo „na 100 ml", energia w kcal, brak wartości jako `null`. Polecenie zabrania przeliczania i szacowania (`backend/app/ai/prompts.py`). Gdy etykieta ma tylko kolumnę na porcję, wartości zostają puste.
- Resztę robi kod (`backend/app/core/label.py`): wartość niemożliwa (np. kJ przepisane jako kcal) nie trafia do formularza i jest wymieniona w uwagach; tłuszcz 0 g daje nasycone 0 g; sprzeczność (cukry większe od węglowodanów) i energia niepasująca do makroskładników są pokazane jako uwagi, bo kod nie wie, która liczba jest błędna.
- Odpowiedź to szkic: nazwa, marka, porcja, jednostka, osiem wartości i uwagi. Gdy nie odczytano żadnej wartości, serwer odpowiada błędem 422 z prośbą o lepsze zdjęcie.
- W formularzu pola wpisane ze zdjęcia są podświetlone. Pole, którego model nie odczytał, zostaje bez zmian. Nazwa i marka są wpisywane tylko w puste pola.
- Błędy są widoczne i rozróżnione: brak klucza (503), wyczerpany limit (429), odpowiedź niezgodna ze schematem po jednym ponowieniu albo błąd dostawcy (502). W każdym przypadku formularz można wypełnić ręcznie.
- Każde wywołanie modelu trafia do `ai_run` (zadanie, dostawca, model, tokeny, status). Koszt policzy licznik z etapu 2.

**Własny produkt.** Gdy zeskanowanego kodu nie ma ani w naszej bazie, ani w Open Food Facts, karta proponuje „Dodaj produkt": ten sam formularz, pusty.

- `PUT /api/foods/barcode/{kod}` tworzy produkt we wspólnym katalogu (ten sam kod to ten sam produkt dla wszystkich kont). Kluczem jest kod kreskowy, więc powtórzona wysyłka nie tworzy duplikatu; dla kodu, który już istnieje, działa jak poprawka.
- `origin` to `ai_label`, gdy formularz wypełniło zdjęcie, albo `user`, gdy wartości wpisano ręcznie. W obu przypadkach `macro_source = 'user'` i produkt jest od razu zweryfikowany, bo wartości zatwierdził człowiek.
- Kolejny skan tego kodu odpowiada z własnej bazy i nie pyta Open Food Facts.
- Zapis jest zarejestrowany w kolejce offline, ale bez podglądu: produkt dostaje identyfikator dopiero na serwerze, więc do dnia można go dodać po wysłaniu.
- Produkt bez kodu kreskowego: 4.8.

### 4.7 Cele dzienne

Cele dotyczą ośmiu wartości z etykiety. Każda ma stały rodzaj celu (`backend/app/core/targets.py`):

| Rodzaj | Składniki | Znaczenie na pasku |
|---|---|---|
| cel | kalorie, tłuszcz, węglowodany | „zostało X", po przekroczeniu „+X ponad cel" |
| co najmniej | białko, błonnik | po osiągnięciu „cel osiągnięty", przekroczenie nie jest problemem |
| najwyżej | nasycone, cukry, sól | „zostało X do limitu", po przekroczeniu „+X ponad limit" |

- **Cele są wersjonowane datą.** Zapis obowiązuje od oglądanego dnia do następnej zmiany. Dni wcześniejsze zachowują cele, które wtedy obowiązywały, więc zmiana celu nie przepisuje historii.
- `PUT /api/targets/{od_dnia}` zapisuje komplet ośmiu wartości (puste = bez celu). Zapis z tą samą datą zastępuje poprzedni (idempotentny). Usunięty cel nie wraca z wcześniejszej wersji, bo zapisywany jest wiersz „bez celu".
- `GET /api/targets/{dzień}` zwraca cele obowiązujące w danym dniu: wersję z najpóźniejszą datą nie późniejszą niż ten dzień.
- Cel musi być większy od zera; górne granice chronią przed literówką (np. 10 000 kcal).
- Pasek pokazuje sumę dnia (także podgląd z kolejki offline) względem celu. Wartości bez celu są pokazane drobno pod paskami.
- Gdy białko, tłuszcz albo węglowodany nie mają celu (np. ustawiono ręcznie tylko kalorie), dziennik pokazuje plan z profilu (4.10) i przycisk „Ustaw cele z planu"; bez profilu odsyła do zakładki „Profil". Formularz celów ma przycisk „Wypełnij z planu".
- **[ZAŁOŻENIE]** Kalorie przekroczone choćby o 1 kcal są oznaczone jako „ponad cel". Tolerancję dodamy, jeśli będzie przeszkadzać.

### 4.8 Wyszukiwarka, ostatnie, ulubione, produkt bez kodu

Ekran „Dodaj do: [posiłek]” (z przycisku przy posiłku w Diecie): wyszukiwarka, kafelki „Skanuj kod”, „Zdjęcie posiłku (AI)”, „Opisz posiłek (AI)”, „Dodaj własny”, a pod spodem zakładki (od 30.11.2026): **Ostatnie** (kopiowanie z innego dnia, poprzednie posiłki, ostatnie produkty), **Ulubione** (dania i produkty z gwiazdką) i **Dania** (wszystkie zapisane). Telefon pamięta ostatnio wybraną zakładkę. Wynik wyszukiwania to jedna lista: najpierw własna baza, potem duża baza produktów; użytkownik nie widzi, skąd pochodzi wynik.

- **Własna baza** (katalog wspólny i prywatne produkty konta) jest przeszukiwana przy pisaniu (`GET /api/foods/search?q=`). Każde słowo zapytania musi być początkiem słowa w nazwie albo marce, bez polskich znaków i wielkości liter („ser wiej" znajduje „Serek wiejski"). Wyżej są całe słowa, nazwa zaczynająca się od zapytania, produkty często dodawane do dziennika i ulubione (liczy się dziennik i gwiazdki zalogowanego konta). Logika: `backend/app/core/search.py`. Dopasowanie jest liczone w Pythonie, bo baza ma setki produktów; indeksy pg_trgm przydadzą się w etapie 6.
- **Open Food Facts** jest przeszukiwane samo, po 0,9 s pauzy w pisaniu (od 3 znaków) albo od razu po „Szukaj” na klawiaturze, które też chowa klawiaturę (`GET /api/foods/search/off?q=`; do 19.11.2026 tylko na przycisk). Wyniki są pamiętane na czas sesji, więc powrót do tego samego zapytania nie zużywa limitu. Wyszukiwanie idzie przez search-a-licious (`https://search.openfoodfacts.org/search`): stare API v2 nie ma wyszukiwania po nazwie. OFF pozwala na 10 wyszukiwań na minutę z jednego adresu i za przekroczenie blokuje adres, dlatego serwer przepuszcza najwyżej 8 na minutę i nie wyszukuje przy każdym znaku. Wynik z OFF nie zapisuje się w bazie: po wybraniu produkt jest pobierany po kodzie kreskowym, jak przy skanie.
- **Ostatnie** (`GET /api/foods/recent`): 20 ostatnio jedzonych produktów, każdy raz, z ilością z ostatniego wpisu, która jest podpowiedzią przy dodawaniu.
- **Ulubione** (osobne dla każdego konta, tabela `user_food_favorite`)**:** gwiazdka na karcie produktu i (od 30.11.2026) wprost na listach: ostatnich, ulubionych i w wynikach z własnej bazy. Zmienia się od razu, także bez sieci (`PUT /api/foods/{id}/favorite` ze stanem, nie przełącznikiem, więc powtórka jest bezpieczna).
- **Produkty podstawowe z tabel USDA** (od 19.11.2026, `GET /api/foods/search/generic?q=`, `services/generic_search.py`): duża baza zna głównie produkty paczkowane, więc „papryka” dawała chipsy i przyprawy. Tani model tłumaczy zapytanie na styl USDA („papryka czerwona” → „Peppers, sweet, red”), USDA zwraca rekordy (Foundation i SR Legacy), kod wybiera najwyżej 6 z kaloriami i oceną nazwy od 0,35 (`core/micros.py`, `generic_candidates`), a drugi krótki model nadaje im polskie nazwy w tej samej kolejności (bez identyfikatorów, zasada 8; przy złej liczbie nazw zostają opisy USDA). Ta sama polska nazwa dwa razy (dwa zbiory USDA) zostaje raz. Wynik jest pamiętany dla zapytania (do 200 zapytań w pamięci serwera), więc powtórka nic nie kosztuje. Pomiar 19.11.2026: ok. 4 s na nowe zapytanie, trafne wyniki dla „papryka”, „sałata lodowa”, „pierś z kurczaka”. Wybór wyniku (`PUT /api/foods/generic/{fdc_id}` z polską nazwą) zapisuje produkt `kind = generic`, `origin = fdc`, `macro_source = reference` z makro (sól = sód × 2,5) i witaminami z rekordu; kluczem jest rekord USDA, więc powtórny wybór zwraca ten sam produkt. Brak wartości w rekordzie to NULL. Karta takiego produktu nie proponuje porównania z etykietą.
- **Rynek polski** (od 24.11.2026): zapytanie do search-a-licious ma filtr kraju sprzedaży `countries:"en:poland"` (`OFF_SEARCH_COUNTRY`, puste = wszystkie kraje) i sortowanie po popularności (`sort_by=-popularity_key`), więc „chleb tostowy” daje Pano z Biedronki, Carrefour, Lidl, Dan Cake, a nie marki z innych krajów. Marki przychodzą z przedrostkiem języka („xx:Pano”), który serwer zdejmuje.
- **Kalorie na liście:** search-a-licious przestał zwracać pole `nutriments` (sprawdzone 24.11.2026), przez co wszystkie wyniki miały „brak kcal” i poprzednia reguła je odrzucała, zostawiając praktycznie tylko skan kodu. Teraz kalorie są brane z `nutriscore_data` (energia w kJ). Produkt bez nich (np. masło, którego Nutri-Score nie podaje całkowitej energii) zostaje na liście z „–”, a jego karta pobiera pełne dane po kodzie kreskowym.
- **Kolejność dużej bazy** (`core/search.py`, `order_hits`; od 12.12.2026 z punktami): na sam dół idą wyniki bez żadnego słowa zapytania w nazwie, a słowa porównujemy z odmianą („tost” pasuje do „tostowy”). Wyżej podnoszą punkty: marka, którą już jadłeś (dziennik albo ulubione) 4, sieć wpisana w zapytanie 5, polski produkt (polska nazwa, język produktu albo kod 590) 2, produkt z dużej sieci 1,5. Remis rozstrzyga popularność z bazy. Nic nie jest odrzucane. Serwer pobiera 50 wyników i oddaje 20. Skutek uboczny: popularny produkt bez sklepu w bazie (np. Mlekovita na „masło”) spada pod produkty sieci, dopóki go nie zjesz.
- **Sklepy i marki** (od 12.12.2026, decyzja właściciela: aplikacja jest na razie pod niego, a marka mówi o makro więcej niż nazwa; `core/stores.py`): sieć produktu to sklep wpisany w bazie (pole `stores`, często puste), nazwa sieci w marce („Lidl”, „Piekarnia w sercu Lidla”) albo marka własna z listy (np. Pano, Vitanella, Mleczna Dolina → Biedronka; Pilos, Milbona, Crownfield → Lidl; K-Classic → Kaufland) [ZAŁOŻENIE: lista do uzupełniania]. Sieć jest na liście wyników jako mała etykieta przy marce.
  - **Marka w zapytaniu:** baza szuka słów tylko w nazwie, więc „chleb tostowy pano” dawało zero wyników (sprawdzone 12.12.2026), a Pano nazywa chleb „Tost”. Serwer rozpoznaje markę (marki własne z listy i marki z Twojego dziennika, bez polskich znaków i wielkości liter, od 3 liter) i wysyła ją jako filtr `brands:("xx:Pano" OR "xx:pano" OR "xx:PANO")`, bo baza zapisuje markę różnie. Gdy z nazwą i marką jest mniej niż 5 wyników, drugie zapytanie pyta o samą markę (o ile pozwala limit 8 na minutę) i dokłada wyniki bez powtórek.
  - **Sieć w zapytaniu** („jogurt lidl”) nie zawęża, bo produkty marek własnych mają w marce co innego (Milbona, Pilos), tylko podnosi produkty tej sieci; samo „lidl” szuka po marce sieci. Na liście najpierw własne produkty, potem produkty podstawowe z tabel (najwyżej 3, gdy są wyniki ze sklepów), potem duża baza.
- **Oszacuj (AI):** pod wynikami jest „Oszacuj „…” (AI)”, który otwiera opis posiłku z wpisanym zapytaniem. Warzywa na wagę i dania domowe rzadko są w bazie produktów (np. „sałata lodowa” daje tam tylko mieszanki paczkowane).
- **Dodaj własny** (do 19.11.2026 „Produkt bez kodu”; danie domowe, produkt na wagę): ten sam formularz co „Popraw", także ze zdjęciem etykiety. `PUT /api/foods/custom/{uuid}` z identyfikatorem nadanym na telefonie, więc zapis może czekać w kolejce offline bez ryzyka duplikatu. Taki produkt jest prywatny; identyfikator zajęty przez inne konto albo produkt wbudowany (woda, kawa) daje 404 bez nadpisania.

### 4.9 Dania i zapisane posiłki

Zestaw produktów z ilościami, np. „Śniadanie standard", dodawany do dnia jednym stuknięciem.

- **Danie** (od 30.11.2026): kilka wpisów pokazanych w Diecie jako jedna pozycja. Wpisy zostają osobno w bazie, łączą je `dish_id` i `dish_name`, więc sumy, witaminy, zamrożone wartości i oznaczenie szacunku liczą się jak dotąd. Wybrano to zamiast jednego wpisu-przepisu, bo skład da się rozwinąć, poprawić i rozdzielić bez utraty danych.
- **Zmiany dania** to zwykłe zapisy wpisów (działają bez sieci): nazwa, posiłek, porcja całego dania (gramy albo ½, 1½, 2×; składniki skalują się proporcjonalnie), ilość jednego składnika, „Rozdziel na produkty”, usunięcie. Składnik przeniesiony samodzielnie do innego posiłku wychodzi z dania. Kopia posiłku dostaje nowe `dish_id`.
- `PUT /api/diary/entries/{id}`: pole `dish_id` pominięte zostawia danie bez zmian (zapisy z kolejki sprzed tej wersji), jawny `null` wyjmuje wpis z dania. Identyfikator i nazwa muszą być razem.
- **Zapis:** „Zapisz jako danie” przy posiłku w Diecie, „Zapamiętaj danie” w rozwiniętym daniu albo przy szkicu AI. Formularz ma wybór „Jedno danie” albo „Osobne produkty” (`meal_template.as_dish`) i może od razu połączyć wpisy tego dnia. Gwiazdka: `PUT /api/meals/{id}/favorite` ze stanem.

- **Skład:** zapis bierze produkty posiłku z ilościami. Od 22.11.2026 także składniki ze zdjęcia i opisu, bo szacunek AI jest produktem (7.1); wcześniej były pomijane. Formularz pokazuje produkty posiłku z polami do odznaczenia (np. spaghetti bez zjedzonych przy okazji żelków). Ten sam formularz jest po „Dodaj do dnia” na ekranie AI, z nazwą podpowiedzianą ze składników.
- **Posiłek z wpisów:** `PUT /api/meals/{id}` przyjmuje zamiast `items` listę `entry_ids`; serwer bierze produkty i ilości z tych wpisów, w podanej kolejności. Potrzebne, bo telefon nie zna numeru produktu, który serwer zakłada dla szacunku AI. Zapis posiłku jest w tej samej kolejce offline co wpisy dziennika (`DIARY_SCOPE`), więc dociera po nich także po powrocie sieci.
- **Dodanie:** przy posiłku w Diecie stukasz „+ Dodaj”, a potem danie albo zestaw z zakładki „Dania” lub „Ulubione”; trafia do tego posiłku. Powstają zwykłe wpisy dziennika, po jednym na produkt, ze źródłem `meal`; danie ma wspólne `dish_id`, więc jest jedną pozycją. Działa bez sieci tak samo jak pojedynczy produkt. „Cofnij" usuwa właśnie dodane wpisy.
- **Zestaw przechowuje produkty i ilości, nie wartości.** Wartości liczy i zamraża wpis dziennika w chwili dodania (rozdział 8), więc poprawka produktu działa od tej pory w przód, a dodane wcześniej wpisy się nie zmieniają. Kalorie zestawu na liście są liczone według produktów na dziś.
- `GET /api/meals`, `PUT /api/meals/{uuid}` (nazwa i skład; powtórka zastępuje skład), `DELETE /api/meals/{uuid}` (wpisy w dzienniku zostają). Logika: `backend/app/core/meals.py`.
- Edycja składu zestawu (zmiana ilości, usunięcie produktu) nie jest jeszcze dostępna: zestaw zapisuje się od nowa z dziennika.

### 4.10 Profil i plan żywieniowy

Od 26.12.2026 Profil ma trzy widoki w przełączniku na górze. Widok jest częścią stanu nawigacji (`lib/nav.ts`), nie adresem (zasada 11):

- **„Sylwetka”** (domyślny): dane ciała i cel, poniżej „Twój plan” z celami. Otwierają go menu boczne i „Profil” w Diecie.
- **„Aplikacja”:** „Trening” (plan z pliku, talerze, zaciski, siłownia; 5.4), „Wygląd” (motyw, 2.1) i „Coach: co dostaje model” (zgoda, 7.2).
- **„Konto i AI”:** „Konto” (imię i nazwisko, hasło, wylogowanie), „AI w tym miesiącu” (7.2), „Apple Zdrowie (Skróty)” (token, 3.5), u administratora „Zaproszenia”, na końcu zwinięta „Diagnostyka”. Otwiera go plan konta w nagłówku.

Dane w „Sylwetce”: płeć, data urodzenia, wzrost, masa ciała, tryb życia, średnia kroków, treningi siłowe i cardio, cel (schudnąć, utrzymać, przytyć), tempo i opcjonalnie białko na kg. Z tego serwer liczy plan (`backend/app/core/profile.py`); to szacunek z ogólnych wzorów, punkt startowy.

| Liczba | Jak liczona | Źródło |
|---|---|---|
| Przemiana spoczynkowa (BMR) | 10 × kg + 6,25 × cm − 5 × wiek, +5 (mężczyzna) albo −161 (kobieta) | Mifflin-St Jeor, 1990 |
| Zapotrzebowanie (TDEE) | suma składników z tabeli niżej, podzielona przez 0,9 (trawienie ≈ 10% całości) | metoda czynnikowa |
| Deficyt / nadwyżka | tempo (kg/tydz.) × 7700 kcal ÷ 7 | 1 kg tkanki ≈ 7700 kcal |
| Białko (co najmniej) | domyślnie 2,2 g/kg na redukcji, 1,8 g/kg w pozostałych celach; do zmiany 1,2–3,1 | ISSN 2017 |
| Tłuszcz | 25% kalorii (20%, gdy białko zajmuje dużo kalorii) | National Academies, 20–35% |
| Węglowodany | reszta kalorii | — |
| Błonnik (co najmniej) | 14 g na 1000 kcal, nie mniej niż 25 g | Dietary Guidelines; WHO |
| Nasycone (najwyżej) | 10% kalorii | WHO |
| Sól (najwyżej) | 5 g | WHO |
| Cukry | bez limitu: zalecenie WHO dotyczy cukrów dodanych, a etykieta podaje wszystkie cukry | — |

**Zapotrzebowanie ze składników.** Jeden współczynnik „aktywności" mieszał pracę, chodzenie i treningi, a student dojeżdżający autem z 5000 kroków i czterema treningami nie pasował do żadnej kategorii. Każdy składnik jest więc liczony osobno i pokazany w tabeli „Na co idą kalorie":

| Składnik | Jak liczony |
|---|---|
| Przemiana spoczynkowa | Mifflin-St Jeor |
| Tryb życia (bez chodzenia i treningów) | siedzący +15% BMR (nauka, biuro, dojazd autem), mieszany +25%, praca na stojąco +40%, ciężka praca fizyczna +70% **[ZAŁOŻENIE]** |
| Kroki | średnia kroków × długość kroku (0,415 × wzrost u mężczyzn, 0,413 u kobiet) × 0,5 kcal na kg na km ponad spoczynek (równanie ACSM: 0,1 ml O₂ na kg na metr) |
| Trening siłowy | treningi w tygodniu × minuty × (5 MET − 1) × kg ÷ 7 dni; 5 MET to przysiad i martwy ciąg w Compendium of Physical Activities 2024 (trójbój „intensywnie": 6 MET), niżej ze względu na przerwy między seriami |
| Cardio | minuty w tygodniu × (7 MET − 1) × kg ÷ 7 dni |
| Trawienie | 10% całości |

Przykład: 80 kg, 180 cm, 28 lat, tryb siedzący, 5000 kroków (≈ 3,7 km ≈ 150 kcal), 4 treningi po 75 min (≈ 230 kcal dziennie) daje 2707 kcal, czyli 1,51 × BMR. Procenty trybu życia są dobrane tak, żeby całość mieściła się w zakresach PAL FAO/WHO/UNU 2004 (siedzący 1,40–1,69, aktywny 1,70–1,99, bardzo aktywny 2,00–2,40); test `test_whole_expenditure_stays_in_who_pal_ranges` tego pilnuje. Średnią kroków wpisuje się ręcznie (Zdrowie → Kroki → widok roczny); w etapie 3 przyjdzie z Apple Zdrowie, a trening z sesji w module treningowym.

Bezpieczniki w kodzie:

- Tempo redukcji: 0,25 / 0,5 / 0,75 / 1 kg na tydzień, ale najwyżej 1% masy ciała na tydzień. Szybsze wybrane tempo jest obniżane z wyjaśnieniem.
- Cel kaloryczny redukcji nie schodzi poniżej przemiany spoczynkowej. Gdy wybrane tempo by tego wymagało, plan zatrzymuje się na BMR i podaje wynikające z tego tempo.
- Tempo masy: 0,1 / 0,25 / 0,5 kg na tydzień.

Plan ma przy każdej liczbie opis, skąd się wzięła („Skąd te liczby"). **Plan nie zmienia celów sam:** przycisk „Ustaw jako cele dzienne od dziś" zapisuje je przez `PUT /api/targets/{dziś}` (4.7), więc wcześniejsze dni zachowują stare cele.

- `GET /api/profile` zwraca profil i plan (`null`, gdy profilu nie wypełniono). `PUT /api/profile` zapisuje cały profil (idempotentne) i zwraca nowy plan. Wiek liczony jest od dzisiejszej daty w strefie `DEFAULT_TIMEZONE`.
- Zapis profilu działa bez sieci (kolejka offline). Plan liczy serwer, więc do czasu wysłania ekran pokazuje informację, że plan przeliczy się po powrocie sieci.
- **Z pomiarów** (od 02.12.2026, przełącznik w profilu, domyślnie włączony): plan bierze masę ciała z trendu 7 dni (wpisy ręczne, Apple Zdrowie, waga z treningu; 7.4), gdy ostatni pomiar ma najwyżej 7 dni, i kroki ze średniej z Apple Zdrowie z 28 pełnych dni, gdy dni z krokami jest co najmniej 7. Bez tego liczą się wartości wpisane, które zostają zapasem. Plan zaczyna się od zdania, skąd wziął wagę i kroki. Cele dzienne zmieniają się dopiero po „Ustaw cele z planu”, jak dotąd.
- Masę ciała wpisuje się ręcznie albo bierze z pomiarów (wyżej). W etapie 3 będzie brana z trendu wagi z Apple Health, a zapotrzebowanie korygowane adaptacyjnie (6.4). Wtedy też AI skomentuje plan na podstawie gotowych liczb; liczby nadal liczy kod (zasada 2).

## 5. Moduł 2 — Trening

### 5.1 Punkt wyjścia: plan już jest aplikacją

Plik `Plan_AMP_2027.html` to nie dokument, tylko kompletny tracker w jednym pliku: dane planu, logika i dziennik. Zawiera:

- 29 szablonów tygodni, 139 sesji, 601 pozycji ćwiczeń, 26 różnych ćwiczeń;
- sześć faz z własnym maksem treningowym (TM); ciężar serii = TM × procent, zaokrąglony do 2,5 kg;
- e1RM liczony z tabeli RPE (nie wzorem Epleya), sugestie nowego TM z singli;
- arkusz podejść na test 29.12 i na zawody, z podpowiedzią trzeciego podejścia;
- dopasowanie długości planu do daty zawodów (powtórka lub usunięcie tygodnia);
- dziennik: kg, powtórzenia, RPE, odhaczenie; siłownia, masa ciała i notatka przy sesji;
- zapis w przeglądarce oraz w chmurze Claude'a, gdy plik działa jako artefakt.

**Wniosek:** modułu treningowego nie projektujemy od zera, tylko przenosimy istniejący. Do czasu przeniesienia nadal trenujesz z obecnym plikiem — nic nie tracisz.

### 5.2 Format danych

Dane planu są wyodrębnione do pliku `plan_amp_2027.json` (do katalogu `seed/` w repo). Struktura:

```
meta            daty: start 26.10.2026, test 29.12.2026, zawody (domyślnie 15.05.2027)
training_max    TM fazy 1 i domyślne przyrosty między fazami
rpe_table       tabela % maksa dla pary (powtórzenia, RPE)
attempts        współczynniki podejść i reguła trzeciego podejścia
blocks, phases  nazwy i opis bloków
exercises       26 ćwiczeń: bój, rodzaj, wskazówka techniczna
weeks[]         id, phase, block, note, days[]
  days[]        code (D1–D5, TEST, OPT, AMP), title, minutes,
                day_offset (dzień tygodnia) albo days_before_meet
    exercises[] name, lift (S/B/D), kind, tier, sets, reps, percent_tm, rpe, weight_hint, note
```

`kind`: `sets` (serie na % TM), `single` (jedynka do RPE), `acc` (akcesoria), `att` (podejście). Pełny opis pól jest w samym pliku, w sekcji `field_guide`.

Format dziennika w obecnej aplikacji (do migracji):

```
klucz sesji:  "<id tygodnia>-<kod dnia>", np. "t03-D2"; powtórzony tydzień ma sufiks "b"
wpis sesji:   { e: { "<indeks ćwiczenia>": { kg, reps, rpe, done, ok } }, gym, bw, note, at }
ustawienia:   { tm: { "<faza>": { S, B, D } }, meet, adj: { ins, rem }, collars, bw }
```

### 5.3 Co robimy

1. Logika (`tm_for`, `load_for`, `e1rm`, `attempts_for`, budowa kalendarza z szablonów) przepisana na Python w `core/training.py`, z testami porównującymi wyniki z obecnym plikiem.
2. Ekrany przeniesione do React z zachowaniem obecnego układu, który już znasz.
3. Jednorazowa migracja dotychczasowych wpisów z dziennika do Postgresa.
4. Nowe względem obecnego pliku: masa ciała z modułu 3 zamiast ręcznego wpisu, powiązanie sesji z tętnem z opaski, dane dla Coacha.

**Źródło prawdy (25.11.2026).** Przenosimy żywą wersję planu z artefaktu (zmiany do 22.11.2026), a nie plik z 11.11: inne maksy fazy 1 (167,5 / 125 / 205 kg), stałe ciężary w tygodniach 1–4 (pole `fixed_kg`, „ciężary sprzed zmiany maksów”), mniej ćwiczeń od tygodnia 5 i dwa nowe ćwiczenia. Stary dziennik odwołuje się do numerów ćwiczeń z tej wersji, więc inna wersja planu przesunęłaby wpisy. `seed/plan_amp_2027.json` powstaje z artefaktu skryptem, który zamienia skrócone pola (`n`, `l`, `k`, `kg`…) na pełne nazwy; poprzednia wersja pliku leży w `exports/` (poza repo).

### 5.4 Zakładka „Trening” (od 25.11.2026)

Część 1: codzienne logowanie. Od 14.12.2026 to widok „Sesja” (wygląd w 2.1); wcześniej układ jak w starym pliku, w tokenach „Kredy”.

- **Oś sezonu** (w widoku „Plan” od 14.12.2026, a od 26.12.2026 znów także na górze Sesji, nad nagłówkiem tygodnia; tylko plan trójbojowy, oś planu ogólnego jest w „Planie”, 5.8): gryf, na nim rząd krążków, po jednym na tydzień, w kolorze intensywności z planu (5 rozładowanie, 10 akumulacja, 15 siła i taper, 20 intensyfikacja, 25 peak, test, start). Wybrany tydzień ma obwódkę, bieżący kreskę pod krążkiem. Stuknięcie otwiera tydzień. W „Planie” nad osią numer tygodnia, blok i odliczanie do testu i do zawodów.
- **Sesja po otwarciu**: kolejna po ostatniej zapisanej (treningi bywają przesunięte względem kalendarza); zapisana w ciągu 8 godzin zostaje na ekranie, a gdy kolejna jest dalej niż 6 dni od dziś, wraca kalendarz (dzisiejsza albo najbliższa, z dopiskiem „Dziś wolne”). Wybór tygodnia i dnia to stan, nie adres (AGENTS.md, zasada 11).
- **Ćwiczenie**: zalecenie z planu, ciężar (z TM fazy albo `fixed_kg`, przy singlu „≈”), talerze na stronę z zaciskami albo bez, wskazówka techniczna (od 14.12.2026 w jednej linijce, dłuższa z „więcej”), przy akcesoriach „Ostatnio” (przy „Różnych siłowniach” najpierw z tej samej siłowni, przy jednej siłowni ostatni wynik bez nazwy klubu). Wpis to kg, powtórzenia i RPE na całe ćwiczenie, jak w starym pliku. „Odhacz” (od 14.12.2026 przycisk ✓) przy serii bez ciężaru wpisuje ciężar z planu. e1RM pokazuje się po zapisie (liczy serwer).
- **Rozgrzewka** (od 09.12.2026): na karcie pierwszego ćwiczenia każdego boju w sesji (serie albo singiel, np. singiel przysiadu przed seriami przysiadu) przycisk „Rozgrzewka” rozwija drabinkę pod ciężar z planu: pusty gryf × 8 (martwy × 5), potem 40% × 5, 55% × 3, 65% × 2, 75% × 1 i 85% × 1 ciężaru roboczego (od 11.12.2026 według zasad planu „Rozgrzewka pod single”, decyzja właściciela: ta sama drabinka przed seriami i singlami; wcześniej 50/70/85/92%), zaokrąglone do 2,5 kg, każdy krok z talerzami na stronę według ustawień sprzętu. Krok, który po zaokrągleniu nie jest cięższy od poprzedniego albo nie jest lżejszy od roboczego, odpada; z zaciskami krok między gryfem a gryfem z zaciskami rośnie do 25 kg. Kolejne ćwiczenia tego boju w sesji są już po rozgrzewce i jej nie mają, akcesoria też. Liczy serwer (`core/warmup.py`, pole `warmup` ćwiczenia w `GET /api/training/week/…`). Rozgrzewka pod otwarcie w teście i na zawodach zostaje w „Start” (5.6).
- **Arkusz podejść** (test, zawody, od 26.11.2026): przy każdym podejściu ciężar z planu (z maksu do podejść), ciężar, RPE i „zaliczone / spalone”; pod bojem podpowiedź trzeciego podejścia po drugim; na dole najlepsze zaliczone, suma i punkty IPF GL (masa ciała z sesji, bez wpisu domyślna z planu).
- **Sesja**: siłownia (podpowiedzi z dziennika; od 14.12.2026 przycisk „Siłownia: … ▾” pod tytułem, który rozwija pole i ostatnie siłownie; od 18.12.2026 tylko przy „Różnych siłowniach”), masa ciała rano, notatka.
- **Przełożenie treningu** (od 08.12.2026): pod datą sesji „Przełóż trening” → „Na dziś”, „Na jutro” albo inny dzień, najwyżej 6 dni od daty z planu. Zapisuje się tylko ta decyzja (`session_move`); kalendarz układa resztę (`core/season.py`, `apply_moves`): trening po przełożonym, który wypadłby tego samego dnia albo wcześniej, przesuwa się na dzień po nim, i tak dalej, aż któryś ma wolny dzień. Przy planie pn/wt/czw/pt/sob D1 przełożony na wtorek spycha D2 na środę, a D3 zostaje w czwartek. Kolejność z planu zostaje (trening musi wypaść po poprzednim), a test i zawody mają stałą datę: nie da się ich przełożyć ani zepchnąć. Sesja pokazuje „Przełożony z pon 7.12” z „Wróć do dnia z planu” albo „Przesunięty z …, bo wcześniejszy trening przełożono”; cofnięcie przełożenia cofa też przesunięcia. Przełożyć można tylko niezaczęty trening (zaczęty ma już dzień zapisu). Kalendarz z przełożeniami widzą wszystkie widoki: oś i dni tygodnia, „Dziś”, Coach, masa ciała z sesji i cel płynów (4.13). Ramy tygodnia (pn–nd) się nie zmieniają.
- **Sprzęt** (Profil → „Aplikacja” → „Trening”, od 25.11.2026): największy talerz na siłowni, 25 kg (domyślnie) albo 20 kg (np. siłownia bez dwudziestek piątek), i zaciski 2 × 2,5 kg. Talerze na stronę liczy serwer z tych ustawień (`GET/PUT /api/training/equipment`, zapis przez kolejkę offline). Import planu ich nie zmienia.
- **Siłownia przy treningu** (Profil → „Aplikacja” → „Trening”, od 18.12.2026, widoczne też bez planu): „Jedna siłownia” (domyślnie) albo „Różne siłownie”, dla kogoś, kto trenuje w kilku klubach i chce oddzielne „Ostatnio” dla wyciągów i maszyn. Przy jednej siłowni sesja nie ma przycisku „Siłownia”, a „Ostatnio” nie filtruje po klubie; siłownie zapisane wcześniej zostają w dzienniku. Ustawienie należy do użytkownika, nie do planu (`training_settings`), więc przełączenie planu go nie zmienia. Zapis tym samym `PUT /api/training/equipment` (pole `track_gym`; pole pominięte nie zmienia wartości, więc stare zapisy z kolejki działają). Migracja ustawiła „Różne siłownie”, gdy dziennik miał już co najmniej dwie różne siłownie (po normalizacji nazwy).
- **Pierwszy tydzień fazy**: karta z obecnymi TM i podpowiedzią z dziennika (zaliczone podejścia, a bez nich single z RPE ≥ 7 z poprzedniej fazy, w dół do 2,5 kg). „Zastosuj” wpisuje podpowiedź jako TM fazy.
- Bez planu w bazie zakładka prosi o plik. Z planem wgranie nowej wersji jest w Profilu → „Aplikacja” → „Trening” → „Plan treningowy” (od 26.11.2026, z nazwą wgranego planu), jako „Wczytaj plan z pliku” na dole widoku „Plan” w Treningu (do 13.12.2026 na dole sesji) i od 14.12.2026 na liście planów pod pigułką planu (5.8). Import przyjmuje sam plan albo `{ plan, settings, logs }` (dziennik i ustawienia w formacie starego pliku). Sesje z pliku zastępują te same sesje w bazie, pozostałe zostają, więc import można powtórzyć. Od 14.12.2026 plik z nazwą (`meta.name`) wgranego, niezarchiwizowanego planu aktualizuje ten plan w miejscu, a plik z inną nazwą tworzy nowy plan obok poprzednich; wgrany plan staje się aktywny (5.8). Plik z planem i dziennikiem jest osobisty i nie trafia do repo.

API (`backend/app/api/training.py`, logika w `core/season.py` i `core/training.py`):

- `GET /api/training/season?today=` — oś sezonu, nagłówek, sesja do pokazania; bez planu `plan_name: null`.
- `GET /api/training/week/{indeks}` — tydzień z sesjami, ciężarami, talerzami, e1RM, „ostatnio”, kartą nowej fazy, listą siłowni i `track_gym`.
- `PUT /api/training/sessions/{klucz}/entries/{indeks}` — wpis ćwiczenia w całości (pusty usuwa); `PUT /api/training/sessions/{klucz}` — siłownia, masa ciała, notatka. Oba idempotentne, przez kolejkę offline (`trainingEntry`, `trainingSession`, jedna kolejka `training`).
- `PUT /api/training/sessions/{klucz}/date` — przełożenie (`{date}`; data z planu cofa przełożenie; 422 z powodem, gdy się nie da). Idempotentne, przez kolejkę offline (`trainingMove`); podgląd zmienia datę tej sesji, przesunięcie kolejnych liczy serwer. Sesja ma pola `moved_from` i `pushed`.
- `PUT /api/training/plan` — import (wymaga sieci); odpowiedź ma `plan_id` i `created` (nowy plan obok poprzednich).
- Wiele planów, tryb ogólny i postęp: 5.8.

Zgodność z oryginałem: kalendarz, statusy, punkty e1RM, sugestie TM, „ostatnio”, siłownie, ciężary wszystkich pozycji i wybór sesji porównane z kodem JavaScript żywego planu na prawdziwym dzienniku, w czterech scenariuszach (także z dodanym i usuniętym tygodniem): zero różnic. Testy w repo używają sztucznego planu (`backend/tests/training_plan.py`).

### 5.6 Sezon, Maksy, Start, Zasady (od 26.11.2026)

Do 13.12.2026 podzakładki pod osią sezonu, jak w starym pliku. Od 14.12.2026 cztery widoki (stan, nie adres): „Plan” (oś sezonu, od 26.12.2026 także w Sesji, i lista tygodni z „Sezonu”), „Wyniki” (przełącznik Maksy · Start) i „Więcej” (przełącznik Zasady · Wideo); stuknięcie tygodnia albo „Otwórz arkusz” przenosi do „Sesji”.

- **Sezon**: wszystkie tygodnie w częściach z pliku planu (np. jesień do testu, wiosna do zawodów): kolor intensywności, daty, blok, test, zawody, powtórki i święta, zrobione sesje. Stuknięcie otwiera tydzień.
- **Maksy**: cele z sumą i punktami GL oraz wierszem „Teraz (z singli)”; TM każdego bloku do wpisania (puste = wartość z planu, ręczne oznaczone), przy sugestii przycisk „z dziennika: …” i „Zastosuj sugestie”; wykres e1RM w czasie (jedna kropka na bój i dzień, kreski testu i zawodów, stuknięcie pokazuje wartości z dnia; kolory z talerzy, linia martwego w ciemnym motywie `--chart-d` po walidacji palety) z tabelą; kalkulator e1RM (powtórzenia 1–6, RPE 6–10, liczy serwer, wymaga sieci).
- **Start**: test i zawody: maks do podejść (najlepszy e1RM z singli z RPE ≥ 8 z tygodni kontekstu, bez nich TM fazy zastępczej), trzy podejścia z sumą, rozgrzewka pod otwarcie, przycisk do arkusza. Data zawodów: po zmianie serwer dopasowuje długość planu (najpierw cofa wcześniejsze zmiany w tygodniach, które nie minęły, potem dodaje powtórkę albo usuwa tydzień z `prefer_weeks`, najwyżej 4 tygodnie). Wymaga sieci. Tabela wyników: wynik bazowy, test, zawody.
- **Zasady**: tekst planu (jak czytać trening, skala RPE, sprzęt…).

Teksty osobiste (cele, waga startowa, lista pakowania, zasady) są w pliku planu w polu `notes` jako akapity, listy i tabele, bez HTML. Parametry: `attempts.fallback_phase`, `attempts.default_bodyweight`, `meet_date_adjustment.spring_weeks` i `relative_days`, `meta.meet_name`, `meta.meet_date_range`. Wszystko wyciągnięte ze starego pliku tym samym konwerterem co plan.

API (`backend/app/api/training_plan.py`, logika w `core/meet.py`):

- `GET /api/training/maxes`, `PUT /api/training/tm/{faza}` (TM fazy w całości; wartość równa domyślnej nie zostaje zapisana ręcznie; przez kolejkę offline, `trainingTm`), `GET /api/training/calculator?kg=&reps=&rpe=`.
- `GET /api/training/start`, `PUT /api/training/meet` (`{date, today}`; błąd 422 z powodem, gdy dopasowanie jest niemożliwe), `GET /api/training/rules`.
- W tygodniu sesja z podejściami ma `sheet`, tydzień w sezonie `holidays`, sezon `groups`. Nowe pola są opcjonalne dla starszej kopii w telefonie, więc `CACHE_VERSION` zostaje.

Zgodność z oryginałem: maks do podejść, podejścia, rozgrzewka, arkusz i GL, trzecie podejście, kalkulator, domyślne TM, wiersz „Teraz” i dopasowanie do daty (osiem dat zawodów, w tym cofanie zmian i błędy) porównane z kodem JavaScript żywego planu na prawdziwym dzienniku dla trzech dat „dziś” (listopad, marzec, kwiecień): zero różnic.

### 5.5 Animacje techniki (od 25.11.2026)

Przy ćwiczeniu przycisk „Technika ▾” (do 13.12.2026 z ikoną ludzika) otwiera animowanego ludzika z boku i 3–5 punktów techniki. Na razie boje ze sztangą i warianty z planu: przysiad (też z pauzą 2 s, tempo 3-1-0, z pinów), wyciskanie z pauzą, T&G, z pauzą 3 s, Larsen, spoto, wąskim chwytem, martwy ciąg (też z pauzą pod kolanem) i RDL. Akcesoria dojdą później.

- Animacje są własne, rysowane w kodzie (SVG), bez obcych grafik i licencji, i działają bez sieci.
- Pozy liczy prosta mechanika (`web/src/features/training/technique/skeleton.ts`): kości mają stałą długość, sztanga zostaje nad środkiem stopy, a kolano, biodro i łokieć wyznacza kinematyka odwrotna dwóch kości. Warianty różnią się przebiegiem czasu (pauzy, tempo) i sceną (ławka, piny), a nie rysunkiem (`moves.ts`). To prezentacja, nie obliczenia treningowe.
- **Ilustracje z klatek (od 27.11.2026)** zastępują ludzika tam, gdzie są gotowe. Każde ćwiczenie to jeden obrazek z dwoma panelami (start i koniec ruchu), generowany przez właściciela w czacie Gemini według `docs/ilustracje-techniki.md`. `scripts/technique_frames.py` tnie go na dwie klatki WebP wyrównane po sprzęcie (`web/public/technique/<nazwa>-1.webp`, `-2.webp`, ok. 15–20 kB), a `technique/illustrations.ts` ustala przebieg: krótkie przejście (0,3 s) i postój na każdej klatce. Warianty różniące się czasem korzystają z tych samych klatek: przysiad z pauzą ma 2 s postoju na dole z odliczaniem, tempo 3-1-0 ma wolne, 3-sekundowe przejście w dół z odliczaniem i sekundę pauzy. Klatki są w pamięci telefonu (precache), więc działają bez sieci. Gotowe 27.11.2026: przysiad i jego dwa warianty; reszta ćwiczeń ma do czasu ilustracji ludzika.
- **Film ruchu (od 27.11.2026):** z dwóch klatek ćwiczenia model wideo **Wan 2.1 FLF2V 14B** (otwarty, Apache 2.0; pierwsza i ostatnia klatka → ruch pomiędzy) robi 3 s zejścia, a pętlę zamyka odwrócony klip: 6 s, H.264, ok. 300 kB (`web/public/technique/<nazwa>.mp4`). Liczone w Google Colab notatnikiem `scripts/colab/wan_flf2v_proba.ipynb` (L4 ok. 50 min z ładowaniem modelu, A100 szybciej, T4 za słaby). Przebieg steruje aplikacja (`VideoStep` w `illustrations.ts`): prędkość odtwarzania, postój na dole z odliczaniem, więc przysiad, przysiad z pauzą 2 s i tempo 3-1-0 korzystają z jednego filmu. Film nie jest w pamięci podręcznej aplikacji (Safari i service worker słabo obsługują wideo); bez sieci albo przy błędzie odtwarzania zostają klatki. Serwer odpowiada na zapytania `Range` (206), czego wymaga Safari. Gotowe 27.11.2026: przysiad.
- Ćwiczenie trafia do animacji po nazwie z planu. Stuknięcie w obrazek zatrzymuje pętlę; przy ograniczeniu ruchu w telefonie animacja startuje zatrzymana w dolnej pozycji.

### 5.7 Technika z wideo (próba, od 07.12.2026)

Widok „Więcej” → „Wideo” (do 13.12.2026 podzakładka „Wideo” pod osią sezonu) oraz przycisk „Wideo” na karcie przysiadu, ławy i martwego w sesji (od 09.12.2026). Telefon na statywie nagrywa jedną serię, a aplikacja mierzy to, co sędzia ocenia okiem: **głębokość przysiadu** (biodro poniżej kolana), **pauzę na ławie** (czas bez ruchu sztangi na klatce) i **zablokowanie w martwym ciągu**, a do tego **ścieżkę sztangi**. To próba: sprawdzamy, czy pomiar z jednej kamery jest dość dokładny, zanim powstanie z tego stała funkcja.

- **Na telefonie:** nagranie z aparatu albo z galerii (`<input type="file" accept="video/*">`, bez `capture`, więc działa też wybór gotowego filmu). Aplikacja przewija je co 0,05 s (20 klatek na sekundę, niezależnie od klatkażu nagrania), a **MediaPipe Pose Landmarker** (`@mediapipe/tasks-vision`, model „full”, tryb `VIDEO`, jedna osoba) znajduje 12 stawów: barki, łokcie, nadgarstki, biodra, kolana, kostki. Podczas analizy na nagraniu widać wykryty szkielet. Limit: 2 minuty nagrania.
- **Wideo nie opuszcza telefonu.** Na analizę idą tylko współrzędne stawów (`x`, `y` od 0 do 1 i pewność) z kolejnych klatek oraz proporcje kadru. Zapis wyniku (niżej) to same liczby i miniatury.
- **Liczy serwer** (`backend/app/core/technique.py`, `POST /api/technique/analyze`): wybiera stronę ciała lepiej widoczną w kamerze, wygładza przebieg, dzieli go na powtórzenia (zejście poniżej 60% zakresu ruchu, powrót powyżej 30%), a w każdym szuka najniższego punktu.
  - Przysiad: głębokość = (biodro − kolano) w najniższym punkcie, w ułamku długości uda. Co najmniej 5% długości uda poniżej kolana to „głęboko”, ±5% „na granicy”, wyżej „za płytko”.
  - Ława: pauza = czas, w którym nadgarstki (sztanga) są w odległości 3% zakresu ruchu od najniższego punktu.
  - Martwy ciąg (od 09.12.2026): powtórzenie to wyjście sztangi do góry. **Start** to ostatnia klatka przy podłodze przed wyjściem: wysokość bioder między kolanem (0%) a barkiem (100%) i kąt pleców (bark–biodro) do poziomu. „Biodra wstają przed barkami”, gdy w pierwszej 1/3 drogi sztangi biodro podnosi się co najmniej 1,5 raza bardziej niż bark. **U góry** (najwyższy punkt sztangi, średnia z 5 klatek) kąty w biodrze (bark–biodro–kolano) i kolanie (biodro–kolano–kostka); słabszy z nich decyduje: od 170° „zablokowane”, 160–170° „na granicy”, niżej „niedoprostowane” [ZAŁOŻENIE: kamera widzi kąt w rzucie, model myli się o kilka stopni]. `bottom_s` przy martwym to chwila oderwania.
  - Ścieżka sztangi (od 09.12.2026): środek widocznych nadgarstków z klatki na klatkę, wygładzony (`bar_path`: sekunda, `x`, `y` od 0 do 1 jak w kadrze, najwyżej 600 punktów). W przysiadzie i martwym przy każdym powtórzeniu odchylenie = rozpiętość ruchu sztangi w poziomie / jej droga w pionie, z kierunkiem (przód to strona, w którą wskazuje kolano względem biodra); powyżej 15% opis powtórzenia dostaje „sztanga odjeżdża do przodu (X% drogi w pionie)” [ZAŁOŻENIE]. Na ławie ścieżka jest tylko rysowana: łuk sztangi to tam norma.
  - Wynik: podsumowanie, przy każdym powtórzeniu pełne zdanie (`text`) i krótszy opis bez numeru i oceny (`detail`), wykres wysokości bioder albo sztangi z zaznaczonymi pauzami, odsetek klatek z widoczną sylwetką. Ostrzeżenie, gdy model gubił sylwetkę na ponad 30% klatek albo nie znalazł powtórzeń. `bottom_s` przy przysiadzie to klatka, z której liczona jest głębokość.
- **Ekran (od 07.12.2026, druga wersja):** w trakcie analizy zamiast przewijanego filmu jest podgląd na płótnie (bieżąca klatka ze szkieletem i duży procent), pasek postępu, trzy kroki (model, klatki z liczbą i szacunkiem „zostało ok. …”, liczenie) i „Przerwij”. Ekran nie gaśnie w trakcie (Wake Lock, jeśli telefon go obsługuje); zejście aplikacji do tła przerywa analizę z jasnym komunikatem. Wynik przysiadu zaczyna się od świateł sędziowskich (białe = głęboko, żółte = na granicy, czerwone = za płytko; w martwym tak samo dla zablokowania), a każde powtórzenie ma zdjęcie z dołu (w martwym z oderwania): wycinek wokół biodra i kolana (ława: rąk) z przerywaną linią na wysokości kolana w przysiadzie, zrobione na telefonie z tych samych punktów, które dostał serwer. Od 09.12.2026 podgląd w trakcie analizy rysuje ślad sztangi, a wynik ma obrazek ścieżki z całej serii na klatce z dołu pierwszego powtórzenia, z przerywanym pionem od startu.
- **Zapis przy ćwiczeniu (od 09.12.2026):** analiza otwarta przyciskiem „Wideo” na karcie ćwiczenia (bój S, B albo D w seriach albo singlu) ma pod wynikiem „Zapisz przy ćwiczeniu”. Zapisują się tylko liczby z `POST /analyze` (podsumowanie, powtórzenia z metrykami) i miniatury 160 px z dołu powtórzeń (JPEG, kilka kB), bez wideo i bez ścieżki. Telefon nadaje UUID, więc zapis bez sieci czeka w kolejce (`techniquePut`) i powtórka niczego nie dubluje. Karta ćwiczenia pokazuje potem „Wideo 9.12: …” z główną liczbą. Pod analizą w podzakładce „Wideo” jest historia „Zapisane analizy” od najnowszej, z filtrem boju: miniatura najsłabszego powtórzenia, główna liczba i zmiana względem poprzedniej analizy tego samego boju (po dacie sesji), w szczegółach powtórzenia i „Usuń analizę” (`techniqueDelete`, też offline). Główna liczba (`core/technique.py`, `result_headline`): przysiad średnia głębokość w % długości uda (+ = biodro pod kolanem), ława średnia pauza, martwy najsłabsze zablokowanie w stopniach i średnia wysokość bioder na starcie. Zmiana: „głębiej o 3 pp niż 9.11”, „pauza dłuższa o 0,2 s niż …”, „zablokowanie pełniejsze o 4° niż …”.
- **API:** `POST /api/technique/analyze` (`lift`: `squat`, `bench`, `deadlift`), `PUT /api/technique/results/{id}` (sesja, indeks ćwiczenia, bój zgodny z ćwiczeniem, inaczej 422), `DELETE /api/technique/results/{id}`, `GET /api/technique/results?lift=` (od najnowszej). Tydzień treningu (`/api/training/week/…`) ma przy boju `video`: ostatnią zapisaną analizę z główną liczbą.
- **Wymaga sieci:** biblioteka wczytuje się dopiero przy pierwszej analizie (osobny plik ok. 150 kB), a silnik WebAssembly (jsDelivr, ta sama wersja co w `package.json`, pilnuje test) i model (Hugging Face, ok. 9 MB) są większe niż limit pamięci offline aplikacji. Na karcie graficznej, przy błędzie na procesorze.
- **Ustawienie kamery:** statyw na wysokości bioder, z boku albo pod kątem 45°, cała sylwetka w kadrze, nikt inny w tle. Przy ławie z boku na wysokości ławki. Przy martwym i ścieżce sztangi dokładnie z boku: pod kątem ruch do przodu jest skrócony.

Kryteria próby (do sprawdzenia przez właściciela na 2–3 seriach każdego boju): pauza na ławie zgodna z ręcznym liczeniem klatek z dokładnością ±0,2 s; ocena głębokości zgodna z oceną właściciela (albo sędziego) na nagraniu. Martwy ciąg: ocena zablokowania zgodna z oceną właściciela na 2–3 seriach, w tym jednej celowo niedoprostowanej. Jeśli próba nie wyjdzie, zostaje ręczne oznaczanie dołu i pauzy na osi czasu filmu.

### 5.8 Wiele planów i tryb ogólny (etap 7, krok 1B, od 14.12.2026)

Trening przestaje być tylko trackerem planu AMP 2027: w bazie może być kilka planów, a jeden jest aktywny. Plan ma tryb: trójbojowy (`powerlifting`, jak AMP 2027) albo ogólny (`general`, np. plan na siłownię przy redukcji). Kroki etapu: `docs/etap-7.md`.

- **Aktywny plan.** Wszystkie widoki i endpointy (Trening, Dziś, Coach, cel płynów, masa ciała z sesji, sprzęt w Profilu) czytają aktywny plan (`Loaded` w `api/training.py`; bez znacznika aktywności najstarszy niezarchiwizowany). Dziennik, TM, przełożenia, sprzęt i analizy wideo są przypisane do planu (`plan_id`), więc każdy plan ma własne i zmiana aktywnego ich nie dotyka.
- **Import** (`PUT /api/training/plan`): plik z nazwą istniejącego, niezarchiwizowanego planu aktualizuje go w miejscu (tak działał import AMP 2027: dziennik, TM i przełożenia zostają); inna nazwa tworzy nowy plan (`source = "import"`). W obu przypadkach wgrany plan staje się aktywny. Import nie kasuje innych planów ani ich dzienników. Tryb planu bierze się z `meta.mode` (brak = `powerlifting`).
- **Przełącznik:** pigułka „Nazwa planu ▾” nad przełącznikiem widoków Treningu rozwija listę planów (nazwa, tryb, liczba tygodni, zrobione sesje), aktywny z zieloną kropką. Stuknięcie planu robi go aktywnym, „Archiwizuj” chowa plan z listy (z potwierdzeniem); pod listą „+ Nowy plan” (kreator, 5.9) i „Wczytaj plan z pliku”. Zmiana planu i archiwizacja wymagają sieci (jak import). Po zmianie, imporcie i archiwizacji (wspólne `resetAfterPlanChange` w `web/src/lib/offline.ts`) lista się zamyka, Trening wczytuje się od nowa i wraca do sesji, a zakładki czytające aktywny plan (Coach, Waga na start, tydzień startowy, cel płynów, historia analiz wideo) się odświeżają; wybrany tydzień nigdy nie wychodzi poza plan (`safeWeekIndex`). Dopóki w kolejce offline czekają zapisy treningu albo analizy wideo (`techniquePut`, `techniqueDelete`), przełączenie, archiwizacja i wybór pliku planu (w Treningu i w Profilu) są zablokowane z komunikatem: te zapisy trafiają do aktywnego planu, a import pliku o innej nazwie od razu go zmienia.
- **Archiwum:** plan dostaje `archived_at` i znika z listy, ale jego wiersz, dziennik i analizy zostają w bazie. Jeśli był aktywny, aktywny staje się najnowszy z pozostałych. Ponowny import pliku o tej nazwie tworzy nowy plan (archiwum się nie zmienia). Przywracanie z archiwum w aplikacji nie istnieje.
- **Tryb ogólny** (`meta.mode = "general"`): bez `test_date`, `default_meet_date`, `attempts` i `training_max`. Tygodnie mogą nie mieć fazy (domyślnie 1) ani bloku, dni ustawia `day_offset` (`days_before_meet` jest błędem pliku). Kalendarz liczy `build_season` bez daty zawodów. Ćwiczenie ma zakres powtórzeń (`reps`, np. `"8-10"`), RPE (np. `"7-8"`), opcjonalnie `increment_kg` (krok ciężaru, domyślnie 2,5 kg) i partię mięśniową `muscle_group` (w pozycji dnia albo w katalogu `exercises`): `chest` Klatka, `back` Plecy, `shoulders` Barki, `biceps`, `triceps`, `quads` Czworogłowe, `hamstrings` Dwugłowe uda, `glutes` Pośladki, `calves` Łydki, `core` Brzuch; inna wartość i brak to „Inne”. Endpointy maksów, TM, startu i daty zawodów zwracają dla planu ogólnego 409; Coach i Waga nie mają wtedy zawodów, limitu kategorii ani tygodnia startowego.
- **Podwójna progresja** (`core/progression.py`, `progression_hint`): z ostatniego wyniku tego ćwiczenia przed sesją (`last_result`, najpierw z tej samej siłowni). Górna granica zakresu przy RPE w normie → „dołóż 2,5 kg → X × dolna granica”; górna granica przy RPE co najmniej o 0,5 ponad górną granicę planu → „zostań przy ciężarze”; poniżej dolnej granicy przy takim RPE → „zejdź o krok”; w pozostałych przypadkach → „dobij powtórzenia” (o jedno, najmniej do dolnej granicy). Bez zakresu liczbowego (np. „30-45 s”, „AMRAP”) albo bez ostatniego ciężaru i powtórzeń nie ma podpowiedzi. Na karcie ćwiczenia to pigułka pod nazwą (zielona przy dokładaniu, żółta przy zejściu), a jej ciężar i powtórzenia są podpowiedzią w pustych polach wpisu.
- **Ekran planu ogólnego:** widoki Sesja · Plan · Postęp · Zasady (bez Maksów, Startu i Wideo bojów), bez odliczania i karty nowej fazy. W „Plan” prosta oś tygodni: numer i cienki zielony pasek zrobionych sesji, bieżący z kropką; lista tygodni bez kolorów talerzy. Na karcie ćwiczenia zamiast „Akcesorium” partia mięśniowa, „Ostatnio” przy każdym ćwiczeniu. Plan trójbojowy wygląda jak po kroku 1A.
- **Postęp** (`ProgressView.tsx`): serie na partię w wybranym tygodniu (od bieżącego, strzałki zmieniają tydzień): odhaczone ćwiczenie liczy wszystkie swoje serie, pasek biały w trakcie i zielony po zrobieniu planu partii, obok „zrobione/zaplanowane”. Pod spodem rekordy: największy ciężar każdego ćwiczenia (przy remisie więcej powtórzeń, przy pełnym remisie pierwszy raz), z partią i datą, od najświeższego. Liczy serwer (`weekly_volume`, `exercise_records`).

Przykład pliku planu ogólnego (fragment):

```json
{
  "meta": { "name": "Góra / dół", "mode": "general", "start_date": "2026-11-30" },
  "blocks": { "base": { "name": "Baza", "focus": "Technika i powtórzenia." } },
  "exercises": {
    "Wyciskanie hantli": { "muscle_group": "chest", "cue": "Łopatki ściągnięte." },
    "Przysiad goblet": { "muscle_group": "quads" }
  },
  "notes": { "rules": [{ "title": "Progresja", "blocks": [{ "type": "p", "text": "…" }] }] },
  "weeks": [
    { "id": "g01", "block": "base", "days": [
      { "code": "A", "title": "Góra", "minutes": 60, "day_offset": 0, "exercises": [
        { "name": "Wyciskanie hantli", "kind": "acc", "sets": 3, "reps": "8-10", "rpe": "7-8" },
        { "name": "Uginanie", "kind": "acc", "sets": 2, "reps": "12-15", "muscle_group": "biceps" }
      ] }
    ] }
  ]
}
```

API:

- `GET /api/training/plans` — niezarchiwizowane plany (aktywny pierwszy): `id`, `name`, `mode`, `source`, `is_active`, `created_at`, `weeks`, `sessions`, `done`, `start`, `end`.
- `PUT /api/training/plans/{id}/activate` — aktywny plan (204, powtórka nic nie zmienia; zarchiwizowany albo nieznany 404).
- `DELETE /api/training/plans/{id}` — archiwizacja (204, powtórka nic nie zmienia).
- `GET /api/training/progress?today=` — `current_week`, `weeks[]` (`groups`: `group`, `label`, `done`, `planned`) i `records[]` (`name`, `group`, `label`, `kg`, `reps`, `date`).
- `GET /api/training/season` ma też `plan_id` i `mode`; ćwiczenie w `GET /api/training/week/…` ma `muscle_group`, `muscle_label` i `progression` (`kind`: `add` | `reps` | `hold` | `reduce`, `kg`, `reps`, `text`; tylko plan ogólny). Nowe pola są opcjonalne, więc `CACHE_VERSION` zostaje.

### 5.9 Kreator planu: gotowe plany, plan z AI i plan własny (etap 7, kroki 2–4, od 15.12.2026)

Nowy plan powstaje w aplikacji, bez pliku. Gotowe plany powstają bez AI: silnik jest deterministyczny, te same odpowiedzi dają ten sam plan (`core/plan_builder.py`, katalog ćwiczeń `core/exercise_catalog.py`). Zapisany plan ma `mode = "general"` i `source = "preset"` (gotowy), `"ai"` (z AI) albo `"manual"` (ułożony samodzielnie; oba opisane niżej) i działa jak każdy plan ogólny z 5.8.

- **Wejście.** Pusty Trening pokazuje kreator zamiast samego importu, a w liście planów jest „+ Nowy plan” (zablokowany, gdy w kolejce czekają zapisy planu, jak przełączanie). Ekran startowy ma cztery wejścia: zielona karta „Dopasuj z gotowych”, fioletowa „Ułóż z AI” (od kroku 3) i szara „Ułożę sam” (od kroku 4) oraz link „Wczytaj plan z pliku JSON”. Etapy kreatora (start, kwestionariusz, podgląd) są stanem komponentu, adres się nie zmienia (zasada 11).
- **Kwestionariusz** w czterech krokach z kropkami postępu i „Zamknij”: (1) cel (budowa mięśni, siła, redukcja, forma ogólna, wsparcie sportu) i staż; (2) treningi w tygodniu 2–6, opcjonalnie dni tygodnia (dokładnie tyle, ile treningów, albo żadnego), długość sesji 30/45/60/75/90 min, inny sport (rodzaj, ile razy, opcjonalnie dni); (3) sprzęt (pełna siłownia, domowa sztanga, hantle), ograniczenia (kolana, dolny odcinek pleców, barki, łokcie i nadgarstki; wielokrotny wybór), uwagi; (4) priorytet (równo, góra, nogi i pośladki, plecy, klatka i ramiona, trzy boje), długość bloku 4/6/8/12 tygodni, data startu (domyślnie najbliższy poniedziałek, w poniedziałek dziś). Odpowiedzi podpowiada Profil: cel (redukcja/utrzymanie/masa → redukcja/forma ogólna/budowa mięśni), treningi siłowe w tygodniu (przycięte do 2–6), długość sesji (najbliższa z listy), cardio > 0 → sport wytrzymałościowy z liczbą sesji ≈ minuty/45 (1–7). Kreator pisze „Podpowiedziane z Profilu — możesz zmienić” i nie zmienia Profilu. Uwagi nie wpływają na gotowy plan: podgląd mówi o tym w ostrzeżeniach i odsyła do opcji „Ułóż z AI”. Ten sam kwestionariusz służy obu metodom.
- **Układ** (`choose_archetype`): wsparcie sportu albo inny sport co najmniej 3 razy przy 2–3 dniach → „Siła pod inny sport 2×/3×”; cel siła albo priorytet trzy boje → FBW 2×, Siła SBD 3×, Siła SBD 4× (cel siła) albo Powerbuilding 4×, PPL + Góra / Dół 5×, PPL 6×; 4 dni, zaawansowany i budowa mięśni → Push / Pull 4×; pozostałe → FBW 2×, FBW 3×, Góra / Dół 4×, PPL + Góra / Dół 5×, PPL 6×.
- **Objętość:** mnożnik serii ze stażu (0,8 / 1,0 / 1,2), celu (siła 0,9, forma ogólna 0,85, redukcja 0,8, wsparcie sportu 0,75) i innego sportu (1–2 razy ×0,9, co najmniej 3 razy ×0,8); ćwiczenie ma 2–5 serii. Priorytet dokłada partiom priorytetu 3 serie tygodniowo. Zakres powtórzeń zależy od celu i roli ćwiczenia (główne, drugie, akcesoria), RPE od stażu; ćwiczenia brzucha mają czas albo dystans zamiast powtórzeń i nie mają RPE.
- **Czas sesji** (`day_minutes`): rozgrzewka 5 min przy sesjach do 45 min, inaczej 8, plus minuty na serię (główne 3, przy celu siła 3,5; drugie 2,5; akcesoria 2) i 1 min na zmianę ćwiczenia. Za długi dzień kod skraca po kolei: serie akcesoriów spoza priorytetu, akcesoria spoza priorytetu, serie akcesoriów priorytetowych, akcesoria priorytetowe, serie i ćwiczenia drugie, na końcu serie głównych; każdy dzień zachowuje co najmniej dwa ćwiczenia wielostawowe. Czas dnia w pliku planu (`minutes`: nagłówek sesji, cel płynów) to ten szacunek, w tygodniu rozładowania z jego mniejszą liczbą serii; najdłuższy dzień zwykłego tygodnia to „na trening” w podsumowaniu.
- **Sprzęt i ograniczenia:** każde ćwiczenie katalogu ma wymagany sprzęt i listę ograniczeń, przy których odpada. Miejsce w dniu ma listę zamienników; gdy żaden nie pasuje, kod bierze ćwiczenie z listy zapasowej i dopisuje ostrzeżenie, a podsumowanie wymienia, co zamieniono.
- **Dni tygodnia** (`_schedule`): kod wybiera dni z najmniejszą karą: trening w dzień innego sportu 5, ciężkie nogi dzień przed nim 3, trzy dni treningu z rzędu 2. Wybrane dni użytkownika są używane, gdy jest ich tyle, ile treningów. Dni to dni tygodnia także przy starcie w środku tygodnia: `day_offset` to przesunięcie od daty startu, dni idą po kolei od startu (pierwszy trening po starcie ma kod A i pierwszy dzień układu), a w 1. tygodniu nic nie wypada przed startem.
- **Plan:** pierwszy tydzień powtarza się przez cały blok, przy 8 tygodniach ostatni jest rozładowaniem, przy 12 szósty i dwunasty (serie ×0,6, niższe RPE). Plan ma `notes.rules` z sekcjami „Dlaczego taki plan”, „Podwójna progresja”, „Skala RPE” i „Zły dzień i przerwy”, a katalog `exercises` z partią i wskazówką techniki.
- **Podgląd:** nazwa do zmiany, układ, liczba treningów, tygodni i szacunek minut, „Co dopasowaliśmy”, „Zwróć uwagę”, serie tygodniowo na partię (paski jak w „Postęp”) i rozwijane dni pierwszego tygodnia. „Zmień odpowiedzi” wraca do kwestionariusza z zachowanymi odpowiedziami. „Zapisz i aktywuj plan” (wymaga sieci, zablokowany przy zapisach w kolejce) tworzy nowy aktywny plan, Trening wraca do sesji nowego planu, a zakładki zależne od planu się odświeżają (`resetAfterPlanChange`, które teraz najpierw usuwa z pamięci tygodnie, żeby nie pobrać tygodnia pod indeksem poprzedniego planu).

API (wymagają logowania i sieci, bez kolejki offline; bez zasięgu kreator od razu pokazuje błąd, nic nie czeka w tle i nic się nie ponawia: mutacje mają `ONLINE_MUTATION` z `web/src/lib/offline.ts`, czyli `networkMode: "always"` i `retry: false`, tak samo import pliku, zmiana i archiwizacja planu oraz data startu; ponawianie z kolejki offline dotyczy tylko zapisów z `mutationKey`). W trakcie wywołania „Wstecz” w kwestionariuszu jest wyłączone, a zmiana kroku chowa błąd poprzedniej próby razem z przyciskiem „Ułóż z gotowych zamiast AI”:

- `POST /api/training/builder/preset/preview` — odpowiedzi kwestionariusza → `plan` (plik planu ogólnego), `summary` (`name`, `split_label`, `weeks`, `sessions_per_week`, `est_minutes`, `weekly_sets[]`: `group`, `label`, `sets`; `adaptations[]`) i `warnings[]`. Niczego nie zapisuje.
- `POST /api/training/builder/ai/preview` — te same odpowiedzi plus opcjonalnie `feedback` (do 500 znaków) i `previous_plan` (plik z poprzedniego podglądu) → to samo co podgląd gotowego planu plus `rationale` i `ai_run_id`. Endpoint jest `async def` (7). Błędy: 429 przy wyczerpanym limicie modeli, 503 bez klucza albo przy błędzie sieci lub przeciążeniu, 502 przy odpowiedzi niezgodnej ze schematem albo szkicu, którego kod nie umie naprawić (zła liczba dni, dzień bez dozwolonego ćwiczenia). Komunikaty proponują gotowe plany. Niczego nie zapisuje poza wierszem licznika kosztów.
- `GET /api/training/builder/catalog` — katalog ćwiczeń do planu własnego: `exercises[]` (`key`, `name`, `muscle_group`, `muscle_label`, `pattern`, `equipment`, `increment_kg`, `is_compound`, `cue`) i `groups[]` (`id`, `label`: partie z 5.8 i „Inne” dla własnych ćwiczeń).
- `POST /api/training/builder/manual/preview` — plan własny (`name`, `weeks`, `start_date`, `goal`, `experience`, `days[]`: `title`, `weekday` 0–6, `exercises[]`: `exercise_key` albo `name` + `muscle_group`, `sets`, `reps`, `rpe?`, `increment_kg?`, `note?`) → to samo co podgląd gotowego planu. Błędne dane → 422 z komunikatem po polsku (`ManualPlanInvalid`). Niczego nie zapisuje.
- `POST /api/training/builder/manual/review` — `{ plan, goal, experience, notes? }` → `{ verdict: solid | needs_tweaks | risky, headline, strengths[] (do 3), suggestions[] (do 4), ai_run_id }`. Endpoint jest `async def` (7). Plan z przeglądarki jest kompilowany od nowa (`manual_spec_from_plan`), więc liczby w poleceniu policzył serwer; plan nie do odczytania → 422 bez wywołania modelu. Błędy modelu: 429, 503 i 502 jak przy planie z AI, z komunikatem, że plan można zapisać bez oceny.
- `POST /api/training/builder/commit` — `{ plan, source: "preset" | "ai" | "manual", activate = true, custom_name? }`: zawsze nowy plan (nigdy nie aktualizuje istniejącego, także importu o tej samej nazwie); zajęta nazwa dostaje „(2)”, „(3)”…; pusta `custom_name` = nazwa z planu. Błędny plik albo plan trójbojowy → 422. Odpowiedź: `plan_id`, `plan_name`, `weeks`, `sessions`.

**Plan z AI** (krok 3, od 15.12.2026). Model nie układa 12 tygodni, nie zwraca identyfikatorów z bazy i nie omija sprzętu ani ograniczeń. Podział pracy:

- **Kod przed modelem.** `compute_constraints` liczy z odpowiedzi to samo co dla gotowego planu (mnożnik serii, zakresy powtórzeń, RPE, budżet minut), a polecenie (`ai/plan_prompts.py`) zawiera tylko ćwiczenia z katalogu dozwolone przy wybranym sprzęcie i ograniczeniach (klucz, nazwa, partia, wzorzec ruchu). Uwagi użytkownika i prośba o poprawkę trafiają do polecenia jako oznaczone dane (`<<<DANE UŻYTKOWNIKA …>>>`, bez znaków `<<<` i `>>>` w środku), nie jako polecenia. Polecenie zabrania diagnoz medycznych i każe przy bólu odesłać do specjalisty.
- **Model** (zadanie `plan_build`, schemat `AiPlanBlueprint`) zwraca szkic jednego tygodnia: nazwę planu, etykietę układu, `rationale` (po polsku, do 900 znaków), dni z tytułem, dniem tygodnia i ćwiczeniami (klucz katalogu, rola: główne/drugie/akcesoria, serie, powtórzenia, krótka wskazówka) oraz notę o progresji i rozładowaniu.
- **Kod po modelu** (`compile_ai_blueprint` w `core/plan_builder.py`): klucz spoza katalogu odpada; ćwiczenie niedozwolone (sprzęt, ograniczenie) jest zamieniane na dozwolone o tym samym wzorcu ruchu, najchętniej z tej samej partii, a bez zamiennika odpada; powtórka w dniu odpada; każda zmiana trafia do „Zwróć uwagę”. Serie są przycinane do 2–5, powtórzenia spoza formatu (zakres 1–30) dostają wartość z `compute_constraints`. Partia ponad tygodniowe maksimum (z premią priorytetu) traci najpierw serie, potem akcesoria. Inna liczba dni niż treningów albo dzień bez dozwolonego ćwiczenia → błąd 502. Dalej jak gotowy plan: skracanie za długich dni (`_fit`), dni tygodnia (wybrane przez użytkownika wygrywają; dni modelu zostają, gdy nie kolidują z innym sportem i nie dają trzech dni z rzędu; inaczej kod wybiera dni z najmniejszą karą), `day_offset` od daty startu, realne minuty (także w rozładowaniu), tygodnie z rozładowaniem i `notes.rules` z uzasadnieniem modelu w „Dlaczego taki plan”, notą o progresji i rozładowaniu oraz stałymi zasadami (RPE, zły dzień). Wskazówka modelu jest wskazówką techniki na karcie ćwiczenia. Wynik przechodzi tę samą walidację co import.
- **Ekran.** W trybie AI krok 3 kwestionariusza ma fioletowe pole uwag z podpowiedzią „AI weźmie te uwagi pod uwagę (np. ulubione ćwiczenia, plan dnia, ograniczenia)”, ostatni krok fioletowy przycisk „Ułóż plan z AI”, w trakcie „AI układa plan…” i „To trwa zwykle kilkanaście sekund.” Przy błędzie obok komunikatu jest „Ułóż z gotowych zamiast AI” (te same odpowiedzi, gotowy plan). Podgląd planu z AI ma fioletową kartę „Dlaczego taki plan” i sekcję „Popraw z AI”: prośba (3–500 znaków) wysyła odpowiedzi, prośbę i bieżący plan, a model dostaje skrót poprzedniego tygodnia i poprawia go zamiast układać od nowa. Zapis jak przy gotowym planie, z `source: "ai"`; po każdym wywołaniu odświeża się zużycie AI w Profilu.

**Plan własny** (krok 4, od 17.12.2026). Układanie i liczby działają bez AI (pod przyszłą wersję darmową); ocena AI jest dodatkiem na życzenie.

- **Ekran** (`ManualBuilder`, stan komponentu): „Własny plan” i „Zamknij”, nazwa planu, długość bloku 4/6/8/12 tyg., data startu (domyślnie najbliższy poniedziałek) i zwijane „Cel i staż” (cel, staż, uwagi dla AI; cel ustawia też przerwy w szacunku czasu i opis bloku). Na start dwa dni (Dzień 1 w poniedziałek, Dzień 2 w czwartek), „+ Dodaj dzień” do sześciu (nowy dzień dostaje wolny dzień tygodnia najdalej od zajętych). Karta dnia: tytuł, dni tygodnia Pn–Nd (zajęte przez inne dni przekreślone i nieaktywne), usuwanie dnia (gdy jest więcej niż jeden), ćwiczenia z partią, w jednym rzędzie pola Serie, Powt. i RPE oraz przyciski ↑, ↓ i × (44 px), „+ Dodaj ćwiczenie” do dwunastu. Podgląd blokują: dzień bez ćwiczeń, ten sam dzień tygodnia w dwóch dniach, serie spoza 1–10, puste powtórzenia; resztę sprawdza serwer.
- **Wybór ćwiczeń** (`ExercisePicker`): szukanie po słowach w dowolnej kolejności, bez wielkości liter i polskich znaków („wioslowanie hantla”), pigułki partii przewijane w poziomie, stuknięcie dodaje ćwiczenie z 3 seriami, 8-10 powtórzeniami i RPE 8, a wybór zostaje otwarty („Dodane” przy ćwiczeniach z tego dnia). Na dole „Nie ma na liście? Dodaj własne ćwiczenie”: nazwa i partia (domyślnie „Inne”). Katalog jest w pamięci podręcznej na 24 h.
- **Kompilator** (`compile_manual_plan`): 1–6 dni z różnymi dniami tygodnia, 1–12 ćwiczeń na dzień, bez powtórki w dniu, serie 1–10, powtórzenia jako liczba albo zakres z opcjonalną jednostką (`5`, `8-10`, `30-45 s`, `20 m`), RPE od 1 do 10 (`8`, `7-8`), krok ciężaru z katalogu (własne ćwiczenie 2,5 kg). Własna nazwa równa nazwie z katalogu to ćwiczenie z katalogu. Własne ćwiczenie ma w pliku `key` i `cue` równe `null`; partia spoza listy to „Inne”. Kod niczego nie zmienia po cichu: błąd to komunikat z nazwą dnia i ćwiczenia. Dalej ten sam `_assemble` co gotowe plany: `day_offset` od daty startu, rozładowanie przy 8 i 12 tygodniach (bez RPE od użytkownika nie ma go też w rozładowaniu), `notes.rules` z sekcją „O planie”, podwójną progresją, skalą RPE i złym dniem. Czas: rozgrzewka 8 min, pierwszy ruch wielostawowy dnia liczony jak główny (3 min na serię), kolejne wielostawowe i własne ćwiczenia jak drugie (2,5 min), izolowane jak akcesoria (2 min), plus 1 min na zmianę ćwiczenia.
- **Analiza** (`analyze_manual_plan`, ostrzeżenia w „Zwróć uwagę”): partia ponad 20 serii tygodniowo; dzień dłuższy niż 90 min; duże partie bez serii (czworogłowe, dwugłowe uda, pośladki, plecy, klatka, barki); klatka i barki ponad dwa razy więcej niż plecy (od 6 serii); przód uda ponad dwa razy więcej niż tył albo odwrotnie (od 6 serii); ta sama duża grupa (nogi, plecy, klatka, barki, od 4 serii w dniu) dwa dni z rzędu, także w niedzielę i poniedziałek, bo tydzień się powtarza.
- **Ocena AI** (zadanie `plan_review`, schemat `AiPlanReview`, polecenie `plan_review_prompt`): model dostaje cel, staż, serie na partię, czas każdej sesji i ostrzeżenia policzone przez kod, a tydzień planu (z nazwami dni i ćwiczeń), własne ćwiczenia i uwagi w blokach danych użytkownika. Polecenie zabrania przeliczania liczb i diagnoz medycznych; model ocenia dobór ćwiczeń, kolejność w dniu, regenerację i zgodność z celem. Podgląd planu własnego ma fioletową kartę „Oceń plan z AI”: werdykt (zielony „Solidny plan”, żółty „Warto dopracować”, czerwony „Ryzykowny układ”), zdanie podsumowania, „Mocne strony” i „Do poprawy”. „Wróć do edycji” zachowuje cały plan i czyści ocenę, żeby ocenić poprawioną wersję. Zapis z `source: "manual"`; po ocenie odświeża się zużycie AI w Profilu („Ocena własnego planu (AI)”).

## 6. Moduł 3 — Regeneracja

### 6.1 Skąd dane

Aplikacja nie rozmawia z opaską ani z wagą. Aplikacje producentów zapisują do Apple Health, a stamtąd dane wynosi automatyzacja Skrótów.

- **Helio Strap → Zepp → Apple Health:** tętno, SpO2, sen; HRV od firmware 3.3.10.3. Według relacji użytkowników trafia tam uśredniona wartość HRV z nocy.
- **Wskaźniki autorskie Zepp (BioCharge, wynik snu) nie trafiają do Apple Health** — własny wskaźnik liczymy sami.
- **OKOK International → Apple Health:** aplikacja deklaruje synchronizację masy ciała po wyrażeniu zgody. Potwierdzona jest tylko masa; procent tkanki tłuszczowej może nie przechodzić **[DO WERYFIKACJI]**.

### 6.2 Most: Skróty → backend

Skrót składa się z powtarzanego wzorca: **Znajdź próbki zdrowia** (typ, ostatnie N dni) → pobierz daty i wartości → **Pobierz zawartość URL** (metoda POST, nagłówek z tokenem).

Typy do pobrania: sen, HRV, tętno spoczynkowe, masa ciała, kroki, a od 26.12.2026 także tętno w ciągu dnia, saturacja i energia aktywna (6.6). Jedno żądanie mieści 5000 próbek, a przy tętnie i saturacji 20 000.

**Najważniejsze ograniczenie:** dane zdrowotne są zaszyfrowane, gdy telefon jest zablokowany. Automatyzacja „codziennie o 8:00" zadziała tylko wtedy, gdy akurat masz telefon w ręku — w przeciwnym razie kończy się błędem. Dlatego wyzwalacz musi być związany z używaniem telefonu:

| Wyzwalacz | Ocena |
|---|---|
| **Zamknięcie aplikacji Zepp** | Najlepszy: telefon jest odblokowany, a Zepp właśnie zsynchronizował opaskę, więc dane z nocy są świeże |
| Przycisk „Synchronizuj" w PWA (otwiera skrót przez adres `shortcuts://run-shortcut?name=…`) | Zapas ręczny **[DO WERYFIKACJI z poziomu zainstalowanej PWA]** |
| Stała godzina | Odradzam — zawodzi przy zablokowanym telefonie |

Endpoint:

```
POST /api/health/ingest
Authorization: Bearer <token konta, tylko do zapisu>

{ "type": "hrv", "unit": "ms", "source": "Zepp",
  "starts": ["2026-12-28T03:10:00+01:00", ...],
  "values": [58, ...] }
```

**Kroki na dzień** (od 02.12.2026, `core/health_daily.py`): kroki zapisuje kilka urządzeń naraz, więc suma wszystkich próbek liczyłaby je podwójnie. Dzień ma wartość z jednego źródła, tego z największą sumą, a gotowa suma dnia ze Zdrowia (skrót z „Grupuj według: dzień”, `source = health_day`) ma pierwszeństwo, bo Zdrowie samo usuwa powtórzenia. Ekran Zdrowie pokazuje ostatnie 7 dni (`GET /api/health/steps`). Liczba ze spacją tysięcy („7 512”, także twardą) jest czytana w całości. Instrukcja budowy skrótu i automatyzacji po zamknięciu aplikacji wagi: `shortcuts/README.md`.

**Konto** wskazuje token z Profilu → „Konto i AI” → „Apple Zdrowie (Skróty)” (3.5). Każda osoba buduje własny skrót z własnym tokenem; wspólny `INGEST_TOKEN` z serwera zapisuje na konto #1.

Format jest celowo płaski (równoległe listy), bo tak Skróty zwracają dane; budowanie zagnieżdżonego JSON-a w Skrótach jest żmudne. Zapis jest idempotentny: ta sama próbka (typ, czas, źródło) wysłana dwa razy nie tworzy duplikatu, więc skrót zawsze wysyła ostatnie 7 dni i nieudana wysyłka (np. na uśpiony serwer, patrz 3.4) niczego nie gubi. Dokładny kształt ustali próba z etapu 0.

**Plan B:** aplikacja Health Auto Export — automatyczny eksport na dowolne REST API jest w niej funkcją płatną (subskrypcja albo zakup jednorazowy). **Plan C:** natywna powłoka z HealthKit. W domu jest Mac (partnerki, model do sprawdzenia), więc plan C może kosztować 0 zł: budowanie w Xcode na darmowym koncie Apple, z ponowną instalacją co 7 dni. HealthKit na darmowym koncie według części relacji działa **[DO WERYFIKACJI]**.

### 6.3 Wskaźnik regeneracji

Deterministyczny, w `core/readiness.py`: długość snu względem średniej z 14 dni; HRV z nocy względem średniej z 28 dni (w odchyleniach standardowych); tętno spoczynkowe względem średniej z 28 dni. Wynik: trzy stany i lista czynników. Przez pierwsze 2–4 tygodnie: „zbieram dane".

**Z próbek na noce** (od 06.12.2026, `core/recovery.py`, `GET /api/health/recovery?today=`):

- Noc to doba od 18:00 dnia poprzedniego do 18:00, przypisana do poranka. Noc z 1 na 2 grudnia i drzemka 2 grudnia po południu należą do 2 grudnia.
- Sen to suma odcinków snu (fazy „podstawowy”, „głęboki”, REM, „sen”, po polsku albo po angielsku, albo kody 1 i 3–5 z HealthKit). „W łóżku” i przebudzenia się nie liczą. Nakładające się odcinki liczą się raz. Przy kilku urządzeniach noc bierze to, które zapisało najdłuższy sen. Sam iPhone zapisuje tylko „w łóżku”, więc bez opaski snu nie ma.
- HRV (średnia z nocy) i tętno spoczynkowe (średnia z dnia kalendarzowego) biorą jedno źródło, to z największą liczbą próbek, bo urządzenia mierzą HRV różnie i mieszanie psułoby średnią.
- Stany: `collecting` (mniej niż 14 nocy z pomiarem), `no_data` (średnie są, brak pomiaru z ostatniej nocy), `green`, `yellow` (jeden sygnał), `red` (dwa i więcej). Zdanie przy stanie i wartości „ta noc / zwykle” składa serwer.
- Ekran: karta „Regeneracja” w Zdrowiu (6.7).

### 6.4 Trend wagi i bilans energii

- Trend: średnia krocząca z 7 dni.
- Adaptacyjne zapotrzebowanie z okna 14–21 dni (w planie do 28): `średnie spożycie − (zmiana trendu wagi × 7700 kcal/kg ÷ liczba dni)`. Spożycie liczone jest z wartości zamrożonych we wpisach (rozdział 8), więc późniejsza edycja produktu nie zmienia wyniku wstecz. Dzień z jedzeniem poniżej połowy mediany okna nie liczy się jako pełny (zapisany do połowy, np. dziś po śniadaniu albo zapomniana kolacja), a pełnych dni musi być co najmniej 80% okna.
- **W planie kalorii** (od 02.12.2026, `energy.blend_tdee`, gdy w profilu włączone „z pomiarów”): zapotrzebowanie ze wzoru łączy się z tym z danych stopniowo, `udział danych = dni okna ÷ 28`: po 14 dniach pół na pół, po 28 same dane. Szum dziennej wagi (woda, jelita) potrafi przesunąć wynik z dwóch tygodni o kilkaset kcal, więc dane nie wchodzą od razu w całości. Jedzenie z dzisiejszego dnia nie wchodzi do średniej. Wynik różny od wzoru o ponad 30% plan pomija i mówi dlaczego (zwykle niepełny dziennik). Cel, deficyt, tempo i granica przemiany spoczynkowej liczą się dalej od zapotrzebowania, którego używa plan; tabela „Na co idą kalorie” zostaje wzorem. Profil pokazuje, ile dni z wagą i z dziennikiem już jest.
- „Spalone kalorie" z opaski przy treningu siłowym są mało dokładne — pokazujemy je informacyjnie, nie korygujemy nimi limitu (6.6).

### 6.5 Zakładka „Dziś” (od 07.12.2026, nowy układ od 26.12.2026)

Pierwsza sekcja i ta, na której aplikacja się otwiera (stan, nie adres, zasada 11). Spełnia kryterium etapu 3: rano widać stan regeneracji, a obok resztę startu dnia. Tytuł i data są w nagłówku aplikacji. Komponenty w `web/src/features/today/`, style w `web/src/styles/today.css` (klasy `today-`).

Każdy kafelek i każda karta otwiera swoją sekcję stuknięciem w dowolne miejsce. Od góry:

- **Regeneracja** (lewy kafelek, otwiera Zdrowie → „Opaska i regeneracja”): stan z 6.3 w kolorze stanu z poświatą, pod nim sen, HRV i tętno z tej nocy. Pomiar odbiegający od normy jest żółty i ma „!”. Przy zbieraniu danych liczba nocy, bez koloru; bez opaski jedno zdanie. Zalecenie na dziś i „zwykle …” są w Zdrowiu.
- **Masa ciała** (prawy kafelek, otwiera Zdrowie → „Waga i start”): trend z 7 dni, tempo na tydzień i mały wykres trendu z ostatnich 14 dni.
- **Dzisiejsza waga** (od 25.12.2026, na całą szerokość): pole z „Zapisz” i ostatnie ważenie, a gdy jest już dzisiejszy pomiar, sama wartość z „Zmień” i źródłem, jeśli nie jest wpisana ręcznie. To ten sam zapis co w Zdrowiu (7.4), przez kolejkę offline, widoczny także na nowym koncie. Od 8 tygodni przed startem pod wpisem stoi zdanie o wadze na start (te same stany co w Coachu).
- **Trening** (główna karta, otwiera Trening): sesja, którą podpowiada serwer (ta sama co po otwarciu Treningu): „Dzisiejszy trening” z czasem albo stanem, „Trening do zrobienia” przy zaległej, „Dziś wolne” z najbliższym treningiem. Pierwsze odliczanie jest pigułką w nagłówku, pozostałe na dole karty. Do czterech bojów sesji: kropka w kolorze talerza boju, serie, RPE, ciężar i mini-talerze jednej strony z planu (`plates` z serwera), niżej liczba pozostałych ćwiczeń. Konto bez planu widzi „Ułóż pierwszy plan”.
- **Jedzenie** (otwiera Dietę na dzisiejszym dniu): zjedzone kcal z celem, ile zostało kalorii i białka, pasek kalorii i trzy kolumny Białko, Węgle, Tłuszcz w kolorach talerzy.
- **Coach AI** (fioletowa poświata, otwiera Coacha): nagłówek komentarza tygodnia, który kończy się wczoraj (tego samego, na którym otwiera się Coach). Bez komentarza pierwszy fakt „do sprawdzenia”, bez takich faktów ich liczba, bez danych zachęta do zapisywania (`coachLine` w `lib/coach.ts`). To sam odczyt (`GET /api/coach/week/{data}`), „Dziś” nigdy nie wywołuje modelu.

Kroków nie ma tu od 26.12.2026: kafelek jest w Zdrowiu (6.7).

Ekran nie ma własnego endpointu: używa tych samych zapytań co pozostałe sekcje (`lib/today.ts` składa z nich zdania i liczby do wyświetlenia). Działa więc z pamięci telefonu bez sieci, a jedzenie dodane offline od razu się w nim liczy.

Dzień ekranu pilnuje `lib/useToday.ts` (od 25.12.2026): po powrocie do aplikacji i co minutę sprawdza datę, więc aplikacja otwarta wczoraj rano pokazuje już nowy dzień i puste pole wagi.

### 6.6 Tętno, saturacja i energia aktywna (od 26.12.2026)

Liczy `core/vitals.py`, próbki czyta `services/health_vitals.py`. Dane wysyła ten sam skrót co resztę (6.2, `shortcuts/README.md`).

- **Tętno:** opaska mierzy bez przerwy, więc serwer zapisuje średnie z 10 minut (najwyżej 144 wiersze na dzień), a nie surowe próbki. Skrót wysyła ostatnie dni od środka przedziału, dlatego pierwszy, ucięty przedział jest pomijany i nie nadpisuje pełnej średniej z poprzedniej wysyłki. Wartości spoza 25–240 na minutę odpadają; gdy odpadną wszystkie, serwer odpowiada `422` ze zdaniem, że to nie jest tętno (kafelek w skrócie wskazuje inną akcję).
- **Saturacja:** zapis tak samo, zakres 50–100%. Ułamek (0,97) jest zamieniany na procenty. Najniższa wartość dnia to najniższa średnia z 10 minut, więc jeden błędny odczyt jej nie wyznacza.
- **Energia aktywna:** suma dnia jak przy krokach (gotowa suma ze Zdrowia, `source = health_day`, ma pierwszeństwo), kJ są przeliczane na kcal. Dzień z zerem to brak pomiaru. To szacunek z dużym błędem: nie wchodzi do zapotrzebowania ani celu kalorii (6.4), a karta i fakt Coacha mówią to wprost.
- Dzień ma dane z jednego źródła, tego z największą liczbą próbek (jak HRV w 6.3), według zegara użytkownika.
- **API:** `GET /api/health/heart-rate/{data}` (punkty co 10 minut, średnie godzin, średnia, najniższe i najwyższe z godziną) i `GET /api/health/vitals?today=` (ostatnie 7 dni).
- **Ekran:** kafelki i panele w Zdrowiu (6.7).
- Aplikacja nie ocenia tych liczb: nie ma dla nich norm i nie jest wyrobem medycznym.

### 6.7 Ekran Zdrowie (od 26.12.2026)

Komponenty w `web/src/features/health/`, style w `web/src/styles/health.css` (klasy `hlth-`), wybór dnia i panelu oraz kształt mini-wykresów w `lib/bento.ts`. Wszystkie liczby przychodzą z istniejących endpointów, a dzień ekranu pilnuje `lib/useToday.ts` (6.5). Na górze jest przełącznik dwóch widoków. Widok jest częścią stanu nawigacji (`lib/nav.ts`), nie adresem (zasada 11): Masa ciała na „Dziś” otwiera „Waga i start”, a Regeneracja, menu i pozostałe wejścia „Opaska i regeneracja”.

**„Opaska i regeneracja”** (domyślny):

- **Pasek synchronizacji:** kropka, kiedy skrót ostatnio coś przysłał, i „↻ Skrót”. Kropka jest zielona, gdy dane są z dziś albo wczoraj, żółta, gdy starsze, a szara bez danych. Tabela „Dane z Apple Health” (typ, liczba próbek, ostatnia wartość) i „Odśwież” są po rozwinięciu.
- **Regeneracja** (6.3): stan, zdanie z serwera i poświata w kolorze stanu; „Zbieram dane” i „Brak pomiarów” są bez koloru. Plakietka obok to „2/3 w normie” (tylko pomiary, które mają już średnią do porównania) albo „5 / 14 nocy” przy zbieraniu. Pod spodem Sen, HRV i Tętno z tej nocy ze „zwykle …”; pomiar poza normą jest żółty i podpisany „odbiega od normy”. „Ostatnie noce” (7) są zwinięte. Przed pierwszymi danymi z opaski karta ma jedno zdanie.
- **Kafelki 2×2:** Tętno (średnia, najwyższe, linia doby), Kroki (dzień, średnia z 28 dni, słupki tygodnia), Saturacja (średnia, najniższa i pasek od najniższej do średniej na podziałce 80–100%), Aktywne (kcal i słupki tygodnia). Każdy pokazuje ostatni dzień z pomiarem i mówi, który to dzień. Brak danych to „–”, nigdy zero.
- **Jeden panel** pod kafelkami, w kolorze wybranego. Na początku otwarty jest pierwszy kafelek z danymi; ponowne stuknięcie go zwija.
  - Tętno: strzałki ‹ ›, średnio, najniżej i najwyżej z godziną, wykres doby (stuknięcie pokazuje godzinę i wartość zmierzonego punktu) i zwinięte „Godzina po godzinie”. Zepp pomija czasem 40–90 minut przy zapisie do Apple Zdrowie, więc przerwę od 30 minut do 3 godzin łączy przerywana kreska z objaśnieniem, a wypełnienie jest ciągłe. Dopiero dłuższa przerwa (opaska zdjęta) dzieli wykres. Mini-wykres na kafelku łączy krótkie luki zwykłą linią. Średnie liczą się tylko ze zmierzonych punktów.
  - Kroki: średnia, która liczy się do planu kalorii (4.10), i 7 dni.
  - Saturacja: średnia i najniższa z 7 dni.
  - Aktywne: 7 dni i zdanie, że to szacunek, który nie zmienia celu kalorii.
- Bez żadnych danych zamiast panelu jest zdanie o skrócie „BarbellOS Sync”.

**„Waga i start”** (7.4): „Masa ciała” z niebieską poświatą, dużym trendem z 7 dni i tempem, wykresem, formularzem i zwiniętymi pomiarami, a gdy plan ma zawody, także „Waga na start” i „Tydzień startowy”.

## 7. Warstwa AI

Klucze i wywołania są na serwerze. Jeden interfejs `AiProvider`, dwie implementacje, router po typie zadania; przy błędzie limitu (429) przejście na dostawcę zapasowego.

**Wywołania bez blokowania** (od 13.12.2026): endpointy FastAPI są zwykle synchroniczne i serwer wykonuje je w puli wątków (ok. 40). To dobre dla krótkiej pracy z bazą, ale model odpowiada sekundami, a z ponowieniem dłużej, więc kilkadziesiąt równoległych wywołań zajmowało całą pulę i np. dziennik czekał. Dlatego dostawcy (`httpx.AsyncClient`) i router (`asyncio.sleep` przed ponowieniem) są asynchroniczne, a endpointy z modelem to `async def`: etykieta, szkic posiłku ze zdjęcia i z opisu, etykieta suplementu, komentarz Coacha, produkty podstawowe z tabel, kandydaci USDA, uzupełnianie witamin (także w tle), plan treningowy z AI i ocena własnego planu. Praca z bazą w tych endpointach idzie przez pulę wątków (`run_in_threadpool`), bo sesja SQLAlchemy jest synchroniczna; synchroniczny klient USDA też. Przed czekaniem na model transakcja się kończy (`services/ai_calls.py`, `release`), żeby nie trzymać połączenia z puli bazy. Wywołanie z zapisem w liczniku kosztów jest w jednym miejscu (`run_logged`). Pozostałe endpointy zostały synchroniczne: przepisanie ich na `async def` z synchroniczną bazą blokowałoby serwer zamiast go odciążać. Test `test_waiting_for_the_model_does_not_hold_a_worker_thread` sprawdza, że przy jednym wątku w puli dziennik odpowiada, gdy model jeszcze myśli.

| Zadanie | Poziom | Domyślnie | Zapasowo |
|---|---|---|---|
| Skan kodu, wyszukiwanie we własnej i dużej bazie | bez AI | — | — |
| Produkty podstawowe w wyszukiwarce: tłumaczenie zapytania i polskie nazwy rekordów USDA | tani | Gemini Flash-Lite (darmowy) | Gemini Flash, potem Claude Haiku 5.5 |
| Zdjęcie etykiety → produkt | tani | Gemini Flash-Lite (darmowy) | Gemini Flash, potem Claude Haiku 5.5 |
| Opis tekstowy → składniki | tani | Gemini Flash-Lite (darmowy) | Gemini Flash, potem Claude Haiku 5.5 |
| Zdjęcie posiłku → szkic | średni | Gemini Flash (darmowy) | Gemini Flash-Lite, potem Claude Sonnet 5.5 |
| Podsumowanie dnia | średni | Claude Sonnet 5.5 | Gemini Flash-Lite, potem Flash |
| Przegląd tygodnia | mocny | Claude Opus 5.5 | Gemini Flash-Lite, potem Flash |
| Plan treningowy z AI (szkic tygodnia, kod sprawdza i rozwija) | średni | Claude Sonnet 5.5 | Gemini Flash-Lite, potem Flash |
| Ocena własnego planu (komentarz do faktów policzonych przez kod) | średni | Claude Sonnet 5.5 | Gemini Flash-Lite, potem Flash |

**Drugi model Gemini jest zapasem** (od etapu 2): każdy model ma osobny limit i osobne obciążenie. Podczas testów `gemini-3.5-flash-lite` przez kilka minut odpowiadał HTTP 503 „high demand”, a Flash działał. Przeciążenie (HTTP 500–504) jest dodatkowo ponawiane raz po 3 sekundach, zanim router przejdzie do zapasu.

**Na start działa tylko kolumna Gemini:** wszystkie zadania, także podsumowania, idą na darmowy klucz z AI Studio. Router ma obsługę Claude'a od początku, ale jest ona wyłączona, dopóki w konfiguracji nie pojawi się klucz. Skutek uboczny: przy wyczerpaniu darmowego limitu funkcje AI czekają do następnego dnia, a reszta aplikacji działa normalnie.

**Gemini: stan na 16.11.2026** (dokumentacja na aistudio.google.com/docs). Wywołania idą przez Interactions API: `POST /v1beta/interactions`, klucz w nagłówku `x-goog-api-key`, schemat JSON w `response_format`, zdjęcie jako część `input` zakodowana w base64. Starsze `generateContent` nadal działa, ale nowe projekty mają używać Interactions. Wysyłamy `store: false`, żeby zdjęcia i rozmowy nie były przechowywane po stronie Google. Domyślne modele: `gemini-3.5-flash-lite` (tani) i `gemini-3.8-flash` (średni); oba są na darmowym poziomie, podobnie jak `gemini-4-hydrogen`. Zmienia się je w `.env` (`GEMINI_MODEL_CHEAP`, `GEMINI_MODEL_MID`). Schemat Pydantic jest przed wysłaniem upraszczany do podzbioru JSON Schema z dokumentacji (`backend/app/ai/json_schema.py`). Wywołania Claude'a nie są jeszcze zaimplementowane (brak klucza do sprawdzenia, przeniesione z etapu 2 na moment, gdy klucz się pojawi): dostawca zgłasza się jako niedostępny, także gdy klucz jest ustawiony.

Stan na listopad 2026 **[DO WERYFIKACJI w panelach]**: darmowy poziom Gemini obejmuje modele Flash i Flash-Lite, flagowe Gemini 4 Argon i Carbon są płatne, a rzeczywiste limity widać tylko w AI Studio. Claude (USD za milion tokenów, wejście / wyjście): Haiku 5.5 — 0,10 / 0,50; Sonnet 5.5 — 2 / 10; Opus 5.5 — 4 / 20.

**Koszt** (założenia: zdjęcie ≈ 2000 tokenów wejścia i 600 wyjścia; dzień ≈ 6000 / 1000; tydzień ≈ 30 000 / 3000): 4 zdjęcia dziennie na Sonnet ≈ 1,20 USD/mies., podsumowania dnia ≈ 0,66, przeglądy tygodnia na Opus ≈ 0,78. Razem ok. **2,60 USD miesięcznie** przy samych płatnych modelach.

**Kontrakty.** Każde wywołanie zwraca JSON zgodny ze schematem Pydantic; odpowiedź niezgodna = jedno ponowienie, potem widoczny błąd. Model **nie zwraca identyfikatorów z naszej bazy**, bo ich nie zna i by je zmyślał. Zwraca opis składnika:

```json
{ "items": [ { "name_pl": "ryż biały gotowany", "name_en": "white rice, cooked",
               "category": "grains", "grams": 200, "grams_low": 150, "grams_high": 260,
               "per_100g_estimate": { "kcal": 130, "protein_g": 2.7, "fat_g": 0.3, "sat_fat_g": 0.1,
                                      "carbs_g": 28, "sugars_g": 0.1, "fiber_g": 0.4, "salt_g": 0.0 },
               "confidence": "medium" } ],
  "notes": "Nie widać, czy użyto tłuszczu do smażenia." }
```

`category` to zamknięta lista kilkunastu wartości wymuszona schematem. Dopasowanie do bazy robi backend:

1. Dopasowanie przybliżone po nazwie polskiej i angielskiej do nazwy i marki produktu (`backend/app/core/meal_draft.py`). Słowa pasują po wspólnym początku (min. 3, maks. 4 litery), więc polska odmiana nie przeszkadza („ryżu białego" → „Ryż biały"). Ocena łączy oba kierunki: ile słów składnika jest w produkcie i ile słów nazwy produktu opisuje składnik, więc „banan" nie trafia automatycznie w „Baton bananowy". Liczone w Pythonie jak wyszukiwarka (4.8); `pg_trgm` przyda się przy `generic_foods` w etapie 6.
2. Ocena od 0,7 → składnik dostaje `food_id`, a wartości (i mikroskładniki) liczone są z produktu.
3. Ocena od 0,3 → produkt trafia na listę „Produkt" na ekranie szkicu (do 5 pozycji). Wybór z zamkniętej listy przez tani model **[ZAŁOŻENIE: na razie nie]**: wybierasz sam.
4. Brak dopasowania → wpis bez `food_id`, z ośmioma wartościami z `per_100g_estimate` i mikroskładnikami z `micros_per_100g` (od 18.11.2026), wszystko jako `estimated`. W dzienniku ma dopisek „≈ szacunek AI". Szacunek obejmuje wszystkie osiem wartości z etykiety (od 18.11.2026; wcześniej tylko kcal, B, T, W): sól razem z solą typowo dodawaną przy przyrządzaniu. Wartość, której model nie zna, jest pusta, a nie zerem; nasycone większe od tłuszczu albo cukry większe od węglowodanów są odrzucane.

Model **nie sumuje** kalorii posiłku i nie przelicza wartości na porcję (polecenia w `backend/app/ai/meal_prompts.py`). `per_100g_estimate` to wiedza o typowym składzie, nie rachunek. Gramatury i wartości sprawdza kod: ilość ponad 2000 g jest przycinana, zakres gramatury porządkowany, a wartość na 100 g spoza zakresu (np. 2500 kcal) odrzucana.

### 7.1 Posiłek ze zdjęcia i z opisu (etap 2)

Ekran dodawania ma kafelki „Zdjęcie posiłku (AI)” i „Opisz posiłek (AI)”; posiłek dnia jest ten, przy którym stuknięto „+ Dodaj”.

- `POST /api/ai/meal/photo` (zdjęcie w treści żądania, zmniejszone na telefonie jak etykieta; opcjonalnie `?description=`) i `POST /api/ai/meal/text` (`{"text": …}`) zwracają szkic: składniki z gramaturą i zakresem, pewnością, dopasowanym produktem, listą innych produktów do wyboru, szacunkiem na 100 g i wartościami porcji. Szkic niczego nie zapisuje.
- Na ekranie szkicu zmieniasz gramaturę, produkt (z listy albo „Szacunek AI"), odznaczasz składniki i wybierasz posiłek dnia. Podgląd kalorii przelicza telefon, tak jak w dzienniku.
- **Brakujący składnik** (od 30.11.2026): „+ Dodaj składnik” na ekranie szkicu otwiera ulubione, ostatnie i wyszukiwarkę; produkt dochodzi do szkicu jako zwykła pozycja (`source = search`, bez `ai_run_id`). Gdy go nie ma, „Oszacuj (AI)” wywołuje `POST /api/ai/meal/text` z samą nazwą i dokłada wynik z numerem tego wywołania. Poprawki w szkicu zostają.
- **Jedno danie albo osobne produkty:** przy co najmniej dwóch składnikach wybierasz, jak zapisać (domyślnie jedno danie), nadajesz nazwę i możesz zapamiętać danie na następny raz.
- „Dodaj do dnia" zapisuje zwykłe wpisy przez kolejkę offline (`PUT /api/diary/entries/{id}`): z `food_id`, gdy wybrano produkt, albo z `estimate` (nazwa i wartości na 100 g), gdy szacunek. Wpis pamięta `ai_run_id`. Samo rozpoznanie wymaga sieci.
- **Szacunek staje się produktem** (od 22.11.2026, `repo.food_from_estimate`): serwer zakłada produkt `kind = generic`, `origin = ai`, `macro_source = estimated` z wartościami i mikroskładnikami szacunku i łączy z nim wpis. Dzięki temu oszacowany raz „pączek z polewą” jest w wyszukiwarce, w „Ostatnich”, da się go zapisać w posiłku, a kolejny opis AI dopasuje się do niego. Ta sama nazwa (bez wielkości liter i polskich znaków) to ten sam produkt: nowy szacunek odświeża jego wartości, dopóki są szacunkiem; poprawionych przez użytkownika nie rusza. Zamrożone wartości wpisu pochodzą ze szacunku, jak wcześniej. Telefon nie zna jeszcze numeru produktu, więc późniejsza zmiana ilości z `food_id` NULL dotyczy wpisu, który już ma produkt. Migracja `0011` zrobiła to samo dla wpisów sprzed zmiany (wartości na 100 g odtworzone z najnowszego wpisu o danej nazwie, `core/diary.py`, `per_100_of_entry`).
- Wpis z szacunkiem można potem zmieniać w dzienniku jak każdy inny: zamrożone wartości są skalowane.
- Suma dnia liczy brak danych jak zero (4.5), więc dziennik oznacza to wprost: wartość, której nie ma żaden wpis, to „brak danych", a wartość, której nie mają niektóre wpisy, ma gwiazdkę i przypis „suma jest zaniżona".

### 7.2 Licznik kosztów i limity

Każde wywołanie trafia do `ai_run` z tokenami i kosztem według cennika (`backend/app/core/ai_cost.py`, cennik sprawdzony 17.11.2026). `GET /api/ai/usage?month=RRRR-MM` zwraca liczbę wywołań i koszt według zadań; zakładka „Profil" pokazuje bieżący miesiąc. Na darmowym kluczu Gemini płacisz 0, a licznik pokazuje koszt na płatnym poziomie. Przykład z testu: opis owsianki to ok. 450 tokenów wejścia i 760 wyjścia, czyli 0,002 USD.

**Limity według planu konta** (od 24.12.2026, `core/ai_limits.py`). Miesiąc jest kalendarzowy, w strefie użytkownika. Liczą się tylko udane wywołania (`status = "ok"`): awaria modelu, odpowiedź niezgodna ze schematem, komentarz Coacha odrzucony za liczby spoza faktów i szkic planu odrzucony przez kod niczego nie zabierają. Zdjęcie, na którym model nie znalazł jedzenia, liczy się, bo model odpowiedział.

| Grupa | Zadania | Free | Pro |
|---|---|---|---|
| Posiłki i etykiety (`diet`) | `meal_photo`, `text_to_items`, `label_to_food`, `supplement_label` | 10 | 300 |
| Coach (`coach`) | `day_summary`, `week_review` | 2 | 100 |
| Plan treningowy AI (`plan`) | `plan_build`, `plan_review` | tylko Pro | 30 |
| Tłumaczenia nazw (`helper`) | `food_query`, `generic_names` | 60 | 500 |

- **Jedna bramka:** `ai_slot` w `services/ai_calls.py` sprawdza plan i licznik, zanim cokolwiek pójdzie do dostawcy. Przechodzi przez nią `run_logged` i pętla prób Coacha. Odmowa nie wywołuje modelu i nie dopisuje wiersza w `ai_run`. Nieznany plan w bazie dostaje limity Free, a zadanie bez grupy jest błędem, który wyłapuje test.
- **Kilka żądań naraz:** udane wywołanie trafia do bazy dopiero po odpowiedzi modelu, więc bramka liczy też wywołania w toku (pamięć procesu; serwer to jedna instancja). Gdy ostatnie miejsce jest zajęte, drugie żądanie dostaje 429 „Poprzednie wywołanie AI jeszcze trwa…”. Po awarii miejsce wraca.
- **Odpowiedzi:** `AiLimitExceeded` zamienia na HTTP jedno miejsce (`app/main.py`): 403, gdy funkcji nie ma w planie („Kreator i ocena planu przez AI są dostępne w planie Pro.”), 429, gdy limit jest wykorzystany („Wykorzystałeś miesięczny limit w grupie Posiłki i etykiety (10/10) w planie Free. Nowy limit od 1. dnia kolejnego miesiąca.”).
- **Tłumaczenia** mają własną grupę bez licznika na ekranie. Po jej wyczerpaniu dziennik i wyszukiwarka działają dalej: witaminy produktu uzupełnią się w kolejnym miesiącu (produkt nie jest oznaczany jako sprawdzony), a produkty podstawowe z USDA znikają z wyników. Angielskie opisy pokazane zamiast nazw z powodu limitu nie trafiają do wspólnej pamięci wyszukiwarki.
- **Ekran:** `GET /api/ai/usage` zwraca `tier` i `limits` (`diet`, `coach`, `plan`: `key`, `label`, `used`, `limit`, `remaining`). Profil → „Konto i AI” → „AI w tym miesiącu” pokazuje paski „X / limit”, a przy limicie 0 „tylko Pro”. W kreatorze planu konto Free widzi przy „Ułóż z AI” i „Oceń plan z AI” plakietkę Pro z wyjaśnieniem zamiast przycisku; gotowe plany i plan własny działają bez zmian.

Na ekranie szkicu widać, do czego składnik został dopasowany, i można to zmienić. Niedopasowane nazwy trafiają do listy, z której uzupełniamy `generic_foods` i aliasy.

**Prywatność i bezpieczniki.**

- Do API idą agregaty, nie surowe próbki. Danych zdrowotnych Coach nie wysyła, dopóki nie włączysz tego przełącznikiem w Profilu → „Aplikacja” (domyślnie wyłączone, 29.11.2026).
- Coach nie stawia diagnoz; przy utrzymujących się odchyleniach sugeruje konsultację.

### 7.3 Coach (etap 5, od 29.11.2026)

Zakładka „Coach” ma dwa zakresy: dzień i tydzień (7 dni do wybranej daty włącznie). Otwiera się na wczoraj, bo dzisiejszy dziennik zwykle jest niepełny.

- **Fakty liczy kod** (`core/coach.py`). Fakt to gotowe zdanie z liczbami, obszarem i oceną: dobrze, informacja, do sprawdzenia. Fakty są widoczne bez AI i bez klucza. `GET /api/coach/{day|week}/{data}` nie wywołuje modelu.
- **Dieta:** liczba zapisanych dni, kcal i białko względem celów, błonnik, najniższe pokrycie norm. Dni bez wpisów nie zaniżają średnich. Przy mniej niż 4 zapisanych dniach kod nie ostrzega o jedzeniu, a witamina z dużą luką w danych nie jest niedoborem.
- **Trening:** sesje z planu, RPE bojów względem zakresu z planu, najlepszy e1RM tygodnia względem 28 dni przed nim (zaokrąglony do 2,5 kg). Dniem treningu jest data zapisu sesji, jeśli jest w ciągu 6 dni od planu; późniejsza poprawka go nie przesuwa.
- **Zależności:** kcal w dni treningowe i wolne; kcal dnia poprzedzającego sesje z RPE ponad plan i pozostałe (28 dni, co najmniej 3 sesje w grupie). Opisujemy zbieżność, nie przyczynę.
- **Płyny i kofeina** (od 11.12.2026): liczy kod z tych samych danych co kafelki 4.13 i 4.14. Cel płynów każdego dnia liczy jedna funkcja dla kafelka i Coacha (`services/fluid_goal.py`).
  - Płyny w tygodniu: średnia z dni z wpisanym napojem (co najmniej 4; dzień bez napoju to brak danych, nie zero) wobec średniego celu i w ilu dniach było co najmniej 90% celu. Dni treningowe (data zapisu sesji, jak wyżej) i wolne osobno, gdy w obu grupach są co najmniej 2 dni, a w którejś średnio brakuje 300 ml lub więcej: „W dni treningowe (3) pijesz średnio 0,7 l poniżej celu…”. W dniu: płyny wobec celu. W tygodniu startowym celu nie ma (zasada 9), więc nie ma też faktów o płynach.
  - Kofeina: w tygodniu dni z kofeiną, średnia i najwięcej mg, ile razy po 15:00 i najpóźniejsza godzina, ile razy ponad 400 mg (EFSA, informacja). W dniu: suma i godzina ostatniej kofeiny; po 15:00 albo ponad 400 mg do sprawdzenia.
  - Kofeina a sen (fakt zdrowotny, obszar „zależność”): z 28 dni średni sen nocy po dniach z ostatnią kofeiną od 15:00 wobec nocy po pozostałych dniach, co najmniej 3 noce w każdej grupie. Noc po dniu D to sen poranka D+1 (6.3). Dzień bez kofeiny liczy się tylko, gdy ma wpisy w dzienniku; kofeina bez godziny (kawa dopisana innego dnia) nie trafia do żadnej grupy. Różnica od 20 minut na niekorzyść to ostrzeżenie. Granica 15:00 to [ZAŁOŻENIE]: ok. 8 h przed snem o 23; w badaniu Drake i wsp. (J Clin Sleep Med 2013) 400 mg kofeiny 6 h przed snem skracało sen o ponad godzinę.
  - Model nie podaje ilości płynów ani kofeiny i nie pisze o odwodnieniu (polecenie; słowo i tak odrzuca kontrola tekstu).
- **Masa ciała:** pomiary z 7.4, tempo względem celu z profilu, zapotrzebowanie z 6.4, od 8 tygodni przed startem stan wagi na start (7.4), a w tygodniu startowym poranna waga wobec planu na dany dzień. Te fakty są oznaczone jako zdrowotne. Treści szablonu tygodnia startowego model nie dostaje.
- **Zdrowie** (od 07.12.2026, obszar `health`): kroki z Apple Zdrowie (6.2) bez dzisiejszego dnia, który jeszcze trwa. Tydzień: średnia z dni z krokami (co najmniej 4) i porównanie z tygodniem wcześniej; zmiana o 20% i więcej jest oceniona (spadek do sprawdzenia, wzrost dobrze). Dzień: kroki wobec średniej z 28 dni przed nim. Regeneracja z 6.3: w dniu stan poranka z wartościami „ta noc (zwykle …)”, w tygodniu średni sen i ile poranków odbiegało od normy (od 3 ocenionych poranków). Od 26.12.2026 także dane z opaski (6.6), bez dzisiejszego dnia i bez oceny: w dniu średnie i najwyższe tętno z godziną, średnia saturacja i spalone kcal (zaokrąglone do 10, z dopiskiem o błędzie), w tygodniu średnie z co najmniej 4 dni. Polecenie zabrania modelowi radzić na podstawie spalonych kalorii, ile jeść, i oceniać tętno albo saturację medycznie. Wszystkie te fakty są zdrowotne: do modelu idą tylko za zgodą.
- **Komentarz modelu** powstaje po stuknięciu (`POST` na ten sam adres). Jest jeden na datę i zakres, a nowy zastępuje poprzedni. Notatka pamięta fakty, z których powstała, więc ekran mówi, gdy dane się zmieniły. Wymaga sieci i nie trafia do kolejki offline; zgoda (`PUT /api/coach/settings`) trafia.
- **Kontrola w kodzie** (`text_problems`): liczba zapisana cyframi, której nie ma w faktach, albo temat spoza zakresu (odwadnianie, sauna, środki moczopędne i przeczyszczające, diagnozy) odrzuca odpowiedź. Jest jedno ponowienie z podanym powodem, potem błąd. Kontrola nie rozumie liczb zapisanych słownie ani błędnie użytej liczby z faktów, dlatego fakty zawsze stoją obok komentarza.
- **Do modelu nie idą** nazwy produktów, siłownie, notatki ani surowe próbki. Idą nazwy sesji z planu (w widoku dnia).
- Flash-Lite jest przed Flashem: w próbie 29.11.2026 odpowiadał w 1,5–1,7 s, a Flash cztery razy z rzędu przekroczył 60 s. Liczba tokenów i koszt są w liczniku (7.2).

### 7.4 Waga na start (od 30.11.2026)

Zdrowie → „Waga i start” (6.7), logika w `core/meet_weight.py`, pomiary w `services/weights.py`.

- **Pomiar:** jeden na dzień. Poranny wpis ręczny (`PUT /api/weight/{data}`, działa bez sieci) ma pierwszeństwo przed Apple Zdrowie (średnia z dnia), a ono przed wagą wpisaną przy treningu. Usunięcie wpisu ręcznego przywraca pomiar z niższego źródła. Dzisiejszą wagę można wpisać i zmienić też na „Dziś” (6.5); inne dni i usuwanie są w Zdrowiu.
- **Trend i tempo:** średnia z 7 dni; tempo z ok. 14 dni (od 10 do 21) przy co najmniej 4 pomiarach. Pomiar starszy niż 7 dni nie jest trendem. Duża liczba na górze karty to trend, a pod nią „Ostatnie ważenie: dziś, 78,5 kg” (od 07.12.2026), żeby pojedynczy skok wody nie mylił się z trendem.
- **Stan** (`start_status`), z datą zawodów z ustawień planu i limitem z pliku planu: w limicie; wcześniej niż 8 tygodni przed startem (sama informacja); dieta wystarczy; potrzebne tempo ponad 1% masy ciała na tydzień; ostatnie 7 dni w granicach szablonu albo ponad próg. Próg ostatniego tygodnia ustawia użytkownik (0,5–5%, domyślnie 2%).
- **Prognoza** na dzień startu przy obecnym tempie jest pokazywana od 8 tygodni przed startem.
- **Szablon tygodnia startowego** (`/api/meet-week`): od 7 dni przed startem do dnia startu, na każdy dzień waga w planie i pola Jedzenie, Sód, Płyny, Po ważeniu. Pola są puste, dopóki użytkownik ich nie wypełni; aplikacja niczego nie proponuje i nie przelicza. Zamiast pliku jest wiersz w bazie, bo wypełnia się go na telefonie. Szablon rozkłada na daty serwer, więc zmiana daty zawodów przesuwa dni.
- **Odhaczanie** (`PUT /api/meet-week/checks/{data}/{pole}`) działa bez sieci. Wagę w planie porównujemy tylko z poranną (ręczną albo z Apple Zdrowie), nie z wagą z treningu.

**Robienie wagi przed startem.** Aplikacja ma tu pomagać, a nie odmawiać. Liczby nie pochodzą jednak z modelu (zasada 2), tylko z konfiguracji i kodu.

- **Wczesne ostrzeganie — główna funkcja.** Od 8 tygodni przed startem ekran „Waga na start" pokazuje trend masy ciała względem limitu 74,0 kg i tempo potrzebne, żeby dojść do niego samą dietą. Różnicę ma być widać w marcu, a nie w tygodniu zawodów.
- **Tydzień startowy to szablon, nie generacja.** Protokół (dieta lekkostrawna i niskobłonnikowa, sód, płyny, jedzenie po ważeniu) jest plikiem `meet_week` z wartościami na każdy dzień. Wartości wpisujesz Ty, najlepiej z trenerem lub dietetykiem sportowym; punktem wyjścia jest przegląd zaleceń dla trójboju z ważeniem 2 h przed startem (Renner, Helms, Kwan, Csapo, JISSN 2025). Aplikacja szablon wyświetla, odhacza i zestawia z poranną wagą.
- **Rola Coacha:** komentuje przebieg na podstawie danych („jesteś 0,4 kg nad planem na dziś, sen w normie"). Nie wymyśla dawek i nie zmienia szablonu.
- **Granica w kodzie, nie w prompcie.** Jeśli na 7 dni przed startem trend jest powyżej limitu o więcej niż próg (konfigurowalny; **[ZAŁOŻENIE]** 2% masy ciała, do potwierdzenia z trenerem), aplikacja mówi wprost, że to więcej, niż obejmuje szablon, i pokazuje opcje: start w wyższej kategorii albo decyzja z trenerem.
- **Poza zakresem aplikacji:** odwadnianie termiczne (sauna, gorące kąpiele), środki moczopędne i przeczyszczające. Przy ważeniu 2 h przed startem nie ma czasu na odrobienie strat, więc kosztują one wynik, nie tylko zdrowie.

## 8. Model danych (Postgres, szkic)

```sql
nutrient(id TEXT PK, name_pl, unit, grp, rda)          -- mikroskładniki: grp 'vitamin' | 'mineral',
                                                       -- 'other' = kofeina (bez normy, 4.14)

food(id PK, owner_id NULL → app_user,  -- NULL = wspólny katalog; konto = produkt prywatny
     kind,                        -- 'packaged' | 'generic' | 'recipe'
     barcode UNIQUE NULL, name, name_en NULL, brand, category, serving_g,
     origin,                      -- 'off' | 'fdc' | 'user' | 'ai_label' | 'ai'
     unit,                        -- 'g' | 'ml': wartości na 100 g albo na 100 ml (napoje)
     -- osiem wartości z etykiety UE jako kolumny; NULL = brak danych
     kcal, protein_g, fat_g, sat_fat_g, carbs_g, sugars_g, fiber_g, salt_g,
     macro_source,                -- skąd są aktualne wartości: 'label' | 'reference' | 'estimated' | 'user'
     source_updated_at NULL,      -- kiedy dane zmieniono w źródle (np. w OFF)
     verified_at NULL,            -- kiedy użytkownik potwierdził zgodność z etykietą
     generic_parent_id NULL, fetched_at, raw JSONB,   -- raw: oryginalna odpowiedź źródła
     client_id UUID UNIQUE NULL,  -- produkt bez kodu: identyfikator z telefonu (idempotentny zapis)
     fdc_id NULL, fdc_description NULL,  -- rekord USDA, z którego są mikroskładniki (4.2)
     fdc_checked_at NULL)         -- kiedy sprawdzany w USDA (automat nie powtarza)
user_food_favorite(user_id, food_id, created_at,       -- ulubione konta: wiersz = gwiazdka
                   PRIMARY KEY(user_id, food_id))
food_alias(food_id, alias)        -- synonimy do wyszukiwania; indeks GIN pg_trgm na name i alias
food_nutrient(food_id, nutrient_id, amount_per_100g,   -- mikroskładniki
              source,             -- 'label' | 'reference' | 'estimated'
              PRIMARY KEY(food_id, nutrient_id))

meal_entry(id UUID PK,            -- nadawany na telefonie (idempotentny zapis offline)
           user_id, date,         -- indeks (user_id, date)
           meal_slot,           -- 'breakfast' | 'second_breakfast' | 'lunch' | 'snack' | 'dinner'
                                  -- | 'drinks' (napoje, kafelek Płyny, 4.13)
           food_id NULL, food_name,
           amount, unit,          -- ilość w gramach albo mililitrach, jak w produkcie
           -- wartości dla tej porcji, zamrożone w chwili zapisu
           kcal, protein_g, fat_g, sat_fat_g, carbs_g, sugars_g, fiber_g, salt_g,
           micros JSONB,          -- { "magnesium": { "amount": 48, "source": "estimated" } }
           macro_source NULL,     -- źródło wartości: jak w produkcie albo 'estimated' (szacunek AI)
           source,                -- 'scan' | 'search' | 'photo' | 'text' | 'manual' | 'meal'
           ai_run_id NULL → ai_run,             -- ON DELETE SET NULL: wpis zostaje
           dish_id UUID NULL, dish_name NULL,   -- wpisy jednego dania (4.9)
           created_at)
daily_target(user_id, date_from, nutrient_id, min, max,   -- wersja celów od date_from;
             PRIMARY KEY(user_id, date_from, nutrient_id))  -- min i max puste = bez celu
user_profile(user_id PK, sex, birth_date, height_cm, weight_kg,             -- 4.10
             lifestyle, steps_per_day, strength_sessions_week, strength_minutes,
             cardio_minutes_week, goal, pace_kg_week, protein_g_per_kg NULL,
             use_measurements, updated_at)
supplement(id UUID PK, user_id, name, dose, serving_amount, taken_amount, amount_unit,
           extras JSONB, only_on NULL, created_at, archived_at NULL)        -- 4.12
supplement_nutrient(supplement_id, nutrient_id, amount, label_amount NULL)  -- skład dawki
supplement_intake(date, supplement_id, created_at)        -- wiersz = wzięty tego dnia
meal_template(id UUID PK, user_id, name, as_dish, favorite_at NULL,
              created_at, updated_at)                     -- zapisane danie albo zestaw (4.9)
meal_template_item(meal_id, position, food_id, amount,   -- skład: produkty i ilości, bez wartości
                   PRIMARY KEY(meal_id, position))

plan(id PK, user_id → app_user, name, data JSONB,  -- zawartość pliku planu (np. plan_amp_2027.json)
     mode,                                       -- 'powerlifting' | 'general' (5.8)
     source,                                     -- 'import' | 'preset' | 'ai' | 'manual'
     is_active, created_at, archived_at NULL)    -- jeden aktywny na konto; archiwum
                                                 -- znika z listy; tabele z plan_id należą
                                                 -- do konta przez plan
plan_settings(plan_id PK, tm JSONB, meet_date, adj JSONB, collars, plates_25)
training_settings(user_id PK, track_gym)         -- różne siłownie (5.4); użytkownika, nie planu
session_move(plan_id, session_key, date, updated_at,
             PRIMARY KEY(plan_id, session_key))  -- przełożony trening (5.4); kolejne przesuwa kod
session_log(plan_id, session_key, gym, bodyweight, note, updated_at,
            PRIMARY KEY(plan_id, session_key))   -- np. 't03-D2'
set_log(plan_id, session_key, ex_index, kg, reps, rpe, done, ok,
        PRIMARY KEY(plan_id, session_key, ex_index))
technique_result(id UUID PK, plan_id, session_key, ex_index, lift, analyzed_at, summary,
                 reps JSONB, thumbs JSONB, frames_total, frames_used, created_at)
                                                 -- analiza wideo przy ćwiczeniu (5.7): liczby
                                                 -- i miniatury JPEG, bez wideo

health_sample(user_id, type, starts_at, ends_at NULL, value, label NULL, unit, source, received_at,
              PRIMARY KEY(user_id, type, starts_at, source))   -- surowe z ingestu; kroki, sen, HRV
                                                      -- i tętno dnia liczy z nich kod (6.2, 6.3)

app_user(id PK, email UNIQUE, name NULL, password_hash, tier, is_admin,   -- konta (3.5); tier 'free' | 'pro';
         ingest_token_hash NULL UNIQUE, created_at, disabled_at NULL)  -- #1 = właściciel, admin;
                                   -- hash: SHA-256 tokenu Skrótów (3.5)
invite_code(code PK, tier, note NULL, created_by → app_user,    -- jednorazowe zaproszenie
            created_at, expires_at NULL, used_by NULL → app_user, used_at NULL)
                                   -- po usunięciu konta used_by jest puste, a kod dalej zużyty
ai_run(id PK, user_id, task, provider, model, input_tokens, output_tokens, cost_usd, status,
       created_at)                      -- indeks (user_id, created_at): licznik konta
coach_note(id PK, user_id, date, scope, text, body JSONB, facts JSONB, created_at, ai_run_id,
           UNIQUE(user_id, date, scope))  -- 'day' | 'week'; facts: zdania, które dostał model
coach_settings(user_id PK, share_health)           -- zgoda na masę ciała w komentarzach (7.3)

body_weight(user_id, date, kg, updated_at,
            PRIMARY KEY(user_id, date))            -- poranna waga wpisana ręcznie (7.4)
meet_week(user_id PK, threshold_percent, days JSONB, updated_at)   -- szablon tygodnia startowego
meet_week_check(user_id, date, field,
                PRIMARY KEY(user_id, date, field))                -- wiersz = odhaczone
caffeine_dose(id UUID PK, user_id, date, taken_at, mg, name, created_at,
              INDEX(user_id, date))                -- tabletki z kofeiną (4.14)
```

**Konto w tabelach (`user_id`).** Każdy `user_id` to klucz obcy do `app_user` z `ON DELETE CASCADE`. Mają go tabele treningu, zdrowia, Coacha i `ai_run` (migracja `0027`, etap 8, krok 2) oraz diety i profilu (`0028`, krok 3). Tabele zależne (składniki posiłku, skład i odhaczenia suplementu, dziennik treningu) należą do konta przez rekord nadrzędny. Migracja przypisuje istniejące wiersze do konta #1, a gdy konto jeszcze nie istnieje (kilka migracji etapu 8 naraz), zakłada je bez hasła i aplikacja uzupełnia je przy starcie z `OWNER_EMAIL` i `APP_PASSWORD_HASH`. Cofnięcie do `0027` albo `0026` zostawia tylko dane konta #1 (i produkty wspólne).

**Produkt wspólny czy prywatny (`food.owner_id`, od 24.12.2026).** Wspólne (`NULL`): produkty z OFF i USDA, każdy produkt z kodem kreskowym oraz woda i napoje z kofeiną zakładane przez serwer. Prywatne: własny produkt bez kodu i produkt z szacunku AI; ta sama nazwa szacunku na dwóch kontach to dwa produkty. Warunek widoczności jest w jednym miejscu (`food_visible` w `app/db/repo.py`). Liczba użyć, ostatnie, marki z dziennika i gwiazdki liczą się z danych zalogowanego konta.

**Historia spożycia jest zamrożona.** Wpis w `meal_entry` przechowuje wartości policzone w chwili zapisu. Poprawienie produktu albo zmiana przepisu działa od tej pory w przód i nie zmienia dziennika wstecz. Gdy produkt miał zwykły błąd w danych, dostępna jest jawna akcja „przelicz wpisy od daty" — świadoma decyzja, a nie efekt uboczny edycji. `food_id` może być pusty dla składników ze zdjęcia, których nie udało się dopasować, i po usunięciu produktu (`ON DELETE SET NULL`, migracja `0029`): wpis ma własną nazwę i wartości.

**Dlaczego makro w kolumnach.** Lista produktów w wyszukiwarce i suma dnia to wtedy proste zapytania bez złączeń. Osobna tabela zostaje dla mikroskładników, których lista jest długa i zmienna.

## 9. Struktura repozytorium

```
backend/
  app/
    api/          auth.py, health.py, diet.py, diary.py, targets.py, meals.py, supplements.py, training.py,
                  training_builder.py, profile.py, ai.py, coach.py, weight.py, technique.py, deps.py
    core/         training.py, season.py, nutrients.py, diary.py, label.py, targets.py, search.py, meals.py, profile.py,
                  meal_draft.py, ai_cost.py, ai_limits.py, micros.py, week.py, coach.py, meet_weight.py, text_pl.py,
                  energy.py, readiness.py, recovery.py, technique.py, progression.py,
                  exercise_catalog.py, plan_builder.py,
                  health_ingest.py, barcode.py                        ← czysta logika z testami
    ai/           provider.py, router.py, schemas.py, json_schema.py, prompts.py, meal_prompts.py,
                  coach_prompts.py, plan_prompts.py,
                  gemini.py, claude.py
    off/          client.py
    fdc/          client.py (USDA FoodData Central)
    services/     micros_fill.py (automatyczne uzupełnianie witamin: sieć + baza), weights.py (pomiary masy ciała), fluid_goal.py (cel płynów dla kafelka i Coacha),
                  ai_calls.py (wywołania modelu z licznikiem kosztów), generic_search.py (produkty podstawowe w wyszukiwarce),
                  health_recovery.py, health_steps.py, health_vitals.py (dane dnia z Apple Health)
    db/           models.py, repo.py, session.py, migrations/
    tools/        seed.py, hash_password.py
    config.py, security.py, main.py
  tests/          w tym fixtures/training_reference.json (wartości z oryginalnego planu)
web/
  src/
    features/     today/ diet/ diary/ training/ coach/ health/ profile/ (z diagnostyką), home/ (logowanie),
                  shell/ (nagłówek, menu boczne, kapsuła)
    lib/          api.ts, offline.ts, connectivity.ts, scanner.ts, ean.ts, diary.ts, label.ts,
                  number.ts, targets.ts, meals.ts, aiDraft.ts, appUpdate.ts, builder.ts, nav.ts, shell.ts, shortcut.ts
  public/         ikony
seed/             nutrients.json, plan_amp_2027.json (poza repo, patrz 3.5)
shortcuts/        budowa skrótu krok po kroku
scripts/          off_coverage.py (próba C)
docs/             ta dokumentacja, etap-0.md, decisions/
Dockerfile, docker-compose.yml, render.yaml, .env.example
AGENTS.md         zasady wspólne dla agentów
CLAUDE.md         import @AGENTS.md + rzeczy specyficzne dla Claude Code
```

`backend/app/core/` nie importuje FastAPI ani bazy — same funkcje na danych. To kod, który przeglądasz w pierwszej kolejności.

## 10. Etapy

| Etap | Zakres | Gotowe, gdy |
|---|---|---|
| **0. Próby ryzyka** | Repo, „hello world" wdrożony pod HTTPS, PWA na ekranie głównym. Próba A: skan kodu kreskowego na Twoim iPhonie. Próba B: skrót czyta masę ciała i kroki z Apple Health i wysyła na backend — raz na rozbudzony serwer i raz celowo na uśpiony, z pomiarem, po ilu sekundach skrót się poddaje. Próba C: 30 produktów z Twojej kuchni — ile jest w OFF. Próba D: zapis zrobiony w trybie samolotowym przetrwa zamknięcie aplikacji. Instrukcje: `docs/etap-0.md`. | Wszystkie cztery próby mają wynik. Jeśli A, B lub D zawiedzie, wracamy do decyzji o stacku, zanim powstanie reszta. |
| **1. Dieta** | Skan → OFF → baza, zdjęcie etykiety (jedyna funkcja AI w tym etapie, przeniesiona z etapu 2 po próbie C), wyszukiwarka, własne produkty, posiłki, cele, widok dnia. Kroki: `docs/etap-1.md` | Przez tydzień logujesz tu zamiast w Fitatu |
| **2. AI w diecie** | Zdjęcie posiłku, opis tekstowy, licznik kosztów (dostawca Claude, gdy pojawi się klucz). Kroki: `docs/etap-2.md` | Posiłek na mieście w mniej niż 30 sekund |
| **3. Regeneracja** | Pełny skrót, import, trend wagi, wskaźnik regeneracji, adaptacyjne TDEE. Kroki: `docs/etap-3.md`. **Przeniesiony na koniec** (decyzja z 18.11.2026: opaska będzie później); adaptacyjne zapotrzebowanie z trendu wagi może wejść wcześniej, z ręcznym wpisem wagi | Rano widzisz stan regeneracji (start, gdy opaska dotrze) |
| **4. Trening** | Przeniesienie planu i dziennika, migracja wpisów. Kroki: `docs/etap-4.md` | Trenujesz z nowej aplikacji, stary plik idzie do archiwum |
| **5. Coach** | Podsumowanie dnia i tygodnia. Kroki: `docs/etap-5.md` | Podsumowanie mówi coś, czego sam byś nie zauważył |
| **7. Trening dla każdego** | Wiele planów i tryb ogólny (krok 1B), kwestionariusz i gotowe plany (2), szkic planu z AI (3). Kroki: `docs/etap-7.md` | Plan ogólny prowadzi się w aplikacji tak samo wygodnie jak plan trójbojowy |
| **8. Wielu użytkowników** | Konta na zaproszenia (krok 1), izolacja Treningu, Zdrowia i Coacha (2), izolacja Diety i Profilu z hybrydową bazą produktów (3), limity AI Free/Pro i token Skrótów na konto (4). Kroki: `docs/etap-8.md` | Druga osoba używa aplikacji i nie widzi ani jednego wpisu właściciela |
| **6. Mikroskładniki** | Dopasowanie do tabel USDA, dziedziczenie, szacunek AI jako zapas, widok tygodnia (zrobione przed etapem 3). Kroki: `docs/etap-6.md` | Pokrycie witamin i minerałów z oznaczeniem pewności |

Kolejność od 18.11.2026: etapy 1, 2 i 6 (dieta, AI, witaminy) są zrobione; dalej wdrożenie, trening (4), Coach (5), a regeneracja (3) na końcu, gdy dotrze opaska.

## 11. Praca z Claude Code i Antigravity

- Claude Code pisze funkcje; Antigravity robi przegląd, uruchamia aplikację w przeglądarce i testuje. Agenci nie pracują równocześnie: jeden pisze, drugi czeka.
- Antigravity czyta `AGENTS.md`, Claude Code czyta `CLAUDE.md`. Treść zasad trzymamy w `AGENTS.md`, a `CLAUDE.md` ją importuje.
- Jedno zadanie = jeden commit na `main` z testami, bez gałęzi i pull requestów (decyzja właściciela z 17.11.2026). Agent dostaje konkretny rozdział tej dokumentacji jako specyfikację.
- `AGENTS.md` zawiera wymogi twarde, których agent nie może pominąć: trwała kolejka offline (3.6), reguły publicznego repo (3.5), zamrożona historia spożycia (8), liczby z kodu zamiast z modelu (2).
- Najpierw kontrakt (model Pydantic, tabela), potem kod. Typy dla frontendu generujemy ze schematu OpenAPI, który FastAPI wystawia sam.

## 12. Ryzyka

| Ryzyko | Skutek | Ograniczenie |
|---|---|---|
| Most przez Skróty okaże się zawodny | Dziury w danych zdrowotnych | Próba B w etapie 0; idempotentny import ostatnich dni; plany B i C |
| Kłopoty z kamerą w PWA | Skan działa nierówno | Próba A w etapie 0; zapas: zdjęcie kodu zamiast podglądu na żywo |
| Usypianie darmowego hostingu | Aplikacja otwiera się minutę; skrót zdrowotny przekracza limit czasu | Podtrzymanie co 14 min, idempotentny import 7 dni; dalej Cloud Run albo płatna instancja (3.4) |
| Model zwraca składnik spoza bazy | Brak mikroskładników, gorsza dokładność | Dopasowanie po stronie backendu, zapas w postaci szacunku modelu, lista braków do uzupełnienia (7) |
| Edycja produktu zmienia historię | Rozjechany bilans energii | Wartości zamrożone we wpisach (8) |
| Braki polskich produktów w OFF | Skan często nie znajduje | Próba C; zdjęcie etykiety → produkt |
| Zakres: trzy aplikacje naraz | Nic nie jest skończone | Etapy z kryterium „używam codziennie" |
| Tarcie przy logowaniu | Porzucenie po dwóch tygodniach | Ostatnie, ulubione i posiłki jednym dotknięciem ważniejsze niż AI |
| Brak zasięgu na siłowni | Seria znika, gdy iOS ubije aplikację w tle | Kolejka zapisów utrwalana w IndexedDB, test na telefonie (3.6) |
| Fałszywa precyzja | Decyzje na podstawie szumu | Źródło przy każdej wartości; trendy zamiast pojedynczych pomiarów |
| Wyciek danych zdrowotnych | Dane w publicznym internecie | Logowanie, osobny token dla Skrótów, HTTPS, kopie zapasowe |

## 13. Otwarte pytania

1. Czy `seed/plan_amp_2027.json` ma trafić do publicznego repo? Do czasu decyzji plik jest w `.gitignore`.
2. Które mikroskładniki są priorytetem (lista z 4.2 czy krótsza)?
3. Licencja repozytorium (publiczne repo bez licencji oznacza „wszelkie prawa zastrzeżone").

## 14. Źródła

- [Open Food Facts — dokumentacja API](https://openfoodfacts.github.io/documentation/docs/Product-Opener/api/tutorial-off-api/)
- [USDA FoodData Central](https://fdc.nal.usda.gov/index.html)
- [iOS PWA Compatibility (firt.dev)](https://firt.dev/notes/pwa-ios/)
- [Skanowanie kodów na iOS: brak Barcode Detection API](https://dev.to/ilhannegis/barcode-scanning-on-ios-the-missing-web-api-and-a-webassembly-solution-2in2)
- [WebKit — ponowne pytania o kamerę w PWA (bug 215884)](https://bugs.webkit.org/show_bug.cgi?id=215884)
- [web.dev — pamięć przeglądarki, limit 7 dni i wyjątek dla zainstalowanych PWA](https://web.dev/articles/storage-for-the-web)
- [TechCrunch — Apple wycofuje się z blokowania PWA w UE](https://techcrunch.com/?p=2673309)
- [Automators — dane Health niedostępne przy zablokowanym iPhonie](https://talk.automators.fm/t/get-workouts-from-health-not-working-when-iphone-locked/13100)
- [Przykład: Skróty → Znajdź próbki zdrowia → POST](https://jngiam.bearblog.dev/syncing-apple-health-data-to-claude-code/)
- [OKOK International — App Store](https://apps.apple.com/app/id1028294311)
- [Health Auto Export — eksport REST API](https://www.github.com/Lybron/health-auto-export)
- [Helio Strap — HRV w Apple Health](https://gadgetsandwearables.com/2025/10/28/helio-strap-hrv-sync-apple-health/)
- [Zepp a Apple Health — relacje użytkowników](https://feedback.bevel.health/feature-requests/p/integrate-with-amazfit-helio-strap-zepp-app)
- [Render — dokumentacja darmowego planu](https://render.com/docs/free)
- [Render — podtrzymywanie usługi i pułapki](https://odown.com/blog/how-to-keep-a-render-free-service-from-sleeping/)
- [Skróty — limit czasu żądania (Apple Community)](https://discussions.apple.com/thread/254691588)
- [Neon — rozszerzenia Postgresa (pg_trgm)](https://neon.tech/docs/reference/pg-extensions)
- [Neon — usypianie i wybudzanie](https://neon.com/faqs/cloud-postgres-services-scale-zero-data)
- [Cloud Run — zimny start](https://docs.cloud.google.com/run/docs/tips?hl=nl)
- [TanStack Query — persistQueryClient i persister IndexedDB](https://tanstack.com/query/latest/docs/framework/react/plugins/persistQueryClient)
- [TanStack Query — przykład offline (setMutationDefaults)](https://tanstack.com/query/v4/docs/framework/react/examples/offline)
- [Renner i in. 2025 — krótkoterminowa manipulacja masą ciała w trójboju (JISSN)](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12667356/)
- [Porównanie darmowego hostingu backendów 2026](https://snapdeploy.dev/blog/free-backend-hosting-2026-apis-servers)
- [Gemini API — limity i poziomy](https://ai.google.dev/gemini-api/docs/rate-limits)
- [Claude API — cennik](https://platform.claude.com/docs/en/about-claude/pricing)
- [MediaPipe Pose Landmarker — przewodnik dla sieci](https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker/web_js)
- [Antigravity — zasady i AGENTS.md](https://antigravity.google/docs/rules?tab=ide)
