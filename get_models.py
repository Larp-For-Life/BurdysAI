"""Downloads the speech models into models/ (about 0.8 GB). Safe to run again."""
import os

os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"] = "1"  # public files, so never send a saved login
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
from huggingface_hub import hf_hub_download, snapshot_download

from burdys.config import ROOT, load

MODELS = ROOT / "models"
# Fixed versions, because a newer upload can work differently. Test before changing them (tests/check_hearing.py --robot).
PARAKEET, SILERO = "676e7dfc730a954fba4463b3c03611ab513fa273", "4eb445749f1adca3812a6a971e870c7d344d733d"
PIPER = "97f2183611472245675bc257b5849a85ad0e853e"

print("Speech recognition: Parakeet v3")
snapshot_download("istupakov/parakeet-tdt-0.6b-v3-onnx", revision=PARAKEET, token=False, local_dir=MODELS / "parakeet-v3",
                  allow_patterns=["*.int8.onnx", "config.json", "vocab.txt"])
print("Voice detection for the wake word: Silero")
hf_hub_download("istupakov/silero-vad-onnx", "silero_vad.onnx", revision=SILERO, token=False, local_dir=MODELS / "silero")
for voice in load()["voices"].values():
    print("Voice:", voice)
    region, person, quality = voice.split("-")
    for ext in (".onnx", ".onnx.json"):
        target = MODELS / "piper" / (voice + ext)
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            got = hf_hub_download("rhasspy/piper-voices", revision=PIPER, token=False,
                                  filename=f"{region[:2]}/{region}/{person}/{quality}/{voice}{ext}")
            target.write_bytes(open(got, "rb").read())
print("Speech models are ready.")
