from services.windows.archivio_mappa import carica_mappa, salva_mappa
from services.motore.mappa import Mappa

def test_andata_e_ritorno(tmp_path):
    m = Mappa()
    m.segnaposto_per("PERSONA", "Mario Rossi")
    salva_mappa(m, tmp_path / "mappa.bin")
    assert carica_mappa(tmp_path / "mappa.bin").valore_di("PERSONA", 1) == "Mario Rossi"


def test_niente_in_chiaro(tmp_path):
    m = Mappa()
    m.segnaposto_per("PERSONA", "Mario Rossi")
    salva_mappa(m, tmp_path / "mappa.bin")
    assert b"Mario" not in (tmp_path / "mappa.bin").read_bytes()


def test_file_mancante(tmp_path):
    assert carica_mappa(tmp_path / "nessuno.bin").valore_di("PERSONA", 1) is None


def test_crea_la_cartella_e_niente_file_temporanei(tmp_path):
    percorso = tmp_path / "Redax" / "mappa.bin"
    m = Mappa()
    m.segnaposto_per("PERSONA", "Niccolò Città")
    salva_mappa(m, percorso)
    assert [f.name for f in percorso.parent.iterdir()] == ["mappa.bin"]
    assert carica_mappa(percorso).valore_di("PERSONA", 1) == "Niccolò Città"