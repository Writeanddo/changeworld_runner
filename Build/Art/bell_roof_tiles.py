"""Set ceramic cover tiles on the two actual surveyed roof surfaces of the gate."""
from math import cos,sin,pi
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np


def fitted_tiles(vertices,faces,uvs):
    surface=BVHTree.FromPolygons(vertices.tolist(),faces.tolist(),all_triangles=True)
    u=Vector((.31,-.951,0)).normalized();b=Vector((.951,.31,0)).normalized()
    vertical=Vector((0,0,1));verts=[];norms=[];uv=[];indices=[]
    def sample(ridge,slope,offset,distance):
        start=ridge*offset+slope*distance+vertical*38
        p,n,tri,_=surface.ray_cast(start,-vertical,36)
        return None if p is None else (p,n,tri)
    for upper,ridge,slope in ((False,u,b),(True,(b+.24*u).normalized(),(u-.24*b).normalized())):
        for col in range(-36,37):
            offset=col*.414
            for row in range(-22,23):
                distance=(row+.23*(col%2))*.693
                hits=[sample(ridge,slope,offset,distance+t) for t in (-.341,0,.341)]
                if any(hit is None for hit in hits):continue
                a,m,c=hits;p,n,tri=m
                if not (18.5<p.z<23.7 if not upper else 23.68<p.z<30.0):continue
                if min(s[1].z for s in hits)<.38 or max(abs(s[0].z-p.z) for s in hits)>.49:continue
                if abs(n.dot(slope))<.10:continue
                ix=faces[tri];underlying=vertices[ix];tri_uv=uvs[ix]
                A=(underlying[1:]-underlying[0]).T
                co=np.linalg.lstsq(A,np.array(p)-underlying[0],rcond=None)[0]
                uv0=tri_uv[0]+co@(tri_uv[1:]-tri_uv[0])
                start=len(verts);rings=[];arc=[pi*k/8 for k in range(9)]
                for j,(pt,normal,_) in enumerate(hits):
                    cross=(ridge-normal*normal.dot(ridge)).normalized()
                    radius=.09+.013*j
                    ring=[]
                    for k,theta in enumerate(arc):
                        radial=cross*cos(theta)+normal*sin(theta)
                        ring.append(len(verts));verts.append(tuple(pt+normal*.012+radial*radius))
                        norms.append(tuple(radial.normalized()))
                        uv.append(tuple(uv0+.095*(tri_uv[(k+j)%3]-uv0)))
                    for sign in (-1,1):
                        ring.append(len(verts));verts.append(tuple(pt+cross*(sign*radius)-normal*.031))
                        norms.append(tuple(-normal));uv.append(tuple(uv0))
                    rings.append(ring)
                for ra,rb in zip(rings,rings[1:]):
                    for k in range(len(ra)):
                        nxt=(k+1)%len(ra)
                        inds=(ra[k],ra[nxt],rb[nxt])
                        v1=Vector(verts[inds[1]])-Vector(verts[inds[0]])
                        v2=Vector(verts[inds[2]])-Vector(verts[inds[0]])
                        if v1.cross(v2).dot(Vector(norms[inds[0]]))<0:
                            indices.extend(((ra[k],rb[nxt],ra[nxt]),(ra[k],rb[k],rb[nxt])))
                        else:indices.extend((inds,(ra[k],rb[nxt],rb[k])))
                # The solid noses cast their own narrow shadows onto the next tile.
                for ring,direction in ((rings[0],-(c[0]-a[0])),(rings[-1],c[0]-a[0])):
                    tip=len(verts);mid=sum((Vector(verts[k]) for k in ring),Vector())/len(ring)
                    verts.append(tuple(mid));norms.append(tuple(direction.normalized()));uv.append(tuple(uv0))
                    for k,i in enumerate(ring):
                        j=ring[(k+1)%len(ring)]
                        if (Vector(verts[i])-mid).cross(Vector(verts[j])-mid).dot(direction)<0:i,j=j,i
                        indices.append((tip,i,j))
    if not len(verts):raise ValueError("No tile courses met the surveyed roof")
    print("CERAMIC_COVER_TILES",len(verts)//35,len(indices),"triangles seated by surface rays",flush=True)
    return np.asarray(verts,np.float32),np.asarray(indices,np.int32),np.asarray(norms,np.float32),np.asarray(uv,np.float32)
