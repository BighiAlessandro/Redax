import json
import re
from pathlib import Path

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

# Etichette RizzoPII che ci interessano -> nome dell'entità (stile Presidio).
# Le altre (età, genere, date, orari, importi, città, provincia) si ignorano:
# oscurarle rovinerebbe le risposte senza nascondere chi è la persona.

ENTITA_RIZZO = {
    "FULLNAME": "PERSON",
    "ORG": "ORGANIZATION",
    "STREET": "ADDRESS",
    "BUILDINGNUM": "ADDRESS",
    "ZIPCODE": "ADDRESS",
    "EMAIL": "EMAIL_ADDRESS",
    "TELEPHONENUM": "PHONE_NUMBER",
    "CF": "IT_FISCAL_CODE",
    "PIVA": "IT_VAT_CODE",
    "IBAN": "IBAN_CODE",
    "CREDITCARDNUMBER": "CREDIT_CARD",
    "ID_DOC": "ID_DOCUMENT",
    "DOCID": "ID_DOCUMENT",
    "TARGA": "LICENSE_PLATE",
    "CATASTO": "CADASTRAL",
}

# Sui documenti lunghi e senza punteggiatura (fatture, ordini da OCR) il modello si perde: li leggiamo
# a finestre di 30 parole che si sovrappongono di 10, così ogni dato capita almeno una volta in mezzo a una finestra.
# Misurato su prove/ (scripts/confronta.py): 30/10 trova più nomi e indirizzi di 40, 50 e 60, senza cambiare i testi brevi.
PAROLE_FINESTRA = 30
PAROLE_SOVRAPPOSTE = 10
PAROLA = re.compile(r"\S+")


class ModelloRizzo:
    def __init__(self, cartella: Path):
        self.sessione = ort.InferenceSession(str(cartella / "model_quantized.onnx"), providers=["CPUExecutionProvider"])
        self.tokenizer = Tokenizer.from_file(str(cartella / "tokenizer.json"))
        config = json.loads((cartella / "config.json").read_text(encoding="utf-8"))
        self.etichette = {int(k): v for k, v in config["id2label"].items()}
        self.ingressi = {i.name for i in self.sessione.get_inputs()}
        self.avanzamento = 0.0

    def trova(self, testo: str) -> list[tuple[int, int, str, float]]:
        """Restituisce (inizio, fine, etichetta RizzoPII, punteggio) per ogni entità trovata."""
        risultati = []
        blocchi = finestre(testo)
        self.avanzamento = 0.0
        for numero, (inizio, fine) in enumerate(blocchi, start=1):
            # Le posizioni trovate nella finestra vanno spostate di "inizio" per riferirsi al testo intero.
            for s, e, tipo, punteggio in self.trova_in_blocco(testo[inizio:fine]):
                risultati.append((s + inizio, e + inizio, tipo, punteggio))
            self.avanzamento = numero / len(blocchi)
        return risultati

    def trova_in_blocco(self, testo: str) -> list[tuple[int, int, str, float]]:
        codifica = self.tokenizer.encode(testo) # TOKENIZZAZIONE
        ingresso = {"input_ids": np.array([codifica.ids], dtype=np.int64),
                    "attention_mask": np.array([codifica.attention_mask], dtype=np.int64)}
        ingresso = {k: v for k, v in ingresso.items() if k in self.ingressi}
        logits = self.sessione.run(None, ingresso)[0][0] # INFERENZA RETE NEURALE
        probabilita = np.exp(logits - logits.max(-1, keepdims=True)) # SOFTMAX
        probabilita /= probabilita.sum(-1, keepdims=True) # PROBABILITA' 
        return raggruppa(testo, codifica.offsets, codifica.special_tokens_mask, probabilita, self.etichette) # "unisce" token per avere parole complete

def finestre(testo: str) -> list[tuple[int, int]]:
    """Intervalli di caratteri da dare al modello uno alla volta."""
    parole = [m.span() for m in PAROLA.finditer(testo)]
    blocchi = []
    passo = PAROLE_FINESTRA - PAROLE_SOVRAPPOSTE
    for k in range(0, len(parole), passo):
        ultima = min(k + PAROLE_FINESTRA, len(parole)) - 1
        blocchi.append((parole[k][0], parole[ultima][1]))
        if ultima == len(parole) - 1:
            break
    return blocchi


def raggruppa(testo, offsets, speciali, probabilita, etichetta) -> list[tuple[int, int, str, float]]:
    # Etichette BIO: B-X apre un'entità X, I-X la continua, O è "niente"
    entita = []
    corrente = None # [inizio, fine, tipo, punteggio]
    for (inizio, fine), speciale, p in zip(offsets, speciali, probabilita):
        if speciale or inizio == fine:
            continue
        indice = int(p.argmax())
        nome = etichetta[indice]
        if nome == "O":
            corrente = None
            continue
        prefisso, tipo = nome.split("-", 1)
        if prefisso == "I" and corrente and corrente[2] == tipo:
            corrente[1] = fine
            corrente[3].append(float(p[indice]))
        else:
            corrente = [inizio, fine, tipo, [float(p[indice])]]
            entita.append(corrente)

    risultato = []
    for inizio, fine, tipo, punteggi in entita:
        # Il tokenizer attacca lo spazio iniziale alla parola: lo togliamo dall'intervallo.
        while inizio < fine and testo[inizio].isspace():
            inizio += 1
        risultato.append((inizio, fine, tipo, sum(punteggi) / len(punteggi)))
    return risultato