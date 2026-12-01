import cmath
import math


#//////////////////////////////////////////////////////////////////////#


def axes(row):
    turn = cmath.rect(1,math.radians(row[5]))
    u = turn*row[3]*30*(-1 if row[6] else 1)
    v = turn*1j*row[4]*30*(-1 if row[7] else 1)
    return u,v


def bounds(row):
    radius = math.hypot(row[3],row[4])*25
    return row[1]-radius,row[2]-radius,row[1]+radius,row[2]+radius


def cell(point):
    return math.floor(point.real),math.floor(point.imag)


def paints(left,right):
    if left==right:
        return 0,left,None
    low = 0 if left[3]<=right[3] else 1
    base,face = (left,right) if low==0 else (right,left)
    if face[3]==255:
        return low,base,face
    opacity = (face[3]-base[3])/(255-base[3])
    if opacity:
        rgb = [(b*face[3]-a*base[3]*(1-opacity))/(255*opacity) for a,b in zip(base[:3],face[:3])]
        color = tuple(min(255,max(0,round(v))) for v in rgb)
        return low,base,(*color,max(1,round(opacity*255)))
    mean = tuple(round((a+b)/2) for a,b in zip(left,right))
    return 0,mean,None


def facets(rows):
    i = 0
    while i<len(rows):
        a = rows[i]
        b = rows[i+1] if i+1<len(rows) else None
        if (b is None or a[0]!=693 or b[0]!=693 or a[12:14]!=b[12:14]
                or a[6]==b[6] or a[7]==b[7] or any(abs(a[k]-b[k])>.00005 for k in (3,4,5))):
            yield a
            i += 1
            continue
        u,v = axes(a)
        if min(abs(u),abs(v))<.001:
            yield a
            i += 1
            continue
        axis = u/abs(u)
        first = complex(a[1],a[2])
        second = complex(b[1],b[2])
        offset = (first-second)/axis
        if abs(offset.real)>.041*abs(u)+.003 or abs(offset.imag)>.041*abs(v)+.003:
            yield a
            i += 1
            continue
        extent = (first-second+u+v)/axis
        center = (first+second)/2
        under,base,ink = paints(tuple(a[8:12]),tuple(b[8:12]))
        yield [495,center.real,center.imag,abs(extent.real)/38.4,abs(extent.imag)/38.4,a[5],0,0,*base,*a[12:]]
        if ink:
            top = a if under else b
            yield [*top[:8],*ink,*b[12:]]
        i += 2


def join(rows):
    nearby = {}
    result = list(facets(rows))
    rows = result.copy()
    for i,row in enumerate(rows):
        if row[0]!=693:
            continue
        center = complex(row[1],row[2])
        u,v = axes(row)
        if min(abs(u),abs(v))<.01:
            continue
        x,y = cell(center)
        paint = tuple(row[8:13])
        tol = max(.003,min(.65,.024*min(abs(u),abs(v))))
        for dx,dy in ((0,0),(-1,0),(1,0),(0,1),(0,-1),(-1,-1),(-1,1),(1,-1),(1,1)):
            found = False
            for j in reversed(nearby.get((x+dx,y+dy,paint),())):
                other = result[j]
                if other is None or other[0]!=693:
                    continue
                c = complex(other[1],other[2])
                if abs(center-c)>tol:
                    continue
                a,b = axes(other)
                if min(max(abs(a+u),abs(b+v)),max(abs(a+v),abs(b+u)))>tol:
                    continue
                if i>j+1:
                    l,t,r,d = bounds(row)
                    blocked = False
                    for mid in result[j+1:i]:
                        if mid is None or tuple(mid[8:13])==paint:
                            continue
                        ml,mt,mr,md = bounds(mid)
                        if ml<r and mr>l and mt<d and md>t:
                            blocked=True
                            break
                    if blocked:
                        continue
                diagonal = center-c+(u+v-a-b)/2
                axis = u/abs(u)
                extent = diagonal/axis
                rectcenter = (center+c)/2+(u+v+a+b)/4
                result[j] = [495,rectcenter.real,rectcenter.imag,abs(extent.real)/38.4,abs(extent.imag)/38.4,
                             row[5],0,0,*other[8:]]
                result[i] = None
                found = True
                break
            if found:
                break
        else:
            nearby.setdefault((x,y,paint),[]).append(i)
    return [row for row in result if row is not None]
