# Etap 4: trening

Specyfikacja: `docs/DOKUMENTACJA.md`, rozdział 5 (5.3–5.6).

| Część | Stan |
|---|---|
| Kalendarz sezonu, statusy, „ostatnio”, sugestie TM, wybór sesji (`core/season.py`) | kod gotowy 25.11.2026; zgodny z oryginałem na prawdziwym dzienniku (zero różnic) |
| Zakładka „Trening”: oś sezonu, tydzień, dni, sesja, wpisy przez kolejkę offline | kod gotowy 25.11.2026 |
| Import planu i dziennika ze starego pliku | kod gotowy 25.11.2026 |
| Sprzęt w Profilu: talerze 25 / 20 kg, zaciski | kod gotowy 25.11.2026 |
| Animacje techniki: boje ze sztangą i warianty | kod gotowy 25.11.2026 |
| Część 2: Sezon, Maksy, Start, Zasady; arkusz podejść; data zawodów; „Zastosuj” TM | kod gotowy 26.11.2026; zgodny z oryginałem (zero różnic) |

## Przeniesienie planu i dziennika

Plan i dziennik są osobiste, więc nie ma ich w repo. Plik do importu leży lokalnie w `exports/trening-import.json` (plan z artefaktu z 22.11.2026, ustawienia i 23 sesje dziennika, od t01-D1 do t06-D1).

1. Do czasu przejścia trenujesz ze starego pliku jak dotąd. W dniu przejścia poproś agenta o świeży plik importu, żeby objął ostatnie treningi.
2. Na komputerze otwórz aplikację w przeglądarce i zaloguj się → Profil → „Trening” → „Wybierz plik” → `exports/trening-import.json` (bez planu na serwerze to samo jest od razu w zakładce Trening).
3. Komunikat: „Wgrano »Plan AMP 2027«: 29 tygodni, 139 sesji, z dziennika 23.” bez pominiętych sesji.
4. Import można powtórzyć: sesje z pliku zastępują te same sesje w aplikacji, pozostałe zostają. Nie importuj starego pliku po tym, jak zaczniesz wpisywać w aplikacji te same sesje, bo zastąpi wpisy.

## Co sprawdzić na iPhonie

1. „Nowa wersja aplikacji” → zakładka „Trening” (druga od lewej, ikona sztangi).
2. Na górze: numer tygodnia, blok i odliczanie do testu i do zawodów. Pod spodem rząd krążków: bieżący tydzień ma kreskę pod spodem, wybrany jest obrysowany. Stuknij krążek innego tygodnia: otwiera się ten tydzień.
3. Po otwarciu widać sesję po ostatniej zapisanej (teraz: tydzień 6, D2). „Wróć do najbliższego treningu” wraca do niej z innego tygodnia.
4. Ciężary jak w starym pliku: porównaj jedną sesję z tygodnia 4 (stałe ciężary) i jedną z tygodnia 6 (z TM 170 / 130 / 210). Talerze na stronę zgadzają się z ciężarem.
5. Wpisz kg, powtórzenia i RPE w serii, odczekaj sekundę: pod spodem pojawia się e1RM. „Odhacz” przy pustym polu kg wpisuje ciężar z planu. Kreska pod dniem robi się zielona do połowy, a po odhaczeniu wszystkiego cała.
6. Akcesoria pokazują „Ostatnio: … kg, data, siłownia”.
7. Siłownia: stuknij podpowiedź; masa ciała i notatka zapisują się po wyjściu z pola. Zamknij aplikację i otwórz ponownie: wszystko zostaje.
8. **Bez zasięgu:** włącz tryb samolotowy, wpisz serię i odhacz ją, zamknij aplikację przesunięciem w górę. Otwórz ponownie (nadal bez sieci): wpis jest, na górze „niewysłane”. Włącz sieć: znacznik znika, a po odświeżeniu widać e1RM.
9. Sąsiednie tygodnie działają bez sieci, jeśli były otwarte z siecią (aplikacja pobiera je od razu).
10. Tydzień 10 (test): arkusz „Podejścia”: przy numerze ciężar z planu, pola kg i RPE, ✓ / ✕ (drugie stuknięcie zdejmuje ocenę). Po zaliczonym drugim z RPE pod bojem pojawia się ciężar trzeciego, po trzech zaliczonych bojach suma i punkty GL.
11. Profil → „Trening” → „20 kg”: wróć do Treningu, talerze przy ćwiczeniach liczą się z dwudziestek (np. 142,5 kg = 20+20+20+1,25 na stronę). Przełącz z powrotem na 25 kg. „2 × 2,5 kg” przy zaciskach zmniejsza talerze o 2,5 kg na stronę.
12. Przy przysiadzie, ławie, martwym i ich wariantach przycisk „Technika”: ludzik płynnie robi ruch, pod spodem nazwa fazy („pauza 2 s”, „siad na piny”). Stuknięcie w obrazek zatrzymuje. Sprawdź, czy animacja nie przycina przewijania i czy działa w trybie samolotowym.
13. Ustawienia → Dostępność → Ruch → „Ogranicz ruch”: animacja startuje zatrzymana w dolnej pozycji, „Odtwórz” ją uruchamia.
14. Podzakładki pod osią: Trening, Sezon, Maksy, Start, Zasady. Sezon: stuknięcie tygodnia otwiera go w Treningu.
15. Maksy: zmień TM jednego boju w bloku i wyjdź z pola: pojawia się „wpisane ręcznie”, a ciężary w tygodniach tego bloku się zmieniają. Wyczyść pole: wraca wartość z planu. Wykres: stuknij, pod nim wartości z tego dnia. Kalkulator: 150 kg × 1 na RPE 8 daje ok. 162,5 kg.
16. Start: tabele podejść i rozgrzewki dla testu i zawodów, „Otwórz arkusz testu” przenosi do tygodnia 10. Zmiana daty zawodów (np. 29.05) dopisuje „Dopasowanie do daty: dodatkowy tydzień …”, a oś sezonu ma więcej krążków. Wróć do 15.05: dopasowanie znika.
17. Zasady: cały tekst ze starego pliku (skala RPE jako tabela).
18. Bez sieci: zmiana TM czeka w kolejce i wysyła się po powrocie; zmiana daty zawodów i kalkulator mówią, że potrzebują połączenia.

## Technika z wideo (próba, 07.12.2026): co sprawdzić na iPhonie

Opis w dokumentacji 5.7. Potrzebny statyw i sieć (model pobiera się przy pierwszej analizie).

1. „Nowa wersja aplikacji” → Trening → podzakładka „Wideo” (szósta). Sprawdź, czy sześć podzakładek mieści się w rzędzie albo ładnie łamie na dwa.
2. Przysiad: statyw na wysokości bioder, z boku, cała sylwetka w kadrze. Nagraj serię 3–5 powtórzeń (jedno celowo wyżej, jeśli się da). „Przysiad: głębokość” → „Wybierz albo nagraj wideo” → wybierz film z galerii.
3. Od razu po wyborze filmu ekran analizy: pierwsza klatka nagrania, pod nią kroki. „Model rozpoznawania sylwetki” za pierwszym razem pobiera się do minuty, potem jest zielony. Następnie na podglądzie leci przyspieszony film z białym szkieletem i żółtymi stawami, duży procent, „klatka X z Y, zostało ok. N s”. Nic nie powinno wyglądać na zawieszone. Zanotuj, ile trwa analiza 30-sekundowego filmu. Ekran nie gaśnie sam w trakcie.
4. Wynik: rząd świateł (białe, żółte, czerwone), „Powtórzeń: N (…)”, przy każdym powtórzeniu zdjęcie z dołu z przerywaną żółtą linią na wysokości kolana, ocena i opis, wykres ruchu. Na zdjęciu sprawdź, czy linia i punkt biodra leżą tam, gdzie naprawdę są kolano i biodro.
5. Ława z pauzą: statyw z boku na wysokości ławki. „Ława: pauza”, ten sam przebieg. Pauzy na wykresie są żółtym tłem. Sprawdź jedną pauzę ręcznie: w Zdjęciach przewiń film klatka po klatce od zatrzymania sztangi na klatce do ruszenia, policz czas. Różnica do ±0,2 s = próba zaliczona.
6. „Przerwij” w trakcie analizy wraca do wyboru filmu; zmiana podzakładki w trakcie też przerywa. Przejście do innej aplikacji w trakcie kończy się komunikatem „Analiza przerwana: aplikacja zeszła do tła…”.
7. Bez sieci (tryb samolotowy, przed pierwszym wczytaniem modelu): czytelny błąd zamiast zawieszenia.
8. Film dłuższy niż 2 minuty: komunikat o przycięciu nagrania.
9. Nagranie z aparatu prosto z przycisku (opcja „Nagraj wideo”, jeśli iOS ją pokaże) też działa i nie pyta ponownie o kamerę przy każdym wejściu.


## Przełożenie treningu i cel płynów w dzień treningowy (08.12.2026): co sprawdzić na iPhonie

Opis w dokumentacji 5.4 i 4.13.

1. „Nowa wersja aplikacji” → Trening. Stuknij wczorajszy, niezrobiony trening (np. D1 z poniedziałku). Pod datą jest „Przełóż trening”.
2. „Przełóż trening” → „Na dziś (…)”. D1 ma na przycisku dzisiejszą datę i „dziś”, w nagłówku „Przełożony z pon …” i „Wróć do dnia z planu”. Trening, który był na dziś (D2), przeszedł na jutro z dopiskiem „Przesunięty z …, bo wcześniejszy trening przełożono”. Kolejne dni z wolnym dniem pomiędzy zostają na swoich miejscach.
3. Zakładka „Dziś”: karta Trening pokazuje przełożony D1 jako dzisiejszy.
4. Dieta → Płyny: dziś „Dzień treningowy: … + … ml na trening D1 (… min)” i cel większy niż w dzień wolny; jutro (strzałka dnia) cel z D2, a dzień, z którego przełożono trening, ma „Dzień bez treningu”, jeśli nic innego tego dnia nie ma.
5. „Wróć do dnia z planu”: D1 i D2 wracają na swoje dni.
6. Pole „Inny dzień” (z siecią): dzień przed poprzednim treningiem albo dalej niż 6 dni od daty z planu daje czytelny komunikat pod formularzem, a trening zostaje na swoim dniu.
7. Tryb samolotowy: przełóż trening. Data zmienia się od razu, po włączeniu sieci zostaje, a przesunięty kolejny pojawia się po odświeżeniu.
8. Sesja testu albo zawodów nie ma „Przełóż trening”. Zaczęty trening (z wpisem) też nie.

## Wideo: martwy ciąg, ścieżka sztangi i zapis przy ćwiczeniu (09.12.2026): co sprawdzić na iPhonie

Opis w dokumentacji 5.7. Potrzebny statyw i sieć do samej analizy.

1. „Nowa wersja aplikacji” → Trening → podzakładka „Wideo”. Trzy przyciski boju: „Przysiad: głębokość”, „Ława: pauza”, „Martwy: start i blokada”; sprawdź, czy mieszczą się albo ładnie łamią. Pod analizą sekcja „Zapisane analizy” z opisem, jak zapisać pierwszą.
2. W trakcie analizy przysiadu na podglądzie rośnie żółty ślad sztangi (środek dłoni). W wyniku pod powtórzeniami obrazek „Ścieżka sztangi” z całą linią i przerywanym pionem od startu. Na zdjęciu sprawdź, czy linia biegnie tam, gdzie naprawdę jechała sztanga. Przy przysiadzie z wyraźnym pochyleniem do przodu opis powtórzenia ma „sztanga odjeżdża do przodu (X% drogi w pionie)”.
3. Martwy ciąg: statyw dokładnie z boku, na wysokości bioder, cała sylwetka. Nagraj 3 powtórzenia, jedno celowo bez pełnego wyprostu u góry. Wynik: światła (białe = zablokowane, czerwone = niedoprostowane), przy powtórzeniu zdjęcie z oderwania, „start: biodra na X% wysokości kolano–bark, plecy Y° do poziomu, u góry: biodro …°, kolano …°”. Niedoprostowane powtórzenie powinno mieć czerwone albo żółte światło. Wykres bez żółtych pasów pauz.
4. Ława: ścieżka sztangi jest na obrazku (łuk to norma), bez dopisku o odjeżdżaniu.
5. Sesja z przysiadem w planie → karta przysiadu ma obok „Technika” przycisk „Wideo” (akcesoria go nie mają). Stuknij: analiza w karcie, bez wyboru boju, nagłówek „Wideo: <nazwa ćwiczenia>”. Po wyniku „Zapisz przy ćwiczeniu” → „Zapisano przy ćwiczeniu…”. Zwiń wideo: karta pokazuje „Wideo 9.12: głębokość średnio …”.
6. Podzakładka „Wideo” → „Zapisane analizy”: wpis z datą sesji, kodem dnia, nazwą ćwiczenia, miniaturą, główną liczbą; „Szczegóły” pokazuje powtórzenia. Zapisz drugą analizę tego boju: nowszy wpis ma zmianę, np. „głębiej o 3 pp niż 9.12”. Filtr „Martwy” zostawia tylko martwe.
7. Tryb samolotowy po analizie (model już był wczytany, a punkty poszły do serwera z siecią, więc analizę zrób z siecią i wyłącz ją przed zapisem): „Zapisz przy ćwiczeniu” → „Zapisane w telefonie; wyśle się po powrocie sieci.”. Zamknij aplikację, otwórz z siecią: analiza pojawia się w historii raz, bez duplikatu.
8. „Usuń analizę” (z potwierdzeniem) usuwa wpis od razu, także bez sieci; po powrocie sieci nie wraca.
9. W historii nie ma nagrań, tylko małe zdjęcia: rozmiar zapisu jednej analizy to kilkadziesiąt kB.

## Rozgrzewka w zwykłym treningu (09.12.2026): co sprawdzić na iPhonie

Opis w dokumentacji 5.4.

1. „Nowa wersja aplikacji” → Trening → sesja z przysiadem. Karta pierwszego przysiadu ma przycisk „Rozgrzewka” obok „Technika” i „Wideo”; przyciski mieszczą się albo ładnie łamią.
2. „Rozgrzewka”: kroki od „20 kg × 8, pusta sztanga” do 85% ciężaru z planu (40/55/65/75/85%, jak w zasadach planu), przy każdym talerze na stronę; pod spodem „Potem … kg”. Ciężary i talerze w równych kolumnach.
3. Drugie ćwiczenie przysiadu w tej samej sesji i akcesoria nie mają przycisku.
4. Profil → Trening: zaciski albo „bez 25 kg” zmieniają talerze w rozgrzewce po powrocie do treningu.
