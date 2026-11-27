from collections import Counter
from functools import cache
from pathlib import Path
from xml.etree import ElementTree as xml

maps = Path(__file__).resolve().parents[3] / "content/maps"
retired = {"font_numbers_big"}


def scale(name, index):
    factor = 1
    if name in {"menu_bgr", "menu_pause"}:
        factor = 1.25
    elif name == "menu_bgr_shadow":
        factor = 2
    elif name == "menu_results" and index == 16:
        factor = 4
    elif name in {"cursor", "cursor_active"}:
        factor = 0.5
    return factor * 320 / 1440


# //////////////////////////////////////////////////////////////////////#


@cache
def maxima():
    peak = Counter()
    for level in range(1, 26):
        counts = Counter()
        for obj in xml.parse(maps / f"1_{level}.xml").findall("layer/*"):
            if obj.get("locale", "en") != "en":
                continue
            counts[obj.tag] += 1
            if obj.tag == "grab":
                counts["manual" if float(obj.get("radius", -1)) < 0 else "auto"] += 1
            if obj.tag == "star" and float(obj.get("timeout", -1)) >= 0:
                counts["timed"] += 1
        peak |= counts
    return peak


def copies(name, index):
    peak = maxima()
    if name == "obj_hook":
        return peak["manual" if index < 4 else "auto"]
    if name == "obj_spikes":
        return peak[f"spike{index - 7}"]
    if name == "backgrounds/bgr_01_p1":
        return 2
    if name == "obj_star_idle" and index < 19:
        return peak["star"]
    if name == "obj_star_idle" and index in (19, 20):
        return max(1, peak["timed"])
    if name == "obj_star_disappear" or name == "hud_ui" and 1 <= index <= 11:
        return peak["star"]
    if name == "obj_bubble" and (index < 4 or index >= 18):
        return peak["bubble"]
    if name == "tutorial_signs":
        return max(1, peak[f"tutorial{index + 1:02d}"])
    if name == "candies/obj_candy_01_new" and 3 <= index <= 7:
        return 5
    if name == "fx_bubbles" and index == 0:
        return 4
    if name == "menu_level_ui" and index < 6:
        return 24 if index == 1 else 25
    if name == "menu_buttons":
        return (4, 1, 2, 12)[index]
    if name == "menu_options_packed" and index in (0, 4):
        return 2
    if name == "bgr_01_cover" or name == "menu_pack_ui" and index in (4, 5):
        return 2
    if name == "menu_results" and index in (13, 14):
        return 3
    if name == "font_numbers_big":
        return 4
    if name == "confetti_particles":
        return 70
    return 1
