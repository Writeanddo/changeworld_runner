"""RealmShift centimetre-scale Blender workshop. Each collection is kept with its editable stack."""
import bpy, bmesh, math, random, json
from pathlib import Path
from math import sin, cos, pi
from mathutils import Vector, Matrix
from collections import Counter

root = Path(__file__).resolve().parents[2]
out = root / "Saved" / "SourceArt" / "Foundry"
source = root / "Build" / "Art" / "Sources" / "Foundry"
out.mkdir(parents=True, exist_ok=True)
source.mkdir(parents=True, exist_ok=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = .01
col = None
palette = {"BluedSteel":(.045,.077,.10),"MillSteel":(.16,.21,.23),"DarkCopper":(.23,.12,.065),"AntiqueGold":(.55,.32,.105),"CharcoalHide":(.057,.061,.071),"Seam":(.32,.25,.16),"CutStone":(.32,.36,.35),"LimeStone":(.56,.55,.48),"Bough":(.22,.105,.045),"RootBark":(.14,.069,.035),"Vermilion":(.55,.073,.036),"Tile":(.04,.115,.12),"HazardCoil":(1,.114,.025),"GuideIce":(.09,.82,.97),"LampJade":(.62,.91,.49),"LeafLight":(.78,.22,.06),"LeafShade":(.34,.053,.037),"SiltMoss":(.19,.25,.12),"Signal":(.17,.87,.74),"LampGlass":(.38,.72,.79),"FoundryStone":(.12,.17,.19)}
def begin(name):
    global col
    col=bpy.data.collections.new(name)
    scene.collection.children.link(col)
def mat(name):
    m=bpy.data.materials.get(name)
    if m is None:
        m=bpy.data.materials.new(name);m.diffuse_color=(*palette.get(name,(.37,.36,.32)),1)
    return m
def obj(name,data,material):
    ob=bpy.data.objects.new(name,data);col.objects.link(ob);data.materials.append(mat(material));return ob
def mesh(name,bm,material,smooth=False):
    data=bpy.data.meshes.new(name);bm.normal_update();bm.to_mesh(data);bm.free()
    if smooth:
        for f in data.polygons:f.use_smooth=True
    return obj(name,data,material)
def bevel(o,r,segments=3):
    if r:
        m=o.modifiers.new("Machined edge radius",'BEVEL');m.width=r;m.segments=segments;m.limit_method='ANGLE';m.harden_normals=True
        n=o.modifiers.new("Face weighted corner normals",'WEIGHTED_NORMAL');n.keep_sharp=True
    return o
def subdiv(o,n=1):
    m=o.modifiers.new("Limit surface",'SUBSURF');m.levels=n;m.render_levels=n;return o
def array(o,count,delta):
    if count>1:
        m=o.modifiers.new("Repeated fittings",'ARRAY');m.count=count;m.use_relative_offset=False;m.use_constant_offset=True;m.constant_offset_displace=delta
    return o
def cut(o,cutter):
    m=o.modifiers.new("Machined recess",'BOOLEAN');m.operation='DIFFERENCE';m.solver='EXACT';m.object=cutter
    o.modifiers.move(len(o.modifiers)-1,0)
    cutter.display_type='WIRE';cutter.hide_render=True;cutter.hide_set(True);cutter['tool']=True
    return o
def box(p,d,material,r=None,angle=0,name="Cast stock"):
    bm=bmesh.new();vs=bmesh.ops.create_cube(bm,size=1)['verts']
    bmesh.ops.scale(bm,vec=d,verts=vs)
    o=mesh(name,bm,material);o.location=p;o.rotation_euler.z=angle
    return bevel(o,min(d)*.12 if r is None else r)
def axial(o,a,b):
    a,b=Vector(a),Vector(b);o.location=(a+b)/2;o.rotation_euler=(b-a).to_track_quat('Z','Y').to_euler();return o
def pin(a,b,r1,r2,material,n=20,rim=None):
    h=(Vector(b)-Vector(a)).length;bm=bmesh.new()
    bmesh.ops.create_cone(bm,cap_ends=True,cap_tris=False,segments=n,radius1=r1,radius2=r2,depth=h)
    o=mesh("Turned fitting",bm,material,True);bevel(o,min(r1,r2,h)*.075 if rim is None else rim,2);return axial(o,a,b)
def beam(a,b,w,h,material,r=None):
    a,b=Vector(a),Vector(b);o=box((a+b)/2,((b-a).length,w,h),material,r)
    o.rotation_euler=(b-a).to_track_quat('X','Z').to_euler();return o
def orb(p,r,material,level=1,name="Shaped casting"):
    bm=bmesh.new();vs=bmesh.ops.create_uvsphere(bm,u_segments=12,v_segments=8,radius=1)['verts'];bmesh.ops.scale(bm,vec=r,verts=vs)
    o=mesh(name,bm,material,True);o.location=p;return subdiv(o,level) if level else o
def cage(name,rings,material,level=1):
    bm=bmesh.new();rows=[[bm.verts.new(v) for v in row] for row in rings];n=len(rows[0])
    for a,b in zip(rows,rows[1:]):
        for i in range(n):bm.faces.new((a[i],a[(i+1)%n],b[(i+1)%n],b[i]))
    bm.faces.new(rows[0][::-1]);bm.faces.new(rows[-1])
    bmesh.ops.recalc_face_normals(bm,faces=bm.faces[:]);o=mesh(name,bm,material,True)
    return subdiv(o,level) if level else o
def body(name,sections,material,n=12,level=2):
    return cage(name,[[(x,y+w*cos(i*2*pi/n),z+h*sin(i*2*pi/n)) for i in range(n)] for x,y,z,w,h in sections],material,level)
def lathe(name,p,profile,material,n=32,level=1):
    return cage(name,[[(p[0]+r*cos(i*2*pi/n),p[1]+r*sin(i*2*pi/n),p[2]+z) for i in range(n)] for z,r in profile],material,level)
def path(points,width,material,radii=None,cycle=False,name="Forged spline",resolution=5):
    cu=bpy.data.curves.new(name,'CURVE');cu.dimensions='3D';cu.resolution_u=resolution;cu.bevel_depth=width;cu.bevel_resolution=2;cu.use_fill_caps=True
    sp=cu.splines.new('BEZIER');sp.bezier_points.add(len(points)-1);sp.use_cyclic_u=cycle;sp.radius_interpolation='BSPLINE'
    for i,(v,p) in enumerate(zip(sp.bezier_points,points)):
        v.co=p;v.handle_left_type=v.handle_right_type='AUTO';v.radius=1 if radii is None else radii[i]
    return obj(name,cu,material)
def ring(p,rx,ry,width,material,axis='Z',n=12):
    x,y,z=p;pts=[]
    for i in range(n):
        a=i*2*pi/n;u,v=rx*cos(a),ry*sin(a);pts.append((x+u,y+v,z) if axis=='Z' else (x,y+u,z+v) if axis=='X' else (x+u,y,z+v))
    return path(pts,width,material,cycle=True,name="Rolled bead",resolution=3)
def skin(name,pts,radii,edges,material,levels=2):
    bm=bmesh.new();v=[bm.verts.new(p) for p in pts]
    for a,b in edges:bm.edges.new((v[a],v[b]))
    o=mesh(name,bm,material);o.modifiers.new("Anatomical cross-sections",'SKIN')
    layer=o.data.skin_vertices[0].data
    for i,r in enumerate(radii):layer[i].radius=r
    layer[0].use_root=True;return subdiv(o,levels)
def surface(o,scale,strength):
    tex=bpy.data.textures.get("Stone grain "+str(scale)) or bpy.data.textures.new("Stone grain "+str(scale),'CLOUDS')
    tex.noise_scale=scale;tex.noise_depth=2
    m=o.modifiers.new("Weathered surface",'DISPLACE');m.texture=tex;m.strength=strength
    m=o.modifiers.new("Relax weathering",'CORRECTIVE_SMOOTH');m.use_only_smooth=True;m.factor=.16;m.iterations=2
    return o
def plate(p,s,material,turn=0):
    x,y,z=p;l,w,h=s
    outline=[(-.50,-.25),(-.31,-.50),(.24,-.48),(.50,-.27),(.43,.30),(.13,.50),(-.36,.42)]
    rows=[]
    for zz,k in [(0,.85),(.20,1),(.64,.94),(1,.65)]:
        rows.append([(x+(a*l*cos(turn)-b*w*sin(turn))*k,y+(a*l*sin(turn)+b*w*cos(turn))*k,z+h*zz) for a,b in outline])
    return bevel(cage("Compound armour lamina",rows,material,0),min(s)*.12,3)
def leaf_batch(leaves,material):
    bm=bmesh.new()
    contour=[(0,-.59),(-.13,-.21),(-.40,-.29),(-.32,-.06),(-.58,.10),(-.28,.12),(-.38,.43),(-.14,.27),(0,.75),(.13,.29),(.37,.44),(.29,.12),(.55,.12),(.31,-.05),(.40,-.28),(.12,-.2)]
    for p,size,a,tilt in leaves:
        p=Vector(p);u=Vector((cos(a),sin(a),0));v=Vector((-sin(a)*cos(tilt),cos(a)*cos(tilt),sin(tilt)))
        outline=[bm.verts.new(p+(u*x+v*y)*size+Vector((0,0,-size*.10*abs(x)))) for x,y in contour]
        mid=bm.verts.new(p+Vector((0,0,size*.07)))
        for k in range(len(outline)):bm.faces.new((outline[k],outline[(k+1)%len(outline)],mid))
    return mesh("Palmate maple blades",bm,material)
def finish():
    name=col.name
    bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get()
    totals=Counter();merged=bmesh.new();materials=[];layer=merged.loops.layers.uv.new("UV0")
    for o in list(col.objects):
        if o.get('tool'):continue
        totals.update(m.type for m in o.modifiers)
        if o.type=='CURVE':totals['CURVE_BEVEL_TAPER']+=1
        ev=o.evaluated_get(dg);data=ev.to_mesh();matrix=o.matrix_world
        indices=[]
        for m in data.materials:
            if m not in materials:materials.append(m)
            indices.append(materials.index(m))
        vs=[merged.verts.new(matrix @ v.co) for v in data.vertices]
        for f in data.polygons:
            try:face=merged.faces.new([vs[i] for i in f.vertices])
            except ValueError:continue
            face.material_index=indices[f.material_index] if indices else 0;face.smooth=f.use_smooth
            face.normal_update();n=face.normal;axis=max(range(3),key=lambda i:abs(n[i]))
            period=5 if name in ("SurveyCuff","ResonanceCrystal") else 100
            for loop in face.loops:
                p=loop.vert.co;loop[layer].uv=(p[(axis+1)%3]/period,p[(axis+2)%3]/period*(1 if n[axis]>=0 else -1))
        ev.to_mesh_clear()
    data=bpy.data.meshes.new(name+"_baked");merged.normal_update();merged.to_mesh(data);merged.free()
    for m in materials:data.materials.append(m)
    data.set_sharp_from_angle(angle=math.radians(48));data.update()
    baked=bpy.data.objects.new(name+"_export",data);scene.collection.objects.link(baked)
    bpy.ops.object.select_all(action='DESELECT');baked.select_set(True);bpy.context.view_layer.objects.active=baked
    bpy.ops.export_scene.fbx(filepath=str(out/(name+".fbx")),use_selection=True,apply_unit_scale=True,axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',add_leaf_bones=False)
    data.calc_loop_triangles();stats=dict(asset=name,triangles=len(data.loop_triangles),parts=len(col.objects),materials=[m.name for m in materials],modifiers=dict(totals),uv=len(data.uv_layers))
    (out/(name+".json")).write_text(json.dumps(stats,indent=2),encoding="utf-8")
    bpy.data.objects.remove(baked,do_unlink=True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(source/(name+".blend")),copy=True,compress=True)
    for piece in list(col.objects):bpy.data.objects.remove(piece,do_unlink=True)
    bpy.data.collections.remove(col);bpy.data.orphans_purge(do_recursive=True)
    print(name,stats["triangles"],flush=True)

