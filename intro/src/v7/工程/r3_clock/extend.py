"""Tracked metal extensions at the left and right of the original watch."""
from pathlib import Path
from functools import lru_cache
import cv2 as cv
import numpy as np
from scipy.ndimage import gaussian_filter1d

TMP=Path(__file__).resolve().parents[2]/'work/r3_clock'

def frame(f):
    raise RuntimeError('Initialize the clock source through intro/run.py')

P=np.load(TMP/'track/plane.npy')
MARKS=np.load(TMP/'track/edge_ticks.npy')
yy,xx=np.mgrid[:624,:481].astype('f')
def ss(a,b,x):
    t=np.clip((x-a)/(b-a),0,1)
    return t*t*(3-2*t)
def lerp(a,b,fac):return a+(b-a)*fac[...,None]
def curve(f,values):return float(np.interp(f,np.linspace(0,80,len(values)),values))
def lum(a):return a[...,1]
def surf(a,x,y,method=cv.INTER_LINEAR):
    return cv.remap(a,x.astype('f'),y.astype('f'),method,borderMode=cv.BORDER_REPLICATE)
def project(m,x,y):
    z=m[2,0]*x+m[2,1]*y+m[2,2]
    return ((m[0,0]*x+m[0,1]*y+m[0,2])/z).astype('f'),((m[1,0]*x+m[1,1]*y+m[1,2])/z).astype('f')

# Distances in the plane of the metal watch (unscaled original plate).
# Fit the two separate elliptical lips of the bevel. Use the frame's own
# reflected light field along the normal. The slopes flatten toward the top.
def steel(f,a,L):
    t=f/80
    d=xx
    if L:
        top=curve(f,[-24,-17,-10,-1,10.5,22.5,36,54,71])
        inner=curve(f,[315,320,326,332,339,347,356,368,381])
        s0=.230+.036*t**1.4
        s1=.281+.033*t**1.7
        k=.000139+.000008*t
    else:
        top=curve(f,[127,137,147,158,172,188,204,225,245])
        inner=curve(f,[450,458,467,478,489,500,511,524,538])
        s0=.335+.079*t**1.4
        s1=.392+.05*t**1.3
        k=.000168+.000009*t
    # Inverse radial projection for a cylindrical steel rim.
    h=inner-top
    y=top+(yy-top-d*(s0+d*k))/(1.+(s1-s0)*d/h)
    a0=a[:,:125].astype('f')
    b=np.arange(-40,625,dtype='f')[:,None]
    inward=np.arange(90,dtype='f')[None,:]
    sy=b-inward*(s0+(s1-s0)*(b-top)/h-k*inward)
    # Register narrow reflection lines on a common polar coordinate.
    patch=surf(a0,np.broadcast_to(inward,sy.shape),sy)
    b0=patch[:,:4].mean(1)
    b1=patch[:,:18].mean(1)
    b2=patch[:,10:70].mean(1)
    base=b0*.42+b1*.58
    # A blue lip initially cropped by the upper border comes into frame.
    if L:
        r=b[:,0]-top
        if top<7:
            z=ss(-5,8,r)*(1-ss(17,33,r))
            fill=z[:,None]*np.array([28,15,4],dtype='f')
            base=lerp(fill,base,ss(-2,5,b[:,0]))
        base=base*ss(-5,2,r)[:,None]
        m=ss(top+35,top+90,b[:,0])*(1-ss(inner-52,inner-25,b[:,0]))
        base=lerp(base,b2,m*.45)
        # Remove metal minute marks from the sampled background profile.
        s=b[:,0]-inner
        ring=np.array([73,55,14],dtype='f')
        clip=ss(-22,6,s)
        shade=np.array([14,6,1],dtype='f')+(ring-np.array([14,6,1],dtype='f'))*ss(-20,19,s)[:,None]
        base=lerp(base,shade,clip)
    else:
        base=base*ss(top-4,top+4,b[:,0])[:,None]
        base=lerp(base,b2,.32*ss(top+115,top+150,b[:,0])*(1-ss(inner-50,inner-25,b[:,0])))
    prof=surf(base[:,None],d*0,y+40,cv.INTER_CUBIC)
    delta=y-top
    if L:
        # Grazing cool highlight on the polished outer ridge, fading away
        # on the darker return. Its specular centre travels with the lens.
        lip=(1-ss(14,36,delta))
        main=ss(19,46,delta)*(1-ss(87,190,delta))
        glint=curve(f,[320,300,275,245,210,173,132,85,52])
        sh=curve(f,[76,76,75,75,74,75,76,75,72])
        newray=np.exp(-.5*((d-glint)/sh)**2)
        initial=np.exp(-.5*(glint/sh)**2)
        gl=1+lip*(newray-initial)*curve(f,[2.1,2.5,3,3,3.4,3.4,3.2,1.0,.56])
        gl*=1.-.41*(d/480)**1.25
        gl+=main*.07*np.sin(d/125)
        gl+=ss(120,170,delta)*(1-ss(196,254,delta))*.35*ss(30,240,d)
    else:
        lip=(1-ss(35,64,delta))
        mid=ss(31,56,delta)*(1-ss(92,158,delta))
        r=d/480
        gl=1.-.15*r + lip*(.14*np.sin(4.5*r+.9*t)*ss(0,80,d)-.23*r**1.2)
        gl+=mid*(.49*np.sin(4*r+1.1*t)*ss(0,140,d)-.25*r**1.3)
        gl+=ss(116,170,delta)*(1-ss(196,270,delta))*.26*ss(20,300,d)
    steel=prof*gl[...,None]
    s=y-inner
    if L:
        b=np.array([74,55,14],dtype='f')+np.clip(s*.042,0,10)[...,None]*np.array([1.35,1,.36],dtype='f')
        b+=np.float32(t**3)*np.array([6,5,1],dtype='f')
        b*= (1-.22*(d/480.)**1.25)[...,None]
        return lerp(steel,b,ss(0,26,s)),ss(4,27,s)
    else:
        b=np.array([60,44.5,16],dtype='f')-np.clip((s-65)*.115,0,18)[...,None]*np.array([1.45,1,.46],dtype='f')
        b*= (1-.31*(d/480.)**1.2)[...,None]
        return lerp(steel,b,ss(15,42,s)),ss(11,36,s)

# Face grain is bound to the tracked dial, not the screen.
rng=np.random.default_rng(1183)
grain=rng.normal(size=(500,1000)).astype('f')
grain=cv.GaussianBlur(grain,(7,7),1.08)*4.25
def texture(f,a,L,mask):
    x=-xx if L else 2879+xx
    u,v=project(np.linalg.inv(P[f]),x,yy)
    u+=550 if L else -2640
    g=surf(grain,u,v-210)
    g+=.81*np.sin(1.14*u+.46*v)*np.cos(.88*v-.22*u)
    return a+(g*mask*np.float32(1.35))[...,None]

# Project frame 80's exposed numeral 1 and a sharp, complete zero
# from the mid-shot. Fill the tiny hidden foot of the 1 along its bevel.
@lru_cache(None)
def digits():
    a=frame(80).astype('f')
    y,x=np.mgrid[390:654,-100:160].astype('f')
    base=surf(a,x,y)
    axis=49.3-.52*(y-442.)
    u=x-axis
    y2=np.minimum(506,y)
    face=surf(a,u+49.3-.52*(y2-442.),y2)
    face=lerp(face,cv.GaussianBlur(face,(39,39),6),ss(506,601,y))
    foot=ss(562,624,y)
    face=lerp(face,np.array([26,13,4],dtype='f'),foot)
    # Soften the falloff of the raised figure along the lower edge.
    a1=lerp(base,face,(1-ss(0,25,x))*ss(462,495,y))
    a1=lerp(a1,np.array([16,6,2],dtype='f'),ss(620,640,y))
    mask=ss(-35,-6,u)*(1-ss(71,94,u))*ss(410,430,y)
    return np.dstack([a1,mask]),frame(48).astype('f')
def numeral(f,side):
    one,zero=digits()
    # Bottom-left only. The numeral positions follow the same moving plane.
    reg=np.s_[386:,:260]
    x=-xx[reg]
    y=yy[reg]
    mat=np.linalg.inv(P[f])
    u,v=project(P[48]@mat,x,y)
    z=surf(zero,u,v,cv.INTER_CUBIC)
    opacity=ss(1,21,u)*ss(427,476,v)*(1-ss(610,665,v))
    # Sharpness rack is subtle on the engraved foreground metal.
    z=np.clip(z+(z-cv.GaussianBlur(z,(25,25),5.8))*.72*(1-ss(0,48,np.float32(f))),0,255)
    q=lerp(side[reg],z,opacity)
    u,v=project(P[80]@mat,x,y)
    o=surf(one,u+100,v-390,cv.INTER_CUBIC)
    a=o[:,:,:3]
    a=np.clip(a+(a-cv.GaussianBlur(a,(29,29),6))*.51*(1-f/80),0,255)
    side[reg]=lerp(q,a,np.clip(o[:,:,3],0,1))
    return side

def ticks(f,a,L):
    if L:
        q=cv.perspectiveTransform(np.float64([[[96.5,346.0]]]),P[f])[0,0]
        q[0]-=curve(f,[2.,.6,.1,0.,0.])
        pts=list(MARKS[f,:5])+[q]
        ids=[-13,-12,-11,-10,-9,-8]
    else:
        pts=MARKS[f,5:7]
        ids=[11,12]
    for (x,y),i in zip(pts,ids):
        x=-x if L else x-2879
        if x < -65 or x>548 or y>670:continue
        if i>=11:
            # Register the end of the tick visible in frames 63-80.
            y+=curve(f,[1.,1.2,1.4,1.5,1.6,1.9,2.,4.0,5.2])
            x+=curve(f,[1.0,1.3,1.7,2.4,3.1])
        if i==-9:y+=.25-.45*ss(68,75,np.float32(f))
        if i==-10:
            # Hour index, sides tangent and radial to the minute ring.
            p=np.float32([[47,1],[-4,-17],[-47,-1],[4,17]])
            p[:,1]*=-1
            p[:,0]*=-1
            p[:,0]-=.33*p[:,1]
            blur=curve(f,[4.1,3.1,3.2,4.1,5.2])
            color=[249,229,203]
        else:
            if L:
                width=curve(-i*16-128,[45,49,54,57,60,62])
                height=curve(-i*16-128,[16,16,15,13,12,10])
                blur={-8:[6.6,5.35,4.4,3.1,2.6],-9:[4.1,3.2,2.0,1.8,2.5],
                      -11:[4.6,4.8,5.7,6.7,7.55],-12:[6.2,7.1,8,8.8,9.8],
                      -13:[8,9.5,10.1,11,11.8]}[i]
                color=[255,246,214] if i!=-8 else [251,231,198]
            else:
                width=52 if i==11 else 55
                height=10.8 if i==11 else 10
                blur=[6.15,5.65,4.2,2.5,2.45] if i==11 else [5.5,4.65,3.55,3.5,4.4]
                color=[253,230,208] if f<=60 else np.float32([253,230,208])-(f-60)*np.float32([1.6,1.85,2.05])
            blur=curve(f,blur)
            u=np.array([width*.45,-height*.5],dtype='f')
            v=np.array([4.35,2.35 if L else 2.2],dtype='f')
            if i==-9:
                u=np.float32([24.,-9.3])
                v=np.float32([1.75,3.06])
            p=np.array([u+v,u-v,-u-v,-u+v])
        # Supersample individual bevels; focus gradually shifts across the dial.
        patch=np.zeros((104*4,168*4),dtype='f')
        cv.fillConvexPoly(patch,np.rint(4*(p+[84.37+x-int(x),52.37+y-int(y)])).astype('int32'),1.)
        patch=cv.resize(patch,(168,104),interpolation=cv.INTER_AREA)
        mask=cv.GaussianBlur(patch,(0,0),blur*.92,sigmaY=blur*.78)
        if i!=-10:mask=np.minimum(1,mask*(1.09+.13*min(1,blur/5.)))
        x0=int(x)-84;y0=int(y)-52
        j=max(x0,0); k=max(y0,0)
        jj=min(x0+168,481);kk=min(y0+104,624)
        a[k:kk,j:jj]=lerp(a[k:kk,j:jj],np.float32(color),mask[k-y0:kk-y0,j-x0:jj-x0])
    return a

def wing(f,img,L):
    a=img if L else img[:,::-1]
    b,mask=steel(f,a,L)
    b=texture(f,b,L,mask)
    if L:b=numeral(f,b)
    b=ticks(f,b,L)
    # Equalize illumination at the original gate along the normal to each
    # reflection. Do not blend or crop the supplied image.
    diff=a[:,0,:].astype('f')-b[:,0,:]
    g=gaussian_filter1d(diff,1.2,axis=0)
    j=gaussian_filter1d(diff,6.0,axis=0)
    s=.262+.03*f/80 if L else .36+.06*f/80
    sy=np.arange(624,dtype='f')[:,None]
    if L:
        slope=s-(s+.36)*ss(296,329,sy)*(1-ss(400,429,sy))
    else:slope=s-(s+.216)*ss(537,588,sy)
    for arr,dist in [(j,32),(g-j,16),(diff-g,4)]:
        y=yy[:,:dist]-slope*xx[:,:dist]
        if L:
            # As the final tips of the engraved ticks leave the gate,
            # the colour correction must not leave an afterimage.
            falloff=1-ss(0,dist,xx[:,:dist])
            fast=1-ss(0,min(dist,4.5),xx[:,:dist])
            k1=ss(24,30,np.float32(f))*ss(315,325,sy)*(1-ss(350,360,sy))
            k2=ss(66,72,np.float32(f))*ss(360,371,sy)*(1-ss(405,415,sy))
            falloff=falloff+(fast-falloff)*np.maximum(k1,k2)
        else:
            falloff=1-ss(0,dist,xx[:,:dist])
        b[:,:dist]+=surf(arr[:,None],y*0,y)*falloff[...,None]
    b=np.clip(b[:,1:]+.5,0,255).astype('uint8')
    return b[:,::-1] if L else b
