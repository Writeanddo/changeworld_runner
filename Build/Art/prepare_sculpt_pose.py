"""Place image-derived hero surfaces in their physical Blender bind spaces."""
from pathlib import Path
import json
import sys
import cv2
import numpy as np
from PIL import Image,ImageDraw
from concept_projection import project,raster
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components


root=Path(__file__).resolve().parents[2]
work=root/"Saved/SculptSource"


def unit(x):return x/np.linalg.norm(x)


def fit_spider_legs(V,N,F,uv):
    # The single-view reconstruction hides a walking leg on each flank behind an adjacent
    # leg. Refit the two homologous limbs from the same sculpt, including its original UVs.
    unique,inv=np.unique(np.round(V,5),axis=0,return_inverse=True)
    topology=inv[F]
    tags=np.zeros(len(V),np.int16);added=[]
    for flank,sign in enumerate((-1,1)):
        outside=unique[:,1]*sign>.395
        f=topology[outside[topology].all(1)]
        edges=np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]])
        graph=coo_matrix((np.ones(len(edges)),edges.T),shape=(len(unique),len(unique)))
        _,labels=connected_components(graph,directed=False)
        legs=[]
        for lab in np.flatnonzero(np.bincount(labels[outside])>700):
            pts=unique[labels==lab]
            if pts[:,2].min()<.2 and (pts[:,1]*sign).max()>.77:
                legs.append((np.median(pts[:,0]),lab))
        if len(legs)!=3:raise ValueError("Could not isolate the three visible walking limbs on flank "+str(sign))
        for j,(_,lab) in enumerate(sorted(legs)):
            tag=1+flank*4+[0,2,3][j]
            mask=labels[inv]==lab
            vv=V[mask];tips=vv[vv[:,2]<np.quantile(vv[:,2],.025)]
            tip_z=np.quantile(tips[:,2],.14);toe_y=abs(np.median(tips[:,1]))
            mix=np.clip((sign*vv[:,1]-.39)/(toe_y-.39),0,1)
            # Square up each actual foot at its existing contact facet.
            V[mask,2]-=tip_z*mix*mix*(3-2*mix)
            tags[mask]=tag
            if j!=0:continue
            sel=mask[F].all(1);fi=F[sel]
            ids,ix=np.unique(fi,return_inverse=True)
            pos=V[ids].copy();root=np.median(pos[np.abs(pos[:,1]*sign-.405)<.022],axis=0)
            angle=-sign*.29;c,s=np.cos(angle),np.sin(angle);rot=np.array([[c,-s,0],[s,c,0],[0,0,1]])
            pos=(pos-root)@rot.T+root+np.array([.116,-sign*.13,0])
            # Sink the open attachment into the belly armour without shortening the working foot.
            dist=np.clip((.65-sign*pos[:,1])/.39,0,1)
            pos[:,1]-=sign*.075*dist
            added.append((pos,N[ids]@rot.T,ix.reshape(fi.shape),uv[ids],2+flank*4))
    for v,n,f,u,tag in added:
        F=np.concatenate([F,f+len(V)]);V=np.concatenate([V,v]);N=np.concatenate([N,n]);uv=np.concatenate([uv,u])
        tags=np.concatenate([tags,np.full(len(v),tag,np.int16)])
    return V,N,F,uv,tags


def prepare(name):
    data=np.load(work/name/"SurfaceMesh.npz")
    verts=data["vertices"].astype(float);faces=data["faces"];normals=data["normals"].astype(float)
    camera=json.loads((work/(name+"_camera.json")).read_text())
    axes=np.array(camera["axes"])
    width,height=Image.open(root/"ExternalArt/ConceptArt/NorthBridge/ModelInputs"/(name+".png")).size
    p=project(verts,camera);ids,front,bar=raster(p,faces,width,height)
    p[:,2]*=-1;_,rear,_=raster(p,faces,width,height)
    def pick(u,v):
        x=int(u*width);y=int(v*height)
        if ids[y,x]<0:
            ys,xs=np.nonzero(ids>=0);i=np.argmin((xs-x)**2+(ys-y)**2);x,y=xs[i],ys[i]
        depth=(front[y,x]-rear[y,x])*.5
        xy=(np.array([x,y])-camera["offset"])/camera["scale"]*(camera["distance"]-depth)/camera["distance"]
        return np.array([xy[0],-xy[1],depth])@axes
    if name=="BareLeftHand":
        proximal=pick(.176,.852);palm=pick(.483,.476)
        y=unit(proximal-palm);view_up=unit(axes[2]-y*np.dot(axes[2],y))
        origin=pick(.306,.727)
        cross_axes=np.stack([np.cross(y,view_up),view_up])
        along=(verts-origin)@y
        palm_section=(verts[(along<-.28)&(along>-.57)]-origin)@cross_axes.T
        slender=np.linalg.eigh(np.cov(palm_section.T))[1][:,0]
        dors=unit(slender@cross_axes)
        if np.dot(dors,axes[2])<0:dors=-dors
        x=unit(np.cross(y,dors));basis=np.stack([x,y,np.cross(x,y)])
        V=(verts-origin)@basis.T
        cross=V[np.abs(V[:,1])<.036]
        lo,hi=np.quantile(cross,[.008,.992],axis=0)
        V[:,0]-=(lo[0]+hi[0])*.5;V[:,2]-=(lo[2]+hi[2])*.5
        scale=.0603/(hi[0]-lo[0]);V*=scale
        # Wrist fit is sized to the inner oval of the signed device. Ease the depth correction
        # away through the metacarpals, leaving the artist's knuckle relief intact.
        fit=.0382/((hi[2]-lo[2])*scale)
        V[:,2]*=1+(fit-1)*np.exp(-(V[:,1]/.058)**2)
        print("WRIST_SECTION",lo.tolist(),hi.tolist(),scale,fit,flush=True)
    elif name=="GnarledTree":
        z=np.array([0.,1.,0.]);wide=axes[0]-np.dot(axes[0],z)*z
        # UE +Y is Blender -Y. The seal faces the runner approaching from negative X.
        yy=-unit(wide);xx=unit(np.cross(yy,z));basis=np.stack([xx,yy,z])
        V=verts@basis.T;lo,hi=np.quantile(V,[.0001,.9999],axis=0)
        V-=np.array([(hi[0]+lo[0])*.5,(hi[1]+lo[1])*.5,lo[2]])
        V*=4.86/(hi[1]-lo[1])
    else:
        chin=pick(*((.73,.51) if name=="WeldSpider" else (.105,.31)))
        hip=pick(*((.286,.185) if name=="WeldSpider" else (.657,.492)))
        z=np.array([0.,1.,0.]);direction=chin-hip;direction-=z*np.dot(z,direction)
        fore=unit(direction)
        if name=="WeldSpider":
            normal=unit(data["bilateral_normal"]-z*np.dot(z,data["bilateral_normal"]))
            straight=unit(np.cross(z,normal))
            fore=straight if np.dot(straight,fore)>0 else -straight
        basis=np.stack([fore,unit(np.cross(z,fore)),z])
        origin=pick(*((.47,.30) if name=="WeldSpider" else (.39,.65)))
        V=(verts-origin)@basis.T;lo,hi=np.quantile(V,[.0001,.9999],axis=0)
        V[:,2]-=lo[2]
        length=2.70 if name=="WeldSpider" else 3.05
        V*=length/(hi[0]-lo[0])
        if name=="WeldSpider":V[:,1]-=(np.quantile(V[:,1],.02)+np.quantile(V[:,1],.98))*.5
        else:
            head=V[V[:,0]>np.quantile(V[:,0],.84)]
            V[:,1]-=np.median(head[:,1]);V[:,2]*=.77
    normals=normals@basis.T
    uv=data["uv"];limbs=np.zeros(len(V),np.int16)
    if name=="WeldSpider":V,normals,faces,uv,limbs=fit_spider_legs(V,normals,faces,uv)
    np.savez_compressed(work/name/"AuthorMesh.npz",vertices=V.astype(np.float32),faces=faces,uv=uv,
                        normals=normals.astype(np.float32),limbs=limbs)
    print("AUTHOR_BOUNDS",name,V.min(0).round(4).tolist(),V.max(0).round(4).tolist(),flush=True)
    canvas=Image.new("RGB",(1000,500),(42,42,45));overlay=ImageDraw.Draw(canvas)
    for i,(a,b,c) in enumerate([(0,1,2),(0,2,1)]):
        xy=np.stack((V[:,a],-V[:,b]),axis=1);lo=xy.min(0);hi=xy.max(0)
        s=430/max(hi-lo);screen=(xy-(hi+lo)*.5)*s+250
        coords=np.column_stack([screen,V[:,c]]).astype(np.float32)
        labels,_,_=raster(coords,faces,500,500);hit=labels>=0
        shades=np.full((500,500,3),43,np.uint8)
        value=np.clip(normals[faces[labels[hit],0],c]*.5+.49,.17,1)
        shades[hit]=(np.array([210,197,180])*value[:,None]).astype(np.uint8)
        canvas.paste(Image.fromarray(shades),(500*i,0))
        for k in np.linspace(lo[0],hi[0],7):
            px=(k-(hi[0]+lo[0])/2)*s+250+500*i
            overlay.text((px-12,465),str(round(k,2)),fill="white")
        for k in np.linspace(lo[1],hi[1],7):
            py=(k-(hi[1]+lo[1])/2)*s+250
            overlay.text((500*i+2,py),str(round(-k,2)),fill="white")
    canvas.save(work/(name+"_bind.jpg"),quality=94)


if __name__=="__main__":
    for subject in sys.argv[1:]:prepare(subject)
