"""Measure the underside of each approved landmark against its own Blender abutments."""
from pathlib import Path
import json
import bpy
import math
from mathutils import Vector

scene=bpy.context.scene
gate=scene.objects.get("CloudBellGate")
object_=gate or scene.objects["FoldedMarketArcade"]
key="Shaped limestone bearing" if gate else "Flared market floor"
supports=[o for o in scene.objects if o.name.startswith(key)]
if not supports:raise ValueError("Missing masonry or cantilever seats")
inverse=[(o,o.matrix_world.inverted()) for o in supports]
foot=[v.co.copy() for v in object_.data.vertices if -.04<v.co.z<.085]
hits=[];misses=[]
for local in foot[::max(1,len(foot)//240)]:
    world=object_.matrix_world@local;start=world+Vector((0,0,.45));tops=[]
    for support,inv in inverse:
        hit,where,_,_=support.ray_cast(inv@start,inv.to_3x3()@Vector((0,0,-1)),distance=1.4)
        if hit:tops.append((support.matrix_world@where).z)
    if tops:hits.append(world.z-max(tops))
    else:misses.append(tuple(round(x,3) for x in world))
data={"landmark":object_.name,"tested":len(hits)+len(misses),"seated":len(hits),
      "min_separation_m":round(min(hits),3) if hits else None,"max_separation_m":round(max(hits),3) if hits else None,
      "outside_bearing_m":misses,"object_location_m":list(object_.location)}
print("REGIONAL_BEARING",json.dumps(data))
proof=Path(bpy.data.filepath).parents[2]/"验证/M1B-材质与构图升级/运行记录"
(proof/(object_.name+"-bearing.json")).write_text(json.dumps(data,indent=2)+"\n",encoding="utf8")

def camera_at_bridgehead():
    camera=bpy.data.cameras.new("Old North Bridge / 86 degrees")
    cam=bpy.data.objects.new("C2 · 桥头",camera);scene.collection.objects.link(cam)
    yaw,pitch=map(math.radians,(3,2))
    front=Vector((math.cos(yaw)*math.cos(pitch),-math.sin(yaw)*math.cos(pitch),math.sin(pitch)))
    cam.location=(24.27,0,.92);cam.rotation_euler=front.to_track_quat("-Z","Y").to_euler()
    camera.angle=math.radians(86);camera.clip_end=1000;scene.camera=cam

camera_at_bridgehead()
