"""V8 R2 1226_v1. Brush and line cues use 500 source ticks over 750 frames.
CUES moves the coloured chips at half the line speed. Output is 25 fps.
"""
import numpy as np

N=750
FPS=25
TICK_RATE=37.5
# Coordinates are the centres of the INK lines in the 4800 x 780 register.
# The anchors on the right do not coincide with the two coloured marks.
# [label, xy, horizontal, vertical, blocks, number of breaths, first, last, weight]
PINS=[
 ('左端',(338.,168.8),29,30,[1,2],12,1.04,28.72,1.00),
 ('左上',(1390.7,86.7),0,31,[3,4,5],11,2.47,27.74,.91),
 ('左下',(1497.,641.9),32,33,[6,7],11,1.89,29.26,.87),
 ('右下',(3030.,686.5),34,35,[8,9,10],10,1.33,27.32,.92),
 ('右上',(3507.,96.),0,0,[11,12],13,.54,28.58,.9),
 ('右横',(3914.,526.),36,0,[13,14],10,2.74,28.97,.94),
 ('右端',(4501.,184.),0,0,[15,16],12,1.76,29.49,1.00),
 ('左心',(1972.,293.3),37,38,[17,18],10,1.48,27.91,.75),
 ('右心',(2803.3,261.8),39,40,[19,20],10,2.80,29.16,.75)]

# (pin group, original pulse number, centre frame). Avoid back-to-back
# pulses on the same side. Leave both loop gates fully painted.
CUES = [(4,0,51),(1,0,85),(5,0,121),(2,0,158),(6,1,195),(3,1,230),
        (0,1,267),(4,2,302),(1,2,338),(5,2,374),(6,3,409),(2,3,446),
        (0,3,482),(4,4,518),(3,3,554),(1,4,590),(5,4,626),(6,5,662),(0,5,695)]

# Start of exit, clear frame, end of deposition.
BRUSH = {
    2: (  0,  23,  82), # outside blue arch
   11: ( 31,  50,  80),
    7: ( 56,  73, 101),
    9: ( 84, 107, 155),
    4: (126, 149, 199),
   13: (166, 183, 212),
   12: (193, 215, 254), # upper-right blue wash
    5: (228, 252, 297),
   15: (269, 285, 311),
    6: (302, 328, 386),
    8: (358, 379, 426),
   10: (408, 432, 485)
}
# Nameplate stays clear. A few of the periphery's gestures have a second reply.
PULSE = [
 [ 28, 128, 208, 244, 342, 468], # left
 [ 60, 165, 281, 382, 424],     # left upper
 [ 95, 182, 263, 361, 450],     # left lower
 [ 43, 148, 232, 330, 419],     # right lower
 [ 18, 113, 153, 271, 370, 465],# right upper
 [ 77, 193, 299, 337, 436],     # horizontal
 [ 51, 135, 223, 319, 398, 438] # right
]
# Each arc fades at full length. Progress is read on the original spline.
# (frame when turning to paper, maximum stroke travel in frames)
LINES = {
 21:([63,277,414],24),
 22:([29,156,363],24),
 23:([53,132,315,435],32),
 24:([76,191,335],18),
 26:([103,229,410],35),
 27:([170,324],19),
 28:([92,267,449],22),
}
def schedule():
    a=np.zeros((16,4),'f')
    for i,(start,gone,finish) in BRUSH.items():
        a[i]=start/FPS,gone/FPS,1.,finish/FPS
    return a
def ease(z):
    v=np.clip(z,0.,1.)
    return v*v*(3.-2.*v)
def cues(pins, f):
    N=len(f)
    p=np.ones((N,41,4),'f')
    p[:,:,2:]=0.
    dots=np.zeros((N,len(pins),4),'f')
    p[:,21:29,:]=(0.,-.048,.034,1.)
    rng=np.random.default_rng(87021)
    # Close to transparency at full size. An ink point precedes the gesture
    # on the return, and the two arms open at slightly different speeds.
    for k,pulses in enumerate(PULSE):
        label,xy,hor,vert,blocks,*_,power=pins[k]
        for j,at in enumerate(pulses):
            pair=min((at-pulses[j-1]) if j else 999,(pulses[j+1]-at) if j+1<len(pulses) else 999)<45
            fall=11 if pair else rng.uniform(11,15)
            rise=12 if pair else rng.uniform(14,18)
            t=f-at
            alpha=1.-ease((t+fall)/fall)*(1.-ease((t-1.)/5.))
            # One full-opacity instant after expansion, no shrink on withdrawal.
            lengths=[]
            for ia,idx in enumerate((hor,vert)):
                if not idx: continue
                v=ease((t-3.-ia*.92)/(rise-2.))
                v[t<0]=1.
                p[:,idx,0]=np.minimum(p[:,idx,0],v)
                p[:,idx,1]=np.minimum(p[:,idx,1],alpha)
                lengths.append(v)
            if hor and vert and k in (0,2):
                length=np.mean(lengths,axis=0)
                radius=alpha*(1.-ease(length/.44))
                m=radius>dots[:,k,0]
                dots[m,k,0]=radius[m]
                dots[m,k,1]=power*(.82+.22*ease(t[m]/6.))
                dots[m,k,2]=length[m]
                dots[m,k,3]=alpha[m]
            order=blocks if (k+j)%2 else blocks[::-1]
            offsets=([-4,5] if len(order)==2 else [-5,0,6])
            if pair: offsets=[-3,4] if len(order)==2 else [-4,0,4]
            for m,idx in enumerate(order):
                off=int(offsets[m]+rng.integers(-1,2))
                gap=2 if pair else int(rng.integers(2,5))
                phase=t-off
                d=1.-ease(1.+phase/rng.uniform(8.,11.))*(1.-ease((phase-gap)/rng.uniform(6.8,10.)))
                p[:,idx,0]=np.minimum(p[:,idx,0],d)
    for idx,(centres,n) in LINES.items():
        for j,c in enumerate(centres):
            travel=n+int(rng.integers(-2,3))
            lead=int(rng.integers(10,16))
            t=f-c
            active=(t>=-lead)&(t<=travel)
            p[active,idx,0]=ease(1.+t[active]/lead)
            z=np.clip(t[active]/travel,0.,1.)
            p[active,idx,1]=(.6*z+.4*ease(z))*1.096-.048
    assert np.array_equal(p[0],p[-1]) and not np.any(dots[[0,-1]])
    assert np.all(p[:,17:21,0]==1.) and np.all(p[:,37:41,:2]==1.) and not np.any(p[:,25,0])
    return p,dots,dict(pins=PULSE,arcs=LINES,strokes=BRUSH)


def timeline():
    n=np.arange(N,dtype='f')*np.float32(2.)/np.float32(3.)
    track, cores, _ = cues(PINS, n)
    doubled, _, events = cues(PINS, np.arange(2*N,dtype='f')/np.float32(3.))
    assert np.array_equal(track,doubled[::2])
    dots = np.ones((N,17),np.float32)
    for k,j,mid in CUES:
        ids = PINS[k][4]
        centres = events['pins'][k]
        centre = 3*centres[j]
        start = (3*centres[j-1]+centre)//2 if j else 0
        stop = (3*centres[j+1]+centre)//2 if j+1<len(centres) else 2*N
        a = doubled[start:stop,ids,0]
        assert np.all(a[[0,-1]]==1.)
        idx = np.flatnonzero((a<1.).any(axis=1))
        left, right = int(idx[0]),int(idx[-1]+1)
        lo,hi = mid+start+left-centre,mid+start+right-centre
        assert 0 < lo < hi < N, (k,lo,hi)
        assert np.all(dots[lo:hi,ids]==1.)
        dots[lo:hi,ids] = a[left:right]
    track[:,1:17,0] = dots[:,1:17]
    assert np.array_equal(track[0],track[-1]) and np.array_equal(cores[0],cores[-1])
    return track, cores
