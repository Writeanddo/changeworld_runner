"""Surveyed terrace sections shared by the Blender terrain and level dressing."""
import bisect
import math

# X, distance to the curb-side lip, ground, gallery setback, gallery elevation, ridge elevation.
WEST=[(-4700,1690,-380,530,115,990),(-1700,1190,-220,570,360,1550),(0,890,-90,510,480,1820),
      (1700,790,-100,640,640,2060),(2700,540,3,620,555,1370),(3600,475,21,540,465,1830),
      (4250,560,32,530,475,2020),(5650,1290,-100,660,850,2960),(7400,1880,-200,680,1140,3650),
      (9050,1490,-135,610,720,2440),(10600,1090,-130,530,536,1860),(11730,645,182,620,532,2140),
      (13100,1170,-104,695,742,3040),(15300,1600,-120,720,1170,4550),(17400,2030,-240,720,920,3290),
      (19900,2750,-350,890,828,3400),(23600,2800,-550,1060,1350,5200)]
EAST=[(-4700,2200,-230,770,850,2420),(-1150,1380,-110,690,780,2170),(0,1160,-150,655,640,1650),
      (1850,920,-160,590,460,1890),(3250,1280,-130,550,700,2490),(4700,1400,-50,750,1010,2850),
      (6400,1780,-270,810,800,2150),(7800,1250,-15,635,615,1930),(9450,1750,-200,750,795,2340),
      (11500,1550,-70,790,1120,3440),(13200,1950,-130,920,1430,5010),(14800,1770,-260,850,1050,3130),
      (17000,2010,-250,870,750,2470),(19400,2560,-330,1010,930,3480),(23600,3130,-570,890,1630,5510)]


# Water cuts through the upper terrace and leaves a recessed face below the spill lip.
FALLS=[(-1,5660,1.35),(1,7320,1.85),(-1,12830,1.62),(1,15100,1.93)]

def survey(x,side):
    table=WEST if side<0 else EAST
    xs=[row[0] for row in table]
    i=max(0,min(len(xs)-2,bisect.bisect_right(xs,x)-1))
    a,b=table[i],table[i+1]
    t=max(0,min(1,(x-a[0])/(b[0]-a[0])))
    return tuple(av+(bv-av)*t for av,bv in zip(a[1:],b[1:]))


def bank(side):
    import bmesh
    from mathutils import Vector
    import meshkit as m
    import random
    table=WEST if side<0 else EAST
    xs=set(row[0] for row in table)
    xs.update(range(-4700,23600,137))
    for bank_side,center,width in FALLS:
        if side==bank_side:
            xs.update(center+round(delta*width) for delta in (-210,-105,-70,0,70,105,210))
    bm=bmesh.new()
    rows=[]
    for x in sorted(xs):
        lip,z,setback,terrace,peak=survey(x,side)
        fold=(math.sin(x*.0047+side)*.58+math.sin(x*.011+.7)*.25+math.sin(x*.021)*.17)
        facet=math.sin(x*.0029+side*1.7)
        # The first shelf carries trees, the second carries the hanging galleries. The ridge has a
        # common toe and continuous rear slope, including at the waterfall notches.
        profile=[(-520,-3170),(-358,-2140+fold*117),(-226,-1390+facet*190),
                 (-187+fold*44,-616+fold*99),(-65+fold*26,z-215+fold*44),(-21,z-32),
                 (0,z),(197,z+8),(setback-105,terrace-215+62*facet),(setback,terrace),
                 (setback+310,terrace+7),(setback+446,terrace+238+70*fold),
                 (setback+680,terrace+(peak-terrace)*.48+140*facet),
                 (setback+805+117*facet,peak*.82+140*fold),
                 (setback+1050+113*fold,peak+175*fold),(setback+1335,peak*.91+140*facet),
                 (setback+2020,peak*.48+180*facet),(setback+3310,-185),(setback+3620,-3170)]
        for bank_side,center,width in FALLS:
            if side!=bank_side:continue
            t=max(0,min(1,(203-abs(x-center)/width)/110))
            recess=t*t*(3-2*t)
            if recess:
                for j in range(1,10):
                    lateral,elev=profile[j]
                    cliff=setback+(82 if j<8 else (58 if j==8 else -22))
                    profile[j]=(lateral+(cliff-lateral)*recess,elev)
        # Stepped bedding planes turn the long exposed wall into coherent ribs with recessed seams.
        detailed=[]
        for j,(offset,height) in enumerate(profile):
            detailed.append((offset,height))
            if j not in (2,3,7,11,12,13,15):continue
            yo,zh=profile[j+1]
            for t,push in [(.30,0),(.43,-22),(.48,-34),(.54,7),(.73,11)]:
                rhythm=1+.55*math.sin(x*.0082+j*.37)
                rib=(.30+.70*abs(math.sin(x*.00165+j*.20)))**4
                relief=(48+115*rib)*math.sin(t*math.pi)*math.sin(x*.0057+.52*j)
                detailed.append((offset+(yo-offset)*t+push*rhythm+relief,
                                 height+(zh-height)*t+22*math.sin(x*.0045+j)*math.sin(math.pi*t)))
        profile=detailed
        rows.append([bm.verts.new((x,-side*(lip+y),height)) for y,height in profile])
    rng=random.Random(807 if side<0 else 191)
    for a,b in zip(rows,rows[1:]):
        for k in range(len(a)-1):
            quad=[a[k],b[k],b[k+1],a[k+1]]
            if rng.random()<.5:quad=quad[1:]+quad[:1]
            n=(Vector(quad[1].co)-quad[0].co).cross(Vector(quad[3].co)-quad[0].co)
            slope=abs(n.normalized().z)
            position=quad[0].co
            shelf=slope>.90 and position.z>-100
            mineral=math.sin(position.z*.0082+position.x*.00065)+.52*math.sin(position.x*.0021)
            slot=3 if shelf else 2 if mineral<-.80 else 1 if mineral>.88 else 0
            for indices in [(0,1,2),(0,2,3)]:
                face=bm.faces.new([quad[j] for j in indices])
                face.material_index=slot
    bm.faces.new(rows[0]);bm.faces.new(list(reversed(rows[-1])))
    for a,b in zip(rows,rows[1:]):bm.faces.new((a[0],a[-1],b[-1],b[0]))
    bmesh.ops.recalc_face_normals(bm,faces=bm.faces[:])
    obj=m.mesh("Continuous eroded gorge shoulder",bm,"GorgeStone")
    for mat in ["GorgeChalk","GorgeShade","SiltMoss"]:obj.data.materials.append(m.mat(mat))


def root():
    import meshkit as m
    from bridge_sculpt import sweep
    pts=[(-204,-655,-9,63,44),(-179,-548,16,62,47),(-139,-413,41,56,43),
         (-119,-269,92,46,35),(-78,-132,140,40,29),(0,-12,154,40,31),
         (65,92,126,32,25),(120,177,79,27,21),(205,247,29,23,16),
         (284,306,5,16,7),(335,323,3.7,2.8,1.5)]
    mirror=lambda rows:[(x,-y,z,w,h) for x,y,z,w,h in rows]
    sweep("Swept load-bearing root crossing the broken span",mirror(pts),'RootBark',axis=(1,0,0),radius=4.5,soft=True)
    for j in range(7):
        rib=[]
        for k,(x,y,z,w,h) in enumerate(pts):
            angle=.28+2.65*j/6+.24*math.sin(.68*k+j*.43)
            rib.append((x+w*.99*math.cos(angle),-y+.16*w*math.cos(angle),z+h*.96*math.sin(angle)))
        m.path(rib,4.2 if j%3 else 6.1,'Bough' if j%3 else 'RootBark',
               [.12,.77,1.12,1,.95,1.10,1,.86,.67,.38,.045],name="Cambium fluting",resolution=5)
    for n,(start,end) in enumerate([(1,(-355,-486,-22)),(2,(-348,-345,-7)),(3,(-207,-148,-7)),
                                     (7,(323,154,13)),(8,(405,247,13)),(8,(393,350,11))]):
        a=pts[start];ex,ey,ez=end
        sub=[(*a[:3],20,14),(a[0]*.74+ex*.26,a[1]*.69+ey*.31,a[2]*.65+3,15,11),
             ((a[0]+ex)/2,(a[1]+ey)/2,a[2]*.28+5,9,6.5),(ex-11,ey-4,ez+2.4,3.3,2.1),
             (ex,ey,ez,1,.68)]
        sweep("Root toe",mirror(sub),'RootBark',axis=(1,0,0),radius=1.8,soft=True)


def lock_leaf():
    import meshkit as m
    from bridge_modules import prism,ibeam
    for k in range(9):
        y=(k-4)*122
        line=[(-38,y-60,7),(-38,y+60,7),(-38,y+60,337),(-38,y+45,385),
              (-38,y+35,411),(-38,y-55,411),(-38,y-60,390)]
        prism("Welded flood gate leaf",line,(63,0,0),'MillSteel',2.1)
        ibeam((-44,y-57,12),(-44,y-57,405),11,16)
        if k in [0,1,7,8]:
            for z in [59,235]:
                m.beam((-46,y-47,z),(-46,y+47,z+72),9,13,'DarkCopper',1.4)
    for s in [-1,1]:
        ibeam((0,s*566,0),(0,s*566,425),43,68)
        m.box((-8,s*566,15),(107,94,30),'FoundryStone',2.5)
    ibeam((0,-565,417),(0,565,417),66,24)


def falls():
    import meshkit as m
    import bmesh
    bm=bmesh.new()
    rows=[]
    for z,y,width in [(9,20,.80),(5,0,.85),(-14,-21,.91),(-64,-38,.97),(-170,-48,1),
                       (-320,-60,1.04),(-510,-77,1.08),(-738,-89,1.13),(-940,-97,1.20)]:
        row=[]
        for i in range(23):
            u=(i-11)/11
            rib=(3.2*math.cos(i*2.73)+2.8*math.sin(i*.92-z*.004))
            row.append(bm.verts.new((u*82*width+2.2*math.sin(i*.48-z*.008),y+rib,z)))
        rows.append(row)
    for a,b in zip(rows,rows[1:]):
        for k in range(len(a)-1):bm.faces.new((a[k],b[k],b[k+1],a[k+1]))
    m.mesh("Water split by the bedrock lip",bm,"NorthWater",True)



def race():
    """Stone-lined lower watercourse below the northern lookout."""
    import bmesh
    import meshkit as m
    from bridge_modules import prism
    bm=bmesh.new();rows=[]
    def curve(x):return 43*math.sin(x*.00152)-22*math.cos(x*.0024)
    for x in range(-1980,1981,110):
        mid=curve(x)
        rows.append([bm.verts.new((x,mid+y,3+.43*math.sin(x*.015+y*.056))) for y in (-145,-77,0,77,145)])
    for a,b in zip(rows,rows[1:]):
        for i in range(4):bm.faces.new((a[i],b[i],b[i+1],a[i+1]))
    m.mesh("Water between retaining faces",bm,"RaceWater",True)
    for side in (-1,1):
        def edge(xx,d):return curve(xx)+side*d
        for i in range(22):
            x=-1980+i*180
            line=[(x+1,edge(x,139),11),(x+179,edge(x+180,139),11),
                  (x+179,edge(x+180,176),16),(x+1,edge(x,176),16)]
            prism("Weathered ashlar lip",line,(0,0,-43),'NorthStone',2.1)
            backing=[(x+1,edge(x,150),-27),(x+179,edge(x+180,150),-27),
                     (x+179,edge(x+180,183),-26),(x+1,edge(x,183),-26)]
            prism("Channel retaining course",backing,(0,0,-107),'GorgeShade',2.0)
        for x in range(-1760,1790,440):
            span=[(x-21,edge(x,158),-121),(x+21,edge(x,158),-121),
                  (x+25,edge(x,205),-121),(x-25,edge(x,205),-121)]
            prism("Channel footing",span,(0,0,-124),'NorthStone',1.8)


def maple():
    from mathutils import Vector
    import meshkit as m
    import random
    rng=random.Random(3207)
    m.path([(0,0,-4),(-4,6,25),(-12,15,88),(-18,18,148),(-8,21,215),
            (10,11,281),(3,20,351)],22,'RootBark',[1.66,1.3,1,.86,.70,.42,.12],
           name="Grafted maple trunk",resolution=4)
    for i in range(6):
        a=i*math.tau/6+.18
        m.path([(-3,5,27),(23*math.cos(a),21*math.sin(a),9),
                (49*math.cos(a-.1),50*math.sin(a-.1),2),(77*math.cos(a-.17),74*math.sin(a-.17),.8)],
               8,'RootBark',[1.4,1,.39,.05],name="Ground flare",resolution=3)
    leaves=[[],[],[]]
    for i in range(9):
        a=i*2.399+.27
        start=Vector((-12,16,113+(i%4)*35))
        radial=Vector((math.cos(a),math.sin(a),0));lateral=Vector((-radial.y,radial.x,0))
        radius=135+18*(i%4)
        elbow=start+radial*(radius*.52)+Vector((0,0,62+i%3*21))
        end=start+radial*radius+Vector((0,0,119+i%3*23))
        m.path([start,elbow,end],10,'RootBark',[1.2,.71,.16],name="Ascending maple scaffold",resolution=3)
        for j in range(5):
            t=.36+j*.133
            branch=elbow.lerp(end,t)
            side=1 if j%2 else -1
            tip=branch+radial*rng.uniform(24,64)+lateral*(side*rng.uniform(22,75))+Vector((0,0,rng.uniform(13,42)))
            m.path([branch,branch.lerp(tip,.54)+Vector((0,0,6)),tip],4.0,'Bough',[1.2,.67,.13],name="Leaf-bearing bough",resolution=2)
            for k in range(4):
                base=branch.lerp(tip,.36+.17*k)
                apex=base+radial*rng.uniform(12,36)+lateral*rng.uniform(-28,28)+Vector((0,0,rng.uniform(4,20)))
                m.path([base,apex],1.25,'Bough',[1,.17],name="Fine twig",resolution=2)
                for n in range(21):
                    u=(n+.45)/21
                    leaf=base.lerp(apex,u)+lateral*((1 if n%2 else -1)*rng.uniform(4,18))+Vector((0,0,rng.uniform(-3,3)))
                    shade=rng.choices([0,1,2],weights=[3,5,2] if i%3 else [1,3,5])[0]
                    leaves[shade].append((leaf,rng.uniform(13,23),a+rng.uniform(-1.5,1.5),rng.uniform(-.48,.95)))
    for group,material in zip(leaves,['MapleLeafShade','MapleLeafCopper','MapleLeafSun']):
        m.leaf_batch(group,material)

makers={'NorthMaple':maple,'NorthWestBank':lambda:bank(-1),'NorthEastBank':lambda:bank(1),
        'NorthBridgeRoot':root,'NorthLock':lock_leaf,'NorthFalls':falls,'NorthRace':race}
