"""Cliff-bound architecture, broken jade and the climbing spring of Old North Bridge."""
import sys
from pathlib import Path
from math import sin,cos,pi,tau
import math
import random
import bpy
from mathutils import Vector
from mathutils import noise

sys.path.insert(0,str(Path(__file__).resolve().parent))
import northbridge_district as d
from northbridge_district import group,surface,solid,Sections,path,frame
from bridgehead_layout import valley_opening,karst_sites,gate_site

WEST=[(-37,15,-4,35),(-12,9,-1,26),(9,6,-.8,21),(25,7.6,-1.2,25),(46,12,-2.8,33),
      (63,19,-4.4,41),(82,14,-1.2,35),(109,11,-.6,47),(129,15,-3.5,39),
      (152,22,-4,51),(183,24,-1,45),(208,31,-5,63),(247,40,-3,59)]
EAST=[(-37,24,-8,26),(-10,13,-3,31),(12,15,-6,29),(30,21,-9,36),(53,23,-7.4,33),
      (77,19,-4,42),(95,16,-6,47),(120,20,-4.3,46),(145,23,-2.3,56),
      (169,31,-5,64),(188,34,-3,51),(217,43,-6.1,76),(247,39,-4.4,65)]


def survey(x,side):
    table=WEST if side<0 else EAST
    i=next((j for j in range(len(table)-1) if x<=table[j+1][0]),len(table)-2)
    x0,*a=table[i];x1,*c=table[i+1]
    t=max(0,min(1,(x-x0)/(x1-x0)));t=t*t*(3-2*t)
    lip,bed,height=(a[j]*(1-t)+c[j]*t for j in range(3))
    return lip,bed,height*valley_opening(x,side)


def rock_bank(side):
    xs=[-37+j*.91 for j in range(313)]
    group("CloudWestStrata" if side<0 else "CloudEastStrata",(67,side*24,-6))
    rows=[]
    subdivisions=(1,4,4,1,5,3,1,4,3,1,5,2,1,3,1,2,3,4,4,6,2,7,4,8,3,9,5,7)
    layer_marks=[band for band,count in enumerate(subdivisions) for i in range(count)]
    for j,x in enumerate(xs):
        lip,z,h=survey(x,side);v=side
        flutes=(.61*sin(x*.38+v*4)+.30*cos(x*.93-.3)+.12*sin(x*1.59+v))
        rifts=abs(sin(x*.153+v*.52))**9
        xx=.49*sin(x*.134+.9*v)
        section=[(-2.1,-43),(-3.2,-36.8),(-2.7,-31.8),(-3,-30.9),(-1.55,-25.6),(-2.4,-22),
                 (-1.3,-21.5),(-1.55,-17.2),(-.95,-14.8),(-1.7,-13.9),(-.35,-8.4),(-1.09,-6.1),
                 (-.10,-5.7),(-.38,-2.45),(.65,-1.82),(1.74,0),(4.2,.41),(8.6,1.20),
                 (11.7,min(3.,.14*h)),(14.4,min(9.,.34*h)),(13.9,min(10.4,.41*h)),(16.2,.46*h),(18.0,.54*h),(18.5,.74*h),
                 (21.3,.77*h),(22.0,h),(26.2,.94*h),(34,.62*h),(50,.53*h)]
        row=[]
        for k,(y,dz) in enumerate(section):
            face=k<16 or k>18
            yy=lip+y+(flutes*(.63+.55*sin(k*.42))+rifts*.97 if face else .12*flutes)
            zz=z+dz+(.47*flutes+.19*sin(x*.48+k*.43) if k<16 else
                      (.19*flutes if k<20 else (2+max(0,k-21)*.61)*flutes+1.34*sin(x*.16+k*.66)))
            row.append((x+xx*sin(k*.52),side*yy,zz))
        # Cut joints across each long face. Their direction follows the bedding and continues
        # between neighbouring sections, so the skyline reads as an eroded cliff in silhouette.
        detailed=[]
        for k,(a,b) in enumerate(zip(row,row[1:])):
            a,b=Vector(a),Vector(b)
            # Identical vertex count at every x makes the limestone strata continuous.
            detail=subdivisions[k]
            for i in range(detail):
                t=i/detail;p=a.lerp(b,t);zface=p.z
                fracture=sin(x*.52+zface*.087+1.39*sin(x*.128+zface*.19))
                rib=abs(fracture)**.53
                overhang=.43*sin(zface*.83+x*.095+side*1.63)+.24*sin(zface*.37-x*.074)
                toward=(.83-rib)*2.18+.31*sin(x*.92-zface*.26)+overhang
                gain=min(1,abs(b.z-a.z)/(abs(b.y-a.y)+.75))
                p.y+=side*toward*gain
                p.z+=.22*sin(x*.58+p.y*.83)*(.3+.70*(1-gain))
                detailed.append((p.x,p.y,p.z))
        row=detailed+[row[-1]]
        row.append((x,side*(lip+53),-57))
        row.append((x,side*(lip-1.1),-57))
        rows.append(row)
    # An enclosed landmass gives both banks outward-facing strata from every camera height.
    bank=solid("Continuous folded limestone from the ravine bed to the crest",rows,"KarstStratum",True)
    bank.data.materials.append(d.b.material("CliffChalk"))
    ring=len(rows[0])
    for poly in bank.data.polygons:
        if len(poly.vertices)==4:
            row_band=min(i%ring for i in poly.vertices)
            poly.material_index=int(row_band<len(layer_marks) and layer_marks[row_band] in (2,5,9,11,14,16,19,23,25))
    # Four inner ledges overhang the eroded base. They continue into the same cliff at both ends.
    for k,(x0,length,depth,height) in enumerate([(14,16,2.3,-5),(51,24,2.7,-9),(112,27,3.5,-6),(155,22,2.8,-12)]):
        r=[]
        for j in range(27):
            t=j/26;x=x0+length*t;l,z,_=survey(x,side);b=depth*sin(pi*t)**.68
            r.append([(x,side*(l+.8),z+height+.47),(x,side*(l-b),z+height+.29),
                      (x,side*(l-b-.31),z+height-.20),(x,side*(l-b+.63),z+height-1.32),(x,side*(l+1.2),z+height-1.62)])
        solid("Projecting sediment ledge "+str(k+1),r,"CliffChalk",False)


def member(batch,mat,a,b,width,depth):
    a,b=Vector(a),Vector(b);v=(b-a).normalized();n=Vector((0,0,1)).cross(v)
    if n.length<.005:n=Vector((1,0,0))
    n.normalize();t=v.cross(n).normalized()
    w,h=width*.5,depth*.5
    coords=[(-.86,-1),(.86,-1),(1,-.80),(1,.80),(.86,1),(-.86,1),(-1,.80),(-1,-.8)]
    batch.strip(mat,[[p+n*x*w+t*y*h for x,y in coords] for p in (a,b)])


def drum(batch,mat,p,rings,n=12):
    x,y,z=p
    batch.strip(mat,[[(x+r*cos(tau*j/n),y+r*sin(tau*j/n),z+h) for j in range(n)] for h,r in rings])


def pavilion(name,x,y,z,rx,ry,wall,heading=0,high=False):
    g=Sections();ca,sa=cos(heading),sin(heading)
    def P(a,b,h):return Vector((x+a*ca-b*sa,y+a*sa+b*ca,z+h))
    def beam(mat,a,b,w,h):member(g,mat,P(*a),P(*b),w,h)
    height=3.25 if wall else 2.72
    if high:height*=1.25
    # Floor edges and structural railing are separate from the roof pavilion above.
    for shift in (-.15,.11):
        aa=rx+.13;bb=ry+.12;he=.27 if shift<0 else .11
        g.strip("PaleCut" if shift<0 else "MapleHeartwood",
                [[P(ax*aa,ay*bb,h) for ax,ay in [(-1,-1),(1,-1),(1,1),(-1,1)]] for h in (shift-he,shift)])
    bays=3 if rx>3.9 else 2
    for a in [-rx+2*rx*k/bays for k in range(bays+1)]:
        for s in (-1,1):
            b=s*(ry-.16);pt=P(a,b,0)
            drum(g,"BlueFlag",pt,[(-.16,.26),(.13,.31),(.24,.29),(.34,.219)],12)
            drum(g,"TeaLacquer",pt,[(.30,.204),(.65,.216),(height-.44,.171),(height-.32,.188)],16)
            for t in range(3):
                over=.26+.17*t
                beam("MapleHeartwood",(a-over,b,height-.36+t*.12),(a+over,b,height-.36+t*.12),.25,.145)
                beam("TeaLacquer",(a,b-over*.80,height-.30+t*.12),(a,b+over*.80,height-.30+t*.12),.20,.133)
        if wall:
            beam("UmberEaves",(a,-ry+.14,.17),(a,ry-.14,.17),.16,.2)
    for s in (-1,1):
        beam("MapleHeartwood",(-rx-.40,s*ry,height+.05),(rx+.40,s*ry,height+.05),.263,.31)
    for end in (-1,1):
        beam("TeaLacquer",(end*rx,-ry-.38,height+.08),(end*rx,ry+.38,height+.08),.275,.31)
    if wall:
        for k in range(bays):
            left=-rx+2*rx*k/bays+.29;right=-rx+2*rx*(k+1)/bays-.29
            for side in (-1,1):
                by=side*(ry-.46)
                # Open central bay, paper-light end bays with timber lattice.
                if k==bays//2 and side==-1:continue
                g.strip("WindowPaper" if (k+side)%3 else "PaleCut",
                        [[P(a,by,h),P(a,by+.035,h),P(a,by+.035,h+1.77),P(a,by,h+1.77)] for a,h in [(left,.67),(right,.67)]])
                for j in range(5):
                    a=left+(right-left)*j/4
                    beam("TeaLacquer",(a,by+side*.056,.51),(a,by+side*.056,2.61),.047,.057)
                for h in [.71,.92,1.78,2.17,2.45]:
                    beam("TeaLacquer",(left,by+side*.063,h),(right,by+side*.063,h),.039,.058)
    roofx=rx+1.05;roofy=ry+1.04;rise=roofy*.77
    def roof(u,v,sign):
        w=roofx*(1-v)+(rx-ry*.46)*v
        return P(u*w,sign*roofy*(1-v),height+.23+rise*(.26*v+.74*v*v)
                 +abs(u)**4*(1-v)**1.75*(.78 if high else .54))
    for s in (-1,1):
        # Positive roof camber, rising corners, a visible timber soffit and individually seated tile courses.
        for k in range(12):
            u0=-1+2*k/12;u1=-1+2*(k+1)/12
            g.strip("JadeRoofTile",[[roof(u,v,s) for u in (u0,u1)] for v in [j/10 for j in range(11)]],loop=False,caps=False)
            g.strip("UmberEaves",[[roof(u,v,s)-Vector((0,0,.13)) for u in (u0,u1)] for v in (0,.55,1)],loop=False,caps=False)
        for k in range(23):
            u=-1+2*k/22
            rr=[]
            for j in range(10):
                v=j/9;pt=roof(u,v,s)+Vector((0,0,.018));w=.046*(1-.45*v)
                rr.append([pt+Vector((ca,sa,0))*w*q+Vector((0,0,h*w)) for q,h in [(-1,0),(-.75,.67),(0,1),(.75,.67),(1,0)]])
            g.strip("JadeRoofTile",rr,loop=False,caps=False)
            if x<173:
                nose=roof(u,0,s);lateral=Vector((ca,sa,0));out=Vector((-sa*s,ca*s,0))
                rad=.093 if high else .079
                for material,profile in (("JadeRoofTile",[(.93,-.07),(1.08,.012),(.95,.044)]),
                                         ("ThreadGold",[(.79,.047),(.85,.054),(.72,.058)])):
                    g.strip(material,[[nose+out*depth+lateral*rad*r*cos(tau*q/12)+d.up*(rad*r*sin(tau*q/12)-.035)
                                       for q in range(12)] for r,depth in profile])
            if k%2==0:
                v0=roof(u,.0,s)-Vector((0,0,.16));v1=roof(u,.48,s)-Vector((0,0,.18))
                member(g,"TeaLacquer",v0,v1,.096,.13)
        for u in (-1,1):
            rr=[]
            for v in [i/16 for i in range(17)]:
                pt=roof(u,v,s)
                rr.append([pt+Vector((ca,sa,0))*a+Vector((0,0,h)) for a,h in [(-.11,0),(-.08,.12),(0,.18),(.08,.12),(.11,0)]])
            g.strip("JadeRoofTile",rr)
            tip=roof(u,0,s);across=Vector((ca,sa,0))*u;out=Vector((-sa,ca,0))*s
            curl=path([tip-.07*across,tip+.28*across+.13*out+d.up*.14,
                       tip+.44*across+.24*out+d.up*.42,tip+.37*across+.30*out+d.up*.61],5)
            for j in range(len(curl)-1):
                t=j/(len(curl)-1)
                member(g,"ThreadGold",curl[j],curl[j+1],.099-.066*t,.097-.065*t)
        pts=[roof(-1+2*i/30,0,s) for i in range(31)]
        for a,c in zip(pts,pts[1:]):member(g,"TeaLacquer",a-Vector((0,0,.08)),c-Vector((0,0,.08)),.12,.19)
    for s in (-1,1):
        rr=[]
        for i in range(12):
            v=i/11
            left=roof(s,v,-1);right=roof(s,v,1);middle=(left+right)*.5+Vector((ca,sa,0))*s*(1-v)*.35
            rr.append([left,middle,right])
        g.strip("JadeRoofTile",rr,loop=False,caps=False)
    beam("JadeRoofTile",(-rx+.46*ry,0,height+.23+rise),(rx-.46*ry,0,height+.23+rise),.32,.32)
    g.finish(name)
    return z+height+.23+rise


def houses(side):
    group("CloudWestCliffHouses" if side<0 else "CloudEastCliffHouses",(72,side*17,0))
    buildings=[(-7,2.9,2.55,0),(9,3.3,2.3,1),(24,4.0,2.4,1),(46,4.1,2.2,2),(72,3.7,2.55,0),
               (96,4.8,2.7,1),(128,3.45,2.0,2),(151,3.6,2.6,0),(181,4.2,2.8,1)]
    if side>0:buildings=[(1,3.0,1.95,0),(18,3.4,2.4,1),(54,4.6,2.6,1),(82,3.4,2.3,0),
                         (114,4.2,2.7,2),(146,3.5,2.2,1),(176,4.8,2.55,2)]
    for i,(x,rx,ry,storeys) in enumerate(buildings):
        lip,z,h=survey(x,side)
        setback=8.9 if side<0 and x==128 else 2.4
        yy=side*(lip+setback);base=z+1.06+(1.6 if i%4==0 else .12)
        g=Sections()
        for ux in (-rx+.43,rx-.43):
            for uy in (-ry+.32,ry-.32):
                top=(x+ux,yy+uy,base-.04);low=(x+ux+.27,yy+uy+side*1.65,z-3.45)
                member(g,"MapleHeartwood",low,top,.27,.29)
                member(g,"TeaLacquer",(x+ux,yy+uy+side*1.14,z-1.7),(x+ux,yy+uy-side*.68,base-.21),.20,.22)
        g.finish("Seated cliff corbels "+str(i))
        top=pavilion("Cliff water house "+str(i),x,yy,base,rx,ry,True,.08*sin(i*.89+side),storeys>0)
        if storeys>0:pavilion("Upper air gallery "+str(i),x+.22,yy+.08,top-1.35,rx*.74,ry*.79,False,.07*sin(i*.89+side))
        if storeys==2:
            pavilion("Bell lantern pavilion "+str(i),x+.16,yy+.25,top+1.14,rx*.43,ry*.48,False)


def jade_and_spring():
    group("CloudBrokenBi",(44,-8,6))
    cx,cy,cz=44.,-10.5,3.5
    for j,(y,z,rx,rz,a0,a1,rot) in enumerate([
        (-.9,-1.1,4.3,4.45,87,265,-.10),(1.7,4.4,3.82,3.72,-115,37,.11),(-1.0,10.0,4.0,3.69,22,144,-.22)]):
        def shape(t,distance,face):
            a=math.radians(a0+(a1-a0)*t);rx1=rx*distance;rz1=rz*distance
            wave=.12*sin(t*2*pi*(2+j)+j)*sin(t*pi)
            yy=cy+y+rx1*cos(a)+wave;zz=cz+z+rz1*sin(a)
            return Vector((cx+face+.47*sin(a+t*.5)+rot*(yy-cy),yy,zz))
        rr=[]
        for i in range(61):
            t=i/60
            rr.append([shape(t,s,f) for s,f in [(1,-.16),(.967,-.45),(.612,-.43),(.56,-.20),
                                                (.565,.23),(.604,.39),(.97,.39),(1.012,.15)]])
        solid("Interrupted jade tablet with broken and honed faces "+str(j+1),rr,"AncientJade")
        ribbons=Sections()
        for level in (.68,.875):
            rows=[]
            for k in range(43):
                t=.06+.88*k/42;rad=level+.025*sin(t*4*pi+j);pt=shape(t,rad,-.454)
                pt2=shape(t,rad+.013,-.454)
                rows.append([pt,pt2,pt2+Vector((-.032,0,0)),pt+Vector((-.032,0,0))])
            ribbons.strip("PaleCut",rows)
        ribbons.finish("Low relief following the broken circumference")
    group("CloudReturningSpring",(43,-8,5))
    controls=[(47,-10,-22),(45,-8,-12),(42.7,-7.5,-3),(44,-9.7,2.3),(43.6,-8.3,6.4),
              (45.1,-12.0,10.8),(47.6,-12.4,15.6),(48.3,-8.8,20.3),(53.5,-7.4,25.5)]
    p=path(controls,13)
    for strand in range(4):
        vs=[];faces=[]
        for i,v in enumerate(p):
            t=i/(len(p)-1);w=(1.48+.61*sin(t*3*pi+strand*.43))*(1-.56*t)
            for k in range(10):
                u=-1+2*k/9
                y=u*w+.76*sin(t*4*pi+strand*.93)+.17*sin(t*21+u*2.3)
                xx=.28*sin(t*6*pi+strand*.75+u*1.3)+strand*.18+u*.24
                vs.append(v+Vector((xx,y,.10*sin(u*4+t*12))))
                if i and k:
                    a=i*10+k;faces.append((a-11,a-10,a,a-1))
        surface("Ascending silk of spring water "+str(strand),vs,faces,"MineralSpring",True)
    cuts=Sections()
    for k in range(14):
        rows=[];u=-1+2*k/13
        for i,v in enumerate(p):
            t=i/(len(p)-1);w=(1.48+.61*sin(t*3*pi+.43))*(1-.56*t)
            y=u*w+.76*sin(t*4*pi+.93)+.17*sin(t*21+u*2.3)
            xx=.28*sin(t*6*pi+.75+u*1.3)+.18+u*.24
            width=.016+.022*sin(t*pi)**2
            c=v+Vector((xx-.045,y,.10*sin(u*4+t*12)))
            rows.append([c-Vector((0,width,0)),c+Vector((0,width,0))])
        cuts.strip("SpringSpume",rows,loop=False,caps=False)
    cuts.finish("Ascending aeration threads")


def cliff_maple(name,origin,scale,seed):
    x,y,z=origin; rng=random.Random(seed);g=Sections()
    def P(v):return Vector(origin)+Vector(v)*scale
    tips=[]
    def limb(stations,radii,level,phase):
        pp=path(stations,5);rows=[]
        for i,pt in enumerate(pp):
            j=min(int(i/5),len(radii)-2);s=i/5-j;r=radii[j]*(1-s)+radii[j+1]*s
            a,n=frame(pp,i,phase)
            rows.append([P(pt+(a*cos(k*tau/10)+n*sin(k*tau/10))*r*(1+.12*sin(k*3+phase+i*.08))) for k in range(10)])
        g.strip("MapleHeartwood",rows)
        if level==0:tips.extend((Vector(stations[-2]),Vector(stations[-1]),phase) for _ in range(1));return
        trunk=Vector(stations[-1]);prev=Vector(stations[-2]);d0=(trunk-prev).normalized()
        for q in range(3 if level>1 else 2):
            a=phase+q*2.13+rng.uniform(-.38,.38);h=.24+rng.random()*.56
            direction=(d0*.47+Vector((cos(a),sin(a),h))).normalized()
            start=trunk.lerp(prev,.11+.21*q);length=(level+.58)*(.73+.39*rng.random())
            mid=start+direction*length*.55+Vector((0,0,.08))
            end=start+direction*length+Vector((0,0,.29))
            limb([start,mid,end],[radii[-2]*.50,radii[-2]*.34,.023 if level==1 else radii[-2]*.19],level-1,a+.67)
    limb([(0,0,-1.1),(-.16,.09,.23),(-.52,.46,1.87),(-.20,.77,3.25),(1.2,.55,4.22),(2.56,.22,4.54)],
         [.89,.76,.58,.43,.29,.18],3,.72)
    limb([(-.25,.52,2.9),(-.86,1.02,3.72),(-1.73,1.12,4.29),(-2.55,.74,4.54)],[.35,.29,.21,.14],3,2.45)
    for k in range(6):
        a=k*tau/6+.31
        limb([(.23*cos(a),.23*sin(a),.44),(1.16*cos(a),.99*sin(a),-.18),(2.33*cos(a+.17),2*sin(a+.17),-.48)],
             [.31,.17,.025],0,a)
    leaves={k:([],[]) for k in ("MapleCarmine","MapleVermilion","MapleSun")}
    outline=[(0,-.30),(-.50,-.43),(-.36,-.11),(-.88,.16),(-.52,.23),(-.62,.75),(-.25,.47),
             (0,1),(.18,.46),(.59,.74),(.53,.23),(.88,.15),(.37,-.09),(.52,-.37)]
    for mid,end,phase in tips:
        if end.z<1.8:continue
        for q in range(45):
            t=rng.random();a=phase+rng.uniform(-2.6,2.6)
            stem=mid.lerp(end,t)+Vector((rng.uniform(-.35,.35),rng.uniform(-.4,.4),rng.uniform(-.15,.26)))
            along=Vector((cos(a),sin(a),rng.uniform(-.7,.33))).normalized()
            across=Vector((-sin(a),cos(a),rng.uniform(-.5,.5))).normalized()
            size=rng.uniform(.115,.258)
            mat=rng.choices(list(leaves),weights=(.48,.37,.15))[0];vs,fs=leaves[mat];start=len(vs)
            vs.append(P(stem+Vector((0,0,.014))))
            vs.extend(P(stem+size*(along*v+across*u)+Vector((0,0,-abs(u)*.037))) for u,v in outline)
            fs.extend((start,start+1+i,start+1+(i+1)%len(outline)) for i in range(len(outline)))
    g.finish(name+" | rooted limbs and branching twigs")
    for mat,(v,f) in leaves.items():surface(name+" | hand-lobed maple blades",v,f,mat)


def maples():
    group("CloudWindMaples",(46,-8,1))
    for i,(x,y,z,sc) in enumerate([(18,-6.6,.25,1.54),(39,-11,-.51,1.07),(58,23,-4.1,.90),(86,-16,-1.9,1.22),
                                  (116,22,-2,.98),(138,-21,-1.62,1.39),(154,28,-1.8,1.17)]):
        cliff_maple("Wind maple "+str(i+1),(x,y,z),sc,482+i*223)
    cliff_maple("Old maple leaning over the bridge-head sightline",(34,-8.8,-1.04),1.80,2619)
    overpass_maple()


def overpass_maple():
    g=Sections();rng=random.Random(98402)
    route=[(33.64,-7.41,4.81),(34.8,-6.52,5.64),(35.64,-4.70,6.43),
           (37.75,-3.18,7.00),(38.88,-.72,7.36),(40.43,1.28,7.61)]
    def branch(points,rad):
        pp=path(points,6);sections=[]
        for i,p in enumerate(pp):
            a,n=frame(pp,i);t=i/(len(pp)-1);r=rad*(1-.88*t)
            sections.append([p+r*(a*cos(tau*j/9)+n*sin(tau*j/9))*(1+.12*cos(j*3.15+t*5)) for j in range(9)])
        g.strip("MapleHeartwood",sections)
    branch(route,.43)
    foliage={m:([],[]) for m in ("MapleCarmine","MapleVermilion","MapleSun")}
    blade=[(0,-.25),(-.46,-.36),(-.29,-.03),(-.82,.22),(-.45,.26),(-.55,.72),(-.19,.48),
           (0,1),(.18,.47),(.60,.72),(.45,.25),(.82,.19),(.29,-.03),(.45,-.34)]
    for i,start in enumerate(path(route,4)[2:-1:2]):
        sign=(-1)**i;extension=1.62+.82*sin(i*1.29)
        elbow=start+Vector((sign*.93,-.13,.27))
        end=elbow+Vector((sign*extension,.32+.48*cos(i),.45+.36*sin(i*2.2)))
        branch([start,elbow,end],.125)
        for j in range(6):
            angle=i*.94+j*1.91
            stem=elbow.lerp(end,.13+j*.151)
            base=stem+Vector((.52*cos(angle),.54*sin(angle),.24))
            tip=base+Vector((.84*cos(angle+.22),.95*sin(angle+.22),.05))
            branch([stem,base,tip],.037)
            for k in range(25):
                t=rng.random();root=base.lerp(tip,t)
                a=angle+t*2.2+(-1 if k%2 else 1)*rng.uniform(.56,1.89)
                along=Vector((cos(a),sin(a),rng.uniform(-.65,-.04))).normalized()
                across=Vector((-sin(a),cos(a),rng.uniform(-.41,.41))).normalized()
                p=root+along*rng.uniform(.12,.32)
                size=rng.uniform(.14,.273)
                mat=rng.choices(list(foliage),weights=(.41,.42,.17))[0]
                vs,fs=foliage[mat];idx=len(vs);vs.append(p+d.up*.018)
                vs.extend(p+size*(along*v+across*u)-d.up*(abs(u)*.031) for u,v in blade)
                fs.extend((idx,idx+1+q,idx+1+(q+1)%len(blade)) for q in range(len(blade)))
    g.finish("Maple limb growing out over the arch and its fine twigs")
    for m,(vs,fs) in foliage.items():surface("Autumn leaves above the entrance | "+m,vs,fs,m)
    p=Vector((35.64,-4.70,6.43));g=Sections()
    member(g,"TeaLacquer",p,p-d.up*.39,.032,.035)
    d.lathe("Small cast maple bell at the bridge entrance",p-d.up*.82,
            [(.21,0),(.23,.04),(.19,.07),(.13,.24),(.115,.33),(.07,.39),(.031,.44)],"ThreadGold",32)
    silk=path([p-d.up*.32,p+Vector((.28,.83,-.57)),p+Vector((.86,1.45,-.75)),
              p+Vector((1.58,2.15,-.51)),p+Vector((2.17,2.68,-.70)),p+Vector((2.55,3.24,-.66))],8)
    for slit in (-1,1):
        rows=[]
        for j,q in enumerate(silk):
            t=j/(len(silk)-1);a,n=frame(silk,j,.84*sin(6*t)+.66)
            rows.append([q+a*(slit*.063*w*(1+.45*t))+n*(.022*sin(t*17+w)+slit*.013*t) for w in (0,.52,1)])
        g.strip("CinnabarSilk",rows,loop=False,caps=False)
    g.finish("Votive silk tied to the bell cord")


def spillway_arch():
    group("CloudSpillwayArch",(48,10,-3));g=Sections()
    a=Vector((39.2,21.8,0));b=Vector((57.3,3.56,0));axis=b-a
    normal=Vector((-axis.y,axis.x,0)).normalized()
    def P(t,side,h):return a+axis*t+normal*(side+.32*sin(pi*t))+d.up*h
    def level(t):return -1.30+3.50*t+.72*sin(pi*t)
    def soffit(t):return -11.75+11.90*max(0,1-(2*t-1)**2)**.60
    # The compression ring runs uninterrupted from the limestone bank to the bridge's east abutment.
    # Separate voussoirs set out the thrust line on the external faces and through the barrel.
    for i in range(35):
        t0=(1-cos(pi*i/35))/2;t1=(1-cos(pi*(i+1)/35))/2
        gap=min(.00033,(t1-t0)*.018);t0+=gap;t1-=gap
        for lo,hi,mat in ((-.96,-.71,"PaleCut"),(-.71,.71,"CloudLimestone"),(.71,.96,"PaleCut")):
            g.strip(mat,[[P(t,lo,soffit(t)),P(t,hi,soffit(t)),P(t,hi,soffit(t)+.63),P(t,lo,soffit(t)+.63)]
                         for t in (t0,(t0+t1)*.5,t1)])
        # Stagger the courses in the spandrels, keeping the channel bed continuous at the crown.
        low=max(soffit(t0)+.62,soffit(t1)+.62)
        for j in range(max(0,math.ceil((min(level(t0),level(t1))-low)/.55))):
            by=lambda t:min(level(t)-.15,soffit(t)+.62+j*.55)
            ty=lambda t:min(level(t)-.13,by(t)+.528)
            if ty((t0+t1)*.5)<=by((t0+t1)*.5)+.025:continue
            g.strip("CloudLimestone" if (i+3*j)%5 else "BlueFlag",
                    [[P(t,-.90,by(t)),P(t,.9,by(t)),P(t,.9,ty(t)),P(t,-.90,ty(t))] for t in (t0,t1)])
        for lo,hi,mat,rise in ((-1.02,-.68,"BlueFlag",.33),(.68,1.02,"BlueFlag",.33),(-.68,.68,"PaleCut",.09)):
            g.strip(mat,[[P(t,lo,level(t)-.18),P(t,hi,level(t)-.18),P(t,hi,level(t)+rise),
                         P(t,lo,level(t)+rise)] for t in (t0,t1)])
    for t in (0,1):
        g.strip("CliffChalk",[[P(t-(.084 if t==0 else .024),l*s,h) for l in (-1.34,1.34)]+
                 [P(t+(.024 if t==0 else .084),l*s,h) for l in (1.34,-1.34)] for h,s in ((-38,2.1),(-18,1.55),(-11.2,1.12),(level(t)-.1,1))])
    g.finish("Bridge-head return channel, radial arch blocks and seated abutments")


def sanctuary_roof(x,y,z):
    g=Sections()
    # The roof hangs directly over the bell. Its ridge runs across the view from the bridge.
    def tile(s,u,v):
        half_width=11.15*(1-v)+6.05*v
        flare=abs(u)**3.6*(1-v)**2.1
        return Vector((x+s*((1-v)*7.3+1.35*flare),y+u*half_width,
                       z+.26+4.55*(.24*v+.76*v*v)+2.46*flare))
    dz=Vector((0,0,1))
    for side in (-1,1):
        for j in range(48):
            u=-1+2*j/48;end=-1+2*(j+1)/48
            g.strip("JadeRoofTile",[[tile(side,a,t/16) for a in (u,end)] for t in range(17)],loop=False,caps=False)
            g.strip("UmberEaves",[[tile(side,a,v)-dz*.19 for a in (u,end)] for v in (0,.35,.67,1)],loop=False,caps=False)
            row=[]
            for k in range(17):
                pt=tile(side,u,k/16)+dz*.012
                row.append([pt+Vector((0,offset,hi)) for offset,hi in ((-.075,0),(-.052,.055),(0,.085),(.052,.055),(.075,0))])
            g.strip("JadeRoofTile",row,loop=False,caps=False)
            edge=tile(side,u,0)
            member(g,"TeaLacquer",edge-dz*.14,tile(side,end,0)-dz*.14,.19,.23)
            if j%2==0:
                member(g,"MapleHeartwood",edge-dz*.23,tile(side,u,.57)-dz*.23,.17,.24)
        for sign in (-1,1):
            hip=[tile(side,sign,k/20)+dz*.05 for k in range(21)]
            hip.insert(0,hip[0]+Vector((side*.68,sign*.62,.97)))
            for a,b in zip(hip,hip[1:]):member(g,"ThreadGold",a,b,.16,.18)
    for sign in (-1,1):
        g.strip("JadeRoofTile",[[tile(-1,sign,k/20),
                 (tile(-1,sign,k/20)+tile(1,sign,k/20))*.5+Vector((0,sign*.94*(1-k/20),-.43*(1-k/20))),
                 tile(1,sign,k/20)] for k in range(21)],loop=False,caps=False)
    ridge=[Vector((x,y+a,z+h)) for a,h in ((-7.8,6.02),(-7.3,5.35),(-6.2,5.06),(-4,5.03),
             (0,5.05),(4,5.03),(6.2,5.06),(7.3,5.35),(7.8,6.02))]
    for a,b in zip(ridge,ridge[1:]):member(g,"ThreadGold",a,b,.28,.32)
    g.finish("Cantilevered bell canopy, glazed tile rolls and gilded flying ridges")


def sacred_crown():
    group("CloudBellCrown",d.bell_anchor)
    for i,(xx,yy,h,rad) in enumerate([(157,75,27,4.4),(182,68,29,4.9),(161,83,32,4),(172,51,24,3.6)]):
        terrace=Sections()
        contour=[(-1,-.34),(-.78,-.78),(-.23,-.89),(.45,-.74),(.97,-.36),
                 (.91,.30),(.51,.84),(-.10,.91),(-.88,.57)]
        storeys=[(-24,2.5,-2.,1.3),(h*.30,1.74,-1.25,.6),(h*.59,1.3,-.8,.4),
                 (h*.76,1.41,-.65,.20),(h*.79,1.20,-.4,.1),(h-.68,1.13,0,0),(h-.35,1.18,0,0)]
        rings=[]
        for j,(lo,hi) in enumerate(zip(storeys,storeys[1:])):
            for k in range(9):
                t=k/9;hh,w,dx,dy=[aa+(bb-aa)*t for aa,bb in zip(lo,hi)];loop=[]
                for q,(ca,cb) in enumerate(zip(contour,contour[1:]+contour[:1])):
                    for s in range(5):
                        v=s/5;u=ca[0]+(cb[0]-ca[0])*v;b=ca[1]+(cb[1]-ca[1])*v
                        erode=noise.fractal(Vector((u*4.2+i,b*4.2,hh*.17)),.62,2.1,4)
                        wf=w+.086*erode+.048*sin(hh*1.8+q*.44)
                        loop.append((xx+dx+u*rad*wf,yy+dy+b*rad*wf*.78,hh+.31*erode))
                rings.append(loop)
        terrace.strip("KarstStratum",rings)
        terrace.strip("CliffChalk",[[(xx+a*rad*w,yy+b*rad*w*.78,hh) for a,b in contour]
                      for hh,w in [(h-.61,1.19),(h-.39,1.225),(h-.22,1.19),(h-.16,1.08)]])
        terrace.finish("Sanctuary foundation rising from its own cliff shoulder "+str(i))
        pavilion("Sanctuary side gallery "+str(i),xx,yy,h,rad,rad*.69,True,.23*i)
    x,y,z,bearing=gate_site;group("CloudGateAbutments",(x,y,z))
    a=math.radians(bearing)
    def P(u,v,h):return Vector((x+u*cos(a)-v*sin(a),y+u*sin(a)+v*cos(a),z+h))
    for side,cx,cy in ((-1,-3.05,-8.65),(1,2.7,9.65)):
        rock=Sections();contour=[(-1,-.73),(-.75,-1),(.49,-1),(1,-.72),(1,.62),(.72,1),(-.69,1),(-1,.64)]
        for mat,profile in (("KarstStratum",[(-46,1.46,3.2),(-30,1.22,2.8),(-17,1.05,1.4),(-7.3,1.12,.4),
                          (-5.9,1.02,.67),(-2.3,1.05,.3),(-1.7,1.02,0)]),
                            ("OldMortar",[(-1.81,1.027,0),(-1.24,1.07,0),(-1.07,1.03,0)]),
                            ("PaleCut",[(-1.13,1.04,0),(-.88,1.07,0),(-.26,1.05,0),(-.09,1.03,0),(.08,1.03,0)])):
            rock.strip(mat,[[P(cx+u*7.65*s+shift,cy+v*7.1*s+side*shift,h) for u,v in contour] for h,s,shift in profile])
        rock.finish("Shaped limestone bearing under the "+("west" if side<0 else "east")+" pier")


def high_walks():
    group("CloudAerialGalleries",(95,28,9))
    for k,coords in enumerate([[(55,28,8.4),(70,24,8.0),(85,19,8.25),(94,19,10.0)],
                               [(108,-24,12.7),(122,-16,13.1),(135,-3,14.3),(146,12,18.6),(157,26,21.5)],
                               [(143,38,24),(155,49,24.4),(167,58,26.2)]]):
        pts=path(coords,5);g=Sections()
        for i in range(len(pts)-1):
            a,c=pts[i],pts[i+1];ab,_=frame(pts,i);ab1,_=frame(pts,i+1)
            for side in (-1,1):
                p=a+side*.87*ab;q=c+side*.87*ab1
                member(g,"MapleHeartwood",p,q,.19,.30);member(g,"TeaLacquer",p+d.up*.82,q+d.up*.82,.08,.09)
                member(g,"TeaLacquer",p,p+d.up*.82,.10,.10)
            g.strip("MapleHeartwood",[[a-ab*.94,a+ab*.94,a+ab*.94-d.up*.15,a-ab*.94-d.up*.15],
                                      [c-ab1*.94,c+ab1*.94,c+ab1*.94-d.up*.15,c-ab1*.94-d.up*.15]])
        for index in (0,len(pts)-1):
            last=pts[index];shore=1 if last.y>0 else -1
            lip,z,h=survey(last.x,shore)
            for hand in (-1,1):
                endpoint=last+Vector((hand*.42,0,-.22))
                embedded=Vector((last.x+hand*.63,shore*(lip+2.9),z-.85))
                member(g,"MapleHeartwood",embedded,endpoint,.37,.43)
                member(g,"TeaLacquer",embedded-Vector((0,0,2.4)),endpoint+Vector((-.85,0,-.27)),.26,.32)
            pavilion("Resting pavilion at rock landing "+str(k)+" "+str(index),last.x,last.y,last.z+.11,
                     1.57,1.20,False,.17*k)
        g.finish("Cliff-hung mountain passage "+str(k))


def far_karst():
    # A single eroded range closes the ravine beyond the last visible bridge span.
    group("CloudFarKarst",(258,0,-8))
    peaks=[(239,-118,24,23,81),(254,-89,14,13,106),(246,-59,12,14,68),(267,-49,24,22,89),
           (289,-17,13,17,62),(308,9,22,20,64),(290,44,16,13,69),(282,71,13,12,111),
           (278,104,30,25,95),(261,146,17,17,96),(325,-86,29,23,113),(333,88,29,21,97)]
    def point(x,y):
        xx=x+3.5*sin(y*.051)+2.36*cos((x-y)*.143)+.86*sin(y*.49+x*.17)
        yy=y+3.9*sin(x*.047)+3.12*sin(y*.093)+1.45*cos(x*.37-y*.15)
        shoulders=0
        for i,(px,py,rx,ry,height) in enumerate(peaks):
            dx=(xx-px)/rx;dy=(yy-py)/ry
            # Karst shoulders continue obliquely as jointed ribs. Dissolution cuts vertical slots into each crest.
            t=(dx+.31*dy*sin(i*2.71))**2+dy*dy
            rib=abs(sin(yy*.27+xx*.063+i*2.31))
            f=1-.16*math.exp(-3.7*t)*rib**5
            shoulders+=(height*f)**5*math.exp(-4.1*t**1.83)
            spur=(dx+.80)**2/.39+(dy+.43*sin(i*2.13))**2/.49
            shoulders+=(height*(.61+.10*cos(i)))**5*math.exp(-4.3*spur**1.56)
        h=shoulders**.2
        z=-12+.12*h+1.5*sin(x*.15+y*.038)+.88*h
        z+=min(1,h/39)*(3.6*sin(yy*.34+xx*.064)+2.2*sin(xx*.47-yy*.13)+1.25*sin(yy*.79-xx*.34))
        return (x,y,z)
    xs=[208+i*1.42 for i in range(118)]
    ys=[-176+j*1.31 for j in range(272)]
    rings=[]
    for x in xs:
        ridge=[point(x,y) for y in ys]
        rings.append(ridge+[(x,ys[-1],-47),(x,ys[0],-47)])
    solid("Confluent limestone towers beyond the bell crossing",rings,"CliffChalk",True)
    for name,cx,cy,rx,ry,height,seed in karst_sites:
        rings=[];widths=[(0,1.71),(.13,1.33),(.31,1.08),(.48,.86),(.62,.90),(.74,.74),
                         (.80,.76),(.90,.53),(.97,.45),(1,.26),(1.025,.06)]
        for j in range(81):
            u=1.025*j/80
            k=next(i for i in range(len(widths)-1) if u<=widths[i+1][0]+1.e-6)
            a,b=widths[k],widths[k+1];t=(u-a[0])/(b[0]-a[0])
            w=a[1]+(b[1]-a[1])*t
            row=[]
            for n in range(84):
                theta=tau*n/84
                angle=theta+.09*sin(u*3.82+seed)
                facet=1/max(cos(angle-q*tau/7-.12*sin(q*3.3+seed)) for q in range(7))
                joint=abs(sin(4*theta+.57*sin(3*theta+seed)+u*.36))
                flute=facet*(.93+.14*cos(3*theta+seed))-.24*max(0,1-joint/.22)**1.8
                grain=noise.fractal(Vector((cos(theta)*3.1+seed,sin(theta)*3.1,u*4.7)),.65,2.08,4)
                shelf=.018*sin(u*93+.8*cos(theta*2-seed))
                for layer,face in ((.33,seed),(.59,seed+1.7),(.78,seed+3.4)):
                    shelf+=.11*math.exp(-((u-layer-.018*cos(theta*3))/ .025)**2)*max(0,cos(theta-face))**3
                radius=w*flute+(.057*grain+shelf)*min(1,w*2.8)
                x=cx+rx*(radius*cos(theta)+.33*sin(u*3.22+seed)-.17*u)
                y=cy+ry*(radius*sin(theta)+.24*sin(u*3.94+seed*.7))
                z=-22+(height+22)*u+min(1,w)*(.90*grain+1.28*sin(theta*3.00+u*7+seed))
                row.append((x,y,z))
            rings.append(row)
        solid("Karst buttress | "+name,rings,"CliffChalk",True)


def cliff_woods():
    group("CloudCliffPines",(106,0,4))
    g=Sections();rng=random.Random(915)
    def floor(key,x,y):
        coll,origin=d.stage[key]
        bank=next(o for o in coll.objects if o.name.startswith(("Continuous folded","Confluent limestone")))
        hit,at,_,_=bank.ray_cast(Vector((x-origin.x,origin.y-y,168-origin.z)),Vector((0,0,-1)))
        if not hit:return None
        return Vector((x,y,at.z+origin.z))
    def shoot(points,radii,mat):
        pp=path(points,3);rows=[]
        for k,p in enumerate(pp):
            j=min(k//3,len(radii)-2);t=k/3-j;r=radii[j]*(1-t)+radii[j+1]*t
            a,n=frame(pp,k,.25)
            rows.append([p+r*(cos(i*tau/7)*a+sin(i*tau/7)*n) for i in range(7)])
        g.strip(mat,rows)
    def needles(p,a,width,depth,lift,phase,mat):
        forward=Vector((cos(a),sin(a),0));cross=Vector((-sin(a),cos(a),0))
        rows=[]
        for j in range(11):
            u=j/10
            w=width*(.015+sin(u*pi)**.53)*(.43+.19*((j+phase)%3)/2)
            centre=p+forward*(u-.33)*depth+Vector((0,0,lift*sin(u*pi)-.13*u))
            rows.append([centre+cross*(w*k)+Vector((0,0,z*w)) for k,z in
                        [(-1,-.24),(-.54,.04),(.03,.21),(.47,.09),(1,-.25),(.45,-.14),(-.35,-.13)]])
        g.strip(mat,rows)
        # Outer fans break the soft cloud silhouette into the spray tips of a wind-trained pine.
        count=10 if p.x<60 else 6 if p.x<130 else 0
        for j in range(count):
            u=(j+.35)/count;hand=-1 if j%2 else 1
            span=width*(.13+.87*sin(pi*u)**.61)
            c=p+forward*(u-.33)*depth+Vector((0,0,lift*sin(pi*u)-u*.13))
            for k in range(2):
                root=c+cross*hand*span*(.13+.18*k)
                tip=root+cross*hand*span*(.61+.12*k)+forward*depth*(.06+.045*k)+Vector((0,0,span*(.10-.13*k)))
                shoulder=root.lerp(tip,.44)
                g.strip(mat,[[root,root+forward*.008],
                             [shoulder-forward*(.034*depth),shoulder+forward*(.075*depth)],
                             [tip,tip+forward*.003]],loop=False,caps=False)
    def pine(base,height,lean):
        sway=Vector((rng.uniform(-.26,.36),lean*.29,0))
        up=Vector((0,0,1))
        stem=[base-up*.16,base+(up*.24+sway*.13)*height,base+(up*.51+sway*.6)*height,
              base+(up*.78+sway*.81)*height,base+(up+sway)*height]
        shoot(stem,[height*v for v in (.052,.047,.035,.022,.008)],"MapleHeartwood")
        for k in range(8):
            t=(k+.2)/8;level=.34+.62*t
            p=base+(up*level+sway*(level**1.35))*height
            angle=k*2.39+rng.uniform(-.6,.6);reach=height*(.36-.20*t)*rng.uniform(.85,1.3)
            outward=Vector((cos(angle),sin(angle),.05))
            joint=p+outward*reach*.48-up*reach*.15
            end=p+outward*reach+up*reach*.12
            shoot([p,joint,end],[height*.024*(1-.48*t),height*.012,height*.0035],"MapleHeartwood")
            for j in range(5):
                v=(j+1)/6;fan=angle+(j%2*2-1)*(.42+.52*(1-v))
                q=joint.lerp(end,v)+Vector((cos(fan),sin(fan),.12))*reach*(.18+.16*(1-v))
                needles(q,fan,reach*(.18+.05*(j%2)),reach*.71,reach*.11,k+j,
                        ("PineShade","PineNeedles","PineTips")[(j+k)%3])
        needles(stem[-1],1.1,height*.12,height*.30,height*.038,2,"PineNeedles")
    for side,xs in [(-1,[9,14,30,35,43,52,59,74,82,87,99,115,119,144,153,171,179]),
                    (1,[17,24,32,36,42,51,54,64,78,80,95,102,121,130,149,165,177,189])]:
        for k,x in enumerate(xs):
            lip,_,_=survey(x,side)
            key="CloudWestStrata" if side<0 else "CloudEastStrata"
            shelf=(6.1,10.2,20.8,22.9)[k%4]+rng.uniform(-.8,.8)
            base=floor(key,x,side*(lip+shelf))
            if base:pine(base,rng.uniform(3.15,6.3),-side)
    for k,(x,y) in enumerate([(248,-84),(252,-93),(259,-80),(247,-55),(269,-50),(275,-43),(294,-17),
                               (300,8),(286,42),(281,73),(278,79),(290,70),(275,100),(256,138)]):
        base=floor("CloudFarKarst",x,y)
        if base:pine(base,rng.uniform(3.1,5.7),1 if k%3 else -1)
    for side,x,shelf,reach in [(1,62,18.2,6),(1,75,21.8,9),(1,92,19.8,8),
                               (1,117,15.2,10),(-1,52,13.8,9),(-1,83,20.7,11),(-1,102,16.3,5)]:
        key="CloudEastStrata" if side>0 else "CloudWestStrata"
        for j in range(4):
            station=x+rng.uniform(-reach,reach);lip,_,_=survey(station,side)
            base=floor(key,station,side*(lip+shelf+rng.uniform(-2.1,2.1)))
            if base:pine(base,rng.uniform(1.85,4.4),-side)
    karst,org=d.stage["CloudFarKarst"]
    for name,cx,cy,rx,ry,height,seed in karst_sites:
        cliff=next(o for o in karst.objects if o.name.startswith("Karst buttress | "+name))
        for j in range(23):
            radius=(.22 if j<5 else .44 if j<13 else .69)
            x=cx+rx*(.33*sin(3.22+seed)-.17+radius*cos(j*2.43))
            y=cy+ry*(.24*sin(3.94+seed*.7)+radius*sin(j*2.43))
            hit,pt,_,_=cliff.ray_cast(Vector((x-org.x,org.y-y,height+15-org.z)),Vector((0,0,-1)))
            if hit:pine(Vector((x,y,pt.z+org.z)),rng.uniform(2.4,5.85),-1 if cy>0 else 1)
    g.finish("Wind-trained limestone pines rooted on cliff shelves")


if __name__=="__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True);bpy.context.scene.unit_settings.system="METRIC"
    rock_bank(-1);rock_bank(1);houses(-1);houses(1);jade_and_spring();maples();sacred_crown();high_walks();spillway_arch();far_karst();cliff_woods()
    d.save_world("ReturningSpring")
