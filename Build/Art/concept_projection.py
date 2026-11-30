"""Register a calibrated source photograph or approved painted cutout to a reconstructed surface."""
from math import atan2, cos, pi, sin
import cv2
from numba import njit
import numpy as np
from scipy.optimize import minimize


@njit(cache=True)
def raster(vertices,triangles,width,height):
    tri_id=np.full((height,width),-1,np.int32)
    depth=np.full((height,width),-1e12,np.float32)
    bary=np.zeros((height,width,2),np.float32)
    for face in range(len(triangles)):
        a,b,c=vertices[triangles[face,0]],vertices[triangles[face,1]],vertices[triangles[face,2]]
        den=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
        if abs(den)<1.e-8:continue
        x0=max(0,int(np.floor(min(a[0],b[0],c[0]))));x1=min(width-1,int(np.ceil(max(a[0],b[0],c[0]))))
        y0=max(0,int(np.floor(min(a[1],b[1],c[1]))));y1=min(height-1,int(np.ceil(max(a[1],b[1],c[1]))))
        for y in range(y0,y1+1):
            for x in range(x0,x1+1):
                u=((b[1]-c[1])*(x+.5-c[0])+(c[0]-b[0])*(y+.5-c[1]))/den
                v=((c[1]-a[1])*(x+.5-c[0])+(a[0]-c[0])*(y+.5-c[1]))/den
                w=1-u-v
                if u<-.00002 or v<-.00002 or w<-.00002:continue
                z=u*a[2]+v*b[2]+w*c[2]
                if z<depth[y,x]:continue
                depth[y,x]=z;tri_id[y,x]=face;bary[y,x,0]=u;bary[y,x,1]=v
    return tri_id,depth,bary


def basis(yaw,pitch,roll):
    toward=np.array([sin(yaw)*cos(pitch),sin(pitch),cos(yaw)*cos(pitch)])
    right=np.array([cos(yaw),0.,-sin(yaw)])
    up=np.cross(toward,right)
    return np.stack([right*cos(roll)+up*sin(roll),-right*sin(roll)+up*cos(roll),toward])


def project(points,camera):
    screen=np.asarray(points)@np.asarray(camera["axes"]).T
    dist=camera["distance"]
    fac=dist/np.maximum(.12,dist-screen[:,2])
    screen[:,0]=screen[:,0]*fac*camera["scale"]+camera["offset"][0]
    screen[:,1]=-screen[:,1]*fac*camera["scale"]+camera["offset"][1]
    return np.asarray(screen,dtype=np.float32)


def principal(xy):
    _,vecs=np.linalg.eigh(np.cov(xy.T))
    return atan2(vecs[1,-1],vecs[0,-1])


def register(vertices,faces,points,alpha):
    scale=120
    h,w=alpha.shape;ratio=scale/max(w,h)
    mask=cv2.resize(alpha,None,fx=ratio,fy=ratio,interpolation=cv2.INTER_AREA)>100
    sy,sx=np.nonzero(mask);left,right,top,bottom=sx.min(),sx.max(),sy.min(),sy.max()
    mid=np.array([(left+right)*.5,(top+bottom)*.5]);size=np.array([right-left,bottom-top])
    major=principal(np.stack([sx,-sy],axis=1))
    verts=np.ascontiguousarray(vertices,dtype=np.float32);tri=np.ascontiguousarray(faces,dtype=np.int32)
    def fit(yaw,pitch,roll,distance):
        axes=basis(yaw,pitch,roll);p=verts@axes.T
        p[:,:2]*=(distance/np.maximum(.12,distance-p[:,2]))[:,None]
        p[:,1]*=-1
        lo,hi=p[:,:2].min(0),p[:,:2].max(0)
        mag=float(np.dot(size,hi-lo)/np.dot(hi-lo,hi-lo))
        off=mid-mag*(lo+hi)*.5
        p[:,:2]=p[:,:2]*mag+off
        ids,_,_=raster(p,tri,mask.shape[1],mask.shape[0])
        got=ids>=0
        score=np.count_nonzero(got&mask)/max(1,np.count_nonzero(got|mask))
        return score,dict(axes=axes.tolist(),distance=distance,scale=mag/ratio,offset=(off/ratio).tolist())
    candidates=[]
    for yaw in np.arange(-pi,pi,pi/10):
        for pitch in np.radians([-77,-52,-31,-13,2,16,32,51,76]):
            p=points@basis(yaw,pitch,0).T
            p[:,:2]*=(7/np.maximum(.12,7-p[:,2]))[:,None]
            roll=principal(p[:,:2])-major
            for orient in (roll,roll+pi):
                s,_=fit(yaw,pitch,orient,7)
                candidates.append((s,(yaw,pitch,orient,7)))
    best=(-1,None,None)
    for _,v in sorted(candidates,reverse=True)[:5]:
        def objective(k):
            return -fit(k[0],k[1],k[2],k[3])[0]
        limits=[(v[0]-.38,v[0]+.38),(v[1]-.27,v[1]+.27),(v[2]-.33,v[2]+.33),(3.1,34)]
        opt=minimize(objective,v,method="Powell",bounds=limits,options={"maxiter":9,"xtol":.006,"ftol":.0005})
        s,c=fit(*opt.x)
        if s>best[0]:best=s,c,opt.x
    best[1]["silhouette_iou"]=float(best[0])
    best[1]["angles"]=[float(v) for v in best[2][:3]]
    return best[1]
