# Skrót „BarbellOS Sync": waga i kroki z Apple Zdrowie

Aplikacja webowa nie ma dostępu do Apple Zdrowie. Dane wynosi skrót w systemowej aplikacji Skróty i wysyła je na serwer (`POST /api/health/ingest`). Od 02.12.2026 wysyła masę ciała (waga OKOK zapisuje ją w Zdrowiu) i kroki dzień po dniu (iPhone, później także opaska).

**Stan:** oba bloki zbudowane i sprawdzone na iPhonie (iOS 27): waga 03.12.2026 (5 ważeń z OKOK ze źródłem „Apple Zdrowie”), kroki 07.12.2026 (8 dni z „Grupuj wg: Dzień”, średnia trafiła do planu kalorii, zgodne ze Zdrowiem). Automatyzacja po zamknięciu OKOK działa od 07.12.2026. Sen z opaski sprawdzony 26.12.2026 (czas snu zgodny ze Zdrowiem). Nazwy akcji poniżej są z telefonu.

**Wszystkie bloki muszą być w jednym skrócie „BarbellOS Sync”.** Automatyzacja i przycisk w aplikacji uruchamiają tylko ten skrót; blok w osobnym skrócie działa ręcznie, ale sam się nie wyśle.

## Co przygotować

- **Adres:** `https://barbellos.onrender.com/api/health/ingest`
- **Token:** BarbellOS → Profil → **Konto i AI** → **Apple Zdrowie (Skróty)** → **Wygeneruj token** → **Kopiuj token**. Widać go tylko raz; zgubiony zastępuje się nowym, a stary przestaje wtedy działać. Token należy do Twojego konta i pozwala tylko dopisywać próbki zdrowotne, niczego nie odczyta. Nie wysyłaj go nikomu i nie udostępniaj skrótu.
  - Skrót właściciela zbudowany przed 24.12.2026 używa `INGEST_TOKEN` z Rendera (usługa barbellos → **Environment**). Działa dalej i zapisuje na konto #1, więc nie trzeba go zmieniać.
- **Zdrowie → Przeglądaj → Pomiary ciała → Masa ciała → Źródła danych i dostęp:** czy jest tam OKOK. Jeśli nie, w aplikacji OKOK włącz zapis do Zdrowia.

## Budowa skrótu

Skróty → **+** → nazwa dokładnie **BarbellOS Sync** (przycisk w aplikacji uruchamia skrót po nazwie).

### Akcja 0: obudź serwer

Darmowy serwer zasypia po 15 minutach i budzi się do minuty, a Skróty potrafią wcześniej przerwać czekanie. Pierwsza akcja tylko go budzi:

1. **Pobierz zawartość URL**: `https://barbellos.onrender.com/api/healthz`, metoda **GET**. Uruchomiona sama zwraca `"status": "ok"`.

### Blok 1: masa ciała (3 akcje)

Akcje dodajesz polem **Szukaj** na dole ekranu edycji skrótu; każda dokleja się pod poprzednią.

1. **Znajdź próbki aplikacji Zdrowie** (szukaj „próbki”; nie „Pobierz szczegóły…” ani „Zarejestruj…”)
   - **Typ to**: **Weight** (Masa ciała)
   - **Data początkowa** → **jest w ciągu ost.** → **7 dni**
   - **Jednostka**: **kg**
   - **Grupuj wg**: Brak (każde ważenie osobno)
   - **Sortuj wg**: **Data początkowa**, **Porządek**: **Od najstarszych**
   - **Ograniczenie**: wyłączone
2. **Pobierz zawartość URL** (szukaj „zawartość”; nie „Pobierz zawartość strony www”)
   - adres: `https://barbellos.onrender.com/api/health/ingest`
   - **Metoda**: **POST**
   - **Nagłówki** → **Dodaj (nowy nagłówek)**: `Authorization` = `Bearer ` i token (ze spacją po słowie Bearer)
   - **Treść żądania**: **JSON**, a w nim **Dodaj (nowe pole)** → **Tekst**:
     - `type` = `weight`
     - `unit` = `kg`
     - `source` = `OKOK`
     - `values` = zmienna **Próbki aplikacji Zdrowie** z kafelków nad klawiaturą, stuknięta → **Wartość**
     - `starts` = ta sama zmienna → **Data początkowa**, **Format daty: ISO 8601**, **Czas ISO 8601** włączony (przykład pod spodem: `2026-09-15T09:41:00+02:00`)
3. Na czas próby: **Pokaż treść** (w polskim iOS tak nazywa się „Pokaż wynik”) z kafelkiem **Zawartość URL**. Powinno być `received`, `inserted`, `updated`. Gdy działa, akcję usuń.

Akcje „Tekst” nie są potrzebne: lista próbek wstawiona w pole JSON zamienia się sama w tekst z jedną wartością w linii. Dwie akcje „Tekst” dają też zmienne o tej samej nazwie, których nie da się rozróżnić.

### Blok 2: kroki (3 akcje)

Te same akcje, ze zmianami:

1. **Znajdź próbki aplikacji Zdrowie**
   - **Typ to**: **Steps** (Kroki)
   - **Data początkowa** → **jest w ciągu ost.** → **8 dni**
   - **Grupuj wg**: **Dzień**. Zdrowie zwraca wtedy jedną sumę na dzień i samo usuwa kroki policzone dwa razy przez iPhone'a i opaskę.
   - **Wypełnij brakujące** (pojawia się po wybraniu dnia): **wyłączone**. Włączone wstawia 0 kroków w dni bez danych, a zero zaniżałoby średnią.
   - **Sortuj wg**: **Data początkowa**, **Od najstarszych**
2. **Pobierz zawartość URL** jak w bloku 1 (metoda **POST**: nowa akcja ma domyślnie GET i wtedy nie ma „Treści żądania”), ale:
   - `type` = `steps`
   - `unit` = `count`
   - `source` = `health_day` (dokładnie tak: po tej nazwie serwer wie, że to gotowa suma dnia)
   - `values` i `starts` z **nowej** akcji „Znajdź” (z krokami). Obie akcje „Znajdź” dają zmienną o tej samej nazwie: stuknij kafelek → **Pokaż czynność** i sprawdź, że prowadzi do akcji z krokami. Jeśli do wagi: **Wymaż zmienną** i wstaw ją przez **Wybierz zmienną**, wskazując akcję z krokami.
3. **Pokaż treść** na czas próby.

Gdyby „Grupuj wg: Dzień” nie zadziałało: ustaw Brak i wpisz `source` = `iPhone`. Serwer zsumuje próbki sam, a przy kilku urządzeniach weźmie to, które naliczyło najwięcej. Wtedy ogranicz filtr do 2 dni, bo pojedynczych próbek kroków jest bardzo dużo.

### Sprawdzenie

Uruchom skrót przyciskiem ▶. Przy pierwszym razie iPhone zapyta o dostęp do Zdrowia (masa ciała, kroki) i do adresu serwera: zezwól. Potem w BarbellOS → **Zdrowie**:

- **Masa ciała**: pomiary z OKOK z dopiskiem „Apple Zdrowie” w tabeli „Pomiary” (widok „Waga i start”).
- **Kroki**: kafelek i liczby z ostatnich dni. Porównaj jeden dzień z aplikacją Zdrowie.
- **Dane z Apple Health**: kiedy co dotarło (rozwiń pasek „Dane: …” na górze).

Wysyłka jest bezpieczna do powtarzania: te same dni wysłane drugi raz niczego nie dublują, a dzisiejsze kroki się aktualizują.

## Automatyzacja

W iOS 27 automatyzacja to osobny skrót, który zaczyna się od zdania „Gdy …” (sprawdzone 07.12.2026):

1. Skróty → **+** → kafelek **Automatyzacja** → **Aplikacja**. Pojawia się zdanie *Gdy Otwarto aplikację Aplikacja*.
2. Stuknij **Otwarto** → **Zamknięto**. Stuknij **Aplikacja** → **OKOK·Wersja międzynarodowa**.
3. Pod zdaniem: **Automatyzacja** włączona, **Potwierdzaj przed uruchomieniem** wyłączone. **Powiadamiaj** dowolnie (włączone pokazuje, że skrót ruszył; przydaje się przy szukaniu usterki).
4. **Szukaj** → **Uruchom skrót** → stuknij **Skrót** → **BarbellOS Sync**. „Wejście” zostaw puste.
5. Nazwa u góry, np. **Po ważeniu**, i wyjście strzałką ‹.

Sprawdzenie: otwórz OKOK, wyjdź na ekran główny, a w BarbellOS → Zdrowie → Kroki „Dziś” ma się zgadzać ze Zdrowiem.

Czyli: ważysz się rano, zamykasz aplikację wagi, dane same idą na serwer. Stała godzina nie działa, bo przy zablokowanym telefonie dane zdrowotne są zaszyfrowane i skrót kończy się błędem. Gdy dotrze opaska, dodaj tę samą automatyzację dla aplikacji **Zepp**.

Zapasowo skrót uruchamia „↻ Skrót” na górze ekranu Zdrowie albo na dole menu ☰ w BarbellOS.

## Jeśli coś nie działa

| Objaw | Co zrobić |
|---|---|
| Błąd przy pierwszej akcji albo „przekroczono limit czasu” | Serwer się budził. Uruchom skrót jeszcze raz za chwilę. Jeśli to codzienność, ustaw podtrzymanie (`docs/wdrozenie.md`, cron-job.org co 14 minut). |
| Ręcznie działa, po zamknięciu OKOK część danych nie dochodzi | Ten blok jest w osobnym skrócie. Przenieś go do „BarbellOS Sync” (automatyzacja uruchamia tylko ten). |
| `401` | Zły, zastąpiony albo usunięty token, albo brak spacji po `Bearer`. Status tokenu: Profil → „Konto i AI” → „Apple Zdrowie (Skróty)”. |
| `404` | Zły adres: ma być `/api/health/ingest` (bez „z”, to nie adres budzący `/api/healthz`). |
| `422` z „Liczba dat różni się od liczby wartości” | `values` i `starts` biorą różne akcje „Znajdź”. Obie mają wskazywać tę samą (sprawdź przez **Pokaż czynność**). |
| `422` z „Nieprawidłowa data” | Przy `starts` brakuje formatu ISO 8601 albo czasu. |
| `received` 0 albo brak nowego typu w BarbellOS | Akcja zaczyna się od „Filtruj” zamiast „Znajdź” albo Zdrowie nie ma tych danych. |
| Kroki dużo większe niż w Zdrowiu | Brak „Grupuj według: Dzień” przy `source` = `health_day`. Zmień `source` na `iPhone` albo włącz grupowanie. |

## Format danych (dla ciekawych)

Serwer przyjmuje wartości jako listy JSON albo jako tekst z jedną wartością w linii. Przecinek dziesiętny i spacja tysięcy („7 512”) są w porządku. Daty bez strefy są traktowane jako czas warszawski.

| Pole | Znaczenie |
|---|---|
| `type` | `weight`, `steps`, `hrv`, `resting_hr`, `sleep`, `active_energy`, `body_fat`, `heart_rate`, `spo2` |
| `starts` | Daty początku próbek, ISO 8601, po jednej w linii |
| `values` | Wartości w tej samej kolejności |
| `ends` | Opcjonalnie daty końca (sen) |
| `unit` | np. `kg`, `count` |
| `source` | Skąd dane, np. `OKOK`; `health_day` = suma dnia policzona przez Zdrowie |

Sprawdzenie serwera z komputera (PowerShell, podstaw token). Próbka ma datę z 2020 roku, więc nie wpływa na trend ani plan:

```powershell
$body = @{ type = "weight"; unit = "kg"; source = "test"; starts = "2020-01-01T07:05:00+01:00"; values = "75,1" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "https://barbellos.onrender.com/api/health/ingest" -Headers @{ Authorization = "Bearer TWOJ_TOKEN" } -ContentType "application/json" -Body $body
```

Oczekiwane: `received 1`. Drugi raz to samo daje `inserted 0`.

## Opaska: sen, HRV, tętno spoczynkowe

Z tych danych liczy się karta „Regeneracja” na ekranie Zdrowie. Najpierw w Zepp: **Profil** → **Apple Zdrowie** → włącz zapis snu, tętna i HRV. Potem dobuduj w tym samym skrócie trzy bloki, każdy jak blok kroków (Znajdź próbki → Pobierz zawartość URL), pod blokiem kroków.

**Dwie pułapki (26.12.2026):**

- **„Filtruj” zamiast „Znajdź”.** Akcja „Znajdź próbki” dodana zaraz pod inną „Znajdź próbki” zamienia się w „Filtruj” i szuka w wyniku tamtej, więc nic nie znajduje. Między dwiema takimi akcjami ma być inna, np. „Pobierz zawartość URL”. Akcja musi zaczynać się od słowa „Znajdź”.
- **Kafelki z innej akcji.** Każda „Znajdź próbki” daje kafelek o tej samej nazwie. Po wstawieniu stuknij go → **Pokaż czynność** i sprawdź, czy prowadzi do właściwego typu. To samo dotyczy kafelka „Zawartość URL” w „Pokaż treść”: inaczej widać odpowiedź na kroki, a nie na nowy blok.

| | Sen | HRV | Tętno spoczynkowe |
|---|---|---|---|
| **Typ to** | Sen (Sleep) | Zmienność rytmu serca | Tętno spoczynkowe |
| **Data początkowa** | ost. **3 dni** | ost. **7 dni** | ost. **7 dni** |
| **Grupuj wg** | (nie ma tego pola) | Brak | Brak |
| **Wypełnij brakujące** | wyłączone | wyłączone | wyłączone |
| **Sortuj wg** | Data początkowa, od najstarszych | jak obok | jak obok |
| `type` | `sleep` | `hrv` | `resting_hr` |
| `unit` | (usuń pole) | `ms` | `count/min` |
| `source` | `Zepp` | `Zepp` | `Zepp` |
| `values` | zmienna → **Wartość** | zmienna → **Wartość** | zmienna → **Wartość** |
| `starts` | **Data początkowa**, ISO 8601 z czasem | jak obok | jak obok |
| `ends` | **Data końcowa**, ISO 8601 z czasem (nowe pole) | – | – |

Przy każdym bloku sprawdź przez **Pokaż czynność**, że `values`, `starts` (i przy śnie `ends`) wskazują jego własną akcję „Znajdź”. Zła akcja daje `422` z „Liczba dat różni się od liczby wartości”.

Sen przychodzi jako fazy (np. „Sen podstawowy”, „Głęboki”, „REM”, „Przebudzenie”, „W łóżku”). Serwer liczy tylko fazy snu, bez „W łóżku” i przebudzeń. Tabela „Dane z Apple Health” (pasek na górze Zdrowia) pokazuje ostatnią fazę w kolumnie „Ostatnia”; liczba zamiast nazwy fazy znaczy, że kafelki wskazują inną akcję (np. kroki). Jeśli sen w „Regeneracji” wychodzi zerowy albo dużo krótszy niż w Zdrowiu, wyślij zrzut tej karty.

Automatyzację z OKOK powiel dla aplikacji **Zepp** (Jest zamknięta → Uruchom natychmiast → BarbellOS Sync): rano otwierasz Zepp, opaska synchronizuje noc, zamykasz, dane idą na serwer.

## Opaska: tętno w ciągu dnia, saturacja, spalone kalorie

Dają wykres tętna, kafelki w Zdrowiu i fakty dla Coacha. Każdy blok to znowu **Znajdź próbki** → **Pobierz zawartość URL** (skopiuj blok tętna spoczynkowego i zmień pola). Obowiązują te same dwie pułapki co wyżej: „Znajdź”, nie „Filtruj”, i kafelki sprawdzone przez **Pokaż czynność**. Wszystkie trzy działają na iPhonie od 26.12.2026. Nazwy typów są z aplikacji Zdrowie; w Skrótach mogą się trochę różnić.

| | Tętno | Saturacja | Spalone kalorie |
|---|---|---|---|
| **Typ to** | Tętno (Heart Rate; nie „spoczynkowe”) | Poziom tlenu we krwi (Oxygen Saturation) | Energia (aktywność), nie „spoczynek” (Active Energy) |
| **Data początkowa** | ost. **2 dni** | ost. **7 dni** | ost. **8 dni** |
| **Grupuj wg** | Brak | Brak | **Dzień** |
| **Wypełnij brakujące** | wyłączone | wyłączone | wyłączone |
| **Sortuj wg** | Data początkowa, od najstarszych | jak obok | jak obok |
| `type` | `heart_rate` | `spo2` | `active_energy` |
| `unit` | `count/min` | `%` | `kcal` |
| `source` | `Zepp` | `Zepp` | `health_day` |
| `values` | zmienna → **Wartość** | jak obok | jak obok |
| `starts` | **Data początkowa**, ISO 8601 z czasem | jak obok | jak obok |

- **„Ta czynność próbuje udostępnić … rzeczy (Zdrowie), co nie jest dozwolone”:** iPhone blokuje wysyłanie wielu próbek naraz. Ustawienia → Aplikacje → Skróty → Zaawansowane → włącz udostępnianie dużych ilości danych. Przełącznik działa dla wszystkich skrótów, więc uważaj na skróty pobrane od obcych. Przy pytaniu o wysłanie danych na serwer wybierz „Zawsze pozwalaj”, inaczej automatyzacja będzie czekać na stuknięcie.
- **Tętno:** próbek są tysiące, a serwer zapisuje średnie z 10 minut. Dlatego `received` jest dużo większe niż `inserted`. Gdy skrót działa długo albo się przerywa, zmień 2 dni na 1. Zepp potrafi pominąć 40–90 minut przy zapisie do Zdrowia (np. przy zablokowanym telefonie); wykres łączy taką lukę przerywaną kreską i to nie jest błąd skrótu.
- **`422` „Żadna wartość nie wygląda na tętno”** (albo na saturację): kafelek `values` wskazuje inną akcję, np. kroki.
- **Tylko kalorie z Zepp:** w akcji „Znajdź próbki” dodaj filtr **Źródło** → **jest** → **Zepp** (dopasowanie do wszystkich warunków). Bez niego Zdrowie może dołożyć szacunek z iPhone'a. Pole `source` zostaje `health_day`. Kalorii spoczynkowych nie wysyłamy: zapotrzebowanie liczy aplikacja.
- **Spalone kalorie** to szacunek opaski z dużym błędem. Są informacją i nie zmieniają celu kalorii.

## Inne typy

| Dane | Typ w Zdrowiu | `type` | Uwagi |
|---|---|---|---|
| Tkanka tłuszczowa | Tkanka tłuszczowa | `body_fat` | o ile waga ją zapisuje |
