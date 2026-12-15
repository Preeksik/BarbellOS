"""Katalog ćwiczeń siłowych do gotowych planów (etap 7, krok 2, 15.12.2026).

Każde ćwiczenie ma angielski klucz (z niego skorzysta też szkic planu z AI w kroku 3),
polską nazwę, partię z `core.progression.MUSCLE_GROUPS`, wzorzec ruchu, minimalny sprzęt,
kontuzje, przy których go unikamy, krok ciężaru i krótką wskazówkę techniczną.

Sprzęt to poziomy: `dumbbells_only` (hantle, ławka, masa ciała) < `home_barbell` (do tego
sztanga, stojaki i drążek) < `full_gym` (do tego maszyny i wyciągi). Ćwiczenie wymaga
najniższego poziomu, na którym da się je zrobić.
"""

from dataclasses import dataclass

from app.core.progression import MUSCLE_GROUPS

PATTERNS = (
    "squat",
    "hinge",
    "horizontal_push",
    "vertical_push",
    "horizontal_pull",
    "vertical_pull",
    "unilateral_leg",
    "isolation",
    "core",
)
EQUIPMENT = ("dumbbells_only", "home_barbell", "full_gym")  # od najskromniejszego
INJURIES = ("knees", "low_back", "shoulders", "elbows_wrists")


@dataclass(frozen=True)
class ExerciseDef:
    key: str
    name: str
    muscle_group: str
    pattern: str
    equipment: str
    avoid_injuries: frozenset[str]
    increment_kg: float
    is_compound: bool
    cue: str


def equipment_allows(have: str, needs: str) -> bool:
    """Czy sprzęt użytkownika (`have`) wystarcza na ćwiczenie wymagające `needs`."""
    return EQUIPMENT.index(needs) <= EQUIPMENT.index(have)


def is_allowed(exercise: ExerciseDef, equipment: str, injuries: frozenset[str] | set[str]) -> bool:
    return equipment_allows(equipment, exercise.equipment) and not (
        exercise.avoid_injuries & frozenset(injuries)
    )


def _ex(
    key: str,
    name: str,
    group: str,
    pattern: str,
    equipment: str,
    avoid: tuple[str, ...],
    increment: float,
    compound: bool,
    cue: str,
) -> ExerciseDef:
    return ExerciseDef(
        key, name, group, pattern, equipment, frozenset(avoid), increment, compound, cue
    )


DB, BB, GYM = EQUIPMENT
KN, LB, SH, EW = INJURIES
SQ, HI, HPU, VPU, HPL, VPL, UL, ISO, CO = PATTERNS

# fmt: off
CATALOG: tuple[ExerciseDef, ...] = (
    # --- czworogłowe: przysiady
    _ex("barbell_back_squat", "Przysiad ze sztangą", "quads", SQ, BB, (KN, LB), 2.5, True,
        "Stopy na szerokość bioder, kolana idą nad palcami, zejdź co najmniej do równoległej."),
    _ex("front_squat", "Przysiad przedni", "quads", SQ, BB, (KN, EW), 2.5, True,
        "Łokcie wysoko, tułów pionowo, sztanga leży na przednich aktonach barków."),
    _ex("box_squat", "Przysiad do skrzyni", "quads", SQ, BB, (LB,), 2.5, True,
        "Usiądź na skrzyni bez rozluźniania brzucha, wstań przez pięty."),
    _ex("hack_squat", "Hack przysiad na maszynie", "quads", SQ, GYM, (KN,), 2.5, True,
        "Plecy przyklejone do oparcia, schodź powoli, nie blokuj kolan na górze."),
    _ex("leg_press", "Wypychanie nóg na suwnicy", "quads", SQ, GYM, (KN,), 2.5, True,
        "Lędźwie przy oparciu przez cały ruch, kolana w linii stóp."),
    _ex("smith_squat", "Przysiad na maszynie Smitha", "quads", SQ, GYM, (KN,), 2.5, True,
        "Stopy lekko przed sztangą, kontrolowane zejście, pełny zakres."),
    _ex("goblet_squat", "Przysiad goblet", "quads", SQ, DB, (KN,), 2.0, True,
        "Hantla przy mostku, łokcie między kolanami, tułów wyprostowany."),
    _ex("leg_extension", "Wyprosty nóg na maszynie", "quads", ISO, GYM, (KN,), 2.5, False,
        "Zatrzymaj ruch na sekundę na górze, opuszczaj wolno."),
    # --- czworogłowe: jednonóż
    _ex("bulgarian_split_squat", "Przysiad bułgarski z hantlami", "quads", UL, DB,
        (KN,), 2.0, True, "Tylna stopa na ławce, przednie kolano nad stopą, schodź pionowo."),
    _ex("db_reverse_lunge", "Wykroki w tył z hantlami", "quads", UL, DB, (KN,), 2.0,
        True, "Krok w tył, tylne kolano prawie dotyka podłogi, odepchnij się przednią nogą."),
    _ex("db_step_up", "Wejścia na skrzynię z hantlami", "quads", UL, DB, (KN,), 2.0,
        True, "Cała stopa na skrzyni, wstawaj nogą na górze, bez odbicia z dolnej."),
    _ex("barbell_lunge", "Wykroki ze sztangą", "quads", UL, BB, (KN, LB), 2.5, True,
        "Tułów pionowo, krok na tyle długi, by przednia goleń była prawie pionowa."),
    # --- tylna taśma: zawiasy
    _ex("deadlift", "Martwy ciąg", "back", HI, BB, (LB,), 2.5, True,
        "Sztanga przy goleniach, plecy neutralnie, pchaj podłogę nogami."),
    _ex("trap_bar_deadlift", "Martwy ciąg na sztandze heksagonalnej", "glutes", HI, GYM, (LB,),
        2.5, True, "Stań w środku ramy, biodra niżej niż w klasycznym, wstań jednym ruchem."),
    _ex("romanian_deadlift", "Martwy ciąg rumuński ze sztangą", "hamstrings", HI, BB, (LB,),
        2.5, True, "Biodra do tyłu, kolana lekko ugięte, sztanga sunie po udach."),
    _ex("db_romanian_deadlift", "Martwy ciąg rumuński z hantlami", "hamstrings", HI, DB, (LB,),
        2.0, True, "Hantle przy udach, biodra do tyłu do czucia rozciągnięcia z tyłu uda."),
    _ex("good_morning", "Skłony ze sztangą na karku", "hamstrings", HI, BB, (LB,), 2.5, True,
        "Lekki ciężar, biodra do tyłu, plecy proste przez cały ruch."),
    _ex("db_single_leg_rdl", "Martwy ciąg jednonóż z hantlą", "hamstrings", UL, DB, (),
        2.0, True, "Biodra równo, tylna noga w linii z tułowiem, ruch powolny."),
    _ex("hip_thrust", "Hip thrust ze sztangą", "glutes", HI, BB, (), 2.5, True,
        "Łopatki na ławce, broda przy mostku, na górze napnij pośladki bez wyginania lędźwi."),
    _ex("db_hip_thrust", "Hip thrust z hantlą", "glutes", HI, DB, (), 2.0, True,
        "Hantla na biodrach, pięty pod kolanami, sekunda zatrzymania na górze."),
    _ex("glute_bridge", "Most biodrowy jednonóż", "glutes", HI, DB, (), 1.0, False,
        "Pięta blisko pośladka, unoś biodra, miednica się nie przechyla."),
    _ex("cable_pull_through", "Przeciąganie liny między nogami na wyciągu", "glutes", HI, GYM,
        (), 2.5, False, "Biodra do tyłu, ręce tylko trzymają linę, ruch z pośladków."),
    _ex("back_extension", "Wyprosty tułowia na ławce rzymskiej", "hamstrings", HI, GYM, (LB,),
        2.5, False, "Ruch z bioder, na górze tułów w linii z nogami, bez przeprostu."),
    _ex("hip_abduction_machine", "Odwodzenie nóg na maszynie", "glutes", ISO, GYM, (), 2.5,
        False, "Tułów lekko pochylony, rozsuwaj kolana płynnie, wracaj powoli."),
    _ex("lying_leg_curl", "Uginanie nóg leżąc na maszynie", "hamstrings", ISO, GYM, (), 2.5,
        False, "Biodra przyciśnięte do ławki, opuszczaj wolniej niż podnosisz."),
    _ex("seated_leg_curl", "Uginanie nóg siedząc na maszynie", "hamstrings", ISO, GYM, (),
        2.5, False, "Wałek nad kostkami, pełne ugięcie i kontrolowany powrót."),
    _ex("nordic_curl", "Nordic curl z asekuracją", "hamstrings", ISO, DB, (KN,), 1.0, False,
        "Pięty zablokowane, opadaj jak najwolniej, pomagaj sobie rękami na dole."),
    # --- łydki
    _ex("standing_calf_raise", "Wspięcia na palce stojąc na maszynie", "calves", ISO, GYM,
        (), 2.5, False, "Pełne rozciągnięcie na dole, sekunda na górze."),
    _ex("seated_calf_raise", "Wspięcia na palce siedząc", "calves", ISO, GYM, (), 2.5, False,
        "Kolana pod wałkiem, pełny zakres, bez odbijania."),
    _ex("db_calf_raise", "Wspięcia na palce z hantlą", "calves", ISO, DB, (), 2.0, False,
        "Przód stopy na podwyższeniu, druga ręka podtrzymuje równowagę."),
    # --- klatka
    _ex("bench_press", "Wyciskanie sztangi leżąc", "chest", HPU, BB, (SH,), 2.5, True,
        "Łopatki ściągnięte, stopy w podłodze, sztanga dotyka dolnej części mostka."),
    _ex("incline_bench_press", "Wyciskanie sztangi na ławce skośnej", "chest", HPU, BB,
        (SH,), 2.5, True, "Ławka na 30°, łokcie pod kątem ok. 45° do tułowia."),
    _ex("db_bench_press", "Wyciskanie hantli leżąc", "chest", HPU, DB, (SH,), 2.0, True,
        "Hantle schodzą do linii klatki, łopatki przyklejone do ławki."),
    _ex("db_incline_press", "Wyciskanie hantli na ławce skośnej", "chest", HPU, DB,
        (SH,), 2.0, True, "Ławka na 30°, hantle prowadzone nad górną częścią klatki."),
    _ex("db_floor_press", "Wyciskanie hantli z podłogi neutralnym chwytem", "chest",
        HPU, DB, (), 2.0, True,
        "Łokcie zatrzymują się na podłodze, dłonie zwrócone do siebie."),
    _ex("machine_chest_press", "Wyciskanie na maszynie siedząc", "chest", HPU, GYM, (),
        2.5, True, "Uchwyty na wysokości środka klatki, łopatki przy oparciu."),
    _ex("push_up", "Pompki", "chest", HPU, DB, (EW,), 1.0, True,
        "Ciało w linii, łokcie ok. 45° od tułowia, klatka prawie dotyka podłogi."),
    _ex("dips", "Pompki na poręczach", "chest", HPU, GYM, (SH, EW), 2.5, True,
        "Lekkie pochylenie do przodu, schodź do kąta prostego w łokciach."),
    _ex("pec_deck", "Rozpiętki na maszynie", "chest", ISO, GYM, (), 2.5, False,
        "Łokcie lekko ugięte, zbliżaj ręce przed sobą bez szarpania."),
    _ex("cable_fly", "Rozpiętki na wyciągu", "chest", ISO, GYM, (SH,), 2.5, False,
        "Krok w przód, ręce prowadź łukiem, bez prostowania łokci."),
    _ex("db_fly", "Rozpiętki z hantlami", "chest", ISO, DB, (SH,), 1.0, False,
        "Mały zakres na dole, łokcie lekko ugięte, hantle łukiem nad klatkę."),
    # --- barki
    _ex("overhead_press", "Wyciskanie żołnierskie stojąc", "shoulders", VPU, BB, (SH, LB),
        2.5, True, "Pośladki i brzuch napięte, sztanga po prostej, głowa przechodzi pod nią."),
    _ex("db_shoulder_press", "Wyciskanie hantli nad głowę siedząc", "shoulders", VPU, DB,
        (SH,), 2.0, True, "Oparcie lekko odchylone, hantle schodzą do wysokości uszu."),
    _ex("machine_shoulder_press", "Wyciskanie nad głowę na maszynie", "shoulders", VPU,
        GYM, (SH,), 2.5, True, "Plecy przy oparciu, uchwyty startują na wysokości brody."),
    _ex("landmine_press", "Wyciskanie landmine jednorącz", "shoulders", VPU, BB, (), 2.5,
        True, "Koniec sztangi w rogu, pchaj w górę i do przodu, łopatka swobodnie się porusza."),
    _ex("db_lateral_raise", "Unoszenie hantli bokiem", "shoulders", ISO, DB, (), 1.0, False,
        "Łokcie prowadzą ruch do wysokości barków, bez bujania tułowiem."),
    _ex("cable_lateral_raise", "Unoszenie ramienia bokiem na wyciągu", "shoulders", ISO, GYM,
        (), 1.0, False, "Linka zza ciała, ręka idzie łukiem do wysokości barku."),
    _ex("face_pull", "Face pull na wyciągu", "shoulders", ISO, GYM, (), 2.5, False,
        "Linka do wysokości oczu, łokcie wysoko, na końcu kciuki do tyłu."),
    _ex("reverse_pec_deck", "Odwrotne rozpiętki na maszynie", "shoulders", ISO, GYM, (), 2.5,
        False, "Ręce prawie proste, rozsuwaj je łukiem, łopatki pracują na końcu."),
    _ex("rear_delt_fly", "Odwrotne rozpiętki z hantlami", "shoulders", ISO, DB, (), 1.0,
        False, "Tułów w opadzie, małe hantle, ruch z tyłu barków, nie z pleców."),
    # --- plecy: przyciąganie poziome
    _ex("barbell_row", "Wiosłowanie sztangą w opadzie", "back", HPL, BB, (LB,), 2.5,
        True, "Tułów ok. 45°, sztanga do pępka, bez szarpania biodrami."),
    _ex("seated_cable_row", "Przyciąganie linki wyciągu siedząc", "back", HPL, GYM, (),
        2.5, True, "Klatka wysoko, łokcie przy tułowiu, ściągnij łopatki na końcu ruchu."),
    _ex("chest_supported_row", "Wiosłowanie hantlami na ławce skośnej przodem", "back",
        HPL, DB, (), 2.0, True,
        "Klatka na oparciu, przyciągaj hantle do bioder, bez odrywania tułowia."),
    _ex("db_row", "Wiosłowanie hantlą jednorącz", "back", HPL, DB, (), 2.0, True,
        "Kolano i ręka na ławce, hantla do biodra, plecy równolegle do podłogi."),
    _ex("machine_row", "Wiosłowanie na maszynie z podparciem klatki", "back", HPL, GYM,
        (), 2.5, True, "Klatka na podparciu, pełne wyprostowanie rąk i mocne ściągnięcie łopatek."),
    _ex("inverted_row", "Wiosłowanie australijskie pod drążkiem", "back", HPL, BB, (),
        1.0, True, "Ciało w linii, klatka do drążka, im bardziej poziomo, tym trudniej."),
    # --- plecy: przyciąganie pionowe
    _ex("lat_pulldown", "Ściąganie drążka wyciągu górnego", "back", VPL, GYM, (), 2.5,
        True, "Drążek do górnej części klatki, łokcie w dół i do tyłu, bez odchylania."),
    _ex("neutral_pulldown", "Ściąganie wyciągu górnego neutralnym chwytem", "back", VPL,
        GYM, (), 2.5, True, "Dłonie zwrócone do siebie, łokcie przy tułowiu."),
    _ex("pull_up", "Podciąganie na drążku nachwytem", "back", VPL, BB, (SH,), 2.5, True,
        "Pełny zwis na dole, broda nad drążek, bez bujania."),
    _ex("chin_up", "Podciąganie podchwytem", "back", VPL, BB, (EW,), 2.5, True,
        "Dłonie na szerokość barków, klatka do drążka, opuszczaj wolno."),
    _ex("assisted_pull_up", "Podciąganie na maszynie z odciążeniem", "back", VPL, GYM, (),
        2.5, True, "Mniej odciążenia, gdy zrobisz górną granicę powtórzeń."),
    _ex("db_pullover", "Przenoszenie hantli za głowę", "back", VPL, DB, (SH,), 2.0, False,
        "Łokcie lekko ugięte, hantla za głowę do czucia rozciągnięcia najszerszych."),
    _ex("straight_arm_pulldown", "Ściąganie wyciągu prostymi rękami", "back", ISO, GYM, (),
        2.5, False, "Ręce prawie proste, drążek łukiem do ud, tułów nieruchomo."),
    # --- biceps
    _ex("db_curl", "Uginanie ramion z hantlami", "biceps", ISO, DB, (), 1.0, False,
        "Łokcie przy tułowiu, supinacja w górze, opuszczanie dwa razy wolniej."),
    _ex("barbell_curl", "Uginanie ramion ze sztangą", "biceps", ISO, BB, (EW,), 2.5, False,
        "Łokcie nieruchomo, bez odchylania tułowia."),
    _ex("hammer_curl", "Uginanie młotkowe", "biceps", ISO, DB, (), 1.0, False,
        "Kciuki w górę, ruch tylko w łokciu."),
    _ex("cable_curl", "Uginanie ramion na wyciągu", "biceps", ISO, GYM, (), 2.5, False,
        "Stałe napięcie, łokcie nie wędrują do przodu."),
    _ex("incline_db_curl", "Uginanie hantli na ławce skośnej", "biceps", ISO, DB, (), 1.0,
        False, "Ręce zwisają za tułowiem, pełne rozciągnięcie na dole."),
    _ex("preacher_curl", "Uginanie ramion na modlitewniku", "biceps", ISO, GYM, (EW,), 2.5,
        False, "Pacha przy oparciu, nie prostuj łokcia gwałtownie na dole."),
    # --- triceps
    _ex("triceps_pushdown", "Prostowanie ramion na wyciągu", "triceps", ISO, GYM, (), 2.5,
        False, "Łokcie przy tułowiu, pełny wyprost na dole."),
    _ex("overhead_cable_extension", "Prostowanie ramion nad głową na wyciągu", "triceps", ISO,
        GYM, (SH,), 2.5, False, "Łokcie skierowane w przód, pełne rozciągnięcie za głową."),
    _ex("skull_crusher", "Wyciskanie francuskie leżąc", "triceps", ISO, BB, (EW,), 2.5, False,
        "Sztanga schodzi za czoło, łokcie nie rozjeżdżają się na boki."),
    _ex("close_grip_bench", "Wyciskanie sztangi wąsko", "triceps", HPU, BB, (SH, EW),
        2.5, True, "Dłonie na szerokość barków, łokcie blisko tułowia."),
    _ex("db_overhead_extension", "Prostowanie ramion z hantlą nad głową", "triceps", ISO, DB,
        (SH, EW), 1.0, False, "Łokcie wąsko, hantla schodzi za głowę."),
    _ex("db_kickback", "Prostowanie ramienia w opadzie z hantlą", "triceps", ISO, DB, (), 1.0,
        False, "Ramię równolegle do tułowia, ruch tylko w łokciu."),
    _ex("close_grip_push_up", "Pompki wąskie", "triceps", HPU, DB, (EW,), 1.0, True,
        "Dłonie pod barkami, łokcie przy tułowiu."),
    # --- brzuch i stabilizacja
    _ex("plank", "Deska", CO, CO, DB, (), 1.0, False,
        "Pośladki i brzuch napięte, ciało w jednej linii, oddychaj spokojnie."),
    _ex("side_plank", "Deska bokiem", CO, CO, DB, (), 1.0, False,
        "Łokieć pod barkiem, biodra wysoko, ciało w linii."),
    _ex("dead_bug", "Dead bug", CO, CO, DB, (), 1.0, False,
        "Lędźwie przyklejone do podłogi, prostuj przeciwną rękę i nogę powoli."),
    _ex("farmer_carry", "Spacer farmera z hantlami", CO, CO, DB, (), 2.0, False,
        "Wysoka postawa, barki w dół, krótkie równe kroki."),
    _ex("cable_crunch", "Spięcia brzucha na wyciągu", CO, CO, GYM, (), 2.5, False,
        "Biodra nieruchomo, zwijaj tułów żebrami do miednicy."),
    _ex("pallof_press", "Pallof press na wyciągu", CO, CO, GYM, (), 2.5, False,
        "Bokiem do wyciągu, wypychaj ręce przed siebie bez skręcania tułowia."),
    _ex("hanging_knee_raise", "Unoszenie kolan w zwisie", CO, CO, BB, (SH,), 1.0, False,
        "Bez bujania, podwiń miednicę na górze."),
)
# fmt: on

BY_KEY: dict[str, ExerciseDef] = {e.key: e for e in CATALOG}


def catalog_errors() -> list[str]:
    """Spójność katalogu: unikalne klucze i nazwy, znane partie, wzorce, sprzęt i kontuzje."""
    errors = []
    if len(BY_KEY) != len(CATALOG):
        errors.append("Powtórzony klucz ćwiczenia.")
    if len({e.name for e in CATALOG}) != len(CATALOG):
        errors.append("Powtórzona nazwa ćwiczenia.")
    for e in CATALOG:
        if e.muscle_group not in MUSCLE_GROUPS:
            errors.append(f"{e.key}: nieznana partia {e.muscle_group}.")
        if e.pattern not in PATTERNS:
            errors.append(f"{e.key}: nieznany wzorzec {e.pattern}.")
        if e.equipment not in EQUIPMENT:
            errors.append(f"{e.key}: nieznany sprzęt {e.equipment}.")
        if not e.avoid_injuries <= set(INJURIES):
            errors.append(f"{e.key}: nieznana kontuzja.")
        if e.increment_kg <= 0 or not e.cue:
            errors.append(f"{e.key}: brak kroku ciężaru albo wskazówki.")
    return errors
