"""
services/documenti/          # dai file al testo: al chatbot basta il contenuto, tutto diventa un .txt
├── file.py                  # smistamento per estensione + anonimizzazione del file (usato da app, prove e banco)
├── file_office.py           # Word ed Excel → testo
└── file_pdf.py              # PDF → testo, con OCR per le pagine scansionate
"""
