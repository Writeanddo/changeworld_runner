import os,sys
from pathlib import Path
import unreal as u
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0,str(root/"Build"/"Art"))
from citykit import *
names=["NorthBridge","OldStreet","Waterworks","Belltower"]
mods=["bridge","oldstreet","waterworks","tower"]
chosen=os.environ.get("REALM_MAPS","all").split(",")
for name,mod in zip(names,mods):
    if "all" not in chosen and name not in chosen:continue
    startmap(name);c=City()
    if (root/"Build"/"Art"/(mod+".py")).exists():__import__(mod).build(c)
    c.end()
if "all" in chosen or "City" in chosen:
    startmap("City");c=City()
    player=spawn(u.PlayerStart,(0,0,95));player.set_actor_label("RS_StreetSpawn")
    sun=spawn(u.DirectionalLight,(0,0,4400),(125,-50,0));sun.set_actor_label("RS_Sun")
    sun.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sun.light_component.set_editor_property("contact_shadow_length", .05)
    sun.light_component.set_editor_property("shadow_bias", .34)
    fog=spawn(u.ExponentialHeightFog,(0,0,-910));fog.set_actor_label("RS_ValleyHaze")
    sky=spawn(u.SkyLight,(0,0,800));sky.set_actor_label("RS_Ambient")
    sky.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sky.light_component.set_editor_property("source_type",u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    cube_path="/Game/City/Surfaces/NorthOvercast"
    if not lib.does_asset_exist(cube_path):
        task=u.AssetImportTask()
        task.filename=str(root/"Build"/"Art"/"Sources"/"NorthOvercast.hdr")
        task.destination_path="/Game/City/Surfaces"
        task.automated=True
        task.save=True
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    cube=asset(cube_path)
    if not isinstance(cube,u.TextureCube):raise TypeError("SkyLight needs a long-lat HDR TextureCube")
    sky.light_component.set_cubemap(cube)
    sky.light_component.set_intensity(1.75)
    post=spawn(u.PostProcessVolume)
    post.set_actor_label("RS_CityExposure")
    post.set_editor_property("unbound",True)
    baseline=post.get_editor_property("settings")
    baseline.set_editor_property("override_auto_exposure_method",True)
    baseline.set_editor_property("auto_exposure_method",u.AutoExposureMethod.AEM_MANUAL)
    baseline.set_editor_property("override_auto_exposure_apply_physical_camera_exposure",True)
    baseline.set_editor_property("auto_exposure_apply_physical_camera_exposure",False)
    post.set_editor_property("settings",baseline)
    for j,(realm,p,radius,cd,tint) in enumerate([
            (IRON,(310,-431,262),680,52,(.77,.90,1.0)),(IRON,(815,437,258),710,87,(1.0,.68,.40)),
            (IRON,(3214,-232,329),835,68,(.62,.84,1.0)),(IRON,(3220,231,330),725,54,(1.0,.70,.43)),
            (IRON,(4720,-1850,695),1160,160,(1.0,.60,.34)),(IRON,(8160,2130,650),1230,135,(.69,.84,1.0)),
            (CLOUD,(3230,-233,307),490,31,(1.0,.76,.43)),(CLOUD,(3230,233,307),490,31,(1.0,.76,.43))]):
        lamp=spawn(u.PointLight,p)
        lamp.set_actor_label("RS_Practical_"+str(j))
        lamp.set_editor_property("tags",["IronPractical" if realm==IRON else "CloudPractical"])
        light=lamp.point_light_component
        light.set_mobility(u.ComponentMobility.MOVABLE)
        light.set_editor_property("intensity_units",u.LightUnits.CANDELAS)
        light.set_intensity(cd)
        light.set_light_color(u.LinearColor(*tint))
        light.set_attenuation_radius(radius)
        light.set_editor_property("source_radius",17)
        light.set_cast_shadows(j in (1,2,6))
    for side,name in [(IRON,"SkyIron"),(CLOUD,"SkyCloud")]:
        m=material(name);m.set_editor_property("two_sided",True);u.MaterialEditingLibrary.recompile_material(m);lib.save_loaded_asset(m)
        c.part(side,"Sphere",name,(38000,0,0),(3900,3900,3900))
    # The keep and bell share one foundation and silhouette across both histories.
    c.appears_after="Grapple"  # The street chapter supplies the distant paired crown.
    for side in [IRON,CLOUD]:
        c.part(side,"Pavilion" if side==CLOUD else "WorksTower",None,(80300,1050,0),(8,8,8))
        for j in [-1,1]:
            c.rod(side,"Bronze" if side==CLOUD else "Plate",(80300,1050+j*960,5300),(80300,1050+j*660,7800),92)
            c.rod(side,"Jade" if side==CLOUD else "Ice",(80300,1050+j*660,7800),(80300,1050+j*230,8580),52)
        c.part(side,"Bell",None,(80300,1050,6780),(3.1,3.1,3.1))
    c.appears_after=""
    beacon=spawn(u.RealmNode,(80300,1050,8700));beacon.set_actor_label("RS_CrownBeacon")
    beacon.set_editor_property("kind",u.RealmKind.BEACON);beacon.set_editor_property("destination",V(0,0,19500))
    c.end()
    world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    for n in names:
        if not u.GameplayStatics.get_streaming_level(world,n):
            added=u.EditorLevelUtils.add_level_to_world(world,"/Game/Maps/"+n,u.LevelStreamingDynamic)
            if not added:raise RuntimeError("Cannot add streaming level "+n)
    u.EditorLoadingAndSavingUtils.save_map(world,"/Game/Maps/City")
u.log("REALM_MAPS_READY")
