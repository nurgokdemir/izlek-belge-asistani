"""Optional live acceptance checks. Supply three local, non-distributed images."""
from argparse import ArgumentParser
from pathlib import Path
import sys

from live_ollama import run


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("digit", type=Path, help="Photograph of the handwritten digit 3")
    parser.add_argument("first", type=Path, help="First Turkish assessment screenshot")
    parser.add_argument("second", type=Path, help="Second Turkish assessment screenshot")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    suite = [
        (args.digit.resolve(strict=True), [
            ("resimdeki rkam nedir", "^3$"),
            ("resimde yazan rakam ned,r", "^3$"),
            ("bu ne resmi", "^3$"),
            ("Yüklediğim fotoğrafta hangi sayı var?", "^3$"),
            ("Bu sayıyı kim yazmış?", None),
        ]),
        (args.first.resolve(strict=True), [
            ("Projenin teslim süresi kaç gün?", r"\b7\s*gün"),
            ("Tahmini çalışma süresi kaç saat?", r"25\s*[-–]\s*35"),
            ("Hangi dosya formatlarını desteklemeli?", r"PDF.*JP.*PNG"),
            ("Proje bütçesi kaç TL?", None),
        ]),
        (args.second.resolve(strict=True), [
            ("Projeyi nasıl teslim edeceğim?", "GitHub"),
            ("Demo videosu ne kadar sürmeli?", r"3\s*[-–]\s*5"),
            ("Projenin kesin teslim tarihi nedir?", None),
            ("Hangi e-posta adresine soru sorabilirim?", None),
        ]),
    ]
    return 0 if run(args.port, suite) else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
