from functools import cache

import numpy as np
from PIL import Image


@cache
def track(path):
    with Image.open(path) as image:
        pixels = np.asarray(image.convert("RGBA"),dtype=float)
    height,width = pixels.shape[:2]
    profile = np.median(pixels,axis=1)
    alpha = profile[:,3:4]/255
    black = profile[:,:3]*alpha
    composite = np.hstack((black,black+255*(1-alpha)))
    result = []
    start = 0
    while start<height:
        end = start+1
        while end<height and np.ptp(composite[start:end+1],axis=0).max()<=3:
            end += 1
        r,g,b,a = np.rint(profile[start:end].mean(axis=0)).astype(int)
        if a:
            result.append((495,width/2,(start+end)/2,width/38.4,(end-start)/38.4,0,0,0,
                           int(r),int(g),int(b),int(a),5,0,0))
        start = end
    return result
