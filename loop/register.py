"""Map supersampled bristles onto the evening update, keeping the title fixed."""
import cv2 as cv
import numpy as np
import json
from scipy.ndimage import distance_transform_edt
from materials import W,H,DATA,ART,image,overlap

def remap(model):
    y,x=np.mgrid[:H,:W].astype('f')
    xy=np.dstack((x,y))
    with np.load(DATA/'register.npz') as archive:
        uv=archive['uv']
    assert uv.shape==(H,W,2) and np.isfinite(uv).all()
    def transform(a,l=cv.INTER_NEAREST):
        return cv.remap(a,uv,None,l,borderMode=cv.BORDER_REPLICATE)
    # Remap the doubled brush-space control fields independently of the line register.
    u2=cv.resize((uv-xy)*2,(W*2,H*2),interpolation=cv.INTER_NEAREST)
    u2[:,:,0]+=np.arange(W*2,dtype='f')[None,:]
    u2[:,:,1]+=np.arange(H*2,dtype='f')[:,None]
    def super_sample(a,l=cv.INTER_NEAREST):
        return cv.remap(a,u2,None,l,borderMode=cv.BORDER_REPLICATE)
    # Shape the inner border: the new artwork carries a longer vermilion sweep,
    # while the small blue edge belongs to the stationary dial.
    src=model.ids
    src2=cv.remap(src,uv,None,cv.INTER_NEAREST)
    B,G,T=cv.split(model.art.astype('f'))
    cool=B-T>4
    crown=np.interp(x,[1400,1450,1510,1590,1685,1820,2100],[139,111,88,63,43,28,21])
    fixed=(x>1395)&(x<1830)&(y>crown)&(y<201)
    warmtip=(x>1347)&(x<1740)&(y>419)&(y<601)&(T-B>42)
    reset=(x>1430)&(x<2130)&(y<crown-1)&cool
    for group,mask in [(2,reset),(4,warmtip)]:
        _,(fy,fx)=distance_transform_edt(src!=group,return_indices=True)
        yi,xi=np.where(mask&(src2!=group))
        uv[yi,xi]=np.stack([fx[yi,xi],fy[yi,xi]],axis=1)
        for a in (0,1):
            for b in (0,1):
                u2[yi*2+a,xi*2+b]=uv[yi,xi]*2+[b,a]
    old=np.frombuffer(model.live[-3].read(),np.uint8).reshape(H*2,W*2)
    tags=super_sample(old)
    # Keep all four bristle samples inside their own family on a shifted edge.
    for ident,mask in [(4,warmtip),(2,reset)]:
        q=tags.reshape(H,2,W,2)
        yy,xx=np.where(mask&(q!=ident).any((1,3)))
        _,(iy,ix)=distance_transform_edt(cv.erode(np.uint8(src==ident),np.ones((5,5),np.uint8))==0,return_indices=True)
        for a in (0,1):
            for b in (0,1):
                Y=2*yy+a;X=2*xx+b
                ix0=ix[yy,xx];iy0=iy[yy,xx]
                u2[Y,X]=np.stack([ix0*2,iy0*2],axis=1)
                tags[Y,X]=ident
    for i,t in [(4,'f4'),(5,'f2')]:
        tex=model.live[i]
        z=np.frombuffer(tex.read(),t).reshape(H*2,W*2,4)
        a=super_sample(z.view('u2') if i==5 else z)
        tex.write(a)
    model.live[-3].write(tags)
    model.live[-2].write(overlap(tags))
    model.ids=tags[::2,::2].copy()
    clean=image(DATA/'loop_ground.png')
    model.clean.write(clean)
    lock=transform(model.lock8)
    cov=transform(model.cov,cv.INTER_LINEAR)
    # No ringing at the title. Its antialiasing is integrated from the new full-size artwork.
    restore=warmtip|reset
    lock[restore]=0
    lock[fixed]=255
    lock[(x>=1344)&(x<=1347)&(y>425)&cool]=255
    lock[450:600,1344:1347]=255
    cov[restore]=255
    lock[80:435,1704:2129]=255
    for x0,y0,w,h in json.loads((DATA/'hours.json').read_text('utf8')):
        lock[y0-2:y0+h+2,x0-2:x0+w+2]=255
    cov[lock>0]=0
    model.cov=cov;model.lock8=lock;model.lock=lock!=0
    model.live[-4].write(cov);model.live[-1].write(lock)
    dst=image(ART/'1230晚-kv全屏净版.png')
    assert np.array_equal(cv.absdiff(dst,model.art)[lock==0],np.zeros_like(dst[lock==0]))
    model.live[0].write(dst);model.art=dst
    model.bind()
    assert model.ctx.error=='GL_NO_ERROR'
    return model
