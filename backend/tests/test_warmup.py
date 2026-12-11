from app.core.warmup import warmup_for


def ladder(steps):
    return [(s.kg, s.reps) for s in steps]


def test_przysiad_160_wedlug_zasad_planu():
    # Zasady planu: sztanga, 40% × 5, 55% × 3, 65% × 2, 75% × 1, 85% × 1.
    steps = warmup_for(160, "S")
    assert ladder(steps) == [(20, 8), (65, 5), (87.5, 3), (105, 2), (120, 1), (135, 1)]
    assert steps[0].plates == []  # pusta sztanga
    assert steps[1].plates == [20, 2.5]
    assert steps[5].plates == [25, 25, 5, 2.5]


def test_martwy_na_gryfie_mniej_powtorzen():
    assert ladder(warmup_for(200, "D"))[0] == (20, 5)


def test_talerze_bez_dwudziestekpiatek_i_z_zaciskami():
    steps = warmup_for(160, "S", collars=True, largest=20)
    # 87,5 kg z zaciskami: (87,5 − 20 − 5) / 2 = 31,25 kg na stronę.
    assert steps[2].plates == [20, 10, 1.25]


def test_lekki_ciezar_bez_powtorzonych_krokow():
    # 30 kg: 40%, 55% i 65% nie są cięższe od gryfu, zostają 75% = 22,5 i 85% = 25.
    assert ladder(warmup_for(30, "B")) == [(20, 8), (22.5, 1), (25, 1)]


def test_kroki_zawsze_ponizej_ciezaru_roboczego():
    for work in (22.5, 25, 42.5, 60, 101.25, 250):
        steps = warmup_for(work, "B")
        kgs = [s.kg for s in steps]
        assert kgs == sorted(set(kgs))
        assert all(kg < work for kg in kgs)


def test_zaciski_podnosza_krok_miedzy_gryfem_a_gryfem_z_zaciskami():
    # 55 kg: 40% = 22,5 kg, ale z zaciskami najlżejszy ciężar z talerzami to 25 kg.
    steps = warmup_for(55, "B", collars=True)
    assert ladder(steps)[:2] == [(20, 8), (25, 5)]


def test_pusty_gryf_bez_rozgrzewki():
    assert warmup_for(20, "B") == []
    assert warmup_for(15, "B") == []
