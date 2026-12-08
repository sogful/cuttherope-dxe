import cv2
import numpy as np


#//////////////////////////////////////////////////////////////////////#

def coverage(kind, parameters, size):
    x,y,w,h,angle = parameters
    canvas = np.zeros(size,np.uint8)
    if w < .25 or h < .25:
        return canvas.astype(np.float32)
    if kind == 497:
        cv2.ellipse(canvas,(round(x*16),round(y*16)),(round(w*8),round(h*8)),
                    angle,0,360,255,-1,cv2.LINE_AA,4)
    else:
        corners = cv2.boxPoints(((x,y),(w,h),angle))
        cv2.fillConvexPoly(canvas,np.rint(corners*16).astype(np.int32),255,cv2.LINE_AA,4)
    return canvas.astype(np.float32)/255


def refine(shapes,mask):
    if not shapes:
        return []
    scale=46/mask.shape[0]
    height,width=mask.shape
    target=cv2.resize(mask.astype(np.float32),(max(2,round(width*scale)),46),interpolation=cv2.INTER_AREA)
    target=np.pad(target,5)
    layers=[]
    for kind,x,y,w,h,angle,val in shapes:
        unit=38.4 if kind==495 else 50
        params=np.array([x*scale+4.5,y*scale+4.5,w*unit*scale,h*unit*scale,angle])
        layers.append([kind,params,val,coverage(kind,params,target.shape)])
    def compose(stack):
        visible=np.ones_like(target)
        image=np.zeros_like(target)
        for _,_,val,alpha in reversed(stack):
            image+=visible*alpha*val
            visible=visible*(1-alpha)
        return image,visible
    for step in (3,2,1.5,1.1,.8,.5,.3):
        for i in range(len(layers)):
            kind,params,val,alpha=layers[i]
            front,visible=compose(layers[i+1:])
            back,_=compose(layers[:i])
            base=front+visible*back-target
            gain=visible*(val-back)
            def cost(alpha):
                return cv2.norm(base+gain*alpha,cv2.NORM_L2SQR)
            best=cost(alpha)
            other=497 if kind==495 else 495
            for dilation in (.88,1,1.14,1.27):
                replacement=params.copy()
                replacement[2:4]*=dilation
                candidate=coverage(other,replacement,target.shape)
                score=cost(candidate)
                if score<best:
                    best=score
                    kind=other
                    params=replacement
                    layers[i]=[kind,params,val,candidate]
                    break
            for dim,delta in enumerate((step,step,step*1.7,step*1.7,step*2.5)):
                start=params[dim]
                choices=[]
                for direction in (-1,1):
                    params[dim]=start+direction*delta
                    candidate=coverage(kind,params,target.shape)
                    choices.append((cost(candidate),params[dim],candidate))
                score,value,candidate=min(choices,key=lambda v:v[0])
                if score<best:
                    best=score
                    params[dim]=value
                    layers[i][3]=candidate
                else:
                    params[dim]=start
    rows=[]
    for kind,(x,y,w,h,angle),val,_ in layers:
        unit=38.4 if kind==495 else 50
        rows.append([kind,(x-4.5)/scale,(y-4.5)/scale,w/unit/scale,h/unit/scale,angle,val])
    return rows


def perceived(shapes,mask):
    target=np.pad(mask.astype(np.float32),5)
    image=np.zeros_like(target)
    for kind,x,y,w,h,angle,val in shapes:
        unit=38.4 if kind==495 else 50
        alpha=coverage(kind,(x+4.5,y+4.5,w*unit,h*unit,angle),image.shape)
        image=image*(1-alpha)+alpha*val
    delta=cv2.GaussianBlur(image-target,(0,0),1.2)
    return cv2.norm(delta,cv2.NORM_L2SQR)/max(mask.sum(),1)


def prune(shapes,mask):
    shapes=list(shapes)
    initial=perceived(shapes,mask)
    while len(shapes)>1:
        candidates=[shapes[:i]+shapes[i+1:] for i in range(len(shapes))]
        trial=min(candidates,key=lambda rows:perceived(rows,mask))
        if perceived(trial,mask)>initial+.008:
            break
        shapes=trial
    return shapes
