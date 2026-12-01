import argparse
import hashlib
import json
from math import gcd
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly


root = Path(__file__).resolve().parents[3]
rate = 24000
hop = 96


#//////////////////////////////////////////////////////////////////////#


def read(path):
    data, hz = sf.read(path, dtype="float32", always_2d=True)
    common = gcd(rate, hz)
    return resample_poly(data, rate // common, hz // common, axis=0)


def shape(data, size):
    data = np.pad(data, ((size // 2, size // 2), (0, 0)))
    windows = np.lib.stride_tricks.sliding_window_view(data, size, axis=0)[::hop]
    spec = np.abs(np.fft.rfft(windows * np.hanning(size), axis=2))**2
    power = spec.mean(axis=1)
    edges = np.unique(np.clip(np.round(np.geomspace(30, rate / 2, 100) * size / rate), 0, size // 2).astype(int))
    bands = np.add.reduceat(power, np.r_[0, edges[edges > 0]], axis=1)
    return np.sqrt(bands)


def cosine(a, b):
    return float(np.sum(a * b) / max(np.linalg.norm(a) * np.linalg.norm(b), 1e-15))


def offset(a, b, lag):
    if lag > 0:
        return float(np.sum(a[:-lag] * b[lag:]))
    if lag < 0:
        return float(np.sum(a[-lag:] * b[:lag]))
    return float(np.sum(a * b))


def bounds(data):
    power = (data**2).mean(axis=1)
    mass = np.cumsum(power, dtype=float)
    return np.searchsorted(mass, mass[-1] * np.array([.02, .5, .98])) * 1000 / rate


def measure(ref, test):
    size = max(len(ref), len(test))
    if not len(ref) or not len(test):
        raise ValueError("a source or recording has no audio after its trigger marker")
    first = np.pad(ref, ((0, size-len(ref)), (0, 0)))
    second = np.pad(test, ((0, size-len(test)), (0, 0)))
    lags = np.arange(-38, 39)
    scores = []
    tone = []
    detail = []
    for n in (256, 1024, 2048):
        a, b = shape(first, n), shape(second, n)
        norm = max(np.linalg.norm(a) * np.linalg.norm(b), 1e-15)
        scores.append([offset(a, b, lag) / norm for lag in lags])
        tone.append(cosine(np.sqrt(np.sum(a**2, axis=0)), np.sqrt(np.sum(b**2, axis=0))))
        a = np.sqrt(np.maximum(0, a-a.max()*.001))
        b = np.sqrt(np.maximum(0, b-b.max()*.001))
        denom = max(np.linalg.norm(a) * np.linalg.norm(b), 1e-15)
        detail.append([offset(a,b,lag) / denom for lag in lags])
    scores = np.mean(scores, axis=0)
    best = int(scores.argmax()) if np.any(scores) else len(lags)//2
    start, middle, end = bounds(second) - bounds(first)
    level = 10 * np.log10(max(1e-15, np.sum(np.mean(second**2, axis=1))) / max(1e-15, np.sum(np.mean(first**2, axis=1))))
    side = np.sum((second[:,0] - second[:,-1])**2) / max(1e-14, 2*np.sum(second**2))
    return dict(aligned=round(float(scores[best]), 4), at_trigger=round(float(scores[len(lags)//2]), 4),
                spectrum=round(float(np.mean(tone)), 4), lag_ms=int(lags[best]*hop*1000/rate),
                attack_ms=round(float(start), 1), middle_ms=round(float(middle), 1),
                tail_ms=round(float(end), 1), energy_db=round(float(level), 2), side_fraction=round(float(side), 4),
                detail=round(float(np.mean(detail, axis=0)[best]), 4))


def run(folder, references):
    captures = json.loads((folder / "manifest.json").read_bytes())["cues"]
    results = {}
    for name, meta in captures.items():
        path = folder / meta["file"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != meta["wav_sha256"]:
            raise ValueError(f"recording hash differs from the capture manifest for {name}")
        original = read(references / (name.split("__")[0] + ".wav"))
        test = read(path)[round(meta["trigger_offset_ms"] * rate / 1000):]
        results[name] = measure(original, test)
    return results


def main():
    parser = argparse.ArgumentParser(description="Compare native GD cue recordings against their source WAVs.")
    parser.add_argument("--references", type=Path, default=root/"content/sounds/sfx")
    parser.add_argument("gallery", type=Path)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    results = run(args.gallery, args.references)
    if results:
        print("cue", *next(iter(results.values())))
    for name, values in results.items():
        print(f"{name:17s}", *values.values())
    if args.json:
        args.json.write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
