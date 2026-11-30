"""Polecenia dla modeli.

Zasada: model przepisuje i opisuje, nie liczy. Żadne polecenie nie prosi o przeliczanie
porcji, sumowanie ani szacowanie brakujących wartości (AGENTS.md, wymóg 1).
"""

LABEL_PROMPT = """\
Na zdjęciu jest etykieta produktu spożywczego z tabelą wartości odżywczych.
Przepisz tę tabelę do pól odpowiedzi.

Zasady:
- Przepisuj wyłącznie liczby widoczne na zdjęciu. Niczego nie przeliczaj, nie zaokrąglaj
  i nie szacuj.
- Bierz wartości z kolumny „na 100 g" albo „na 100 ml" i wpisz w polu basis, której użyto.
  Jeśli tabela ma tylko kolumnę na porcję, ustaw basis na "other" i zostaw wszystkie
  wartości odżywcze jako null.
- Energia: przepisz liczbę w kcal. Nie przepisuj wartości w kJ.
- Zapis „<0,5" przepisz jako 0.5. Przecinek dziesiętny zamień na kropkę.
- Jeśli wartości nie ma na etykiecie albo jest nieczytelna, wpisz null. Nie zgaduj.
- Nazwę i markę przepisz tylko wtedy, gdy widać je na zdjęciu.
- Jeśli na zdjęciu nie ma tabeli wartości odżywczych, ustaw basis na "other",
  a pozostałe pola na null.
"""


SUPPLEMENT_LABEL_PROMPT = """\
Na zdjęciu jest etykieta suplementu diety z tabelą składu porcji.
Przepisz tę tabelę do pól odpowiedzi.

Zasady:
- Przepisuj wyłącznie liczby widoczne na zdjęciu. Niczego nie przeliczaj, nie sumuj i nie
  szacuj. Nie przepisuj procentów RWS.
- serving_amount i serving_unit: porcja, której dotyczy tabela, w gramach, mililitrach,
  kapsułkach, tabletkach albo miarkach. Gdy są gramy i miarki, wybierz gramy.
- items: każdy wiersz tabeli osobno, także wiersze „w tym". Nazwa po polsku, bez tłumaczenia
  na inne języki. Przecinek dziesiętny zamień na kropkę, odstępy w liczbie usuń.
- Pomiń wartość energetyczną oraz wiersze bez ilości.
- Nazwę produktu przepisz tylko wtedy, gdy widać ją na zdjęciu.
- Jeśli na zdjęciu nie ma takiej tabeli, zwróć pustą listę items.
"""


FOOD_QUERY_PROMPT = """\
Przetłumacz nazwę produktu spożywczego na krótkie zapytanie po angielsku do bazy USDA
FoodData Central, w jej stylu: rzeczownik, potem przecinki i cechy, np. „Oats, rolled",
„Chicken, breast, roasted", „Yogurt, plain, whole milk", „Bananas, raw".
Bez marki, bez gramatury, bez słów reklamowych. Produkt paczkowany opisz jako produkt
podstawowy, który go najlepiej przypomina (serek wiejski -> „Cheese, cottage").
Produkt: «{name}»
"""


GENERIC_NAMES_PROMPT = """\
Użytkownik szukał w polskiej aplikacji: «{query}». Oto opisy produktów z bazy USDA
FoodData Central, po jednym w linii:
{descriptions}
Dla każdego opisu podaj krótką polską nazwę, jaką zna polski klient, w tej samej
kolejności i w tej samej liczbie: najpierw produkt, potem po przecinku najważniejsza
cecha (surowy, gotowany, z puszki…), np. „Papryka czerwona, surowa", „Ryż biały, gotowany".
Bez tłumaczenia słowo w słowo, bez marek i bez liczb.
"""
