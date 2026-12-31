"""V7 R15 drawing pass. Native coordinates, 1230 evening line registration."""
from pathlib import Path

import cv2 as cv
import moderngl as gl
import numpy as np
from scipy.ndimage import distance_transform_edt

HERE = Path(__file__).resolve().parent
DATA = HERE / 'data'
ASSETS = HERE.parent / 'assets'
NATIVE = (15360, 2496)
SIZE = (3840, 624)
VERTEX = """#version 410 core
out vec2 uv;
void main(){
    uv=vec2(gl_VertexID==1?2.:0.,gl_VertexID==2?2.:0.);
    gl_Position=vec4(2.*uv-1.,0.,1.);
}
"""
# Start, finish and wet edge duration on the paper clock (global frame - 146).
TIMES = {
    22: (198,248,2.5), 23: (242,294,2.8), 24: (267,320,2.7),
    25: (261,306,2.6), 26: (166,196,2.0), 27: (235,300,2.4),
    2: (291,329,3.3), 5: (297,334,3.3), 1: (301,340,3.8), 7: (310,344,3.6),
    3: (312,348,3.5), 6: (316,353,3.5), 4: (325,354,3.6),
    8: (340,369,4.), 9: (345,374,4.),
}


def read(path, alpha=False):
    image = cv.imdecode(np.fromfile(path, np.uint8), -1 if alpha else cv.IMREAD_COLOR)
    if image is None:
        raise OSError(path)
    return image


def shader(name):
    return (HERE / 'shaders' / (name + '.glsl')).read_text(encoding='utf8')


def reduce_frame(image):
    return cv.resize(image, SIZE, interpolation=cv.INTER_AREA)


def scale(k):
    return 1. + .17 * max(0., (374 - k) / 87.) ** 1.55


def field(maps):
    """Apply V7 writing order at the new coordinates of the lower left pins."""
    buf = np.zeros((780, 4800, 2), 'f')
    for kind in ('line', 'chip'):
        tags = maps[kind + '_tag']
        order = maps[kind + '_order']
        for num in np.unique(tags):
            if num not in TIMES:
                continue
            start, stop, feather = TIMES[num]
            yy, xx = np.nonzero(tags == num)
            u = order[yy, xx]
            if num in (8, 9):
                u = np.clip((u - .025) / .875, 0, 1)
            u = u + .052 * np.sin(2. * np.pi * u)
            if num == 3:
                # The new orange pin sits below the pen. The cross stroke and
                # descending line retain their own paths through both pins.
                hue = (xx >= 1470) & (xx <= 1504) & (yy >= 552) & (u > .55)
                line = (xx >= 1505) | (yy < 551) | (yy > 635)
                cross = (~line) & (~hue) & ((xx < 1418) | (xx >= 1465)) & (yy >= 610)
                dx = np.where(cross, 0, -12)
                dy = np.where(line, np.rint(6.2 + (yy-434)*.037), np.where(hue,85,20)).astype('i')
                xx, yy = xx + dx, yy + dy
            if num == 26:
                yy = yy + 25
            take = (yy >= 0) & (yy < 780) & (xx >= 0) & (xx < 4800)
            buf[yy[take], xx[take], 0] = start + (stop-start-feather) * u[take]
            buf[yy[take], xx[take], 1] = feather
    idx = distance_transform_edt(buf[:, :, 0] == 0, return_distances=False, return_indices=True)
    return buf[tuple(idx)].astype('f')


class Drawing:
    """Render the native sheet and optical pullback before downsampling."""
    def __init__(self, ctx, paper):
        self.ctx = ctx
        self.resources = []
        self.wet, self.wet_quad = self.program('wet')
        self.wet['isPlate'].value = 1
        self.wet['jitter'].value = (0., 0.)
        self.resolve, self.resolve_quad = self.program('resolve')
        self.project, self.camera_quad = self.program('dolly')
        self.project['sheet'].value = 10

        # Sparse replacement pixels only where linework hides the paper.
        hidden = read(DATA / 'hidden.png', alpha=True)
        clean = paper.copy()
        cv.copyTo(np.ascontiguousarray(hidden[:, :, :3]), hidden[:, :, 3], clean)
        del hidden
        self.bind(0, cv.cvtColor(clean, cv.COLOR_BGR2RGB), mip=True)
        del clean
        self.bind(2, cv.cvtColor(read(DATA / 'paper.png'), cv.COLOR_BGR2RGB), mip=True, repeat=True)
        with np.load(DATA / 'timing.npz', allow_pickle=False) as maps:
            self.bind(3, maps['nib'], fmt='f2')
            self.bind(12, field(maps), fmt='f4')
        noise = np.random.default_rng(4678).integers(0, 256, (512, 512, 1), dtype=np.uint8)
        self.bind(4, noise, repeat=True)
        self.bind(11, cv.cvtColor(paper, cv.COLOR_BGR2RGB))
        for name, unit in [('painted', 0), ('paper', 2), ('times', 3), ('noiseTex', 4)]:
            self.wet[name].value = unit
        for name, unit in [('ground', 0), ('nativeArt', 11), ('contact', 12), ('wet', 13)]:
            self.resolve[name].value = unit
        self.front = self.framebuffer()
        self.front.color_attachments[0].use(13)
        self.base = self.framebuffer()
        self.horizontal = self.framebuffer('f2')
        self.screen = self.framebuffer()
        self.check()

    def check(self):
        status = self.ctx.error
        if status != 'GL_NO_ERROR':
            raise RuntimeError(status)

    def bind(self, unit, array, fmt='f1', mip=False, repeat=False):
        h, w, channels = array.shape
        tex = self.ctx.texture((w, h), channels, np.ascontiguousarray(array), alignment=1, dtype=fmt)
        tex.repeat_x = tex.repeat_y = repeat
        if mip:
            tex.build_mipmaps()
            tex.filter = (gl.LINEAR_MIPMAP_LINEAR, gl.LINEAR)
            tex.anisotropy = 4.
        else:
            tex.filter = (gl.LINEAR, gl.LINEAR)
        self.resources.append(tex)
        tex.use(unit)

    def program(self, name):
        prog = self.ctx.program(vertex_shader=VERTEX, fragment_shader=shader(name))
        return prog, self.ctx.vertex_array(prog, [])

    def framebuffer(self, fmt='f1'):
        tex = self.ctx.texture(NATIVE, 4, dtype=fmt)
        tex.repeat_x = tex.repeat_y = False
        return self.ctx.framebuffer([tex])

    def frame(self, f):
        k = f - 146
        if k < 315:
            self.front.use()
            self.wet['clockT'].value = float(k)
            self.wet_quad.render(vertices=3)
        self.base.use()
        self.resolve['frame'].value = float(k)
        self.resolve_quad.render(vertices=3)
        self.project['invScale'].value = tuple(1./scale(k+i*.19*np.sqrt(.6)) for i in (-1,0,1))
        for src, dst, axis in ((self.base, self.horizontal, (1,0)), (self.horizontal, self.screen, (0,1))):
            dst.use()
            src.color_attachments[0].use(10)
            self.project['axis'].value = axis
            self.camera_quad.render(vertices=3)
        bgr = np.empty((*NATIVE[::-1], 3), np.uint8)
        self.screen.read_into(bgr, components=3, alignment=1)
        self.check()
        return reduce_frame(bgr)
