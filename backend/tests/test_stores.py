"""Sklepy i marki w wyszukiwarce dużej bazy (12.12.2026, dokumentacja 4.8)."""

import uuid

from app.core.barcode import is_valid_ean
from app.core.search import Hit, order_hits
from app.core.stores import brand_variants, split_query, store_of
from app.off.client import parse_search, search_query

# ====================================================================== core


def test_store_from_shop_brand_or_private_label():
    assert store_of(["Pano"], []) == "Biedronka"  # marka własna
    assert store_of(["Milbona (Lidl)"], []) == "Lidl"
    assert store_of(["Piekarnia w sercu Lidla"], []) == "Lidl"  # odmiana nazwy sieci
    assert store_of(["Kaufland Classic"], []) == "Kaufland"
    assert store_of(["Chef Select"], []) == "Lidl"  # marka z dwóch słów
    assert store_of(["Bakersfield"], ["jmp-biedronka"]) == "Biedronka"  # wpisany sklep
    assert store_of(["Piątnica"], []) is None
    assert store_of(["Dinozaury"], []) is None  # „Dino” to sieć, „Dinozaury” nie
    assert store_of(["Select"], []) is None  # samo „Select” to nie „Chef Select”


def test_split_query_finds_brand_and_store():
    pano = split_query("chleb tostowy Pano", [])
    assert (pano.text, pano.brands, pano.store) == ("chleb tostowy", ("Pano",), None)
    lidl = split_query("jogurt lidl", [])
    assert (lidl.text, lidl.brands, lidl.store) == ("jogurt", (), "Lidl")
    # Marki z dziennika, bez polskich znaków i wielkości liter.
    own = split_query("skyr PIATNICA", ["Piątnica"])
    assert (own.text, own.brands) == ("skyr", ("Piątnica",))
    assert split_query("pierogi chef select", []).brands == ("Chef Select",)
    assert split_query("ser k-classic gouda", []).text == "ser gouda"
    # Bez marki zapytanie zostaje, krótka „marka” nie zjada słów.
    plain = split_query("masło extra", ["Ex"])
    assert (plain.text, plain.brands, plain.store) == ("masło extra", (), None)


def test_brand_variants_cover_spellings_in_the_base():
    assert brand_variants("Pano") == ["Pano", "pano", "PANO"]
    assert brand_variants("Kraina Wędlin") == [
        "Kraina Wędlin",
        "kraina wędlin",
        "KRAINA WĘDLIN",
        "kraina-wedlin",
    ]


def test_order_prefers_eaten_brands_polish_names_and_big_chains():
    hits = [
        Hit("Płatki owsiane", ("Carrefour",), "Carrefour", polish=False),  # popularny, obcy
        Hit("Płatki owsiane górskie", ("Melvit",)),
        Hit("Płatki owsiane błyskawiczne", ("Vitanella",), "Biedronka"),
        Hit("Płatki owsiane", ("Crownfield",), "Lidl"),
        Hit("Musli", ("Sante",)),  # bez słowa z zapytania: zawsze na koniec
        Hit("Flocons d'avoine", ("Carrefour",), "Carrefour", polish=False),  # też
    ]
    assert order_hits("płatki owsiane", hits) == [2, 3, 1, 0, 4, 5]
    # Marka z dziennika jest najwyżej, a sieć z zapytania przed innymi sieciami.
    assert order_hits("płatki owsiane", hits, ["MELVIT"]) == [1, 2, 3, 0, 4, 5]
    assert order_hits("płatki owsiane", hits, wanted_store="Lidl") == [3, 2, 1, 0, 4, 5]


def test_search_query_with_brand_filter():
    query = search_query("tost", "en:poland", ["Pano", "PANO"])
    assert query == 'tost brands:("xx:Pano" OR "xx:PANO") countries:"en:poland"'
    assert search_query("", None, ["Pano"]) == 'brands:("xx:Pano")'


def test_parse_search_reads_brands_stores_and_language():
    payload = {
        "hits": [
            {
                "code": "4056489061366",
                "product_name": "Tost maślany",
                "brands": ["xx:tastino", "xx:Lidl"],
                "stores": ["Lidl"],
                "lang": "pl",
            },
            {
                "code": "3560071583378",
                "product_name": "Pain de mie",
                "brands": "Carrefour",
                "lang": "fr",
            },
            {"code": "5900340017018", "product_name": "Tost Pszenny", "lang": "en"},
        ]
    }
    tost, pain, pano = parse_search(payload, is_valid_ean)
    assert (tost.brand, tost.brands, tost.stores, tost.polish) == (
        "tastino",
        ("tastino", "Lidl"),
        ("Lidl",),
        True,
    )
    assert pain.polish is False
    assert pano.polish is True  # polski kod kreskowy


# ====================================================================== API

PANO = {"code": "5900340017018", "product_name": "Tost Pszenny", "brands": ["xx:Pano"]}
CARREFOUR = {
    "code": "3560071583378",
    "product_name": "Chleb tostowy",
    "brands": ["xx:Carrefour"],
    "lang": "pl",
}
OSKROBA = {"code": "5900340003417", "product_name": "Chleb tostowy", "brands": ["xx:Oskroba"]}


def ean(first12: str) -> str:
    """Kod EAN-13 z poprawną cyfrą kontrolną."""
    total = sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(first12))
    return first12 + str(-total % 10)


def pano(n: int) -> dict:
    return {**PANO, "code": ean(f"590034001{n:03d}"), "product_name": f"Tost {n}"}


def test_brand_in_query_becomes_a_filter(logged_in, off_search):
    off_search.payload = {"hits": [pano(n) for n in range(5)]}
    hits = logged_in.get("/api/foods/search/off", params={"q": "tost pano"}).json()
    assert off_search.queries == ["tost"]  # wyników dość: bez drugiego zapytania
    assert off_search.brands == [("Pano", "pano", "PANO")]
    assert (hits[0]["name"], hits[0]["brand"], hits[0]["store"]) == ("Tost 0", "Pano", "Biedronka")


def test_brand_alone_when_the_name_finds_nothing(logged_in, off_search):
    # Pano nazywa chleb „Tost”, więc „chleb tostowy” z filtrem marki daje mało.
    wiejski = {**PANO, "code": ean("590034000123"), "product_name": "Chleb wiejski"}
    off_search.payloads = [{"hits": [wiejski]}, {"hits": [PANO, wiejski]}]
    hits = logged_in.get("/api/foods/search/off", params={"q": "chleb tostowy pano"}).json()
    assert off_search.queries == ["chleb tostowy", ""]
    assert [h["barcode"] for h in hits] == [wiejski["code"], PANO["code"]]  # bez powtórek


def test_store_in_query_lifts_its_products(logged_in, off_search):
    off_search.payload = {"hits": [OSKROBA, CARREFOUR, PANO]}
    hits = logged_in.get("/api/foods/search/off", params={"q": "chleb tostowy carrefour"}).json()
    assert off_search.queries == ["chleb tostowy"] and off_search.brands == [()]
    assert [h["brand"] for h in hits] == ["Carrefour", "Pano", "Oskroba"]


def test_eaten_brand_goes_first(logged_in, off_search):
    body = {"name": "Chleb tostowy", "brand": "Oskroba", "per_100": {"kcal": 250}}
    food = logged_in.put(f"/api/foods/custom/{uuid.uuid4()}", json=body).json()
    off_search.payload = {"hits": [CARREFOUR, PANO, OSKROBA]}
    before = logged_in.get("/api/foods/search/off", params={"q": "chleb tostowy"}).json()
    assert [h["brand"] for h in before] == ["Carrefour", "Pano", "Oskroba"]
    entry = {"date": "2026-12-01", "meal_slot": "breakfast", "food_id": food["id"], "amount": 60}
    assert logged_in.put(f"/api/diary/entries/{uuid.uuid4()}", json=entry).status_code == 200
    after = logged_in.get("/api/foods/search/off", params={"q": "chleb tostowy"}).json()
    assert [h["brand"] for h in after] == ["Oskroba", "Carrefour", "Pano"]
    # Marka z dziennika w zapytaniu też jest filtrem.
    logged_in.get("/api/foods/search/off", params={"q": "chleb oskroba"})
    assert off_search.brands[-1] == ("Oskroba", "oskroba", "OSKROBA")
