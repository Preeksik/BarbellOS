# Skrót „BarbellOS Sync": waga i kroki z Apple Zdrowie

Aplikacja webowa nie ma dostępu do Apple Zdrowie. Dane wynosi skrót w systemowej aplikacji Skróty i wysyła je na serwer (`POST /api/health/ingest`). Od 02.12.2026 wysyła masę ciała (waga OKOK zapisuje ją w Zdrowiu) i kroki dzień po dniu (iPhone, później także opaska).

**Stan:** instrukcja powstała bez dostępu do iPhone'a. Polskie nazwy akcji i opcji mogą się nieco różnić w Twojej wersji iOS; miejsca, których nie dało się sprawdzić, mają dopisek *(sprawdź)*. Po zbudowaniu popraw ten plik tak, żeby zgadzał się z telefonem.

## Co przygotować

- **Adres:** `https://barbellos.onrender.com/api/health/ingest`
- **Token:** Render → usługa barbellos → **Environment** → wartość `INGEST_TOKEN`. Pozwala tylko dopisywać próbki zdrowotne, niczego nie odczyta. Nie wysyłaj go nikomu i nie udostępniaj skrótu.
- **Zdrowie → Przeglądaj → Pomiary ciała → Masa ciała → Źródła danych i dostęp:** czy jest tam OKOK. Jeśli nie, w aplikacji OKOK włącz zapis do Zdrowia.

## Budowa skrótu

Skróty → **+** → nazwa dokładnie **BarbellOS Sync** (przycisk w aplikacji uruchamia skrót po nazwie).

### Akcja 0: obudź serwer

Darmowy serwer zasypia po 15 minutach i budzi się do minuty, a Skróty potrafią wcześniej przerwać czekanie. Pierwsza akcja tylko go budzi:

1. **Pobierz zawartość URL**: `https://barbellos.onrender.com/api/healthz`, metoda **GET**.

### Blok 1: masa ciała (5 akcji)

1. **Znajdź próbki zdrowia**
   - Typ: **Masa ciała**
   - Dodaj filtr: **Data początkowa** → **jest w ciągu ostatnich** → **7 dni**
   - Sortuj według: **Data początkowa**, od najstarszych
2. **Tekst**: stuknij pole, wstaw zmienną **Próbki zdrowia**, stuknij ją i wybierz **Wartość**. Powstaje tekst z jedną liczbą w linii.
3. **Tekst**: znowu zmienna **Próbki zdrowia**, tym razem **Data początkowa**, a w ustawieniach daty format **ISO 8601** z włączonym czasem.
4. **Pobierz zawartość URL**
   - URL: adres z „Co przygotować”
   - Metoda: **POST**
   - Nagłówki: `Authorization` = `Bearer ` i token (ze spacją po słowie Bearer)
   - Treść żądania: **JSON** z polami tekstowymi:
     - `type` = `weight`
     - `unit` = `kg`
     - `source` = `OKOK`
     - `values` = tekst z akcji 2
     - `starts` = tekst z akcji 3
5. Na czas próby: **Pokaż wynik** (zawartość URL). Powinno być `received`, `inserted`, `updated`. Gdy działa, akcję usuń.

### Blok 2: kroki (5 akcji)

Te same akcje, ze zmianami:

1. **Znajdź próbki zdrowia**
   - Typ: **Kroki**
   - Filtr: **Data początkowa** → **jest w ciągu ostatnich** → **8 dni**
   - **Grupuj według: Dzień** *(sprawdź nazwę opcji)*. Zdrowie zwraca wtedy jedną sumę na dzień i samo usuwa kroki policzone dwa razy przez iPhone'a i opaskę.
2. **Tekst** z **Wartość** (jedna liczba na dzień).
3. **Tekst** z **Data początkowa** w formacie ISO 8601.
4. **Pobierz zawartość URL** jak w bloku 1, ale:
   - `type` = `steps`
   - `unit` = `count`
   - `source` = `health_day` (dokładnie tak: po tej nazwie serwer wie, że to gotowa suma dnia)
5. **Pokaż wynik** na czas próby.

Gdy nie ma opcji „Grupuj według”: pomiń ją i wpisz `source` = `iPhone`. Serwer zsumuje próbki sam, a przy kilku urządzeniach weźmie to, które naliczyło najwięcej. Wtedy ogranicz filtr do 2 dni, bo pojedynczych próbek kroków jest bardzo dużo.

### Sprawdzenie

Uruchom skrót przyciskiem ▶. Przy pierwszym razie iPhone zapyta o dostęp do Zdrowia (masa ciała, kroki) i do adresu serwera: zezwól. Potem w BarbellOS → **Zdrowie**:

- **Masa ciała**: pomiary z OKOK z dopiskiem „Apple Zdrowie” w tabeli „Pomiary”.
- **Kroki**: liczby z ostatnich dni. Porównaj jeden dzień z aplikacją Zdrowie.
- **Dane z Apple Health**: kiedy co dotarło.

Wysyłka jest bezpieczna do powtarzania: te same dni wysłane drugi raz niczego nie dublują, a dzisiejsze kroki się aktualizują.

## Automatyzacja

Skróty → **Automatyzacja** → **+** → **Aplikacja** → wybierz **OKOK International** → zaznacz **Jest zamknięta**, odznacz „Jest otwarta” → **Uruchom natychmiast** → skrót **BarbellOS Sync**.

Czyli: ważysz się rano, zamykasz aplikację wagi, dane same idą na serwer. Stała godzina nie działa, bo przy zablokowanym telefonie dane zdrowotne są zaszyfrowane i skrót kończy się błędem. Gdy dotrze opaska, dodaj tę samą automatyzację dla aplikacji **Zepp**.

Zapasowo skrót uruchamia przycisk „Uruchom skrót” na ekranie Zdrowie w BarbellOS.

## Jeśli coś nie działa

| Objaw | Co zrobić |
|---|---|
| Błąd przy pierwszej akcji albo „przekroczono limit czasu” | Serwer się budził. Uruchom skrót jeszcze raz za chwilę. Jeśli to codzienność, ustaw podtrzymanie (`docs/wdrozenie.md`, cron-job.org co 14 minut). |
| `401` | Zły token albo brak spacji po `Bearer`. |
| `422` z „Liczba dat różni się od liczby wartości” | W akcjach 2 i 3 są różne zmienne albo filtr. Obie mają brać te same **Próbki zdrowia**. |
| `422` z „Nieprawidłowa data” | Akcja 3 nie ma formatu ISO 8601 albo brakuje czasu. |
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

## Kolejne typy (gdy dotrze opaska)

| Dane | Typ w Zdrowiu | `type` | Uwagi |
|---|---|---|---|
| HRV | Zmienność rytmu serca | `hrv` | Zepp zapisuje średnią z nocy |
| Tętno spoczynkowe | Tętno spoczynkowe | `resting_hr` | |
| Sen | Analiza snu | `sleep` | `values` to nazwa fazy, potrzebne też `ends` (Data końcowa) |
| Energia aktywna | Energia aktywna | `active_energy` | tylko informacyjnie |
| Tkanka tłuszczowa | Tkanka tłuszczowa | `body_fat` | o ile waga ją zapisuje |
