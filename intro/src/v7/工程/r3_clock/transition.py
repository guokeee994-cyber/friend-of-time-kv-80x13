"""V7 R3 clock plate and V6's original pigment-to-paper transition.

Use a callable read_full(i) returning frame i (0..80) of the *unretimed*
expanded source as uint8 BGR, 3840 x 624. Then call
    tr = Transition(read_full)
    bgr = tr.frame(f)                         # f = 0..84
    bgr = tr.frame(f, original=v7_frame_bgr)  # optional decoded centre

The cut at 85 starts the approved insert sequence. Do not feed those
frames through this module. All frame indices are zero-based, at 25 fps.
"""
from pathlib import Path
from importlib.util import spec_from_file_location, module_from_spec
import cv2 as cv
import numpy as np


PROJECT = Path(__file__).resolve().parents[3]
_spec = spec_from_file_location('_clock_v6_noon', PROJECT / 'v6/工程/noon.py')
noon = module_from_spec(_spec)
_spec.loader.exec_module(noon)
W, H, PAD, NOON = noon.W, noon.H, noon.PAD, noon.NOON
END = NOON + 28
SHAPE = (H, W, 3)


class ExpandedLens(noon.Lens):
    """Use the exact lens registration of the existing clock, including
    its 25 fps retiming. Ease displacement on either side of the previous
    gate so sampling is continuous all the way through the new wings.
    """
    def __init__(self, read_full):
        super().__init__()
        self.read_full = read_full
        self.x = np.broadcast_to(np.arange(W, dtype='f'), (H, W))
        self.y = np.broadcast_to(np.arange(H, dtype='f')[:, None], (H, W))
        edge = np.minimum(self.x, W - 1 - self.x)
        # Reproduce the old easing at the inner two joins. Ease back to
        # free motion outside the old gate and keep sampling in bounds.
        self.wx = noon.ss(0., noon.SW * .095, np.abs(edge - PAD))
        self.wx *= noon.ss(0., 64., edge)
        self.wy = noon.ss(0., H * .18, np.minimum(self.y, H - 1 - self.y))
        self.memo = None

    def sample(self, k, t):
        if k <= 0:
            return NOON + k, 0.
        j = int(np.argmin(np.abs(self.phase - (t - 2.))))
        return 60 + j, float(t - 2. - self.phase[j])

    def at(self, k, t):
        src, dt = self.sample(k, t)
        if self.last != src:
            frame = self.read_full(src)
            if not isinstance(frame, np.ndarray) or frame.shape != SHAPE or frame.dtype != np.uint8:
                raise ValueError(f'Frame {src}: read_full must return uint8 BGR {SHAPE}')
            self.memo = np.ascontiguousarray(frame)
            self.last = src
        if abs(dt) < .004:
            return self.memo.astype('f')
        M = noon.F(self.pose(-dt))
        x, y = self.x, self.y
        z = M[2, 0] * x + M[2, 1] * y + M[2, 2]
        dx = (M[0, 0] * x + M[0, 1] * y + M[0, 2]) / z - x
        dy = (M[1, 0] * x + M[1, 1] * y + M[1, 2]) / z - y
        mx, my = x + dx*self.wx, y + dy*self.wy
        # Match the centre's subpixel rounding to the prior V6 render.
        centre = np.s_[:, PAD:W-PAD]
        mx[centre] = np.rint((self.sx + dx[centre]*self.ex)*32.)/32. + PAD
        my[centre] = self.sy + dy[centre]*self.ey
        return cv.remap(self.memo, mx, my, cv.INTER_CUBIC,
                        borderMode=cv.BORDER_REPLICATE).astype('f')


class Transition(noon.Shot):
    """Original V6 shot with the expanded underlying lens plate.

    'original' is optional. It is used only for a packet-derived V7 centre,
    avoiding the old black matte's chroma bleed in the first few columns.
    The cleaner option for rendering is to supply original-resolution
    source pixels in the centre of read_full and omit 'original'.
    """
    def __init__(self, read_full):
        # Do not call plate() or regenerate any of the old V6 caches.
        self.cam = ExpandedLens(read_full)
        self.dye = noon.Brush()
        self.wet = noon.Bloom()
        self.start = 11
        self.wet.prepare(self.cam.pose(self.cam.glide(14, False)))
        self.ramp = noon.ss(3., 32., np.arange(32, dtype='f'))[None, :, None]

    def source_index(self, f):
        if not 0 <= f < END:
            raise IndexError(f)
        k = f - NOON
        return self.cam.sample(k, self.cam.glide(k, False))[0]

    def frame(self, f, original=None):
        if not 0 <= f < END:
            raise IndexError(f)
        a = super().frame(f - NOON)
        if original is None:
            return a
        if original.shape != SHAPE or original.dtype != np.uint8:
            raise ValueError(f'original must be a uint8 BGR frame, {SHAPE}')
        n = self.ramp.shape[1]
        a[:, PAD+n:W-PAD-n] = original[:, PAD+n:W-PAD-n]
        for x, w in ((PAD, self.ramp), (W-PAD-n, self.ramp[:, ::-1])):
            sl = np.s_[:, x:x+n]
            a[sl] = np.rint(a[sl]*(1.-w) + original[sl]*w).astype(np.uint8)
        return a
