# Redax: icona nell'area di notifica. Avvio: pythonw app.py (senza console).
import logging
import threading
import time
from collections import Counter
import ctypes
import winreg

import pystray
from PIL import Image, ImageDraw
import keyboard

from config import CARTELLA_DATI, FILE_MAPPA, SCORCIATOIA, SOGLIA_TESTO_LUNGO, INTERVALLO_APPUNTI
from services.motore.anonimizzatore import anonimizza, ripristina
from services.windows.appunti import scrivi_testo, leggi_testo, numero_sequenza
from services.windows.archivio_mappa import carica_mappa, salva_mappa
from services.motore.mappa import Mappa
from services.motore.riconoscimento import crea_analizzatore

CARTELLA_DATI.mkdir(parents=True, exist_ok=True)
# Con pythonw non c'è console: errori e notifiche finiscono qui. Mai scrivere nel log il testo degli appunti.
# percorso Redax.log: %LOCALAPPDATA%\Redax\redax.log
logging.basicConfig(
    filename=CARTELLA_DATI / "redax.log",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    encoding="utf-8",
)

# Presidio scrive un messaggio per ogni regola caricata: nel nostro log teniamo solo i suoi avvisi.
logging.getLogger("presidio-analyzer").setLevel(logging.WARNING)
logging.getLogger("presidio-anonymizer").setLevel(logging.WARNING)

blocco_scorciatoia = threading.Lock() # due pressioni ravvicinate: la seconda si ignora
avanzamento_attivo = threading.Event()

# Stato condiviso tra i thread (menu, scorciatoia, controllo appunti, file).
analizzatore = None              # pronto dopo il caricamento del modello (~3 s)
mappa = Mappa()                  # sostituita da quella su disco all'avvio
blocco_mappa = threading.Lock()  # un solo thread alla volta tocca mappa e appunti
scritti_da_noi: set[int] = set() # numeri di sequenza degli appunti scritti dall'app
ARANCIONE = (255, 107, 0)

def disegna_icona(avanzamento: float | None = None) -> Image.Image:
    # Disegnata qui: niente file .ico da portarsi dietro. Un quadrato scuro con due righe "oscurate".
    immagine = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    disegno = ImageDraw.Draw(immagine)
    disegno.rounded_rectangle((4, 4, 60, 60), radius=12, fill=(30, 30, 30))
    if avanzamento is None:
        disegno.rectangle((14, 22, 50, 31), fill=ARANCIONE) # Linea arancione superiore
        disegno.rectangle((14, 37, 40, 46), fill=ARANCIONE) # Linea arancione inferiore
        return immagine
    disegno.rectangle((12, 24, 52, 40), fill=(80, 80, 80))                                # binario grigio
    disegno.rectangle((12, 24, 12 + round(40 * avanzamento), 40), fill=ARANCIONE)        # parte fatta
    return immagine

def registra_identita(immagine: Image.Image) -> None:
    file_icona = CARTELLA_DATI / "redax.ico"
    immagine.save(file_icona, sizes=[(16, 16), (32, 32), (48, 48), (64, 64)])
    chiave = winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\AppUserModelId\Redax")
    winreg.SetValueEx(chiave, "DisplayName", 0, winreg.REG_SZ, "Redax")
    winreg.SetValueEx(chiave, "IconUri", 0, winreg.REG_SZ, str(file_icona))
    winreg.CloseKey(chiave)
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Redax")

def notifica(messaggio: str) -> None:
    logging.info("notifica: %s", messaggio)
    icona.notify(messaggio, "Evento")

def mostra_avanzamento() -> None:
    while avanzamento_attivo.is_set():
        time.sleep(0.2)
        avanzamento = analizzatore.rizzo.avanzamento
        icona.icon =  disegna_icona(avanzamento)
        icona.title = f"Redax: anonimizzazione {avanzamento:.0%}"
        # Finito (o andato in errore): l'icona torna quella di sempre.
    icona.icon = disegna_icona()
    icona.title = "Redax"

def carica_modello() -> None:
    global analizzatore
    try:
        analizzatore = crea_analizzatore()
    except Exception:
        logging.exception("caricamento del modello fallito")
        notifica("Errore nel caricamento del modello: vedi redax.log")
        return
    logging.info("modello caricato")
    notifica("Redax pronto")

def svuota_mappa(icona, voce) -> None:
    with blocco_mappa:
        mappa.svuota()
        salva_mappa(mappa, FILE_MAPPA)
    notifica("Mappa svuotata")

def messaggio_conteggio(conteggio: Counter) -> str:
    dettagli = ", ".join(f"{numero} {tipo}" for tipo, numero in conteggio.most_common())
    return f"{conteggio.total()} dati oscurati ({dettagli})"

def aspetta_tasti_rilasciati() -> None:
    # Ctrl+C va inviato a mani libere: con Alt ancora premuto diventerebbe Ctrl+Alt+C.
    for _ in range(40):
        if not keyboard.is_pressed("ctrl") and not keyboard.is_pressed("alt"):
            return
        time.sleep(0.025)

def copia_selezione() -> None:
    # si deve aspettare che gli appunti cambino davvero
    # se non cambiano si usa quello che c'era già negli appunti
    prima = numero_sequenza()
    keyboard.send("ctrl+c")
    for _ in range(20):
        time.sleep(0.025)
        if numero_sequenza() != prima:
            return

def anonimizza_selezione() -> None:
    aspetta_tasti_rilasciati()
    copia_selezione()
    testo = leggi_testo()
    if not testo:
        notifica("Nessun testo negli appunti")
        return
    if len(testo) > SOGLIA_TESTO_LUNGO:
        notifica("Anonimizzazione in corso...")
        avanzamento_attivo.set()
        threading.Thread(target=mostra_avanzamento, daemon=True).start()
    with blocco_mappa:
        nuovo, conteggio = anonimizza(analizzatore, mappa, testo)
        if not conteggio:
            notifica("Nessun dato sensibile trovato")
            return
        scritti_da_noi.add(scrivi_testo(nuovo))
        salva_mappa(mappa, FILE_MAPPA)
    notifica(messaggio_conteggio(conteggio))

def alla_scorciatoia() -> None:
    if analizzatore is None:
        notifica("Sto caricando il modello...")
        return
    if not blocco_scorciatoia.acquire(blocking=False):
        return
    try:
        anonimizza_selezione()
    except Exception:
        logging.exception("anonimizzazione fallita")
        notifica("Errore durante l'anonimizzazione: vedi redax.log")
    finally:
        avanzamento_attivo.clear()
        blocco_scorciatoia.release()

def ripristina_appunti() -> None:
    with blocco_mappa:
        if numero_sequenza() in scritti_da_noi:
            return # testo scritto da noi (anonimizzato o già ripristinato): non si tocca
        testo = leggi_testo()
        if not testo:
            return
        nuovo, sostituiti = ripristina(mappa, testo) # Restituisce il testo ricostruito e il numero di sostituzioni fatte
        if not sostituiti:
            return
        scritti_da_noi.add(scrivi_testo(nuovo)) # anche il testo ripristinato è scritto da noi. Annotandolo, al giro successivo il controllo non lo riesamina.
    notifica(f"{sostituiti} dati ripristinati")

def controlla_appunti() -> None:
    ultimo = numero_sequenza()
    while True:
        time.sleep(INTERVALLO_APPUNTI)
        numero = numero_sequenza()
        if numero == ultimo:
            continue
        ultimo = numero
        try:
            ripristina_appunti()
        except Exception:
            # Un errore (ad esempio appunti occupati da un altro programma) non deve fermare il ciclo.
            logging.exception("ripristino fallito")


def esci(icona, voce) -> None:
    icona.stop()

def all_avvio(icona) -> None:
    # pystray la chiama in un thread suo quando l'icona esiste: da qui le notifiche funzionano.
    icona.visible = True
    threading.Thread(target=carica_modello, daemon=True).start()
    threading.Thread(target=controlla_appunti, daemon=True).start()

icona = pystray.Icon(
    "Redax",
    disegna_icona(),
    "Redax",
    menu=pystray.Menu(
        pystray.MenuItem("Svuota mappa", svuota_mappa),
        pystray.MenuItem("Esci", esci),
    ),
)

if __name__ == "__main__":
    try:
        logging.info("avvio")
        mappa = carica_mappa(FILE_MAPPA)
        registra_identita(icona.icon)
        keyboard.add_hotkey(SCORCIATOIA, lambda: threading.Thread(target=alla_scorciatoia, daemon=True).start())
        # occupa il thread principale: è il ciclo di Windows che disegna l'icona e risponde ai clic.
        # Il modello si carica in un secondo thread, così l'icona compare subito invece che dopo 3–5 secondi. 
        icona.run(setup=all_avvio)
        logging.info("uscita")
    except Exception:
        logging.exception("errore fatale")
        raise