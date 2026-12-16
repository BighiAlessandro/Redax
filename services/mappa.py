# Tipi in cui gli spazi non contano: "IT60 X054..." e "IT60X054..." sono lo stesso IBAN.
SENZA_SPAZI = {"IBAN", "CF", "PIVA", "TELEFONO", "CARTA", "TARGA"}

def normalizza(tipo:str, valore: str) -> str:
    """Forma usata solo per confrontare: maiuscole/minuscole e spazi in più non contano."""
    if tipo in SENZA_SPAZI:
        return "".join(valore.split()).casefold()
    return " ".join(valore.split()).casefold()

class Mappa:
    def __init__(self):
        self.numeri = {}    # (tipo, valore normalizzato) -> numero
        self.originali = {} # (tipo, numero) -> valore come scritto la prima volta
        self.contatori = {} # tipo -> ultimo numero usato

    def segnaposto_per(self, tipo: str, valore:str) -> str:
        chiave = (tipo, normalizza(tipo, valore))
        numero = self.numeri.get(chiave)
        if numero is None:
            numero = self.contatori.get(tipo, 0) + 1
            self.contatori[tipo] = numero
            self.numeri[chiave] = numero
            self.originali[(tipo, numero)] = valore.strip()
        return f"[{tipo}_{numero}]"

    def valore_di(self, tipo: str, numero: int) -> str | None:
        return self.originali.get((tipo, numero))

    def svuota(self) -> None:
        self.numeri.clear()
        self.originali.clear()
        self.contatori.clear()

    def in_dati(self) -> dict:
        # Basta salvare le voci: chiavi normalizzate e contatori si ricostruiscono al caricamento.
        voci = [[tipo, numero, valore] for (tipo, numero), valore in self.originali.items()]
        return {"voci": voci}

    @classmethod
    def da_dati(cls, dati: dict) -> "Mappa":
        mappa = cls()
        for tipo, numero, valore in dati["voci"]:
            mappa.numeri[(tipo, normalizza(tipo, valore))] = numero
            mappa.originali[(tipo, numero)] = valore
            mappa.contatori[tipo] = max(mappa.contatori.get(tipo, 0), numero)
        return mappa