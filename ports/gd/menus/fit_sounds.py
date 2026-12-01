import argparse
import importlib
import json
import os
from pathlib import Path
import sys

os.environ.setdefault("OPENBLAS_NUM_THREADS","3")

import numpy as np
from scipy.signal import correlate


root = Path(__file__).resolve().parents[3]
rate = 11025
interval = .0625
size = round(rate*interval)
names = (
    "tap","rope_get","rope_bleak_1","rope_bleak_2","rope_bleak_3","rope_bleak_4",
    "bubble","bubble_break","candy_break","star_1","star_2","star_3","monster_open",
    "monster_close","monster_chewing","monster_sad","win",
)


#//////////////////////////////////////////////////////////////////////#


def references(sfx):
    frames = []
    for name in names:
        samples,_ = sfx.readaudio(root/"content/sounds/sfx"/(name+".wav"),rate)
        for i in range(int(np.ceil(len(samples)/(rate*interval)))):
            start = round(i*interval*rate)
            frame = samples[start:start+size]
            if np.linalg.norm(frame)>.1:
                frames.append((name,i*interval*1000,np.pad(frame,(0,size-len(frame)))))
    return frames


def shortlist(index,features):
    width = 180
    with np.load(index) as data:
        vectors = data["vectors"]
        ids = data["ids"]
    best = np.full((len(features),width),-2,np.float32)
    matches = np.zeros(best.shape,np.int32)
    for start in range(0,len(vectors),18000):
        score = features@vectors[start:start+18000].T
        take = min(width,score.shape[1])
        top = np.argpartition(score,-take,axis=1)[:,-take:]
        scores = np.concatenate((best,np.take_along_axis(score,top,axis=1)),axis=1)
        combined = np.concatenate((matches,top+start),axis=1)
        selected = np.argpartition(scores,-width,axis=1)[:,-width:]
        best = np.take_along_axis(scores,selected,axis=1)
        matches = np.take_along_axis(combined,selected,axis=1)
    return ids[matches]


def source(samples):
    length = len(samples)
    padded = np.pad(samples,(0,max(0,size-length)))
    milliseconds = np.arange(int((len(padded)-size)*1000/rate)+1)
    offsets = np.rint(milliseconds*(rate/1000)).astype(int)
    integral = np.concatenate(([0.],np.cumsum(padded.astype(float)**2)))
    powers = integral[offsets+size]-integral[offsets]
    return padded,offsets,powers,round(length*1000/rate)


def match(clip,query):
    samples,offsets,powers,_ = clip
    dots = correlate(samples,query,mode="valid",method="auto")[offsets]
    gains = np.clip(dots/(powers+1e-8),0,1)
    merit = gains*(2*dots-gains*powers)
    ms = int(merit.argmax())
    return float(merit[ms]),ms,float(gains[ms])


def palette(candidates,targets,load,limit):
    ids = sorted(set(map(int,candidates.flat)))
    rows = {sid:[] for sid in ids}
    for i,row in enumerate(candidates):
        for sid in np.unique(row):
            rows[int(sid)].append(i)
    scores = np.zeros((len(targets),len(ids)),np.float32)
    for j,sid in enumerate(ids):
        clip = load(sid)
        for i in rows[sid]:
            scores[i,j] = match(clip,targets[i])[0]
    weights = 1/(.1+np.linalg.norm(targets,axis=1))
    covered = np.zeros(len(targets))
    bank = {}
    for _ in range(limit):
        utility = (np.maximum(0,scores-covered[:,None])*weights[:,None]).sum(0)
        best = int(utility.argmax())
        if utility[best]<1e-5:
            break
        bank[ids[best]] = load(ids[best])
        covered = np.maximum(covered,scores[:,best])
    return bank


def fit(frames,bank):
    residual = np.stack([frame for _,_,frame in frames],axis=1)
    layers = [[] for _ in frames]
    columns = np.arange(len(frames))
    for _ in range(4):
        best = np.zeros(len(frames))
        selected = [None]*len(frames)
        for sid,(samples,offsets,powers,duration) in bank.items():
            windows = np.lib.stride_tricks.sliding_window_view(samples,size)
            for start in range(0,len(offsets),2048):
                section = slice(start,start+2048)
                dots = windows[offsets[section]]@residual
                power = powers[section,None]
                gains = np.clip(dots/(1e-8+power),0,1)
                merit = gains*(2*dots-gains*power)
                peak = merit.argmax(axis=0)
                values = merit[peak,columns]
                for col in np.flatnonzero(values>best):
                    ms = int(start+peak[col])
                    selected[col] = sid,ms,min(ms+58,duration),float(gains[peak[col],col])
                best = np.maximum(best,values)
        for i,entry in enumerate(selected):
            if entry is None:
                continue
            sid,ms,end,gain = entry
            if best[i]<.00008 or gain<.006 or end<=ms:
                continue
            samples,offsets,_,_ = bank[sid]
            offset = offsets[ms]
            gain = round(gain,4)
            residual[:,i] -= samples[offset:offset+size]*gain
            layers[i].append([sid,ms,end,gain])
    output = {name:[] for name in names}
    for (name,time,_),events in zip(frames,layers):
        if events:
            output[name].append([time,events])
    return output


#//////////////////////////////////////////////////////////////////////#


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--gdgen",required=True,type=Path)
    args.add_argument("--bank",type=Path,help="reuse the IDs from an existing cue bank")
    args.add_argument("--output",type=Path,default=Path(__file__).with_name("sounds.json"))
    options = args.parse_args()
    sys.path.insert(0,str(options.gdgen))
    sfx = importlib.import_module("gdgen.sfx")
    directory = options.gdgen/"data/sfx"
    frames = references(sfx)

    def load(sid):
        return source(sfx.readaudio(directory/"files"/f"s{sid}.ogg",rate)[0])

    if options.bank:
        saved = json.loads(options.bank.read_bytes())
        ids = sorted({event[0] for cue in saved.values() for _,events in cue for event in events})
        bank = {sid:load(sid) for sid in ids}
    else:
        targets = np.stack([frame for _,_,frame in frames])
        features = np.stack([sfx.descriptor(frame,size) for frame in targets])
        candidates = shortlist(directory/"index-62ms.npz",features)
        bank = palette(candidates,targets,load,32)
    cues = fit(frames,bank)
    rows = [f'  "{name}": '+json.dumps(frames,separators=(",",":")) for name,frames in cues.items()]
    options.output.write_text("{\n"+",\n".join(rows)+"\n}\n",encoding="utf-8")


if __name__=="__main__":
    main()
