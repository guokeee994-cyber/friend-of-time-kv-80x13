"""World is in centimetres. The foreshortened poster is projected on one sheet.
All camera coordinates and writing times use zero-based picture frames."""
from pathlib import Path
import numpy as np, json
from math import cos,sin,radians
from scipy.interpolate import PchipInterpolator as Spline
P=Path(__file__).resolve().parent
V=P.parents[1]
HOME=V.parent
WORK=V/'work/r3'
T=HOME/'v2/work/r3/tex'
W,H=3840,624
# film in/out, lens, targets at the ends of the move
# aim x, y, frame width on axis, elevation over paper, azimuth, focus bias
views=[
  ('朱红 · 表盘转角',28,61,42,(1411,82,461,11.4,-27.,0.),(1502,210,530,11.,-27.,0.)),
  ('金橙 · 提锋与接色',62,99,40,(1357,272,563,11.4,23.,0.),(1472,270,662,11.1,23.,0.)),
  ('群青 · 跟随表盘笔锋',100,144,39,(1430,99,692,10.8,19.,0.),(1092,52,805,10.3,19.,0.)),
  ('钴蓝 · 两笔相交',145,192,41,(790,149,830,10.8,30.,0.),(981,274,963,10.6,30.,0.)),
  ('淡紫 · 跟随左侧飞白',193,236,43,(590,239,997,10.7,-24.,0.),(645,99,1134,10.2,-24.,0.)),
  ('橙黄 · 右侧收笔',237,286,41,(1607,271,1183,10.3,-28.,0.),(1893,211,1360,10.,-28.,0.))]

# Each path is an ordered list of x,y,time measured along the original wet
# stroke. No stroke is started, reset, held or reoriented at a camera cut.
paths={
  1:[(1078,38,1),(1208,26,14),(1342,41,26),(1430,67,32),(1509,106,39),
     (1554,158,46),(1543,209,54),(1490,256,61),(1416,284,68),
     (1320,302,76),(1212,307,84),(1137,304,91)],
  2:[(1296,350,65),(1411,328,76),(1517,290,86),(1604,235,94),(1641,173,99),
     (1615,118,104),(1537,70,109),(1404,26,115),(1268,9,121),
     (1112,12,127),(984,32,133),(850,71,142),(778,105,150),(745,163,158),(757,216,165),(803,262,172)],
  3:[(1151,35,113),(1035,45,125),(940,71,134),(871,105,144),(841,145,151),
     (854,207,158),(895,264,166),(990,304,174),(1100,325,182),(1201,331,190),(1299,325,198)],
  4:[(795,75,128),(724,112,137),(682,160,145),(679,210,152),(725,260,161),
     (814,306,170),(923,334,179),(1045,352,188),(1110,352,195)],
  5:[(802,409,158),(679,378,167),(577,317,178),(534,257,188),(561,194,197),
     (619,145,206),(681,104,213),(747,72,220)],
  6:[(165,453,167),(238,374,179),(263,291,191),(317,206,202),(421,145,214),(565,97,225),(720,50,235)],
  7:[(443,173,183),(517,133,193),(606,101,203),(769,61,219)],
  8:[(177,116,194),(260,79,203),(395,18,214),(551,-20,224),(763,-53,236),
     (983,-82,248),(1220,-118,261)],
  9:[(1520,340,210),(1661,310,227),(1743,252,237),(1778,186,248),(1760,123,256),(1661,51,269)],
 10:[(1405,420,210),(1648,393,224),(1832,346,244),(1968,303,261),
     (2064,256,277),(2141,171,293),(2218,100,306)],
 11:[(1662,-54,239),(1858,7,260),(1979,48,285),(2072,102,304)],
 12:[(2078,-17,257),(2227,36,274),(2393,83,295),(2500,145,311)],
 13:[(-60,106,249),(20,53,265),(106,6,282),(208,-43,298),(384,-111,318)],
 15:[(1300,-27,114),(1130,-16,122),(995,-2,129),(876,19,137),(763,61,148)]
}
sizes={1:38,2:40,3:58,4:39,5:52,6:73,7:14,8:65,9:48,10:78,11:42,12:75,13:83,15:14}

def xyz(x,y):
    return np.array([(x-1200)*.01,(195-y)*.025,0.])

def path_at(i,f):
    p=np.array(paths[i])
    return Spline(p[:,2],p[:,:2])(f)

def dolly(i,f):
    # Smooth the ride, not the brush. The dolly carries on through small
    # pressure changes in the drawn line and looks past its end on the cut.
    dt=np.linspace(-7.,7.,29)
    weights=np.exp(-.5*(dt/3.1)**2)
    return xyz(*np.average(path_at(i,f+dt),axis=0,weights=weights))

def camera(j,f):
    name,a,b,lens,k0,k1=views[j]
    u=(f-a)/(b-a)
    # Constant through-velocity at the cut, with a shallow acceleration.
    k=u-.035*np.sin(u*2*np.pi)
    x,y,w,angle,az,offset=np.array(k0)+(np.array(k1)-k0)*k
    az,el=map(radians,(az,angle))
    R=np.array([cos(az),-sin(az),0.])
    across=np.array([-sin(az),-cos(az),0.])
    Z=np.array([0.,0.,1.])
    U=-across*sin(el)+Z*cos(el)
    F=-across*cos(el)-Z*sin(el)
    # A fixed inclination for each setup. Nothing rotates during a shot.
    slant=radians([.8,-1.6,3.8,-1.8,-3.2,-2.6][j])
    R,U=cos(slant)*R+sin(slant)*U,cos(slant)*U-sin(slant)*R
    dist=.01*w*lens/36
    pos=xyz(x,y)-F*dist
    if j in (2,4):
        # Solve the pinhole projection in reverse. Hold moving pigment at
        # a compositional point while increasing the lens-to-subject distance.
        if j==2:
            anchor=dolly(2,f-.4)
            sx=.438+.135*max(0.,1.-u/.295)**2-.071*max(0.,(u-.78)/.22)**2
            sy=.505+.21*max(0.,1.-u/.26)**2
        else:
            anchor=dolly(6,f-.85)
            sx=.337+.031*k+.022*max(0.,(u-.81)/.19)**2
            sy=.53+.05*np.cos(np.pi*u)
        pos=anchor-dist*F-.01*w*((sx-.5)*R-(sy-.5)*.1625*U)
    # Focus pull is in object space. Follow the brush centre but leave
    # sufficient focus depth for the paint that has already been applied.
    programs=[[(28,1),(61,1)],[(62,1),(78,1),(85,2),(99,2)],[(100,2),(144,2)],
              [(145,2),(155,2),(165,3),(192,3)],[(193,6),(236,6)],
              [(237,9),(245,9),(258,10),(286,10)]]
    foc={}
    for k,i in programs[j]:
        d=(dolly(i,np.clip(f,paths[i][0][2],paths[i][-1][2]))-pos)@F
        foc[k]=d
    z=np.interp(f,list(foc),list(foc.values()))
    return dict(f=f,pos=pos.tolist(),up=U.tolist(),forward=F.tolist(),right=R.tolist(),
                focus=float(.24*dist+.76*z),lens=lens)

def savecams():
    shots=[]
    for j,(name,a,b,*_) in enumerate(views):
        shots.append(dict(name=name,start=a,end=b,frames=[camera(j,f) for f in range(a,b+1)]))
    (P/'cams.json').write_text(json.dumps(shots,ensure_ascii=False,indent=1),'utf-8')

def project(c,x,y):
    r=xyz(x,y)-c['pos']
    w=r@c['forward']*36/c['lens']
    return np.array([.5+(r@c['right'])/w,.5-(r@c['up'])/w*80/13])

if __name__=='__main__':
    savecams()
    for j,(name,a,b,*_) in enumerate(views):
        print(name)
        for f in range(a,b+1,4):
            c=camera(j,f)
            line=''
            for i,data in paths.items():
                if data[0][-1]<=f<=data[-1][-1]:
                    at=np.array(data)
                    x,y=Spline(at[:,2],at[:,:2])(f)
                    uv=project(c,x,y)
                    if np.all((uv>-.12)&(uv<1.12)): line+=' %2d:%2d/%2d'%(i,*(uv*100))
            print(str(f).rjust(3),line)
