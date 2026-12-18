import json
import os
from pathlib import Path

import win32crypt

from services.motore.mappa import Mappa

def salva_mappa(mappa: Mappa, percorso: Path) -> None:
    testo = json.dumps(mappa.in_dati(), ensure_ascii=False)
    # DPAPI: cifra con una chiave legata all'utente Windows. Nessuna password da gestire,
    # ma il file si decifra solo da questo utente su questo PC. 
    cifrato = win32crypt.CryptProtectData(testo.encode("utf-8"), "Redax", None, None, None, 0)
    percorso.parent.mkdir(parents=True, exist_ok=True)
    # Prima un file temporaneo, poi lo scambio: se il PC si spegne a metà, la mappa vecchia resta intera.
    temporaneo = percorso.with_suffix(".tmp")
    temporaneo.write_bytes(cifrato)
    os.replace(temporaneo, percorso)

def carica_mappa(percorso: Path) -> Mappa:
    if not percorso.exists():
        return Mappa()
    # restituisce una coppia (descrizione, dati). Ci serve solo il secondo valore,
    # per questo scriviamo _, dati: il trattino basso è la convenzione Python per un valore che ignori.
    _, dati = win32crypt.CryptUnprotectData(percorso.read_bytes(), None, None, None, 0)
    return Mappa.da_dati(json.loads(dati.decode("utf-8")))