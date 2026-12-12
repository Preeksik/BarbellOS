"""Wyszukiwanie produktów we własnej bazie (etap 1, krok 5).

Baza jednego użytkownika ma setki, nie miliony produktów, więc dopasowanie jest liczone
w Pythonie. Działa tak samo na Postgresie i na SQLite i nie wymaga rozszerzeń.
Gdy baza urośnie (tabela `generic_foods` w etapie 6), wstępny filtr przejdzie na pg_trgm.
"""

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass

# Litery, których NFKD nie rozkłada na literę bazową i znak diakrytyczny.
_EXTRA_FOLD = str.maketrans({"ł": "l", "Ł": "l", "ß": "ss", "ø": "o", "æ": "ae"})
_WORD = re.compile(r"[0-9a-z]+")
MIN_QUERY = 2  # krótsze zapytanie pasowałoby do wszystkiego


def fold(text: str) -> str:
    """Małe litery bez polskich znaków: „Śmietanka ŁACIATA" -> „smietanka laciata"."""
    decomposed = unicodedata.normalize("NFKD", text.translate(_EXTRA_FOLD))
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).lower()


def words(text: str) -> list[str]:
    return _WORD.findall(fold(text))


@dataclass(frozen=True)
class Candidate:
    id: int
    name: str
    brand: str | None
    favorite: bool = False
    uses: int = 0  # ile razy produkt trafił do dziennika


def match_score(query: str, candidate: Candidate) -> float | None:
    """Ocena dopasowania albo None, gdy produkt nie pasuje.

    Każde słowo zapytania musi być początkiem któregoś słowa nazwy albo marki,
    więc „ser wiej" znajduje „Serek wiejski", a „ser" nie znajduje „deser".
    """
    query_words = words(query)
    if not query_words or len("".join(query_words)) < MIN_QUERY:
        return None
    name_words = words(candidate.name)
    brand_words = words(candidate.brand or "")
    score = 0.0
    for q in query_words:
        if any(w.startswith(q) for w in name_words):
            score += 2.0 if q in name_words else 1.5  # całe słowo wyżej niż początek
        elif any(w.startswith(q) for w in brand_words):
            score += 1.0
        else:
            return None
    if name_words and name_words[0].startswith(query_words[0]):
        score += 1.0  # nazwa zaczyna się od zapytania
    # Produkty znane z dziennika i ulubione wyżej: to je najczęściej wybierasz.
    score += min(candidate.uses, 20) * 0.05 + (0.5 if candidate.favorite else 0.0)
    return score


def rank(query: str, candidates: Iterable[Candidate], limit: int = 30) -> list[int]:
    """Identyfikatory pasujących produktów od najlepszego dopasowania."""
    scored = [
        (score, c.name.casefold(), c.id)
        for c in candidates
        if (score := match_score(query, c)) is not None
    ]
    scored.sort(key=lambda item: (-item[0], item[1], item[2]))
    return [food_id for _, _, food_id in scored[:limit]]


def _word_match(query_word: str, name_words: list[str]) -> bool:
    """Słowo zapytania pasuje do nazwy: zaczyna jej słowo albo (od 4 liter) jest jego
    rozwinięciem, więc „tostowy" pasuje do „Tost", a „papryka" do „Papryka"."""
    return any(
        w.startswith(query_word) or (len(w) >= 4 and query_word.startswith(w)) for w in name_words
    )


# Kolejność dużej bazy (12.12.2026): punkty dodają się, remis rozstrzyga popularność.
EATEN_BRAND = 4.0  # marka, którą już jadłeś (dziennik albo ulubione)
WANTED_STORE = 5.0  # sieć wpisana w zapytanie („jogurt lidl”)
POLISH = 2.0  # polska nazwa albo polski kod kreskowy: obca nazwa nic nie mówi na liście
CHAIN = 1.5  # produkt z dużej sieci (dyskonty i supermarkety, `core/stores.py`)


@dataclass(frozen=True)
class Hit:
    """Wynik z dużej bazy do ułożenia."""

    name: str
    brands: tuple[str, ...] = ()
    store: str | None = None  # sieć, z której jest produkt
    polish: bool = True


def order_hits(
    query: str,
    hits: Iterable[Hit],
    eaten_brands: Iterable[str] = (),
    wanted_store: str | None = None,
) -> list[int]:
    """Kolejność wyników z dużej bazy produktów: indeksy od najlepszego.

    Baza oddaje wyniki od najczęściej skanowanych w Polsce (24.11.2026) i ta kolejność
    rozstrzyga remisy. Na sam dół idą wyniki bez żadnego słowa zapytania w nazwie (baza
    dopasowała je po czymś innym). Wyżej (12.12.2026) są marki, które już jadłeś, sieć
    wpisana w zapytanie, polskie produkty i produkty z dużych sieci. Niczego nie odrzucamy;
    brak kalorii nie przesuwa, bo karta produktu pobiera pełne dane po kodzie kreskowym.
    """
    query_words = words(query)
    eaten = {" ".join(words(b)) for b in eaten_brands} - {""}
    scored = []
    for index, hit in enumerate(hits):
        name_words = words(hit.name)
        matched = any(_word_match(q, name_words) for q in query_words)
        score = 0.0
        if eaten & {" ".join(words(b)) for b in hit.brands}:
            score += EATEN_BRAND
        if wanted_store and hit.store == wanted_store:
            score += WANTED_STORE
        if hit.polish:
            score += POLISH
        if hit.store:
            score += CHAIN
        scored.append((bool(query_words) and not matched, -score, index))
    scored.sort()
    return [index for _, _, index in scored]
