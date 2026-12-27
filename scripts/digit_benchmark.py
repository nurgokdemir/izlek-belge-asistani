"""Deterministic single-digit recognition stress test, independent of training.

Run `python scripts/digit_benchmark.py`. Import cases() without a trained model
to inspect the scenes. Every path is drawn here by hand. No fonts, MNIST data,
camera images or user documents are read. The 80 positives share 20 templates
and measure robustness to simulated capture conditions, not writer diversity.
The 12 negatives measure false accepts separately from classification errors.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from math import cos, pi, radians, sin
from pathlib import Path
import random
import sys
from typing import Iterator, Optional

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


# Each stroke starts at (x, y). A pair is a line endpoint and a six-tuple
# describes the two controls and endpoint of a cubic Bézier. Nominal height 100.
GLYPHS = {
    "0": (
        [[(37, 4), (4, -3, -5, 87, 22, 98), (57, 112, 84, 2, 37, 4)]],
        [[(46, 6), (22, -11, 1, 34, 6, 73), (10, 115, 53, 105, 60, 63),
          (67, 23, 54, -2, 37, 3)]],
    ),
    "1": (
        [[(10, 28), (22, 22, 32, 10, 39, 3), (35, 98)]],
        [[(8, 27), (37, 2), (34, 98)], [(8, 99), (61, 97)]],
    ),
    "2": (
        [[(4, 26), (9, -10, 66, -3, 60, 25), (57, 44, 23, 74, 3, 98),
          (29, 92, 48, 97, 66, 95)]],
        [[(7, 24), (7, 2, 49, -9, 56, 16), (66, 48, -1, 77, 4, 95),
          (7, 106, 18, 87, 34, 91), (49, 95, 57, 102, 68, 94)]],
    ),
    "3": (
        [[(3, 15), (24, -10, 74, 1, 51, 32), (43, 43, 31, 46, 23, 48),
          (87, 36, 62, 125, 3, 90)]],
        [[(7, 5), (62, 3), (25, 46), (68, 34, 78, 83, 44, 96),
          (27, 103, 13, 98, 2, 86)]],
    ),
    "4": (
        [[(31, 3), (21, 24, 10, 47, 3, 62), (68, 60)], [(49, 17), (47, 99)]],
        [[(53, 98), (51, 2), (0, 70), (69, 66)]],
    ),
    "5": (
        [[(61, 4), (15, 5), (8, 47), (40, 24, 72, 50, 59, 79),
          (48, 104, 19, 104, 3, 91)]],
        [[(15, 7), (12, 20, 7, 36, 5, 50), (43, 20, 80, 57, 54, 86),
          (38, 105, 17, 104, 2, 86)], [(13, 7), (34, 6, 46, 1, 61, 3)]],
    ),
    "6": (
        [[(51, 3), (25, 13, -5, 56, 7, 85), (20, 116, 73, 93, 58, 61),
          (50, 41, 16, 46, 5, 69)]],
        [[(57, 12), (31, -22, 1, 34, 6, 72), (10, 112, 63, 106, 62, 71),
          (60, 38, 13, 44, 7, 65)]],
    ),
    "7": (
        [[(3, 5), (23, 7, 45, 3, 64, 3), (40, 40, 26, 73, 18, 99)]],
        [[(4, 18), (5, 5), (65, 4), (45, 32, 26, 76, 21, 98)], [(13, 49), (55, 47)]],
    ),
    "8": (
        [[(37, 49), (-13, 26, 16, -9, 46, 5), (77, 20, 40, 44, 27, 51),
          (-22, 77, 17, 112, 49, 94), (71, 81, 58, 60, 37, 49)]],
        [[(34, 46), (-3, 45, 1, 1, 34, 3), (68, 5, 62, 42, 34, 46)],
         [(34, 46), (-3, 46, -9, 99, 30, 99), (72, 100, 72, 51, 34, 46)]],
    ),
    "9": (
        [[(57, 24), (56, -17, -1, 4, 6, 39), (12, 66, 52, 53, 58, 19),
          (59, 46, 45, 79, 23, 98)]],
        [[(57, 16), (38, -13, 1, 8, 6, 39), (10, 63, 48, 62, 56, 30)],
         [(57, 13), (58, 51, 57, 85, 51, 99)]],
    ),
}


@dataclass(frozen=True)
class Scene:
    name: str
    size: tuple[int, int]
    paper: tuple[int, int, int]
    ink: tuple[int, int, int]
    height: float  # fraction of shorter image dimension
    pen: float     # fraction of glyph height
    rule: int = 0
    binding: str = ""
    light_falloff: float = 0.0
    blur: float = 0.5


BLUE = (24, 43, 129)
BLACK = (28, 28, 28)
SCENES = (
    Scene("mono", (460, 480), (253, 253, 253), BLACK, .48, .051),
    Scene("ruled", (550, 740), (221, 232, 247), BLUE, .42, .034, 43, "margin", .11),
    Scene("spiral", (640, 840), (197, 207, 244), (18, 31, 107), .32, .030, 38, "coil", .19),
    Scene("violet", (550, 700), (211, 202, 242), (39, 27, 104), .54, .024, 52, "edge", .16, .9),
    Scene("shadow", (710, 520), (245, 245, 245), BLACK, .39, .068, 0, "", .37, 1.0),
    Scene("close", (500, 590), (231, 239, 255), (29, 57, 151), .65, .044, 62, "", .12, .7),
    Scene("thin", (630, 850), (202, 214, 237), (18, 33, 107), .27, .022, 35, "coil", .17, .65),
    Scene("felt", (580, 620), (250, 250, 250), BLACK, .53, .083, 0, "", .05, .8),
)


def _polyline(stroke):
    """Sample a continuous pen trace in glyph coordinates."""
    x, y = stroke[0]
    yield x, y
    for segment in stroke[1:]:
        if len(segment) == 2:
            u, v = segment
            for i in range(1, 17):
                t = i / 16
                yield x + (u - x) * t, y + (v - y) * t
        else:
            a, b, c, d, u, v = segment
            for i in range(1, 31):
                t = i / 30
                s = 1 - t
                yield (s**3*x + 3*s*s*t*a + 3*s*t*t*c + t**3*u,
                       s**3*y + 3*s*s*t*b + 3*s*t*t*d + t**3*v)
        x, y = u, v


def _draw_ink(draw, strokes, center, height, scene, rng):
    angle = radians(rng.uniform(-8, 8))
    slant, aspect = rng.uniform(-.10, .10), rng.uniform(.86, 1.12)
    phase = rng.uniform(0, 2 * pi)
    thickness = height * scene.pen * rng.uniform(.88, 1.12)
    for stroke in strokes:
        last = None
        for i, (x, y) in enumerate(_polyline(stroke)):
            # Smooth hand drift; points that should join share a displacement.
            dx = (x - 33) * aspect + (50 - y) * slant + .65 * sin(.13 * y + phase)
            dy = y - 50 + .60 * sin(.15 * x + phase)
            px = center[0] + height / 100 * (dx * cos(angle) - dy * sin(angle))
            py = center[1] + height / 100 * (dy * cos(angle) + dx * sin(angle))
            point = (round(px), round(py))
            width = max(2, round(thickness * (1 + .10 * sin(i / 10 + phase))))
            if last is not None:
                draw.line((last, point), fill=scene.ink, width=width)
            radius = (width - 1) / 2
            draw.ellipse((px-radius, py-radius, px+radius, py+radius), fill=scene.ink)
            last = point


def _paper(scene, rng):
    w, h = scene.size
    page = Image.new("RGB", scene.size, scene.paper)
    draw = ImageDraw.Draw(page)
    if scene.rule:
        dy = round(w * rng.uniform(-.045, .045))
        color = tuple(channel - shift for channel, shift in zip(scene.paper, (49, 36, 13)))
        for y in range(-scene.rule, h + scene.rule, scene.rule):
            draw.line((0, y, w, y + dy), fill=color, width=1 + int(scene.rule >= 50))
    if scene.binding == "margin":
        draw.line((w * .10, 0, w * .12, h), fill=(206, 146, 172), width=2)
    elif scene.binding in ("coil", "edge"):
        left = scene.binding == "coil"
        side = 0 if left else w
        direction = 1 if left else -1
        edge = side + direction * round(w * .047)
        draw.polygon([(side, 0), (edge, 0), (edge + direction * 13, h), (side, h)],
                     fill=(78, 69, 72))
        draw.line((edge, 0, edge + direction * 13, h), fill=(135, 131, 145), width=3)
        if left:
            for y in range(12, h, 34):
                x = edge + round(13 * y / h) + 19
                draw.ellipse((x-6, y-6, x+6, y+6), fill=(54, 51, 66))
                box = (3, y-10, x+2, y+11)
                draw.arc(box, 156, 365, fill=(46, 43, 54), width=6)
                draw.arc(box, 161, 352, fill=(183, 181, 190), width=2)
    return page


MARKS = {
    "cross": [[(3, 16), (63, 89)], [(59, 9), (8, 90)]],
    "plus": [[(0, 50), (68, 50)], [(34, 16), (34, 84)]],
    "scribble": [[(-6, 62), (97, -50, 71, 106, 11, 37), (-21, 5, 94, 64, 72, 79),
                  (21, 109, 9, -6, 51, 17), (87, 36, 28, 91, -9, 75)]],
    "zigzag": [[(-19, 55), (-5, 34), (15, 74), (29, 26), (43, 70), (60, 30), (80, 51)]],
    "equals": [[(-5, 35), (71, 35)], [(-4, 61), (69, 61)]],
}


def _scene(scene, mark, variant, seed):
    rng = random.Random(seed)
    noise = np.random.default_rng(seed)
    page = _paper(scene, rng)
    draw = ImageDraw.Draw(page)
    w, h = scene.size
    height = min(w, h) * scene.height * rng.uniform(.91, 1.08)
    center = (w * rng.uniform(.41, .62), h * rng.uniform(.39, .61))
    if mark.isdigit():
        for i, char in enumerate(mark):
            offset = (i - (len(mark) - 1) / 2) * height * .94
            _draw_ink(draw, GLYPHS[char][variant], (center[0] + offset, center[1]), height, scene, rng)
    elif mark in MARKS:
        _draw_ink(draw, MARKS[mark], center, height, scene, rng)
    elif mark == "noise":
        for _ in range(165):
            x, y = rng.randrange(w), rng.randrange(h)
            r = rng.randint(1, 3)
            draw.ellipse((x-r, y-r, x+r, y+r), fill=scene.ink)
    elif mark != "blank":
        raise ValueError(mark)

    # Soft, spatially varying illumination and correlated monochrome sensor noise.
    y, x = np.ogrid[:h, :w]
    distance = (x / w - rng.random()) ** 2 + (y / h - rng.random()) ** 2
    shading = 1 - scene.light_falloff * np.minimum(1, distance)
    pixels = np.asarray(page.filter(ImageFilter.GaussianBlur(scene.blur)), dtype=np.float32)
    pixels *= shading.astype(np.float32)[:, :, None]
    pixels += noise.normal(0, 2.1 if mark != "noise" else 12, (h, w, 1)).astype(np.float32)
    return Image.fromarray(np.clip(pixels, 0, 255).astype(np.uint8))


def cases() -> Iterator[tuple[str, Image.Image, Optional[str]]]:
    """Yield (stable id, RGB page, exact digit or None) without writing files."""
    for i, scene in enumerate(SCENES):
        for digit in range(10):
            name = f"{scene.name}-{digit}"
            # Balance both writing styles within scenes and across each digit.
            variant = (i + i // 4 + digit) % 2
            yield name, _scene(scene, str(digit), variant, 2029 + 100 * i + digit), str(digit)
    negatives = (
        (0, "blank"), (1, "blank"), (2, "blank"), (3, "noise"),
        (4, "cross"), (5, "plus"), (2, "scribble"), (7, "zigzag"),
        (1, "equals"), (0, "27"), (2, "81"), (6, "46"),
    )
    for i, (index, mark) in enumerate(negatives):
        scene = SCENES[index]
        yield f"reject-{scene.name}-{mark}", _scene(scene, mark, i % 2, 7321 + i), None


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from izlek.digits import recognize

    totals, correct, errors = Counter(), Counter(), Counter()
    for name, image, expected in cases():
        predicted = recognize(image)
        group = name.split("-", 1)[0]
        totals[group] += 1
        if predicted == expected:
            correct[group] += 1
            continue
        category = "false_accept" if expected is None else "miss" if predicted is None else "wrong"
        errors[category] += 1
        print(f"  {name:<24} expected={expected!r}  predicted={predicted!r}")
    for group, count in totals.items():
        print(f"{group:<12} {correct[group]:>2}/{count}")
    positives = sum(totals.values()) - totals["reject"]
    hits = sum(correct.values()) - correct["reject"]
    print(f"Digit accuracy  {hits}/{positives} ({hits / positives:.1%})")
    print(f"Wrong digit  {errors['wrong']}    Abstentions on digits  {errors['miss']}")
    print(f"False accepts  {errors['false_accept']}/{totals['reject']}")


if __name__ == "__main__":
    main()
