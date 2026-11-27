import heapq

import numpy as np
from PIL import Image


def pieces(image, limit):
    width, height = image.size
    sample = image.convert("RGB").resize((width // 2, height // 2), Image.Resampling.LANCZOS)
    pixels = np.asarray(sample, dtype=np.float64)
    sums = np.pad(pixels.cumsum(0).cumsum(1), ((1, 0), (1, 0), (0, 0)))

    def total(x, y, u, v):
        return sums[v, u] - sums[y, u] - sums[v, x] + sums[y, x]

    def split(bounds):
        x, y, u, v = bounds
        w, h = u - x, v - y
        rgb = total(x, y, u, v)
        winner = None
        for vertical, length in ((True, w), (False, h)):
            if length < 2:
                continue
            steps = np.unique(np.linspace(1, length - 1, min(length - 1, 31)).round().astype(int))
            counts = steps * (h if vertical else w)
            first = total(x, y, x + steps, v) if vertical else total(x, y, u, y + steps)
            delta = first - counts[:, None] * rgb / (w * h)
            gains = np.square(delta).sum(axis=1) * (w * h / (counts * (w * h - counts)))
            best = gains.argmax()
            score = float(gains[best])
            cut = int(steps[best])
            if winner is None or score > winner[0]:
                winner = score, vertical, cut
        if winner is None:
            return None
        score, vertical, cut = winner
        if vertical:
            children = ((x, y, x + cut, v), (x + cut, y, u, v))
        else:
            children = ((x, y, u, y + cut), (x, y + cut, u, v))
        return -score, bounds, children

    initial = (0, 0, sample.width, sample.height)
    leaves = {initial}
    pending = [split(initial)]
    while len(leaves) < limit and pending:
        _, current, children = heapq.heappop(pending)
        leaves.remove(current)
        for child in children:
            leaves.add(child)
            entry = split(child)
            if entry is not None:
                heapq.heappush(pending, entry)
    for x, y, u, v in sorted(leaves):
        color = tuple((total(x, y, u, v) / ((u - x) * (v - y))).round().astype(int))
        yield x + u, y + v, 2 * (u - x), 2 * (v - y), 0, 0, color, 255, 0
