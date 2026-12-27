"""Measure only the classifier, without image segmentation, on the MNIST test split."""
import argparse
import hashlib
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from izlek.digits import predict


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("data", type=Path)
    data = parser.parse_args().data
    if hashlib.sha256(data.read_bytes()).hexdigest() != "731c5ac602752760c8e48fbffcf8c3b850d9dc2a2aedcf2cc48468fc17b673d1":
        raise ValueError("Unexpected MNIST checksum")
    with np.load(data, allow_pickle=False) as dataset:
        x, y = dataset["x_test"], dataset["y_test"]
    outputs = np.concatenate([predict(a.astype("float32") / 255)
                              for a in np.array_split(x, 100)])
    predicted = outputs.argmax(axis=1)
    for digit in range(10):
        mask = y == digit
        print(f"{digit}: {(predicted[mask] == digit).sum()}/{mask.sum()}")
    print(f"MNIST test split: {(predicted == y).sum()}/{len(y)} ({(predicted == y).mean():.2%})")


if __name__ == "__main__":
    main()
