"""Backport the KV raster passes from GLSL 430 to Core 410 on Apple GL.

Import this module once before creating the ModernGL context. Layout locations
for vertex attributes stay intact. Sampler numbers are bound explicitly per
program after link, with no change to texture coordinates or colour math.
"""
from __future__ import annotations
import re
import moderngl as gl

_VERSION = re.compile(r'(?m)^(\s*)#version\s+(?:420|430|440|450)(?:\s+core)?[ \t]*$')
_SAMPLER = re.compile(r'layout\s*\(\s*binding\s*=\s*(\d+)\s*\)\s*(uniform\s+[ui]?sampler\w+\s+(\w+)\s*;)')
def convert(src,units):
    if not isinstance(src,str): return src
    def bind(m):
        name=m.group(3)
        unit=int(m.group(1))
        if units.setdefault(name,unit)!=unit: raise ValueError(name)
        return m.group(2)
    return _SAMPLER.sub(bind,_VERSION.sub(r'\1#version 410 core',src.replace('\r\n','\n')))

def install():
    if getattr(gl,'_kv_41',False): return
    make=gl.create_standalone_context
    orig=gl.Context.program
    def standalone(**kw):
        kw['require']=410
        c=make(**kw)
        if c.version_code<410: raise RuntimeError(c.info["GL_VERSION"])
        return c
    def program(self,*args,**kwargs):
        slots={}
        a=[convert(v,slots) if i<5 else v for i,v in enumerate(args)]
        k={name:convert(value,slots) if name.endswith('_shader') else value for name,value in kwargs.items()}
        prog=orig(self,*a,**k)
        for name,unit in slots.items():
            if name in prog: prog[name].value=unit
        return prog
    gl.Context.program=program
    gl.create_standalone_context=standalone
    gl._kv_41=True
install()
if __name__=='__main__':
    c=gl.create_standalone_context(require=430)
    print(c.version_code,c.info["GL_RENDERER"],c.info["GL_VERSION"],c.info['GL_MAX_TEXTURE_IMAGE_UNITS'])
    p=c.program(vertex_shader="""#version 430
    void main(){gl_Position=vec4(gl_VertexID==1?3.:-1.,gl_VertexID==2?3.:-1.,0.,1.);}""",
        fragment_shader="""#version 430
    layout(binding=9) uniform sampler2D ink;
    out vec4 col;
    void main(){col=texelFetch(ink,ivec2(0),0);}""")
    tex=c.texture((1,1),4,b'\x65\x43\x21\xff')
    dest=c.simple_framebuffer((8,8),components=4)
    tex.use(9); dest.use()
    c.vertex_array(p,[]).render(vertices=3)
    assert dest.read(components=4)==b'\x65\x43\x21\xff'*64
    assert c.error=='GL_NO_ERROR'
    print('4.1 sampler transfer verified')
