"""
services/motore/             # dal testo ai segnaposto e ritorno: Python puro, niente Windows
├── rizzo.py                 # il modello RizzoPII (ONNX), letto a finestre di 30 parole
├── riconoscimento.py        # modello + regole (Presidio, aziende, titoli, IBAN a gruppi) → dati trovati
├── mappa.py                 # valore ↔ segnaposto ([PERSONA_1]...)
└── anonimizzatore.py        # anonimizza / ripristina un testo
"""
