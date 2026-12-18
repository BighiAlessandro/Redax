from PIL import Image, ImageDraw, ImageFont

from services.documenti.file import anonimizza_documento
from services.documenti.file_pdf import serve_ocr, unisci_pagine, ripara_codifica
from services.motore.mappa import Mappa


def immagine_con_testo(*righe: str) -> Image.Image:
    # Un "foglio" bianco con testo nero, una riga ogni 100 pixel: come una scansione pulita.
    immagine = Image.new("RGB", (1400, 100 + 100 * len(righe)), "white")
    disegno = ImageDraw.Draw(immagine)
    carattere = ImageFont.truetype("arial.ttf", 40)
    for numero, riga in enumerate(righe):
        disegno.text((40, 40 + 100 * numero), riga, fill="black", font=carattere)
    return immagine


# --- Calcoli: niente modello, niente OCR ---

def test_pagina_con_testo_non_serve_ocr():
    assert not serve_ocr("Fattura n. 12 intestata a Anna Bianchi")


def test_pagina_vuota_o_quasi_serve_ocr():
    assert serve_ocr("")
    assert serve_ocr("  \r\n 3 \n")  # solo il numero di pagina
    assert serve_ocr("Pag. 2 di 5 ")


def test_unisci_pagine():
    assert unisci_pagine(["Prima", "Seconda"]) == "--- Pagina 1 ---\nPrima\n\n--- Pagina 2 ---\nSeconda"


def test_unisci_pagine_a_capo_di_windows():
    # pdfium restituisce "\r\n": nel .txt vogliamo "\n"
    assert unisci_pagine(["riga 1\r\nriga 2"]) == "--- Pagina 1 ---\nriga 1\nriga 2"


# --- Giro completo: OCR di Windows + modello ---

def test_immagine(analizzatore, tmp_path):
    immagine_con_testo("Contratto con Mario Rossi", "IBAN IT60X0542811101000000123456").save(tmp_path / "a.png")
    conteggio = anonimizza_documento(analizzatore, Mappa(), tmp_path / "a.png", tmp_path / "a.txt")
    testo = (tmp_path / "a.txt").read_text(encoding="utf-8")
    assert "Mario Rossi" not in testo and "[PERSONA_1]" in testo and "[IBAN_1]" in testo
    assert conteggio["PERSONA"] == 1 and conteggio["IBAN"] == 1


def test_foto_ruotata_exif(analizzatore, tmp_path):
    # Come le foto del telefono: pixel girati di 90° + etichetta EXIF Orientation = 6 che dice come raddrizzarla.
    immagine = immagine_con_testo("Contratto con Mario Rossi").rotate(90, expand=True)
    exif = Image.Exif()
    exif[0x0112] = 6  # 0x0112 è il numero dell'etichetta "Orientation"
    immagine.save(tmp_path / "f.jpg", exif=exif)
    anonimizza_documento(analizzatore, Mappa(), tmp_path / "f.jpg", tmp_path / "f.txt")
    assert "[PERSONA_1]" in (tmp_path / "f.txt").read_text(encoding="utf-8")


def test_pdf_scansionato(analizzatore, tmp_path):
    # Pillow salva l'immagine come PDF senza testo dentro: proprio come uno scanner.
    immagine_con_testo("Contratto con Mario Rossi").save(tmp_path / "s.pdf")
    anonimizza_documento(analizzatore, Mappa(), tmp_path / "s.pdf", tmp_path / "s.txt")
    testo = (tmp_path / "s.txt").read_text(encoding="utf-8")
    assert testo.startswith("--- Pagina 1 ---") and "[PERSONA_1]" in testo

def test_ripara_codifica_mac():
    assert ripara_codifica("Modalit‡ di pagamento, líacquirente Ë tenuto") == "Modalità di pagamento, l’acquirente è tenuto"


def test_ripara_codifica_lascia_i_pdf_sani():
    assert ripara_codifica("Totale € 11,00, quantità 21") == "Totale € 11,00, quantità 21"