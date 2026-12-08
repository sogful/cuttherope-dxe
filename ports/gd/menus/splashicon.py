import cv2
import numpy as np
from PIL import Image

from .materials import geometry
from .panelart import textatlas, transform


#//////////////////////////////////////////////////////////////////////#


def inputicon(source, resources, lettertrace):
    rgba = np.asarray(source.convert("RGBA").resize((330, 330), Image.Resampling.LANCZOS))
    rgb = rgba[:, :, :3].astype(np.int16)
    rows = []

    def rect(x, y, w, h, tone):
        rows.append([495, x + w/2, y + h/2, w/40, h/40, 0, tone])

    def oval(x, y, w, h, tone):
        rows.append([497, x + w/2, y + h/2, w/50, h/50, 0, tone])

    def rounded(inset, radius, tone):
        width = 330 - 2*inset
        rect(inset + radius, inset, width - 2*radius, width, tone)
        rect(inset, inset + radius, width, width - 2*radius, tone)
        for x in (inset, 330 - inset - 2*radius):
            for y in (inset, 330 - inset - 2*radius):
                oval(x, y, 2*radius, 2*radius, tone)

    rounded(0, 62, "ffffff")
    rounded(16, 46, "000000")
    for inset, radius, samplex in ((32, 34, 39), (45, 21, 54)):
        topcolor = "173b91" if inset == 32 else "2859ad"
        bottomcolor = "0c2055" if inset == 32 else "143679"
        rounded(inset,radius,bottomcolor)
        rect(inset+radius,inset,330-2*(inset+radius),radius,topcolor)
        rect(inset,inset+radius,330-2*inset,3,topcolor)
        for x in (inset,330-inset-2*radius):
            oval(x,inset,2*radius,2*radius,topcolor)
        for top in range(inset+radius,330-inset-radius,13):
            height = min(13,330-inset-radius-top)
            center = top + height/2
            left = inset
            tone = np.median(rgb[max(65,min(262,int(center))),samplex:samplex+5], axis=0)
            if inset == 45:
                tone = np.median(rgb[max(46,min(282,int(center))),174:179],axis=0)
                if tone[2]-tone[0]<45:
                    nearby = rgb[max(46,min(282,int(center))),48:283]
                    tone = np.median(nearby[nearby[:,2]-nearby[:,0]>70],axis=0)
            tone = bytes(np.nan_to_num(tone).astype("uint8")).hex()
            rect(left, top, 330-2*left, height+.08, tone)

    def trace(mask, tone, tolerance):
        return [[*shape,tone] for shape in geometry(mask, tolerance)]

    rect(59,167,106,107,"ffffff")
    rect(63,171,98,99,"000000")
    light = rgb.min(axis=2)>155

    def region(x,y,w,h):
        mask = np.zeros(light.shape, dtype=bool)
        mask[y:y+h,x:x+w] = light[y:y+h,x:x+w]
        return mask

    key = region(82,188,64,60)
    cursor = region(181,168,99,113)
    cursorfill = np.zeros(light.shape,np.uint8)
    contours,_ = cv2.findContours(cursor.astype("uint8"),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(cursorfill,contours,-1,1,-1)
    arrows = region(128,118,49,71) | region(257,118,53,79)
    for x in (63,206):
        circle = np.zeros(light.shape,np.uint8)
        cv2.circle(circle,(x+35,117),36,1,-1)
        arrows[circle!=0] = False
    arrows[166:172,128:133] = False
    arrows[168:190,162:167] = False
    arrowoutline = cv2.dilate(arrows.astype("uint8"),cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(11,11)))
    for x,w in ((46,117),(168,136)):
        rect(x+7,52,w-14,31,"000000")
        rect(x,58,w,19,"000000")
        for offset in (0,w-14):
            for y in (52,69):
                oval(x+offset,y,14,14,"000000")

    for word,x,y,width in (("KEYB.",50,56,109),("MOUSE",172,55,128)):
        atlas = np.asarray(textatlas(resources,"bigFont",word))
        mask = (atlas[:,:,3]>120) & (atlas[:,:,:3].mean(axis=2)>90)
        yy,xx = np.where(mask)
        glyphs = mask[yy.min():yy.max()+1,xx.min():xx.max()+1]
        rows.extend(transform([[*shape,"ffffff"] for shape in lettertrace(glyphs,3.)],x,y,width/glyphs.shape[1]))

    pointer = trace(cursorfill,"000000",1.3) + trace(cursor,"ffffff",1.4)
    for tolerance in (1.,1.25,1.5,1.75,2.,2.5,3.):
        art = trace(key,"ffffff",tolerance)
        art.extend(pointer)
        art += trace(arrowoutline,"000000",tolerance) + trace(arrows,"ffffff",tolerance)
        if len(rows)+len(art)+4<=605:
            break
    rows.extend(art)
    for x in (63,206):
        oval(x,82,71,71,"000000")
        oval(x+4,86,63,63,"ffffff")
    if len(rows)>605:
        raise ValueError(f"input icon exceeds the splash object budget ({len(rows)})")
    return rows
