"""V7 R15 · 80:13 preview. Exposure and original camera timing, F85–432."""
from pathlib import Path
import json,sys
import numpy as np
P=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(P/'v7/工程/r2'),str(P/'v6/工程/r3')]
import film
import paper_movie as pm
import moderngl as gl
W,H=3840,624
V=P/'v6/工程'
def cams(k):return json.loads((V/f'r{k}/cams.json').read_text('utf-8'))
# The R8 edit returned to the R6 source for frames 193..236. Its last
# two shots are the R3 cameras; the 44 decoded frames match R3 exactly.
tracks=cams(6)+cams(9)+cams(3)[-2:]
assert [(s['start'],s['end']) for s in tracks]==[(28,144),(145,192),(193,236),(237,286)]

class Exposure:
    """Per-sample focus, followed by weighted exposure at full resolution."""
    def __init__(self,c):
        self.ctx=c
        self.sum=c.framebuffer([c.texture((W,H),4,dtype='f2')])
        self.out=c.framebuffer([c.texture((W,H),4,dtype='f1')])
        src=(V/'r3/focus.glsl').read_text('utf8')
        src=src.replace('uniform vec2 stepUV;', 'uniform vec2 stepUV;\nuniform float amount;')
        src=src.replace('pixel=vec4(rgb/sum,center.a);','pixel=vec4(amount*clamp(rgb/sum,0.,1.),1.);')
        self.light=c.program(vertex_shader=pm.vs,fragment_shader=src)
        self.light['source'].value=9
        self.light['stepUV'].value=(0.,1./H)
        self.add=c.vertex_array(self.light,[])
        self.finish=c.program(vertex_shader=pm.vs,fragment_shader="""#version 430
        layout(binding=10) uniform sampler2D total;
        out vec4 pixel;
        void main(){pixel=vec4(texelFetch(total,ivec2(gl_FragCoord.xy),0).bgr,1.);}""")
        self.quad=c.vertex_array(self.finish,[])
        self.sum.color_attachments[0].use(10)
        c.blend_func=(gl.ONE,gl.ONE)
    def start(self,ns):
        self.sum.clear()
        self.light['amount'].value=1./ns
    def expose(self,fbos,blur,quad):
        fbos[1].use()
        fbos[0].color_attachments[0].use(9)
        blur['stepUV'].value=1./W,0.
        quad.render(vertices=3)
        self.sum.use()
        self.ctx.enable(gl.BLEND)
        fbos[1].color_attachments[0].use(9)
        self.add.render(vertices=3)
        self.ctx.disable(gl.BLEND)
    def resolve(self):
        self.out.use()
        self.quad.render(vertices=3)
        a=np.empty((H,W,3),np.uint8)
        self.out.read_into(a,components=3,alignment=1)
        return a

class Inserts(Exposure):
    def __init__(self):
        m=self.model=film.Studio(W)
        super().__init__(m.c)
    def frame(self,f,ns=11):
        j=f-85;i=0
        while j>=film.LENS[i]:
            j-=film.LENS[i];i+=1
        n=film.LENS[i]
        m=self.model
        p=m.prog
        p['shot'].value=i
        self.start(ns)
        for k in range(ns):
            frac=((k+.5)/ns-.5)
            cam=film.layout(i,(j+frac*.245)/(n-1),0)
            for name in ['right','up','forward','pos','lens','focus','head']:
                p[name if name!='pos' else 'eye'].value=cam[name]
            p['jitter'].value=(((k*3%ns+.5)/ns-.5)*2/W,frac*2/H)
            m.fbos[0].use()
            for b in (0,1):
                p['mode'].value=b
                m.cam[i][b].render()
            self.expose(m.fbos,m.post,m.quad)
        return self.resolve()

class Turns(Exposure):
    def __init__(self):
        m=self.model=pm.Reel(W)
        super().__init__(m.ctx)
    def frame(self,f,ns=None):
        j=f-146
        ix=next(i for i,t in enumerate(tracks) if t['start']<=j<=t['end'])
        tr=tracks[ix]
        ns=ns or (5,11,5,5)[ix]
        m=self.model
        p=m.prog
        self.start(ns)
        cam=tr['frames'][j-tr['start']]
        direction=1 if j<tr['end'] else -1
        nxt=tr['frames'][j-tr['start']+direction]
        for k in range(ns):
            dt=((k+.5)/ns-.5)*.38
            for key,key2 in [('eye','pos'),('axisX','right'),('axisY','up'),('look','forward')]:
                p[key].value=tuple(np.array(cam[key2])+dt*direction*(np.array(nxt[key2])-cam[key2]))
            p['lens'].value=cam['lens']
            p['focus'].value=cam['focus']+dt*direction*(nxt['focus']-cam['focus'])
            p['clockT'].value=j+dt
            p['isPlate'].value=0
            p['jitter'].value=(((k*3%ns+.5)/ns-.5)/W,((k+.5)/ns-.5)/H)
            m.raw.use()
            m.render.render(vertices=3)
            self.expose((m.raw,m.temp),m.blur,m.filter)
        return self.resolve()
