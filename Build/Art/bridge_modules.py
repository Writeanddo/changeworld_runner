"""Structural modules for the inhabited banks and crossings of North Bridge, in cm."""
import math
from mathutils import Vector
import meshkit as m
from bridge_sculpt import sculpt
from workshop_architecture import ibeam

STEEL='BluedSteel'
PLATE='MillSteel'
COPPER='DarkCopper'
STONE='CutStone'
LIGHT='LimeStone'
WOOD='Bough'


def prism(name, line, offset, material, radius=0):
    delta=Vector(offset)
    return sculpt(name,[line,[Vector(p)+delta for p in line]],material,radius)


def roof(length,depth,z,metal=False):
    """Gently lifted eaves, a real soffit and exposed rafter tails under a transverse ridge."""
    covering=PLATE if metal else 'Tile'
    framing=STEEL if metal else WOOD
    for sign in [-1,1]:
        def at(v,y):
            lift=21*abs(y/(length/2))**4
            return (sign*v*depth/2,y,z+64*(1-v)**1.55+lift*v**2)
        rows=[]
        for y in [-length/2,-length*.39,-length*.22,0,length*.22,length*.39,length/2]:
            upper=[at(i/8,y) for i in range(9)]
            lower=[(x,yy,zz-7) for x,yy,zz in reversed(upper)]
            rows.append(upper+lower)
        sculpt("Swept roof bedding with deep soffit",rows,covering,1.4)
        for i in range(round(length/23)+1):
            y=-length*.492+i*length*.984/round(length/23)
            m.path([at(t,y) for t in (0,.2,.48,.74,1)],3.6,covering,name="Standing seam" if metal else "Overlapping tile roll",resolution=2)
            a=at(.30,y);b=at(.99,y)
            m.beam((a[0],a[1],a[2]-13),(b[0],b[1],b[2]-12),8,11,framing,1.0)
        m.path([at(1,length*t) for t in (-.5,-.38,0,.38,.5)],5.2,framing,name="Eave fascia",resolution=3)
    m.beam((0,-length*.51,z+64),(0,length*.51,z+64),14,13,covering,2)


def bracket(x,y,z,axis):
    def point(d,w,h):
        return (x+d*axis[0]-w*axis[1],y+d*axis[1]+w*axis[0],z+h)
    for spread,h in [(22,0),(44,18),(67,36)]:
        outline=[point(-spread,-9,h+17),point(spread,-9,h+17),point(spread,-9,h+9),
                 point(spread*.79,-9,h+4),point(spread*.49,-9,h+3),point(spread*.30,-9,h-3),
                 point(-spread*.30,-9,h-3),point(-spread*.49,-9,h+3),point(-spread*.79,-9,h+4),
                 point(-spread,-9,h+9)]
        prism("Stepped bracket arm",outline,(-axis[1]*18,axis[0]*18,0),WOOD,1.0)
        for d in [-spread*.77,spread*.77]:
            a,b,c=point(d,0,h+17)
            m.box((a,b,c+3.1),(19,21,6.2),WOOD,1)
    a=point(-47,0,11);b=point(62,0,57)
    m.beam(a,b,14,16,'Vermilion',1.3)


def timber_post(x,y,h=353):
    m.lathe("Hewn plinth and turned foot",(x,y,0),[(0,39),(6,40),(10,37),(16,32),
             (19,32),(24,35),(32,31),(36,26)],LIGHT,16,0)
    m.lathe("Entasis timber shaft",(x,y,36),[(0,26),(17,26.6),(110,26.3),
             (h-84,24.7),(h-47,23.2),(h-36,23)],WOOD,24,0)
    m.box((x,y,h+4),(62,63,9),WOOD,1.4)
    m.box((x,y,h+12),(49,50,8),'Vermilion',1.15)


def gate():
    for s in [-1,1]:
        y=s*330
        timber_post(0,y)
        for h in [325,349]:
            m.box((0,y,h),(54,57,7),'Vermilion',1)
        bracket(0,y,367,(1,0))
        bracket(0,y,383,(0,1))
    m.box((0,0,334),(29,655,30),WOOD,2.7)
    m.box((0,0,390),(46,773,23),'Vermilion',1.8)
    for y in [-240,-126,0,126,240]:
        m.box((0,y,362),(25,15,26),WOOD,1)
    for x in [-59,0,59]:
        m.beam((x,-430,429),(x,430,429),17,20,WOOD,1.8)
    roof(930,210,442)


def portal():
    for s in [-1,1]:
        y=s*330
        m.box((0,y,6),(95,99,12),'FoundryStone',3.1)
        ibeam((0,y,12),(0,y,406),51,65)
        for x in [-33,33]:
            line=[(x,y-33,14),(x,y+33,14),(x,y+19,61),(x,y-16,61)]
            prism("Column base stiffener",line,(4,0,0),PLATE,.9)
        for yy in [-32,32]:
            for xx in [-30,30]:
                m.pin((xx,y+yy,12),(xx,y+yy,18),5.5,5.0,COPPER,6,.5)
        m.beam((0,y,299),(0,y-s*83,396),17,20,PLATE,1.4)
    for z in [386,426]:ibeam((0,-411,z),(0,411,z),28,16)
    for i in range(10):
        a=-400+i*80
        m.beam((0,a,389 if i%2==0 else 423),(0,a+80,423 if i%2==0 else 389),9,11,PLATE,1.1)
    m.box((-23,0,383),(5,194,8),'GuideIce',1.5)


def road(iron):
    # Nominal module is exactly 296 x 520. Every exposed face occupies its own footprint.
    if iron:
        cuts=[-260,-242,-222,-217,-171,-61,61,171,217,222,242,260]
        for idx,(a,b) in enumerate(zip(cuts,cuts[1:])):
            mid=(a+b)*.5
            if abs(mid)==232:
                m.box((0,mid,-11),(295,19.5,8),STEEL,.9)
                rail=m.box((-140,mid,-2.2),(5.4,19,3.4),PLATE,.75)
                m.array(rail,20,(14.7,0,0))
            elif 217<abs(mid)<222:
                m.box((0,mid,-4.7),(294,4.5,6),STEEL,.6)
                m.box((-12,mid,-.9),(231,3.5,1.2),'GuideIce',.4)
            else:
                m.box((0,mid,-9.0),(294.6,b-a-.9,18),'WetDeck' if abs(mid)<217 else PLATE,1.17)
        for y in [-184,184]:
            for x in [-126,126]:
                # Bolts on the underside stay clear of the walking surface.
                m.pin((x,y,-21),(x,y,-18),3,3,COPPER,6,.4)
    else:
        m.box((0,0,-16.7),(295.4,518.8,9.4),STONE,.92)
        for row in range(5):
            outer=row in (0,4)
            side=-1 if row==0 else 1
            y=side*191.35 if outer else (row-2)*103.8
            width=69.55 if outer else 102.45
            bounds=[-148,-51,75,148] if row%2==0 else [-148,17,148]
            for j,(a,b) in enumerate(zip(bounds,bounds[1:])):
                m.box(((a+b)/2,y,-6.0),(b-a-1.45,width,12),
                      'NorthStone' if (row+j)%4 else LIGHT,1.05)
            if outer:
                m.box((0,side*232.4,-9.1),(294.4,11,5.8),STONE,.9)
                for x in (-110,-37,37,110):
                    m.box((x,side*232.4,-2.45),(9,11.5,4),LIGHT,.78)
                for x in (-84,84):
                    m.box((x,side*243.5,-5.1),(111,8.5,10),LIGHT,.85)
                m.box((0,side*243.5,-7.9),(55,8.4,7.2),STONE,.7)
                m.box((0,side*243.5,-2.8),(48,5.3,2.7),'LampJade',.64)
                m.box((0,side*254.3,-5.8),(294.4,10.8,11.6),LIGHT,.9)


def rivet_span():
    length,half=1000,240
    for side in [-1,1]:
        y=side*half
        for z in [-211,-34]:ibeam((-500,y,z),(500,y,z),21,25)
        for i in range(5):
            x=-500+i*200
            lo=(x,y,-201 if i%2==0 else -45)
            hi=(x+200,y,-45 if i%2==0 else -201)
            ibeam(lo,hi,12,15)
        for i in range(6):
            x=-492+i*196.8
            ibeam((x,y,-203),(x,y,-41),11,15)
            for z,sign in [(-210,1),(-34,-1)]:
                for face in [-1,1]:
                    yy=y+face*11
                    line=[(x-23,yy,z),(x+25,yy,z),(x+26,yy,z+sign*10),
                          (x+9,yy,z+sign*29),(x-8,yy,z+sign*30),(x-24,yy,z+sign*13)]
                    prism("Clipped steel gusset",line,(0,face*2.4,0),PLATE,.65)
                    for off,ht in [(-14,6),(0,6),(14,6),(-5,16),(6,18)]:
                        m.pin((x+off,yy+face*2.4,z+sign*ht),(x+off,yy+face*4.8,z+sign*ht),
                              2.55,2.25,COPPER,12,.32)
    for x in [-480,-240,0,240,480]:
        ibeam((x,-half,-44),(x,half,-44),16,21)
        ibeam((x,-half,-200),(x,half,-200),14,16)
    for i in range(4):
        x=-480+i*240
        m.beam((x,-half,-196),(x+240,half,-196),7,7,STEEL,.7)


def arch():
    for i in range(23):
        a=i*math.pi/23+.0016;b=(i+1)*math.pi/23-.0016
        def pt(t,rise,r,y):return (r*math.cos(t),y,-462+rise*math.sin(t))
        face=[pt(a,397,439,-262),pt(b,397,439,-262),pt(b,445,489,-262),pt(a,445,489,-262)]
        prism("Radial voussoir",face,(0,524,0),LIGHT if i%4 else STONE,1.3)
        if 1<=i<22:
            outer=[pt(t,445,489,-251) for t in (a,b)]
            x0,_,z0=outer[0];x1,_,z1=outer[1]
            if max(z0,z1)<-26:
                prism("Arch haunch masonry",[(x0,-251,z0),(x1,-251,z1),(x1,-251,-24),(x0,-251,-24)],
                      (0,502,0),STONE,1.1)
    for side in [-1,1]:
        for j in range(7):
            w=60+max(0,4-j)*2.5
            m.box((side*(500-w/2),0,-1026+j*83),(w-.7,526-j*1.8,82),STONE,1.8)
    m.box((0,0,-20.7),(998.8,530,6.6),LIGHT,1.4)


def parapet():
    x=-99
    m.lathe("Octagonal carved baluster",(x,0,0),[(0,17),(5,17),(9,14),(14,14),(20,10),
           (51,9.3),(60,12),(65,13),(71,10),(79,15),(84,13),(88,8),(92,4)],LIGHT,12,0)
    # Each rail is a single bay between adjacent post shoulders.
    for z,w,h in [(9,15,12),(59,15,9),(69,20,10)]:
        m.box((20,0,z),(215,w,h),LIGHT,1.8)
    for p in [-57,-8,41,90]:
        line=[(p-15,-5,14),(p+16,-5,14),(p+9,-5,21),(p+6,-5,36),
              (p+13,-5,54),(p-12,-5,54),(p-5,-5,38),(p-7,-5,24)]
        prism("Pierced stone rail tracery",line,(0,10,0),STONE,1.2)


def pump_bay(service=False):
    for x in [-282,282]:
        m.box((x,153,204),(34,55,408),'FoundryStone',2.4)
        ibeam((x,22,0),(x,22,401),27,30)
    m.box((0,348,-12),(598,699,24),'FoundryStone',2)
    m.box((0,693,204),(597,20,406),'FoundryStone',1.4)
    m.box((0,30,76),(531,59,152),'FoundryStone',2.2)
    m.box((0,28,371),(534,55,69),PLATE,1.6)
    for x in [-216,207]:m.box((x,28,244),(94,55,185),STEEL,1.2)
    m.box((0,33,157),(342,78,12),PLATE,1.3)
    m.box((0,42,329),(345,84,12),PLATE,1.3)
    for j in range(4):
        x=-128+j*84
        m.box((x,78,243),(78,9,152),'AmberPane' if service and j in [1,2] else 'PumpGlass',1.0)
        if j<3:m.box((x+42,52,244),(6,51,173),STEEL,.9)
        for z in [212,271]:m.box((x,55,z),(80,19,4.2),PLATE,.55)
    if service:
        m.box((-46,-60,144),(431,120,16),PLATE,1.7)
        for x in [-229,131]:
            m.beam((x,6,53),(x,-107,136),8,10,STEEL,1)
            m.box((x,-108,191),(7,7,81),STEEL,.8)
        m.beam((-230,-108,230),(136,-108,230),6,7,COPPER,.7)
        for xx in [208,256]:m.pin((xx,-33,0),(xx,-33,411),3.3,3.3,PLATE,14,.4)
        rung=m.pin((208,-33,22),(256,-33,22),2.2,2.2,COPPER,14,.35)
        # Arrays use object space; a world-space offset is converted to the aligned rung's local axes.
        m.array(rung,14,rung.rotation_euler.to_matrix().transposed() @ Vector((0,0,29)))
    else:
        for x in [-221,218]:
            m.beam((x,9,298),(x,-87,335),7,10,STEEL,1)
        prism("Folded canopy", [(-252,-103,336),(252,-103,336),(252,5,351),(-252,5,351)],
              (0,0,7),PLATE,1.0)
    for x in [-259,259]:
        m.pin((x,-16,1),(x,-16,417),8.2,8.2,COPPER,16,.55)
        for z in [64,276]:
            m.pin((x,-16,z),(x,-16,z+6),10.0,10.0,PLATE,16,.42)
            m.box((x,0,z+3),(12,25,6),STEEL,.6)


def end_wall():
    m.box((0,351,8),(35,700,16),'FoundryStone',1.6)
    for y in [55,351,648]:
        ibeam((0,y,16),(0,y,411),24,29)
    for y in [201,500]:
        for z,h in [(66,97),(351,109)]:
            m.box((1,y,z),(27,263,h),'FoundryStone',1.4)
        m.box((17,y,207),(8,250,172),'PumpGlass',.8)
        for j in [-1,0,1]:m.box((0,y+j*67,208),(37,4,173),PLATE,.55)
    ibeam((0,0,409),(0,700,409),26,18)


def bent():
    for s in [-1,1]:
        for t in [-1,1]:
            m.box((s*229,t*201,17),(79,83,34),'FoundryStone',3)
            ibeam((s*229,t*201,34),(s*208,t*183,409),37,47)
    for y in [-183,183]:
        ibeam((-243,y,403),(243,y,403),30,29)
        for s in [-1,1]:m.beam((s*222,y,78),(0,y,360),16,19,PLATE,1.3)
    for x in [-208,208]:ibeam((x,-207,406),(x,207,406),25,24)


def furnace():
    m.lathe("Blast furnace pedestal",(0,0,0),[(0,153),(26,153),(37,135),(83,118),
           (121,119),(148,129),(171,129)],'FoundryStone',24,0)
    m.lathe("Riveted blast jacket",(0,0,0),[(170,113),(225,144),(468,128),(497,112),
           (516,102),(710,71),(732,69),(761,54),(844,50),(855,58),(869,58)],PLATE,32,0)
    for z,r in [(228,144),(381,135),(491,116),(711,73),(842,53)]:
        m.ring((0,0,z),r,r,3.2,STEEL)
    for j in range(6):
        a=j*math.tau/6
        def at(r,h):return (r*math.cos(a),r*math.sin(a),h)
        m.path([at(148,83),at(153,277),at(143,484),at(94,691),at(79,755)],8.9,
               COPPER,name="Furnace service riser",resolution=3)
        if j%2==0:m.beam(at(141,181),at(142,450),13,17,STEEL,1.2)
    for j in range(10):
        a=j*math.tau/10
        p=(69*math.cos(a),69*math.sin(a),735)
        m.box(p,(5,18,28),'AmberPane',1.2,a)


def lookout(cloud):
    # Both histories reuse the four footings, floor elevations, eave projection and crown line.
    mat=WOOD if cloud else STEEL
    for s in [-1,1]:
        for t in [-1,1]:
            x,y=s*210,t*181
            if cloud:timber_post(x,y,348)
            else:
                m.box((x,y,16),(78,80,32),'FoundryStone',2.3)
                ibeam((x,y,32),(x,y,350),47,48)
            m.beam((x,y,343),(x*.70,y*.72,454),22,24,mat,1.8)
    m.box((0,0,346),(489,432,20),LIGHT if cloud else PLATE,2.5)
    for s in [-1,1]:
        for t in [-1,1]:
            x,y=s*133,t*110
            if cloud:m.lathe("Upper gallery column",(x,y,357),[(0,17),(12,18),(227,14),(242,17)],WOOD,18,0)
            else:ibeam((x,y,357),(x,y,599),25,27)
        m.beam((-136,s*111,582),(136,s*111,582),20,23,mat,1.4)
    m.box((0,0,594),(345,307,18),mat,1.6)
    roof(505,466,603,metal=not cloud)
    m.lathe("Crown fitting",(0,0,667),[(0,16),(12,13),(29,9),(51,3)],
            'AntiqueGold' if cloud else 'LampGlass',12,0)
    # The bell yoke is keyed into the main gallery columns. Its open silhouette aligns across realms.
    for side in (-1,1):
        spine=[(0,side*126,585),(0,side*161,668),(0,side*171,733),(0,side*141,799),(0,side*93,853)]
        for a,b,r in zip(spine,spine[1:],[30,29,23,17]):
            m.beam(a,b,r*1.20,r*1.50,LIGHT if cloud else PLATE,2.2)
        m.pin((-20,side*141,799),(20,side*141,799),12,12,'AntiqueGold' if cloud else 'DarkCopper',12,.9)
    m.pin((0,-134,804),(0,134,804),5,5,'AntiqueGold' if cloud else PLATE,12,.7)
    m.lathe("Suspended bronze signal bell",(0,0,711),[(0,47),(7,48),(12,40),(48,27),(57,18),(67,7),(91,5)],
            'AntiqueGold' if cloud else 'DarkCopper',32,0)



def roof_bay():
    prism("Pump hall roof pan",[(-299,-34,0),(299,-34,0),(299,714,20),(-299,714,20)],
          (0,0,-18),'FoundryStone',1.7)
    for y in [-34,711]:
        m.box((0,y,22),(598,15,30),PLATE,1.3)
    for x in [-211,198]:
        m.lathe("Roof extractor",(x,390,11),[(0,54),(7,55),(14,45),(51,45),(56,54),
                (62,54),(71,38),(88,27)],STEEL,24,0)
        for j in range(8):
            a=j*math.pi/4
            m.box((x+45*math.cos(a),390+45*math.sin(a),46),(4.5,16,15),PLATE,1.1,a)


def gallery_bay():
    for s in [-1,1]:
        for t in [-1,1]:
            x=s*80;y=t*191
            m.lathe("Gallery footing",(x,y,0),[(0,19),(7,21),(14,16),(20,13)],LIGHT,12,0)
            m.lathe("Gallery post",(x,y,20),[(0,13),(32,13.4),(202,11),(216,11.3)],WOOD,16,0)
            m.beam((x,y,190),(x,y-t*40,234),8,10,WOOD,1.0)
        m.beam((s*80,-217,236),(s*80,217,236),16,20,'Vermilion',1.4)
        m.beam((s*84,-200,74),(s*84,200,74),8,9,WOOD,.85)
        for y in range(-141,150,47):m.box((s*83,y,44),(6,7,55),'Vermilion',.75)
    m.box((0,0,-7),(220,432,14),WOOD,1.8)
    roof(438,252,252)


makers={'PumpRoof':roof_bay,'NorthGallery':gallery_bay,'SteelDeck':lambda:road(True),'StoneCourse':lambda:road(False),'RivetSpan':rivet_span,
        'RiverArch':arch,'NorthParapet':parapet,'NorthGate':gate,'NorthGantry':portal,
        'PumpBayUnit':pump_bay,'PumpServiceBay':lambda:pump_bay(True),'PumpEndWall':end_wall,
        'PumpBent':bent,'NorthFurnace':furnace,'NorthIronLookout':lambda:lookout(False),
        'NorthCloudLookout':lambda:lookout(True)}

from bridge_landscape import makers as landscapes
makers.update(landscapes)
