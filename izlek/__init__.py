"""İzlek — local document question answering."""
from pathlib import Path
import os

ROOT = Path(__file__).resolve().parent.parent
MODELS = ROOT / "models"
if os.name == "nt" and all((MODELS / (lang + ".traineddata")).exists() for lang in ("tur", "eng")):
    # Some Windows builds of Tesseract decode an ANSI environment path as
    # UTF-8 on import. A relative path keeps non-ASCII parent names out of it.
    try:
        default_path = os.path.relpath(MODELS)
    except ValueError:  # Project and current directory on different drives
        default_path = str(MODELS)
    os.environ.setdefault("TESSDATA_PREFIX", default_path)
