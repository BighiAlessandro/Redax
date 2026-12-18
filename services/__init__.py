"""
Redax: architettura.

app.py                       # icona, scorciatoia, ripristino automatico: usa i tre pacchetti qui sotto
config.py                    # costanti (cartelle, modello, soglie, scorciatoia, porta)
services/
├── motore/                  # dal testo ai segnaposto e ritorno: Python puro, niente Windows
├── documenti/               # dai file (PDF, immagini, Word, Excel) al testo
└── windows/                 # appunti, cifratura della mappa, OCR: solo Windows

Le dipendenze vanno in un verso solo: documenti usa motore e windows, windows usa motore (la Mappa da salvare),
motore non usa nessuno dei due.
Così il motore si prova da solo e potrebbe girare anche fuori da Windows.
"""
