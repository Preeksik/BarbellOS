# Etap 5: Coach

Specyfikacja: `docs/DOKUMENTACJA.md`, rozdziały 7.3 i 7.4.

| Część | Stan |
|---|---|
| Fakty dnia i tygodnia, zależności między modułami (`core/coach.py`) | kod gotowy 29.11.2026 |
| Komentarz modelu z kontrolą liczb i tematów, zgoda na masę ciała | kod gotowy 29.11.2026; sprawdzony na zmyślonych danych z prawdziwym modelem |
| Zakładka „Coach” | kod gotowy 29.11.2026; sprawdzona w Chrome, nie na iPhonie |
| Ekran „Waga na start”, poranna waga, szablon tygodnia startowego | kod gotowy 30.11.2026; sprawdzony w Chrome na zmyślonych danych, nie na iPhonie |

Gotowe, gdy podsumowanie mówi coś, czego sam byś nie zauważył. Progi w `core/coach.py` to wartości startowe do skalibrowania na prawdziwych danych.

## Co sprawdzić na iPhonie

1. „Nowa wersja aplikacji” → na dole jest pięć zakładek, „Coach” w środku (trzy lampki). Podpisy mieszczą się w jednej linii.
2. „Tydzień” pokazuje 7 dni do wczoraj. Porównaj średnie kcal i białko z widokiem tygodnia w Diecie ustawionym na ten sam okres, a liczbę sesji z Treningiem.
3. „Dzień”: wczorajsze kcal i białko zgadzają się z Dietą. Strzałki zmieniają dzień, a w prawo nie da się wyjść poza dziś.
4. „Skomentuj (AI)”: po kilku sekundach pojawia się komentarz. Liczby w nim występują też w faktach powyżej.
5. Wpisz zaległy posiłek z tego okresu i wróć do Coacha: „Dane zmieniły się od tego komentarza”.
6. Profil → „Coach: co dostaje model” → „Masa ciała w komentarzu” → „Wysyłaj”: nowy komentarz może mówić o wadze. Przy „Nie wysyłaj” nie mówi.
7. **Bez zasięgu:** obejrzany wcześniej tydzień otwiera się z pamięci. „Skomentuj” mówi, że nie ma połączenia. Zmień zgodę, zamknij aplikację, otwórz ją nadal bez sieci: na górze „niewysłane”, a po włączeniu sieci zmiana się wysyła.

### Waga na start (zakładka „Zdrowie”)

8. Wpisz dzisiejszą wagę z przecinkiem (klawiatura liczbowa ma przecinek) i zapisz. Trend i wykres się odświeżają, a w Coachu po włączeniu zgody waga trafia do faktów wysyłanych do modelu.
9. Wybierz wczorajszy dzień i dopisz wagę. W „Pomiary” jest z dopiskiem „wpisana”; „Usuń” ją kasuje.
10. „Waga na start”: data i limit zgadzają się z planem. Dziś to sama informacja, ostrzeżenia zaczynają się 8 tygodni przed startem.
11. „Tydzień startowy” → „Wypełnij szablon”: wpisz próbną wagę i tekst w dwóch dniach, zapisz. Dni mają daty liczone od daty zawodów. Potem wyczyść pola i zapisz: szablon znowu jest pusty.
12. **Bez zasięgu:** tryb samolotowy, wpisz wagę i odhacz pozycję, zamknij aplikację przesunięciem w górę, otwórz ponownie nadal bez sieci: wpis jest, na górze „niewysłane”. Włącz sieć: znacznik znika i pojawia się trend.
13. Stuknij i przesuń palcem po wykresie: pokazuje wartości dnia, a przewijanie strony w pionie działa.
