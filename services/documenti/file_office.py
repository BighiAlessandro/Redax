# Word ed Excel -> testo. Come per i PDF, al chatbot basta il contenuto: la formattazione si perde.
from pathlib import Path

from docx import Document
from docx.table import Table
from openpyxl import load_workbook

SEPARATORE = " | "

def righe_tabella(tabella: Table) -> list[str]:
    righe = []
    for riga in tabella.rows:
        celle = []
        for cella in riga.cells:
            testo = cella.text.strip()
            if testo and (not celle or celle[-1] != testo):
                celle.append(testo)
        if celle:
            righe.append(SEPARATORE.join(celle))
    return righe

def testo_docx(origine: Path) -> str:
    documento = Document(origine)
    righe = []
    # iter_inner_content: paragrafi e tabelle nell'ordine in cui stanno nel documento.
    for blocco in documento.iter_inner_content():
        if isinstance(blocco, Table):
            righe += righe_tabella(blocco)
        else:
            righe.append(blocco.text.strip())
     # Intestazione e piè di pagina: spesso c'è la ragione sociale. Basta la prima sezione, le altre li ripetono.
    sezione = documento.sections[0]
    for parte in (sezione.header, sezione.footer):
        righe += [p.text.strip() for p in parte.paragraphs]
    return "\n".join(riga for riga in righe if riga)

def testo_xlsx(origine: Path) -> str:
    # data_only: il valore calcolato delle formule, non "=A1*2". read_only: veloce anche sui file grandi.
    cartella = load_workbook(origine, read_only=True, data_only=True)
    try:
        blocchi = []
        for foglio in cartella.worksheets:
            righe = []
            for valori in foglio.iter_rows(values_only=True):
                celle = [str(v).strip() for v in valori if v is not None and str(v).strip()]
                if celle:
                    righe.append(SEPARATORE.join(celle))
            if righe:
                blocchi.append(f"--- Foglio {foglio.title} ---\n" + "\n".join(righe))
    finally:
        cartella.close()  # read_only tiene il file aperto: su Windows resterebbe bloccato
    return "\n\n".join(blocchi)