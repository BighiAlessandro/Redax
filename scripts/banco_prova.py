# Banco di prova: quanti dati sensibili copre il motore, su testi e documenti con le risposte attese.
# Uso: python -m scripts.banco_prova            (riepilogo, dati scoperti, confronto col giro precedente)
#      python -m scripts.banco_prova --dettagli  (anche l'elenco completo dei falsi positivi)
#      python -m scripts.banco_prova --modello modelli\<cartella>  (prova un altro modello: confronto senza salvare)
#
# banco/testi/<area>_<nome>.txt : testo con i dati segnati, es. "Gentile [[PERSONA: Luca Bianchi]], ..."
# banco/documenti/<nome>.pdf|.png|.jpg + <nome>.attesi.txt : un dato per riga, "TIPO: valore"
# prove/banco/ (fuori da git): stessa struttura, per documenti con dati veri.
import csv
import json
import re
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageOps

from services.documenti.file_pdf import pagine_pdf, unisci_pagine
from services.motore.riconoscimento import TIPI, crea_analizzatore, rileva
from services.windows.ocr import leggi_immagine

RADICE = Path(__file__).parent.parent
CARTELLE = [RADICE / "banco", RADICE / "prove" / "banco"]
RISULTATI = RADICE / "banco" / "risultati"
SEGNO = re.compile(r"\[\[([A-Z]+):\s*(.+?)\]\]")
TIPI_VALIDI = set(TIPI.values())
ESTENSIONI_DOCUMENTO = {".pdf", ".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"}


def leggi_segnato(segnato: str, nome: str) -> tuple[str, list[tuple[int, int, str]]]:
    # Toglie i segni [[TIPO: valore]] e ricorda dove stava ogni valore nel testo pulito.
    pezzi, attesi, ultimo, lunghezza = [], [], 0, 0
    for segno in SEGNO.finditer(segnato):
        tipo, valore = segno.group(1), segno.group(2)
        if tipo not in TIPI_VALIDI:
            sys.exit(f"{nome}: tipo sconosciuto [[{tipo}: ...]] (validi: {', '.join(sorted(TIPI_VALIDI))})")
        prima = segnato[ultimo:segno.start()]
        pezzi += [prima, valore]
        lunghezza += len(prima)
        attesi.append((lunghezza, lunghezza + len(valore), tipo))
        lunghezza += len(valore)
        ultimo = segno.end()
    pezzi.append(segnato[ultimo:])
    return "".join(pezzi), attesi


def attesi_da_elenco(testo: str, elenco: str, nome: str) -> list[tuple[int, int, str]]:
    # Ogni "TIPO: valore" vale per tutte le volte che il valore compare (spazi e a capo flessibili).
    attesi = []
    for riga in elenco.splitlines():
        if not riga.strip() or riga.startswith("#"):
            continue
        tipo, valore = (parte.strip() for parte in riga.split(":", 1))
        if tipo not in TIPI_VALIDI:
            sys.exit(f"{nome}: tipo sconosciuto '{tipo}'")
        modello = r"\s+".join(re.escape(parola) for parola in valore.split())
        trovati = list(re.finditer(modello, testo))
        if not trovati:
            print(f"  ATTENZIONE {nome}: '{valore}' non compare nel testo estratto")
        attesi += [(m.start(), m.end(), tipo) for m in trovati]
    return attesi


def testo_documento(percorso: Path) -> str:
    # Come lo legge Redax (Task 8): così il banco segue ogni modifica all'estrazione.
    if percorso.suffix.lower() == ".pdf":
        return unisci_pagine(pagine_pdf(percorso))
    with Image.open(percorso) as immagine:
        return unisci_pagine([leggi_immagine(ImageOps.exif_transpose(immagine))])


def carica_casi() -> list[dict]:
    casi = []
    for cartella in CARTELLE:
        for percorso in sorted((cartella / "testi").glob("*.txt")):
            testo, attesi = leggi_segnato(percorso.read_text(encoding="utf-8"), percorso.name)
            area = percorso.stem.split("_")[0]
            casi.append({"nome": percorso.stem, "area": area, "testo": testo, "attesi": attesi})
        for percorso in sorted((cartella / "documenti").glob("*")):
            if percorso.suffix.lower() not in ESTENSIONI_DOCUMENTO:
                continue
            elenco = percorso.with_name(percorso.stem + ".attesi.txt")
            if not elenco.exists():
                print(f"  ATTENZIONE {percorso.name}: manca {elenco.name}, lo salto")
                continue
            testo = testo_documento(percorso)
            attesi = attesi_da_elenco(testo, elenco.read_text(encoding="utf-8"), percorso.name)
            casi.append({"nome": percorso.stem, "area": "documenti", "testo": testo, "attesi": attesi})
    return casi


def valuta(analizzatore, caso: dict) -> tuple[list[dict], list[dict]]:
    testo = caso["testo"]
    trovati = rileva(analizzatore, testo)
    coperto = [None] * len(testo)  # per ogni carattere: il tipo che lo copre
    for r in trovati:
        for i in range(r.start, r.end):
            coperto[i] = TIPI[r.entity_type]
    esiti = []
    conteggio = Counter()
    for inizio, fine, tipo in caso["attesi"]:
        caratteri = [i for i in range(inizio, fine) if not testo[i].isspace()]
        coperti = [i for i in caratteri if coperto[i]]
        stato = "coperto" if len(coperti) == len(caratteri) else "parziale" if coperti else "perso"
        valore = testo[inizio:fine]
        scoperto = "".join(testo[i] if not coperto[i] else "*" for i in range(inizio, fine))
        tipi_trovati = sorted({coperto[i] for i in coperti})
        chiave = f"{caso['nome']}|{tipo}|{valore}|{conteggio[(tipo, valore)]}"
        conteggio[(tipo, valore)] += 1
        esiti.append({"chiave": chiave, "caso": caso["nome"], "area": caso["area"], "tipo": tipo, "valore": valore,
                      "stato": stato, "scoperto": scoperto, "etichetta_giusta": tipo in tipi_trovati})
    # Falso positivo: un risultato che non tocca nessun dato atteso.
    falsi = []
    for r in trovati:
        if not any(r.start < fine and inizio < r.end for inizio, fine, _ in caso["attesi"]):
            falsi.append({"chiave": f"{caso['nome']}|{TIPI[r.entity_type]}|{testo[r.start:r.end]}",
                          "caso": caso["nome"], "area": caso["area"], "tipo": TIPI[r.entity_type], "valore": testo[r.start:r.end]})
    return esiti, falsi


def stampa_tabella(titolo: str, esiti: list[dict], falsi: list[dict], chiave: str) -> None:
    print(f"\n{titolo}")
    print(f"  {'':<12}{'attesi':>7}{'coperti':>9}{'parziali':>9}{'persi':>7}{'copertura':>11}{'falsi +':>9}")
    gruppi = sorted({e[chiave] for e in esiti} | {f[chiave] for f in falsi})
    for gruppo in gruppi + ["TOTALE"]:
        scelti = [e for e in esiti if gruppo in ("TOTALE", e[chiave])]
        stati = Counter(e["stato"] for e in scelti)
        n_falsi = sum(1 for f in falsi if gruppo in ("TOTALE", f[chiave]))
        copertura = f"{100 * stati['coperto'] / len(scelti):.1f}%" if scelti else "-"
        print(f"  {gruppo:<12}{len(scelti):>7}{stati['coperto']:>9}{stati['parziale']:>9}{stati['perso']:>7}{copertura:>11}{n_falsi:>9}")


def confronta_col_precedente(esiti: list[dict], falsi: list[dict]) -> None:
    file_ultimo = RISULTATI / "ultimo.json"
    if not file_ultimo.exists():
        print("\nPrimo giro: nessun confronto.")
        return
    prima = json.loads(file_ultimo.read_text(encoding="utf-8"))
    stati_prima = {e["chiave"]: e["stato"] for e in prima["esiti"]}
    ordine = {"perso": 0, "parziale": 1, "coperto": 2}
    meglio = [e for e in esiti if e["chiave"] in stati_prima and ordine[e["stato"]] > ordine[stati_prima[e["chiave"]]]]
    peggio = [e for e in esiti if e["chiave"] in stati_prima and ordine[e["stato"]] < ordine[stati_prima[e["chiave"]]]]
    falsi_prima = Counter(f["chiave"] for f in prima["falsi"])
    falsi_ora = Counter(f["chiave"] for f in falsi)
    print(f"\nRispetto al giro del {prima['data']}:")
    print(f"  migliorati {len(meglio)}, peggiorati {len(peggio)}, falsi positivi nuovi {sum((falsi_ora - falsi_prima).values())}, "
          f"falsi positivi spariti {sum((falsi_prima - falsi_ora).values())}")
    for e in peggio:
        print(f"  PEGGIORATO {e['caso']}: {e['tipo']} '{e['valore']}' {stati_prima[e['chiave']]} -> {e['stato']}")
    for e in meglio:
        print(f"  migliorato {e['caso']}: {e['tipo']} '{e['valore']}' {stati_prima[e['chiave']]} -> {e['stato']}")
    for chiave in (falsi_ora - falsi_prima):
        print(f"  nuovo falso positivo {chiave.replace('|', ' ', 1).replace('|', ' ')}")


def salva(esiti: list[dict], falsi: list[dict], durata: float) -> None:
    RISULTATI.mkdir(parents=True, exist_ok=True)
    data = datetime.now().strftime("%Y-%m-%d %H:%M")
    (RISULTATI / "ultimo.json").write_text(json.dumps({"data": data, "esiti": esiti, "falsi": falsi}, ensure_ascii=False, indent=1), encoding="utf-8")
    stati = Counter(e["stato"] for e in esiti)
    storico = RISULTATI / "storico.csv"
    nuovo = not storico.exists()
    with storico.open("a", newline="", encoding="utf-8") as file:
        scrittore = csv.writer(file, delimiter=";")
        if nuovo:
            scrittore.writerow(["data", "attesi", "coperti", "parziali", "persi", "copertura_%", "falsi_positivi", "secondi"])
        scrittore.writerow([data, len(esiti), stati["coperto"], stati["parziale"], stati["perso"],
                            f"{100 * stati['coperto'] / len(esiti):.1f}", len(falsi), f"{durata:.1f}"])


def cartella_modello() -> Path | None:
    # --modello <cartella>: prova un modello diverso da quello di Redax.
    if "--modello" not in sys.argv:
        return None
    return Path(sys.argv[sys.argv.index("--modello") + 1])


def main() -> None:
    dettagli = "--dettagli" in sys.argv
    print("Carico modello e casi...")
    modello = cartella_modello()
    analizzatore = crea_analizzatore(modello) if modello else crea_analizzatore()
    casi = carica_casi()
    inizio = time.perf_counter()
    esiti, falsi = [], []
    for caso in casi:
        e, f = valuta(analizzatore, caso)
        esiti += e
        falsi += f
    durata = time.perf_counter() - inizio
    print(f"{len(casi)} casi, {len(esiti)} dati attesi, analizzati in {durata:.1f} s")

    stampa_tabella("Per tipo di dato", esiti, falsi, "tipo")
    stampa_tabella("Per area", esiti, falsi, "area")

    scoperti = [e for e in esiti if e["stato"] != "coperto"]
    print(f"\nDati rimasti in chiaro ({len(scoperti)}), '*' = parte coperta:")
    for e in scoperti:
        print(f"  {e['caso']:<28} {e['tipo']:<10} {e['stato']:<9} {e['scoperto']}")
    sbagliati = [e for e in esiti if e["stato"] == "coperto" and not e["etichetta_giusta"]]
    print(f"\nCoperti ma con l'etichetta sbagliata: {len(sbagliati)}")
    for e in sbagliati if dettagli else []:
        print(f"  {e['caso']:<28} {e['tipo']:<10} '{e['valore']}'")
    print(f"\nFalsi positivi: {len(falsi)} {dict(Counter(f['tipo'] for f in falsi).most_common())}")
    for f in falsi if dettagli else []:
        print(f"  {f['caso']:<28} {f['tipo']:<10} '{f['valore']}'")

    confronta_col_precedente(esiti, falsi)
    if modello:
        print("\nModello di prova: risultati non salvati, il confronto resta con il modello di Redax.")
        return
    salva(esiti, falsi, durata)


if __name__ == "__main__":
    main()
