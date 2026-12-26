# BarbellOS

Dieta, trening siłowy i regeneracja w jednej aplikacji na iPhone'a. Projekt prywatny, budowany pod jeden cel: 600 kg w trójboju na Akademickich Mistrzostwach Polski 2027.

**Stan: używana na co dzień.** Wszystkie sześć etapów z planu jest zrobionych (dieta, AI w diecie, mikroskładniki, trening, Coach, regeneracja), do tego ciemny wygląd pod ekran OLED i pomiar techniki z wideo. Aplikacja działa jako PWA zainstalowana na ekranie głównym, z backendem na Render i bazą na Neon.

<p>
  <img src="docs/img/dzis.png" alt="Dziś: regeneracja, masa ciała i trening dnia" width="180">
  <img src="docs/img/dieta.png" alt="Dieta: kalorie i makroskładniki dnia" width="180">
  <img src="docs/img/trening.png" alt="Trening: tydzień planu i sesja dnia" width="180">
  <img src="docs/img/coach.png" alt="Coach: fakty tygodnia" width="180">
  <img src="docs/img/zdrowie.png" alt="Zdrowie: regeneracja, tętno, kroki, saturacja i kalorie z opaski" width="180">
</p>

<sub>Zrzuty pokazują dane demonstracyjne, nie prawdziwe dane właściciela.</sub>

## Co potrafi

**Dieta**
- Skan kodu kreskowego aparatem (Open Food Facts), wyszukiwarka własnej i dużej bazy; produkty z dużych sieci (Biedronka, Lidl, Kaufland) i ich marki własne są wyżej.
- Zdjęcie etykiety zamienia się w produkt, a zdjęcie albo opis posiłku w edytowalny szkic. AI proponuje, użytkownik zatwierdza.
- Cele kalorii i makroskładników, witaminy i minerały z tabel USDA, płyny, kofeina, suplementy, dania, widok tygodnia.

**Trening**
- Plan periodyzacji wczytany z pliku: serie, ciężary z maksów treningowych (TM), RPE, rozgrzewka, e1RM, oś sezonu, dobór podejść na zawody.
- Technika z wideo: model pozy (MediaPipe) na telefonie znajduje stawy, a serwer mierzy głębokość przysiadu, pauzę na ławie, zablokowanie w martwym ciągu i ścieżkę sztangi. Samo wideo nie opuszcza telefonu.

**Regeneracja i Coach**
- Sen, HRV, tętno spoczynkowe, kroki i masa ciała z Apple Health, dosyłane automatyzacją Skrótów.
- Wskaźnik regeneracji porównuje noc z własnymi średnimi; trend wagi i bilans energii.
- Coach składa fakty dnia i tygodnia z diety, treningu i regeneracji, a model językowy je komentuje.

**Bez zasięgu.** Zapisy zrobione offline czekają w trwałej kolejce na telefonie i wysyłają się po powrocie sieci, bez dublowania.

## Jak to działa

```
iPhone                                   Serwer
┌───────────────────────────┐   JSON    ┌──────────────────────────────────┐
│ PWA (React + TypeScript)  │◄─────────►│ FastAPI (Python)                 │
│ skan kodów, zdjęcia,      │           │  core/      obliczenia + testy   │
│ model pozy (MediaPipe),   │           │  services/  logika z bazą        │
│ kolejka zapisów offline   │           │  ai/        router Gemini/Claude │
└───────────────────────────┘           │  off/ fdc/  Open Food Facts,     │
┌───────────────────────────┐   POST    │             USDA FoodData Central│
│ Skróty: Apple Health      │──────────►│  Postgres                        │
│ (opaska, waga)            │           └──────────────────────────────────┘
└───────────────────────────┘
```

- **Liczby liczy kod, model językowy tylko je komentuje.** Kalorie, e1RM, trend wagi, wskaźnik regeneracji i pomiary z wideo to funkcje w `backend/app/core/` z testami. Żaden prompt nie prosi modelu o arytmetykę.
- **Serwer jest źródłem prawdy,** telefon trzyma kopię podręczną i trwałą kolejkę zapisów na czas bez zasięgu.
- **Każda wartość odżywcza ma źródło:** etykieta, tabele składu, szacunek albo wpis użytkownika. Brak danych to brak, nie zero.
- **Historia jest zamrożona:** wpis w dzienniku zapisuje wartości z chwili dodania, więc poprawka produktu nie zmienia przeszłości.

Pełna specyfikacja: [docs/DOKUMENTACJA.md](docs/DOKUMENTACJA.md). Uzasadnienie wyboru technologii: [docs/decisions/0001-stack.md](docs/decisions/0001-stack.md).

## Uruchomienie lokalne (Windows 11, PowerShell)

Wymagania: Python 3.12 lub nowszy (testowane na 3.13), Node.js 22, Docker Desktop (opcjonalnie).

```powershell
# 1. Konfiguracja
Copy-Item .env.example .env

# 2. Baza. Bez Dockera: ustaw w .env  DATABASE_URL=sqlite:///./barbellos.db  i pomiń ten krok
docker compose up -d db

# 3. Backend
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
alembic upgrade head
python -m app.tools.seed
python -m uvicorn app.main:app --reload
```

W drugim terminalu:

```powershell
cd web
npm install
npm run dev
```

Aplikacja: http://localhost:5173. Dokumentacja API: http://localhost:8000/api/docs.

Lokalnie logowanie jest pomijane, dopóki `APP_PASSWORD_HASH` w `.env` jest puste. Funkcje AI potrzebują klucza Gemini w `.env` (darmowy z AI Studio); bez niego reszta aplikacji działa. Plan treningowy zawiera osobiste maksy, więc nie ma go w repo: wgrywa się go z pliku w zakładce Trening (format w [docs/DOKUMENTACJA.md](docs/DOKUMENTACJA.md), rozdział 5.2). Na telefonie aplikacja wymaga HTTPS: wdrożenie na Render + Neon krok po kroku opisuje [docs/wdrozenie.md](docs/wdrozenie.md).

## Testy

```powershell
cd backend ; pytest -q ; ruff check . ; ruff format --check .
cd ..\web  ; npm run typecheck ; npm test ; npm run build
```

Backend ma ok. 600 testów, frontend ok. 150. Obliczenia treningowe są porównywane z wartościami policzonymi oryginalnym planem (601 pozycji, `backend/tests/fixtures/training_reference.json`).

## Struktura

| Katalog | Zawartość |
|---|---|
| `backend/app/core/` | Czysta logika z testami: trening, technika z wideo, wartości odżywcze, bilans energii, regeneracja, fakty Coacha |
| `backend/app/services/` | Logika, która potrzebuje bazy: uzupełnianie witamin, pomiary wagi, cel płynów, wywołania AI |
| `backend/app/api/` | Endpointy FastAPI |
| `backend/app/ai/` | Interfejs dostawców modeli, router zadań, prompty |
| `backend/app/off/`, `backend/app/fdc/` | Klienci Open Food Facts i USDA FoodData Central |
| `backend/app/db/` | Modele, migracje Alembic |
| `web/src/features/` | Ekrany: Dziś, Dieta, Trening, Coach, Zdrowie, Profil |
| `web/src/lib/` | API, kolejka offline, skaner kodów |
| `seed/` | Dane startowe |
| `shortcuts/` | Budowa skrótu wysyłającego dane z Apple Health |
| `docs/` | Dokumentacja, decyzje, kroki sprawdzenia etapów |

## Etapy

| Etap | Zakres | Stan |
|---|---|---|
| 0 | Próby ryzyka: skan w PWA, Apple Health przez Skróty, pokrycie Open Food Facts, zapis offline ([kroki](docs/etap-0.md)) | zrobione |
| 1 | Dziennik diety, zdjęcie etykiety ([kroki](docs/etap-1.md)) | zrobione |
| 2 | AI w diecie: zdjęcie posiłku, opis tekstowy, licznik kosztów ([kroki](docs/etap-2.md)) | zrobione |
| 3 | Regeneracja: import z Apple Health, trend wagi, wskaźnik regeneracji ([kroki](docs/etap-3.md)) | zrobione |
| 4 | Trening: przeniesienie planu i dziennika ([kroki](docs/etap-4.md)) | zrobione |
| 5 | Coach: podsumowanie dnia i tygodnia ([kroki](docs/etap-5.md)) | zrobione |
| 6 | Mikroskładniki: tabele USDA, szacunek AI, widok tygodnia ([kroki](docs/etap-6.md)) | zrobione |

Po etapach: wygląd „OLED” (czarne tło, menu boczne i pływająca kapsuła) i próba pomiaru techniki z wideo, opisane w dokumentacji (2.1 i 5.7).

## Praca z agentami

Kod powstaje z pomocą agentów (Claude Code, Antigravity). Zasady, których muszą przestrzegać, są w [AGENTS.md](AGENTS.md).

## Dane i źródła

- Produkty: [Open Food Facts](https://world.openfoodfacts.org) (licencja ODbL).
- Mikroskładniki produktów podstawowych: USDA FoodData Central (CC0).
- Wartości odniesienia: rozporządzenie UE 1169/2011.
- Model pozy: MediaPipe Pose Landmarker (Apache 2.0).

Aplikacja nie jest wyrobem medycznym i nie zastępuje lekarza, dietetyka ani trenera.
