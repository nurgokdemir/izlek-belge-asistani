"""Download a pinned, non-executable ONNX model and tokenizer. No user data is sent."""
from hashlib import sha256
from pathlib import Path
import tempfile
from urllib.request import urlopen

REVISION = "2c4055b12046f11709e9df2c122e59ffbdc2f900"
BASE = "https://huggingface.co/Xenova/paraphrase-multilingual-MiniLM-L12-v2/resolve/" + REVISION + "/"
FILES = {
    "onnx/model_quantized.onnx": "66fc00f5f29afcaff34092e1bdd20008ca3918265a82fb9695a551e510cc4ebc",
    "tokenizer.json": "b60b6b43406a48bf3638526314f3d232d97058bc93472ff2de930d43686fa441",
}


def install(folder):
    folder.mkdir(parents=True, exist_ok=True)
    for name, expected in FILES.items():
        destination = folder / Path(name).name
        if destination.is_file() and sha256(destination.read_bytes()).hexdigest() == expected:
            print("OK", destination.name)
            continue
        print("Downloading", name, flush=True)
        with tempfile.TemporaryDirectory(dir=folder) as temp:
            staged = Path(temp) / destination.name
            digest = sha256()
            with urlopen(BASE + name, timeout=90) as response, staged.open("wb") as stream:
                while chunk := response.read(1024 * 1024):
                    digest.update(chunk)
                    stream.write(chunk)
            if digest.hexdigest() != expected:
                raise ValueError("Unexpected file digest for " + name)
            staged.replace(destination)
        print("OK", destination.name)


if __name__ == "__main__":
    install(Path(__file__).resolve().parents[1] / "models" / "minilm")
