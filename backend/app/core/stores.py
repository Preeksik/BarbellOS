"""Sklepy i marki w wyszukiwarce dużej bazy produktów (12.12.2026, dokumentacja 4.8).

Aplikacja jest na razie dla jednej osoby, która kupuje głównie w polskich dyskontach
i supermarketach, więc ich produkty idą wyżej. Marka mówi o makro więcej niż nazwa:
„chleb tostowy” z Biedronki (Pano) i z Lidla to inne wartości, dlatego marka wpisana
w zapytanie zawęża wyszukiwanie, a marki, które już jadłeś, idą najwyżej.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from app.core.search import words

# Duże sieci w Polsce: słowo (bez polskich znaków) -> nazwa do wyświetlenia.
STORES: dict[str, str] = {
    "biedronka": "Biedronka",
    "lidl": "Lidl",
    "kaufland": "Kaufland",
    "auchan": "Auchan",
    "carrefour": "Carrefour",
    "aldi": "Aldi",
    "netto": "Netto",
    "dino": "Dino",
    "zabka": "Żabka",
    "stokrotka": "Stokrotka",
    "lewiatan": "Lewiatan",
    "polomarket": "Polomarket",
    "intermarche": "Intermarché",
    "selgros": "Selgros",
}

# [ZAŁOŻENIE] Marki własne sieci znane z półek (lista do uzupełniania). Produkty marek
# własnych w bazie często nie mają wpisanego sklepu, a marka mówi, skąd są.
PRIVATE_LABELS: dict[str, str] = {
    **dict.fromkeys(
        (
            "Pano",
            "Vitanella",
            "Fruvita",
            "Go Active",
            "Marinero",
            "Kraina Wędlin",
            "Mleczna Dolina",
            "Bakersfield",
            "Magnetic",
            "Tolonis",
        ),
        "Biedronka",
    ),
    **dict.fromkeys(
        (
            "Pilos",
            "Milbona",
            "Pikok",
            "Chef Select",
            "Crownfield",
            "Freeway",
            "Solevita",
            "Snack Day",
            "Vitasia",
            "Alesto",
            "Fin Carré",
            "Belbake",
            "Baresa",
            "Combino",
            "Rivercote",
            "Deluxe",
            "Kania",
            "Nixe",
            "Favorina",
            "Dulano",
            "Bellarom",
            "Tastino",
            "Vemondo",
            "Italiamo",
            "Golden Seafood",
            "Trattoria Alfredo",
            "Piekarnia w sercu Lidla",
        ),
        "Lidl",
    ),
    **dict.fromkeys(
        ("K-Classic", "Kaufland Classic", "K-Bio", "K-Favourites", "K-Take it Veggie", "K-Free"),
        "Kaufland",
    ),
    **dict.fromkeys(
        ("Carrefour Classic", "Carrefour Bio", "Carrefour Extra", "Simpl"), "Carrefour"
    ),
    **dict.fromkeys(("Milsani", "Gut Bio", "Moser Roth"), "Aldi"),
}

MIN_BRAND_LETTERS = 3  # krótsze „marki” (np. „K”) pasowałyby do zwykłych słów
STORE_SUFFIX = 2  # odmiana nazwy sieci: „Lidla”, „Biedronki”


def _contains(haystack: Sequence[str], needle: Sequence[str]) -> bool:
    """Czy słowa `needle` stoją obok siebie w `haystack`."""
    n = len(needle)
    return n > 0 and any(list(haystack[i : i + n]) == list(needle) for i in range(len(haystack)))


def _store_word(word: str) -> str | None:
    for key, name in STORES.items():
        if word == key or (word.startswith(key) and len(word) - len(key) <= STORE_SUFFIX):
            return name
    return None


_LABEL_WORDS = [(words(label), store) for label, store in PRIVATE_LABELS.items()]


def store_of(brands: Iterable[str], stores: Iterable[str]) -> str | None:
    """Sieć, z której jest produkt: wpisany sklep, nazwa sieci w marce albo marka własna."""
    for text in [*stores, *brands]:
        for word in words(text):
            if name := _store_word(word):
                return name
    for brand in brands:
        brand_words = words(brand)
        for label_words, store in _LABEL_WORDS:
            if _contains(brand_words, label_words):
                return store
    return None


def brand_key(brand: str) -> str:
    """Marka do porównań: „Mlekovita”, „MLEKOVITA” i „mlekovita” to ta sama."""
    return " ".join(words(brand))


@dataclass(frozen=True)
class BrandQuery:
    text: str  # reszta zapytania do wyszukiwania po nazwie
    brands: tuple[str, ...]  # marki z zapytania (filtr marki w bazie)
    store: str | None  # sieć z zapytania („jogurt lidl”): wyżej na liście, bez filtra


def split_query(query: str, known_brands: Iterable[str]) -> BrandQuery:
    """Rozpoznaje w zapytaniu markę i sieć.

    Baza szuka słów w nazwie, a nie w marce, więc „chleb tostowy pano” nie daje nic.
    Marka idzie do osobnego filtra. Sieć nie zawęża (produkty marek własnych mają
    w marce co innego, np. Milbona z Lidla), tylko podnosi wyniki z tej sieci.
    """
    tokens = query.split()
    flat = [(t, w) for t, token in enumerate(tokens) for w in words(token)]
    flat_words = [w for _, w in flat]
    candidates = sorted(
        {brand_key(b): b for b in [*PRIVATE_LABELS, *known_brands] if brand_key(b)}.items(),
        key=lambda item: -len(item[0].split()),  # najpierw marki z kilku słów
    )
    used = [False] * len(flat)
    brands: list[str] = []
    for key, brand in candidates:
        parts = key.split()
        if len(key.replace(" ", "")) < MIN_BRAND_LETTERS:
            continue
        for i in range(len(flat) - len(parts) + 1):
            if not any(used[i : i + len(parts)]) and flat_words[i : i + len(parts)] == parts:
                used[i : i + len(parts)] = [True] * len(parts)
                brands.append(brand)
                break
    store = None
    for i, word in enumerate(flat_words):
        if not used[i] and (name := _store_word(word)):
            store, used[i] = name, True
            break
    dropped = {flat[i][0] for i, u in enumerate(used) if u}
    text = " ".join(token for t, token in enumerate(tokens) if t not in dropped)
    return BrandQuery(text, tuple(brands), store)


def brand_variants(brand: str) -> list[str]:
    """Zapisy marki w bazie (wielkość liter różni się między produktami: „Pano”, „PANO”)."""
    slug = "-".join(words(brand))
    out = []
    for variant in (brand, brand.lower(), brand.upper(), brand.title(), slug):
        if variant and variant not in out:
            out.append(variant)
    return out
