"""Three-pass OpenGL 4.1 renderer for the 80:13 V8 R2 preview."""
import cv2 as cv
import moderngl as gl
import numpy as np

from materials import ART, CARDS, DATA, ROOT, W, H, atlas, field, image, texture_masks, visible_travel
from score import PINS, TICK_RATE, schedule, timeline
from register import remap
import corner

VERT = """#version 410 core
void main(){gl_Position=vec4(gl_VertexID==1?3.:-1.,gl_VertexID==2?3.:-1.,0.,1.);}"""


def shader(ctx, name):
    source = (ROOT / "shaders" / (name+".glsl")).read_text("utf8")
    return ctx.program(vertex_shader=VERT, fragment_shader=source)


class Cycle:
    def __init__(self):
        cv.setNumThreads(5)
        ctx = self.ctx = gl.create_standalone_context(require=410)
        print("GPU",ctx.info["GL_RENDERER"],ctx.info["GL_VERSION"],flush=True)
        if ctx.info["GL_MAX_TEXTURE_IMAGE_UNITS"] < 14 or ctx.info["GL_MAX_TEXTURE_SIZE"] < 7680:
            raise RuntimeError("This renderer needs 14 fragment textures and a 7680-pixel texture.")
        self.art = image(ART / "kv_NoTitle.png")
        self.track,self.dots = timeline()
        self.clock = schedule()
        self.buf = bytearray(W*H*3)
        # Original texture indices in the V8 material preparation scripts.
        # The draw passes remap the live textures to units 0 through 13.
        self.live = [None]*17

        def load(k,a,mode="f1",linear=False,repeat=False):
            data = np.ascontiguousarray(a)
            dims = (a.shape[1],a.shape[0])
            tex = ctx.texture(dims,1 if a.ndim==2 else a.shape[2],data,dtype=mode,alignment=1)
            tex.repeat_x = tex.repeat_y = repeat
            tex.filter = (gl.LINEAR,gl.LINEAR) if linear else (gl.NEAREST,gl.NEAREST)
            self.live[k] = tex
            return tex

        load(0,self.art,linear=True)
        with np.load(DATA/"brush.npz") as data:
            groups = data["groups"]
            load(2,field(groups,data["nib"]),"f4",linear=True)
            paper,cov,tags,self.protect = texture_masks(self.art,groups,data["hours"])
        load(3,np.random.default_rng(4678).integers(0,256,(512,512,1),dtype=np.uint8),linear=True,repeat=True)
        self.live[4] = ctx.texture((2*W,2*H),4,dtype="f4")
        self.live[5] = ctx.texture((2*W,2*H),4,dtype="f2")
        pre = shader(ctx,"bristles")
        pre["field"].value = 2
        pre["noiseTex"].value = 3
        self.live[2].use(2)
        self.live[3].use(3)
        previous = ctx.framebuffer(self.live[4:6])
        previous.use()
        ctx.vertex_array(pre,[]).render(vertices=3)
        self.fbo = ctx.framebuffer([ctx.texture((W,H),4,dtype="f1")])
        self.fbo.use()
        previous.release()
        pre.release()

        pigment,ids,paths,support = atlas()
        tex = self.live[6] = ctx.texture_array((4800,780,4),4,pigment,dtype="f1",alignment=1)
        tex.filter = (gl.NEAREST,gl.NEAREST)
        load(7,ids,"u1")
        load(8,paths)
        load(9,support)
        del pigment,ids,paths,support
        self.clean = load(10,image(DATA/"loop_ground.png"))
        self.lock = repair_register(self,tags)
        self.lock8 = np.uint8(self.lock)*255
        self.ids = tags[::2,::2].copy()
        paper[24:45,3654:3681] = paper[24:45,3624:3651]
        cov[self.lock] = 0
        self.cov = cov
        load(12,paper)
        load(13,cov)
        load(14,tags,"u1")
        self.live[15] = ctx.texture((W,H),4,dtype="f4")
        self.live[15].filter = (gl.NEAREST,gl.NEAREST)
        load(16,self.lock8,"u1")
        visible_travel(self.live[4],tags,paper,cov)
        self.basepass = shader(ctx,"stroke")
        self.basepass["clock"].write(self.clock.tobytes())
        self.basepass["debug"].value = 0
        self.quad = ctx.vertex_array(self.basepass,[])
        self.back = ctx.framebuffer([ctx.texture((W,H),4,dtype="f2")])
        self.prog = shader(ctx,"marks")
        self.va = ctx.vertex_array(self.prog,[])
        axes = np.zeros((12,4),"f")
        roots = np.array([xy for _,xy,*_ in PINS],"f")
        for _,xy,h,v,*_ in PINS:
            for idx,axis in [(h,0),(v,1)]:
                if not idx:
                    continue
                rect = CARDS[idx-1]["rect"]
                center = xy[axis]
                axes[idx-29] = [center,max(center-rect[axis],3.),max(rect[axis+2]-center,3.),axis]
        self.prog["axes"].write(axes.tobytes())
        self.prog["roots"].write(roots.tobytes())
        remap(self)

    def bind(self):
        # Unit 15 is reserved for ModernGL on older Apple drivers.
        units = [(4,"route"), (5,"relief"), (0,"original"), (None,"ground"),
                 (6,"pigment"), (7,"owners"), (8,"orderMap"), (9,"footprint"),
                 (10,"dryGround"), (12,"paper"), (13,"support"), (14,"ids"),
                 (15,"opposite"), (16,"dial")]
        for unit,(index,name) in enumerate(units):
            tex = self.back.color_attachments[0] if index is None else self.live[index]
            tex.use(unit)
            for program in (self.basepass,self.prog):
                if name in program:
                    program[name].value = unit

    def frame(self,f):
        self.basepass["now"].value = f/TICK_RATE
        self.back.use()
        self.quad.render(vertices=3)
        self.fbo.use()
        self.prog["phase"].write(self.track[f].tobytes())
        self.prog["nuclei"].write(self.dots[f].tobytes())
        self.va.render(vertices=3)
        self.fbo.read_into(self.buf,components=3,alignment=1)
        return np.frombuffer(self.buf,"B").reshape(H,W,3)


from scipy.ndimage import distance_transform_edt
def repair_register(reel,tags):
    corner.fix(reel,tags)
    # Restore flyaway hairs to their own paint stroke before normalizing
    # bristle times. Coordinates below refer to the 3840 x 624 plate.
    region=tags
    changes=[]
    for x0,y0,x1,y1,old,new,reach in (
            (2068.8,564.8,2080.8,568,3,2,9),
            (2420.8,56,2448.8,67.2,7,2,9),
            (3200,140,3300,187,10,11,80),
            (690,252,720,284,7,6,30)):
        sx=np.s_[int(y0*2):int(np.ceil(y1*2)),int(x0*2):int(np.ceil(x1*2))]
        y,x=np.nonzero(region[sx]==old)
        if not len(x):continue
        ys=y+sx[0].start; xs=x+sx[1].start
        ya,xa=int(ys.min()-40),int(xs.min()-40)
        q=np.s_[ya:int(ys.max()+41),xa:int(xs.max()+41)]
        dd,(yy,xx)=distance_transform_edt(region[q]!=new,return_indices=True)
        i,j=ys-ya,xs-xa; near=dd[i,j]<reach
        if np.any(near):
            changes.append((ys[near],xs[near],yy[i,j][near]+ya,xx[i,j][near]+xa))
            region[ys[near],xs[near]]=new
    if changes:
        arr=np.frombuffer(reel.live[4].read(),np.float32).reshape(*tags.shape,4).copy()
        for ys,xs,ya,xa in changes:arr[ys,xs]=arr[ya,xa]
        reel.live[4].write(arr.tobytes())
    # The counter in the left half of the dial has no moving brushwork.
    # Lock all four subpixel samples, as well as the marks inside the dial.
    q=tags.reshape(H,2,W,2)
    protected=np.isin(q,(1,3,14)).any(axis=(1,3))
    yy,xx=np.ogrid[:H,:W]
    protected|=(((xx+.5)*1.25-2368.)/690.)**2+(((yy+.5)*1.25-329.)/274.)**2<1.
    # The thin vertical end of the inner navy stroke is a distinct layer,
    # which stays over the apricot sweep even when the paint disappears.
    protected|=reel.protect==255
    return protected

