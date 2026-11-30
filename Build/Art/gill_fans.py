"""Build the paired cheek membranes of the spring lizard in its registered bind pose."""
from pathlib import Path
import numpy as np


def textures(directory, concept):
    from PIL import Image
    n=768
    v,u=np.mgrid[0:1:complex(n),0:1:complex(n)]
    art=np.array(Image.open(concept).convert("RGB"),dtype=float)/255
    h,w=art.shape[:2]
    # Pigment and inclusions come from the backlit membrane in the signed open-jaw detail.
    grain=art[((.175+v*.036)*h).astype(int),((.592+u*.045)*w).astype(int)]
    grain=grain.mean(axis=2)-grain.mean()
    hub=np.exp(-((u-.06)/.22)**2)
    rib=(v-.50-.036*np.sin(u*4.2))/.023
    spine=np.exp(-rib*rib)
    branch=.5+.5*np.cos(45*u-12*np.abs(v-.5)+2.6*np.sin(u*5+v*4))
    vein=branch**13*np.sin(np.pi*u)**.56
    margin=np.sin(np.pi*v)**.49
    colour=np.array([.34,.60,.46])+(np.array([.69,.81,.47])-np.array([.34,.60,.46]))*u[:,:,None]
    colour+=((grain*.27+spine*.15+vein*.07+hub*.035)*margin)[:,:,None]
    relief=.55*spine+.21*vein+.21*grain
    dv,du=np.gradient(relief)
    normal=np.dstack((-du*4.1,dv*3.4,np.ones_like(v)))
    normal/=np.linalg.norm(normal,axis=2)[:,:,None]
    signal=np.clip((.18+.55*margin+.25*spine+.22*vein)*(1-.36*hub),0,1)
    orm=np.dstack((.78+.19*margin,.38-.14*margin+.15*hub,np.full_like(v,.018)))
    for role,field in (("BaseColor",colour),("Normal",normal*.5+.5),("Surface",orm),("Signal",signal)):
        Image.fromarray(np.uint8(np.clip(field,0,1)*255+.5)).save(directory/("ThroatJade_"+role+".png"))


def geometry(body):
    vertices=[];uvs=[];faces=[];opened=[]
    sides=[(-1,0),(-.65,.72),(0,1),(.67,.72),(1,0),(.71,-.62),(0,-.78),(-.67,-.62)]
    for sign in (-1,1):
        for leaf in range(4):
            start=len(vertices)
            for row in range(19):
                t=row/18;swell=np.sin(t*np.pi)**.78
                x=1.045-.019*leaf-(.391+.037*leaf)*t
                z=.648+.036*leaf+(.016*leaf-.129)*t+.034*np.sin(t*np.pi)
                distance=((body[:,0]-x)/.061)**2+((body[:,2]-z)/.068)**2
                cheek=body[distance<1,1]
                skin=np.quantile(cheek,.94 if sign==1 else .06)
                cy=skin+sign*(-.016+.040*t+leaf*.010+.034*swell)
                for across,crown in sides:
                    zz=z+across*(.006+.065*swell)
                    yy=cy+sign*crown*(.005+.024*swell)
                    vertices.append((x,yy,zz))
                    opened.append((x+.049*t*t,yy+sign*t**1.32*(.22+.055*leaf),
                                   zz+(.091*leaf-.095)*t**1.16))
                    uvs.append((.015+.97*t,.50+.47*across))
                if row:
                    for j in range(8):
                        a=start+(row-1)*8+j;b=start+(row-1)*8+(j+1)%8
                        quad=[a,b,b+8,a+8]
                        if sign>0:quad.reverse()
                        faces.extend((quad[:3],[quad[0],quad[2],quad[3]]))
            for offset,reverse in [(0,sign<0),(18*8,sign>0)]:
                face=list(range(start+offset,start+offset+8))
                if reverse:face.reverse()
                faces.extend([face[0],face[j],face[j+1]] for j in range(1,7))
    v=np.array(vertices);f=np.array(faces)
    # Orient each closed lamella before computing its custom smooth normals.
    per=len(f)//8
    for i in range(8):
        sub=f[i*per:(i+1)*per]
        a,b,c=v[sub].transpose(1,0,2)
        if (a*np.cross(b,c)).sum()<0:sub[:]=sub[:,::-1].copy()
    normal=np.zeros_like(v)
    fn=np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]])
    for k in range(3):np.add.at(normal,f[:,k],fn)
    normal/=np.maximum(1.e-9,np.linalg.norm(normal,axis=1))[:,None]
    return v,f,normal,np.array(uvs),np.array(opened)


if __name__=="__main__":
    project=Path(__file__).resolve().parents[2]
    textures(project/"Saved/SculptSource/SteamLizard",project/"ExternalArt/ConceptArt/NorthBridge/SpringLizard.png")
