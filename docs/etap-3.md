# Etap 3: regeneracja

Specyfikacja: `docs/DOKUMENTACJA.md`, rozdziały 6 i 4.10.

| Część | Stan |
|---|---|
| Kroki z Apple Zdrowie na dzień, bez podwójnego liczenia urządzeń | kod gotowy 02.12.2026 |
| Profil: masa ciała z trendu i średnia kroków z pomiarów | kod gotowy 02.12.2026 |
| Skrót „BarbellOS Sync” (waga, kroki) i automatyzacja po zamknięciu OKOK | działa na iPhonie: waga (03.12.2026), kroki (07.12.2026, zgodne ze Zdrowiem), automatyzacja po zamknięciu OKOK (07.12.2026) |
| Zapotrzebowanie z trendu wagi i dziennika w planie | kod gotowy 02.12.2026; działa po 14 dniach ważenia i zapisywania jedzenia |
| Sen, HRV, tętno spoczynkowe na noc i wskaźnik regeneracji (karta „Regeneracja” w Zdrowiu) | kod gotowy 06.12.2026, sprawdzony na zmyślonych danych; prawdziwe dane po dotarciu opaski |
| Bloki skrótu dla snu, HRV i tętna spoczynkowego | instrukcja gotowa, do zbudowania z opaską |
| Zakładka „Dziś”: regeneracja, trening, jedzenie, waga i kroki w jednym widoku | kod gotowy 07.12.2026 |

## Co sprawdzić na iPhonie

1. Zbuduj skrót według `shortcuts/README.md` i uruchom go ręcznie: iPhone pyta o dostęp do Zdrowia i do adresu serwera. Wynik ma `received` większe od zera dla wagi i kroków.
2. BarbellOS → Zdrowie → „Kroki”: liczby z ostatnich dni zgadzają się z aplikacją Zdrowie (porównaj wczoraj).
3. „Masa ciała” → „Pomiary”: ważenia z OKOK mają źródło „Apple Zdrowie”.
4. Uruchom skrót drugi raz: liczby się nie podwajają.
5. Zważ się, zamknij aplikację OKOK: skrót startuje sam, bez pytania. Ważenie pojawia się w BarbellOS.
6. Po 7 dniach z krokami: Profil pokazuje kroki z dopiskiem „(Apple Zdrowie)”, a plan zaczyna się od zdania, skąd je wziął. Przełącznik „Masa ciała i kroki z pomiarów” w „Zmień profil” wraca do wpisanych.
7. Serwer uśpiony (rano, przed otwarciem aplikacji): skrót i tak dochodzi do końca dzięki akcji budzącej. Jeśli kończy się błędem limitu czasu, zapisz po ilu sekundach (próba B z `docs/etap-0.md`).
8. Profil → „Twój plan”: przed 14. dniem zdanie „Na razie ze wzoru…” z liczbą dni z wagą i z dziennikiem. Po 14 dniach: zapotrzebowanie z Twoich danych, ile procent bierze plan, a w notatkach planu skąd liczba. Cele dzienne zmieniają się dopiero po „Ustaw cele z planu”.
9. Do czasu opaski: Zdrowie zaczyna się krótką kartą „Regeneracja” z jedną linijką o opasce. Nie spycha wagi i kroków.
10. Po dotarciu opaski: Zepp → Profil → Apple Zdrowie, włącz zapis snu, HRV i tętna. Dobuduj bloki z `shortcuts/README.md` („Opaska”). Po pierwszym uruchomieniu karta „Dane z Apple Health” pokazuje typy Sen, HRV i Tętno spoczynkowe, a przy Śnie nazwę fazy (np. „Sen podstawowy”). Zrób jej zrzut: nazwy faz po polsku nie są jeszcze sprawdzone.
11. Rano po synchronizacji opaski: „Regeneracja” → „Zbieram dane … (jest N)”, a w tabeli „Ostatnie noce” sen zgadza się z aplikacją Zdrowie (Sen → wczoraj) z dokładnością do kilku minut. Gdyby był dużo krótszy albo zerowy, faza snu ma nazwę, której serwer nie zna (zrzut z punktu 10).
12. Po 14 nocach: stan zielony, żółty albo czerwony; przy żółtym i czerwonym wiersz pomiaru ma „odbiega od normy”.
13. Po aktualizacji aplikacja otwiera się na zakładce „Dziś” (pierwsza, ikona słońca). Na dole 6 zakładek mieści się bez ucinania podpisów (od 07.12.2026 pięć: Profil jest w prawym górnym rogu).
14. „Dziś”: trening zgadza się z sesją, którą pokazuje zakładka Trening; „Otwórz trening” do niej prowadzi. Jedzenie: liczby jak w Diecie na dziś; „Otwórz dziennik” otwiera dzisiejszy dzień, także gdy w Diecie oglądałeś inny.
15. Tryb samolotowy: dodaj coś do jedzenia, wróć do „Dziś”: kalorie już uwzględniają nowy wpis. Zamknij i otwórz aplikację bez sieci: „Dziś” pokazuje ostatnio pobrane dane.

## Wygląd OLED (07.12.2026): co sprawdzić na iPhonie

Opis w dokumentacji 2.1 i 6.5.

1. „Nowa wersja aplikacji” → stuknij. Tło jest czysto czarne, także pod paskiem stanu i za dolnym paskiem (bez szarego pasa na górze ani na dole, także po przewinięciu do końca).
2. Na dole pięć zakładek bez Profilu; aktywna ma białą ikonę i zieloną kropkę. W prawym górnym rogu okrągły przycisk Profilu: otwiera Profil, kółko robi się białe. Przy zapisach bez sieci obok pojawia się żółty znacznik „niewysłane”.
3. „Dziś”: duży tytuł z datą. Stuknięcie w dowolne miejsce karty (nie tylko w nagłówek) otwiera właściwą zakładkę: Regeneracja i Masa ciała → Zdrowie, Trening → Trening, Jedzenie → Dieta na dzisiejszym dniu. Karta przy stuknięciu lekko jaśnieje.
4. Regeneracja: trzy kolumny (Sen, HRV, Tętno) z „zwykle …”, odbiegający pomiar na żółto, słowo stanu świeci w swoim kolorze. Trening: boje z kropkami w kolorach talerzy, seriami i ciężarem; odliczania jako chipy w jednym rzędzie. Masa ciała: mały wykres trendu z ostatnich dwóch tygodni.
5. Dieta: paski B/W/T są cienkie i lekko świecą. Posiłki wyglądają jak lista w Ustawieniach iOS; „+ Dodaj” w posiłku i kółko „+” przy pustym posiłku otwierają dodawanie do właściwego posiłku. Stuknięcie wpisu nadal otwiera edycję ilości.
6. Przełączniki (Dzień / Tydzień / Suplementy, podzakładki Treningu, Coach) wyglądają jak w iOS: wybrana część jaśniejsza w ciemnej rynience. Linki („Zmień cele”, „Zapisz jako danie”) bez podkreśleń.
7. Profil → motyw „Jasny”: jasne tło, białe karty, paski bez świecenia, górny i dolny pasek czarne. Wróć do ciemnego.
8. Przejrzyj Trening, Coach i Zdrowie: nic nie wychodzi poza ekran, przyciski mają co najmniej palec szerokości.


## Dieta: B/W/T przy wpisach i kafelek Płyny (08.12.2026): co sprawdzić na iPhonie

Opis w dokumentacji 4.5 i 4.13.

1. „Nowa wersja aplikacji” → stuknij. W Diecie pod każdym produktem i daniem jest ilość i B/W/T (litery w kolorach talerzy), a suma kcal posiłku jest duża, obok nazwy posiłku.
2. Na samym dole Diety kafelek „Płyny”: wybrana „Woda”, ilość 250 ml. Stuknij „+ Dodaj”: suma u góry rośnie od razu, pojawia się „Dodano: Woda, 250 ml.” i „Cofnij” (cofa ten wpis).
3. Przyciski 200 / 250 / 330 / 500 ml zmieniają ilość; wpisz też ilość ręcznie (np. 400).
4. Dodaj wodę jeszcze raz: zostaje jeden wiersz „Woda” z „2 × · …”. Stuknij go: rozwijają się wpisy z godziną; stuknięcie wpisu pozwala zmienić ilość albo usunąć.
5. Z listy napojów wybierz „Inny napój…”: otwiera się „Dodaj do: Napoje”. Zeskanuj puszkę napoju (np. energetyka z cukrem) i dodaj 500 ml. Po powrocie napój jest w kafelku z kcal i B/W/T, a „w tym … kcal z napojów” i suma kcal dnia na górze Diety oraz na „Dziś” zawierają jego kalorie. Przy następnym otwarciu ten napój jest na liście wyboru z ilością 500.
6. Tryb samolotowy: dodaj wodę. Suma rośnie od razu, wiersz ma „czeka na wysłanie”. Wyłącz tryb samolotowy: znacznik znika, suma zostaje.
7. Jasny motyw: kafelek czytelny, pola widoczne.


## Cel płynów i kofeina (08.12.2026): co sprawdzić na iPhonie

Opis w dokumentacji 4.13 i 4.14.

1. „Nowa wersja aplikacji” → stuknij. W kafelku „Płyny” u góry „X l / Y l”, pod spodem pasek i „Zostało … Cel: 35 ml na kg masy ciała (… kg, trend z pomiarów)”. Cel odpowiada Twojej masie (np. przy 86 kg ok. 3 l). Dodaj wodę: pasek i „Zostało” zmieniają się od razu.
2. Pod Płynami kafelek „Kofeina”. Ustaw 200 mg i godzinę (pole godziny otwiera kółka iOS), stuknij „+ Tabletka”: suma rośnie o 200, na liście jest „Tabletka z kofeiną” z godziną i „Usuń”, pod formularzem „Dodano: … Cofnij”. „Cofnij” i „Usuń” zdejmują tabletkę.
3. Wpisz inną dawkę (np. 150), dodaj, usuń. Przy następnym otwarciu pole ma 150 (aplikacja pamięta ostatnią dawkę). „Teraz” ustawia bieżącą godzinę.
4. Monster albo inny energetyk: otwórz produkt → „Popraw według etykiety”, wpisz „Kofeina” 32 (mg na 100 ml), zapisz. Wcześniejsze wpisy tego napoju dostają kofeinę (bez zmiany kalorii), w kafelku Kofeina pojawia się wiersz z mg. Karta produktu ma wiersz „Kofeina 32 mg”.
5. Dodaj 500 ml tego napoju w Płynach: kofeina rośnie o 160 mg, „Ostatnia o …” pokazuje godzinę dodania.
6. Powyżej 400 mg pasek robi się żółty i pojawia się „Ponad 400 mg dziennie.”; tabletka powyżej 200 mg daje „Jedna dawka ponad 200 mg naraz.”
7. Tryb samolotowy: dodaj tabletkę, potem ją usuń. Suma zmienia się od razu, po włączeniu sieci zostaje tak samo. Zamknij i otwórz aplikację bez sieci: kafelek pokazuje ostatni stan.
8. Jeśli masz ustawiony start: dzień z tygodnia startowego (7 dni przed startem) nie ma celu płynów, tylko tekst z szablonu tygodnia startowego.
9. Jasny motyw: oba kafelki czytelne, pasek kofeiny widoczny.


## Źródła kofeiny w kafelku (09.12.2026): co sprawdzić na iPhonie

Opis w dokumentacji 4.14.

1. „Nowa wersja aplikacji” → Dieta → kafelek Kofeina. Pole „Źródło” ma kawę czarną, espresso, herbatę czarną, napój energetyczny, tabletkę i „Inny produkt…”.
2. Wybierz „Espresso”, stuknij 60 ml: pod spodem „ok. 127 mg kofeiny”. „+ Dodaj”: kofeina dnia rośnie, w Płynach przybywa 60 ml, a espresso jest na liście w obu kafelkach. „Cofnij” usuwa wpis.
3. Następnym razem espresso jest pierwsze na liście z ilością 60 ml, a pole „Źródło” pamięta ostatni wybór.
4. „Tabletka z kofeiną”: obok dawki pojawia się godzina, a pod spodem 100 mg, 200 mg i „Teraz”. Dodanie i „Usuń” działają jak wcześniej.
5. „Inny produkt…” otwiera dodawanie do Napojów (wyszukiwarka, skan). Zeskanowany energetyk z kofeiną w danych trafia potem na listę źródeł.
6. Tryb samolotowy: dodaj kawę i tabletkę. Suma rośnie od razu, po włączeniu sieci zostaje.
