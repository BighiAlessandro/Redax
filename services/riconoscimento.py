import re
from dataclasses import dataclass

from presidio_analyzer import EntityRecognizer, RecognizerResult
from presidio_analyzer.predefined_recognizers import (
    CreditCardRecognizer,
    EmailRecognizer,
    IbanRecognizer,
    ItFiscalCodeRecognizer,
    ItVatCodeRecognizer,
    PhoneRecognizer,
)

from config import CARTELLA_MODELLO, SOGLIA_MINIMA
from services.rizzo import ENTITA_RIZZO, ModelloRizzo

LINGUA="it"
SEPARATORE_INDIRIZZO = re.compile(r"[\s,]*")
STESSA_PAROLA = re.compile(r"\S*")
# Nome dell'entità -> tipo usato nei segnaposto ([PERSONA_1], [AZIENDA_1]...)

TIPI = {
    "PERSON": "PERSONA",
    "ORGANIZATION": "AZIENDA",
    "ADDRESS": "INDIRIZZO",
    "IT_FISCAL_CODE": "CF",
    "IT_VAT_CODE": "PIVA",
    "IBAN_CODE": "IBAN",
    "EMAIL_ADDRESS": "EMAIL",
    "PHONE_NUMBER": "TELEFONO",
    "CREDIT_CARD": "CARTA",
    "ID_DOCUMENT": "DOCUMENTO",
    "LICENSE_PLATE": "TARGA",
    "CADASTRAL": "CATASTO",
}

@dataclass
class Analizzatore:
    rizzo: ModelloRizzo
    regole: list[EntityRecognizer]

def crea_analizzatore() -> Analizzatore:
    regole = [
        ItFiscalCodeRecognizer(supported_language=LINGUA),
        ItVatCodeRecognizer(supported_language=LINGUA),
        IbanRecognizer(supported_language=LINGUA),
        EmailRecognizer(supported_language=LINGUA),
        PhoneRecognizer(supported_language=LINGUA, supported_regions=("IT",)),
        CreditCardRecognizer(supported_language=LINGUA),
    ]
    analizzatore = Analizzatore(rizzo=ModelloRizzo(CARTELLA_MODELLO), regole=regole)
    # La prima esecuzione è lenta (ONNX Runtime si prepara, l'email carica i domini): la facciamo qui,
    # così non pesa sul primo testo dell'utente.
    rileva(analizzatore, "Riscaldamento: mario.rossi@example.it")
    return analizzatore

def risultati_modello(analizzatore: Analizzatore, testo: str) -> list[RecognizerResult]:
    risultati = []
    for inizio, fine, etichetta, punteggio in analizzatore.rizzo.trova(testo):
        if etichetta in ENTITA_RIZZO:
            risultati.append(RecognizerResult(ENTITA_RIZZO[etichetta], inizio, fine, punteggio))
    return unisci_vicini(testo, risultati)

def da_unire(testo:str, precedente: RecognizerResult, r: RecognizerResult) -> bool:
    if precedente.entity_type != r.entity_type:
        return False
    tra = testo[precedente.end:r.start]
    if r.entity_type == "ADDRESS":
        return bool(SEPARATORE_INDIRIZZO.fullmatch(tra))
    return bool(STESSA_PAROLA.fullmatch(tra))

def unisci_vicini(testo: str, risultati: list[RecognizerResult]) -> list[RecognizerResult]:
    uniti = []
    for r in sorted(risultati, key=lambda r: r.start):
        precedente = uniti[-1] if uniti else None
        if precedente and da_unire(testo, precedente, r):
            precedente.end = r.end
            precedente.score = max(precedente.score, r.score)
        else:
            uniti.append(r)
    return uniti

def aggiungi_ripetizioni(testo: str, risultati: list[RecognizerResult]) -> list[RecognizerResult]:
    # Il modello può riconoscere un nome la prima volta e solo a metà la seconda ("Mario [PERSONA_1]"):
    # ogni valore trovato si cerca di nuovo in tutto il testo, come parola intera e con le stesse maiuscole.
    completi = list(risultati)
    for r in risultati:
        valore = re.escape(testo[r.start:r.end])
        for c in re.finditer(rf"(?<!\w){valore}(?!\w)", testo):
            completi.append(RecognizerResult(r.entity_type, c.start(), c.end(), r.score))
    return completi

def togli_contenuti(risultati: list[RecognizerResult]) -> list[RecognizerResult]:
    # "Rossi" dentro "Mario Rossi", o dentro "Rossi Impianti": vale solo il risultato più grande.
    tenuti = []
    for r in sorted(risultati, key=lambda r: (r.start, -r.end)):
        ultimo = tenuti[-1] if tenuti else None
        if ultimo and ultimo.start <= r.start and r.end <= ultimo.end:
            continue
        tenuti.append(r)
    return tenuti

def rileva(analizzatore: Analizzatore, testo:str) -> list[RecognizerResult]:
    risultati = risultati_modello(analizzatore, testo)
    for regola in analizzatore.regole:
        risultati += regola.analyze(testo, regola.supported_entities)
    risultati = [r for r in risultati if r.score >= SOGLIA_MINIMA]
    risultati = aggiungi_ripetizioni(testo, risultati)
    # Modello, regole e ripetizioni trovano spesso lo stesso dato: ne teniamo uno solo, col punteggio migliore
    unici = {}
    for r in risultati:
        chiave = (r.entity_type, r.start, r.end)
        gia_trovato = unici.get(chiave)
        if gia_trovato is None or r.score > gia_trovato.score:
            unici[chiave] = r
    return togli_contenuti(list(unici.values()))
