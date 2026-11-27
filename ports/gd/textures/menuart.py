import cv2
import numpy as np


def rectangle(x, y, w, h, color, opacity):
    return x + w / 2, y + h / 2, w, h, 0, 0, color, opacity, 0


def opening(line, threshold):
    center = len(line) // 2
    left = np.flatnonzero(line[:center] >= threshold)[-1] + 1
    right = center + np.flatnonzero(line[center:] >= threshold)[0]
    return int(left), int(right)


def shadow(pixels):
    height, width = pixels.shape[:2]
    sample = pixels[height // 4, width // 10 : width // 4]
    color = tuple(map(int, np.median(sample[:, :3], axis=0)))
    opacity = int(np.median(sample[:, 3]))
    alpha = pixels[:, :, 3]
    outer = 0, 0, width, height
    pieces = []
    for i in range(5, 0, -1):
        threshold = opacity * (i - 0.5) / 5
        left, right = opening(alpha[height // 2], threshold)
        top, bottom = opening(alpha[:, width // 2], threshold)
        x, y, endx, endy = outer
        bands = [(x, y, endx - x, top - y), (x, bottom, endx - x, endy - bottom),
                 (x, top, left - x, bottom - top), (right, top, endx - right, bottom - top)]
        for bx, by, w, h in bands:
            if w > 0 and h > 0:
                pieces.append(rectangle(bx, by, w, h, color, round(i * opacity / 5)))
        outer = left, top, right, bottom
    return pieces


def hub(pixels):
    result = []
    for layer, mask in enumerate((pixels[:, :, 3] >= 128, (pixels[:, :, 1] >= 135) & (pixels[:, :, 3] >= 128))):
        paths, _ = cv2.findContours(mask.astype("uint8"), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        (x, y), (w, h), angle = cv2.fitEllipse(max(paths, key=cv2.contourArea))
        swatch = mask & ((pixels[:, :, 1] < 80) if layer == 0 else (pixels[:, :, 1] > 200))
        color = tuple(int(v) for v in np.median(pixels[swatch, :3], axis=0))
        result.append((x + 0.5, y + 0.5, (w + 1) * 0.6, (h + 1) * 0.6, (angle, angle), -497, color, 255, layer))
    return result


def menuart(source, name):
    pixels = np.asarray(source)
    return shadow(pixels) if name == "menu_bgr_shadow" else hub(pixels)
