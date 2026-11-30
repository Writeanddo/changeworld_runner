"""Render three neutral-light views before exporting the actual editable Blender asset."""
import sys
from pathlib import Path
import bpy
from mathutils import Vector

art = Path(__file__).resolve().parent
sys.path.insert(0, str(art))
import meshkit as m
from bridge_sculpt import makers as characters

root=art.parents[1]
review=root/"验证"/"M1-老北桥重制"/"灰模审阅"
review.mkdir(parents=True, exist_ok=True)
args=sys.argv[sys.argv.index("--")+1:]
for ob in list(bpy.context.scene.objects):
    bpy.data.objects.remove(ob,do_unlink=True)

def review_asset(name):
    scene=bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.samples=10
    scene.cycles.use_denoising=True
    scene.render.resolution_x=1400
    scene.render.resolution_y=1000
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.render.film_transparent=False
    scene.render.threads_mode='FIXED'
    scene.render.threads=16
    scene.world.color=(.085,.085,.085)
    clay=bpy.data.materials.new("Neutral ceramic")
    clay.use_nodes=True
    bs=clay.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value=(.40,.40,.40,1)
    bs.inputs["Roughness"].default_value=.52
    bpy.context.view_layer.material_override=clay
    bpy.context.view_layer.update()
    deps=bpy.context.evaluated_depsgraph_get()
    pts=[]
    for ob in m.col.objects:
        if not ob.get('tool'):
            ev=ob.evaluated_get(deps)
            pts.extend(ev.matrix_world @ Vector(p) for p in ev.bound_box)
    low=Vector([min(p[i] for p in pts) for i in range(3)])
    high=Vector([max(p[i] for p in pts) for i in range(3)])
    focus=(low+high)/2
    size=max(high-low)
    rig=bpy.data.collections.new("Inspection rig")
    scene.collection.children.link(rig)
    def add(data):
        ob=bpy.data.objects.new(data.name,data)
        rig.objects.link(ob)
        return ob
    def aim(ob):
        ob.rotation_euler=(focus-ob.location).to_track_quat('-Z','Y').to_euler()
    for label,offset,power,diameter in [('Key',(.50,-1.1,1.45),17,.82),('Fill',(-.7,.9,.65),4,1.45),('Rim',(-.95,-.27,1.00),13,.72)]:
        light=bpy.data.lights.new(label,'AREA')
        light.energy=power*size*size
        light.shape='DISK'
        light.size=size*diameter
        ob=add(light)
        ob.location=focus+Vector(offset)*size
        aim(ob)
    cam=add(bpy.data.cameras.new('Inspection camera'))
    cam.data.type='ORTHO'
    cam.data.clip_end=size*15
    cam.data.clip_start=size*.001
    scene.camera=cam
    views=[('three-quarter',(1.00,-1.50,.90)),('side',(.02,-1.9,.25)),('top',(.40,-.52,2.1))]
    if name=="SurveyCuff":
        views[0]=("three-quarter",(.92,1.43,1.25))
        views[1]=("side",(.23,1.45,.42))
    for label,offset in views:
        cam.location=focus+Vector(offset).normalized()*size*2.3
        aim(cam)
        inv=cam.rotation_euler.to_matrix().transposed()
        projected=[inv @ (p-focus) for p in pts]
        span=lambda i:max(v[i] for v in projected)-min(v[i] for v in projected)
        cam.data.ortho_scale=max(span(0),span(1)*1.4)*1.13
        scene.render.filepath=str(review/(name+"_"+label+".png"))
        bpy.ops.render.render(write_still=True)
    bpy.context.view_layer.material_override=None
    scene.camera=None
    for ob in list(rig.objects):
        bpy.data.objects.remove(ob,do_unlink=True)
    bpy.data.collections.remove(rig)
    bpy.data.materials.remove(clay)

for name in args:
    maker=characters.get(name)
    if maker is None:
        from bridge_modules import makers as architecture
        maker=architecture[name]
    m.begin(name)
    maker()
    if name in ('SurveyCuff','WeldSpider','Lizard','NorthGate','PumpBayUnit','RivetSpan','StoneCourse','RiverArch'):
        gem=[]
        if name=="SurveyCuff":
            from workshop_organics import crystal
            before=set(m.col.objects)
            crystal()
            gem=list(set(m.col.objects)-before)
            for ob in gem:
                ob.location+=Vector((.8,0,3.65))
        review_asset(name)
        for ob in gem:
            bpy.data.objects.remove(ob,do_unlink=True)
    m.finish()
