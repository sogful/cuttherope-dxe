import math

import cv2
import numpy as np

from soft import textures


def ellipse(weights):
    total = weights.sum()
    if total <= 0:
        return None
    y, x = np.indices(weights.shape)
    cx, cy = (weights * x).sum() / total, (weights * y).sum() / total
    xy = np.stack((x - cx, y - cy), axis=-1).reshape(-1, 2)
    covariance = (xy.T * weights.ravel()) @ xy / total
    values, vectors = np.linalg.eigh(covariance)
    axis = vectors[:, 1]
    return cx, cy, *np.sqrt(np.maximum(values[::-1], 0.4)), math.degrees(math.atan2(axis[1], axis[0]))


def stamp(mask, pose, shape):
    x, y, w, h, angle = pose
    oh, ow = mask.shape
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    transform = np.array([[c * w / ow, -s * h / oh], [s * w / ow, c * h / oh]])
    offset = [x, y] - transform @ np.array([(ow - 1) / 2, (oh - 1) / 2])
    return cv2.warpAffine(mask, np.column_stack((transform, offset)), shape[::-1], flags=cv2.INTER_LINEAR)


def bubble(source, budget):
    pixels = np.asarray(source, dtype=np.float32) / 255
    h, w = pixels.shape[:2]
    scale = min(1, 86 / max(h, w))
    width, height = round(w * scale), round(h * scale)
    pad = 5
    pixels[:, :, :3] *= pixels[:, :, 3:]
    goal = np.pad(
        cv2.resize(pixels, (width, height), interpolation=cv2.INTER_AREA), ((pad, pad), (pad, pad), (0, 0))
    )
    shape = goal.shape[:2]
    canvas = np.zeros_like(goal)
    library = textures()
    parts = []

    def append(obj, pose, color, opacity):
        x, y, sw, sh, angle = pose
        _, uw, uh = library[obj]
        rgb = tuple(int(v) for v in np.clip(np.rint(color * 255), 0, 255))
        parts.append(
            (
                (x - pad + 0.5) * w / width,
                (y - pad + 0.5) * h / height,
                sw * w / width * 30 / uw,
                sh * h / height * 30 / uh,
                (angle, angle),
                -obj,
                rgb,
                max(1, min(255, round(opacity * 255))),
                len(parts),
            )
        )

    def evaluate(obj, pose):
        mask = stamp(library[obj][0], pose, shape)
        squared = mask * mask * weights
        norm = squared.sum() + 1e-8
        m = squared.ravel() @ flat[:, :3] / norm
        diff = (mask * weights).ravel() @ residual[:, :3] / norm
        alpha = np.clip(
            (mask * weights).ravel() @ (residual[:, 3] * trans) / (squared.ravel() @ (trans * trans) + 1e-8),
            0,
            1,
        )
        feasible = np.max(np.maximum(diff / (1 - m).clip(1e-5), -diff / m.clip(1e-5))).clip(0, 1)
        best = None
        for strength in {float(alpha), float(max(alpha, feasible))}:
            if strength <= 1e-6:
                continue
            rgb = np.clip(diff + m * strength, 0, strength)
            paint = np.array([*rgb, strength], dtype="float32")
            delta = mask[:, :, None] * (paint - canvas * strength)
            gain = float(np.sum(weights[:, :, None] * delta * (2 * residual.reshape(goal.shape) - delta)))
            if best is None or gain > best[0]:
                best = gain, obj, pose, rgb / strength, strength, delta
        return best

    mask = (goal[:, :, 3] > 0.30).astype("uint8")
    contours = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]
    outer = max(contours, key=cv2.contourArea)
    (cx, cy), (ew, eh), rotation = cv2.fitEllipse(outer)
    yy, xx = np.indices(shape)
    white = np.minimum.reduce(goal[:, :, :3], axis=2)
    radius = np.hypot(xx - cx, yy - cy)
    theta = np.arctan2(yy - cy, xx - cx)
    segments = min(52, max(8, budget // 3))
    angles = np.arange(segments) * 2 * math.pi / segments
    r = np.arange(0, max(shape), 0.1)
    mapx = (cx + np.cos(angles)[:, None] * r).astype("float32")
    mapy = (cy + np.sin(angles)[:, None] * r).astype("float32")
    sampled = cv2.remap(white, mapx, mapy, cv2.INTER_LINEAR)
    outer_r = []
    inner_r = []
    for ray in sampled:
        inds = np.flatnonzero(ray > 0.52)
        edge = inds[-1] if len(inds) else int(min(ew, eh) * 4.8)
        gaps = np.flatnonzero(ray[:edge] < 0.52)
        inner_r.append(r[gaps[-1]] if len(gaps) else r[edge] - 2)
        outer_r.append(r[edge])
    outer_r = np.array(outer_r)
    thickness = outer_r - inner_r
    thickness = np.clip(thickness, 0.9, np.percentile(thickness, 75) * 1.15)
    center_r = outer_r - thickness / 2
    angles = np.append(angles, 2 * math.pi)
    rim = np.interp(np.mod(theta, 2 * math.pi), angles, np.r_[center_r, center_r[0]])
    thick = np.interp(np.mod(theta, 2 * math.pi), angles, np.r_[thickness, thickness[0]])
    near = abs(radius - rim) < thick / 2 + 1.2
    spots = []
    dotmask = (white > 0.72) & (radius < rim - thick / 2 - 0.45)
    contours = cv2.findContours(dotmask.astype("uint8"), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]
    for contour in contours:
        if len(contour) < 5 or cv2.contourArea(contour) < 5:
            continue
        (px, py), (sw, sh), angle = cv2.fitEllipse(contour)
        if min(sw, sh) < 2 or max(sw, sh) > width * 0.5:
            continue
        pose = (px, py, sw + 1, sh + 1, angle)
        spots.append(pose)
        near |= stamp(library[497][0], pose, shape) > 0.05
    weights = (~near).astype("float32")
    for step in range(max(0, min(budget - segments - len(spots), 36))):
        flat = canvas.reshape(-1, 4)
        residual = (goal - canvas).reshape(-1, 4)
        trans = 1 - flat[:, 3]
        proposals = []
        dr, dg, db, da = residual.reshape(goal.shape).transpose(2, 0, 1)
        white = np.minimum(np.minimum(dr, dg), db)
        for field in (
            np.minimum(dr, dg) - db,
            dr - (dg + db) / 2,
            np.minimum(dg, db) - dr,
            white - 0.25 * da,
            da,
            (dr + dg + db) / 3 - 0.5 * da,
        ):
            for flip in (1, -1):
                f = cv2.GaussianBlur(np.maximum(field * flip, 0) * weights, (0, 0), 0.9)
                peak = f.max()
                if peak < 0.024:
                    continue
                py, px = np.unravel_index(f.argmax(), shape)
                count, labels = cv2.connectedComponents((f > peak * 0.27).astype("uint8"), 8)
                fit = ellipse(f * (labels == labels[py, px]))
                if not fit:
                    continue
                ex, ey, sx, sy, angle = fit
                for obj, gains in ((3959, (4.0, 6.8)), (3958, (6, 9))):
                    for g in gains:
                        proposals.append((obj, (ex, ey, sx * g, sy * g, angle)))
        best = None
        for obj, pose in proposals:
            hit = evaluate(obj, pose)
            if hit and (best is None or hit[0] > best[0]):
                best = hit
        if not best or best[0] < 0.01:
            break
        for stride in (0.18, 0.075):
            obj = best[1]
            for axis in range(5):
                pose = best[2]
                delta = (
                    max(1, pose[2] * stride / 3),
                    max(1, pose[3] * stride / 3),
                    pose[2] * stride,
                    pose[3] * stride,
                    stride * 50,
                )[axis]
                for sign in (-1, 1):
                    trial = list(pose)
                    trial[axis] += delta * sign
                    hit = evaluate(obj, trial)
                    if hit and hit[0] > best[0]:
                        best = hit
        gain, obj, pose, rgb, opacity, delta = best
        canvas += delta
        append(obj, pose, rgb, opacity)
    for pose in spots:
        append(497, pose, np.ones(3), 1)
    points = np.stack((cx + center_r * np.cos(angles[:-1]), cy + center_r * np.sin(angles[:-1])), axis=1)
    for i, p in enumerate(points):
        j = (i + 1) % segments
        q = points[j]
        mid = (p + q) / 2
        dx, dy = (q - p) * [w / width, h / height]
        angle = math.degrees(math.atan2(dy, dx))
        length = math.hypot(dx, dy) + 0.75 * w / width
        edgewidth = (thickness[i] + thickness[j]) / 2 * h / height
        parts.append(
            (
                (mid[0] - pad + 0.5) * w / width,
                (mid[1] - pad + 0.5) * h / height,
                length,
                edgewidth,
                (angle, angle),
                0,
                (255, 255, 255),
                255,
                len(parts),
            )
        )
    return parts, source.size


def tile(source, budget):
    pixels = np.asarray(source)
    visible = (pixels[:, :, 3] > 180).astype("uint8")
    (cx, cy), _, angle = cv2.minAreaRect(cv2.findNonZero(visible))
    h, w = visible.shape
    transform = cv2.getRotationMatrix2D((cx, cy), angle, 1)
    inv = cv2.invertAffineTransform(transform)
    upright = cv2.warpAffine(pixels, transform, (w, h))
    parts = []

    def add(x, y, width, height, obj, color, opacity=255, turn=0):
        if min(width, height) < 0.1:
            return
        x, y = inv @ [x, y, 1]
        f = 0.6 if obj == -497 else 1
        parts.append(
            (
                x + 0.5,
                y + 0.5,
                width * f,
                height * f * (1.5 if obj == -503 else 1),
                (angle + turn, angle + turn),
                obj,
                tuple(int(c) for c in color),
                opacity,
                len(parts),
            )
        )

    def rounded(mask, color, opacity):
        x, y, width, height = cv2.boundingRect(mask.astype("uint8"))
        cols = np.arange(x + width // 5, x + width * 4 // 5)
        rows = np.arange(y + height // 5, y + height * 4 // 5)
        xs = np.array(
            [(np.flatnonzero(mask[row])[0] - 0.5, np.flatnonzero(mask[row])[-1] + 0.5) for row in rows]
        )
        ys = np.array(
            [(np.flatnonzero(mask[:, col])[0] - 0.5, np.flatnonzero(mask[:, col])[-1] + 0.5) for col in cols]
        )
        side = np.polyfit(rows, xs, 1)
        edge = np.polyfit(cols, ys, 1)
        px, py = x + width / 2 - 0.5, y + height / 2 - 0.5
        left, right = side[0] * py + side[1]
        top, bottom = edge[0] * px + edge[1]
        mx, my = (left + right) / 2, (top + bottom) / 2
        width, height = right - left, bottom - top
        r = np.clip(np.sqrt(max(0, width * height - mask.sum()) / (4 - math.pi)), 7, 19)
        add(mx, my, width - 2 * r, height, 0, color, opacity, math.degrees(math.atan(edge[0].mean())))
        add(mx, my, width, height - 2 * r, 0, color, opacity, -math.degrees(math.atan(side[0].mean())))
        for k in (0, 1):
            for j in (0, 1):
                dx, dy = r * (1 - 2 * k), r * (1 - 2 * j)
                xcorner, ycorner = np.linalg.solve(
                    [[1, -side[0, k]], [-edge[0, j], 1]], [side[1, k] + dx, edge[1, j] + dy]
                )
                add(xcorner, ycorner, 2 * r, 2 * r, -497, color, opacity)

    rounded(upright[:, :, 3] > 20, (0, 0, 0), 33)
    rounded(upright[:, :, 3] > 172, (12, 24, 33), 255)
    blue = (upright[:, :, 2] > 119) & (upright[:, :, 3] > 200)
    rounded(blue, (108, 176, 218), 255)
    x0, y0, ww, hh = cv2.boundingRect(blue.astype("uint8"))
    x0 += 3
    x1 = x0 + ww - 6
    count = max(4, min(22, (budget - len(parts) - 1) // 3))
    cuts = np.unique(np.rint(x0 + (x1 - x0) * (1 - np.cos(np.linspace(0, math.pi, count + 1))) / 2).astype(int))
    for l, r in zip(cuts, cuts[1:]):
        mid = (l + r - 1) / 2
        x = round(mid)
        ys = np.flatnonzero(blue[:, x])
        if not len(ys):
            continue
        top, bot = ys[0] + 3, ys[-1] - 3
        if bot - top < 12:
            continue
        stripe = upright[top:bot, x, :3].astype(float)
        dark = np.percentile(stripe, 10, axis=0)
        light = np.percentile(stripe, 90, axis=0)
        span = light - dark
        frac = np.clip((stripe - dark) @ span / max(span @ span, 1), 0, 1)
        # The source has a narrow bevel at the top and bottom of the tile.
        core = frac[4:-4]
        a, b = top + 4 + np.argmin(abs(core - 0.2)), top + 4 + np.argmin(abs(core - 0.8))
        low = max(top, a - (b - a) / 3)
        high = min(bot, b + (b - a) / 3)
        add(mid, (top + bot - 1) / 2, r - l, bot - top, 0, light)
        add(mid, (top + low - 1) / 2, r - l, low - top, 0, dark)
        add(mid, (low + high - 1) / 2, r - l + 0.16, high - low, -503, dark, 255, 180)
    white = (np.min(upright[:, :, :3], axis=2) > 220).astype("uint8")
    contour = max(cv2.findContours(white, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea)
    (x, y), (ew, eh), rotation = cv2.fitEllipse(contour)
    add(x, y, ew + 1, eh + 1, -497, (255, 255, 255), 255, rotation)
    return parts, source.size
