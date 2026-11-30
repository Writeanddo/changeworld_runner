"""Site-specific Blender architecture for the evacuated gravity district and the returning spring."""
from pathlib import Path
from collections import defaultdict
from math import sin, cos, pi, tau, radians, exp
import math
import os
import sys
import bpy
from mathutils import Vector, Quaternion

sys.path.insert(0,str(Path(__file__).resolve().parent))
import bridge_modeling as b
from bridge_modeling import cubic
from bridgehead_layout import city_towers,market_site,gate_site

project=b.project
stage={}
anchor=Vector((0,0,0))
up=Vector((0,0,1))
bell_anchor=(169.,62.,41.)
bell_site=(112.,26.,24.5)


def group(name,origin):
    global anchor
    anchor=Vector(origin)
    stage[name]=(b.begin(name),anchor.copy())


def convert(p):
    v=Vector(p)-anchor
    return (v.x,-v.y,v.z)


def surface(name,vs,fs,mat,smooth=False):
    return b.mesh(name,[convert(p) for p in vs],fs,mat,0,smooth)


def solid(name,rings,mat,smooth=True):
    return b.loft(name,[[convert(v) for v in row] for row in rings],mat,smooth=smooth)


class Sections:
    """Keep each material of a single building bay editable as a named mesh."""
    def __init__(self):
        self.by_mat=defaultdict(lambda:([],[]))

    def strip(self,mat,rows,loop=True,caps=True):
        verts,faces=self.by_mat[mat]
        n=len(rows[0]);start=len(verts)
        verts.extend(v for row in rows for v in row)
        for i in range(len(rows)-1):
            for j in range(n if loop else n-1):
                k=(j+1)%n;a=start+i*n
                faces.append((a+j,a+k,a+n+k,a+n+j))
        if caps:
            faces.append(tuple(start+i for i in reversed(range(n))))
            faces.append(tuple(start+n*(len(rows)-1)+i for i in range(n)))

    def finish(self,name):
        for mat,(v,f) in self.by_mat.items():
            if f:surface(name+" | "+mat,v,f,mat,True)


def path(points,samples):
    """Nonuniform catmull-style path, authored by spatial control stations."""
    pts=[Vector(p) for p in points]
    out=[]
    for i in range(len(pts)-1):
        a=pts[i];d=pts[i+1]
        a0=pts[max(0,i-1)];d1=pts[min(i+2,len(pts)-1)]
        length=(d-a).length
        p=a+(d-a0).normalized()*length*.30
        q=d-(d1-a).normalized()*length*.30
        seq=cubic(a,p,q,d,samples)
        out.extend(Vector(v) for v in (seq if i==0 else seq[1:]))
    return out


def frame(points,i,roll=0):
    tangent=(points[min(i+1,len(points)-1)]-points[max(0,i-1)]).normalized()
    across=up.cross(tangent)
    if across.length<.01:across=Vector((0,1,0))
    across.normalize()
    if roll:across=Quaternion(tangent,roll)@across
    return across,tangent.cross(across).normalized()


def strut(name,stations,widths,depths,mat,roll=0):
    points=path(stations,7);rows=[]
    for i,p in enumerate(points):
        t=i/7;j=min(len(widths)-2,int(t));s=t-j
        w=widths[j]*(1-s)+widths[j+1]*s;h=depths[j]*(1-s)+depths[j+1]*s
        a,n=frame(points,i,roll)
        section=[(-.98,-.30),(-.70,-.76),(.17,-.88),(.91,-.40),(1,.11),(.53,.69),(-.39,.93),(-.91,.38)]
        rows.append([p+a*(x*w)+n*(y*h) for x,y in section])
    return solid(name,rows,mat)


def promenade(name,controls,widths,banks,glass=True,signature="GlassViolet"):
    p=path(controls,9);rows=[];caps=[]
    g=Sections()
    for i,v in enumerate(p):
        t=i/9;j=min(int(t),len(widths)-2);s=t-j;w=widths[j]*(1-s)+widths[j+1]*s
        roll=radians(banks[j]*(1-s)+banks[j+1]*s)
        a,n=frame(p,i,roll)
        th=.27+w*.069
        rows.append([v+a*x*w+n*y*th for x,y in [(-1,.01),(-.972,-.25),(-.75,-.76),(.2,-.99),
                                                 (.88,-.68),(1,-.18),(1,.01),(.95,.11),(-.952,.11)]])
        caps.append((a,n,w,th))
    solid(name+" | pressed underside and tread",rows,"GravityAlloy")
    for side in (-1,1):
        for mat,z,height in [("SatinNickel",-.04,.072),(signature,-.19,.042)]:
            bands=[]
            for v,(a,n,w,th) in zip(p,caps):
                edge=v+a*side*(w+.006)+n*th*z
                bands.append([edge-n*height*.50,edge+a*side*.033-n*height*.4,
                              edge+a*side*.023+n*height*.53,edge+n*height*.55])
            solid(name+" | edge band "+str(side),bands,mat)
        if glass:
            for i in range(0,len(p)-2,3):
                stop=min(i+3,len(p)-1)
                rr=[]
                for k in range(i,stop+1):
                    a,n,w,th=caps[k];v=p[k]+a*side*(w-.10)+n*(th*.11+.09)
                    rr.append([v,v+a*.035,v+a*.035+n*.69,v+n*.71])
                g.strip("DichroicGlass",rr)
    g.finish(name+" | individually seated balustrade panels")


courtyard=[(-1,-.33),(-.94,-.81),(-.34,-.98),(.28,-.78),(.91,-.98),(1,-.30),
           (.79,.51),(.37,.87),(-.09,.98),(-.46,.70),(-.88,.80)]
cantilever=[(-1,-.16),(-.82,-.75),(-.36,-.92),(.57,-.74),(1,-.11),(.76,.45),(.29,.81),
            (.01,.94),(-.32,.69),(-.65,.86),(-.91,.52)]
lens=[(-1,0),(-.72,-.52),(-.12,-.91),(.54,-.81),(1,-.24),(.90,.18),(.20,.78),
      (-.36,.95),(-.69,.66)]
fork=[(-.85,-1),(-.42,-.71),(-.04,-.40),(.69,-.94),(.94,-.50),(.73,.15),
      (.88,.70),(.28,1),(-.12,.54),(-.71,.91),(-1,.32)]


def cyclic_outline(points,sub=3):
    ring=[Vector((x,y)) for x,y in points];out=[]
    for i,a in enumerate(ring):
        d=ring[(i+1)%len(ring)];p=a+(d-ring[i-1])*.13;q=d-(ring[(i+2)%len(ring)]-a)*.13
        out.extend(Vector(v) for v in cubic(a,p,q,d,sub)[:-1])
    return out


def room_stack(name,centre,shape,tiers,side,turn,signature,arc=1.):
    """A section through a particular terrace stack, with actual rooms visible behind curved glass."""
    ring=cyclic_outline(shape);total=len(ring);parts=Sections()
    cx,cy=centre
    for index,(z,rx,ry,dx,dy) in enumerate(tiers):
        height=tiers[index+1][0]-z if index+1<len(tiers) else 3.65
        yaw=turn+sin(index*.45)*.07
        def pt(i,scale,h,shift=0.):
            v=ring[i%total];vx=v.x*rx*scale;vy=v.y*ry*scale
            return Vector((cx+dx+vx*cos(yaw)-vy*sin(yaw),cy+dy+vx*sin(yaw)+vy*cos(yaw),z+h+shift*v.x))
        edge=[(-.58,.91),(-.35,.982),(-.13,1.009),(.035,1),(.13,.986)]
        parts.strip("GravityAlloy",[[pt(i,s,h) for i in range(total)] for h,s in edge])
        parts.strip("SatinNickel",[[pt(i,s,h) for i in range(total)] for h,s in [(-.14,1.011),(-.08,1.012),(-.05,1.008)]],caps=False)
        # Tint only one elevation, using the side facing the rail.
        if index%3==1:
            near=[i for i in range(total) if side*ring[i].y>.20]
            for j in near:
                parts.strip(signature,[[pt(i,1.012,-.28),pt(i,1.014,-.20)] for i in (j,j+1)],loop=False,caps=False)
        depth=.77 if index%3 else .69
        for j in range(total):
            end=j+1
            across=side*ring[j].y
            alcove=across>-.37 and ((j//3+index)%8 not in (0,7))
            if not alcove:
                parts.strip("GravityAlloy",[[pt(i,depth,.11),pt(i,depth+.018,.11),
                                             pt(i,depth+.013,height-.52),pt(i,depth,height-.43)] for i in (j,end)])
                continue
            glass=depth+.11
            parts.strip("DichroicGlass",[[pt(i,glass,.16),pt(i,glass+.006,.16),
                                         pt(i,glass+.006,height-.55),pt(i,glass,height-.54)] for i in (j,end)])
            # A warm room behind two layers of architecture, with vertical reveals between rooms.
            facing=across>.10
            lit=(j//3+2*index)%7
            wall_mat=("ChamberLantern" if lit in (0,2,5) else "InductionViolet" if lit in (1,4) else "VioletAlloy") if facing else "VioletAlloy"
            parts.strip(wall_mat,[[pt(i,.62,.34),pt(i,.62,height-.76)] for i in (j,end)],loop=False,caps=False)
            if abs(cy)<46 and across>.07 and (j+index)%3!=0:
                # Set each equipment cabinet back behind a perforated screen. Depth and its own interior
                # light remain readable through the passenger glass when the concourse is empty.
                for k in (0,1,2,3):
                    left=.10+k*.20;right=left+.08;h0=.36+.23*((j+k)%3);h1=height-.79
                    def bay(q,r,h):return pt(j,r,h).lerp(pt(end,r,h),q)
                    parts.strip("VioletAlloy",[[bay(q,.647,h0),bay(q,.686,h0+.04),bay(q,.688,h1-.12),bay(q,.656,h1)]
                                              for q in (left,right)])
                    if (j+index+k)%4==0:
                        parts.strip(signature,[[bay(q,.690,h0+.24),bay(q,.690,h0+.31)] for q in (left,right)],
                                    loop=False,caps=False)
                parts.strip("AmberGlass",[[pt(i,.68,height-.78),pt(i,.75,height-.73)] for i in (j,end)],loop=False,caps=False)
                if j%3==1:
                    parts.strip("WarmChamber",[[pt(i,.68,height-.84),pt(i,.75,height-.80)] for i in (j,end)],loop=False,caps=False)
                if (j+2*index)%6 in (0,2):
                    for angle in (.22,.46,.7):
                        base=pt(j,.70,.22).lerp(pt(end,.70,.22),angle)
                        top=pt(j,.70,height-.77).lerp(pt(end,.70,height-.77),min(.99,angle+.16))
                        arm=(pt(end,.7,.20)-pt(j,.7,.20)).normalized()*.036
                        parts.strip("GateIridescent",[[base-arm,base+arm],[top-arm,top+arm]],loop=False,caps=False)
            if j%3==0:
                v=pt(j,glass+.006,.13);w=pt(j,glass+.006,height-.47)
                d=(pt(end,glass,.13)-v).normalized()*.064
                parts.strip("SatinNickel",[[v-d,v+d,pt(j,.65,.14)+d,pt(j,.65,.14)-d],
                                          [w-d,w+d,pt(j,.65,height-.47)+d,pt(j,.65,height-.47)-d]])
            if (j+index)%5==0:
                parts.strip("WarmChamber",[[pt(i,.71,height-.57),pt(i,.78,height-.57)] for i in (j,end)],loop=False,caps=False)
            if across>.22 and j%7 in (2,3):
                # Low empty counter/balcony return. There is no baked shop imagery.
                parts.strip("WarmTitanium",[[pt(i,.72,.13),pt(i,.77,.13),pt(i,.77,.94),pt(i,.72,.98)] for i in (j,end)])
    parts.finish(name)


def datum_road():
    group("GravityWallStreet",(24,-6,0))
    # Street markings and wheel grooves turn upright on the smooth side of the occupied slab.
    def sw(p):return Vector((p[0],p[1],p[2]))
    centre=[(6,-8.9,-20),(17,-6.4,-7),(23,-5.8,4),(29,-7.8,16),(31,-12.0,27)]
    promenade("Gravity-cut vertical maintenance street",centre,[2.30,2.14,2.23,2.62,3.36],
               [84,87,89,92,87],False,"GlassAqua")
    for k in (-1,0,1):
        p=path([(x,y+.14,z+k*.03) for x,y,z in centre],12);parts=Sections()
        for i in range(2,len(p)-3,5):
            a,n=frame(p,i,radians(88));e,d=frame(p,i+2,radians(88))
            rr=[]
            for v,u,vn in ((p[i],a,n),(p[i+2],e,d)):
                off=k*.52
                rr.append([v+u*(off-.06)+vn*.21,v+u*(off+.06)+vn*.21,v+u*(off+.06)+vn*.227,v+u*(off-.06)+vn*.227])
            parts.strip("WarmChamber" if k==0 else "GlassViolet",rr)
        parts.finish("Unstaffed lane induction strips")
    room_stack("West pocket market and empty inspection booths",(24,-16.7),courtyard,
        [(-22,13,8,1,-.8),(-18.1,15,9,1,-.4),(-13.9,15.8,9.3,0,-.4),(-10.3,15.5,9.4,-.5,-.5),
         (-6.45,15.2,9.1,-1,0),(-2.5,14.1,9.3,-.4,.4),(1.25,13.4,9.6,.2,.3),(5.25,15.7,9.7,.9,-.5),
         (9.18,16.0,9.5,2,-.8),(12.95,15.5,8.6,2.9,-.6),(17.0,14.0,8.1,3.7,-1.1),(20.8,12.1,7.1,4.4,-1.7)],
         1,.045,"TransitMagenta")
    for y in [-13.7,-16.5]:
        strut("Split gravity spine in the face of the exchange",[(8,y,-29),(12,y+.7,-13),(18,y+1.0,1),
               (24,y+1.5,12),(30.2,y,25.5)],[1.46,1.16,.89,.74,.30],[1.63,1.33,1.06,.67,.28],"SatinNickel",.47)


def west_arcades():
    group("GravityExchangeWings",(62,-21,4))
    room_stack("Aft transfer hall, crescent plan",(70,-40.5),cantilever,
        [(-24,12,9,0,0),(-19.5,14,11,.8,.9),(-15.3,16,10.5,.3,1.4),(-11.2,17.3,10.1,-.5,1.5),
         (-6.8,16.6,10,-.9,1.1),(-2.1,16.2,9.4,-.35,.9),(2.0,16.7,8.8,1.3,0),
         (6.1,18.4,9.5,2.1,-.2),(10.4,20.5,9.4,3.6,-1.5),(15.1,22.0,9.3,4.6,-1.5),
         (19.9,20.0,9.7,6.1,-1.8),(24.6,17.3,8.9,7.9,-2.6),(30.1,14.2,7.3,10.5,-3.3)],1,-.19,"GlassAqua")
    room_stack("Shut circuit archive above the west splice",(109,-19),fork,
        [(-22,13,8,-5,0),(-17,13.3,8.2,-3.3,-.2),(-12.5,14,9,-1,-.8),(-8,15.1,8.9,.6,1.2),
         (-3.2,14.2,8.8,1.8,1.4),(1.3,14.3,8.2,2.5,1.1),(5.9,15,9.5,3.4,1.7),
         (10.3,15.7,10,3.1,.8),(14.9,17.2,10.4,2.2,0),(19.6,16,8.8,.8,-.5),
         (24.3,14,7.5,-.3,-1.1),(29.7,12,6.6,-1.5,-1.2)],1,.26,"GlassViolet")
    strut("Bifurcated archive support",[(89,-18,-42),(89,-15,-20),(89,-13,-5),(100,-11,6),(116,-9,17)],
          [3.8,3.3,2.4,2.0,.54],[4.1,3.5,2.4,1.8,.65],"GravityAlloy",.4)


def east_atria():
    group("GravityEastAtria",(69,24,0))
    room_stack("East concourse, undercut mirrored atrium",(54,31),lens,
        [(-40,13,8,0,2),(-35,14.2,8.3,.8,1.7),(-30,15.3,9.5,1.8,1.3),
         (-25,17,10.4,2.5,.8),(-20,18.0,11.4,3.1,.4),(-15.2,18.6,11.8,3.8,-.6),(-10.4,17.2,10,4.6,.1),
         (-5.6,13.1,8.5,5.8,1.8),(-1.1,11.5,7.4,7.3,2.6),(3.7,14.3,8.6,8.2,2.4),
         (8.5,18.2,10.1,9.7,2.5),(13.4,20.1,10.5,10.6,2.1),(18.3,17.4,9.6,11.6,2.8),
         (23.4,15.2,8.4,12.8,3.4)],-1,-.25,"TransitMagenta")
    room_stack("Outer stacked coolant gardens, now sealed",(119,49),fork,
        [(-29,20,12,-4,2),(-23.7,21.4,13.2,-5,1),(-18,22.1,14.1,-5,0),(-13,21.4,13.9,-3.7,1),
         (-7.5,18,11.4,-1,1.2),(-2,17.4,10.8,1.2,2.4),(3.5,16.8,10.2,3,3.1),(9,15.5,9.8,3.7,3.4),
         (15,17.3,10.8,4.9,3.1),(20.4,18.2,11.4,6,3.7),(26.5,16.3,9.8,6.9,4.6),(32,14,8,8,5.5)],-1,.32,"GlassAqua")


def ribbons():
    group("GravityCrossings",(60,0,0))
    promenade("Inverted upper market transit ribbon",[(4,-18,22),(20,-14,20.5),(35,-7,17.9),
               (48,3.8,22.1),(64,9,28.1),(83,20.4,36.2)],
              [2.42,2.29,2.05,2.41,3.25,4.0],[-26,-21,-13,12,23,5],True,"TransitMagenta")
    promenade("Empty lower passage in the first drop",[(5,23,-25),(28,17,-17),(45,10.8,-11),
               (62,11.7,-12.3),(85,18.7,-8.0),(96,28.3,-4.5)],
              [2.6,2.5,2.13,2.0,2.28,2.82],[5,1,-6,-11,9,6],True,"GlassAqua")
    promenade("Half twisting exchange link",[(66,-26,9),(76,-10,11.2),(89,3.6,9.9),
               (99,12.6,12.2),(114,16.8,22),(130,28,26)],
              [2.5,2.4,2.2,2.35,3.0,3.3],[7,17,28,19,5,-5],True,"GlassViolet")
    promenade("Under-city service street",[(28,-29,-20),(65,-9,-20),(93,8,-23),(122,33,-20),
               (164,43,-15)],[3.9,4.3,4.0,3.7,4.7],[0,2,0,-4,0],True,"WarmChamber")
    for i,(x,y) in enumerate([(39,-21.0),(55,10.8),(89,-8.8),(118,12.8)]):
        sign=1 if y>0 else -1
        strut("Hollow-bladed transfer spine "+str(i+1),[(x-13,y+sign*12,-35),(x-8,y+sign*6,-18),
              (x,y,-1),(x+2.8,y+sign*.8,7.6),(x+12,y+sign*12,19)],
              [1.8,2.6,1.4,1.05,.57],[2.8,2.45,1.45,1.06,.53],"SatinNickel",-.42*sign)
        strut("Return fork bracing a second gravity direction",[(x-8,y+sign*6,-18),(x-1.2,y+sign*2,-5.5),
              (x+6.9,y+sign*4.4,2.5),(x+14.2,y+sign*4.7,4.8)],[1.1,.96,1.21,.41],
              [1.32,.98,1.05,.42],"GravityAlloy",.36*sign)


def skyline():
    group("GravityDeepCity",(155,-25,0))
    for k,(x,y,z,bays,sway,typ) in enumerate([
        (7,-47,-19,14,-.7,cantilever),(31,54,-44,19,.5,fork),(66,-61,-42,22,.75,lens),
        (89,78,-41,17,-.54,courtyard),(133,-59,-34,20,-.74,fork),(155,89,-43,16,.57,lens),
        (177,-34,-34,17,.64,courtyard),(200,5,-29,15,-.43,cantilever),(216,105,-40,21,.36,fork),
        (246,-22,-35,23,-.68,lens),(259,86,-45,20,.67,courtyard)]):
        levels=[]
        for i in range(bays):
            t=i/(bays-1);w=(12.7+3.9*sin(k*2.2+t*4.1))*(1-.34*t+.08*sin(i*1.8))
            levels.append((z+i*(4.1+(k%3)*.43),w,w*(.62+.12*sin(k)),sway*i*.68,2*sin(t*3+k)))
        room_stack("Distant empty district "+str(k+1),(x,y),typ,levels,1 if y<0 else -1,k*.373,"GlassViolet" if k%3 else "GlassAqua")
    for index,site in enumerate(city_towers):
        upper_district(index,*site)
    for label,pts,ws,roll,trim in [
        ("Elevated photon interchange",[(35,-22,15),(56,-13,12),(72,1,12.8),(90,12,18),(116,33,31)],
         [2.2,1.9,1.5,1.9,3.2],[-11,-9,11,21,28],"TransitMagenta"),
        ("Vacuum loop below the market",[(28,20,-20),(45,10,-17),(71,-2,-14),(105,-19,-3),(134,-30,17)],
         [3,2.8,3.1,2.6,2.3],[15,8,-4,-18,-31],"GlassAqua"),
        ("High archive transfer",[(92,-58,47),(108,-25,44),(139,6,47),(164,18,59),(191,44,77)],
         [2.9,2.1,2,2.7,3.3],[19,9,4,-12,-18],"GlassViolet")]:
        promenade(label,pts,ws,roll,True,trim)


def upper_district(idx,name,cx,cy,rx,ry,bed,crest,turn,lean):
    g=Sections();n=30;storeys=round((crest-bed)/(3.9+.32*(idx%3)))
    def pt(j,u,r,z=0):
        a=tau*j/n
        angle=a+turn*u+.13*sin(4.7*u+idx)
        recess=.80+.18*abs(cos(a*1.5+.23*idx))+.11*cos(a*3+idx*.56)
        crown=1+.16*sin(5.6*u+idx)-.29*u**3
        core=1-.14*(.5+.5*cos(a*2+idx))*max(0,(u-.59)/.41)
        taper=1-.31*max(0.,(u-.80)/.20)*(1+.45*cos((a+idx)*2))
        return Vector((cx+lean*u+rx*crown*recess*core*taper*r*cos(angle),
                       cy+3.3*sin(u*3.67+idx)+ry*crown*recess*taper*r*sin(angle),
                       bed+u*(crest-bed)+z))
    for j in range(n):
        for level in range(storeys):
            u=level/storeys;v=(level+1)/storeys
            k=(j*17+level*7+idx*23)%39
            skin="NightLaminated" if k<13 else "NightAmber" if k<24 else "NightAmethyst" if k<33 else "NightIce"
            g.strip(skin,[[pt(i,u,.965,.18),pt(i,v,.964,-.45)] for i in (j,j+1)],loop=False,caps=False)
            # The slab edges are short segments, exposing a mullion recess and the true thickness of the floor.
            g.strip("VioletAlloy",[[pt(i,v,1,-.53),pt(i,v,1.021,-.34),pt(i,v,1.019,-.10),pt(i,v,.958,.02)]
                                  for i in (j,j+1)])
            if level%8 in (2,3) and (j+idx)%5!=0:
                g.strip("TransitMagenta" if (idx+j//6)%2 else "GlassAqua",
                        [[pt(i,v,1.023,-.327),pt(i,v,1.023,-.24)] for i in (j,j+1)],loop=False,caps=False)
            if j%2==(idx%2):
                g.strip("SatinNickel",[[pt(j,u,.965,.06),pt(j+.045,u,1.008,.06),pt(j+.095,u,.969,.06)],
                                       [pt(j,v,.965,-.34),pt(j+.045,v,1.008,-.34),pt(j+.095,v,.969,-.34)]])
        if (j+idx)%5==0:
            ribs=[]
            for k in range(35):
                t=k/34;q=j+2.15*sin(t*3.51+idx*.61);wd=.20+.34*(1-t)**2
                ribs.append([pt(q-wd,t,.995),pt(q-wd*.71,t,1.12),pt(q+wd*.37,t,1.17),pt(q+wd,t,1.02)])
            g.strip("WarmTitanium" if (j+idx)%2 else "GravityAlloy",ribs)
    g.strip("GravityAlloy",[[pt(i,1,r,h) for i in range(n)] for r,h in [(1,-.18),(1.012,.06),(.90,.45),(.4,.84)]])
    g.finish(name+" | curved curtain wall, enclosed stories and torsion columns")


def lathe(name,centre,levels,mat,n=72):
    cx,cy,cz=centre
    return solid(name,[[(cx+r*cos(j*tau/n),cy+r*sin(j*tau/n),cz+z) for j in range(n)] for r,z in levels],mat)


def crown():
    group("GravityBellCrown",bell_anchor)
    x,y,z=169.,62.,39.9
    lathe("Slit bronze resonator, recessed lip and open sound bowl",(x,y,z),
          [(0,5.83),(1.33,5.79),(1.91,5.37),(2.26,4.37),(2.62,2.55),
           (3.16,1.28),(3.89,.41),(4.86,-.08),(4.93,-.29),(4.70,-.42),
           (4.28,-.31),(3.04,.58),(2.42,1.78),(1.87,3.11),(.95,4.48),(0,4.53)],
          "WarmTitanium",96)
    lathe("Suspended striker visible in the opening",(x,y,z),[(.12,4.54),(.13,.05),(.44,-.40),
           (.54,-.81),(.42,-1.32),(.15,-1.53),(.02,-1.55)],"RotorCopper",48)
    lathe("Gold suspension spindle connecting the acoustic crown to the yoke",(x,y,z),
          [(.55,5.60),(.63,5.85),(.43,6.13),(.25,6.7),(.29,7.29)],"WarmTitanium",48)
    for i in range(11):
        t=i/10;r=2.13+3.05*(1-t)**1.67; zz=z+i*.55+.11*sin(t*pi)
        lathe("Levitated tuned bronze lamination "+str(i+1),(x,y,zz),
              [(r-.18,-.108),(r-.025,-.087),(r+.04,-.023),(r+.025,.075),(r-.13,.14),(r-.26,.083),(r-.26,-.067)],
              "WarmTitanium",80)
        lathe("Induction firing line "+str(i+1),(x,y,zz),
              [(r+.029,-.05),(r+.046,-.024),(r+.049,.004),(r+.029,.030)],"WarmChamber",80)
    room_stack("Signal exchange beneath the mast",(x,y),lens,
              [(-26,15,13,-1,1),(-17,16,12,-2,-1),(-8,14.7,11.1,0,1.5),(.4,13,10,.8,.4),
               (8.3,13.7,10.5,1.4,-1.2),(15.8,15,12,1.6,-1.5),(22.4,13.4,11.4,.7,-.6)],
               -1,.2,"WarmChamber")
    for s in (-1,1):
        strut("Separated shoulder of the bell mast",[(x+5,y+s*12,-24),(x+1,y+s*9.7,4),
               (x+.3,y+s*11.8,25),(x,y+s*9.9,39),(x,y+s*8,47.7),(x-2.7,y+s*5.2,51.3)],
               [2.6,2.0,2.8,1.40,.9,.14],[3.9,3.3,2.7,1.55,1.12,.16],"SatinNickel",s*.23)
    promenade("Suspended conductor yoke",[(x,y-9.3,47.4),(x,y-4.8,47.8),(x,y,47.28),(x,y+4.7,47.7),(x,y+9.4,47.4)],
              [.56,.71,.96,.78,.54],[0,0,0,0,0],False,"GlassAqua")


def optical_arcades():
    group("GravityPrismaticArcades",(59,-6,2))
    # Projecting light-guide glass follows different gravity directions on the four concourses.
    routes=[
        ([(5,-8,-8),(18,-6.0,-2),(28,-6.8,6.0),(32,-10,16),(35,-15,25)],1.4,-1),
        ([(18,-14,21),(28,-8,19.2),(36,-6.1,17.9),(46,2.5,21.7),(53,6.1,24.1),(65,9.6,28.2)],1.47,1),
        ([(39,-13,-14),(53,-10,-9),(65,-8.8,-4.6),(73,-12.2,.8),(80,-17,8.3)],1.85,-1),
        ([(52,16,2.8),(63,12.3,4.3),(76,10.3,6.5),(87,11.7,11.5),(93,16,17.6)],1.84,1),
        ([(81,-16,13),(93,-4.4,15),(106,6.2,17.4),(119,13.6,20.1),(128,19.5,25.4)],1.17,-1),
        ([(83,16,-13),(94,12.3,-9),(108,13.3,-7),(121,16,-1.8),(131,23,4.4)],1.72,1)]
    for idx,(route,height,side) in enumerate(routes):
        pts=path(route,9);g=Sections()
        frames=[frame(pts,i,.18*side*sin(i/len(pts)*pi*1.38)) for i in range(len(pts))]
        def pt(i,level,offset):
            a,n=frames[i];t=i/(len(pts)-1)
            return pts[i]+a*side*(offset+.35*level*level)+n*height*(level*(.84+.18*sin(t*7+idx)))
        for i in range(0,len(pts)-1,2):
            nxt=min(len(pts)-1,i+2)
            for h0,h1,mat,ofs in [(0,.13,"VioletAlloy",.01),(.14,.88,"TransitPrism",.035),
                                   (.895,.935,"FootfallOptic",.045),(.946,1,"SatinNickel",.012)]:
                g.strip(mat,[[pt(k,h0,ofs),pt(k,h0,ofs+.048),pt(k,h1,ofs+.068),pt(k,h1,ofs)]
                             for k in range(i,nxt+1)])
            if i%4==0:
                g.strip("WarmTitanium",[[pt(k,.06,-.026),pt(k,.06,.042),pt(k,.99,.31),pt(k,.99,.26)]
                                        for k in (i,min(i+1,nxt))])
        g.finish("Polarised collector ribbons over transit "+str(idx+1))
    folded_arcades()


def folded_arcades():
    """Rooms turn with the street. Each has a real sill, hollow interior and service hardware."""
    for name,knots,banks,side in [
        ("Overturned watchmakers' arcade",
         [(8,-27,-17),(20,-21,-8),(31,-18.9,.75),(39,-19.5,5.8),(46,-23,11.2),(46,-28,17.5)],
         [17,32,53,73,89,98],-1),
        ("South cable-car exchange",
         [(32,16,-10),(42,10,-3),(55,9.8,1.3),(66,10.2,3.7),(77,15,6.6),(87,21,12.4)],
         [-17,-26,-38,-59,-77,-91],1),
        ("Upper far-side switchback",
         [(70,-21,5.2),(79,-15,9),(87,-7,12.5),(94,1,15.9),(101,7,20.1),(111,15,25.2)],
         [19,14,2,-12,-27,-45],-1)]:
        pts=path(knots,12);g=Sections()
        frames=[]
        for i in range(len(pts)):
            u=i/12;j=min(int(u),len(banks)-2);t=u-j
            frames.append(frame(pts,i,radians(banks[j]*(1-t)+banks[j+1]*t)))
        def at(i,across,height):
            a,n=frames[i]
            return pts[i]+a*(side*across)+n*height
        # A public walkway and two continuous conductors bend into the plane of the facade.
        for profile,mat in [
            ([(-1.65,.02),(1.65,.02),(1.86,-.16),(1.17,-.57),(-1.45,-.49)],"VioletAlloy"),
            ([(-1.66,.02),(-1.71,.095),(-1.83,.04),(-1.79,-.11)],"RotorCopper"),
            ([(-1.81,-.13),(-1.83,-.085),(-1.75,-.06),(-1.73,-.12)],"TransitMagenta")]:
            g.strip(mat,[[at(i,a,h) for a,h in profile] for i in range(len(pts))])
        for j,i in enumerate(range(0,len(pts)-4,4)):
            # The bay entrance opens toward the runner, with equipment set behind the glazing.
            for profile,mat in [
                ([(.43,.075),(2.36,.075),(2.36,.23),(.39,.23)],"WarmTitanium"),
                ([(.33,2.40),(.81,2.73),(2.45,2.61),(2.46,2.36)],"VioletAlloy"),
                ([(.29,2.36),(.35,2.43),(.43,2.39),(.40,2.33)],"FootfallOptic" if j%5==1 else "AmberGlass"),
                ([(2.31,.22),(2.41,.22),(2.41,2.40),(2.31,2.40)],"VioletAlloy"),
                ([(.68,.29),(.71,.29),(.80,2.29),(.76,2.29)],"DichroicGlass")]:
                g.strip(mat,[[at(k,a,h) for a,h in profile] for k in range(i,i+4)])
            g.strip("WarmTitanium",[[at(k,.51,.22),at(k,2.31,.22),at(k,2.31,2.39),at(k,.62,2.39)]
                                    for k in (i,i+1)])
            for h,mat in ((.69,"RotorCopper"),(1.12,"VioletAlloy"),(1.87,"ChamberLantern")):
                g.strip(mat,[[at(k,1.53,h),at(k,2.31,h),at(k,2.31,h+.10),at(k,1.53,h+.10)]
                             for k in (i+1,i+3)])
            # Three-dimensional annular contacts across the inclined face reveal the changing gravity axis.
            a,n=frames[i+2]
            tangent=(pts[i+3]-pts[i+1]).normalized()
            centre=at(i+2,1.75,1.47)
            g.strip("WarmChamber" if j%3!=1 else "GlassAqua",
                    [[centre+tangent*(rad*cos(tau*k/16))+n*(rad*sin(tau*k/16))+a*side*ofs
                      for k in range(16)] for rad,ofs in ((.20,.016),(.24,0),(.258,.022),(.21,.042),(.20,.016))])
        g.finish(name)


def build_iron():
    datum_road();west_arcades();east_atria();ribbons();optical_arcades();skyline();crown();market_landings()


def market_landings():
    x,y,z,bearing=market_site;group("GravityMarketLandings",(x,y,z))
    a=radians(bearing)
    def P(u,v,h):return Vector((x+u*cos(a)-v*sin(a),y+u*sin(a)+v*cos(a),z+h))
    g=Sections()
    plan=[(-8.5,-12.3),(-5.8,-13.1),(4.9,-12.9),(7.6,-10.4),(7.8,1.8),(6.4,4.55),
          (2.5,5.1),(-1.9,4.4),(-4.3,1.7),(-8.35,-6.15),(-8.8,-9.6)]
    rim=cyclic_outline(plan,5)
    for mat,profile in (("GravityAlloy",[(.90,-1.35),(1,-.49),(1,-.12),(.99,.039)]),
                        ("WarmTitanium",[(.999,-.43),(1.012,-.39),(1.012,-.29),(1.002,-.26)]),
                        ("TransitPrism",[(.971,-.84),(.978,-.77),(.98,-.72),(.97,-.73)])):
        g.strip(mat,[[P(u*s,v*s,h) for u,v in rim] for s,h in profile])
    for j,(u,v) in enumerate(((-5.5,-9.7),(5.0,-8.4),(4.2,1.4))):
        p=[P(u+1.9,v-2.,-25),P(u+1.1,v-.85,-15),P(u+.58,v+.2,-5.7),P(u,v,-.85)]
        strut("Seat and gravity bearing of the market "+str(j+1),p,[1.12,.94,.83,1.53],[1.68,1.12,1.05,1.54],"SatinNickel",.30*j)
        for k in range(6):
            e=P(u+.69*cos(tau*k/6),v+.69*sin(tau*k/6),-1.03)
            lathe("Underslung torqued mounting collar",e,[(.21,-.19),(.22,-.075),(.17,0)],"RotorCopper",16)
    g.finish("Flared market floor, copper expansion joint and collector")


def save_world(name):
    import json
    dst=project/"ExternalArt/NorthBridge";dst.mkdir(parents=True,exist_ok=True)
    fbx=project/"Saved/SourceArt/NorthBridge";fbx.mkdir(parents=True,exist_ok=True)
    for key,(coll,origin) in stage.items():
        if key in ("GravityBellCrown","CloudBellCrown"):
            from mathutils import Matrix
            for o in coll.objects:o.data.transform(Matrix.Diagonal((1.35,1.35,1.22,1.)))
        bpy.ops.object.select_all(action='DESELECT')
        for o in coll.objects:o.select_set(True)
        bpy.context.view_layer.objects.active=next(iter(coll.objects))
        bpy.ops.export_scene.fbx(filepath=str(fbx/(key+".fbx")),use_selection=True,object_types={'MESH'},
            axis_forward='-Y',axis_up='Z',apply_unit_scale=True,mesh_smooth_type='FACE',add_leaf_bones=False)
    for key,(coll,org) in stage.items():
        if key in ("GravityBellCrown","CloudBellCrown"):org=Vector(bell_site)
        for o in coll.objects:o.location+=Vector((org.x,-org.y,org.z))
    if name in ("GravityCity","ReturningSpring"):
        landmark,site=("FoldedMarketArcade",market_site) if name=="GravityCity" else ("CloudBellGate",gate_site)
        library=project/"ExternalArt"/landmark/(landmark+".blend")
        with bpy.data.libraries.load(str(library),link=True) as (available,loaded):
            loaded.meshes=[landmark]
        mesh,=loaded.meshes
        placed=bpy.data.objects.new(landmark,mesh);bpy.context.scene.collection.objects.link(placed)
        placed.location=(site[0],-site[1],site[2]);placed.rotation_euler.z=-radians(site[3])
        mesh.library.filepath="//"+os.path.relpath(library,dst).replace("\\","/")
    # Preserve relative links to the scan sources shared by the two district files.
    for im in bpy.data.images:
        if not im.library and not im.packed_file and im.source=="FILE" and im.filepath:
            im.filepath="//"+os.path.relpath(bpy.path.abspath(im.filepath),dst).replace("\\","/")
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(dst/(name+".blend")),compress=True)
    placement={key:[round(v*100,3) for v in (bell_site if key in ("GravityBellCrown","CloudBellCrown") else origin)]
               for key,(_,origin) in stage.items()}
    (dst/(name+"_placement.json")).write_text(json.dumps(placement,indent=2)+"\n",encoding="utf-8")
    print("DISTRICT_BUILT",name,len(stage),sum(len(c.objects) for c,o in stage.values()),flush=True)


if __name__=="__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system="METRIC"
    build_iron()
    save_world("GravityCity")
