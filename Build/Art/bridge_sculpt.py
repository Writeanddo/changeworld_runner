"""Centimetre-scale sectional models for the North Bridge closeups."""
import math
from mathutils import Vector
import meshkit as m

# Coordinates describe the planes across a section: wide back, narrow sides, padded underside.
SECTION = [(-.72, 1), (.60, 1), (.94, .61), (1, -.18), (.69, -.79),
           (.18, -1), (-.62, -.90), (-.98, -.44), (-1, .49)]


def sculpt(name, rows, material, radius=0, soft=False):
    obj = m.cage(name, rows, material, 0)
    for face in obj.data.polygons:
        face.use_smooth = soft
    return m.bevel(obj, radius, 3)


def sweep(name, stations, material, axis=(0, 1, 0), radius=0, soft=False, profile=SECTION):
    centers = [Vector(s[:3]) for s in stations]
    rows = []
    for i, (p, section) in enumerate(zip(centers, stations)):
        tangent = (centers[min(i+1, len(centers)-1)]-centers[max(i-1, 0)]).normalized()
        side = Vector(axis)
        side = (side-tangent*side.dot(tangent)).normalized()
        up = tangent.cross(side)
        rows.append([p+side*(a*section[3])+up*(b*section[4]) for a,b in profile])
    return sculpt(name, rows, material, radius, soft)


def shell(name, outline, height, material, radius):
    """Fold a shell from its irregular rim to an inset crown."""
    count = len(outline)
    center = sum((Vector(p) for p in outline), Vector()) / count
    rows = []
    for inset, rise in [(1, 0), (.99, .18), (.81, .78), (.55, 1)]:
        rows.append([(center.x+(x-center.x)*inset, center.y+(y-center.y)*inset,
                      z+rise*height) for x,y,z in outline])
    return sculpt(name, rows, material, radius)


def cuff():
    hide, steel, copper = 'CharcoalHide', 'BluedSteel', 'DarkCopper'
    sweep("Left forearm, carpus and palmar arch",
          [(-25,0,-.7,3.78,2.92),(-23,0,-.7,4.02,3.09),(-14,-.15,-.5,3.47,2.73),
           (-7,-.18,-.3,3.13,2.36),(-2,-.10,-.23,2.96,2.04),(.2,.03,-.12,3.26,1.89),
           (3,.15,.08,3.83,1.84),(5.7,.14,.15,4.02,1.70),(7.15,.26,-.08,3.88,1.47),
           (8.05,.36,-.39,3.23,1.21)], hide, radius=.29, soft=True)
    sweep("Thenar pad follows first metacarpal",
          [(-.8,1.4,-.69,1.32,.83),(1.1,2.23,-.87,1.68,1.14),(3.1,3.06,-.93,1.64,1.02),
           (4.7,3.97,-.82,1.26,.93),(5.6,4.38,-.84,.91,.73)], hide, radius=.24, soft=True)
    sweep("Web of thumb", [(2.8,2.30,-.18,.87,.59),(4.6,3.18,-.46,1.32,.65),
                              (6.0,3.67,-.77,.89,.49),(7.02,3.53,-.79,.55,.40)], hide, radius=.20)
    thumb=[(3.88,3.46,-.74,1.24,.95),(5.56,4.80,-.71,1.14,.84),(6.96,5.31,-1.04,.97,.83),
           (7.91,5.31,-1.59,.91,.79),(8.91,5.03,-2.13,.83,.63),(9.30,4.74,-2.33,.58,.43)]
    sweep("Opposing thumb and tip pad",thumb,hide,radius=.18,soft=True)
    shell("Scaphoid thumb reinforcement", [(4.3,3.56,.09),(5.22,3.95,.22),(6.48,4.94,-.01),
          (6.87,5.48,-.16),(6.06,5.46,-.18),(4.65,4.53,-.01)], .22,steel,.10)
    # From ulnar to radial. The knuckle arc, spread and curl are independent at each digit.
    for name,root,y,length,spread,drop,width in [
            ("Little",6.16,-2.94,5.52,-.86,2.66,.76), ("Ring",7.18,-1.24,7.13,-.37,3.13,.89),
            ("Middle",7.77,.63,7.83,.14,2.13,.96), ("Index",7.53,2.55,7.22,.79,1.08,.91)]:
        fractions = [(-.17,.23,.96),(.03,.24,1.11),(.29,.19,.99),(.43,.08,1.04),
                     (.52,-.09,.93),(.69,-.31,.89),(.76,-.43,.94),(.91,-.76,.82),(1,-1,.51)]
        pts=[]
        for f,z,t in fractions:
            curl=max(0,f-.46)
            pts.append((root+length*(f-.30*curl*curl), y+spread*max(0,f),
                        -.26+z*drop,width*t,width*t*.73))
        sweep(name+" articulated glove",pts,hide,radius=.13,soft=True)
        for k in [1,3,6]:
            a=Vector(pts[k][:3]);b=Vector(pts[k+1][:3]);top=pts[k][4]*.89
            half=width*(.83 if k==1 else .69)
            x,yc,z=a
            outline=[(x-.42,yc-half*.58,z+top),(x-.18,yc-half,z+top-.06),
                     (b.x-.10,b.y-half*.62,b.z+pts[k+1][4]*.88),
                     (b.x+.10,b.y+half*.30,b.z+pts[k+1][4]*.86),
                     (x+.14,yc+half,z+top-.04),(x-.40,yc+half*.56,z+top)]
            shell(name+" floated knuckle cap",outline,.26 if k==1 else .14,steel,.08)
        edge=[(s[0],s[1]-.87*s[3],s[2]+.22*s[4]) for s in pts[1:-1]]
        m.path(edge,.047,"Seam",name=name+" welt",resolution=2)
    for i,(x,y) in enumerate([(4.17,-2.25),(4.44,-.91),(4.57,.72)]):
        m.path([(1.9,y*.69,1.45),(x,y,1.82),(6.21,y*1.16,1.57)],.060,"Seam",
               [.35,1,.31],name="Raised dorsal seam",resolution=3)
    for i,(a,b,ry,rz) in enumerate([(-15.1,-10.4,3.90,3.10),(-10.86,-6.86,3.72,3.02),(-7.33,-3.21,3.57,2.81)]):
        for side in [-1,1]:
            angles=[-.27,.07,.49,.94,1.30,1.49]
            rows=[]
            for xx,scale in [(a,1),(a+.38,1.06),(b-.48,1.02),(b,.97)]:
                outer=[(xx+.48*math.cos(t),side*ry*math.cos(t)*scale,-.42+rz*math.sin(t)*scale) for t in angles]
                inner=[(x,y*.94,-.42+(z+.42)*.92) for x,y,z in reversed(outer)]
                rows.append(outer+inner)
            sculpt("Overlapping articulated vambrace",rows,steel if i!=1 else "MillSteel",.13)
            m.pin((a+.95,side*(ry-.08),-.20),(a+.95,side*(ry+.18),-.20),.39,.34,copper,16,.04)
    for x in [-20.3,-17.9]:
        for side in [-1,1]:
            m.path([(x-.66,side*3.21,-1.53),(x-.43,side*3.61,-.57),(x-.08,side*3.55,.41),
                    (x+.31,side*2.62,1.49),(x+.68,side*1.14,2.14)],.115,hide,
                   [.24,.93,1,.68,.22],name="Folded sleeve hem")
    shell("Dorsal wrist saddle",[(-2.85,-1.85,1.28),(-1.80,-2.77,1.28),(1.52,-3.16,1.24),
          (3.39,-2.1,1.29),(3.95,.68,1.47),(2.3,2.81,1.31),(-1.8,2.47,1.31)],.78,steel,.17)
    for side in [-1,1]:
        for x in [-12.4,-6.0]:
            m.box((x,side*3.66,-.80),(1.15,.43,2.57),copper,.18)
            m.box((x,side*3.9,-.99),(.76,.32,1.58),steel,.11)
    for x in [-16.3,-8.0]:
        m.ring((x,0,-.50),3.65 if x<-10 else 3.38,2.86,.24,copper,'X')
    bezel=m.lathe("Undercut stone socket",(.8,0,1.83),[(0,2.53),(.36,3.12),(.56,3.42),(1.07,3.40),(1.39,2.98)],steel,24,0)
    m.cut(bezel,m.pin((.8,0,2.31),(.8,0,4.2),2.60,2.78,steel,24,0))
    m.ring((.8,0,3.06),3.22,3.22,.105,"AntiqueGold")
    for i in range(6):
        a=i*math.pi/3+.17
        xy=lambda d:(.8+d*math.cos(a),d*math.sin(a))
        m.path([(*xy(3.22),2.75),(*xy(3.18),3.23),(*xy(2.80),3.61),(*xy(2.49),3.93)],
               .18,"AntiqueGold",[1,.95,.78,.40],name="Stone-setting claw",resolution=3)


def link_plate(name, a, b, width, depth, material):
    a,b=Vector(a),Vector(b)
    rows=[]
    for t,w,h in [(0,.61,.58),(.095,1,1),(.32,1,.91),(.78,.66,.72),(.94,.63,.71),(1,.44,.48)]:
        p=a.lerp(b,t)
        rows.append((*p,width*w,depth*h))
    return sweep(name,rows,material,axis=(1,0,0),radius=min(width,depth)*.12)


def spider():
    steel, pale, copper="BluedSteel","MillSteel","DarkCopper"
    sweep("Keel and faceted load hull", [(-81,0,63,12,12),(-67,0,70,37,23),(-35,0,72,50,29),
          (9,0,74,45,25),(38,0,70,36,22),(65,0,58,22,16),(73,0,56,15,11)],steel,radius=2.4)
    for s in [-1,1]:
        for x,y,z,l in [(-65,32,82,34),(-41,41,84,38),(-14,43,86,36),(12,37,82,32)]:
            outline=[(x-8,s*(y-16),z+8),(x+13,s*(y-13),z+7),(x+l*.60,s*(y-3),z+1),
                     (x+l*.28,s*(y+9),z-12),(x-14,s*(y+6),z-10),(x-17,s*(y-3),z+1)]
            shell("Floating shoulder glacis",outline,5.8,pale,1.08)
    octagon=[(-66,-25,95),(-51,-40,95),(-5,-40,95),(12,-26,95),(14,24,95),
             (-4,40,95),(-51,40,95),(-66,25,95)]
    shell("Stiffened landing shoe",octagon,9,pale,1.2)
    for y in [-20,20]:
        m.box((-26,y,104.1),(39,2.5,1.4),"GuideIce",.52)
    for x in [-42,-32,-22,-12]:
        m.box((x,0,103.95),(3.9,23,1.3),steel,.45)
    for s in [-1,1]:
        for i,(x,reach,high) in enumerate([(-57,-49,103),(-29,-23,116),(3,13,118),(32,47,101)]):
            shoulder=Vector((x,s*32,76))
            knee=Vector((x+reach*.58,s*(74+i%2*6),high))
            ankle=Vector((x+reach*1.11,s*(113+i%2*9),22))
            toe=Vector((x+reach*1.35+8,s*(131+i%2*8),3.3))
            for off in [-5.2,5.2]:
                d=Vector((off,0,0))
                link_plate("Fork cheek at knee",shoulder+d,knee+d,2.9,7.8,pale)
            for joint,r in [(shoulder,7.8),(knee,7.3),(ankle,4.4)]:
                m.pin(joint-Vector((9,0,0)),joint+Vector((9,0,0)),r,r,copper,16,.65)
                for off in [-9.6,9.6]:
                    o=Vector((off,0,0))
                    m.pin(joint+o-Vector((.60,0,0)),joint+o+Vector((.60,0,0)),r*.61,r*.61,steel,6,.20)
            link_plate("Tapered shin and central hinge tongue",knee,ankle,4.8,8.5,steel)
            front=knee-Vector((0,s*1.3,1))
            guard=[(front.x-8,front.y-s*9,front.z+2),(front.x-6,front.y+s*3,front.z+4),
                   (front.x,front.y+s*11,front.z-3),(front.x+7,front.y+s*4,front.z+1),
                   (front.x+8,front.y-s*8,front.z+2)]
            shell("Folded knee guard",guard,4.8,pale,.75)
            link_plate("Outer tibial ridge",knee.lerp(ankle,.19)+Vector((0,s*5,0)),
                       knee.lerp(ankle,.73)+Vector((0,s*2,0)),5.8,4.2,pale)
            ram0=shoulder.lerp(knee,.56)-Vector((0,0,4))
            ram1=knee.lerp(ankle,.58)+Vector((0,-s*3,0))
            q=ram0.lerp(ram1,.57)
            m.pin(ram0,q,3.9,4.2,pale,16,.50)
            m.pin(q,ram1,2.0,1.95,"AntiqueGold",16,.24)
            m.path([shoulder,(x+reach*.2,s*49,87),knee+Vector((-3,0,8)),knee.lerp(ankle,.42)+Vector((-4,0,2))],
                   1.18,copper,[1,1,.87,.54],name="Sheathed servo line",resolution=3)
            link_plate("Ankle rocker",ankle,toe,4.1,4.0,pale)
            for v in [-1,1]:
                t=toe+Vector((v*5,s*10,-2.8))
                link_plate("Split contact claw",toe+Vector((v*1.4,0,.1)),t,1.8,1.35,steel)
    shell("Sensor hood",[(42,-27,69),(66,-20,66),(79,-12,61),(79,12,61),(65,21,66),(42,27,69)],5.5,pale,1.1)
    for s in [-1,1]:
        shell("Slanted jaw pod",[(51,s*27,55),(66,s*24,60),(78,s*14,58),
              (81,s*12,53),(70,s*24,48),(56,s*30,48)],5.4,steel,.81)
        m.beam((73,s*19,58),(80,s*9,56),4.5,3.8,"HazardCoil",.59)
        m.beam((67,s*19,61),(76,s*7,57),3,3.2,"HazardCoil",.65)
        a=Vector((33,s*19,52));b=Vector((59,s*37,32));c=Vector((87,s*23,43))
        link_plate("Torch articulated elbow",a,b,5.1,5.8,pale)
        link_plate("Torch insulated wrist",b,c,3.1,4.2,copper)
        tip=c+Vector((12,-s*5,-7))
        m.pin(c,tip,4.1,2.6,pale,18,.46)
        m.pin(tip,tip+Vector((4,-s*1.6,-2.4)),1.8,.9,"HazardCoil",14,.20)
        m.path([a,(45,s*32,33),b-Vector((0,0,4)),c],1.35,steel,name="Welding conduit",resolution=3)


def scute(x,y,z,w,length,height,tilt,material):
    """A shield scale has one swept keel, two flank planes and a thin trailing lip."""
    import bmesh
    bm=bmesh.new()
    shape=[(-.86,0),(-.28,-.91),(.37,-1),(.57,-.23),(.43,.76),(-.20,1)]
    def v(u,t,h):
        return bm.verts.new((x+u*length,y+t*w,z+tilt*t*w+h))
    bottom=[v(u,t,-2) for u,t in shape]
    rim=[v(u*1.025,t,1+(3 if n in (2,3,4) else 0)) for n,(u,t) in enumerate(shape)]
    keel=[v(-.64,0,height*.42),v(.22,0,height)]
    bm.faces.new(bottom[::-1])
    for n in range(6):bm.faces.new((bottom[n],bottom[(n+1)%6],rim[(n+1)%6],rim[n]))
    for indices in [(0,1,6),(1,2,7,6),(2,3,7),(3,4,7),(4,5,6,7),(5,0,6)]:
        pts=rim+keel
        bm.faces.new([pts[k] for k in indices])
    bmesh.ops.recalc_face_normals(bm,faces=bm.faces[:])
    return m.bevel(m.mesh("Keeled imbricated scale",bm,material),.78,2)


def lizard():
    base, shade, light="CutStone","BasaltFlank","LimeStone"
    sweep("Low continuous pelvis, ribs and cervical column",
          [(-99,4,32,8,9),(-84,2,34,21,16),(-59,0,39,34,23),(-31,-1,44,42,27),
           (5,0,47,46,33),(26,0,49,42,31),(47,-1,48,34,24),(62,-1,47,25,21),
           (78,0,49,21,16),(88,0,49,16,13)],base,radius=3.0,soft=True)
    sweep("Muscular sweeping tail", [(-81,3,33,20,17),(-104,7,30,18,14),(-131,19,24,14,11),
          (-156,31,22,10.4,8.5),(-187,33,18,7.3,6.0),(-216,22,15,4.7,4.0),
          (-240,4,13,2.5,2.1),(-254,-6,13,.55,.55)],shade,radius=1.15,soft=True)
    sweep("Temporal table, muzzle and nasal planes",[(66,0,64,17,12),(74,0,67,27,17),
          (86,0,68,32,19),(95,0,66,24,16),(103,0,65,24,14),(113,0,63,26,12),(125,0,60,20,9),(141,0,59,12,5.9),
          (146,0,59,7,4.1)],base,radius=1.64)
    sweep("Separate mandible",[(69,0,41,19,9),(84,0,44,26,9),(105,0,45,25,7),
          (127,0,46.4,15,4.8),(143,0,51,6,2.6)],shade,radius=1.32)
    # The folded membrane occupies the open recess under the jaw; its rim dives beneath both jowls.
    sweep("Pleated gular membrane",[(44,0,37,8,5),(55,0,34,15,8),(66,0,30,20,11),
          (79,0,29,22,13),(94,0,34,19,10),(109,0,40,12,6),(118,0,44,6,3)],"ThroatGlass",radius=1.0)
    for s in [-1,1]:
        sweep("Masseter and throat rim",[(48,s*21,40,7,8),(63,s*24,36,8,9),(78,s*25,35,7,10),
              (94,s*24,38,6,8),(110,s*17,43,4.3,4.3)],shade,radius=1.29,soft=True)
        for i in range(4):
            x=61+i*9
            m.path([(x-6,s*18,36),(x-1,s*19,29),(x+6,s*12,21+i*.6),(x+11,s*3,18+i*.9)],
                   .72,shade,[.4,1,.87,.22],name="Hyoid fan pleat",resolution=3)
        shell("Supraorbital buttress",[(73,s*14,81),(78,s*22,85),(90,s*31,80),
              (102,s*32,74),(117,s*23,70),(111,s*13,75),(94,s*10,85)],7.4,shade,1.05)
        shell("Zygomatic arch",[(73,s*24,63),(80,s*30,66),(93,s*30,62),(110,s*25,60),
              (104,s*31,54),(85,s*34,53),(75,s*28,55)],3.9,base,.87)
        sweep("Orbital socket",[(87,s*27,67,1.7,2.7),(96,s*28.7,69,4.3,6.4),
              (106,s*26.2,68,1.7,2.1)],"CharcoalHide",radius=.59)
        sweep("Deep-set rock amber eye",[(90,s*29.2,68,2.7,2.7),(97,s*30.9,69,4.1,4.8),
              (104,s*28.4,69,2.7,2.7)],"AntiqueGold",radius=.63)
        m.beam((97,s*34.7,65.7),(98,s*34.7,72.1),1.3,1.0,"CharcoalHide",.29)
        for k in range(3):
            scute(73+k*11,s*(19-k*2),83-k*2.8,6.1,15,4.6,-s*.35,base)
        m.path([(119,s*16,65),(125,s*15,64.2),(130,s*12,64.4)],1.4,"CharcoalHide",
               [.28,1,.24],name="Recessed nostril",resolution=3)
        m.path([(88,s*27,52),(104,s*26,52),(121,s*18,51),(138,s*9,54)],.72,"CharcoalHide",
               [.30,1,.82,.20],name="Lip commissure",resolution=3)
        for rear,x in [(True,-52),(False,41)]:
            a=(x,s*24,43);el=(x+(-25 if rear else -9),s*52,30)
            wrist=(x+(3 if rear else 11),s*69,10);foot=(wrist[0]+9,s*72,4)
            sweep("Femur and gastrocnemius" if rear else "Forelimb and olecranon",
                  [(*a,14,12),(*el,11,9),(*wrist,6,5),(*foot,6,3)],base,axis=(1,0,0),radius=1.65,soft=True)
            for j in range(4):
                dx=(j-1.5)*3.8
                sweep("Splayed digit",[(foot[0]+dx,s*(69+j),4,2.8,2),
                      (foot[0]+6+dx,s*(75+j*1.8),2.8,1.95,1.35),
                      (foot[0]+14+dx,s*(78+j*3),1.3,1.1,.75),
                      (foot[0]+17+dx,s*(79+j*3),.75,.30,.40)],shade,axis=(0,1,0),radius=.34)
    for i,(x,z,width) in enumerate([(-88,47,21),(-69,57,32),(-47,66,41),(-24,73,45),
                                    (0,78,45),(23,76,42),(44,70,34),(62,66,25)]):
        # High forward rim, elongated rear point; the side rows wrap around the rib cage.
        for j in [-1,0,1]:
            y=j*width*.55
            h=z-abs(j)*7; span=width*(.45 if j else .48)
            scute(x,y,h,span,37,11 if j else 16.8,-j*.45,shade if (i+j)%3 else base)
    for i,(x,y,z,w) in enumerate([(-102,7,43,12),(-121,13,38,10),(-144,24,32,8),
                                   (-163,32,29,6),(-181,33,25,4.6),(-201,28,20,3.3)]):
        scute(x,y,z,w,24-i*1.8,6-i*.64,0,shade)
    for s in [-1,1]:
        for i in range(8):
            x=-66+i*15
            w=29+11*math.sin((i+1)*math.pi/10)
            shell("Flank tessera",[(x-7,s*w,49),(x+2,s*(w+3),53),(x+10,s*(w+1),48),
                  (x+6,s*(w+4),38),(x-6,s*(w+2),37)],3.1,shade,.75)


makers={"SurveyCuff":cuff, "WeldSpider":spider, "Lizard":lizard}
