# Etap 3: regeneracja

Specyfikacja: `docs/DOKUMENTACJA.md`, rozdziały 6 i 4.10.

| Część | Stan |
|---|---|
| Kroki z Apple Zdrowie na dzień, bez podwójnego liczenia urządzeń | kod gotowy 02.12.2026 |
| Profil: masa ciała z trendu i średnia kroków z pomiarów | kod gotowy 02.12.2026 |
| Skrót „BarbellOS Sync” (waga, kroki) i automatyzacja po zamknięciu OKOK | waga działa na iPhonie (03.12.2026, 5 ważeń z OKOK), kroki też (07.12.2026, 8 dni, średnia w planie); automatyzacja do ustawienia |
| Zapotrzebowanie z trendu wagi i dziennika w planie | kod gotowy 02.12.2026; działa po 14 dniach ważenia i zapisywania jedzenia |
| Sen, HRV, tętno spoczynkowe na noc i wskaźnik regeneracji (karta „Regeneracja” w Zdrowiu) | kod gotowy 06.12.2026, sprawdzony na zmyślonych danych; prawdziwe dane po dotarciu opaski |
| Bloki skrótu dla snu, HRV i tętna spoczynkowego | instrukcja gotowa, do zbudowania z opaską |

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
