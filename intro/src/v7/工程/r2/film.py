"""Render v7 insert cameras on the v6 paper with the original amber and orange bristles."""
from blocking import *
import moderngl as gl
import cv2 as cv
cv.setNumThreads(4)
# Motion length in picture frames, 25 fps
LENS=(32,28,29)
TEX=HOME/'v1/work/tex'
def read(p):return cv.imdecode(np.fromfile(p,np.uint8),-1)
def glyphs():
    im=np.zeros((7,100,248,4),'B')
    for j in range(7):
        a=read(TEX/f'hour{j:02d}.png')
        # Printed colours registered to the hour hand, with a clean edge.
        im[j,:,:,:3]=[54,82,159] if j%2 else [233,103,56]
        if j in (2,4):
            ct,labels,stats,_=cv.connectedComponentsWithStats(np.uint8(a[:,:,3]>30))
            a[np.isin(labels,np.flatnonzero(stats[:,4]<500)),3]=0
        hh,ww=a.shape[:2]
        x,y=(248-ww)//2,(100-hh)//2
        im[j,y:y+hh,x:x+ww,3]=a[:,:,3]
    return im.reshape(700,248,4)
def plane(i,arr):
    q=unproject(i,np.array(arr,dtype='f'))
    return np.column_stack([q,np.zeros((len(q),2))])
def strip(i):
    m=mesh(i)
    v=np.linspace(-.116,1.116,29)
    pt=m[:,None,:3]*(1.-v[None,:,None])+m[:,None,3:6]*v[None,:,None]
    g=np.zeros((len(m),len(v),5),'f')
    g[:,:,:3]=pt
    g[:,:,3]=m[:,6,None];g[:,:,4]=v
    strips=np.stack([g[:-1,:-1],g[1:,:-1],g[1:,1:],g[:-1,:-1],g[1:,1:],g[:-1,1:]],axis=-2)
    return strips.reshape(-1,5)
MARKS=[
  [(0,109,102,191,38),(1,530,90,144,40),(2,867,92,135,45),(3,1043,115,112,63),(4,788,170,167,60),(5,300,240,242,89)],
  [(1,1910,79,144,38),(2,1798,177,168,51),(3,1308,184,172,57),(4,822,102,163,44),(5,376,28,151,49)],
  [(3,1469,10,137,54),(4,1236,146,216,63),(5,639,154,279,66),(6,95,76,227,53)]]
def marks(i):
    rows=[]
    for j,x,y,w,h in MARKS[i]:
        corners=np.array([[0.,0.],[1.,0.],[0.,1.],[0.,1.],[1.,0.],[1.,1.]])
        g=plane(i,(corners-.5)*[w,h]+[x,y])
        g[:,3:]=(corners+[0,j])/[1,7]
        rows.append(g)
    return np.vstack(rows)
class Studio:
    def __init__(self,w):
        self.w=w;self.h=h=w*13//80
        c=self.c=gl.create_standalone_context(require=430)
        print(c.info['GL_RENDERER'],flush=True)
        self.prog=pr=c.program(vertex_shader=(HERE/'brush.vert').read_text('utf8'),fragment_shader=(HERE/'brush.frag').read_text('utf8'))
        self.cam=[]
        def vao(d):return c.vertex_array(pr,[(c.buffer(np.array(d,'f').tobytes()),'3f 2f','pt','coords')])
        for i in range(3):
            paper=np.array([[-45,-35,0,0,0],[0,75,0,0,0],[45,-35,0,0,0]])
            self.cam.append([vao(paper),vao(strip(i)),vao(marks(i))])
        self.textures=[]
        for k,name in enumerate(('paper','amber','orange',None,'glyphs')):
            if name is None:arr=np.random.default_rng(4678).integers(0,256,(512,512,1),dtype=np.uint8)
            elif k==4:arr=glyphs()
            else:arr=cv.cvtColor(read(TEX/(name+'.png')),cv.COLOR_BGR2RGB if k==0 else cv.COLOR_BGRA2RGBA)
            tex=c.texture(arr.shape[1::-1],arr.shape[2],arr.tobytes(),dtype='f1',alignment=1)
            tex.repeat_x=tex.repeat_y=(k in (0,3))
            tex.build_mipmaps()
            tex.filter=(gl.LINEAR_MIPMAP_LINEAR,gl.LINEAR)
            tex.anisotropy=8.
            tex.use(k)
            self.textures.append(tex)
        self.fbos=[]
        for k in range(3):
            tex=c.texture((w,h),4,dtype=('f1' if k==2 else 'f2'))
            tex.repeat_x=tex.repeat_y=False
            self.fbos.append(c.framebuffer([tex]))
        vs="""#version 430
out vec2 uv;
void main(){uv=vec2(gl_VertexID==1?2.:0.,gl_VertexID==2?2.:0.);gl_Position=vec4(2.*uv-1.,0.,1.);}"""
        self.post=c.program(vertex_shader=vs,fragment_shader=(HOME/'v6/工程/r3/focus.glsl').read_text('utf-8'))
        self.post['source'].value=9
        self.quad=c.vertex_array(self.post,[])
        self.buf=bytearray(h*w*4)
        pr['scale'].value=w/W
