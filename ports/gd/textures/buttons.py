import heapq

import numpy as np
from PIL import Image


def button(source, budget):
    height = min(source.height, max(8, round((budget * 2) ** 0.5)))
    width = max(1, round(source.width * height / source.height))
    image = source.resize((width, height), Image.Resampling.LANCZOS)
    pixels = np.array(image, dtype=float)
    pixels[:, :, :3] *= pixels[:, :, 3:] / 255
    pixels[pixels[:, :, 3] < 4] = 0
    sums = np.pad(pixels.cumsum(axis=1), ((0, 0), (1, 0), (0, 0)))
    spans = {}
    queue = []

    def add(y, left, right):
        length = right - left
        total = sums[y, right] - sums[y, left]
        key = y, left, right
        spans[key] = total / length
        if length < 2:
            return
        cuts = np.arange(1, length)
        diff = sums[y, left + cuts] - sums[y, left] - cuts[:, None] * (total / length)
        gain = (diff * diff).sum(axis=1) * length / (cuts * (length - cuts))
        best = gain.argmax()
        if gain[best] > 3:
            heapq.heappush(queue, (-gain[best], key, left + int(cuts[best])))

    for y, row in enumerate(pixels):
        visible = np.flatnonzero(row[:, 3])
        if visible.size:
            add(y, int(visible[0]), int(visible[-1]) + 1)
    while queue and len(spans) < budget:
        _, key, cut = heapq.heappop(queue)
        del spans[key]
        y, left, right = key
        add(y, left, cut)
        add(y, cut, right)
    parts = []
    for (y, left, right), mean in spans.items():
        alpha = round(mean[3])
        if alpha:
            color = tuple(map(int, np.clip(np.rint(mean[:3] * 255 / mean[3]), 0, 255)))
            parts.append(((left + right) / 2, y + 0.5, right - left, 1, 0, 0, color, alpha, 0))
    return parts, image.size
