"""Bake the approved art and high-poly relief to proper image maps on the game topology."""
import argparse
import json
from pathlib import Path
import cv2
import fast_simplification
import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.spatial import cKDTree
import trimesh
import xatlas
from concept_projection import project, raster, register


root=Path(__file__).resolve().parents[2]
work=root/"Saved/SculptSource"
source=root/"ExternalArt/ConceptArt/NorthBridge/ModelInputs"
counts={"WeldSpider":68000,"SteamLizard":82000,"BareLeftHand":60000,"GnarledTree":82000}


def unit(v):
    return v/np.maximum(1.e-7,np.linalg.norm(v,axis=-1,keepdims=True))


def regularize(mesh,count):
    if len(mesh.faces)<=count:return mesh.copy()
    v,f=fast_simplification.simplify(np.asarray(mesh.vertices,dtype=np.float64),
                                     np.asarray(mesh.faces,dtype=np.int32),target_count=count,agg=6)
    return trimesh.Trimesh(v,f,process=False)


def bilateral(points):
    mean=points.mean(0);centered=points-mean
    tree=cKDTree(points)
    dirs=[q for q in np.linalg.eigh(np.cov(centered.T))[1].T if abs(q[1])<.7]
    for ang in np.linspace(0,np.pi,49,endpoint=False):dirs.append(np.array([np.cos(ang),0,np.sin(ang)]))
    sample=points[::5];best=(float("inf"),None,None)
    for direction in dirs:
        for off in (-.027,0,.027):
            origin=mean+direction*off
            mirror=sample-2*((sample-origin)@direction)[:,None]*direction
            dist=tree.query(mirror,workers=1)[0]
            score=np.quantile(dist,.72)
            if score<best[0]:best=(score,direction,origin)
    return best[1],best[2],float(best[0])


def camera_and_reference(name,high):
    original=np.array(Image.open(source/(name+".png")).convert("RGBA"))
    alpha=original[:,:,3]
    coarse=regularize(high,5400)
    points=high.sample(22000,seed=271)
    camera=register(coarse.vertices,coarse.faces,points,alpha)
    proj=project(high.vertices,camera)
    sh=.60
    small=proj.copy();small[:,:2]*=sh
    hh,ww=alpha.shape
    ids,_,_=raster(small,np.ascontiguousarray(high.faces,np.int32),int(ww*sh),int(hh*sh))
    hit=ids>=0
    axis=np.array(camera["axes"])
    rgb=np.full((*ids.shape,3),45,np.uint8)
    normals=np.asarray(high.face_normals)[ids[hit]]
    intensity=np.clip(.35+.55*np.maximum(0,normals@(axis[0]*-.36+axis[1]*.55+axis[2]*.66)),0,1)
    rgb[hit]=(np.array([187,178,165])*intensity[:,None]).astype(np.uint8)
    compare=np.concatenate([cv2.resize(original[:,:,:3],(rgb.shape[1],rgb.shape[0])),rgb],axis=1)
    Image.fromarray(compare).resize((1240,round(1240*compare.shape[0]/compare.shape[1]))).save(work/(name+"_registration.jpg"))
    (work/(name+"_camera.json")).write_text(json.dumps(camera,indent=2))
    print("REGISTERED",name,round(camera["silhouette_iou"],4),flush=True)
    return camera,original,points


def paint(name):
    out=work/name;out.mkdir(parents=True,exist_ok=True)
    high=trimesh.load_mesh(work/(name+".ply"),process=True)
    if high.volume<0:high.invert()
    camera,orig,samples=camera_and_reference(name,high)
    ax=np.array(camera["axes"],np.float32)
    side,centre,symmetry=bilateral(samples)
    print("SYMMETRY",np.round(side,3),round(symmetry,4),flush=True)
    low=regularize(high,counts[name])
    verts=np.asarray(low.vertices,dtype=np.float32);faces=np.asarray(low.faces,dtype=np.int32)
    nf=np.ascontiguousarray(low.vertex_normals,dtype=np.float32)
    atlas=xatlas.Atlas();atlas.add_mesh(verts,faces,nf)
    packing=xatlas.PackOptions();packing.resolution=2048;packing.padding=6;packing.rotate_charts=True
    charts=xatlas.ChartOptions();charts.max_iterations=1
    atlas.generate(chart_options=charts,pack_options=packing)
    mapping,idx,uv=atlas[0]
    V=verts[mapping];N=nf[mapping];F=idx.astype(np.int32)
    S=2048;atlaspos=np.column_stack((uv[:,0]*S,(1-uv[:,1])*S,np.zeros(len(uv),np.float32))).astype(np.float32)
    ids,_,bary=raster(atlaspos,F,S,S);ys,xs=np.nonzero(ids>=0)
    imh,imw=orig.shape[:2];alpha=orig[:,:,3]
    image=orig[:,:,:3].copy()
    pad=ndimage.distance_transform_edt(alpha<128,return_indices=True,return_distances=False)
    image[alpha<128]=image[pad[0,alpha<128],pad[1,alpha<128]]
    col=image.astype(np.float32)/255
    P=project(high.vertices,camera)
    _,zbuffer,_=raster(P,np.ascontiguousarray(high.faces,np.int32),imw,imh)
    high_norm=np.asarray(high.vertex_normals,np.float32)
    search=cKDTree(high.vertices)
    D=low.vertex_defects
    crease=np.clip(np.maximum(0,-np.asarray(D))*1.7,0,.38).astype(np.float32)[mapping]
    texture=np.zeros((S,S,3),np.uint8);surface=np.zeros_like(texture);normal=np.zeros_like(texture);signal=np.zeros((S,S),np.uint8)
    normals_map=np.zeros((S,S,3),np.float32)
    depth_hit=zbuffer>-1e7
    off=ndimage.distance_transform_edt(~depth_hit,return_indices=True,return_distances=False)
    zbuffer=zbuffer[off[0],off[1]]
    # Palette donors come from open parts of the actual source: belly scales, clean palm, plate or wood.
    donor={"WeldSpider":(.45,.43,.13,.115),"SteamLizard":(.37,.59,.18,.12),
           "BareLeftHand":(.49,.49,.112,.113),"GnarledTree":(.38,.52,.14,.11)}[name]
    palm=None
    if name=="BareLeftHand":
        hand_sheet=np.array(Image.open(source.parent/"BareLeftHand.png").convert("RGB"),np.float32)/255
        sh,sw=hand_sheet.shape[:2]
        palm=hand_sheet[int(sh*.39):int(sh*.53),int(sw*.718):int(sw*.80)]
    def lookup(pos,direction):
        projected=project(pos,camera)
        px=np.clip(projected[:,0].astype(int),0,imw-1);py=np.clip(projected[:,1].astype(int),0,imh-1)
        visibility=np.clip(1-np.abs(zbuffer[py,px]-projected[:,2])/.073,0,1)
        weight=visibility*np.clip((direction@ax[2]+.12)*1.5,0,1)*(alpha[py,px]/255)
        raw=col[py,px]
        if name=="SteamLizard":
            u,v=px/imw,py/imh
            markings=((u-.219)/.078)**2+((v-.477)/.145)**2
            light=np.clip((1.1-markings)*4,0,1)*np.clip((raw[:,1]-raw[:,0]+.106)*9,0,1)
        elif name=="WeldSpider":
            light=np.clip((raw[:,0]-raw[:,1]-.13)*5,0,1)*np.clip((raw[:,1]-raw[:,2]-.11)*8,0,1)
        else:light=np.zeros(len(px))
        return raw,weight,light
    for start in range(0,len(ys),90000):
        yy,xx=ys[start:start+90000],xs[start:start+90000]
        ff=F[ids[yy,xx]];bs=bary[yy,xx];b=np.column_stack([bs,1-bs[:,0]-bs[:,1]])
        pos=np.einsum("nij,ni->nj",V[ff],b);n=unit(np.einsum("nij,ni->nj",N[ff],b))
        hc=search.query(pos,workers=3)[1];detail=high_norm[hc]
        detail=np.where(((detail*n).sum(1)<.30)[:,None],n,detail)
        near,w,light=lookup(pos,n)
        mirror=pos-2*((pos-centre)@side)[:,None]*side
        mirrored,wm,lm=lookup(mirror,n-2*(n@side)[:,None]*side)
        wm=wm*np.clip(1-w*1.13,0,1)*(.82 if name in ("WeldSpider","SteamLizard") else .27)
        down=pos[:,0]*1.19+pos[:,2]*.60
        tx=.5+.5*np.sin(down*16.2+.52*np.sin(pos[:,2]*8.6))
        ty=.5+.5*np.sin(pos[:,1]*19.6+pos[:,2]*6.14+.64*np.sin(pos[:,0]*6))
        patch=col[np.clip(((donor[1]+ty*donor[3])*imh).astype(int),0,imh-1),
                  np.clip(((donor[0]+tx*donor[2])*imw).astype(int),0,imw-1)]
        if palm is not None:patch=palm[np.minimum((ty*(palm.shape[0]-1)).astype(int),palm.shape[0]-1),
                                       np.minimum((tx*(palm.shape[1]-1)).astype(int),palm.shape[1]-1)]
        a=np.clip(w,0,1);bweight=np.minimum(wm,1-a);rest=1-a-bweight
        final=near*a[:,None]+mirrored*bweight[:,None]+patch*rest[:,None]
        # Remove broad directional exposure, retaining original local detail at full texture resolution.
        sun=ax[0]*-.44+ax[1]*.61+ax[2]*.61
        shade=.87+.19*np.clip(n@sun,0,1)
        final=np.clip(final/shade[:,None],.016,.97)
        texture[yy,xx]=np.rint(final*255).astype(np.uint8)
        mask=np.clip(a*light+bweight*lm,0,1)
        value=final.mean(1);sat=final.max(1)-final.min(1)
        if name=="WeldSpider":rough=.33+.19*(1-value);metal=np.clip(.73+.22*value-.60*mask,0,.95)
        elif name=="SteamLizard":rough=.60+.15*(1-value)-mask*.29;metal=.015+.016*sat
        elif name=="BareLeftHand":rough=.49+.11*(1-value);metal=np.zeros_like(rough)
        else:rough=.82-.39*np.clip((final[:,1]-final[:,0]+.14)*4,0,1);metal=np.zeros_like(rough)
        occ=1-(crease[ff]*b).sum(1)
        surface[yy,xx]=(np.clip(np.column_stack([occ,rough,metal]),0,1)*255).astype(np.uint8)
        signal[yy,xx]=(mask*255).astype(np.uint8)
        xyz=V[ff];uvtri=uv[ff];e1=xyz[:,1]-xyz[:,0];e2=xyz[:,2]-xyz[:,0]
        t1=uvtri[:,1]-uvtri[:,0];t2=uvtri[:,2]-uvtri[:,0]
        det=t1[:,0]*t2[:,1]-t1[:,1]*t2[:,0]
        tangent=(e1*t2[:,1,None]-e2*t1[:,1,None])*np.where(det<0,-1,1)[:,None]
        tangent=unit(tangent-(tangent*n).sum(1)[:,None]*n)
        bitangent=np.cross(n,tangent)*np.where(det<0,-1,1)[:,None]
        normals_map[yy,xx]=np.stack([(tangent*detail).sum(1),(bitangent*detail).sum(1),
                                     np.maximum(.36,(n*detail).sum(1))],axis=-1)
    used=ids>=0
    extend=ndimage.distance_transform_edt(~used,return_indices=True,return_distances=False)
    for image in (texture,surface,signal,normals_map):image[~used]=image[extend[0,~used],extend[1,~used]]
    luma=cv2.cvtColor(texture,cv2.COLOR_RGB2GRAY).astype(np.float32)/255.
    pore=luma-cv2.GaussianBlur(luma,(0,0),1.4)
    amount={"WeldSpider":.19,"SteamLizard":.44,"BareLeftHand":.21,"GnarledTree":.56}[name]
    normals_map[:,:,0]-=cv2.Sobel(pore,cv2.CV_32F,1,0,ksize=3)*amount
    normals_map[:,:,1]+=cv2.Sobel(pore,cv2.CV_32F,0,1,ksize=3)*amount
    normal[:]=np.clip((unit(normals_map)*.5+.5)*255+.5,0,255).astype(np.uint8)
    for key,img in [("BaseColor",texture),("Surface",surface),("Normal",normal),("Signal",signal)]:
        Image.fromarray(img).save(out/(name+"_"+key+".png"))
    np.savez_compressed(out/"SurfaceMesh.npz",vertices=V,faces=F,uv=uv,normals=N,
                        bilateral_normal=side,bilateral_origin=centre)
    print("BAKED",name,len(V),len(F),S,round(len(ys)/S**2,3),flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("subjects",nargs="+")
    for subject in ap.parse_args().subjects:paint(subject)
