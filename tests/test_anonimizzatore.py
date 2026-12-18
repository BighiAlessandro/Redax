from collections import Counter

from services.motore.anonimizzatore import anonimizza, contiene_segnaposto, ripristina
from services.motore.mappa import Mappa

def test_anonimizza_e_conta(analizzatore):
    m = Mappa()
    testo, conteggio = anonimizza(analizzatore, m, "Mario Rossi di Edilnord Srl, IBAN IT60X0542811101000000123456")
    assert "Mario Rossi" not in testo and "Edilnord" not in testo
    assert "[PERSONA_1]" in testo and "[AZIENDA_1]" in testo and "[IBAN_1]" in testo
    assert conteggio == Counter({"PERSONA": 1, "AZIENDA": 1, "IBAN": 1})


def test_testo_pulito_resta_uguale(analizzatore):
    testo, conteggio = anonimizza(analizzatore, Mappa(), "Riunione alle 10.")
    assert testo == "Riunione alle 10." and not conteggio


def test_andata_e_ritorno(analizzatore):
    m = Mappa()
    originale = "Il CF di Mario Rossi è RSSMRA85T10A562S."
    anonimo, _ = anonimizza(analizzatore, m, originale)
    assert ripristina(m, anonimo) == (originale, 2)


def test_stessa_persona_due_volte(analizzatore):
    m = Mappa()
    testo, _ = anonimizza(analizzatore, m, "Ho chiamato Mario Rossi. Mario Rossi richiama domani.")
    assert testo == "Ho chiamato [PERSONA_1]. [PERSONA_1] richiama domani."


def test_numeri_nell_ordine_del_testo(analizzatore):
    m = Mappa()
    testo, _ = anonimizza(analizzatore, m, "Gentile Mario Rossi, ho sentito Anna Bianchi.")
    assert testo == "Gentile [PERSONA_1], ho sentito [PERSONA_2]."


def test_ripristino_tollerante():
    m = Mappa()
    m.segnaposto_per("PERSONA", "Mario Rossi")
    assert ripristina(m, "Caro PERSONA_1,")[0] == "Caro Mario Rossi,"
    assert ripristina(m, "Caro [persona_1],")[0] == "Caro Mario Rossi,"
    assert ripristina(m, "[PERSONA 1]'s file")[0] == "Mario Rossi's file"


def test_minuscolo_senza_parentesi_non_si_tocca():
    m = Mappa()
    m.segnaposto_per("PERSONA", "Mario Rossi")
    assert ripristina(m, "una persona_1 qualsiasi")[0] == "una persona_1 qualsiasi"


def test_segnaposto_sconosciuto_resta():
    assert ripristina(Mappa(), "Ciao [PERSONA_9]") == ("Ciao [PERSONA_9]", 0)


def test_contiene_segnaposto():
    m = Mappa()
    m.segnaposto_per("PERSONA", "Mario Rossi")
    assert contiene_segnaposto(m, "Gentile [PERSONA_1],")
    assert not contiene_segnaposto(m, "Gentile [PERSONA_9],")
    assert not contiene_segnaposto(m, "Nessun segnaposto qui")

def test_spazio_dopo_la_partita_iva_resta(analizzatore):
    # La regola della P.IVA include lo spazio finale: non deve sparire al ripristino.
    m = Mappa()
    originale = "P.IVA 00230640138 grazie."
    anonimo, _ = anonimizza(analizzatore, m, originale)
    assert anonimo == "P.IVA [PIVA_1] grazie."
    assert ripristina(m, anonimo)[0] == originale
