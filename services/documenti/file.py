# Smistamento unico dei file: in base all'estensione si sceglie come leggerli.
# Lo usano l'app, lo script di prova e il banco: se cambia la lettura, cambia per tutti.
from collections import Counter
from pathlib import Path

from PIL import Image, ImageOps

from services.documenti.file_office import testo_docx, testo_xlsx
from services.documenti.file_pdf import pagine_pdf, unisci_pagine
from services.motore.anonimizzatore import anonimizza
from services.windows.ocr import leggi_immagine

ESTENSIONI_IMMAGINE = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"}
ESTENSIONI_SUPPORTATE = {".pdf", ".docx", ".xlsx"} | ESTENSIONI_IMMAGINE

def testo_immagine(origine: Path) -> str:
    with Image.open(origine) as immagine:
        # Le foto del telefono sono salvate "di lato" con un'etichetta EXIF che dice come girarle.
        return unisci_pagine([leggi_immagine(ImageOps.exif_transpose(immagine))])


def testo_documento(origine: Path) -> str:
    estensione = origine.suffix.lower()  # ".PDF" e ".pdf" sono lo stesso file
    if estensione == ".pdf":
        return unisci_pagine(pagine_pdf(origine))
    if estensione in ESTENSIONI_IMMAGINE:
        return testo_immagine(origine)
    if estensione == ".docx":
        return testo_docx(origine)
    if estensione == ".xlsx":
        return testo_xlsx(origine)
    raise ValueError(f"Tipo di file non supportato: {estensione}")


def anonimizza_documento(analizzatore, mappa, origine: Path, destinazione: Path) -> Counter:
    nuovo, conteggio = anonimizza(analizzatore, mappa, testo_documento(origine))
    destinazione.write_text(nuovo, encoding="utf-8")
    return conteggio