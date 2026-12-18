import pytest
from docx import Document
from openpyxl import Workbook

from services.documenti.file import anonimizza_documento, testo_documento
from services.documenti.file_office import testo_docx, testo_xlsx
from services.motore.mappa import Mappa


def test_docx_paragrafi_e_tabelle_in_ordine(tmp_path):
    doc = Document()
    doc.add_paragraph("Contratto con Mario Rossi")
    tabella = doc.add_table(rows=1, cols=2)
    tabella.cell(0, 0).text = "IBAN"
    tabella.cell(0, 1).text = "IT60X0542811101000000123456"
    doc.add_paragraph("Firmato a Roma")
    doc.sections[0].footer.paragraphs[0].text = "Studio Bianchi S.r.l."
    doc.save(tmp_path / "a.docx")
    testo = testo_docx(tmp_path / "a.docx")
    # La tabella resta tra i due paragrafi, come nel documento: il chatbot legge il contesto giusto.
    assert testo.index("Mario Rossi") < testo.index("IBAN | IT60X0542811101000000123456") < testo.index("Firmato a Roma")
    assert "Studio Bianchi S.r.l." in testo


def test_xlsx_righe_e_fogli(tmp_path):
    wb = Workbook()
    wb.active.title = "Clienti"
    wb.active.append(["Nome", "IBAN"])
    wb.active.append(["Mario Rossi", "IT60X0542811101000000123456"])
    wb.create_sheet("Vuoto")
    wb.save(tmp_path / "a.xlsx")
    testo = testo_xlsx(tmp_path / "a.xlsx")
    assert "--- Foglio Clienti ---\nNome | IBAN\nMario Rossi | IT60X0542811101000000123456" in testo
    assert "Vuoto" not in testo


def test_xlsx_valori_non_formule(tmp_path):
    # openpyxl non calcola le formule (il valore lo salva Excel): qui basta che la formula non compaia.
    wb = Workbook()
    wb.active["A1"] = 2
    wb.active["A2"] = "=A1*2"
    wb.save(tmp_path / "f.xlsx")
    assert "=A1*2" not in testo_xlsx(tmp_path / "f.xlsx")


def test_docx_anonimizzato(analizzatore, tmp_path):
    doc = Document()
    doc.add_paragraph("Contratto con Mario Rossi")
    doc.save(tmp_path / "a.docx")
    conteggio = anonimizza_documento(analizzatore, Mappa(), tmp_path / "a.docx", tmp_path / "a.txt")
    testo = (tmp_path / "a.txt").read_text(encoding="utf-8")
    assert "Mario Rossi" not in testo and "[PERSONA_1]" in testo and conteggio["PERSONA"] == 1


def test_estensione_non_supportata(tmp_path):
    (tmp_path / "a.zip").write_bytes(b"")
    with pytest.raises(ValueError):
        testo_documento(tmp_path / "a.zip")