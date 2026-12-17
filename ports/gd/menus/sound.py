import json
from pathlib import Path


actions = {
    "game/pop bubble":"bubble_break",
    "game/fed commit":"monster_chewing",
    "game/open mouth now":"monster_open",
    "game/close mouth now":"monster_close",
    "animation/pose sad":"monster_sad",
    "game/popped commit":"candy_break",
    "rainbow/open results":"win",
}


#//////////////////////////////////////////////////////////////////////#


def soundfields(event):
    sid,begin,end,volume,*effects = event
    fields = {36:1,392:sid,406:volume,408:begin,410:end,421:1,422:.5,433:1,490:(end-begin)/1000}
    fields.update((key,value) for key,value in zip((404,409,411),effects) if value)
    return fields


def primeaudio(g,bank):
    crops = {(*event[:3],0,*event[4:]) for frames in bank.values()
             for _,events in frames for event in events}
    for index,event in enumerate(sorted(crops)):
        batch = f"audio/prime {index//6}"
        if index%6==0:
            g.spawn("settings/sound 1 apply",batch,.04+.075*(index//6))
            g.compare(batch,"sound",1,batch+" play")
        g.trigger(batch+" play",3602,{**soundfields(event),489:1})


def buildsound(demo,bank=None):
    from .gameplay import roundbuilder, slots

    g = demo.g
    if bank is None:
        bank = json.loads(Path(__file__).with_name("sounds.json").read_bytes())
    for name,frames in bank.items():
        start = "audio/"+name
        for time,events in frames:
            play = start
            if time:
                step = f"{start} {time:g}"
                play = step+" play"
                g.spawn(start,step,time/1000)
                g.compare(step,"sound",1,play)
            for event in events:
                g.trigger(play,3602,soundfields(event))
    primeaudio(g,bank)

    for slot in range(slots["grab"]):
        extension = f"audio/stretch {slot}"
        g.assign("game/initialize",extension,0)
        roundbuilder.calc(demo,f"rope solve/{slot}",extension,"length",factor=1000)
        node = f"audio/pluck {slot}"
        g.compare(f"cut/release {slot}","sound",1,node)
        roundbuilder.calc(demo,node,"audio/tension",extension,4,f"grab{slot}radius")
        g.compare(node,"sound",1,"audio/choose pluck")
    choose = "audio/choose pluck"
    g.assign(choose,"audio/pluck variant",1)
    for i,threshold in enumerate((1003,1010,1038),2):
        step = f"audio/tension {i}"
        g.compare(choose,"audio/tension",threshold,step,1)
        g.assign(step,"audio/pluck variant",i)
    for i in range(1,5):
        g.compare(choose,"audio/pluck variant",i,f"audio/rope_bleak_{i}")

    for event in list(g.pending):
        kind = event.partition("contact/take ")[2]
        if kind.startswith("star"):
            g.compare(event,"sound",1,"audio/star")
        sound = None
        if kind.startswith("bubble"):
            sound = "bubble"
        elif kind.startswith("grab"):
            sound = "rope_get"
        else:
            sound = actions.get(event)
        if sound:
            g.compare(event,"sound",1,"audio/"+sound)
    for amount in range(1,4):
        g.compare("audio/star","stars",amount,f"audio/star_{amount}")
    taps = {"about/release unlock"}
    for targets in demo.hitboxes.values():
        for _,_,_,_,_,action in targets:
            if action.startswith("levels/check tile "):
                action = action.replace("check tile","select")
            taps.add(action)
    for action in sorted(taps):
        g.compare(action,"sound",1,"audio/tap")
