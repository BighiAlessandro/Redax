# Costanti del progetto. Niente segreti: tutto gira in locale.
import os
from pathlib import Path

# Dati dell'utente fuori dal repo: mappa cifrata e file anonimizzati.
CARTELLA_DATI = Path(os.environ["LOCALAPPDATA"]) / "Redax"
FILE_MAPPA = CARTELLA_DATI / "mappa.bin"
CARTELLA_USCITA = CARTELLA_DATI / "uscita"

# Modello RizzoPII convertito in ONNX int8 da scripts/converti_modello.py (~300 MB, fuori da git).
CARTELLA_MODELLO = Path(__file__).parent / "modelli" / "rizzo-pii-int8"

# Sotto questo punteggio (0-1) un dato trovato si scarta.
SOGLIA_MINIMA = 0.5

# Oltre questi caratteri l'anonimizzazione si sente (~1 s a pagina): si avvisa subito l'utente.
SOGLIA_TESTO_LUNGO = 1500

SCORCIATOIA = "ctrl+alt+a"

# Porta locale su cui l'app riceve i file dal menu "Anonimizza per AI".
PORTA_IPC = 47815

# Secondi tra un controllo degli appunti e l'altro.
INTERVALLO_APPUNTI = 0.3
