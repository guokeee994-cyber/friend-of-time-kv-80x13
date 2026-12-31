"""F0–84. Plate registration, orange brush, printed numerals and blooming paper."""
from pathlib import Path
import numpy as np
import cv2 as cv
from scipy.interpolate import PchipInterpolator

cv.setNumThreads(6)
D=Path(__file__).resolve().parent
ROOT=D.parent
PAPER=ROOT.parent/'v2/work/r3/tex/linen.png'
KV=ROOT.parent/'v1/work/tex/rim.png'
FPS=25
NOON=57                           # zero-based PTS 2.28, first frame of contact
W=3840
H=W*13//80
S=W/3200
PAD=W//8
SW=W-2*PAD
F=np.float32


def clip(x): return np.clip(x,0.,1.)
def ss(a,b,t):
    x=clip((t-a)/(b-a))
    return x*x*(3.-2.*x)
def curve(x,px,py):
    return F(PchipInterpolator(px,py,extrapolate=False)(np.clip(x,px[0],px[-1])))
def read(path):
    return cv.imdecode(np.fromfile(path,np.uint8),cv.IMREAD_COLOR)
def blend(a,b,r):
    return a+(b-a)*r[...,None]
def mix(a,b,r):
    return a+(b-a)*r
def noise(rng,rows,cols,h=H,w=W):
    return cv.resize(rng.standard_normal((rows,cols),dtype='f'),(w,h),interpolation=cv.INTER_CUBIC)

# Interpolated from the inner edge of the steel bezel across the last tick.
# Stop the motion progressively once the pigment bed covers the watch.
def rim(x,e):
    q=(x-1360.)/1000.
    return 157.+132.*q*q+4.5*q**4+1.6*q-32.*ss(.04,1.46,q)+e*(15.-6.*q+10.*q*q)

class Lens:
    """Fit to LK feature paths on the dial between 65 and 80.
    Time is in 25fps camera steps. Integrate the same velocity beyond frame 80
    and brake it into the paper, without any extra hand animation.
    """
    def __init__(self):
        from scipy.linalg import expm
        self.expm=expm
        self.g=np.array([[-1.70925,-4.02328,1.10528],[.36614,-1.28811,.62826],
                         [-.26531,.14262,0.]])/1000
        self.N=np.array([[1000.*W/3840,0.,W/2],[0.,1000.*W/3840,H/2],[0.,0.,1.]])
        self.I=np.linalg.inv(self.N)
        # Observed camera positions. Normalise occasional held/doubled
        # animation frames in the plate, notably 58/59, 63/64 and 77/78.
        self.phase=np.array([0.,2.,2.9,3.94,4.03,6.03,6.95,7.94,8.87,9.99,
                    11.03,11.85,12.74,14.10,15.07,16.02,17.08,18.96,19.19,20.02,21.0])
        self.sy,self.sx=np.mgrid[:H,:SW].astype('f')
        self.ex=ss(0.,SW*.095,np.minimum(self.sx,SW-1-self.sx))
        self.ey=ss(0.,H*.18,np.minimum(self.sy,H-1-self.sy))
        self.last=-1
    def pose(self,t):
        return self.N@self.expm(t*self.g)@self.I
    def glide(self,k,fast):
        start,extent=(7.,10.) if fast else (17.,18.)
        if k<start: return float(k)
        u=min(1.,(k-start)/extent)
        return start+extent*(u-u**3+.5*u**4)
class Brush:
    def __init__(self):
        # The stroke is laid down in local coordinates. Each hair runs along the
        # rim, including at the start and at the finishing flick.
        rng=np.random.default_rng(51071)
        self.hh=h=round(200*S)
        self.xx=np.arange(W,dtype='f')[None,:]
        self.x=x=(self.xx+.5)/S
        d=(np.arange(h,dtype='f')[:,None]+.5)/S-100
        u=(x-425)/2990.
        def n(cols,rows):
            return noise(rng,rows,cols,h,W)
        def fibres(cols,rows,offset):
            g=rng.standard_normal((rows,cols),dtype='f')
            return cv.remap(g,np.broadcast_to(u*(cols-1),offset.shape),(offset*.29+.52)*(rows-1),
                cv.INTER_CUBIC,borderMode=cv.BORDER_REFLECT_101)
        def bezier(values):
            return curve(u,*zip(*values))
        half=bezier([(0,4),(.035,14),(.10,24),(.205,25),(.306,20),(.38,18),(.49,22),(.58,32),(.68,33),(.76,30),(.85,40),(.95,34),(1,27)])
        base=bezier([(0,3),(.048,-3),(.18,-5),(.305,1),(.43,-3),(.56,1),(.69,5),(.8,-1),(1,-2)])
        z0=(d-base+1.45*n(10,1)+.32*n(46,1))/half
        z=z0+.037*fibres(9,4,z0)+.012*fibres(21,6,z0)+.038*n(6,2)
        thick=fibres(6,20,z)
        bundle=fibres(7,57,z)
        fine=fibres(10,164,z)
        strand=.38*thick+.54*bundle+.61*fine+.27*fibres(33,130,z)
        tooth=.29*n(176,17)+.48*n(802,59)+.53*n(2137,185)+.30*n(3820,222)
        blot=n(26,6)*.42+n(94,14)*.29+n(10,14)*.21
        dry=clip(.20+.83*ss(.72,1.0,u)+.67*ss(.21,.0,u)+.43*ss(.50,1.17,np.abs(z)))
        pressure=1.-np.abs(z)+(.087+.118*dry)*strand+(.08+.09*dry)*tooth+.058*blot
        # A split of bristles from a single brush, with small exposed paper
        # channels that survive the final scale to LED playback resolution.
        shape=ss(-.09,.15,pressure)
        shape*=ss(-.006,.042,u-.028*(z+.29)**2+.009*strand+.002*tooth)
        shape*=ss(1.014,.921,u+.046*(z-.27)**2+.026*strand+.004*tooth-.026*z)
        holes=ss(.78,1.66,-.58*strand-.19*blot+.40*tooth+dry*1.02-.50)
        shape*=clip(.993-.83*holes+.051*strand+.022*blot+.043*tooth-.083*dry**2)
        # Extract pigment directly from the orange, gold and vermilion sweep
        # immediately above XII in the supplied 15360px key art.
        kv=read(KV)
        tx=1120+1085*clip(u)
        mids=[(1120,111,12),(1220,96,18),(1340,89,19),(1460,90,21),
              (1580,93,24),(1700,94,31),(1820,105,35),(1940,130,36),
              (2060,159,42),(2180,194,50),(2220,207,51)]
        xx,yy,rr=zip(*mids)
        my=curve(tx,xx,yy)+curve(tx,xx,rr)*z
        sample=cv.remap(kv,np.broadcast_to(4720+2*tx-6958,z.shape),my*2,cv.INTER_LINEAR).astype('f')
        del kv
        sample[:,:,0]=np.minimum(sample[:,:,0],94)
        # Match the KV ribbon's red lower edge and the warm, loaded top hairs.
        tint=clip(.58-.51*z-.29*ss(.28,.82,u)+.10*thick+.086*strand+.041*blot)
        warm=blend(F([5,37,249]),F([7,180,255]),tint)
        warm=blend(warm,F([87,225,255]),ss(.71,1.1,tint+.12*bundle))
        k=ss(122,203,sample[:,:,2]-sample[:,:,0])
        color=blend(warm,sample,.56*k)
        color=blend(color,F([4,30,232]),.71*ss(.4,.82,z+.04*bundle))
        color=blend(color,F([42,197,255]),.55*ss(-.19,-.81,z+.20*thick))
        color+=(5.9*tooth+4.6*blot+5.8*strand)[...,None]
        color[:,:,1]+=9.6*strand+3.9*blot
        # Individual extended hairs above/below the pressure body.
        self.alpha=shape
        self.rgb=color
        for j in range(38):
            s=rng.choice([-1,1])
            t0=rng.uniform(-.002,.82)
            t1=min(.999,t0+rng.uniform(.10,.43))
            rise=rng.uniform(.5,6.5)
            f=clip((u-t0)/(t1-t0))
            wid=rng.uniform(.38,1.37)
            axis=(s*(half*rng.uniform(.87,1.20)+rise*(.4+.6*np.sin(f*3.14159)))+base
                 +rng.uniform(.4,2.4)*np.sin(11*f+rng.uniform(0,6)))
            a=ss(wid+.76,wid*.11,np.abs(d-axis+.28*tooth))*ss(0,.19,f)*ss(1,.62,f)
            a*=clip(.72+.17*tooth+.18*blot)*rng.uniform(.31,.95)
            c=F([20,158,255]) if s<0 else F([8,64,241])
            self.rgb=blend(self.rgb,c,a)
            self.alpha=np.maximum(self.alpha,a)
        # Paint propagation is in brush space. A rounded mass of loaded hairs
        # leads the trailing streaks, with a separate time for every fibre.
        self.front=u+.016*z**2+.013*z+.009*thick+.009*bundle+.003*fine+.00084*tooth
        self.rgb=np.clip(self.rgb,0,255)
        self.rr=np.arange(h,dtype='f')[:,None]
        self.cc=np.arange(W,dtype='f')[None,:]
        self.axis=(rim(self.x,0)-19.)*S
        self.Live=slice(round(.120*W),W)
    def paint(self,pic,p,exposure,M):
        a=self.alpha
        if p<1.08:
            a=a*ss(-exposure,exposure,p-self.front)
        # Project the dyed hairs as a single continuous curved strip.
        xx=self.cc
        yy=self.axis
        z=M[2,0]*xx+M[2,1]*yy+M[2,2]
        xe=(M[0,0]*xx+M[0,1]*yy+M[0,2])/z
        ye=(M[1,0]*xx+M[1,1]*yy+M[1,2])/z
        anchor=F(np.interp(xx,xe.ravel(),ye.ravel()))
        yi=np.rint(anchor).astype('int32')-self.hh//2
        y=F(yi+self.rr)
        B=F(np.linalg.inv(M))
        iz=1./(B[2,0]*xx+B[2,1]*y+B[2,2])
        px=(B[0,0]*xx+B[0,1]*y+B[0,2])*iz
        py=(B[1,0]*xx+B[1,1]*y+B[1,2])*iz
        ink=np.dstack((self.rgb*a[...,None],a))
        ys=py-(rim((px+.5)/S,0)-19.)*S+self.hh*.5
        rgba=cv.remap(ink,px,ys,cv.INTER_LINEAR)[:,self.Live]
        ids=np.int32(y[:,self.Live])
        col=np.broadcast_to(np.int32(xx[:,self.Live]),ids.shape)
        valid=(ids>=0)&(ids<H)&(rgba[:,:,3]>.0001)
        ids=ids[valid]
        col=col[valid]
        rgba=rgba[valid]
        pic[ids,col]=pic[ids,col]*(1.-rgba[:,3:])+rgba[:,:3]

class Numerals:
    """Transfer the five original numeral prints from the key art to the dial.
    Remove the KV foreshortening first, then project onto the clock plane.
    """
    def __init__(self):
        artwork=np.load(ROOT.parent/'v1/work/tex/clock_dial.npz')
        idx=np.load(ROOT.parent/'v2/work/r3/tex/marks.npz')['tag']
        # tag, crown angle in the KV, feature centre on f57, handed pitch,
        # width of the projected character set, height. Dial positions are
        # measured in the 2400 by 520 visible area, before padding.
        specs=[(20,-54,101,431,-.22,151,96),(21,-28,514,296,-.105,198,94),
               (10,0,1106,267,.016,245,90),(11,29,1673,341,.103,78,90),
               (12,54,2113,426,.195,135,83)]
        self.items=[]
        for key,angle,x,y,slope,w,h in specs:
            v,u=np.where(idx==key)
            x0,x1=u.min()-5,u.max()+6
            y0,y1=v.min()-4,v.max()+5
            l,r=round(x0*3.2),round(x1*3.2)
            t,b=round(y0*3.2),round(y1*3.2)
            sample=F(artwork[f'n{key}'])
            mask=cv.resize(F(idx[y0:y1,x0:x1]==key),(r-l,b-t),interpolation=cv.INTER_LINEAR)
            red=key%2==0
            if red:
                a=(sample[:,:,2]-sample[:,:,0]-29.)/125.
                col=F([84.,137.,255.])
            else:
                a=(sample[:,:,0]-sample[:,:,2]+21.)/103.
                col=F([184.,120.,91.])
            alpha=clip((a-.035)*1.085)*ss(.13,.64,mask)
            _,cc,stats,_=cv.connectedComponentsWithStats(np.uint8(alpha>.18),8)
            alpha*=cv.dilate(np.uint8(stats[cc,cv.CC_STAT_AREA]>110)*np.uint8(cc!=0),np.ones((3,3),np.uint8))
            z=np.deg2rad(angle)
            c,s=np.cos(z),np.sin(z)
            warp=np.array([[c,s/.35],[-s*.35,c]])
            v,u=np.where(alpha>.34)
            rect=warp@np.vstack([u,v])
            lo,hi=rect.min(1),rect.max(1)
            # Horizontal tangent and radial upstroke of the real face.
            tilt=np.array([[1.,-.92*slope+.04],[slope,1.]])
            scale=tilt@np.diag([w,h])@np.diag(1./(hi-lo))*S
            G=np.eye(3)
            G[:2,:2]=scale@warp
            G[:2,2]=np.array([x+400.,y])*S-scale@((lo+hi)*.5)
            self.items.append((alpha,col,G))

    def expose(self,img,M,arrival,grain):
        for alpha,col,G in self.items:
            A=M@G
            h,w=alpha.shape
            corners=A@np.array([[0,w,0,w],[0,0,h,h],[1,1,1,1]])
            X,Y=corners[:2]/corners[2:]
            x0=max(0,int(X.min())-4)
            x1=min(W,int(X.max())+4)
            y0=max(0,int(Y.min())-4)
            y1=min(H,int(Y.max())+4)
            A[0]-=A[2]*x0
            A[1]-=A[2]*y0
            mark=cv.warpPerspective(alpha,A,(x1-x0,y1-y0),flags=cv.INTER_CUBIC)
            reg=np.s_[y0:y1,x0:x1]
            ink=col+5.*grain[reg][...,None]
            opacity=clip(mark)*ss(.034,.245,arrival[reg]+.006*grain[reg])
            img[reg]=blend(img[reg],ink,opacity)

class Bloom:
    """Arrival times for successive water and pigment fronts in textured paper.
    Droplets wick across the sheet faster along the fibres. Multiple scales of
    refraction and paper tooth make the advancing edge break up continuously.
    The stochastic fields are evaluated just once for temporal coherence.
    """
    def __init__(self):
        self.paper=cv.resize(read(PAPER),(W,H),interpolation=cv.INTER_AREA).astype('f')
        self.roman=Numerals()
        self.end=0.
    def prepare(self,M):
        x=(np.arange(W,dtype='f')[None,:]+.5)/S
        y=(np.arange(H,dtype='f')[:,None]+.5)/S
        rng=np.random.default_rng(231014)
        def n(s,h=1.):
            return noise(rng,max(2,round(520/(s*h))),max(3,round(3200/s)))
        self.grain=grain=(self.paper[:,:,0]-cv.GaussianBlur(self.paper[:,:,0],(15,15),2.7))*.29
        # Back-project the points of contact of the wet arc at wash onset.
        xx=(x-0.5/S)*S
        yy=(rim(x,0.)-19.)*S
        zz=M[2,0]*xx+M[2,1]*yy+M[2,2]
        x0=(M[0,0]*xx+M[0,1]*yy+M[0,2])/zz/S
        y0=(M[1,0]*xx+M[1,1]*yy+M[1,2])/zz/S
        anchor=F(np.interp(x,x0.ravel(),y0.ravel()))
        yd=y-anchor
        # Wet fibre displacement. Broad pools divide into smaller fans at
        # their edges, then into fine hairs at the absorption boundary.
        def warp():
            a=n(3.2)*1.74+n(1.05)*.83+n(8.3)*3.4+n(19.2)*6.5
            for scale,strength in ((38,10.),(80,19.),(164,34.)):
                a+=strength*cv.remap(n(scale),F(x*S+a*.53*S),F(y*S+a*S),cv.INTER_CUBIC,borderMode=cv.BORDER_REFLECT)
            return a
        lobe=ss(2,180,np.abs(yd))
        X=x+warp()*(.8+.59*lobe)
        Y=y+warp()*(.20+.71*lobe)
        smear=.10*n(160)+.061*n(57)+.026*n(18)+.015*n(4.8)+.004*n(1.4)
        self.fibre=tooth=n(1.7)*.51+n(4.7,.74)*.44+.48*grain+.36*n(9)
        self.pool=pool=n(125)*.62+n(50)*.44+.32*n(21)+.23*n(6)
        # Secondary stains are distinct water fronts, not a single blur.
        self.arrive=np.full((H,W),10.,dtype='f')
        for cx,delay,radius,ax in [(1536,.00,1.13,1.63),(1378,.03,.92,1.9),
               (1010,.085,.95,1.75),(1792,.105,1.07,1.52),(759,.148,1.07,1.90),
               (2034,.188,.88,1.72),(2324,.226,1.08,1.82),(552,.225,1.0,1.71),
               (2570,.298,1.02,2.05),(1282,.131,1.25,1.62)]:
            cy=float(np.interp(cx,x0.ravel(),y0.ravel()))
            d=cv.magnitude((X-cx)/ax,(Y-cy)*1.0)
            self.arrive=np.minimum(self.arrive,d/(635.*radius)+delay)
        line=clip((x-470.)/2260.)
        ribbon=.095+.265*np.abs(line-.39)+.115*ss(.69,.98,line)
        along=np.maximum(465-x,np.maximum(0.,x-2710))
        wisp=(np.abs(Y-anchor)*1.14+along*1.5)/380+ribbon
        v=np.minimum(self.arrive,wisp)
        v+=.085*smear+.0021*tooth+.004*pool
        # A softer forerunner, a broken tide line and a drier body.
        # A broad, low-contrast capillary front leads the lighter paper.
        # Most of the frame settles during the same gesture as the brush.
        soft=cv.GaussianBlur(cv.resize(v,(640,104),interpolation=cv.INTER_AREA),(0,0),5.)
        v=.67*cv.resize(soft,(W,H),interpolation=cv.INTER_CUBIC)+.33*v
        self.arrive=.81*v+.052*smear
        self.water=.015*n(136)+.008*n(41)+.003*n(13)+.002*tooth
        self.mottle=(.53+.16*pool+.065*tooth+.09*n(39)).clip(.01,.99)
    def wash(self,pic,t,pose):
        a=t-self.arrive
        # A thin ochre waterline, no independent smoke or saturated blue halo.
        lead=ss(-.145,.218,a+self.water)
        under=ss(-.08,.105,a-.22*self.water)
        fade=lead*.63+under*.37
        dry=ss(.132,.35,a)
        edge=fade*(1.-fade)*(.29+.31*self.mottle)
        pic=blend(pic,self.paper,fade)
        pic=blend(pic,F([187,211,240]),edge)
        pic+=((1.-dry)*self.grain*1.32*fade)[...,None]
        self.roman.expose(pic,pose,a,self.grain)
        return pic

class Shot:
    def frame(self,k):
        t=self.cam.glide(k,False)
        pic=self.cam.at(k,t)
        if k<5:
            return np.uint8(pic)
        if k>=self.start:
            f=clip((k-self.start)/16.)
            tim=curve(f,[0.,.24,.48,.76,1.],[-.092,.156,.452,.804,1.32])
            pic=self.wet.wash(pic,tim,self.cam.pose(t))
        # 5 clean frames for the arrival at noon. At the original 60:13
        # boundary, progress and velocity are both continuous.
        u=(k-5.)/23.
        pr=curve(u,[0.,.13,.36,.59,.85,1.],[.037,.119,.336,.605,.846,1.0])
        self.dye.paint(pic,pr,.012,self.cam.pose(t))
        return np.uint8(np.clip(pic+.5,0,255))
