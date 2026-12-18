from services.motore.mappa import Mappa


def test_stesso_valore_stesso_segnaposto():
    m = Mappa()
    assert m.segnaposto_per("PERSONA", "Mario Rossi") == "[PERSONA_1]"
    assert m.segnaposto_per("PERSONA", "Mario Rossi") == "[PERSONA_1]"


def test_valori_diversi_numeri_diversi_per_tipo():
    m = Mappa()
    m.segnaposto_per("PERSONA", "Mario Rossi")
    assert m.segnaposto_per("PERSONA", "Anna Bianchi") == "[PERSONA_2]"
    assert m.segnaposto_per("AZIENDA", "Edilnord Srl") == "[AZIENDA_1]"


def test_scritture_diverse_stessa_persona():
    m = Mappa()
    a = m.segnaposto_per("PERSONA", "Mario Rossi")
    assert m.segnaposto_per("PERSONA", "MARIO ROSSI") == a
    assert m.segnaposto_per("PERSONA", "Mario  Rossi ") == a


def test_iban_con_spazi():
    m = Mappa()
    a = m.segnaposto_per("IBAN", "IT60X0542811101000000123456")
    assert m.segnaposto_per("IBAN", "IT60 X054 2811 1010 0000 0123 456") == a


def test_valore_di_restituisce_la_prima_scrittura():
    m = Mappa()
    m.segnaposto_per("PERSONA", "Mario Rossi")
    m.segnaposto_per("PERSONA", "MARIO ROSSI")
    assert m.valore_di("PERSONA", 1) == "Mario Rossi"
    assert m.valore_di("PERSONA", 9) is None


def test_andata_e_ritorno_dati():
    m = Mappa()
    m.segnaposto_per("CF", "RSSMRA85T10A562S")
    copia = Mappa.da_dati(m.in_dati())
    assert copia.segnaposto_per("CF", "RSSMRA85T10A562S") == "[CF_1]"
    assert copia.segnaposto_per("CF", "BNCNNA90A41H501X") == "[CF_2]"


def test_svuota():
    m = Mappa()
    m.segnaposto_per("PERSONA", "Mario Rossi")
    m.svuota()
    assert m.valore_di("PERSONA", 1) is None
    assert m.segnaposto_per("PERSONA", "Anna Bianchi") == "[PERSONA_1]"