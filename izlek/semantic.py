# Legacy benchmark module. Production uses retrieval.py and grounded.py.
"""Optional local MiniLM re-ranking. No model or data is fetched at runtime."""
from __future__ import annotations

from functools import lru_cache
from importlib.util import find_spec
import logging
import os
from pathlib import Path
from threading import Lock

from . import MODELS

MODEL_DIR = Path(os.environ.get("IZLEK_MODEL_DIR", MODELS / "minilm"))
MAX_CANDIDATES = 40
MIN_SIMILARITY = 0.645
MIN_MARGIN = 0.055
_lock = Lock()


@lru_cache(maxsize=1)
def available():
    return (os.environ.get("IZLEK_SEMANTIC", "1") != "0"
            and (MODEL_DIR / "model_quantized.onnx").is_file()
            and (MODEL_DIR / "tokenizer.json").is_file()
            and all(find_spec(m) for m in ("numpy", "tokenizers", "onnxruntime")))


@lru_cache(maxsize=1)
def _load():
    # Only immutable model objects are cached. No document vectors survive a query.
    import onnxruntime as ort
    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_file(str(MODEL_DIR / "tokenizer.json"))
    tokenizer.enable_truncation(128)
    tokenizer.enable_padding(pad_id=1, pad_token="<pad>")
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    engine = ort.InferenceSession(str(MODEL_DIR / "model_quantized.onnx"),
                                  sess_options=options, providers=["CPUExecutionProvider"])
    return tokenizer, engine


def _vectors(texts):
    import numpy as np
    tokenizer, engine = _load()
    outputs = []
    for start in range(0, len(texts), 10):
        batch = tokenizer.encode_batch(texts[start:start + 10])
        ids = np.asarray([item.ids for item in batch], dtype=np.int64)
        mask = np.asarray([item.attention_mask for item in batch], dtype=np.int64)
        encoded = engine.run(None, {"input_ids": ids, "attention_mask": mask,
                                    "token_type_ids": np.zeros_like(ids)})[0]
        summed = (encoded * mask[:, :, None]).sum(axis=1)
        pooled = summed / np.maximum(mask.sum(axis=1, keepdims=True), 1)
        outputs.append(pooled / np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-9))
    return np.vstack(outputs)


def best_match(question: str, quotes: list[str], *, evidence: list[float] | None = None):
    """Select one original candidate or abstain on weak/ambiguous similarity."""
    if not quotes or not available():
        return None
    try:
        with _lock:
            vectors = _vectors([question, *quotes[:MAX_CANDIDATES]])
            scores = vectors[1:] @ vectors[0]
            indices = scores.argsort()[::-1]
            best = int(indices[0])
            # With two lexical anchors and verified field constraints,
            # accept more paraphrases, preserving the ambiguity margin.
            strength = evidence[best] if evidence is not None else 0
            minimum = 0.525 if strength >= 2 else MIN_SIMILARITY
            if scores[best] < minimum:
                return None
            if len(indices) > 1 and scores[best] - scores[indices[1]] < MIN_MARGIN:
                return None
            return best
    except Exception as exc:
        # A broken optional backend must never become an affirmative answer.
        logging.getLogger(__name__).warning("MiniLM unavailable (%s)", type(exc).__name__)
        return None
