# Legacy benchmark module. Production uses retrieval.py and grounded.py.
"""Small edit-distance check shared by retrieval and transcription."""


def one_edit(a: str, b: str) -> bool:
    """Single missing, extra, replaced or transposed character."""
    if len(a) > len(b):
        a, b = b, a
    position = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), len(a))
    if len(a) != len(b):
        return a[position:] == b[position + 1:]
    return (a[position + 1:] == b[position + 1:]
            or (a[position:position + 2] == b[position:position + 2][::-1]
                and a[position + 2:] == b[position + 2:]))
