"""Isolated dark handwritten digits on light paper. Local NumPy inference.

The classifier only sees an isolated, normalized ink trace. Restrict its use to
single-mark images: MNIST itself has neither a blank class nor an unknown class.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
from PIL import Image, ImageFilter, ImageOps

from . import MODELS


@lru_cache(maxsize=1)
def _weights():
    with np.load(MODELS / "digits.npz", allow_pickle=False) as data:
        return dict(data)


def predict(batch: np.ndarray) -> np.ndarray:
    """Return class probabilities for a batch of 28×28 white-on-black samples."""
    weights = _weights()
    x = np.asarray(batch, dtype=np.float32)[:, None]
    for layer in ("0", "3"):
        w, b = weights[layer + ".weight"], weights[layer + ".bias"]
        n, c, h, width = x.shape
        k = w.shape[-1]
        x = np.pad(x, ((0, 0), (0, 0), (k // 2,) * 2, (k // 2,) * 2))
        tiles = np.lib.stride_tricks.sliding_window_view(x, (k, k), axis=(2, 3))
        cols = tiles.transpose(0, 2, 3, 1, 4, 5).reshape(-1, c * k * k)
        x = cols @ w.reshape(len(b), -1).T + b
        x = x.reshape(n, h // 2, 2, width // 2, 2, -1).max(axis=(2, 4))
        x = np.maximum(x.transpose(0, 3, 1, 2), 0)
    x = np.maximum(x.reshape(n, -1) @ weights["7.weight"].T + weights["7.bias"], 0)
    x = x @ weights["10.weight"].T + weights["10.bias"]
    probs = np.exp(x - x.max(axis=1, keepdims=True))
    return probs / probs.sum(axis=1, keepdims=True)


def _components(mask):
    """Group overlapping horizontal ink runs using 8-connectivity."""
    edges = np.diff(np.pad(mask, ((0, 0), (1, 1))).astype(np.int8), axis=1)
    rows, starts = np.nonzero(edges == 1)
    ends = np.nonzero(edges == -1)[1]
    if len(rows) > 14000:
        return []
    parent = list(range(len(rows)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    prev, current, y_old = [], [], -2
    runs = list(zip(rows.tolist(), starts.tolist(), ends.tolist()))
    for i, (y, left, right) in enumerate(runs):
        if y != y_old:
            prev, current = current if y == y_old + 1 else [], []
            y_old, start = y, 0
        while start < len(prev) and runs[prev[start]][2] < left:
            start += 1
        for j in range(start, len(prev)):
            k = prev[j]
            if runs[k][1] > right:
                break
            parent[root(k)] = root(i)
        current.append(i)
    groups = {}
    for i, run in enumerate(runs):
        groups.setdefault(root(i), []).append(run)
    return list(groups.values())


def _isolate(mask):
    h, w = mask.shape
    if not .00035 < mask.mean() < .18:
        return None
    joined = np.asarray(Image.fromarray(mask.astype("uint8")).filter(ImageFilter.MaxFilter(3)))
    candidates = []
    for runs in _components(joined):
        y0, y1 = runs[0][0], runs[-1][0] + 1
        if y1 - y0 < h * .105:
            continue
        x0, x1 = min(r[1] for r in runs), max(r[2] for r in runs)
        # Edge shadows and bindings often extend right out of the frame.
        if x0 == 0 or y0 == 0 or x1 == w or y1 == h:
            continue
        cx, cy = (x0 + x1) / (2 * w), (y0 + y1) / (2 * h)
        if not (.115 < cx < .885 and .08 < cy < .92):
            continue
        if x1 - x0 > .85 * w or y1 - y0 > .965 * h:
            continue
        candidates.append((y1 - y0, x1 - x0, x0, y0, runs))
    if not candidates:
        return None
    candidates.sort(reverse=True)
    height, width, x0, y0, runs = candidates[0]
    if height < h * .17 or not .095 < width / height < 1.18:
        return None
    if len(candidates) > 1 and candidates[1][0] > .4 * height:
        return None
    trace = np.zeros((height, width), dtype=bool)
    for y, left, right in runs:
        trace[y - y0, left - x0:right - x0] = mask[y, left:right]
    if not .004 < trace.mean() < .74:
        return None
    # A page of small text surrounding one large mark is not a digit photo.
    pad = height // 6
    around = mask[max(0, y0-pad):y0+height+pad, max(0, x0-pad):x0+width+pad]
    if around.sum() > 1.8 * trace.sum():
        return None
    return Image.fromarray(trace.astype("uint8") * 255)


def _normalize(trace):
    w, h = trace.size
    scale = 80 / max(w, h)
    small = trace.resize((max(1, round(w*scale)), round(h*scale)), Image.Resampling.LANCZOS)
    small = ImageOps.autocontrast(ImageOps.expand(small, 12))
    # Simulate a selection of pen widths before averaging the predictions.
    weight = np.asarray(small).sum() / (255 * 80)
    for grow in ((5, 9, 13) if weight < 7 else (1, 3, 5) if weight < 16 else (1, 1, 3)):
        ink = small.filter(ImageFilter.MaxFilter(grow)) if grow > 1 else small
        canvas = Image.new("L", (112, 112))
        canvas.paste(ink, ((112 - ink.width) // 2, (112 - ink.height) // 2))
        a = np.asarray(canvas.resize((28, 28), Image.Resampling.LANCZOS), dtype=np.float32) / 255
        y, x = np.indices(a.shape)
        cy, cx = (a*y).sum()/a.sum(), (a*x).sum()/a.sum()
        yield np.roll(a, (round(13.5-cy), round(13.5-cx)), axis=(0, 1))


def _geometry(trace):
    """Detect crosses and distinguish a rising flag on a 1 from a flat 7."""
    ink = np.asarray(trace.resize((64, 64)).filter(ImageFilter.MaxFilter(5))) > 38
    y, x = np.nonzero(ink)
    if not len(x):
        return "unknown"
    if ink[27:37, 27:37].mean() > .65 and (ink & np.rot90(ink)).sum() / len(x) > .73:
        return "cross"
    top, flag = x[y < 7], x[y < 21]
    stem = x[(y > 24) & (y < 52)]
    if (len(top) and len(stem) and trace.width < trace.height * .66
            and top.min() - flag.min() > 12
            and np.ptp(np.percentile(stem, [5, 95])) < 24):
        return "rising_flag"
    return "unknown"


def _traces(image):
    gray = image.convert("L")
    gray.thumbnail((720, 720), Image.Resampling.LANCZOS)
    if min(gray.size) < 32:
        return
    intensity = np.asarray(gray, dtype=np.int16)
    background = np.asarray(gray.filter(ImageFilter.GaussianBlur(max(4, min(gray.size)/42))))
    contrast = background - intensity
    for threshold in (22, 12, 35):
        trace = _isolate(contrast > threshold)
        if trace is not None:
            yield trace


def recognize(image: Image.Image) -> str | None:
    """Abstain on unsegmented, ambiguous or low-confidence marks."""
    traces = list(_traces(image))
    if not traces or not (MODELS / "digits.npz").is_file():
        return None
    shapes = [_geometry(t) for t in traces]
    if "cross" in shapes:
        return None
    views = [view for trace in traces for view in _normalize(trace)]
    scores = predict(views)
    mean = scores.mean(axis=0)
    digit = int(mean.argmax())
    if (digit in (1, 7) and mean[1] + mean[7] > .9
            and shapes.count("rising_flag") > len(shapes) / 2):
        return "1"
    if mean[digit] < .83 or (scores.argmax(axis=1) == digit).mean() < .75:
        return None
    return str(digit)
