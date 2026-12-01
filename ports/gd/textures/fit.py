from functools import lru_cache
import heapq
import itertools

import cv2
import numpy as np

# //////////////////////////////////////////////////////////////////////#


@lru_cache(maxsize=2048)
def diagonal(width, height):
    y, x = np.ogrid[:height, :width]
    return (x + 0.5) * height + (y + 0.5) * width < width * height


def fit(image, budget):
    width, height = image.size
    resolution = max(288, min(640, round(budget**0.5 * 7)))
    ratio = min(1, resolution / max(width, height))
    width, height = max(1, round(width * ratio)), max(1, round(height * ratio))
    pixels = np.asarray(image, dtype=np.float32)
    pixels[:, :, :3] *= pixels[:, :, 3:] / 255
    pixels = cv2.resize(pixels, (width, height), interpolation=cv2.INTER_AREA)
    integral = cv2.integral(pixels, sdepth=cv2.CV_64F)
    squares = cv2.integral(np.sum(pixels * pixels, axis=2), sdepth=cv2.CV_64F)
    queue = []
    leaves = {}
    sequence = itertools.count()

    def add(box):
        x, y, right, bottom = box
        w, h = right - x, bottom - y
        area = w * h
        total = integral[bottom, right] - integral[y, right] - integral[bottom, x] + integral[y, x]
        if total[3] < 0.5:
            return
        mean = total / area
        leaves[box] = [(0, mean)]
        if area == 1:
            return
        best = 0
        proposal = None
        for axis, size in enumerate((w, h)):
            if size < 2:
                continue
            steps = np.arange(1, size)
            if axis == 0:
                sums = (
                    integral[bottom, x + steps] - integral[y, x + steps] - integral[bottom, x] + integral[y, x]
                )
            else:
                sums = integral[y + steps, right] - integral[y + steps, x] - integral[y, right] + integral[y, x]
            counts = steps * (h if axis == 0 else w)
            delta = sums - counts[:, None] * mean
            gains = np.einsum("ij,ij->i", delta, delta) * area / (counts * (area - counts))
            idx = int(gains.argmax())
            if gains[idx] > best:
                best = gains[idx]
                n = idx + 1
                proposal = (
                    ((x, y, x + n, bottom), (x + n, y, right, bottom))
                    if axis == 0
                    else ((x, y, right, y + n), (x, y + n, right, bottom))
                )
        facets = None
        error = (
            squares[bottom, right] - squares[y, right] - squares[bottom, x] + squares[y, x] - total.dot(mean)
        )
        if min(w, h) >= 2:
            region = pixels[y:bottom, x:right]
            mask = diagonal(w, h)
            count = mask.sum()
            for shape, selection in ((1, mask), (2, mask[:, ::-1])):
                sums = region[selection].sum(axis=0, dtype=np.float64)
                delta = sums - count * mean
                gain = delta.dot(delta) * area / (count * (area - count))
                if gain > best * 1.12 and error - gain < 500 * area:
                    first = sums/count
                    second = (total-sums)/(area-count)
                    if min(first[3],second[3])>=254.5:
                        best = gain
                        facets = [(0,first),(5-shape,second)]
        if best > 2 and proposal:
            heapq.heappush(queue, (-best, next(sequence), box, proposal, facets))

    add((0, 0, width, height))
    cost = len(leaves)
    while cost < budget and queue:
        _, _, box, children, facets = heapq.heappop(queue)
        if facets:
            leaves[box] = [(shape, color) for shape, color in facets if color[3] >= 0.5]
            cost += len(leaves[box]) - 1
        else:
            before = len(leaves)
            del leaves[box]
            for child in children:
                add(child)
            cost += len(leaves) - before
    for (x, y, right, bottom), parts in leaves.items():
        for shape, color in parts:
            alpha = max(1, min(255, round(color[3])))
            rgb = tuple(np.clip(np.rint(color[:3] * 255 / color[3]), 0, 255).astype(int))
            yield (x / width, y / height, right / width, bottom / height, shape, rgb, alpha)
