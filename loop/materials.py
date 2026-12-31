"""Brush paths, line atlas and masks derived from the V6 and V8 artwork."""
from pathlib import Path
import json

import cv2 as cv
import numpy as np
from scipy.ndimage import distance_transform_edt
from scipy.interpolate import PchipInterpolator as Spline

from score import BRUSH

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
ART = ROOT.parent / "assets"
O = DATA / "accents"
W,H = 3840,624
CARDS = json.loads((O/"cards.json").read_text("utf8"))

def read(p):
    # Loading via pathlib works with non-ASCII directories on Windows.
    data = cv.imdecode(np.frombuffer(p.read_bytes(), "B"), cv.IMREAD_UNCHANGED)
    if data is None:
        raise ValueError(f"Cannot decode {p.name}")
    return data

def image(p):
    a=read(p)[:,:,:3]
    if a.shape[:2] == (H,W):
        return np.ascontiguousarray(a)
    if a.shape[:2] != (2496,15360):
        raise ValueError(f"Expected the 15360 x 2496 artwork for {p.name}")
    return cv.resize(a,(W,H),interpolation=cv.INTER_AREA)

def ss(a,b,x):
    t=np.clip((x-a)/(b-a),0.,1.)
    return t*t*(3.-2.*t)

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

# Source brush interval, reloaded brush interval (seconds), weathering lead,
# and relative load. Each path uses the original direction and pressure width.
SCORE = {
  1: (  0, 90,  1.40,  9.65, 5.35, 1.03),
  2: ( 66,172,  5.00, 16.10, 6.20,  .98),
  3: (115,198, 10.25, 19.30, 5.10,  .98),
  4: (126,195, 11.90, 18.35, 4.65, 1.01),
  5: (161,218, 15.15, 20.75, 4.55, 1.03),
  6: (175,233, 16.70, 23.85, 5.05, 1.08),
  7: (186,220, 17.80, 21.05, 3.55,  .87),
  8: (195,228, 20.05, 25.85, 4.65, 1.04),
  9: (210,268, 18.05, 23.90, 5.00, 1.03),
 10: (222,308, 21.00, 29.30, 5.70, 1.10),
 11: (255,301, 21.60, 26.25, 4.05, 1.01),
 12: (259,297, 24.00, 29.28, 4.60, 1.08),
 13: (251,290, 22.25, 26.95, 3.90, 1.04),
 15: (128,146,  9.80, 12.75, 3.20,  .84)
}

def field(tags,uv):
    uv=uv.astype("f")
    atlas = np.zeros((*tags.shape,4),'f')
    for i, (f0,f1,begin,end,lead,strength) in SCORE.items():
        y,x = np.where(tags==i)
        region = np.s_[max(0,y.min()-2):y.max()+3,max(0,x.min()-2):x.max()+3]
        mask = tags[region]==i
        def blur(a,rad):
            return cv.GaussianBlur(a,(0,0),rad)
        def regular(ch,rad):
            return (blur(uv[region][:,:,ch]*mask,rad)[mask] /
                    blur(mask.astype('f'),rad)[mask])
        eta, v = regular(0,2.6), regular(1,1.1)
        # Retain hand pressure and ease round the tips, tempering differences
        # in speed with arc length in the space of the final flat artwork.
        path = np.array(paths[i])
        ts = np.linspace(f0,f1,800)
        curve = Spline(path[:,2],path[:,:2])(ts)
        distance = np.r_[0,np.cumsum(np.linalg.norm(np.diff(curve,axis=0),axis=1))]
        s = np.interp(eta,ts,distance/distance[-1])
        u = .50*s+.50*np.clip((eta-f0)/(f1-f0),0,1)
        u = u+.021*np.sin(2*np.pi*u)
        q = np.empty((u.size,4),'f')
        q[:,0] = begin+(end-begin)*u
        q[:,1] = v*sizes[i]
        q[:,2] = lead
        q[:,3] = strength
        atlas[region][mask]=q
    # Bilinear coordinates in the interior, nearest tag at pigment boundaries.
    w,h=W*2,H*2
    field = cv.resize(atlas,(w,h),interpolation=cv.INTER_LINEAR)
    discrete = cv.resize(atlas,(w,h),interpolation=cv.INTER_NEAREST_EXACT)
    band=(np.abs(field[:,:,0]-discrete[:,:,0])>.13)|(np.abs(field[:,:,1]-discrete[:,:,1])>1.5)
    field[band]=discrete[band]
    return field

def atlas():
    """Keep every overlapping sample in the original colour -> arc -> pen order."""
    uh,uw=780,4800
    depth=np.zeros((uh,uw),'B')
    pigment=np.zeros((4,uh,uw,4),'B')
    ids=np.zeros((uh,uw,4),'B')
    paths=np.zeros_like(ids)
    for idx,c in enumerate(CARDS,1):
        x0,y0,x1,y1=c['rect']
        rgba=read(O/(c['file']+'.png'))
        times=read(O/(c['file']+'t.png'))
        y,x=np.where(rgba[:,:,3]>0)
        yy,xx=y+y0,x+x0
        layer=depth[yy,xx]
        assert layer.max()<4 and times.shape==(y1-y0,x1-x0)
        pigment[layer,yy,xx]=rgba[y,x]
        ids[yy,xx,layer]=idx
        paths[yy,xx,layer]=times[y,x]
        depth[yy,xx]+=1
    # Edge pixels of the high-resolution artwork also belong to each mark.
    # Extend only the timing, feathering out before reaching another mark.
    d,(yy,xx)=distance_transform_edt(depth==0,return_indices=True)
    # The blue central dash has very pale hairs below the horizontal stroke.
    # Its opacity map ends earlier than the original paper impression.
    d[242:290,2700:2765]*=.33
    y,x=np.where((d>0)&(d<7.0))
    sy,sx=yy[y,x],xx[y,x]
    ids[y,x,0]=ids[sy,sx,0]
    paths[y,x,0]=paths[sy,sx,0]
    support=np.uint8(255.*(1.-ss(2.,7.,d))+.5)
    return pigment,ids,paths,support

def prepared_ground():
    # Continue the grain at two joins in the old clean plate. The exposed
    # strip below the vermilion pin follows the slope of the orange hairs.
    bg=read(O/'keyart.png')
    def along(rect,offset,weight):
        x0,y0,x1,y1=rect
        y,x=np.mgrid[y0:y1,x0:x1].astype('f')
        u,v=offset(x,y)
        t=weight(x,y)[:,:,None]
        src=cv.remap(bg,x+u,y+v,cv.INTER_LINEAR)
        dst=bg[y0:y1,x0:x1]
        dst[:]=np.clip(dst*(1.-t)+src*t+.5,0.,255.).astype('B')
    s=ss
    along((309,61,393,176),lambda x,y:(73.,-47.),
          lambda x,y:s(309,333,x)*s(393,359,x)*s(61,100,y)*s(176,149,y))
    along((1461,513,1522,640),lambda x,y:(46.,25.+.045*(y-562.)),
          lambda x,y:.48*s(1461,1501,x)*s(1522,1513,x)*s(513,558,y)*s(630,583,y))
    # Interpolate across the fine pen instead of copying a distant white streak
    # into its footprint. Carry the short orange fibres through the interpolation.
    y,x=np.mgrid[435:621,1501:1516].astype('f')
    w=s(1500.,1516.,x)[:,:,None]
    left=cv.remap(bg,x*0+1500.,y+.58*(1500.-x),cv.INTER_LINEAR)
    right=cv.remap(bg,x*0+1516.,y+.58*(1516.-x),cv.INTER_LINEAR)
    alpha=(s(435,465,y)*s(621,594,y))[:,:,None]
    dst=bg[435:621,1501:1516]
    dst[:]=np.clip(dst*(1.-alpha)+alpha*(left*(1.-w)+right*w)+.5,0.,255.).astype('B')
    return cv.resize(bg,(W,H),interpolation=cv.INTER_AREA)

def texture_masks(art, tags, hours):
    # Source texture from the same clock artwork, filtered to match the
    # paper tooth of the rest of the poster at review resolution.
    sheet=read(DATA/'paper.png')[:,:,:3]
    paper=cv.resize(sheet,(1920,1560),interpolation=cv.INTER_AREA)
    paper=np.hstack((paper[0:H],paper[805:805+H]))
    paper=paper.astype('f')
    patch=np.s_[188:364,1788:2064]
    paper=(paper-paper.mean((0,1)))*art[patch].std((0,1))/paper.std((0,1))+art[patch].mean((0,1))
    paper=np.uint8(np.clip(paper+.5,0,255))
    # Separate the pigment from warm natural paper variation. Only the
    # immediate surroundings of the real ink move. Keep the clock numerals.
    bg=prepared_ground()
    b,g,r=cv.split(bg.astype('f'))
    chrom=np.maximum.reduce([abs((r-b)-28.),abs((g-b)-18.),abs((r-g)-10.),.6*(243.-g)])
    area=np.uint8((chrom>13.)|(g<209.))
    area=cv.morphologyEx(cv.medianBlur(area,3),cv.MORPH_CLOSE,np.ones((5,5),'B'))
    cov=cv.GaussianBlur(cv.dilate(area.astype('f'),np.ones((21,21),'B')),(0,0),3.0)
    cov=np.maximum(cov,ss(10.,22.,chrom))
    # A numeral label has a Voronoi cell larger than the actual glyph.
    # Use the nearest brush path on paper; the separate digit matte below
    # keeps every printed glyph at the original colour.
    hours=cv.resize(np.float32(hours),(W,H),interpolation=cv.INTER_AREA)
    lock=np.uint8(hours>0)
    keep=cv.GaussianBlur(cv.dilate(lock,np.ones((3,3),'B')).astype('f'),(5,5),.84)
    keep[hours>0]=1.
    weight=np.uint8(np.clip(255.*cov*(1.-keep)+.5,0,255))
    tags2=cv.resize(tags,(2*W,2*H),interpolation=cv.INTER_NEAREST_EXACT)
    return paper,weight,tags2,lock*255
def overlap(tags):
    # Opposite-colour bristle samples where the blue crosses vermilion.
    # Store their lookup positions, restricted to the actual brush join.
    out=np.zeros((H,W,4),'f')
    yy,xx=np.mgrid[:H,:W]
    region=(xx>1060)&(xx<1610)&(yy>70)&(yy<580)
    ids=tags[::2,::2]
    for n,choice in enumerate([(2,3),(4,)]):
        d,(y,x)=distance_transform_edt(~np.isin(ids,choice),return_indices=True)
        out[:,:,2*n]=x
        out[:,:,2*n+1]=y
        region&=d<26
    out[~region]=0.
    return out

def visible_travel(route,tags,paper,cov):
    # Calibrate progress on the visible pigment in this crop. Use a monotone
    # transfer on the existing tuft times to keep the pressure and fibre map.
    raw=np.frombuffer(route.read(),np.float32).reshape(*tags.shape,4).copy()
    h=raw[:,:,0]
    art=prepared_ground()
    diff=cv.absdiff(art,paper).max(2)
    ink=cv.resize(np.float32(np.clip((diff.astype('f')-20.)/75.,0.,1.)*(cov/255.)),
                  tags.shape[::-1],interpolation=cv.INTER_NEAREST)
    for i in BRUSH:
        m=tags==i
        x=h[m]; w=ink[m]
        bins=np.linspace(x.min()-.1,x.max()+.1,2305)
        density=np.histogram(x,bins=bins,weights=w)[0]
        assert density.sum()>0, f'Empty paint trajectory: {i}'
        mass=(np.cumsum(density,dtype=np.float64)-.5*density)/density.sum()
        axis=(bins[1:]+bins[:-1])/2
        lo,hi=np.interp([.009,.996],mass,axis)
        # Soft ramps at the two ends of the on-screen interval prevent a
        # clump of hairs from all hitting the page on a single frame.
        a=(axis-lo)/(hi-lo)
        a=.5*(a+np.hypot(a,.020))
        a=1.-.5*(1.-a+np.hypot(1.-a,.021))
        blend={3:.735,2:.36,6:.26,10:.41,13:.47}.get(i,.345)
        u=(1.-blend)*a+blend*mass
        lift={3:.29,6:.09,10:.17}.get(i,.21)
        u*=1.-lift*(1.-u)
        h[m]=np.interp(x,axis,u)
    route.write(raw.tobytes())
