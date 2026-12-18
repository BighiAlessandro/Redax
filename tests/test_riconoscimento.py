import services.motore.riconoscimento as riconoscimento
from services.motore.riconoscimento import iban_spezzati, iban_valido, rileva

def trovati(analizzatore, testo):
    """Coppie (tipo, testo trovato), più comode da controllare dei RecognizerResult."""
    return {(r.entity_type, testo[r.start:r.end]) for r in rileva(analizzatore, testo)}

def tipi(analizzatore, testo):
    return {tipo for tipo, _ in trovati(analizzatore, testo)}


def test_codice_fiscale(analizzatore):
    assert("IT_FISCAL_CODE", "RSSMRA85T10A562S") in trovati(analizzatore, "Il CF è RSSMRA85T10A562S.")


def test_iban(analizzatore):
    assert ("IBAN_CODE", "IT60X0542811101000000123456") in trovati(analizzatore, "Bonifico su IT60X0542811101000000123456")


def test_partita_iva(analizzatore):
    assert ("IT_VAT_CODE", "12345678903") in trovati(analizzatore, "P.IVA 12345678903")


def test_email_e_telefono(analizzatore):
    t = tipi(analizzatore, "Scrivi a mario.rossi@example.com o chiama il 333 1234567")
    assert {"EMAIL_ADDRESS", "PHONE_NUMBER"} <= t


def test_nome_senza_titolo_di_cortesia(analizzatore):
    t = trovati(analizzatore, "Gentile Mario Rossi, la dott.ssa Anna Bianchi la contatterà.")
    assert ("PERSON", "Mario Rossi") in t and ("PERSON", "Anna Bianchi") in t


def test_nomi_minuscoli(analizzatore):
    t = trovati(analizzatore, "ho sentito giulia verdi stamattina")
    assert ("PERSON", "giulia verdi") in t


def test_aziende(analizzatore):
    t = trovati(analizzatore, "La ditta Rossi Impianti e Fiore Costruzioni S.p.A. non hanno pagato.")
    assert ("ORGANIZATION", "Rossi Impianti") in t and ("ORGANIZATION", "Fiore Costruzioni S.p.A.") in t


def test_indirizzo_unito(analizzatore):
    t = trovati(analizzatore, "Abita in via Garibaldi 12, Milano.")
    assert ("ADDRESS", "via Garibaldi 12") in t


def test_orari_date_e_citta_non_si_oscurano(analizzatore):
    assert rileva(analizzatore, "Riunione il 12 marzo alle 10 a Roma per il budget di 5.000 euro.") == []


def test_enti_pubblici_e_marchi_non_si_oscurano(analizzatore):
    assert rileva(analizzatore, "Confronta i prezzi di Microsoft Azure e la pratica INPS.") == []


def test_niente_doppioni(analizzatore):
    # Modello e regole trovano entrambi l'IBAN: deve risultare una volta sola.
    risultati = rileva(analizzatore, "Bonifico su IT60X0542811101000000123456")
    assert len(risultati) == 1


def test_codice_spezzato_si_riunisce(analizzatore):
    # Un CF scritto male non deve restare oscurato a pezzi ("[CF_1]5[CF_2]").
    t = trovati(analizzatore, "Articolo RSSMRA85T10A562X in magazzino.")
    assert t == {("IT_FISCAL_CODE", "RSSMRA85T10A562X")}


def test_nome_ripetuto_preso_intero(analizzatore):
    # La seconda volta il modello prende solo "Rossi": deve valere comunque il nome intero.
    t = trovati(analizzatore, "Ho chiamato Mario Rossi. Mario Rossi richiama domani.")
    assert t == {("PERSON", "Mario Rossi")}
    assert len(rileva(analizzatore, "Ho chiamato Mario Rossi. Mario Rossi richiama domani.")) == 2

def test_codici_articolo_non_sono_iban(analizzatore):
    # Pezzi di codici articolo e misure non sono dati personali.
    t = tipi(analizzatore, "Codice SWPP10002320104BG Pann.Sw pol.100x1000x2320 SWPP1000269554B")
    assert not t & {"IBAN_CODE", "IT_FISCAL_CODE", "ID_DOCUMENT"}


def test_azienda_maiuscola_con_forma_giuridica(analizzatore):
    # Il modello a volte include anche "Spett.le": conta che il nome sia nascosto per intero.
    t = trovati(analizzatore, "Spett.le FERRAMIX S.P.A. MILANO")
    assert any(tipo == "ORGANIZATION" and "FERRAMIX S.P.A." in valore for tipo, valore in t)


def test_nome_azienda_ripetuto_anche_nel_sito(analizzatore):
    t = trovati(analizzatore, "FERRAMIX S.p.A. Sede Legale - www.ferramix.com")
    assert ("ORGANIZATION", "ferramix") in t


def test_indirizzo_maiuscolo_con_preposizione(analizzatore):
    t = trovati(analizzatore, "Spett.le FERRAMIX S.P.A. MILANO VIA DEGLI ULIVI, 12 20123 MILANO MI")
    assert any(tipo == "ADDRESS" and "DEGLI ULIVI, 12 20123" in valore for tipo, valore in t)


def test_telefoni_con_i_punti(analizzatore):
    t = trovati(analizzatore, "tel. 031.791.377 - Tel 0961.964520")
    assert ("PHONE_NUMBER", "031.791.377") in t and ("PHONE_NUMBER", "0961.964520") in t


def test_cognome_dopo_titolo_attaccato_in_maiuscolo(analizzatore):
    t = trovati(analizzatore, "NOTE: COME DA ACCORDI CON IL VS.SIG.FERRANTE CONSEGNA ENTRO FINE MESE")
    assert ("PERSON", "FERRANTE") in t


def test_titoli_non_si_inventano_persone(analizzatore):
    # Parole che seguono un titolo o lo contengono, ma non sono persone.
    for frase in ["INGRESSO MERCI LATO NORD", "Installa Arch Linux sul server", "Laureato in Ing. Gestionale",
                  "Firma: Dott. Commercialista", "RAG. SOCIALE: vedi sopra", "Il prof. ha spiegato la lezione"]:
        assert "PERSON" not in tipi(analizzatore, frase), frase

def test_iban_a_gruppi_irregolari(analizzatore):
    # Dalla conferma d'ordine Iripino: gruppi di 2, 1, 5, 5 e 12 caratteri, poi si va a capo.
    testo = "IBAN: IT 05 K 05387 80641 000000812860\nCausale Trasporto"
    assert ("IBAN_CODE", "IT 05 K 05387 80641 000000812860") in trovati(analizzatore, testo)


def test_iban_a_gruppi_di_quattro(analizzatore):
    assert ("IBAN_CODE", "IT60 X054 2811 1010 0000 0123 456") in trovati(analizzatore, "Conto IT60 X054 2811 1010 0000 0123 456.")


def test_iban_valido():
    assert iban_valido("IT05K0538780641000000812860")
    assert not iban_valido("IT05K0538780641000000812861")   # ultima cifra cambiata


def test_codice_ordine_non_e_iban():
    assert iban_spezzati("ordine IT 2026 0001 0002 0003 RIF") == []


def test_rileva_usa_la_regola_iban(analizzatore, monkeypatch):
    # Il modello da solo può prenderne solo un pezzo: la regola deve esserci sempre. Dal risultato non si vede
    # (se il modello trova lo stesso IBAN con un punteggio più alto, vince il suo), quindi si controlla la chiamata:
    # monkeypatch sostituisce la regola, solo per questo test, con una che si annota il testo ricevuto.
    chiamate = []
    monkeypatch.setattr(riconoscimento, "iban_spezzati", lambda testo: chiamate.append(testo) or [])
    rileva(analizzatore, "Bonifico su IT 05 K 05387 80641 000000812860")
    assert chiamate == ["Bonifico su IT 05 K 05387 80641 000000812860"]