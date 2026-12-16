# Costanti del progetto. Niente segreti: tutto gira in locale.
import os
from pathlib import Path

# Dati dell'utente fuori dal repo: mappa cifrata e file anonimizzati.
CARTELLA_DATI = Path(os.environ["LOCALAPPDATA"]) / "AnonimProxy"
FILE_MAPPA = CARTELLA_DATI / "mappa.bin"
CARTELLA_USCITA = CARTELLA_DATI / "uscita"

# Un nome di cliente per riga. Vuoto in Fase 1: il riconoscitore si attiva solo se ci sono righe.
FILE_CLIENTI = Path(__file__).parent / "dati" / "clienti.txt"

# "md" riconosce i nomi quasi come "lg" ma occupa molta meno RAM.
MODELLO_SPACY = "it_core_news_md"

# Sotto questo punteggio Presidio scarta il risultato.
SOGLIA_MINIMA = 0.35

SCORCIATOIA = "ctrl+alt+a"

# Anteprima prima di mettere negli appunti foto e scansioni (l'oscuramento lì è irreversibile).
ANTEPRIMA_FILE = True

# Porta locale su cui l'app riceve i file dal menu "Anonimizza per AI".
PORTA_IPC = 47815

# Secondi tra un controllo degli appunti e l'altro.
INTERVALLO_APPUNTI = 0.3
