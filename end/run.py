"""Render the 1230 closing shot. Run with python -B end/run.py from the project root."""
import math
import time
import cv2 as cv
import moderngl as gl
import numpy as np

from drawing import ASSETS, HERE, NATIVE, SIZE, Drawing, read, reduce_frame, shader

OUTPUT = HERE.parent / 'output' / 'end'
START, ENTRY, CONTACT, HOLD, STOP = 433, 492, 510, 530, 550
GAP = np.array([798., 707.])
SPEED = 1.5
VERTEX = """#version 410 core
void main(){
    vec2 v=vec2((gl_VertexID << 1)&2,gl_VertexID&2);
    gl_Position=vec4(v*2.-1.,0.,1.);
}
"""


def distance(f):
    """R15 optical travel measured in full-size title coordinates."""
    u = 1. + (np.asarray(f, dtype=float) - CONTACT) * SPEED / 26
    phase = u + .20*np.sin(np.pi*u)/np.pi + .065*np.sin(2*np.pi*u)/(2*np.pi)
    return np.exp(np.log(555.) * (phase - 1.))


def impact(frame):
    t = max(0., (frame-CONTACT+.52)/25)
    u = min(1., max(0., (t-.32)/.20))
    damping = 1-u*u*(3-2*u)

    def mode(a, hz, decay, lag=0):
        tau = max(t-lag, 0.)
        return damping*a*math.exp(-decay*tau)*math.sin(tau*2*math.pi*hz)

    y = mode(41,9.75,8.7) + mode(-14,5.4,5.9,.025) + mode(4,11,8,.071)
    x = mode(-23,6.0,6.3,.002) + mode(13.,3.6,5.5,.029) + mode(7,10.2,6,.085)
    return x*.64, y*.64


def title_layers(paper, rest):
    title = read(ASSETS / 'KV_Title.png', alpha=True)
    if rest.shape != (*NATIVE[::-1], 3) or paper.shape != rest.shape or title.shape != (*NATIVE[::-1], 4):
        raise ValueError('Expected full 15360 x 2496 layers and a transparent title.')
    x, y, w, h = cv.boundingRect(title[:, :, 3])
    if (x, y, w, h) != (6820, 322, 1695, 1414):
        raise ValueError('Check the title alpha bounds and remeasure GAP for the new lettering.')
    roi = np.s_[y:y+h, x:x+w]
    ink = title[roi].astype('f')
    ink[:, :, 3] /= 255.
    ink[:, :, :3] *= ink[:, :, 3:]
    test = paper.copy()
    test[roi] = np.rint(test[roi]*(1.-ink[:, :, 3:]) + ink[:, :, :3]).clip(0,255).astype('B')
    if cv.absdiff(test, rest).max() > 1 or ink[699:715, 792:805, 3].max() > .01:
        raise ValueError('Composite or optical path does not match the native lockup.')
    return ink, np.array([NATIVE[0]/2-x, NATIVE[1]/2-y])


class Passage:
    """Integrate the original 127 shutter rays in premultiplied colour."""
    def __init__(self, ctx, ink, lens):
        self.ctx = ctx
        self.lens = lens
        self.pad = 16
        ink[:, :, :3] /= 255
        ink = np.pad(ink, ((self.pad,self.pad),(self.pad,self.pad),(0,0)))
        self.ink = ctx.texture((ink.shape[1], ink.shape[0]), 4, ink.astype('f2'), dtype='f2')
        self.ink.repeat_x = self.ink.repeat_y = False
        self.ink.build_mipmaps()
        self.canvas = ctx.texture(SIZE, 3, alignment=1)
        self.target = ctx.framebuffer([ctx.texture(SIZE, 4)])
        self.shader = ctx.program(vertex_shader=VERTEX, fragment_shader=shader('passage'))
        self.shader['ink'].value = 1
        self.shader['bg'].value = 0
        self.quad = ctx.vertex_array(self.shader, [])
        self.ink.use(1)
        self.canvas.use(0)
        self.target.use()

    def frame(self, bgr, f):
        k = np.arange(127)
        s = 1./float(distance(f))
        width = .29 + .13*s/(s+7.) + .19*s/(s+120.)
        times = f + ((k+.5)/127-.5)*width
        radius = 3.*s*s/(s*s+175.**2)
        angle = k*2.39996323
        jitter = radius*np.sqrt(((k*47)%127+.5)/127)
        rays = np.zeros((127,4), np.float32)
        centers = GAP + distance(times)[:,None]*(self.lens-GAP)
        rays[:, :2] = centers + self.pad + np.stack([np.cos(angle),np.sin(angle)], axis=1)*jitter[:,None]
        rays[:, 2] = distance(times)*4
        self.shader['ray'].write(rays.tobytes())
        self.shader['focus'].value = float(max(np.log2(4./s), 1.48*s*s/(s*s+140.**2)))
        self.canvas.write(bgr, alignment=1)
        self.quad.render(vertices=3)
        result = np.empty_like(bgr)
        self.target.read_into(result, components=3, alignment=1)
        status = self.ctx.error
        if status != 'GL_NO_ERROR':
            raise RuntimeError(status)
        return result


def save(i, bgr):
    if bgr.shape != (*SIZE[::-1], 3) or bgr.dtype != np.uint8:
        raise ValueError(f'Invalid frame dimensions at {i}')
    ok, data = cv.imencode('.png', bgr, [cv.IMWRITE_PNG_COMPRESSION, 1])
    if not ok:
        raise OSError(f'Cannot encode frame {i}')
    tmp = OUTPUT / f'{i}.tmp'
    data.tofile(tmp)
    tmp.replace(OUTPUT / f'{i}.png')


def run():
    begin = time.monotonic()
    cv.setNumThreads(4)
    OUTPUT.mkdir(exist_ok=True, parents=True)
    paper = read(ASSETS / 'kv_NoTitle.png')
    rest = read(ASSETS / '1230晚-kv全屏净版.png')
    ink, lens = title_layers(paper, rest)
    ctx = gl.create_standalone_context(require=410)
    print(ctx.info['GL_RENDERER'], ctx.info['GL_VERSION'], flush=True)
    if ctx.info['GL_MAX_TEXTURE_SIZE'] < NATIVE[0]:
        raise RuntimeError('The native artwork requires at least 15360 pixels per texture axis.')
    model = Drawing(ctx, paper)
    del paper
    plates = {}
    for i in range(START, CONTACT):
        j = i + (520-CONTACT)*(max(0., i-498)/(CONTACT-498))**2
        img = model.frame(j)
        if i < ENTRY:
            save(i, img)
        else:
            plates[i] = img
        if i % 10 == 0:
            print(f'F{i}  {time.monotonic()-begin:.1f}s', flush=True)
    # Reuse texture slots only after all drawing passes have finished.
    slit = Passage(ctx, ink, lens)
    for i, img in plates.items():
        save(i, slit.frame(img, i))
    ctx.release()
    last = reduce_frame(rest)
    for i in range(CONTACT, HOLD):
        dx, dy = impact(CONTACT+(i-CONTACT)*.6)
        mat = np.float64([[1., 0., dx], [0., 1., dy]])
        shifted = cv.warpAffine(rest, mat, NATIVE, flags=cv.INTER_CUBIC, borderMode=cv.BORDER_REFLECT_101)
        save(i, reduce_frame(shifted))
    for i in range(HOLD, STOP):
        save(i, last)
    print(f'F{START}–{STOP-1}  {STOP-START} frames  {time.monotonic()-begin:.1f}s', flush=True)


if __name__ == '__main__':
    run()
