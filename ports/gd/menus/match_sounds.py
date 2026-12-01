import argparse
from collections import defaultdict
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import sys
from zipfile import ZipFile

os.environ.setdefault("OPENBLAS_NUM_THREADS","3")

import numpy as np
import soundfile as sf


root = Path(__file__).resolve().parents[3]
rate = 24000
step = 750
hop = 125
lengths = (1,2,4,8)
window = np.hanning(600).astype("f")
bands = np.unique(np.rint(np.geomspace(1,512,150)).astype(int))
weights = np.diff(np.r_[bands,513])**-.36


#//////////////////////////////////////////////////////////////////////#


def audio(path):
    samples,original = sf.read(path,dtype="float32",always_2d=True)
    data = samples.mean(axis=1)
    if original == rate:
        return data
    return np.interp(np.arange(0,len(data),original/rate),np.arange(len(data)),data).astype("f")


def stereo(path):
    data,sr = sf.read(path,dtype="float32",always_2d=True)
    if sr!=rate:
        at = np.arange(0,len(data),sr/rate)
        data = np.column_stack([np.interp(at,np.arange(len(data)),channel) for channel in data.T]).astype("f")
    return data


def features(samples):
    padded = np.pad(samples,(len(window)//2-hop//2,len(window)//2+hop))
    frames = np.lib.stride_tricks.sliding_window_view(padded,len(window))[::hop]
    power = abs(np.fft.rfft(frames*window,1024))**2
    return (np.sqrt(np.add.reduceat(power,bands,axis=-1))*weights).astype("f")


def querydata(cues,descriptor):
    q = []
    positions = []
    for name,x in cues.items():
        for t in range(0,len(x),step):
            piece = x[t:t+step]
            at = np.arange(345)*rate/11025
            frames = np.interp(at,np.arange(len(piece)),piece,right=0)
            q.append(descriptor(frames,345))
            positions.append((name,t//step))
    return np.stack(q),positions


def libraryblocks(path,width=8192):
    with ZipFile(path) as archive, archive.open("vectors.npy") as stream:
        version = np.lib.format.read_magic(stream)
        reader = {(1,0):np.lib.format.read_array_header_1_0,(2,0):np.lib.format.read_array_header_2_0}
        shape,fortran,dtype = reader[version](stream)
        if fortran or len(shape)!=2:
            raise ValueError("the sound index must contain row-major descriptors")
        rows,columns = shape
        overlap = max(lengths)-1
        tail = np.empty((0,columns),dtype)
        for start in range(0,rows,width):
            count = min(rows-start,width+overlap)-len(tail)
            data = stream.read(count*columns*dtype.itemsize)
            section = np.frombuffer(data,dtype).reshape(count,columns)
            section = np.concatenate((tail,section))
            yield start,min(width,rows-start),section
            tail = section[width:].copy()


def retrieve(index,queries,positions,width):
    with np.load(index) as data:
        ids = data["ids"]
        offsets = data["offsets"]
    totals = len(queries)
    count = [np.array([i for i,(name,_) in enumerate(positions)
                      if i+n<=totals and positions[i+n-1][0]==name],dtype=np.intp) for n in lengths]
    best = [np.full((len(k),width),-np.inf,np.float32) for k in count]
    found = [np.zeros(v.shape,np.int32) for v in best]
    weights = np.ones(queries.shape[1],np.float32)
    weights[:17] = .58
    weights[64:] = .45
    q = queries*weights
    q /= np.maximum(1e-8,np.linalg.norm(q,axis=1,keepdims=True))
    for start,size,section in libraryblocks(index):
        block = section*weights
        block /= np.maximum(1e-8,np.linalg.norm(block,axis=1,keepdims=True))
        dot = q@block.T
        for k,(n,rows) in enumerate(zip(lengths,count)):
            available = min(size,dot.shape[1]-n+1)
            if available<1:
                continue
            scores = dot[rows,:available].copy()
            for j in range(1,n):
                scores += dot[rows+j,j:j+available]
            scores[:,ids[start:start+available]!=ids[start+n-1:start+n-1+available]] = -np.inf
            picks = min(width,available)
            chosen = np.argpartition(scores,-picks,axis=1)[:,-picks:]
            values = np.concatenate([best[k],np.take_along_axis(scores,chosen,axis=1)],axis=1)
            indices = np.concatenate([found[k],start+chosen],axis=1)
            take = np.argpartition(values,-width,axis=1)[:,-width:]
            best[k] = np.take_along_axis(values,take,axis=1)
            found[k] = np.take_along_axis(indices,take,axis=1)
    candidates = defaultdict(dict)
    for n,rows,indices,scores in zip(lengths,count,found,best):
        for row,matches,values in zip(rows,indices,scores):
            name,t = positions[row]
            candidates[name][f"{t}/{n}"] = [[int(ids[i]),int(round(offsets[i]*1000))]
                                            for i in matches[np.isfinite(values)]]
    return candidates


#//////////////////////////////////////////////////////////////////////#


def variants(rows,source,count,speeds):
    for sid,ms,*offset in sorted(set(tuple(v) for v in rows)):
        data = source(sid)
        for speed in speeds:
            ratio = 2**(speed/12)
            center = round(ms*rate/1000+(offset[0] if offset else 0)*hop*ratio)
            low = max(0,center-round(step*.7))
            high = min(len(data)-int(count*hop*ratio)-1,center+round(step*.7))
            if high<low:
                continue
            padding = len(window)//2
            positions = low+np.arange(-padding,(high-low)/ratio+count*hop+padding)*ratio
            first = max(0,int(positions[0])-1)
            last = min(len(data),int(positions[-1])+2)
            crop = data[first:last]
            sampled = np.arange(first,last)
            mid = np.interp(positions,sampled,crop.mean(axis=1),left=0,right=0)
            difference = (crop[:,0]-crop[:,-1])*.5
            diff = np.interp(positions,sampled,difference,left=0,right=0)
            spec = features(mid[padding%hop:])[padding//hop:]
            side = features(diff[padding%hop:])[padding//hop:]
            spec = np.hypot(spec,side)
            ticks = np.arange(int((high-low)/(ratio*hop))+1)
            starts = np.rint((low+ticks*hop*ratio)*1000/rate).astype(int)
            clips = spec[ticks[:,None]+np.arange(count)]
            sideclips = side[ticks[:,None]+np.arange(count)]
            yield sid,speed,starts,clips,sideclips


def refine(samples,rows,source,speeds):
    frames = (len(samples)+step-1)//step
    ref = features(np.pad(samples,(0,frames*step-len(samples))))
    scale = np.maximum(np.sqrt(np.mean(ref**2,axis=0)),np.max(ref)*.014+.0001)**-.35
    ref *= scale
    refpower = float(np.sum(ref**2))
    best = np.full(frames+1,np.inf)
    best[0] = 0
    history = {}
    for t in range(frames):
        for n in lengths:
            if t+n>frames:
                continue
            target = ref[t*6:(t+n)*6]
            power = float(np.sum(target**2))
            error = power
            events = []
            pool = []
            if power>refpower*.000025:
                for sid,speed,starts,clips,side in variants(rows[f"{t}/{n}"],source,n*6,speeds):
                    clips *= scale
                    dots = np.einsum("ijk,jk->i",clips,target)
                    energy = np.einsum("ijk,ijk->i",clips,clips)
                    gains = np.clip(dots/np.maximum(energy,1e-7),0,1)
                    losses = power-gains*(2*dots-gains*energy)
                    side *= scale
                    sidepower = .34*np.einsum("ijk,ijk->i",side,side)
                    losses += gains**2*sidepower
                    idx = int(np.argmin(losses))
                    start = int(starts[idx])
                    gain = round(float(gains[idx]),4)
                    event = [sid,start,start+round(n*step*2**(speed/12)*1000/rate),gain,speed]
                    pool.append((float(losses[idx]),event,clips[idx].copy(),sidepower[idx]))
                if pool:
                    pool.sort(key=lambda v:v[0])
                    primaryerror,main,primary,primaryside = pool[0]
                    if primaryerror<error:
                        error = primaryerror
                        events = [main]
                    residual = np.sqrt(np.maximum(0,target**2-(primary*main[3])**2))
                    for _,event,secondary,secondaryside in pool:
                        if event[0]==main[0]:
                            continue
                        gain = min(1,float(np.sum(residual*secondary)/max(np.sum(secondary**2),1e-7)))
                        for ratio in (.64,.90):
                            complement = secondary*gain*ratio
                            base = np.sqrt(np.maximum(0,target**2-complement**2))
                            first = min(1,float(np.sum(base*primary)/max(np.sum(primary**2),1e-7)))
                            mixed = np.sqrt((primary*first)**2+complement**2)
                            loss = float(np.sum((mixed-target)**2))+refpower*.0025
                            loss += primaryside*first**2+secondaryside*(gain*ratio)**2
                            if loss<error:
                                error = loss
                                events = [[*main[:3],round(first,4),main[4]],
                                          [*event[:3],round(gain*ratio,4),event[4]]]
            cost = best[t]+error+(refpower*.0029 if events else 0)
            if cost<best[t+n]:
                best[t+n] = cost
                history[t+n] = t,events
    track = []
    t = frames
    while t:
        t,events = history[t]
        if events:
            track.append([t*step*1000/rate,[e[:4] if not e[4] else e for e in events]])
    return track[::-1]


def smoothcuts(events,source):
    output = []
    for i,(time,parts) in enumerate(events):
        playable = []
        for event in parts:
            sid,start,end = event[:3]
            audio = source(sid)
            for index,ms in ((1,start),(2,end)):
                choices = np.arange(max(0,ms-2),min((len(audio)-1)*1000//rate,ms+2)+1)
                if len(choices):
                    peaks = abs(audio[np.rint(choices*rate/1000).astype(int)])
                    if peaks.ndim==2:
                        peaks = peaks.max(axis=1)
                    event[index] = int(choices[np.argmin(peaks+.01*abs(choices-ms))])
            limit = int(len(audio)*1000/rate)
            if i+1<len(events):
                ratio = 2**(event[4]/12) if len(event)>4 else 1
                limit = min(limit,event[1]+int((events[i+1][0]-time)*ratio+1e-6))
            event[2] = min(event[2],limit)
            if event[2]>event[1] and event[3]>0:
                playable.append(event)
        if playable:
            output.append([time,playable])
    return output


def bursts(ref):
    envelope = np.linalg.norm(ref,axis=1)
    active = envelope>envelope.max()*.052
    boundaries = np.flatnonzero(np.diff(np.r_[False,active,False])).reshape(-1,2)
    groups = []
    for start,end in boundaries:
        if groups and start-groups[-1][1]<4:
            groups[-1][1] = end
        else:
            groups.append([start,end])
    for start,end in groups:
        start = max(0,start-1)
        end = min(len(ref),end+1)
        while end-start>48:
            split = start+27+int(np.argmin(envelope[start+27:min(end-7,start+47)]))
            yield start,split
            start = split
        yield start,end


def phrases(samples,rows,source,speeds):
    ref = features(samples)
    scale = np.maximum(np.sqrt(np.mean(ref**2,axis=0)),np.max(ref)*.012+.0001)**-.36
    ref *= scale
    events = []
    for start,end in bursts(ref):
        candidates = []
        for key,entries in rows.items():
            t,n = map(int,key.split("/"))
            if start-2<=t*6<end and (t+n)*6<=end+6:
                candidates.extend([sid,ms,start-t*6] for sid,ms in entries)
        best = 0
        event = None
        for sid,speed,starts,clips,side in variants(candidates,source,end-start,speeds):
            clips *= scale
            side *= scale
            dots = np.einsum("ijk,jk->i",clips,ref[start:end])
            energy = np.einsum("ijk,ijk->i",clips,clips)+.6*np.einsum("ijk,ijk->i",side,side)
            gains = np.clip(dots/np.maximum(energy,1e-5),0,1)
            merit = gains*(2*dots-gains*energy)
            idx = int(merit.argmax())
            if merit[idx]>best:
                begin = int(starts[idx])
                duration = max(1,round((end-start)*hop*2**(speed/12)*1000/rate))
                event = [sid,begin,begin+duration,round(float(gains[idx]),4)]
                if speed:
                    event.append(speed)
                best = merit[idx]
        if event:
            events.append([round(start*hop*1000/rate,2),[event]])
    return events


def envelope(samples):
    samples = np.pad(samples,(0,(-len(samples))%48))
    return np.sqrt(np.mean(samples.reshape(-1,48)**2,axis=1))


def intervals(samples):
    strength = envelope(samples)
    active = strength>.10*strength.max()
    edges = np.flatnonzero(np.diff(np.r_[False,active,False])).reshape(-1,2)
    groups = []
    for start,end in edges:
        if groups and start-groups[-1][1]<9:
            groups[-1][1] = end
        else:
            groups.append([start,end])
    return [(max(0,int(start-2)*48),min(len(samples),int(end+6)*48)) for start,end in groups]


def anchors(rows,seeds,start,end):
    anchors = []
    first = start/step
    final = end/step
    for time,events in seeds:
        frame = time*rate/1000/step
        if first-1.1<=frame<=final+.4:
            for sid,ms,_,_,*speed in events:
                anchors.append((sid,ms,frame,speed[0] if speed else 0))
    relevant = []
    for key,entries in rows.items():
        frame,length = map(int,key.split("/"))
        if first-.8<=frame<=final and frame+length<=final+1.2:
            distance = abs(length-(final-first))*.25+abs(frame-first)
            relevant.append((distance,entries,frame))
    for _,entries,frame in sorted(relevant,key=lambda row:row[0])[:7]:
        anchors.extend((sid,ms,frame,0) for sid,ms in entries)
    return list(dict.fromkeys(anchors))


#//////////////////////////////////////////////////////////////////////#


def attackdescriptor(spec,strength):
    return np.concatenate([(spec/max(np.linalg.norm(spec),.0001)*.89).ravel(),
                           strength/max(np.linalg.norm(strength),.00001)*.456])


def matchattack(samples,start,end,rows,seeds,source,scale,speeds):
    samples = samples[start:end]
    target = attackdescriptor(features(samples)*scale,envelope(samples))
    targetenergy = np.sum(samples**2)
    best = 0
    event = None
    for sid,offset,frame,pitch in anchors(rows,seeds,start,end):
        data = source(sid)
        for speed in sorted({*speeds,pitch}):
            ratio = 2**(speed/12)
            center = offset+(start-frame*step)*ratio*1000/rate
            begins = np.unique(np.rint(np.maximum(0,center+np.arange(-12,13,4))).astype(int))
            width = max(1,round(len(samples)*ratio/rate*1000))
            begins = begins[begins+width<=len(data)*1000/rate]
            positions = np.arange(len(samples))*ratio
            for begin in begins:
                coordinates = begin*rate/1000+positions
                left = int(coordinates[0])
                right = min(len(data),int(coordinates[-1])+2)
                crop = data[left:right]
                grid = np.arange(left,right)
                mid = np.interp(coordinates,grid,crop.mean(axis=1))
                side = np.interp(coordinates,grid,(crop[:,0]-crop[:,-1])*.5)
                level = np.sum(mid**2+side**2)
                if level<.00001:
                    continue
                sidespec = features(side)*scale
                spec = np.hypot(features(mid)*scale,sidespec)
                strength = np.hypot(envelope(mid),envelope(side))
                balance = np.sum(sidespec**2)/max(.00001,np.sum(spec**2))
                gain = np.sqrt(targetenergy/level)
                similarity = float(np.dot(target,attackdescriptor(spec,strength)))
                quality = similarity*min(1,1/gain)**.25-.16*balance
                if quality>best:
                    best = quality
                    event = [sid,int(begin),int(begin+width),round(min(float(gain),1),4)]
                    if speed:
                        event.append(speed)
    return best,event


def fitattacks(samples,rows,seeds,source,speeds):
    ref = features(samples)
    scale = np.maximum(np.sqrt(np.mean(ref**2,axis=0)),np.max(ref)*.012+.0001)**-.35
    events = []
    for start,end in intervals(samples):
        score,event = matchattack(samples,start,end,rows,seeds,source,scale,speeds)
        chosen = [(start,event)] if event else []
        if end-start>rate*.052:
            strength = envelope(samples[start:end])
            low = max(11,int(len(strength)*.30))
            high = min(len(strength)-10,int(len(strength)*.72))
            if high>low:
                split = start+(low+int(np.argmin(strength[low:high])))*48
                left,attack = matchattack(samples,start,split,rows,seeds,source,scale,speeds)
                right,release = matchattack(samples,split,end,rows,seeds,source,scale,speeds)
                fraction = np.sum(samples[start:split]**2)/max(.00001,np.sum(samples[start:end]**2))
                if attack and release and fraction*left+(1-fraction)*right>score+.045:
                    chosen = [(start,attack),(split,release)]
        events.extend([round(at*1000/rate,2),[event]] for at,event in chosen)
    return events


#//////////////////////////////////////////////////////////////////////#


def savejson(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    with temporary.open("w",encoding="utf-8") as stream:
        json.dump(value,stream,separators=(",",":"))
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--gdgen",required=True,type=Path)
    parser.add_argument("--cache",required=True,type=Path)
    parser.add_argument("--output",required=True,type=Path)
    parser.add_argument("--width",default=12,type=int)
    parser.add_argument("--speeds",nargs="+",type=int)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--phrases",action="store_true",help="fit one sound to each audible burst")
    modes.add_argument("--onsets",action="store_true",help="fit attacks and releases around short gaps")
    parser.add_argument("--seed",action="append",type=Path,default=[],help="additional sound banks for onset matching")
    parser.add_argument("--cues",nargs="+")
    options = parser.parse_args()
    if not options.speeds:
        options.speeds = [-4,-2,0,2,4]
        if options.phrases:
            options.speeds = [-6,-3,0,3,6]
        if options.onsets:
            options.speeds = [-4,0,4]
    if min(options.speeds)<-12 or max(options.speeds)>12:
        parser.error("speed must be between -12 and 12 semitones")
    if options.width<1 or options.width>512:
        parser.error("width must be between 1 and 512")
    if options.seed and not options.onsets:
        parser.error("seed banks require onset matching")
    if options.cache.resolve()==options.output.resolve():
        parser.error("the index cache and output must have different paths")
    sys.path.insert(0,str(options.gdgen.resolve()))
    from gdgen.sfx import descriptor

    names = json.loads(Path(__file__).with_name("sounds.json").read_bytes())
    if options.cues and not set(options.cues)<=names.keys():
        parser.error("unknown cue name")
    cues = {name:audio(root/"content/sounds/sfx"/(name+".wav")) for name in names}
    directory = options.gdgen/"data/sfx"
    index = directory/"index-31ms.npz"
    key = [2,options.width,index.stat().st_size,index.stat().st_mtime_ns,
           [[name,hashlib.sha256(data.tobytes()).hexdigest()] for name,data in cues.items()]]
    candidates = None
    if options.cache.exists():
        cached = json.loads(options.cache.read_bytes())
        if cached.get("key")==key:
            candidates = cached["candidates"]
    if candidates is None:
        print("searching the sound library",flush=True)
        q,pos = querydata(cues,descriptor)
        candidates = retrieve(index,q,pos,options.width)
        savejson(options.cache,{"key":key,"candidates":candidates})

    @lru_cache(maxsize=72)
    def source(sid):
        return stereo(directory/"files"/f"s{sid}.ogg")

    bank = {}
    partial = options.output.with_name(f"{options.output.stem}.{os.getpid()}.partial.json")
    fit = phrases if options.phrases else refine
    if options.onsets:
        seeds = defaultdict(list)
        for saved in [*(json.loads(path.read_bytes()) for path in options.seed),names]:
            for name,frames in saved.items():
                seeds[name.partition("__")[0]].extend(frames)
    for name,x in cues.items():
        if options.cues and name not in options.cues:
            continue
        if options.onsets:
            events = fitattacks(x,candidates[name],seeds[name],source,options.speeds)
        else:
            events = fit(x,candidates[name],source,options.speeds)
        bank[name] = smoothcuts(events,source)
        savejson(partial,bank)
        print(name,len(bank[name]),flush=True)
    partial.replace(options.output)


if __name__ == "__main__":
    main()
