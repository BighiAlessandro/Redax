"""
services/
├── __init__.py
└── motore/                  
    ├── __init__.py          # dal testo ai segnaposto e ritorno: Python puro, niente Windows
    ├── rizzo.py             # il modello RizzoPII 
    ├── riconoscimento.py    # modello + regole → dati sensibili trovati
    ├── mappa.py             # valore ↔ segnaposto
    └── anonimizzatore.py    # anonimizza / ripristina
"""