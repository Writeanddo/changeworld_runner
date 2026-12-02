"""Render the authored close-range bridge assemblies individually in raking studio light."""
import math
from pathlib import Path
import bpy
from mathutils import Vector

project=Path(__file__).resolve().parents[2]
scene=bpy.context.scene
where=project/"Saved/PathworkRenders"
where.mkdir(parents=True,exist_ok=True)
scene.render.engine="CYCLES"
scene.cycles.samples=48
scene.cycles.use_denoising=True
pref=bpy.context.preferences.addons["cycles"].preferences
pref.compute_device_type="OPTIX"
pref.get_devices_for_type("OPTIX")
for d in pref.devices:d.use=d.type=="OPTIX"
scene.cycles.device="GPU"
scene.render.resolution_x=1024;scene.render.resolution_y=700;scene.render.resolution_percentage=100
scene.view_settings.view_transform="AgX"
scene.world=bpy.data.worlds.new("Soft cool studio")
scene.world.use_nodes=True
world_tree=scene.world.node_tree
world_tree.nodes.clear()
bg=world_tree.nodes.new("ShaderNodeBackground")
world_tree.links.new(bg.outputs[0],world_tree.nodes.new("ShaderNodeOutputWorld").inputs[0])
bg.inputs["Color"].default_value=(.30,.27,.32,1);bg.inputs["Strength"].default_value=.26
collections={c.name:c for c in bpy.data.collections}
for c in collections.values():c.hide_render=True
bpy.ops.mesh.primitive_plane_add(size=200)
floor=bpy.context.object
mat=bpy.data.materials.new("Studio floor");mat.use_nodes=True
p=mat.node_tree.nodes.get("Principled BSDF")
p.inputs["Base Color"].default_value=(.184,.17,.192,1);p.inputs["Roughness"].default_value=.87
floor.data.materials.append(mat)
camera=bpy.data.objects.new("Orthographic product camera",bpy.data.cameras.new("Product camera"))
scene.collection.objects.link(camera);scene.camera=camera;camera.data.type="ORTHO"
lights=[]
for name,offset,w,power,color in [
    ("Cool softbox",(-3.9,-4.7,6.9),4.4,800,(.87,.94,1.)),
    ("Warm strip",(3.8,2.5,4.5),3.0,1250,(1.,.68,.46)),
    ("Violet bounce",(-2.6,3.9,2.5),2.7,440,(.63,.33,1.)),
    ("Long white grazing strip",(3.0,-3.0,1.4),2.7,165,(.79,.92,1.))]:
    ld=bpy.data.lights.new(name,"AREA");ld.shape="RECTANGLE";ld.size=w;ld.size_y=w*.53;ld.energy=power;ld.color=color
    lamp=bpy.data.objects.new(name,ld);scene.collection.objects.link(lamp);lights.append((lamp,Vector(offset)))
for name,direction in [
    ("GravityBalustrade",(-2.4,-4.9,2.2)),("GravityTread",(-3.9,-4.8,4.4)),
    ("GravityLanding",(5.3,-3.4,1.8)),("CloudBalustrade",(-2.4,-5.0,2.12)),
    ("CloudFlagging",(-3.9,-4.8,4.6)),("CloudArchSpring",(-2.5,-6.0,2.45))]:
    c=collections[name];c.hide_render=False
    vs=[o.matrix_world@Vector(v) for o in c.objects for v in o.bound_box]
    lo=Vector([min(v[i] for v in vs) for i in range(3)]);hi=Vector([max(v[i] for v in vs) for i in range(3)])
    centre=(hi+lo)*.5;facing=Vector(direction).normalized()
    camera.location=centre+facing*12
    camera.rotation_euler=(-facing).to_track_quat("-Z","Y").to_euler()
    q=camera.rotation_euler.to_quaternion().inverted()
    pts=[q@(v-centre) for v in vs]
    width=max(v.x for v in pts)-min(v.x for v in pts)
    height=max(v.y for v in pts)-min(v.y for v in pts)
    camera.data.ortho_scale=max(width,height*1024/700)*1.09
    offset=q.inverted()@Vector(((max(v.x for v in pts)+min(v.x for v in pts))*.5,
                                 (max(v.y for v in pts)+min(v.y for v in pts))*.5,0))
    camera.location+=offset
    floor.location=(centre.x,centre.y,lo.z-.012)
    for lamp,o in lights:
        lamp.location=centre+o
        lamp.rotation_euler=(centre-lamp.location).to_track_quat("-Z","Y").to_euler()
    scene.render.filepath=str(where/(name+".png"))
    bpy.ops.render.render(write_still=True)
    c.hide_render=True
