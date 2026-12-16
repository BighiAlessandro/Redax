import json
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

class ModelloRizzo:
    def __init__(self, cartella: Path):
        self.sessione = ort.InferenceSession(str(cartella / "model_quantized.onnx"), providers=["CPUExecutionProvider"])
        self.tokenizer = Tokenizer.from_file(str(cartella / "tokenizer.json"))
        config = json.loads((cartella / "config.json").read_text(encoding="utf-8"))
        self.etichette = {int(k): v for k, v in config["id2label"].items()}
        self.ingressi = {i.name for i in self.sessione.get_inputs()}

    def trova(self, testo: str) -> list[tuple[int, int, str, float]]:
        """Restituisce (inizio, fine, etichetta RizzoPII, punteggio) per ogni entità trovata."""
        codifica = self.tokenizer.encode(testo) # TOKENIZZAZIONE
        ingresso = {"input_ids": np.array([codifica.ids], dtype=np.int64),
                    "attention_mask": np.array([codifica.attention_mask], dtype=np.int64)}
        ingresso = {k: v for k, v in ingresso.items() if k in self.ingressi}
        logits = self.sessione.run(None, ingresso)[0][0] # INFERENZA RETE NEURALE
        probabilita = np.exp(logits - logits.max(-1, keepdims=True)) # SOFTMAX
        probabilita /= probabilita.sum(-1, keepdims=True) # PROBABILITA' 
        return raggruppa(testo, codifica.offsets, codifica.special_tokens_mask, probabilita, self.etichette) # "unisce" token per avere parole complete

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