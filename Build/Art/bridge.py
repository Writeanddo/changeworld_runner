from citykit import *
from bridge_architecture import deck, vista
from bridgehead_layout import bridge_stations,route_at,fog_banks

def thermal_well(side,i,point,mesh):
    well=spawn(u.RealmNode,point)
    well.set_actor_label("RS_B07"+("Rotor" if side==IRON else "Spring")+str(i))
    well.set_editor_property("kind",u.RealmKind.THERMAL_WELL)
    well.set_editor_property("side",getattr(u.RealmSide,side))
    well.set_editor_property("well_order",i)
    well.body.set_static_mesh(shape(mesh))


def build(c):
    vista(c)
    for i,(x,y,z,radius) in enumerate(fog_banks):
        bank=spawn(u.LocalFogVolume,(x*100,y*100,z*100))
        bank.set_actor_label("RS_CloudSpringMist"+str(i+1))
        bank.tags=["SpringMist"]
        bank.set_actor_scale3d(V(radius/5,radius/5,radius/5))
        volume=bank.get_component_by_class(u.LocalFogVolumeComponent)
        volume.set_editor_property("radial_fog_extinction",.30 if i<3 else .39)
        volume.set_editor_property("height_fog_extinction",.69)
        volume.set_editor_property("height_fog_falloff",120.)
        volume.set_editor_property("height_fog_offset",-.13)
        volume.set_editor_property("fog_albedo",u.LinearColor(.70,.77,.82,1))
        volume.set_editor_property("fog_emissive",u.LinearColor(.18,.21,.23,1))
        volume.set_editor_property("fog_phase_g",.34)
    for name,p,radius,power,tint in [
        ("WestMagneticCollimator",(1170,-388,276),860,420,(.69,.13,.56)),
        ("EastMagneticCollimator",(1170,383,299),930,360,(1.,.44,.17)),
        ("InvertedStreetGlazing",(2880,-597,530),1230,740,(.91,.19,.43)),
        ("ConcourseCeiling",(4370,705,753),1620,1080,(1.,.48,.20)),
        ("AmethystTramCut",(5500,-920,210),1490,950,(.55,.18,.95)),
        ("CoolingGallery",(12730,-1130,12),625,220,(1.,.32,.11)),
        ("BellEavesSpringBounce",(10150,1910,3010),2720,490,(1.,.81,.65)),
        ("BellPierSkyBounce",(11750,3910,3080),1950,230,(.65,.81,1.))]:
        lamp=spawn(u.PointLight,p)
        spring=name in ("BellEavesSpringBounce","BellPierSkyBounce")
        lamp.set_actor_label("RS_"+name);lamp.set_editor_property("tags",["CloudPractical" if spring else "IronPractical"])
        light=lamp.point_light_component;light.set_mobility(u.ComponentMobility.MOVABLE)
        light.set_editor_property("intensity_units",u.LightUnits.CANDELAS)
        light.set_intensity(power);light.set_light_color(u.LinearColor(*tint));light.set_attenuation_radius(radius)
        light.set_editor_property("source_radius",170 if spring else 35);light.set_cast_shadows(False)
    points=[tuple(round(v*100,3) for v in station) for station in bridge_stations]
    # Short gaps alternate deck and arch. The opposing bank is visible before each committed jump.
    breaks=[(1520,1840,IRON),(2840,3150,IRON),(3720,4040,CLOUD),(4960,5310,CLOUD),
            (6530,7050,IRON),(7960,8300,IRON),(9480,9960,CLOUD),(10820,11170,IRON),
            (12020,12270,CLOUD),(13410,13750,IRON),(14740,15080,CLOUD)]
    for i,(a,b) in enumerate(zip(points,points[1:])):
        def at(x):
            t=(x-a[0])/(b[0]-a[0]);return (x,a[1]+(b[1]-a[1])*t,a[2]+(b[2]-a[2])*t)
        cuts=sorted({a[0],b[0],*(x for l,r,_ in breaks for x in (l,r) if a[0]<x<b[0])})
        for l,r in zip(cuts,cuts[1:]):
            sides=[side for side in (IRON,CLOUD) if not any(lo<(l+r)*.5<hi and side==missing for lo,hi,missing in breaks)]
            open_start={side for lo,hi,side in breaks if hi==l}
            open_end={side for lo,hi,side in breaks if lo==r}
            width=900 if a[0]<2340 else 450 if a[0]<10700 else 690 if a[0]<12500 else 960
            deck(c,at(l),at(r),width,a[0]>=2340,(12070,13020) if l<13020 and r>12070 else None,sides,open_start,open_end)
    guide=[]
    for x in (0,1050,1990,2420,2840,3150,3720,4210,4960,5310,5650,6010,6420,7080,8250,9360,10440,11680,12920,14100,15500):
        y,z=route_at(x/100)
        guide.append((x,100*y+83,100*z+10))
    c.guide(guide,0)
    # The closure order is projected over the gate with a strip of sky beneath the glyphs.
    c.box(IRON,"Shell",(1320,0,210),(80,1170,420),solid=True)
    c.part(IRON,"GravityLamellarClosure",None,(1320,0,0))
    c.part(IRON,"GravityAerialNotice",None,(1320,0,570))
    c.part(IRON,"GravityClosureTitle",None,(1320,0,570))
    for side in [-1,1]:
        c.box(IRON,"Shell",(960,530*side,260),(1050,105,520),solid=True)
        for x in range(-790,1220,220):
            c.part(IRON,"GravityBalustrade",None,(x,side*450,0),(1,1,1),(0 if side<0 else 180,0,0))
    root_y,root_z=route_at(37.8)
    c.part(CLOUD,hero_mesh("GnarledTree"),None,(3780,100*root_y,100*root_z))
    c.box(CLOUD,"Shell",(3780,100*root_y,100*root_z+90),(128,695,156),solid=True)
    # The civil path opens beside the electric net. Both routes reconverge before the lookout.
    welder=c.threat("Spider",IRON,"NorthWelder",(6420,266,218),yaw=8,sculpt="WeldSpider")
    welder.body.set_relative_location(V(0,0,115+(6420-5650)*50/1570-218),False,False)
    lizard=c.threat("Lizard",CLOUD,"SpringLizard",(9360,407,247),yaw=-8,sculpt="SteamLizard")
    lizard.body.set_relative_location(V(0,0,165+(9360-9100)*40/1600-247),False,False)
    for side,prefix in [(IRON,"Gravity"),(CLOUD,"Cloud")]:
        c.part(side,prefix+"B07Wells",None,(12720,-1180,-60))
        c.part(side,prefix+"B07Reader",None,(12485,-262,240))
        c.box(side,"Shell",(12513,-262,302),(85,95,124),solid=True)
    for i in range(4):
        c.node("Wind",IRON,"B07Exhaust"+str(i),(12430+i*155,-625,-36),(10,10,10),field_scale=(1.08,1.08,1.08))
    # The outboard well heads sit below an unobstructed sightline from the reader's side of the desk.
    for i in range(3):
        x=12500+i*222
        thermal_well(IRON,i,(x,-1210,-45),"B07ThermalRotor")
        thermal_well(CLOUD,i,(x,-1210,-55),"B07SpringJet")
        c.node("Wind",IRON,"B07Outlet"+str(i),(x,-1210,-33),(10,10,10),field_scale=(1.4,1.4,1.4))
    c.stop("StreetCorner",(0,0,92));c.stop("BridgeHead",(2440,0,100*route_at(24.4)[1]+92))
    c.stop("RootFar",(4640,70,100*route_at(46.4)[1]+90));c.stop("Lookout",(12060,40,328))
    c.node("Awakening",SHARED,"WakeStone",(1060,0,115),(370,500,190))
    c.node("Evidence",IRON,"BridgeIron",(12483,-251,378),(350,280,200),dest=(270,-955,-413),label="核对北桥下层 B-07",words="封死令说 B-07 塌了。可下面三口井的扇叶都在转，表上还记着今天的取热量。")
    c.node("Evidence",CLOUD,"BridgeCloud",(12483,-251,378),(350,280,200),dest=(237,-939,-432),label="俯听桥下热渠",words="热风从同一口井涌上来。水声的尽头，传来了第二声钟响。")
    
    c.node("Threshold",SHARED,"IntoOldStreet",(15500,0,330),(230,490,180),chapter=1)
