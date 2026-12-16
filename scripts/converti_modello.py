# Converte RizzoPII in ONNX quantizzato int8. Si usa una volta sola, in un ambiente a parte:
#   conda create -n redax-converti python=3.12 -y
#   conda activate redax-converti
#   pip install -r requirements-conversione.txt
#   python -m scripts.converti_modello
import tempfile
from pathlib import Path

from optimum.onnxruntime import ORTModelForTokenClassification, ORTQuantizer
from optimum.onnxruntime.configuration import AutoQuantizationConfig
from transformers import AutoTokenizer

from config import CARTELLA_MODELLO

MODELLO = "rizzoaiacademy/rizzo-pii-0.3B"
# Versione fissa: un aggiornamento del modello su Hugging Face non deve cambiare i risultati senza saperlo.
REVISIONE = "c21b36ac2784f837737a408be9f5273ea48847e4"

with tempfile.TemporaryDirectory() as temporanea:
    cartella_onnx = Path(temporanea)
    print("Esportazione in ONNX...")
    modello = ORTModelForTokenClassification.from_pretrained(MODELLO, revision=REVISIONE, export=True)
    modello.save_pretrained(cartella_onnx)

    print("Quantizzazione int8...")
    # avx2 dinamica: va su qualsiasi CPU Intel/AMD recente e non servono dati di calibrazione.
    configurazione = AutoQuantizationConfig.avx2(is_static=False, per_channel=True)
    ORTQuantizer.from_pretrained(cartella_onnx).quantize(save_dir=CARTELLA_MODELLO, quantization_config=configurazione)

AutoTokenizer.from_pretrained(MODELLO, revision=REVISIONE).save_pretrained(CARTELLA_MODELLO)
dimensione = (CARTELLA_MODELLO / "model_quantized.onnx").stat().st_size / 1e6
print(f"Fatto: {CARTELLA_MODELLO} ({dimensione:.0f} MB)")
