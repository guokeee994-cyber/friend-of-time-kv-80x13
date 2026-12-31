"""Reconnect the blue dry-brush tip in the right wing of the 80:13 plate."""
from pathlib import Path

import numpy as np


def fix(reel, tags):
    """Run immediately after texture_masks, before upload and visible_travel.

    The old atlas divided an exposed diagonal brush along a horizontal
    Voronoi cell. Rebuild both bristle coordinates in that cell and extend
    the stroke time beyond the original path cap before normalization.
    The master texture and the coloured pin's own alpha stay unchanged.
    """
    from renderer import VERT

    # All brush-space data use the supersampled (7680 x 1248) register.
    assert tags.shape == (1248, 7680) and reel.live[2].size == (7680, 1248)
    ctx = reel.ctx
    atlas, noise, route, relief = reel.live[2:6]
    x0, y0 = 3650*2, 75*2
    w, h = 7680-x0, 250*2-y0
    viewport = (x0, y0, w, h)
    old_fbo = ctx.fbo
    old_view = ctx.viewport
    field_fb = ctx.framebuffer([atlas])
    buf = field_fb.read(viewport=viewport, components=4, dtype='f4', alignment=1)
    field_fb.release()
    field = np.frombuffer(buf, dtype='f4').reshape(h,w,4).copy()
    region = tags[y0:y0+h, x0:x0+w]
    y,x = np.mgrid[y0:y0+h, x0:x0+w].astype('f8') * .5
    # Fit a tangent-continuous field to the nearest full-width rows of
    # uncut blue fibres. Keep the tangent past the source path endpoint.
    u, v = (x-3740.)/100., (y-120.)/100.
    basis = np.stack([u*0.+1., u, v, u*u, u*v, v*v], axis=-1)
    good = (region == 12) & (y < 143.) & (field[...,0] < 29.15)
    coeff = np.linalg.lstsq(basis[good], field[good,:2], rcond=None)[0]
    # Use a linear continuation in the normal direction after 145 px.
    # This avoids folding long fibres over the lower edge of the stroke.
    basis[...,5] -= np.maximum(v-.25,0.)**2
    continuation = basis @ coeff
    age = np.clip((y-109.)/34.,0.,1.)
    side = np.clip((x-3650.)/33.,0.,1.)
    blend = age*age*(3.-2.*age)*side*side*(3.-2.*side)
    reassign = (region == 10) & (x >= 3670.) & (y >= 144.)
    blend[reassign] = 1.
    region[reassign] = 12
    field[...,:2] += ((continuation-field[...,:2])*blend[...,None]).astype('f4')
    field[reassign,2:] = np.median(field[good,2:],axis=0)
    atlas.write(field, viewport=viewport, alignment=1)

    # Bristles must keep their full travel until the loop remaps visible
    # pigment to 0..1. Recompute only this corner, leaving the other paths
    # and all high-frequency relief elsewhere bit-identical.
    src = (Path(__file__).resolve().parent / 'shaders/bristles.glsl').read_text('utf8')
    assert '29.64' in src
    program = ctx.program(vertex_shader=VERT,
                          fragment_shader=src.replace('29.64', '35.0'))
    program["field"].value = 2
    program["noiseTex"].value = 3
    quad = ctx.vertex_array(program, [])
    fb = ctx.framebuffer([route,relief])
    try:
        atlas.use(2)
        noise.use(3)
        fb.use()
        ctx.viewport = viewport
        quad.render(vertices=3)
    finally:
        old_fbo.use()
        ctx.viewport = old_view
        fb.release()
        quad.release()
        program.release()
    route.use(4)
    relief.use(5)
