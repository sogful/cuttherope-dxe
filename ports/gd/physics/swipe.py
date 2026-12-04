import base64


def swipe(anchors, obj, trigger, item, assign, calc, cut, tick):
    press, release, sample = 5, 6, 7
    center = 200
    obj(2016,285,160,{57:center,155:1,506:1})
    trigger(1914,2,{71:center,155:1,212:1,10:0})
    for label in [
        f"inf_inp:2 mouseX {item('screenx')}",
        f"inf_inp:2 mouseY {item('screeny')}",
        f"inf_inp:2 windowWidth {item('width')}",
        f"inf_inp:2 windowHeight {item('height')}",
        f"inf_inp:1 leftMouse 1 {press}",
        f"inf_inp:1 leftMouse 0 {release}",
    ]:
        obj(914, 450, 390, {31: base64.urlsafe_b64encode(label.encode()).decode()})
    assign("one", 1)
    for group in (press,sample):
        for axis,extent,value in (("x","width",285),("y","height",160)):
            calc("half"+axis,extent,factor=.5,group=group)
            calc("mouse"+axis,"screen"+axis,2,"half"+axis,group=group)
            trigger(1817,group,{80:item("mouse"+axis),77:value})
    for axis in "xy":
        calc("previous" + axis, "mouse" + axis, group=press)
    assign("dragging", 1, press)
    trigger(1811, tick, {80: item("dragging"), 77: 1, 56: 1, 51: sample})
    trigger(1811, release, {80: item("dragging"), 77: 1, 56: 1, 51: sample})
    assign("dragging", 0, release)

    def edit(out, a, op=1, b=None, **opts):
        calc(out, a, op, b, group=sample, **opts)

    def cross(out, first, second):
        edit("left", first + "x", 3, second + "y")
        edit("right", first + "y", 3, second + "x")
        edit(out, "left", 2, "right")

    def sign(out):
        edit("abs", out, absolute=True)
        edit("divisor", "abs", 1, "one")
        edit(out, out, 4, "divisor")

    def sides(out, edge, first, second):
        cross("sidea", edge, first)
        sign("sidea")
        cross("sideb", edge, second)
        sign("sideb")
        edit("sum", "sidea", 1, "sideb")
        edit("same", "sum", absolute=True)
        edit("same", "same", factor=0.5, rounding=2)
        edit(out, "one", 2, "same")

    for axis in "xy":
        edit("stroke" + axis, "mouse" + axis, 2, "previous" + axis)
        edit("topayload" + axis, "draw" + axis, 2, "previous" + axis)
    for index, anchor in enumerate(anchors):
        tag = str(index)
        for axis, value in zip("xy", anchor):
            name = "anchor" + axis + tag
            assign(name, value)
            edit("rope" + axis, "draw" + axis, 2, name)
            edit("toanchor" + axis, name, 2, "previous" + axis)
            edit("tostart" + axis, "previous" + axis, 2, name)
            edit("toend" + axis, "mouse" + axis, 2, name)
        cross("direction", "stroke", "rope")
        sign("direction")
        edit("moving", "direction", absolute=True)
        sides("hitstroke", "stroke", "toanchor", "topayload")
        sides("hitrope", "rope", "tostart", "toend")
        edit("hit", "hitstroke", 3, "hitrope")
        edit("hit", "hit", 3, "moving")
        trigger(1811, sample, {80: item("hit"), 77: 1, 56: 1, 51: cut[index]})
    for axis in "xy":
        edit("previous" + axis, "mouse" + axis)
