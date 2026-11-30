"""Bake the far cheek and flank from their anatomical counterparts in the signed spring-lizard painting."""
import json
from pathlib import Path
import cv2
import numpy as np
from PIL import Image
from scipy import ndimage
from concept_projection import project,raster

root=Path(__file__).resolve().parents[2]
source=root/"Saved/SculptSource"
folder=source/"SteamLizard"


def bake():
    raw=np.array(Image.open(root/"ExternalArt/ConceptArt/NorthBridge/ModelInputs/SteamLizard.png").convert("RGBA"))
    rgb=raw[:,:,:3].astype(np.float32)/255
    alpha=raw[:,:,3]>127;H,W=alpha.shape
    pad=ndimage.distance_transform_edt(~alpha,return_indices=True,return_distances=False)
    rgb[~alpha]=rgb[pad[0,~alpha],pad[1,~alpha]]
    data=np.load(folder/"SurfaceMesh.npz");original=data["vertices"];uv=data["uv"];F=data["faces"].astype(np.int32)
    posed=np.load(folder/"AuthorMesh.npz");bind=posed["vertices"];normal=posed["normals"]
    cam=json.loads((source/"SteamLizard_camera.json").read_text())
    facing=np.array(cam["axes"])[2]
    projection=project(original,cam)
    ref_ids,zbuffer,ref_bary=raster(projection,F,W,H)
    atlas=2048
    attr=np.column_stack((uv[:,0]*atlas,(1-uv[:,1])*atlas,np.zeros(len(uv)))).astype(np.float32)
    ids,_,bary=raster(attr,F,atlas,atlas)
    low=bind.min(0);high=bind.max(0);density=450
    def profile(p):
        return np.column_stack(((p[:,0]-low[0])*density+2,(high[2]-p[:,2])*density+2,p[:,1])).astype(np.float32)
    screen=profile(bind);sx,sy=np.ceil(screen[:,:2].max(0)).astype(int)+3
    si,front,_=raster(screen,F,sx,sy);screen[:,2]*=-1
    _,back,_=raster(screen,F,sx,sy)
    extend=ndimage.distance_transform_edt(si<0,return_indices=True,return_distances=False)
    front=front[extend[0],extend[1]];back=-back[extend[0],extend[1]]
    to_original=np.linalg.lstsq(np.column_stack((bind,np.ones(len(bind)))),original,rcond=None)[0]
    eye_y,eye_x=int(.284*H),int(.15*W)
    eye_face=ref_ids[eye_y,eye_x];eye_b=ref_bary[eye_y,eye_x]
    eye=np.append(eye_b,1-eye_b.sum())@bind[F[eye_face]]
    old=np.asarray(Image.open(folder/"SteamLizard_BaseColor.png").convert("RGB")).copy()
    output=old.copy();used=ids>=0;ys,xs=np.nonzero(used)
    def lookup(p):
        px=project(p,cam)
        x=np.clip(px[:,0].astype(int),0,W-1);y=np.clip(px[:,1].astype(int),0,H-1)
        return rgb[y,x],np.clip(1-np.abs(zbuffer[y,x]-px[:,2])/.069,0,1)*alpha[y,x]
    for k in range(0,len(xs),110000):
        y,x=ys[k:k+110000],xs[k:k+110000]
        faces=F[ids[y,x]]
        b=bary[y,x];b=np.column_stack((b,1-b.sum(axis=1)))
        def point(field):return np.einsum("nij,ni->nj",field[faces],b)
        p=point(bind);orig=point(original);n=point(normal);nr=point(data["normals"])
        sc=profile(p);ix=np.clip(sc[:,0].astype(int),0,sx-1);iy=np.clip(sc[:,1].astype(int),0,sy-1)
        positive=front[iy,ix];negative=back[iy,ix]
        # Looking across each x/z section reproduces the cheeks, brow, jawline and shoulder scales on the far flank.
        donor=p.copy();donor[:,1]=positive
        art,visible=lookup(orig);far,valid=lookup(donor@to_original[:3]+to_original[3])
        visible*=np.clip((nr@facing+.16)*1.74,0,1)
        lateral=(p[:,1]-negative)/np.maximum(.025,positive-negative)
        blend=np.clip((.78-lateral)*2.7,0,1)
        frontweight=np.minimum(1,visible*(1-.85*blend))
        farweight=np.minimum(1-frontweight,valid*np.maximum(blend,.55*np.abs(n[:,1])))
        # Overlapping legs and the curling tail self-occlude. Fill these with fine ventral scale detail,
        # sampled in continuous 3D skin coordinates instead of stretching a distant limb across the face.
        t=p[:,0]*5.9+p[:,2]*1.3;s=p[:,2]*7+p[:,1]*3.3
        flip=lambda a:1-np.abs(2*(a*.5-np.floor(a*.5))-1)
        pu=.186+.040*flip(t);pv=.625+.079*flip(s)
        scales=rgb[(pv*H).astype(int),(pu*W).astype(int)]
        variation=(scales-scales.mean(axis=1,keepdims=True)*.34)*.44
        top=np.clip((p[:,2]-.18)*1.5+.19*n[:,2],0,1)
        main=np.array([.61,.410,.288])+(np.array([.54,.415,.410])-np.array([.61,.410,.288]))*top[:,None]
        fill=np.clip(main+variation-.155,0,1)
        remaining=1-frontweight-farweight
        pigment=art*frontweight[:,None]+far*farweight[:,None]+fill*remaining[:,None]
        # Give the iris on both sides the registered eye detail, with eyelid skin around its rim.
        ex=(p[:,0]-eye[0])/.067;ez=(p[:,2]-eye[2])/.039
        iris=np.clip((1.23-ex*ex-ez*ez)*3.1,0,1)*np.clip(np.abs(n[:,1])*2,0,1)
        eu=np.clip((.150-ex*.014)*W,0,W-1).astype(int);ev=np.clip((.284-ez*.021)*H,0,H-1).astype(int)
        pigment=pigment*(1-iris[:,None])+rgb[ev,eu]*iris[:,None]
        output[y,x]=np.uint8(np.clip(pigment*.984,0,1)*255+.5)
    edge=ndimage.distance_transform_edt(~used,return_indices=True,return_distances=False)
    output[~used]=output[edge[0,~used],edge[1,~used]]
    Image.fromarray(output).save(folder/"SteamLizard_BaseColor.png")
    print("LIZARD_PIGMENT",len(xs),"texels; two homologous flanks; registered eye centre",np.round(eye,3))


if __name__=="__main__":bake()
