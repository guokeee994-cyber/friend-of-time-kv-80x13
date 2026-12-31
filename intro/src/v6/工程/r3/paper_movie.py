"""V6 R3. Render the through-action cut with one clock and six low cameras."""
from block import *
import sys, cv2 as cv
sys.path.insert(0,str(P.parent))
import moderngl as gl
import register
def read(p):return cv.imdecode(np.fromfile(p,np.uint8),-1)

register.TIMES.update({22:(198,248,2.5),23:(242,294,2.8),24:(267,320,2.7),
    25:(261,306,2.6),26:(166,196,2.0),27:(235,300,2.4),
    2:(291,329,3.3),5:(297,334,3.3),1:(301,340,3.8),7:(310,344,3.6),
    3:(312,348,3.5),6:(316,353,3.5),4:(325,354,3.6)})
vs="""#version 430
out vec2 uv;
void main(){uv=vec2(gl_VertexID==1?2.:0.,gl_VertexID==2?2.:0.);gl_Position=vec4(2.*uv-1.,0.,1.);}"""

def stamp():
    fine=np.load(T.parent/'qa_marks/accents.npz')
    lut=np.array([register.TIMES.get(k,(0,1,0)) for k in range(28)],'f')
    ids=fine['tag']
    start,end,feather=lut[ids].transpose(2,0,1)
    u=fine['order']
    u+=.052*np.sin(u*(2.*np.pi))
    return np.dstack([start+(end-start-feather)*u,ids>0]).astype('float16')

class Reel:
    def __init__(self,w,mode=0):
        self.w=w
        self.h=h=w*13//80
        ctx=self.ctx=gl.create_standalone_context(require=430)
        def program(name):
            return ctx.program(vertex_shader=vs,fragment_shader=(P/(name+'.glsl')).read_text('utf-8'))
        prog=self.prog=program('sheet')
        prog['pixelScale'].value=w/W
        self.render=ctx.vertex_array(prog,[])
        self.blur=program('focus')
        self.blur['source'].value=9
        self.filter=ctx.vertex_array(self.blur,[])
        self.assets=[]
        def tex(name,a,repeat=False,mip=True):
            a=np.ascontiguousarray(a)
            j=len(self.assets)
            texture=ctx.texture((a.shape[1],a.shape[0]),a.shape[-1],a,alignment=1,
                     dtype=('f1' if a.dtype==np.uint8 else 'f2'))
            texture.repeat_x=texture.repeat_y=repeat
            if mip:
                texture.build_mipmaps()
                texture.filter=(gl.LINEAR_MIPMAP_LINEAR,gl.LINEAR)
                texture.anisotropy=4.
            else:texture.filter=(gl.LINEAR,gl.LINEAR)
            self.assets.append(texture)
            texture.use(j)
            prog[name].value=j
        def rgb(p):return cv.cvtColor(read(p),cv.COLOR_BGR2RGB)
        tex('painted',rgb(WORK/'clean.png'))
        tex('margin',rgb(WORK/'overscan.png'))
        tex('paper',rgb(HOME/'v1/work/tex/paper.png'),True)
        tex('times',np.load(WORK/'nib.npz')['nib'],False,False)
        tex('noiseTex',np.random.default_rng(4678).integers(0,256,(512,512,1),dtype=np.uint8),True,False)
        tex('ms',stamp(),False,False)
        tex('word',np.load(T/'marks.npz')['plate'])
        self.raw=ctx.framebuffer([ctx.texture((w,h),4,dtype='f2')])
        self.temp=ctx.framebuffer([ctx.texture((w,h),4,dtype='f2')])
        for fbo in (self.raw,self.temp):
            fbo.color_attachments[0].repeat_x=fbo.color_attachments[0].repeat_y=False
