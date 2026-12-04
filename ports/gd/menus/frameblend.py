from collections import Counter, defaultdict
from difflib import SequenceMatcher


def sampled(builder, frames, loop=False):
    if not getattr(builder.demo, "halfrate", False):
        return list(enumerate(frames))
    indices = list(range(0, len(frames), 2))
    if not loop and len(indices) > 1:
        indices[-1] = len(frames) - 1
    return [(i, frames[i]) for i in indices]


#//////////////////////////////////////////////////////////////////////#


def layers(g, name, frames, draw):
    frames = list(dict.fromkeys(frames))
    shapes = {}
    rows = []
    order = []
    membership = []
    expected = []
    available = set()
    aliases = {}
    distinct = {}
    for index,frame in enumerate(frames):
        start = len(g.objects)
        draw(frame)
        codes = []
        for row in g.objects[start:]:
            key = tuple((k,round(v,6) if isinstance(v,float) else v) for k,v in row.items() if k!=108)
            if key not in shapes:
                shapes[key] = len(rows)
                rows.append(row)
            codes.append(shapes[key])
        available.update(row[108] for row in g.objects[start:])
        del g.objects[start:]
        expected.append(codes)
        signature = tuple(codes)
        if signature in distinct:
            aliases[index] = distinct[signature]
            continue
        distinct[signature] = index
        bit = 1<<index
        merged = []
        masks = []
        left = right = 0
        matcher = SequenceMatcher(None,order,codes,autojunk=False)
        for a,b,n in matcher.get_matching_blocks():
            merged.extend(order[left:a])
            masks.extend(membership[left:a])
            merged.extend(codes[right:b+n])
            masks.extend([bit]*(b-right))
            masks.extend(mask|bit for mask in membership[a:a+n])
            left,right = a+n,b+n
        order,membership = merged,masks

    counts = Counter(membership)
    shared = sorted((m for m in counts if m.bit_count()>1),
                    key=lambda m:counts[m]*(m.bit_count()-1),reverse=True)
    # Preserve scarce GD group IDs for the other rooms.
    budget = max(2,len(frames)//3)
    keep = set(shared[:budget])
    if name=="animation/target":
        for mask in shared[budget:budget*2]:
            if counts[mask]*(mask.bit_count()-1)>=32:
                keep.add(mask)
    available = sorted(available,reverse=True)
    sets = defaultdict(set)
    groups = {}
    actual = [[] for _ in frames]
    for code,mask in zip(order,membership,strict=True):
        indices = [i for i in range(len(frames)) if mask & (1<<i)]
        masks = [mask] if len(indices)==1 or mask in keep else [1<<i for i in indices]
        for part in masks:
            if part not in groups:
                group = available.pop() if available else g.group(f"{name} parts {len(groups)}")
                groups[part] = group
                for i in indices:
                    if part & (1<<i):
                        sets[frames[i]].add(group)
            g.objects.append({**rows[code],108:groups[part]})
            for i in indices:
                if part & (1<<i):
                    actual[i].append(code)
    for i,original in enumerate(expected):
        representative = aliases.get(i,i)
        assert actual[representative]==original
        sets[frames[i]] = sets[frames[representative]]
    return {frame:frozenset(sets[frame]) for frame in frames}


def switch(g,event,old,new):
    for on,groups in ((0,old-new),(1,new-old)):
        for group in sorted(groups):
            g.trigger(event,1049,{51:group,56:on})


def select(g,event,groups,visible):
    for group in sorted(groups):
        g.trigger(event,1049,{51:group,56:int(group in visible)})
