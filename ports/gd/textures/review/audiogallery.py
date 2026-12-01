import hashlib
import json
from pathlib import Path

from variants import encoded


class audiogallery:
    def __init__(self, repo):
        self.bank = repo/"ports/gd/menus/sounds.json"
        self.originals = repo/"content/sounds/sfx"
        self.recordings = repo/".claude/gd/audio/gallery"

    def cues(self):
        return json.loads(self.bank.read_bytes())

    def captures(self):
        manifest = self.recordings/"manifest.json"
        return json.loads(manifest.read_bytes()).get("cues", {}) if manifest.is_file() else {}

    def catalog(self):
        captures = self.captures()
        cues = []
        for name, frames in self.cues().items():
            if not self.validname(name):
                continue
            digest = hashlib.sha256(encoded(frames)).hexdigest()
            capture = captures.get(name, {})
            wav = name+".wav"
            current = capture.get("cue_sha256")==digest and capture.get("file")==wav
            native = current and (self.recordings/wav).is_file()
            version = capture.get("wav_sha256",digest)
            cues.append({
                "id": name,
                "dx": "dx/"+wav if (self.originals/wav).is_file() else None,
                "native": "native/"+wav+"?v="+version if native else None,
                "offset": capture.get("trigger_offset_ms", 0) if native else 0,
                "stale": bool(capture) and not current,
            })
        return cues

    @staticmethod
    def validname(name):
        return name.isascii() and all(c.isalnum() or c=="_" for c in name)

    def media(self, route):
        kind, _, filename = route.partition("/")
        name = Path(filename).stem
        if not self.validname(name) or filename!=name+".wav" or name not in self.cues():
            return None
        if kind=="dx":
            return self.originals/filename
        if kind=="native" and any(cue["id"]==name and cue["native"] for cue in self.catalog()):
            return self.recordings/filename
        return None
