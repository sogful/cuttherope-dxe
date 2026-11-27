import cv2
import numpy as np


def rectangle(x, y, w, h, color, opacity):
    return x + w / 2, y + h / 2, w, h, 0, 0, color, opacity, 0


def ramp(x, y, w, h, angle, color, opacity):
    width, height = (h, w) if angle % 180 else (w, h)
    return x + w / 2, y + h / 2, width, height * 1.5, (angle, angle), -503, color, opacity, 1


def aperture(line, opacity):
    edges = []
    for part in (line, line[::-1]):
        marginstart = len(part) // 10
        half = part[marginstart : len(part) // 2]
        outer, inner = (marginstart + np.flatnonzero(half < opacity * cutoff)[0] for cutoff in (0.90, 0.10))
        margin = (inner - outer) / 8
        edges.append((outer - margin, inner + margin))
    return *edges[0], len(line) - edges[1][1], len(line) - edges[1][0]


def shadow(pixels):
    h, w = pixels.shape[:2]
    color = tuple(int(v) for v in np.median(pixels[h // 4, w // 10 : w // 4, :3], axis=0))
    alpha = pixels[:, :, 3]
    opacity = int(np.median(alpha[h // 4, w // 10 : w // 4]))
    l, li, ri, r = aperture(alpha[h // 2], opacity)
    t, ti, bi, b = aperture(alpha[:, w // 2], opacity)
    parts = [
        rectangle(0, 0, w, t, color, opacity),
        rectangle(0, b, w, h - b, color, opacity),
        rectangle(0, t, l, b - t, color, opacity),
        rectangle(r, t, w - r, b - t, color, opacity),
    ]
    parts.extend(
        [
            ramp(l, ti, li - l, bi - ti, 90, color, opacity),
            ramp(ri, ti, r - ri, bi - ti, -90, color, opacity),
            ramp(li, t, ri - li, ti - t, 180, color, opacity),
            ramp(li, bi, ri - li, b - bi, 0, color, opacity),
        ]
    )
    for x, width, side in ((l, li - l, 90), (ri, r - ri, -90)):
        for y, height, end in ((t, ti - t, 180), (bi, b - bi, 0)):
            parts.append(ramp(x, y, width, height, side, color, round(opacity * 0.68)))
            parts.append(ramp(x, y, width, height, end, color, round(opacity * 0.68)))
    return parts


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
