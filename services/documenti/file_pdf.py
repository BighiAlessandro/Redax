# PDF e immagini → testo anonimizzato. Al chatbot basta leggere il contenuto:
# tutto diventa un .txt con i segnaposto della mappa comune, così il ripristino funziona sempre.
from collections import Counter
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageOps

from services.motore.anonimizzatore import anonimizza
from services.windows.ocr import leggi_immagine

# Una pagina scansionata ha al massimo il numero di pagina come testo: sotto questa soglia si usa l'OCR.
MINIMO_CARATTERI = 20

def serve_ocr(testo: str) ->bool:
    return len("".join(testo.split())) < MINIMO_CARATTERI

# I separatori --- Pagina N --- servono al chatbot:
# se gli chiedi "cosa dice pagina 3?", sa rispondere. Non contengono dati, quindi il modello li ignora.
def unisci_pagine(pagine: list[str]) -> str:
    blocchi = []
    for numero, testo in enumerate(pagine, start=1):
        testo = testo.replace("\r\n", "\n").strip()
        blocchi.append(f"--- Pagina {numero} ---\n{testo}")
    return "\n\n".join(blocchi)

def ripara_codifica(testo: str) -> str:
    # Alcuni programmi salvano il PDF con la codifica di Windows dichiarando quella del Mac: "à" diventa "‡".
    # "‡" in un documento italiano non c'è mai: solo allora si converte (sui PDF sani "€" diventerebbe "Û").
    if "\u2021" not in testo:
        return testo
    try:
        return testo.encode("mac_roman").decode("cp1252")
    except UnicodeError:
        return testo  # caratteri che non tornano indietro: meglio il testo com'è che uno rovinato

def pagine_pdf(origine: Path) -> list[str]:
    pagine = []
    documento = pdfium.PdfDocument(str(origine))
    try:
        for pagina in documento:
            testo = pagina.get_textpage().get_text_range() # estrae tutto il testo "vero" della pagina
            testo = ripara_codifica(pagina.get_textpage().get_text_range())
            if serve_ocr(testo):
                # Pagina scansionata -> Immagine -> leggiamo con OCR
                testo = leggi_immagine(pagina.render(scale=2).to_pil())
            pagine.append(testo)
    finally:
        documento.close()
    return pagine

def anonimizza_documento(analizzatore, mappa, origine: Path, destinazione: Path) -> Counter:
    if origine.suffix.lower() == ".pdf":
        pagine = pagine_pdf(origine)
    else:
        with Image.open(origine) as immagine:
            # Le foto del telefono sono salvate "di lato" con un'etichetta EXIF che dice come girarle.
            pagine = [leggi_immagine(ImageOps.exif_transpose(immagine))]

    nuovo, conteggio = anonimizza(analizzatore, mappa, unisci_pagine(pagine))
    destinazione.write_text(nuovo, encoding="utf-8")
    return conteggio