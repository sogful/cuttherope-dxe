import argparse
import json
from pathlib import Path
import re
import unicodedata


repository = Path(__file__).resolve().parents[3]
language_source = Path("src/CutTheRopeDX.Core/Framework/LanguageHelper.cs")

sources = {
    "play": "PLAY",
    "reset": "RESET",
    "reset_prompt": "RESET_TEXT",
    "quitprompt": "QUIT",
    "settings": "OPTIONS",
    "language": "LANGUAGE",
    "restart": "REPLAY",
    "resume": "CONTINUE",
    "skip": "SKIP_LEVEL",
    "mainmenu": "MAIN_MENU",
    "menu": "MENU",
    "finalscore": "FINAL_SCORE",
    "bestscore": "BEST_SCORE",
    "total": "TOTAL_STARS",
    "dragcut": "DRAG_TO_CUT",
    "clickcut": "CLICK_TO_CUT",
    "exit": "QUIT_BUTTON",
    "levels": "LEVEL_SELECT",
    "room": "LEVEL",
    "next": "NEXT",
    "yes": "YES",
    "no": "NO",
    "sound": "SOUNDS_ON",
    "soundoff": "SOUNDS_OFF",
    "music": "MUSIC_OFF",
    "about": "CREDITS",
    "cardboard": "BOX1_LABEL",
    "loading": "LOADING",
    "complete": "LEVEL_CLEARED4",
    "finish": "OK",
}

additions = {
    "en": ("back", "pause", "complete", "previous", "test", "quit", "music on"),
    "ru": ("назад", "пауза", "пройдено", "предыдущий", "тест", "выход", "музыка вкл."),
    "de": ("zurück", "pause", "geschafft", "vorheriges", "test", "beenden", "musik an"),
    "fr": ("retour", "pause", "terminé", "précédent", "test", "quitter", "musique activée"),
    "es": ("atrás", "pausa", "completado", "anterior", "prueba", "salir", "música activada"),
    "it": ("indietro", "pausa", "completato", "precedente", "prova", "esci", "musica attiva"),
    "nl": ("terug", "pauze", "voltooid", "vorige", "test", "afsluiten", "muziek aan"),
    "pt_br": ("voltar", "pausa", "concluído", "anterior", "teste", "sair", "música ligada"),
    "ko": ("뒤로", "일시 정지", "완료", "이전", "테스트", "종료", "음악 켜기"),
    "ja": ("戻る", "一時停止", "クリア", "前へ", "テスト", "終了", "音楽オン"),
    "zh": ("返回", "暂停", "完成", "上一步", "测试", "退出", "音乐开启"),
    "zh_tw": ("返回", "暫停", "完成", "上一步", "測試", "離開", "音樂開啟"),
}


#//////////////////////////////////////////////////////////////////////#


def languageoptions(root=repository):
    source = (root / language_source).read_text(encoding="utf-8-sig")
    codes = re.search(r"\buiLanguageCodes\s*=\s*\[(.*?)\]\s*;", source, re.S)
    labels = re.search(r"\bGetLanguageDisplayName\(string code\)\s*\{\s*return code switch\s*\{(.*?)\};", source, re.S)
    if not codes or not labels:
        raise ValueError("could not read the language picker from LanguageHelper.cs")
    order = re.findall(r'"([a-z][a-z0-9_]*)"', re.sub(r"//[^\n]*", "", codes[1]))
    names = dict(re.findall(r'"([a-z][a-z0-9_]*)"\s*=>\s*"([^"\\]+)"', labels[1]))
    if not order or len(order) != len(set(order)) or set(order) != names.keys():
        raise ValueError("language picker codes and labels disagree")
    return {code: names[code] for code in order}


def menulabels(root=repository):
    locales = root / "content/locales"
    english = json.loads((locales / "en.json").read_bytes())
    result = {}
    for code in languageoptions(root):
        strings = json.loads((locales / f"{code}.json").read_bytes())
        back, pause, _, previous, test, exitmenu, musicon = additions.get(code, additions["en"])
        labels = {
            name: strings.get(key) or (exitmenu if name == "exit" else english[key])
            for name, key in sources.items()
        }
        labels.update(back=back, pause=pause, previous=previous, test=test, musicon=musicon)
        result[code] = {
            key: unicodedata.normalize("NFC", value.replace("*", "").replace("\n"," ").strip())
            for key, value in labels.items()
        }
    return result


#//////////////////////////////////////////////////////////////////////#


def labelglyphs(labels, font=None):
    characters = {char for value in labels for char in value if not char.isspace()}
    native = set()
    if font is not None:
        charset = font.read_text(encoding="utf-8-sig")
        available = {chr(int(code)) for code in re.findall(r"^char\s+id=(\d+)", charset, re.M)}
        if not available:
            raise ValueError(f"no bitmap characters found in {font}")
        native = {chr(i) for i in range(32, 127)} & available
    return {"native": "".join(sorted(characters & native)), "outline": "".join(sorted(characters - native))}


#//////////////////////////////////////////////////////////////////////#


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="list glyphs used by the language picker and its menu labels")
    parser.add_argument("--font", type=Path, help="compare coverage against a bitmap font descriptor")
    args = parser.parse_args()
    options = languageoptions()
    labels = menulabels()
    inventory = labelglyphs(
        [*options.values(), *(value for values in labels.values() for value in values.values())],
        args.font,
    )
    print(json.dumps({"options": options, "labels": labels, "glyphs": inventory}, indent=2))
