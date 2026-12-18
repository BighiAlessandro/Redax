import re
from dataclasses import dataclass
from pathlib import Path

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
from services.motore.rizzo import ENTITA_RIZZO, ModelloRizzo

LINGUA="it"
# Tra due pezzi di indirizzo ci sono spazi, virgole o una preposizione ("VIA" + "DEGLI" + "OLIVETANI"): li uniamo in uno.
SEPARATORE_INDIRIZZO = re.compile(r"[\s,]*(?:(?i:di|da|dei|del|della|delle|dello|degli)\s+)?")
STESSA_PAROLA = re.compile(r"\S*")

FORMATI = {
    "IT_FISCAL_CODE": re.compile(r"[A-Z]{6}[0-9LMNPQRSTUV]{2}[A-Z][0-9LMNPQRSTUV]{2}[A-Z][0-9LMNPQRSTUV]{3}[A-Z]", re.IGNORECASE),
    "IT_VAT_CODE": re.compile(r"\d{11}"),
    "IBAN_CODE": re.compile(r"[A-Z]{2}\d{2}[A-Z0-9]{11,30}", re.IGNORECASE),
    "CREDIT_CARD": re.compile(r"\d{13,19}"),
    "PHONE_NUMBER": re.compile(r"\+?\d{6,15}"),
}

DA_RIPETERE = {"PERSON", "ORGANIZATION"}
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
FORMA_GIURIDICA = r"(?i:s\.?\s?p\.?\s?a\.?|s\.?\s?r\.?\s?l\.?|s\.?\s?n\.?\s?c\.?|s\.?\s?a\.?\s?s\.?)"
AZIENDA_CON_FORMA = re.compile(rf"(?:[A-ZÀ-Ý][\w&'’-]*\s+){{1,3}}{FORMA_GIURIDICA}(?!\w)")
FINE_FORMA = re.compile(rf"[\s,]+{FORMA_GIURIDICA}$")
# Titoli di cortesia e professionali: dopo c'è quasi sempre un cognome ("VS.SIG.BETTIO", "GEOM. RINALDI").
# Niente "rag.": su fatture e ordini è quasi sempre "Rag. Sociale".
TITOLO = r"(?i:sig\.?ra|sig\.?na|sigg|sig|dott\.?ssa|dott|dr|ing|avv|geom|arch|prof\.?ssa|prof)"
# Solo i casi che il modello perde: titolo attaccato al nome col punto ("SIG.BETTIO") oppure nome tutto maiuscolo
# ("SIG. BETTIO"). "Sig. Bettio" lo trova già il modello; "Ing. Gestionale" o "Arch Linux" non sono persone.
DOPO_TITOLO = r"(?:\.(?=\S)|\.?\s+(?=[A-ZÀ-Ý]{3,}\b))"
PERSONA_CON_TITOLO = re.compile(rf"(?<![^\W\d_]){TITOLO}{DOPO_TITOLO}([A-ZÀ-Ý][\w'’]{{2,}})")
# IBAN scritto a gruppi irregolari ("IT 05 K 05387 80641 000000812860"): la regola di Presidio vuole gruppi da 4.
# Paese + 2 cifre, poi lettere/cifre separate da spazi o trattini. Niente a capo: l'IBAN sta su una riga.
IBAN_SPEZZATO = re.compile(r"(?<![A-Z0-9])[A-Z]{2}[ -]?\d{2}(?:[ -]?[A-Z0-9]){11,30}(?![A-Z0-9])")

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

def crea_analizzatore(cartella_modello: Path = CARTELLA_MODELLO) -> Analizzatore:
    regole = [
        ItFiscalCodeRecognizer(supported_language=LINGUA),
        ItVatCodeRecognizer(supported_language=LINGUA),
        IbanRecognizer(supported_language=LINGUA),
        EmailRecognizer(supported_language=LINGUA),
        PhoneRecognizer(supported_language=LINGUA, supported_regions=("IT",)),
        CreditCardRecognizer(supported_language=LINGUA),
    ]
    analizzatore = Analizzatore(rizzo=ModelloRizzo(cartella_modello), regole=regole)
    # La prima esecuzione è lenta (ONNX Runtime si prepara, l'email carica i domini): la facciamo qui,
    # così non pesa sul primo testo dell'utente.
    rileva(analizzatore, "Riscaldamento: mario.rossi@example.it")
    return analizzatore

def risultati_modello(analizzatore: Analizzatore, testo: str) -> list[RecognizerResult]:
    risultati = []
    for inizio, fine, etichetta, punteggio in analizzatore.rizzo.trova(testo):
        if etichetta in ENTITA_RIZZO:
            risultati.append(RecognizerResult(ENTITA_RIZZO[etichetta], inizio, fine, punteggio))
    risultati = unisci_vicini(testo, risultati)
    return [r for r in risultati if formato_valido(testo, r)]

def formato_valido(testo: str, r: RecognizerResult) -> bool:
    valore = testo[r.start:r.end]
    if r.entity_type == "EMAIL_ADDRESS":
        return bool(EMAIL.fullmatch(valore))
    # Un dato vero è fatto di parole intere: un pezzo attaccato ad altre lettere o cifre è un errore del modello
    # ("SWPP10002320104BG" non contiene un IBAN, "IRIPINO" non contiene una persona "INO").
    prima = testo[r.start - 1] if r.start > 0 else " "
    dopo = testo[r.end] if r.end < len(testo) else " "
    if prima.isalnum() or dopo.isalnum():
        return False
    formato = FORMATI.get(r.entity_type)
    if formato is None:
        return True
    # Spazi, trattini, punti, barre e parentesi non contano: "031.791.377" e "(031) 791-377" sono telefoni.
    return bool(formato.fullmatch(re.sub(r"[\s\-./()]", "", valore)))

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
            # max: con la lettura a finestre lo stesso dato può arrivare due volte, sovrapposto.
            precedente.end = max(precedente.end, r.end)
            precedente.score = max(precedente.score, r.score)
        else:
            uniti.append(r)
    return uniti

def aziende_con_forma(testo: str) -> list[RecognizerResult]:
    # Nelle intestazioni (fatture, ordini) il modello non vede le aziende: lì la forma giuridica è l'indizio più sicuro.
    return [RecognizerResult("ORGANIZATION", m.start(), m.end(), 0.85) for m in AZIENDA_CON_FORMA.finditer(testo)]


def persone_con_titolo(testo: str) -> list[RecognizerResult]:
    # Copre i casi che il modello perde, soprattutto in maiuscolo e col titolo attaccato. Il nome completo, quando
    # il modello lo trova ("Sig. Mario Rossi"), vince comunque perché è più lungo.
    return [RecognizerResult("PERSON", m.start(1), m.end(1), 0.85) for m in PERSONA_CON_TITOLO.finditer(testo)]

def iban_valido(compatto: str) -> bool:
    # Controllo ufficiale dell'IBAN: le prime 4 lettere/cifre vanno in fondo, ogni lettera diventa un numero
    # (A=10 ... Z=35) e il numero intero, diviso per 97, deve dare resto 1. Un IBAN inventato o letto male non passa.
    if not 15 <= len(compatto) <= 34:
        return False
    riordinato = compatto[4:] + compatto[:4]
    numero = "".join(str(int(carattere, 36)) for carattere in riordinato)
    return int(numero) % 97 == 1

def iban_spezzati(testo: str) -> list[RecognizerResult]:
    risultati = []
    for m in IBAN_SPEZZATO.finditer(testo):
        valore = m.group()
        # A destra può esserci testo attaccato che non è IBAN: si prova dal pezzo più lungo al più corto,
        # e il primo che supera il controllo è l'IBAN.
        for fine in range(len(valore), 14, -1):
            pezzo = valore[:fine].rstrip(" -")
            if iban_valido(re.sub(r"[ -]", "", pezzo)):
                risultati.append(RecognizerResult("IBAN_CODE", m.start(), m.start() + len(pezzo), 0.95))
                break
    return risultati


def senza_spazi_ai_bordi(testo: str, risultati: list[RecognizerResult]) -> list[RecognizerResult]:
    # Alcune regole includono lo spazio finale ("00230640138 "): al ripristino quello spazio andrebbe perso.
    puliti = []
    for r in risultati:
        valore = testo[r.start:r.end]
        r.start += len(valore) - len(valore.lstrip())
        r.end -= len(valore) - len(valore.rstrip())
        if r.end > r.start:
            puliti.append(r)
    return puliti


def ripetizioni_di(testo: str, r: RecognizerResult) -> list[RecognizerResult]:
    valore = testo[r.start:r.end]
    schema = re.escape(valore)
    opzioni = 0
    if r.entity_type == "ORGANIZATION":
        # Il nome dell'azienda ricompare senza forma giuridica e con maiuscole diverse ("EDILSIDER", "edilsider.com").
        nome = FINE_FORMA.sub("", valore)
        if len(nome) >= 4:
            schema = f"{re.escape(valore)}|{re.escape(nome)}"
        opzioni = re.IGNORECASE
    trovati = re.finditer(rf"(?<!\w)(?:{schema})(?!\w)", testo, opzioni)
    return [RecognizerResult(r.entity_type, c.start(), c.end(), r.score) for c in trovati]


def aggiungi_ripetizioni(testo: str, risultati: list[RecognizerResult]) -> list[RecognizerResult]:
    # Il modello può riconoscere un nome la prima volta e solo a metà la seconda ("Mario [PERSONA_1]"):
    # ogni valore trovato si cerca di nuovo in tutto il testo, come parola intera.
    completi = list(risultati)
    for r in risultati:
        if r.entity_type in DA_RIPETERE and r.end - r.start >= 3:
            completi += ripetizioni_di(testo, r)
    return completi


def togli_sovrapposti(risultati: list[RecognizerResult]) -> list[RecognizerResult]:
    # Due risultati sullo stesso pezzo di testo ("Rossi" dentro "Mario Rossi"): vince il più lungo.
    tenuti = []
    for r in sorted(risultati, key=lambda r: (r.start, -r.end)):
        ultimo = tenuti[-1] if tenuti else None
        if ultimo is None or r.start >= ultimo.end:
            tenuti.append(r)
        elif r.end - r.start > ultimo.end - ultimo.start:
            tenuti[-1] = r
    return tenuti


def rileva(analizzatore: Analizzatore, testo: str) -> list[RecognizerResult]:
    risultati = risultati_modello(analizzatore, testo) + aziende_con_forma(testo) + persone_con_titolo(testo) + iban_spezzati(testo)
    for regola in analizzatore.regole:
        risultati += regola.analyze(testo, regola.supported_entities)
    risultati = [r for r in risultati if r.score >= SOGLIA_MINIMA]
    risultati = senza_spazi_ai_bordi(testo, risultati)
    risultati = aggiungi_ripetizioni(testo, risultati)
    # Modello, regole e ripetizioni trovano spesso lo stesso dato: ne teniamo uno solo, col punteggio migliore.
    unici = {}
    for r in risultati:
        chiave = (r.entity_type, r.start, r.end)
        gia_trovato = unici.get(chiave)
        if gia_trovato is None or r.score > gia_trovato.score:
            unici[chiave] = r
    return togli_sovrapposti(list(unici.values()))
