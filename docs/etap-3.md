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
