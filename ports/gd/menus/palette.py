from collections import Counter

from .splash import hsv


def compact(g):
    fixed = {channel for key,channel in g.tints.items() if len(key)==2}
    dynamic = {channel for channel in g.tints.values() if channel not in fixed}
    protected = {1000,1001,1009}
    retained = set()
    uses = Counter()
    for row in g.objects:
        for prop,flag,adjust in ((21,41,43),(22,42,44)):
            channel = row.get(prop)
            if channel in fixed:
                uses[channel] += 1
                if row[1] in (914,1615) or (row.get(flag) and adjust in row):
                    retained.add(channel)
    weights = Counter()
    for channel in fixed-retained:
        alpha = g.colors[channel][3]
        nearest = round(alpha*255)/255
        if not nearest or abs(nearest-alpha)>1e-7:
            weights[alpha] += max(1,uses[channel])*abs(nearest-alpha)
    remaining = 744-len(dynamic)-len(retained)
    required = {a for a in weights if round(a*255)==0}
    ranked = sorted(weights.keys()-required,key=lambda a:(-weights[a],a))
    extraalphas = required|set(ranked[:max(0,remaining-len(required))])
    spare = max(0,744-len(dynamic)-len(retained)-len(extraalphas))
    retained.update([ch for ch,_ in uses.most_common() if ch not in retained][:spare])
    convert = {}
    alphas = {}
    planned = {k:g.colors[k] for k in (*range(1,256),*protected)}
    def allocate(rgba):
        channel = len(planned)-len(protected)+1
        if channel>999:
            raise ValueError(f"artwork exceeds 999 color channels at {channel}")
        planned[channel] = rgba
        return channel
    remap = {channel:allocate(g.colors[channel]) for channel in sorted(retained|dynamic)}
    for channel in fixed-retained:
        r,green,b,a = g.colors[channel]
        base = round(a*255)
        if a in extraalphas:
            if a not in alphas:
                alphas[a] = allocate((255,0,0,a))
            base = alphas[a]
        convert[channel] = base,hsv(r,green,b)
    for row in g.objects:
        for prop,flag,adjust in ((21,41,43),(22,42,44)):
            old = row.get(prop)
            if old in convert:
                row[prop],row[adjust] = convert[old]
                row[flag] = 1
            elif old in remap:
                row[prop] = remap[old]
        if row[1]==899 and row.get(23) in remap:
            row[23] = remap[row[23]]
    g.colors = planned
