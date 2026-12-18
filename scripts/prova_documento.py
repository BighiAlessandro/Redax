# Prova di un file reale (PDF, immagine, Word o Excel): python -m scripts.prova_documento "C:\percorso\file.pdf"
# Scrive <nome>_anonimo.txt accanto all'originale. Mettere i file con dati veri in prove/ (fuori da git).
# python -m scripts.prova_documento "C:\Users\abighi\progetti\redax\prove\nome_file.pdf"
import sys
import time
from pathlib import Path

from services.documenti.file import anonimizza_documento
from services.motore.mappa import Mappa
from services.motore.riconoscimento import crea_analizzatore

origine = Path(sys.argv[1])
destinazione = origine.with_name(f"{origine.stem}_anonimo.txt")

inizio = time.perf_counter()
analizzatore = crea_analizzatore()
print(f"modello caricato in {time.perf_counter() - inizio:.1f} s")

inizio = time.perf_counter()
conteggio = anonimizza_documento(analizzatore, Mappa(), origine, destinazione)
print(f"anonimizzato in {time.perf_counter() - inizio:.1f} s")
print(f"{conteggio.total()} dati oscurati: {dict(conteggio.most_common())}")
print(f"risultato: {destinazione}")