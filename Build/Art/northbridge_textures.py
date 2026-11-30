"""Prepare the bridge's surface, branch alpha and Slate falloffs from the project's source paintings."""
from pathlib import Path
from PIL import Image, ImageOps, ImageFilter, ImageEnhance
import numpy as np
root=Path(__file__).resolve().parents[2]
source=root/"Build"/"Art"/"Sources"
out=root/"Saved"/"SourceArt"/"BridgeWorkshop"
out.mkdir(parents=True,exist_ok=True)
art=Image.open(source/"Places.png").convert("RGB")
# Small sprays have interior holes and a distinct stem. Each is mapped to its own folded branch tips.
sprig=art.crop((113,15,535,170))
rgb=np.asarray(sprig,dtype=float)/255
coverage=np.clip((1-rgb.min(axis=2))/.32,0,1)
yy,xx=np.mgrid[-1:1:complex(0,sprig.height),-1:1:complex(0,sprig.width)]
coverage*=np.clip((1-np.abs(xx))/.22,0,1)*np.clip((1-np.abs(yy))/.37,0,1)*np.clip((1.16-xx**2-yy**2)*3.2,0,1)
color=np.clip((rgb-(1-coverage[:,:,None]))/np.maximum(coverage[:,:,None],.012),0,1)
color[coverage<.008]=(.37,.10,.045)
Image.fromarray((np.dstack((color,coverage))*255).astype("uint8")).resize((512,192),Image.Resampling.LANCZOS).save(out/"T_MapleSpray.png")
# Steel is rolled sheet with oxide and rivets. Use the unchequered panel painting.
atlas=Image.open(source/"SurfaceAtlas.png").convert("RGB")
n=atlas.width//2
metal=ImageOps.grayscale(atlas.crop((0,n,n,n*2)))
metal=ImageEnhance.Contrast(metal).enhance(.67)
ImageOps.colorize(metal,(18,27,36),(113,135,150)).resize((512,512)).save(out/"T_RolledSteel.png")
detail=Image.open(source/"BridgeDetails.png").convert("RGB")
h=detail.width//2
def crop(name,box,size):
    detail.crop(tuple(int(x*h) for x in box)).resize(size,Image.Resampling.LANCZOS).save(out/(name+".png"))
crop("T_Karst",(.014,1.015,.986,1.988),(768,768))
crop("T_PumpBay",(.012,.013,.987,.988),(768,768))
crop("T_ElmFace",(1.012,.016,1.99,.983),(640,640))
crop("T_ElmFrieze",(1.096,.065,1.88,.213),(768,160))
crop("T_RiverCarving",(1.138,1.41,1.893,1.78),(640,320))
# A wrapping bark scan is synthesized in cylindrical coordinates. The grain follows
# the root, so neither a UV seam nor a repeated sheet border cuts across the limb.
from scipy.ndimage import gaussian_filter, map_coordinates
grain_rng=np.random.default_rng(4863)
bh,bw=1024,512
by,bx=np.indices((bh,bw),dtype=float)
def bark_noise(scale_y,scale_x):
    f=gaussian_filter(grain_rng.standard_normal((bh,bw)),(scale_y,scale_x),mode="wrap")
    return f/max(float(f.std()),.00001)
bend=bark_noise(42,18)*13+bark_noise(17,8)*3
def wound(field):
    return map_coordinates(field,[by,bx+bend],mode="grid-wrap",order=1)
plates=wound(bark_noise(28,3.3))
fine=wound(bark_noise(8,1.1))
large=wound(bark_noise(44,12))
grooves=np.exp(-(plates*.96+large*.22)**2/.069)
split=np.exp(-(fine+large*.29)**2/.042)
raised=np.maximum(0,np.roll(grooves,2,axis=1)-grooves)
soft=gaussian_filter(grain_rng.standard_normal((bh,bw)),(.48,.48),mode="wrap")*6
l=np.clip(90+large*9+fine*5+raised*16-grooves*40-split*11+soft,29,137)
lichen=np.clip((wound(bark_noise(20,12))-.92)*.46,0,.72)
wood=np.stack((l*1.08+7,l*.91+5,l*.66+8),axis=2)
wood=wood*(1-lichen[:,:,None])+np.stack((l*.89+7,l*.96+7,l*.49+5),axis=2)*lichen[:,:,None]
Image.fromarray(np.uint8(np.clip(wood,0,255))).save(out/"T_RootBark.png")
for name,dim in [("EdgeFeather",512),("SoftPoint",64)]:
    axis=(np.arange(dim)+.5)*2/dim-1
    x,y=np.meshgrid(axis,axis)
    if name=="EdgeFeather":
        radius=(abs(x)**3.2+abs(y)**3.2)**(1/3.2)
        t=np.clip((radius-.52)/.63,0,1);a=t*t*(3-2*t)
    else:
        t=np.clip((1-np.hypot(x,y))/.54,0,1);a=t*t*(3-2*t)
    im=np.ones((dim,dim,4),dtype=np.uint8)*255
    im[:,:,3]=(255*a).astype("uint8")
    Image.fromarray(im).save(out/("T_"+name+".png"))
