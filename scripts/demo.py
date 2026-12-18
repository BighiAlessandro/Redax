# Uso: python -m scripts.demo
# Scrivi o incolla una frase: vedi cosa viene nascosto e il ripristino. Invio a vuoto per uscire.
import time

from services.motore.anonimizzatore import anonimizza, ripristina
from services.motore.mappa import Mappa
from services.motore.riconoscimento import crea_analizzatore

print("Carico il modello...")
analizzatore = crea_analizzatore()
# Mappa solo in memoria: la demo non tocca il file vero in AppData.
mappa = Mappa()

while True:
    testo = input("\nTesto> ").strip()
    if not testo:
        break
    inizio = time.perf_counter()
    anonimo, conteggio = anonimizza(analizzatore, mappa, testo)
    durata_ms = (time.perf_counter() - inizio) * 1000
    ripristinato, _ = ripristina(mappa, anonimo)
    print(f"Anonimo    : {anonimo}")
    print(f"Nascosti   : {dict(conteggio)}  ({durata_ms:.0f} ms)")
    print(f"Ripristino : {ripristinato}")
    print(f"Identico   : {ripristinato == testo}")

print("\nMappa della sessione:")
for (tipo, numero), valore in mappa.originali.items():
    print(f"  [{tipo}_{numero}] = {valore}")