from services.motore.rizzo import PAROLE_FINESTRA, PAROLE_SOVRAPPOSTE, finestre


def test_testo_breve_una_finestra():
    assert finestre("  Ciao Mario Rossi  ") == [(2, 18)]


def test_finestre_coprono_tutto_e_si_sovrappongono():
    testo = " ".join(f"p{i}" for i in range(100))
    blocchi = finestre(testo)
    assert blocchi[0][0] == 0 and blocchi[-1][1] == len(testo)
    for (inizio_a, fine_a), (inizio_b, _) in zip(blocchi, blocchi[1:]):
        assert inizio_b < fine_a  # la finestra dopo comincia prima che finisca quella prima
    assert len(testo[blocchi[0][0]:blocchi[0][1]].split()) == PAROLE_FINESTRA
    assert len(testo[blocchi[1][0]:blocchi[0][1]].split()) == PAROLE_SOVRAPPOSTE


def test_testo_vuoto():
    assert finestre("   ") == []
