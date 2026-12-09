from app.core.warmup import warmup_for


def ladder(steps):
    return [(s.kg, s.reps) for s in steps]


def test_przysiad_160_od_gryfu_do_92_procent():
    steps = warmup_for(160, "S")
    assert ladder(steps) == [(20, 8), (80, 5), (112.5, 3), (135, 2), (147.5, 1)]
    assert steps[0].plates == []  # pusta sztanga
    assert steps[1].plates == [25, 5]
    assert steps[4].plates == [25, 25, 10, 2.5, 1.25]


def test_martwy_na_gryfie_mniej_powtorzen():
    assert ladder(warmup_for(200, "D"))[0] == (20, 5)


def test_talerze_bez_dwudziestekpiatek_i_z_zaciskami():
    steps = warmup_for(160, "S", collars=True, largest=20)
    # 80 kg z zaciskami: (80 − 20 − 5) / 2 = 27,5 kg na stronę.
    assert steps[1].plates == [20, 5, 2.5]


def test_lekki_ciezar_bez_powtorzonych_krokow():
    # 30 kg: 50% = 15 i 70% = 21 → 20 nie są cięższe od gryfu, zostają 25 i 27,5.
    assert ladder(warmup_for(30, "B")) == [(20, 8), (25, 2), (27.5, 1)]


def test_kroki_zawsze_ponizej_ciezaru_roboczego():
    for work in (22.5, 25, 42.5, 60, 101.25, 250):
        steps = warmup_for(work, "B")
        kgs = [s.kg for s in steps]
        assert kgs == sorted(set(kgs))
        assert all(kg < work for kg in kgs)


def test_zaciski_podnosza_krok_miedzy_gryfem_a_gryfem_z_zaciskami():
    # 45 kg: 50% = 22,5 kg, ale z zaciskami najlżejszy ciężar z talerzami to 25 kg.
    steps = warmup_for(45, "B", collars=True)
    assert ladder(steps)[:2] == [(20, 8), (25, 5)]


def test_pusty_gryf_bez_rozgrzewki():
    assert warmup_for(20, "B") == []
    assert warmup_for(15, "B") == []
