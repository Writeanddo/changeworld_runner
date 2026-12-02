"""Playable North Bridge. Dimensions and surface elevations are in centimetres."""
import math
import unreal as u
from citykit import IRON, CLOUD, SHARED, V, hero_mesh, spawn
from bridge_architecture import deck

BOTH = (IRON, CLOUD)
WELLS = [(13230 + i * 222, 605, 330) for i in range(3)]
LOOKOUT = (14625, 210, 885)
GATE = (15650, 0, 1120)


def platform(c, x0, x1, width, sides, z0, z1=None, y=0, rails=False, rail_inset=12.4, rail_thickness=23, rail_sides=(-1,1), supports=(.18, .82)):
    z1 = z0 if z1 is None else z1
    deck(c, (x0, y, z0), (x1, y, z1), width, rails, None, sides, sides, sides, rail_inset, rail_sides)
    for side in sides:
        if rails:
            for sign in rail_sides:
                line = y + sign * (width / 2 - rail_inset)
                c.girder(side, "Shell", (x0, line, z0+50), (x1, line, z1+50), rail_thickness, 100, True)
        for t in supports:
            x, z = x0 + (x1-x0)*t, z0 + (z1-z0)*t
            model = "InductionRunnerPier" if side == IRON else "SpringRunnerPier"
            c.part(side, model, None, (x, y, z-(40 if side == IRON else 142)), (.94, 1.18, 1))


def safe_pad(c, name, x0, x1, width, z, open_left_until=None):
    if open_left_until:
        platform(c, x0, open_left_until, width, BOTH, z, rails=True, rail_sides=(1,), supports=())
    platform(c, open_left_until or x0, x1, width, BOTH, z, rails=True)
    x = (x0+x1)/2
    # The whole landing is a checkpoint, including a fast touch on either shoulder.
    c.node("Checkpoint", SHARED, name, (x, 0, z+90), ((x1-x0)/2-5, width/2, 105))
    for side, lamp in ((IRON, "ServiceLight"), (CLOUD, "JadeLantern")):
        c.part(side, lamp, None, (x+40, -width/2+20, z+2), (.62, .62, .72))


def wall(c, side, key, x0, x1, y, z, normal, exit_height):
    mid = (x0+x1)/2
    actor = spawn(u.RealmNode, (mid, y, z))
    actor.set_actor_label("RS_"+key)
    actor.set_editor_property("key", key)
    actor.set_editor_property("kind", u.RealmKind.RUN_WALL)
    actor.set_editor_property("side", getattr(u.RealmSide, side))
    half_height = 122 if key == 'GateInduction' else 235
    actor.set_editor_property("extent", V((x1-x0)/2, 60, half_height))
    actor.set_editor_property("destination", V(0, normal, exit_height-z))
    # The probe belongs to its wall so a late shift can identify the exact blocking component.
    crown = 0 if side == IRON else 3.32*100*half_height/168 - half_height
    actor.shell.set_box_extent(V((x1-x0)/2, 48, half_height+crown/2))
    actor.shell.set_relative_location(V(0, -normal*48, crown/2), False, False)
    bays = max(1, round((x1-x0)/440))
    span = (x1-x0)/bays
    iron = side == IRON
    for i in range(bays):
        x = x0+(i+.5)*span
        c.part(side, "InductionRunWall" if iron else "LacquerRunEaves", None,
               (x, y, z), (span/500, -normal, half_height/168))
        if key == "GateInduction":
            c.part(side, "InductionRailBent", None, (x, y-normal*29, z-half_height),
                   (.85, -normal*.78, .78))
            continue
        back = y-normal*55
        c.part(side, "InductionRunnerPier" if iron else "SpringRunnerPier", None,
               (x, back, z-half_height-8), (.79, .48, 1))
        c.girder(side, "MillSteel" if iron else "Bark", (x, back, z-280), (x, y-normal*38, z-170), 29, 31)


def anchor(c, side, key, point, landing):
    iron = side == IRON
    x, y, z = point
    goal = (landing[0], landing[1], landing[2]+90)
    c.node("Anchor", side, key, point, (100,100,100), dest=tuple(b-a for a,b in zip(point,goal)),
           model="MagnetSocket" if iron else "PalaceDrop")
    reach = -460 if iron else 460
    mat = "MillSteel" if iron else "Bark"
    c.girder(side, mat, (x,y+reach,z+133), (x,y,z+133), 30, 32)
    c.girder(side, mat, (x,y+reach,z-25), (x,y+reach*.22,z+121), 19, 20)
    c.girder(side, mat, (x,y+reach,z-430), (x,y+reach,z+150), 39, 42)
    c.rod(side, "Copper" if iron else "Bronze", (x,y,z+133), (x,y,z+15), 5)


def slide_gate(c, side, x, y, z, width):
    top=393
    iron = side == IRON
    for sign in (-1, 1):
        cy = y + sign * (width/2-6 if iron else width*4.48/9)
        c.box(side, "Shell", (x,cy,z+202), (85,42 if iron else 56,404), solid=True)
    if iron:
        c.part(side,"HalfFloodGate",None,(x,y,z),(1,width/610,1))
    else:
        c.part(side,"SpringLookoutLintel",None,(x,y,z),(1,width/900,1))
    c.box(side, "Shell", (x,y,z+(125+top)/2), (46,width+65,top-125), solid=True)


def thermal_rail(c):
    points = []
    for i in range(25):
        t=i/24
        points.append((12750+1300*t, 110+865*math.sin(math.pi*t)+230*t, 685+70*t+100*math.sin(math.pi*t)))
    a,b = points[0],points[-1]
    rail=c.node("Rail",IRON,"IntakeRail",a,(140,145,160),dest=tuple(b[j]-a[j] for j in range(3)),
                model="MagnetSocket",model_offset=(0,0,26))
    rail.track.clear_spline_points(False)
    for i,p in enumerate(points):
        rail.track.add_spline_point(V(*(p[j]-a[j] for j in range(3))),u.SplineCoordinateSpace.LOCAL,False)
        rail.track.set_spline_point_type(i,u.SplinePointType.LINEAR,False)
    rail.track.update_spline()
    for i,(a,b) in enumerate(zip(points,points[1:])):
        yaw=math.degrees(math.atan2(b[1]-a[1],b[0]-a[0]))
        pitch=math.degrees(math.asin((b[2]-a[2])/math.dist(a,b)))
        c.part(IRON,"FreightRail",None,((a[0]+b[0])/2,(a[1]+b[1])/2,(a[2]+b[2])/2-100),
               (math.dist(a,b)/400,1,1),(yaw,pitch,0))
        if i%4==0:
            c.part(IRON,"InductionRailBent",None,(a[0],a[1],a[2]-109),r=(yaw,0,0))
            c.part(IRON,"InductionRunnerPier",None,(a[0],a[1]+154,a[2]-368),(.74,.78,1))
    x,y,z=points[-1]
    for dy in (-125,125):
        c.part(IRON,"InductionRunnerPier",None,(x,y+dy,z+125),(.51,.54,.38))
        c.box(IRON,"Amber",(x-19,y+dy,z+119),(17,34,55))
        c.part(IRON,"ServiceLight",None,(x,y+dy,z+133),(.65,.65,.60))
    warning=spawn(u.RealmNode,(x,y,z+123))
    warning.set_actor_label("RS_RailBreak")
    warning.set_editor_property("kind",u.RealmKind.BEACON)
    warning.set_editor_property("side",u.RealmSide.IRON)
    warning.set_editor_property("key","RailBreak")
    warning.tags=["RailBreak"]
    for i,src in enumerate(WELLS):
        x=13960+75*i
        pos=(x,370,760)
        plume=c.node("Wind",CLOUD,"IntakeUpdraft"+str(i),pos,(x-13850 if i==0 else 385-i*5,400,430),
                     dest=(LOOKOUT[0]-x,LOOKOUT[1]-pos[1],4600))
        plume.set_editor_property("well_order",i)
        plume.set_editor_property("heading", 50)
        # VFX rises from the corresponding physical well.
        plume.effect.set_relative_location(V(*(v-p for v,p in zip(src,pos))),False,False)


def build_course(c):
    platform(c,-950,1250,900,(IRON,),0)
    platform(c,1050,2050,620,(CLOUD,),0)
    platform(c,1850,2550,535,(IRON,),0)
    c.part(CLOUD,hero_mesh("GnarledTree"),None,(2215,0,-24),(1.18,1.80,1.40))
    for y in (-365,365):
        c.part(CLOUD,"SpringRunnerPier",None,(2218,y,4),(1.18,1.15,.76))
        c.part(CLOUD,"CloudArchSpring",None,(2250,y,-29),(.72,.75,.74),(90 if y<0 else -90,0,0))
    c.box(CLOUD,"Shell",(2215,0,265),(330,880,550),solid=True)
    platform(c,2400,2550,620,(CLOUD,),0)
    platform(c,2550,2850,620,(CLOUD,),0,65)
    platform(c,2850,3050,780,(CLOUD,),65,145,rails=True)
    safe_pad(c,"BridgeHead",3050,3550,780,145)

    platform(c,3550,4450,560,(IRON,),145,rails=True,rail_sides=(1,))
    slide_gate(c,IRON,3760,0,145,560)
    wall(c,IRON,"WestInduction",4360,5180,-145,235,1,205)
    wall(c,CLOUD,"EastEaves",5020,5920,-145,235,1,205)
    safe_pad(c,"RootFar",5840,6880,820,205,open_left_until=6010)

    anchor(c,IRON,"SpanHoist",(7450,-55,675),(7950,0,415))
    platform(c,7600,8300,680,BOTH,415,rails=True)
    for side in BOTH:
        c.girder(side,"MillSteel" if side==IRON else "Pale",(8290,-330,435),(8290,330,435),21,40,True)
    anchor(c,CLOUD,"BellOnChain",(8580,65,925),(9275,0,630))
    safe_pad(c,"BellLanding",8900,9650,780,630)

    platform(c,9650,9980,550,(IRON,),630,695)
    platform(c,9980,10950,550,(IRON,),695)
    platform(c,10800,11650,565,(CLOUD,),695,615)
    platform(c,11650,12100,565,(CLOUD,),615,550)
    for side,key,kind,mesh,pos,width in (
        (IRON,"NorthWelder","Spider","WeldSpider",(10300,0,765),550),
        (CLOUD,"SpringLizard","Lizard","SteamLizard",(11500,0,700),565)):
        guard=c.threat(kind,side,key,pos,sculpt=mesh)
        guard.tags=["LaneGuard"]
        guard.shell.set_box_extent(V(24,width/2+30,112))
        guard.shell.set_relative_location(V(0,0,38),False,False)
        # The two receivers make the width of the field visible from the approach.
        for sign in (-1,1):
            cy=sign*(width/2-8)
            c.part(side,"ServiceLight" if side==IRON else "JadeLantern",None,(pos[0],cy,pos[2]-70),(.78,.78,1.14))
    platform(c,10400,11140,175,(IRON,),945,y=205)
    platform(c,11140,11450,175,(CLOUD,),945,y=205)
    safe_pad(c,"IntakePost",12100,12800,820,550)

    thermal_rail(c)
    platform(c,14200,15050,900,BOTH,LOOKOUT[2],y=LOOKOUT[1],rails=True,rail_inset=6,rail_thickness=46)
    slide_gate(c,CLOUD,14980,LOOKOUT[1],LOOKOUT[2],900)
    wall(c,IRON,"GateInduction",14240,15200,735,1230,-1,1230)
    anchor(c,CLOUD,"HomeBell",(15265,205,1225),GATE)
    platform(c,15300,16000,940,(CLOUD,),GATE[2],rails=True)
    # The open shoulder receives the kick from outside the lookout guardrail.
    platform(c,15300,15650,1120,(IRON,),GATE[2],y=90,rails=True,rail_sides=(-1,))
    platform(c,15650,16000,940,(IRON,),GATE[2],rails=True)
    points=[(0,0,10),(1110,0,12),(1910,0,10),(2470,0,14),(3270,0,153),
            (3760,-18,155),(4380,-101,225),(5060,-107,250),(5660,-107,250),(6300,0,215),
            (7450,-55,675),(7950,0,425),(8580,65,925),(9275,0,645),
            (10300,0,732),(10880,0,705),(11500,0,654),(12450,0,562),
            (12750,110,685),(13400,1080,805),(14050,340,755),(14625,210,900),
            (15000,210,900),(15265,205,1225),(15650,0,1132)]
    targets=["WakeStone","BridgeHead","BridgeHead","BridgeHead","WestInduction","WestInduction",
             "EastEaves","EastEaves","RootFar","SpanHoist","SpanHoist","BellOnChain","BellLanding",
             "NorthWelder","SpringLizard","SpringLizard","IntakePost","IntakeRail","IntakeRail",
             "IntakeUpdraft1","BridgeCloud","HomeBell","HomeBell","IntoOldStreet"]
    c.guide(points,0,targets)
    c.stop("StreetCorner",(0,0,92))
