from citykit import *
from bridge_architecture import vista
from bridge_course import build_course, WELLS, LOOKOUT
from bridgehead_layout import fog_banks

def thermal_well(side,i,point,mesh):
    well=spawn(u.RealmNode,point)
    well.set_actor_label("RS_B07"+("Rotor" if side==IRON else "Spring")+str(i))
    well.set_editor_property("kind",u.RealmKind.THERMAL_WELL)
    well.set_editor_property("side",getattr(u.RealmSide,side))
    well.set_editor_property("well_order",i)
    well.body.set_static_mesh(shape(mesh))


def build(c):
    vista(c)
    c.vista_batches.update(c.items)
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
        ("RunnerSpringReflection",(3410,-350,-64),1480,18,(.80,.89,1.)),
        ("BellEavesSpringBounce",(10150,1910,3010),2720,490,(1.,.81,.65)),
        ("BellPierSkyBounce",(11750,3910,3080),1950,230,(.65,.81,1.))]:
        lamp=spawn(u.PointLight,p)
        spring=name in ("BellEavesSpringBounce","BellPierSkyBounce","RunnerSpringReflection")
        lamp.set_actor_label("RS_"+name);lamp.set_editor_property("tags",["CloudPractical" if spring else "IronPractical"])
        light=lamp.point_light_component;light.set_mobility(u.ComponentMobility.MOVABLE)
        light.set_editor_property("intensity_units",u.LightUnits.CANDELAS)
        light.set_intensity(power);light.set_light_color(u.LinearColor(*tint));light.set_attenuation_radius(radius)
        light.set_editor_property("source_radius",170 if spring else 35);light.set_cast_shadows(False)
    build_course(c)
    # The closure order is projected over the gate with a strip of sky beneath the glyphs.
    c.box(IRON,"Shell",(1250,0,210),(80,1170,420),solid=True)
    c.part(IRON,"GravityLamellarClosure",None,(1250,0,0))
    c.part(IRON,"GravityAerialNotice",None,(1250,0,570))
    c.part(IRON,"GravityClosureTitle",None,(1250,0,570))
    for side in [-1,1]:
        c.box(IRON,"Shell",(960,530*side,260),(1050,105,520),solid=True)
        for x in range(-790,1220,220):
            c.part(IRON,"GravityBalustrade",None,(x,side*450,0),(1,1,1),(0 if side<0 else 180,0,0))
    reader = (14640, -120, LOOKOUT[2])
    for side,prefix in [(IRON,"Gravity"),(CLOUD,"Cloud")]:
        x,y,z=WELLS[0]
        c.part(side,prefix+"B07Wells",None,(x+220,y+30,z-15))
        c.part(side,prefix+"B07Reader",None,reader)
        c.box(side,"Shell",(reader[0]+28,reader[1],reader[2]+62),(85,95,124),solid=True)
    for i,(x,y,z) in enumerate(WELLS):
        thermal_well(IRON,i,(x,y,z),"B07ThermalRotor")
        thermal_well(CLOUD,i,(x,y,z-10),"B07SpringJet")
        c.node("Wind",IRON,"B07Outlet"+str(i),(x,y,z+12),(10,10,10),field_scale=(1.4,1.4,1.4))
    c.node("Awakening",SHARED,"WakeStone",(1155,0,95),(92,485,160))
    focus=(reader[0]-13,reader[1],reader[2]+143)
    direction=tuple(a-b for a,b in zip(WELLS[1],focus))
    c.node("Evidence",IRON,"BridgeIron",focus,(345,280,200),dest=direction,label="核对北桥下层 B-07",words="封死令说 B-07 塌了。可下面三口井的扇叶都在转，表上还记着今天的取热量。")
    c.node("Evidence",CLOUD,"BridgeCloud",focus,(345,280,200),dest=direction,label="俯听桥下热渠",words="热风从同一口井涌上来。水声的尽头，传来了第二声钟响。")
    c.node("Threshold",SHARED,"IntoOldStreet",(15750,90,1210),(250,560,170),chapter=1)
