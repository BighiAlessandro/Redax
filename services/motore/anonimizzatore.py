import re
from collections import Counter

from presidio_anonymizer import AnonymizerEngine
from presidio_anonymizer.entities import OperatorConfig

from services.motore.mappa import Mappa
from services.motore.riconoscimento import TIPI, Analizzatore, rileva

ANONIMIZZATORE = AnonymizerEngine()

TIPI_SEGNAPOSTO = "|".join(TIPI.values())
# Con parentesi: qualsiasi maiuscolo/minuscolo ("[persona_1]", "[PERSONA 1]").
# Senza parentesi: solo maiuscolo ("PERSONA_1"), per non toccare testo normale come "persona 1".
REGEX_SEGNAPOSTO = re.compile(
    rf"\[\s*(?i:({TIPI_SEGNAPOSTO}))[ _-]?(\d+)\s*\]|\b({TIPI_SEGNAPOSTO})[_ ](\d+)\b"
)

# Operazione di sostituzione: per ogni tipo, le viene passato il valore e lei restituisce il segnaposto preso in mappa
def sostituto(mappa: Mappa, tipo: str):
    """Funzione che presidio chiama per ogni dato trovato: restituisce il segnaposto alla mappa."""
    return lambda valore: mappa.segnaposto_per(tipo, valore)

# restituisce il testo e un Counter, cioè un dizionario che conta, per esempio {"PERSONA": 2, "IBAN": 1}. Servirà x notifica "Nascosti: 2 persone, 1 IBAN".
def anonimizza(analizzatore: Analizzatore, mappa: Mappa, testo: str) -> tuple[str, Counter]:
    risultati = rileva(analizzatore, testo)
    if not risultati:
        return testo, Counter()
    # Presidio sostituisce dalla fine all'inizio: assegniamo prima i numeri nell'ordine del testo,
    # così la prima persona che compare è [PERSONA_1].
    for r in risultati:
        mappa.segnaposto_per(TIPI[r.entity_type], testo[r.start:r.end])
    operatori = {}
    for entita, tipo in TIPI.items():
        operatori[entita] = OperatorConfig("custom", {"lambda": sostituto(mappa, tipo)})
    # Presidio risolve le sovrapposizioni tra risultati e fa le sostituzioni senza sballare le posizioni.
    esito = ANONIMIZZATORE.anonymize(text=testo, analyzer_results=risultati, operators=operatori)
    conteggio = Counter(TIPI[voce.entity_type] for voce in esito.items)
    return esito.text, conteggio

def valore_per(mappa: Mappa, corrispondenza: re.Match) -> str | None:
    # Il segnaposto può essere nella forma con parentesi (gruppi 1 - 2) o senza (gruppi 3 - 4)
    tipo = (corrispondenza.group(1) or corrispondenza.group(3)).upper()
    numero = int(corrispondenza.group(2) or corrispondenza.group(4))
    return mappa.valore_di(tipo, numero)

# ricostruisce il testo a pezzi: sostituendo i segnaposto con il valore vero
def ripristina(mappa: Mappa, testo: str) -> tuple[str, int]:
    pezzi = []
    ultimo = 0
    sostituiti= 0
    for corrispondenza in REGEX_SEGNAPOSTO.finditer(testo):
        valore = valore_per(mappa, corrispondenza)
        if valore is None:
            continue # segnaposto sconosciuto (inventato o mappa svuotata): resta com'è
        pezzi.append(testo[ultimo:corrispondenza.start()])
        pezzi.append(valore)
        ultimo = corrispondenza.end()
        sostituiti += 1
    pezzi.append(testo[ultimo:])
    return "".join(pezzi), sostituiti

# Controlla se il testo continee sengaposto che conosce
def contiene_segnaposto(mappa: Mappa, testo: str) -> bool:
    for corrispondenza in REGEX_SEGNAPOSTO.finditer(testo):
       if valore_per(mappa, corrispondenza) is not None:
            return True
    return False 