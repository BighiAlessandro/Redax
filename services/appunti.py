"""
`leggi_testo` restituisce `None` se negli appunti non c'è un IMMAGINE o FILE
"""
import struct
import time
from pathlib import Path

import pywintypes
import win32clipboard

TENTATIVI = 5
PAUSA = 0.03

# apri_appunti: gli appunti di Windows li può aprire un solo programma alla volta. prova 5 volte poi da errore
def apri_appunti():
    for _ in range(TENTATIVI -1):
        try:
            win32clipboard.OpenClipboard()
            return
        except pywintypes.error:
            time.sleep(PAUSA)
    win32clipboard.OpenClipboard()

def numero_sequenza() -> int:
    return win32clipboard.GetClipboardSequenceNumber()

def leggi_testo() -> str | None:
    apri_appunti()
    # se negli appunti c'è un'immagine, un file o niente, CF_UNICODETEXT non c'è e restituiamo None
    try:
        if not win32clipboard.IsClipboardFormatAvailable(win32clipboard.CF_UNICODETEXT):
            return None
        return win32clipboard.GetClipboardData(win32clipboard.CF_UNICODETEXT)
    finally:
        win32clipboard.CloseClipboard()

def scrivi_testo(testo: str) -> int:
    apri_appunti()
    # toglie tutti i formati vecchi. (pulisce il testo)
    try:
        win32clipboard.EmptyClipboard()
        win32clipboard.SetClipboardData(win32clipboard.CF_UNICODETEXT, testo)
    finally:
        win32clipboard.CloseClipboard()
    return numero_sequenza()

# è il formato che Esplora risorse usa per "Copia"
def scrivi_file(percorsi: list[Path]) -> int:
    intestazione = struct.pack("IiiII", 20, 0, 0, 0, 1)
    nomi = ("\0".join(str(p) for p in percorsi) + "\0\0").encode("utf-16-le")
    apri_appunti()
    try:
        win32clipboard.EmptyClipboard()
        win32clipboard.SetClipboardData(win32clipboard.CF_HDROP, intestazione + nomi)
    finally: 
        win32clipboard.CloseClipboard()
    return numero_sequenza()