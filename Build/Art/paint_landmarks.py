"""Reconstruct the signed buildings' open bays and bake their original art onto game topology."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.interpolate import RBFInterpolator
from scipy.spatial import cKDTree
import trimesh
import xatlas
from concept_projection import project,raster
from paint_hero import camera_and_reference,regularize,source,unit,work


def register_building(name):
    high=trimesh.load_mesh(work/(name+".ply"),process=True)
    if high.volume<0:high.invert()
    camera_and_reference(name,high)


def paint_coordinates(name,w,h):
    # The reconstruction and the drawing have different perspective. Register corresponding
    # masonry corners, hanging points and floor edges before transferring surface colour.
    if name=="CloudBellGate":
        ties=[(478,4,485,4),(209,79,220,65),(69,131,75,107),(9,204,9,215),
              (191,164,184,140),(353,148,370,151),(598,154,609,150),
              (452,113,431,125),(324,143,309,145),(99,219,99,220),
              (226,229,216,228),(321,240,310,235),(441,254,429,255),
              (225,259,212,262),(448,270,431,267),(315,294,313,297),
              (277,308,277,312),(354,306,353,314),(248,385,253,393),
              (231,428,240,428),(401,425,389,428),(313,443,315,450),
              (218,353,207,352),(399,353,402,352),(210,518,208,524),
              (409,522,405,521),(134,536,132,528),(500,536,508,523),
              (38,564,29,561),(238,563,232,560),(385,565,386,561),(591,564,589,560),
              (8,604,5,613),(245,604,248,613),(380,603,374,612),(605,603,616,610)]
    else:
        ties=[(110,24,119,12),(55,65,66,62),(290,111,291,121),(554,51,549,45),
              (587,72,587,64),(599,98,581,100),(465,128,463,121),(322,169,319,166),
              (131,177,128,179),(188,195,188,195),(398,216,400,217),(435,159,430,150),
              (55,221,53,218),(154,235,151,221),(236,237,231,231),
              (353,311,353,315),(368,351,353,342),(529,354,525,339),(588,335,592,327),
              (561,404,533,413),(345,398,337,394),(293,407,294,412),(118,393,122,394),
              (75,411,72,420),(53,427,51,438),(54,578,49,581),(27,575,30,579),
              (120,585,122,583),(255,579,243,580),(383,580,396,555),(361,567,374,549),
              (274,482,278,471),(187,229,189,232),(111,403,109,406)]
    ties+= [(0,0,0,0),(619,0,619,0),(0,619,0,619),(619,619,619,619)]
    data=np.asarray(ties,np.float64)
    fit=RBFInterpolator(data[:,:2]/620.,(data[:,2:]-data[:,:2])/620.,
                        kernel="thin_plate_spline",smoothing=.0001)
    yy,xx=np.mgrid[0:1:161j,0:1:161j]
    offset=fit(np.stack([xx,yy],-1).reshape(-1,2)).reshape(161,161,2)
    return cv2.resize(offset.astype(np.float32),(w,h),interpolation=cv2.INTER_CUBIC)*[w,h]


def bake(name):
    folder=work/name;folder.mkdir(exist_ok=True)
    gate=name=="CloudBellGate"
    high=trimesh.load_mesh(work/(name+".ply"),process=True)
    if high.volume<0:high.invert()
    camera=json.loads((work/(name+"_camera.json")).read_text())
    ax=np.asarray(camera["axes"],np.float32)
    image=np.asarray(Image.open(source/(name+".png")).convert("RGBA"))
    ih,iw=image.shape[:2];alpha=image[:,:,3]
    off=paint_coordinates(name,iw,ih)
    nearest=ndimage.distance_transform_edt(alpha<110,return_indices=True,return_distances=False)
    painted=image[nearest[0],nearest[1],:3].astype(np.float32)/255
    screen=project(high.vertices,camera)
    highfaces=np.ascontiguousarray(high.faces,np.int32)
    _,front,_=raster(screen,highfaces,iw,ih)
    hit=front>-1e8
    near=ndimage.distance_transform_edt(~hit,return_indices=True,return_distances=False)
    front=front[near[0],near[1]]
    low=regularize(high,192000 if gate else 172000)
    labels=trimesh.graph.connected_component_labels(low.face_adjacency,node_count=len(low.faces))
    sizes=np.bincount(labels);keep=sizes[labels]>=14
    if gate:
        main=labels==np.argmax(sizes);core=cKDTree(low.vertices[np.unique(low.faces[main])])
        for island in np.flatnonzero((sizes>=14)&(sizes<250)):
            selected=labels==island;local=low.vertices[np.unique(low.faces[selected])]
            if local[:,1].mean()>.48 and core.query(local)[0].min()>.014:keep[selected]=False
    low.update_faces(keep);low.remove_unreferenced_vertices()
    verts=np.ascontiguousarray(low.vertices,np.float32);faces=np.ascontiguousarray(low.faces,np.int32)
    normal=np.ascontiguousarray(low.vertex_normals,np.float32)
    atlas=xatlas.Atlas();atlas.add_mesh(verts,faces,normal)
    S=4096;pack=xatlas.PackOptions();pack.resolution=S;pack.padding=8;pack.rotate_charts=True
    charts=xatlas.ChartOptions();charts.max_iterations=1
    atlas.generate(chart_options=charts,pack_options=pack)
    remap,faces,uv=atlas[0]
    V=verts[remap];N=normal[remap];F=faces.astype(np.int32)
    atlaspos=np.column_stack((uv[:,0]*S,(1-uv[:,1])*S,np.zeros(len(uv),np.float32))).astype(np.float32)
    ids,_,bars=raster(atlaspos,F,S,S)
    del atlas,atlaspos
    used=ids>=0
    # GL atlas V increases upwards. Original normals come from the dense surface and
    # remain continuous across islands cut through the same member.
    hn=np.asarray(high.vertex_normals,np.float32)
    tree=cKDTree(high.vertices)
    close=tree.query(verts,workers=4)[1]
    relief=hn[close][remap];del tree
    bends=np.clip(np.maximum(0,-low.vertex_defects)*1.5,0,.28).astype(np.float32)[remap]
    up=np.array([0,1,0],np.float32)
    sideways=unit(ax[0]-up*(ax[0]@up));local_y=-sideways
    axes=np.stack([np.cross(local_y,up),local_y,up])
    local=V@axes.T
    lo,hi=np.quantile(local,[.0002,.9998],axis=0)
    origin=np.array([(lo[0]+hi[0])*.5,(lo[1]+hi[1])*.5,lo[2]])
    scale=(30.2 if gate else 24.3)/(hi[2]-lo[2])
    Vauthor=(local-origin)*scale;Nauthor=N@axes.T
    if gate:
        scans=source.parents[2]/"Surfaces"
        def finish_scan(key):
            im=np.asarray(Image.open(scans/key/(key+"_Diffuse.jpg")).convert("L").resize((1024,1024)),np.float32)
            a,b=np.percentile(im,[9,92]);return np.clip((im-a)/(b-a),0,1)
        timber_scan=finish_scan("wood_planks_dirt");mineral_scan=finish_scan("rock_face_03")
    out=np.zeros((S,S,3),np.uint8);orm=np.zeros_like(out);nmap=np.zeros_like(out);em=np.zeros((S,S),np.uint8)
    def source_at(pos,n):
        p=project(pos,camera)
        x=np.clip(np.int32(p[:,0]),0,iw-1);y=np.clip(np.int32(p[:,1]),0,ih-1)
        duv=off[y,x]
        x1=np.clip(np.rint(p[:,0]+duv[:,0]).astype(int),0,iw-1)
        y1=np.clip(np.rint(p[:,1]+duv[:,1]).astype(int),0,ih-1)
        visibility=np.clip(1-np.maximum(0,front[y,x]-p[:,2]-.025)/.12,0,1)
        weight=visibility*np.clip((n@ax[2]+.23)*1.8,.04,1)*(.32+.68*alpha[y1,x1]/255)
        if gate:weight=visibility*(.86+.14*np.clip(n@ax[2],0,1))*(.22+.78*alpha[y1,x1]/255)
        return painted[y1,x1],weight,x1/iw,y1/ih
    for row in range(0,S,48):
        ys,xs=np.nonzero(used[row:row+48]);ys+=row
        if not len(ys):continue
        ff=F[ids[ys,xs]];bb=bars[ys,xs];bb=np.column_stack([bb,1-bb.sum(1)])
        pos=np.einsum("nij,ni->nj",V[ff],bb);n=unit(np.einsum("nij,ni->nj",N[ff],bb))
        detail=unit(np.einsum("nij,ni->nj",relief[ff],bb))
        detail=np.where(((detail*n).sum(1)<.46)[:,None],n,detail)
        raw,weight,u,v=source_at(pos,n)
        # The two sides of the bell yoke and the returns of each shop floor repeat the same
        # construction. Sample the corresponding face as the observer moves around the asset.
        depth_axis=axes[0]
        reverse=pos-2*((pos@depth_axis)-origin[0])[:,None]*depth_axis
        mate,mw,_,_=source_at(reverse,n-2*(n@depth_axis)[:,None]*depth_axis)
        mw=(1-weight)*np.clip(.28+.78*mw,0,1)
        # Retain the registered material region on side faces too. The depth test prevents
        # a mid-air cut-out in the drawing from colouring the top of a different storey.
        recovered=raw*weight[:,None]+mate*mw[:,None]+(.47*raw+.53*mate)*(1-weight-mw)[:,None]
        value=recovered.max(1);red,green,blue=recovered.T
        # Remove broad lighting from the source while retaining stone graining, cast
        # bronze relief, screw heads and the glazing's distinct reflection colours.
        shade=.94+.105*np.clip(n@unit(-.37*ax[0]+.72*ax[1]+.59*ax[2]),-1,1)
        pigment=np.clip(recovered/shade[:,None],.012,.98)
        occ=1-(bends[ff]*bb).sum(1)
        if gate:
            bronze=(u>.38)&(u<.632)&(v>.45)&(v<.734)
            gold=np.clip((red-green-.045)*9,0,1)*np.clip((green-blue-.055)*9,0,1)
            timber=(v<.46)&(bronze==False)&(red>green*1.08)&(green>blue*1.08)
            roof=(v<.36)&(abs(red-blue)<.13)
            rough=np.where(bronze,.41+.14*(1-value),np.where(timber,.66,np.where(roof,.45,.78)))
            metal=np.where(bronze,.78+.12*value,np.where(timber,.04,np.where(roof,.16,.015)))
            metal=np.maximum(metal,.46*gold*np.clip((value-.39)*3.3,0,1))
            author=(pos@axes.T-origin)*scale
            along=.31*author[:,0]-.951*author[:,1];across=.951*author[:,0]+.31*author[:,1]
            h=author[:,2];nz=n@up
            x=np.int32(np.mod(along*.68+across*.17,1)*1024)
            y=np.int32(np.mod(h*.43+across*.26,1)*1024)
            g=timber_scan[y,x];board=np.array([.34,.23,.145])*(.64+.60*g[:,None])
            roofzone=np.clip((h-17.20)/1.35,0,1);oblique=1-weight
            wood=roofzone*np.clip((.75-nz)*2.8,0,1)*np.clip(.35+.56*oblique+.23*(value>.69),0,.90)
            wood*=1-.37*gold*np.clip((value-.38)*2,0,1)
            pigment=pigment*(1-wood[:,None])+board*wood[:,None]
            rough=rough*(1-wood)+(.64+.13*(1-g))*wood;metal=metal*(1-wood)
            glaze=roofzone*np.clip((nz-.26)*1.88,0,1)*(.51+.41*oblique)
            mineral=mineral_scan[np.int32(np.mod(across*.41+h*.29,1)*1024),x]
            ceramic=np.array([.27,.31,.32])*(.78+.47*mineral[:,None])
            glaze*=1-.36*gold
            pigment=pigment*(1-glaze[:,None])+ceramic*glaze[:,None]
            rough=rough*(1-glaze)+(.40+.14*mineral)*glaze;metal=metal*(1-.84*glaze)
            light=np.zeros_like(value)
        else:
            dichroic=np.maximum(np.clip((blue-green+.025)*4,0,1)*np.clip((blue-.34)*4,0,1),
                                np.clip((blue-red-.09)*3.8,0,1)*np.clip((green-red+.02)*4,0,1))
            amber=np.clip((red-blue-.17)*3.5,0,1)*np.clip((red-.51)*3.6,0,1)
            rough=.36+.17*(1-value)-dichroic*.15-amber*.055
            metal=np.clip(.80-.56*dichroic-.45*amber,.09,.88)
            light=np.clip(dichroic*(.24+.25*value)+amber*(.13+1.18*np.clip((red-.72)*3.5,0,1)),0,1)
        out[ys,xs]=np.uint8(pigment*255+.5)
        orm[ys,xs]=np.uint8(np.clip(np.stack([occ,rough,metal],axis=1),0,1)*255+.5)
        em[ys,xs]=np.uint8(light*255+.5)
        xyz=V[ff];coords=uv[ff];a=xyz[:,1]-xyz[:,0];b=xyz[:,2]-xyz[:,0]
        ta=coords[:,1]-coords[:,0];tb=coords[:,2]-coords[:,0];sign=np.sign(ta[:,0]*tb[:,1]-ta[:,1]*tb[:,0])
        tangent=(a*tb[:,1,None]-b*ta[:,1,None])*sign[:,None]
        tangent=unit(tangent-(tangent*n).sum(1)[:,None]*n);bitan=np.cross(n,tangent)*sign[:,None]
        tn=unit(np.stack([(detail*tangent).sum(1),(detail*bitan).sum(1),np.maximum(.35,(detail*n).sum(1))],axis=1))
        nmap[ys,xs]=np.uint8((tn*.5+.5)*255+.5)
    del bars,ids
    nearest=ndimage.distance_transform_edt(~used,return_distances=False,return_indices=True)
    for channel in (out,orm,nmap,em):channel[~used]=channel[nearest[0,~used],nearest[1,~used]]
    luma=cv2.cvtColor(out,cv2.COLOR_RGB2GRAY).astype(np.float32)/255
    grain=luma-cv2.GaussianBlur(luma,(0,0),1.62)
    for k,dx,dy,sign in ((0,1,0,-1),(1,0,1,1)):
        nmap[:,:,k]=np.uint8(np.clip(nmap[:,:,k].astype(np.float32)+sign*(18 if gate else 12)*cv2.Sobel(grain,cv2.CV_32F,dx,dy,ksize=3),0,255))
    for tag,data in (("BaseColor",out),("Normal",nmap),("Surface",orm),("Signal",em)):
        if tag!="Signal" or not gate:Image.fromarray(data).save(folder/(name+"_"+tag+".png"),compress_level=4)
    projected=project(V,camera);px=np.clip(projected[:,0].astype(int),0,iw-1);py=np.clip(projected[:,1].astype(int),0,ih-1)
    labels=projected[:,:2]+off[py,px];u,v=labels[:,0]/iw,labels[:,1]/ih
    if gate:
        groups=["West carved pier","East carved pier","Cast bell and clapper","Timber bracket sets","Upper tile roof"]
        regions=np.where(v<.255,4,np.where(v<.445,3,np.where((u>.37)&(u<.64)&(v<.74),2,np.where(u<.5,0,1))))
    else:
        groups=["Lower market and floor","Middle exchange and sill","Upper gallery and crossing","Cantilevered transfer lip"]
        regions=np.where((u>.64)&(v>.52),3,np.where(v>.64,0,np.where(v>.37,1,2)))
    np.savez_compressed(folder/"AuthorMesh.npz",vertices=Vauthor.astype(np.float32),normals=Nauthor.astype(np.float32),
                        faces=F,uv=uv,regions=regions.astype(np.uint8),group_names=groups)
    print("LANDMARK_BAKE",name,len(high.faces),len(F),S,"bounds_m",Vauthor.min(0).round(2),Vauthor.max(0).round(2),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("names",nargs="+")
    parser.add_argument("--register",action="store_true")
    args=parser.parse_args()
    for item in args.names:
        if args.register:register_building(item)
        else:bake(item)
