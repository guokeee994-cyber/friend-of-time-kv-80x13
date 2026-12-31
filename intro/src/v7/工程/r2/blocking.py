"""V7 • the three inserts. Negative u is the existing colour behind the moving head.
Positions use the 80:13 reference gates. Invert the reference pinhole once, then move
the camera over the brush plane. Each cross section runs from vermilion to gold.
"""
from pathlib import Path
import json,math
import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator
HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]
HOME=BASE.parent
W,H,FPS=3840,624,25
SW=2014.
SH=SW*13/80
# 02_1 rows [408,735), 03_1 [412,739), 04_1 [407,734).
# Paired inner/outer fibres on the reference camera. Offscreen knots
# keep the wet front moving through the cut. Width changes with pressure.
CURVES=[
[(-.91,695,-182,785,-204),(-.75,1100,-150,1242,-181),(-.6,1397,-107,1610,-132),
 (-.48,1437,-81,1815,-80),(-.36,1403,-52,1946,-22),(-.25,1331,-27,2017,36),
 (-.14,1204,0,2045,108),(.0,1000,31,2008,189),(.14,770,57,1890,298),
 (.3,479,84,1644,437),(.46,167,107,1313,584),(.62,-162,126,904,735),
 (.78,-496,142,412,896),(.94,-833,156,-112,1049),(1.15,-1298,173,-792,1221)],
[(-1.34,1731,7,1731,5),(-1.14,1496,15,1408,2),(-.98,1234,25,1055,4),
 (-.80,1015,39,561,14),(-.63,872,58,53,33),(-.52,818,76,-263,49),
 (-.45,805,90,-398,67),(-.35,826,111,-478,123),(-.23,931,146,-439,217),
 (-.11,1100,185,-281,329),(.04,1389,239,18,452),(.20,1725,294,409,565),
 (.36,2054,345,833,683),(.52,2385,393,1262,793),(.70,2772,445,1757,919),
 (.89,3180,494,2285,1049),(1.17,3773,558,3070,1240)],
[(-1.22,-515,18,-496,0),(-.93,15,15,25,-5),(-.72,536,12,558,-7),
 (-.53,851,15,1010,-3),(-.40,1000,17,1368,6),(-.29,1069,22,1670,23),
 (-.19,1038,34,1880,51),(-.10,938,51,2004,85),(.0,807,69,2032,125),
 (.16,600,96,1866,195),(.33,407,125,1519,254),(.50,236,167,1010,304),
 (.67,62,224,355,327),(.85,-154,286,-341,369),(1.06,-394,342,-973,480)]
]
# Third shot rises from the broad foreground. Leave deposited colour on
# the sheet as the brush lifts along the upper hairline.
CURVES[1]=[(-s,*xy) for s,*xy in reversed(CURVES[1])]
MODELS=[(2.55,47.,14.,-1.4),(2.10,45.,14.6,2.25),(1.74,55.,12.9,-1.25)]
NAMES=['02 · 掠过朱红笔脊','03 · 自下向上提锋','04 · 金橙飞白']
def unit(v):return v/np.linalg.norm(v)
def axes(i):
    w,l,el,roll=MODELS[i]
    a,b=np.radians([el,roll])
    f=np.array([0.,math.cos(a),-math.sin(a)])
    x=np.array([1.,0.,0.])
    y=np.cross(-f,x)
    return np.cos(b)*x+np.sin(b)*y,np.cos(b)*y-np.sin(b)*x,f
def unproject(i,xy):
    w,l,*_=MODELS[i]
    r,u,f=axes(i)
    eye=-f*w*l/36
    v=(np.asarray(xy)-[SW/2,SH/2])/SW
    d=f+(v[...,0,None]*r-v[...,1,None]*u)*36/l
    return eye-d*(eye[2]/d[...,2,None])
def mesh(i):
    points=np.array(CURVES[i])
    a=points[:,0]
    t=np.linspace(a[0],a[-1],561)
    inner,outer=np.split(CubicSpline(a,points[:,1:],bc_type='natural')(t),2,axis=-1)
    return np.column_stack([unproject(i,inner),unproject(i,outer),t])
def layout(i,k,frame):
    w,l,el,roll=MODELS[i]
    r,u,f=axes(i)
    # The carriage is moving at both cuts. Dolly progressively closer while
    # tracking the turn on x and shifting the focus with the leading edge.
    travel=k-[.835,.95,.84][i]
    d=w*l/36
    dx=[-.146*travel,-.045*travel,-.155*travel][i]
    dy=[-.041*travel,.100*travel,.038*travel][i]
    eye=-f*d*(1.-[.098,.065,.132][i]*travel)+np.array([dx,dy,0.])*w
    head=[-.025+.828*k,-.204+1.025*k+.602*k*k,-.014+.722*k][i]
    # Focus on the separated filaments, then follow the colour across the gate.
    target=np.array([[980.,119.+73*k],[897.,235.-186*k],[1020.,96.+111*k]][i])
    focus=(unproject(i,target)-eye)@f
    return dict(f=frame,pos=eye.tolist(),up=u.tolist(),forward=f.tolist(),right=r.tolist(),
                focus=float(focus),lens=l,head=head,progress=k)
def make(lengths):
    shots=[]; offset=0
    for i,n in enumerate(lengths):
        shots.append(dict(name=NAMES[i],start=offset,end=offset+n-1,rows=mesh(i).tolist(),
                   frames=[layout(i,j/(n-1),j+offset) for j in range(n)]))
        offset+=n
    return shots
def store(lengths,file='insert.json'):
    (HERE/file).write_text(json.dumps(make(lengths),ensure_ascii=False,indent=1),'utf8')
if __name__=='__main__':
    for i in range(3):
        m=mesh(i);a,b=m[:,:2],m[:,3:5]
        for edge in [a,b]:
            tangent=np.gradient(edge,axis=0)
            cross= np.linalg.det(np.stack([tangent,b-a],1))
            print(i,'cross',np.round([cross.min(),cross.max()],5),'bad u',np.round(m[cross<0,6][::5],3))
        print(i,np.min(m,axis=0),np.max(m,axis=0))
