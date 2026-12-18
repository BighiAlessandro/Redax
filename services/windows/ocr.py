# OCR di Windows (lo stesso dello Strumento di cattura): integrato, gratuito, gira in locale.
from PIL import Image
import winocr

def leggi_immagine(immagine: Image.Image) -> str:
    risultato = winocr.recognize_pil_sync(immagine, "it")
    # Il campo "text" unisce le righe con uno spazio: ricomponiamo noi le righe per non perdere gli a capo.
    return "\n".join(riga["text"] for riga in risultato["lines"])