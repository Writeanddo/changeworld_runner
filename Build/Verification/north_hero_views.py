"""Render the actual game meshes and their authored gameplay poses on a neutral studio cyclorama."""
from pathlib import Path
import json
import sys
import bpy
import numpy as np
from mathutils import Vector,Matrix

p=Path(__file__).resolve().parents[2]
subject=sys.argv[sys.argv.index("--")+1]
bpy.ops.wm.open_mainfile(filepath=str(p/"ExternalArt"/subject/(subject+".blend")))
scene=bpy.context.scene;obj=bpy.data.objects[subject]
folder=p/"Saved/SculptSource"/subject
ref=json.loads((folder.parent/(subject+"_camera.json")).read_text())
architecture=subject in ("FoldedMarketArcade","CloudBellGate")
if architecture:
    away0=(-1.,.0,.10);right0=(0.,-1.,0.)
else:
    v=np.load(folder/"SurfaceMesh.npz")["vertices"];w=np.load(folder/"AuthorMesh.npz")["vertices"][:len(v)]
    affine=np.linalg.lstsq(np.column_stack([v,np.ones(len(v))]),w,rcond=None)[0][:3]
    right0,up0,away0=np.array(ref["axes"])@affine
out=p/"验证/M1B-材质与构图升级/模型实拍";out.mkdir(parents=True,exist_ok=True)
if subject=="BareLeftHand":
    with bpy.data.libraries.load(str(p/"ExternalArt/ResonanceCuff/ResonanceCuff.blend"),link=True) as (a,b):
        b.collections=[k for k in a.collections if k.startswith("01 ") and "CUFF" in k.upper()]
    scene.collection.children.link(b.collections[0]);scene.frame_set(1)
bpy.context.view_layer.update()
points=[obj.matrix_world@Vector(v) for v in obj.bound_box]
center=sum(points,Vector())/8;extent=max((max(v[k] for v in points)-min(v[k] for v in points)) for k in range(3))
away=Vector(away0).normalized()
right=Vector(right0);right=(right-away*right.dot(away)).normalized();up=away.cross(right).normalized()
cam_data=bpy.data.cameras.new("Studio camera");cam=bpy.data.objects.new("Studio camera",cam_data)
scene.collection.objects.link(cam);scene.camera=cam
cam.rotation_euler=Matrix((right,up,away)).transposed().to_euler()
pose={"WeldSpider":"SpringLoad","SteamLizard":"GillFan","BareLeftHand":"Reach"}.get(subject)
photos=[]
def record_pose():
    bpy.context.view_layer.update()
    deps=bpy.context.evaluated_depsgraph_get()
    for o in scene.objects:
        if o.type!="MESH" or o.hide_render:continue
        ev=o.evaluated_get(deps);data=ev.to_mesh()
        coords=np.empty(3*len(data.vertices),np.float32);data.vertices.foreach_get("co",coords)
        world=np.array(ev.matrix_world)
        photos.append(coords.reshape(-1,3)@world[:3,:3].T+world[:3,3]);ev.to_mesh_clear()
record_pose()
if pose:
    obj.data.shape_keys.key_blocks[pose].value=1.
    if subject=="BareLeftHand":scene.frame_set(24)
    record_pose()
    obj.data.shape_keys.key_blocks[pose].value=0.
    scene.frame_set(1)
coords=np.concatenate(photos)
screen=coords@np.array([right,up]).T
mn,mx=screen.min(0),screen.max(0)
center+=right*((mn[0]+mx[0])*.5-center.dot(right))+up*((mn[1]+mx[1])*.5-center.dot(up))
cam.location=center+away*extent*3.2;cam_data.type="ORTHO";cam_data.ortho_scale=max((mx[0]-mn[0])*1.16,(mx[1]-mn[1])*1.87)
cam_data.clip_start=.002;cam_data.clip_end=extent*35
scene.world=bpy.data.worlds.new("Warm grey studio");scene.world.use_nodes=True
bg=scene.world.node_tree.nodes.get("Background");bg.inputs["Color"].default_value=(.21,.235,.28,1);bg.inputs["Strength"].default_value=.45
def light(name,pos,size,energy,colour):
    data=bpy.data.lights.new(name,"AREA");data.shape='DISK';data.size=size*extent
    data.energy=energy*extent*extent;data.color=colour
    o=bpy.data.objects.new(name,data);scene.collection.objects.link(o);o.location=center+pos*extent
    o.rotation_euler=(center-o.location).to_track_quat('-Z','Y').to_euler()
light("Large warm key",away*.54-right*.9+up*1.4,.99,125,(1,.81,.69))
light("Cold gallery reflection",away*.71+right*1.19+up*.26,1.04,55,(.58,.74,1))
light("Edge strip",-away*.78+up*1.2+right*.62,.57,139,(.90,.82,1))
if subject!="BareLeftHand":
    bpy.ops.mesh.primitive_plane_add(size=extent*160,location=(center.x,center.y,-.009))
    floor=bpy.context.object;floor.name="Studio shadow receiver"
    m=bpy.data.materials.new("Neutral slate receiver");m.diffuse_color=(.125,.133,.155,1)
    m.use_nodes=True;pr=m.node_tree.nodes.get("Principled BSDF");pr.inputs["Base Color"].default_value=(.095,.103,.122,1)
    pr.inputs["Roughness"].default_value=.70;floor.data.materials.append(m)
scene.render.engine='CYCLES';scene.cycles.samples=36;scene.cycles.use_denoising=True
prefs=bpy.context.preferences.addons['cycles'].preferences;prefs.compute_device_type='OPTIX';prefs.get_devices()
for device in prefs.devices:device.use=device.type=='OPTIX'
scene.cycles.device='GPU'
scene.render.resolution_x=1440;scene.render.resolution_y=900;scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG';scene.view_settings.view_transform='AgX'
scene.view_settings.exposure=-.43
scene.render.filepath=str(out/(subject+"_Rest.png"));bpy.ops.render.render(write_still=True)
if architecture:
    away2=Vector((-.74,.58,.28)).normalized()
    cam.location=center+away2*extent*3.2;cam.rotation_euler=(-away2).to_track_quat("-Z","Y").to_euler()
    scene.render.filepath=str(out/(subject+"_Return.png"));bpy.ops.render.render(write_still=True)
    cam.location=center+away*extent*3.2;cam.rotation_euler=Matrix((right,up,away)).transposed().to_euler()
if pose:
    obj.data.shape_keys.key_blocks[pose].value=1.
    if subject=="BareLeftHand":scene.frame_set(24)
    if subject=="SteamLizard":
        m=obj.data.materials[1];pbr=m.node_tree.nodes.get("Principled BSDF")
        for wire in list(pbr.inputs["Emission Color"].links):m.node_tree.links.remove(wire)
        pbr.inputs["Emission Color"].default_value=(.48,1.,.31,1)
        pbr.inputs["Emission Strength"].default_value=1.23
    scene.render.filepath=str(out/(subject+"_"+pose+".png"));bpy.ops.render.render(write_still=True)
    obj.data.shape_keys.key_blocks[pose].value=0.
    scene.frame_set(1)
clay=bpy.data.materials.new("Neutral grey | tooling inspection");clay.use_nodes=True
pbr=clay.node_tree.nodes.get("Principled BSDF");pbr.inputs["Base Color"].default_value=(.23,.235,.25,1)
pbr.inputs["Roughness"].default_value=.59;scene.view_layers[0].material_override=clay
scene.render.filepath=str(out/(subject+"_Clay.png"));bpy.ops.render.render(write_still=True)
