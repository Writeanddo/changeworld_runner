"""The two playable Old North Bridge layouts, assembled from their editable source libraries."""
import json
import math
import os
from pathlib import Path
import sys
import bpy
from mathutils import Matrix,Quaternion,Vector

root=Path(__file__).resolve().parents[2];art=root/"ExternalArt";folder=art/"NorthBridge"
sys.path.insert(0,str(Path(__file__).resolve().parent))
from bridgehead_layout import pathwork_display

bpy.ops.wm.read_factory_settings(use_empty=True)
scenes={"IRON":bpy.context.scene,"CLOUD":bpy.data.scenes.new("栖云城")}
scenes["IRON"].name="覆铁城"
rows=json.loads((root/"Saved/SourceArt/NorthBridgeLayout.json").read_text(encoding="utf8"))
objects={};offsets={}
for district in ("GravityCity","ReturningSpring","NorthBridgeMachinery","BridgePathwork"):
    if district=="BridgePathwork":origins=pathwork_display
    else:
        cm=json.loads((folder/(district+"_placement.json")).read_text(encoding="utf8"))
        origins={k:(p[0]*.01,-p[1]*.01,p[2]*.01) for k,p in cm.items()}
    with bpy.data.libraries.load(str(folder/(district+".blend")),link=True) as (src,dst):
        dst.collections=[k for k in src.collections if k in origins]
    for coll in dst.collections:objects[coll.name]=coll;offsets[coll.name]=Vector(origins[coll.name])
for name in sorted({r["mesh"] for r in rows}-objects.keys()):
    path=art/name/(name+".blend")
    if not path.is_file():raise ValueError("Missing model source for "+name)
    coll=bpy.data.collections.new(name+" · 原件")
    with bpy.data.libraries.load(str(path),link=True) as (src,dst):
        dst.objects=[k for k in src.objects if k in (name,name+"Rig")]
    for obj in dst.objects:coll.objects.link(obj)
    objects[name]=coll;offsets[name]=Vector((0,0,0))
mirror=Matrix.Diagonal((1.,-1.,1.,1.));counts={key:0 for key in scenes}
for row in rows:
    key=row["mesh"];realm=row["side"];scene=scenes[realm];coll=objects[key]
    obj=bpy.data.objects.new(key,None);scene.collection.objects.link(obj)
    obj.instance_type="COLLECTION";obj.instance_collection=coll;obj.empty_display_size=.17
    x,y,z,w=row["rotation_xyzw"];a,b,c=row["position_cm"];scale=Matrix.Diagonal((*row["scale"],1))
    translate=Matrix.Translation((a/100,-b/100,c/100));rot=Quaternion((w,x,y,z)).to_matrix().to_4x4()
    obj.matrix_world=translate@mirror@rot@mirror@scale@Matrix.Translation(-offsets[key]);counts[realm]+=1
for realm,scene in scenes.items():
    night=realm=="IRON";scene.unit_settings.system="METRIC"
    scene.world=bpy.data.worlds.new(scene.name+" · 环境光");scene.world.use_nodes=True
    bg=next(n for n in scene.world.node_tree.nodes if n.type=="BACKGROUND")
    bg.inputs[0].default_value=(.105,.15,.28,1) if night else (.49,.56,.69,1)
    bg.inputs[1].default_value=.65 if night else .78
    data=bpy.data.cameras.new(scene.name+" · 桥头");cam=bpy.data.objects.new(data.name,data);scene.collection.objects.link(cam)
    yaw,pitch=map(math.radians,(3,2));f=Vector((math.cos(yaw)*math.cos(pitch),-math.sin(yaw)*math.cos(pitch),math.sin(pitch)))
    cam.location=(24.27,0,.92);cam.rotation_euler=f.to_track_quat("-Z","Y").to_euler()
    data.angle=math.radians(86);data.clip_end=900;scene.camera=cam
    sun=bpy.data.lights.new(scene.name+" · 主光","SUN");o=bpy.data.objects.new(sun.name,sun);scene.collection.objects.link(o)
    az,elev=map(math.radians,(143,-32) if night else (42,-39))
    ray=Vector((math.cos(az)*math.cos(elev),-math.sin(az)*math.cos(elev),math.sin(elev)))
    o.rotation_euler=ray.to_track_quat("-Z","Y").to_euler();sun.energy=2.35 if night else 3.12
    sun.color=(.70,.82,1.) if night else (1.,.8,.62);sun.angle=math.radians(1.2)
    scene.render.resolution_x=1920;scene.render.resolution_y=1080;scene.render.resolution_percentage=100
    scene.view_settings.view_transform="AgX"
for scr in bpy.data.screens:
    for area in scr.areas:
        if area.type=="VIEW_3D":
            area.spaces.active.region_3d.view_perspective="CAMERA";area.spaces.active.clip_end=900
            area.spaces.active.overlay.show_overlays=False
            area.spaces.active.shading.color_type="MATERIAL"
for lib in bpy.data.libraries:
    path=Path(bpy.path.abspath(lib.filepath,library=lib.parent)) if lib.parent else Path(bpy.path.abspath(lib.filepath))
    if not lib.parent:lib.filepath="//"+os.path.relpath(path,folder).replace("\\","/")
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(folder/"OldNorthBridge.blend"),compress=True,relative_remap=False)
print("ASSEMBLED_GAME_PLACEMENTS",counts,flush=True)
