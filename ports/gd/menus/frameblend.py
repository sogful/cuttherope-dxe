def sampled(builder, frames, loop=False):
    if not getattr(builder.demo, "halfrate", False):
        return list(enumerate(frames))
    indices = list(range(0, len(frames), 2))
    if not loop and len(indices) > 1:
        indices[-1] = len(frames) - 1
    return [(i, frames[i]) for i in indices]


def alpha(g, event, group, opacity, seconds=0):
    g.trigger(event, 1007, {51:group, 35:opacity, 10:seconds})


def blend(g, event, previous, current, seconds):
    if previous != current:
        alpha(g, event, previous, 0, seconds)
        alpha(g, event, current, 1, seconds)
