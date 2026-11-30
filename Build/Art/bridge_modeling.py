"""Blender surface and solid construction for both histories of Old North Bridge. Units are metres."""
import math
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt
from northbridge_palette import finishes, linear_rgb
import market_backwall_material

project = Path(__file__).resolve().parents[2]
surfaces = project / "ExternalArt/Surfaces"
scan_tile = {"sandstone_cracks": 2., "rock_face_03": 2.7, "wood_planks_dirt": 2., "metal_plate": .5,
             "marble_rock_02": 2., "Metal032": 1.}
materials = {}
collection = None


def timber_grain(data):
    """An individual beam's longitudinal grain follows its longest principal axis."""
    import numpy as np
    neighbours=[[] for vertex in data.vertices]
    for edge in data.edges:
        a,b=edge.vertices;neighbours[a].append(b);neighbours[b].append(a)
    axes={}
    for vertex in data.vertices:
        start=vertex.index
        if start in axes:continue
        stack=[start];indices={start}
        while stack:
            index=stack.pop()
            for other in neighbours[index]:
                if other not in indices:indices.add(other);stack.append(other)
        points=np.array([tuple(data.vertices[i].co) for i in indices])
        if len(points)<3:continue
        centred=points-points.mean(axis=0)
        axis=Vector(np.linalg.eigh(centred.T@centred)[1][:,-1])
        if axis[max(range(3),key=lambda j:abs(axis[j]))]<0:axis.negate()
        axes.update((i,axis) for i in indices)
    return axes


def begin(name):
    global collection
    collection = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(collection)
    return collection


def material(name):
    if name in materials:
        return materials[name]
    code, scan, strength, rough, metal, relief, glow, transmit = finishes[name]
    rgba = (*linear_rgb(code), 1.)
    m = bpy.data.materials.new(name)
    materials[name] = m
    m.diffuse_color = rgba
    m.use_nodes = True
    tree = m.node_tree
    bsdf = tree.nodes.get("Principled BSDF")
    bsdf.location = (420, 60)
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Transmission Weight"].default_value = transmit
    bsdf.inputs["IOR"].default_value = 1.47
    bsdf.inputs["Emission Color"].default_value = rgba
    bsdf.inputs["Emission Strength"].default_value = glow
    if name == "DichroicGlass":
        bsdf.inputs["Thin Film Thickness"].default_value = 420
        bsdf.inputs["Thin Film IOR"].default_value = 1.52
    if name in ("SatinNickel","WarmTitanium","GravityAlloy"):
        bsdf.inputs["Anisotropic"].default_value = .48
    if name == "CinnabarSilk":
        bsdf.inputs["Sheen Weight"].default_value = .32
    if scan:
        def texture(label, ext, color_space, x, y):
            node = tree.nodes.new("ShaderNodeTexImage")
            node.location = (x, y)
            path = surfaces / scan / f"{scan}_{label}.{ext}"
            node.image = bpy.data.images.load(str(path), check_existing=True)
            node.image.colorspace_settings.name = color_space
            return node
        diffuse = texture("Diffuse", "jpg", "sRGB", -940, 310)
        orm = texture("arm", "png", "Non-Color", -940, -10)
        normal = texture("nor_gl", "png", "Non-Color", -940, -320)
        tone = tree.nodes.new("ShaderNodeRGBToBW")
        tone.location = (-680, 310)
        tree.links.new(diffuse.outputs["Color"], tone.inputs[0])
        split = tree.nodes.new("ShaderNodeSeparateColor")
        split.location = (-670, -30)
        tree.links.new(orm.outputs["Color"], split.inputs[0])
        ramp = tree.nodes.new("ShaderNodeValToRGB")
        ramp.location = (-470, 320)
        stone=scan in ("sandstone_cracks","marble_rock_02","rock_face_03")
        if stone:
            ramp.color_ramp.elements[0].position=.115
            ramp.color_ramp.elements[1].position=.63
        for i,(elem,value) in enumerate(zip(ramp.color_ramp.elements,(1. - .83 * strength,1. + .84 * strength))):
            warm=(1.05,.96,.88) if stone and i else (.94,.94,1.08) if stone else (1,1,1)
            elem.color = (*[min(1.0,c*value*v) for c,v in zip(rgba[:3],warm)],1.)
        tree.links.new(tone.outputs[0], ramp.inputs[0])
        occl = tree.nodes.new("ShaderNodeMixRGB")
        occl.blend_type = 'MULTIPLY'
        occl.inputs[0].default_value = .19
        occl.location = (-40, 240)
        tree.links.new(ramp.outputs[0], occl.inputs[1])
        tree.links.new(split.outputs["Red"], occl.inputs[2])
        tree.links.new(occl.outputs[0], bsdf.inputs["Base Color"])
        roughness = tree.nodes.new("ShaderNodeMapRange")
        roughness.inputs["To Min"].default_value = max(.08, rough - .16)
        roughness.inputs["To Max"].default_value = min(.98, rough + .11)
        roughness.location = (-100, -20)
        tree.links.new(split.outputs["Green"], roughness.inputs[0])
        tree.links.new(roughness.outputs[0], bsdf.inputs["Roughness"])
        nm = tree.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = relief
        nm.location = (-270, -350)
        tree.links.new(normal.outputs[0], nm.inputs["Color"])
        tree.links.new(nm.outputs[0], bsdf.inputs["Normal"])
    if name in market_backwall_material.finishes:
        market_backwall_material.apply_glazing_finish(m)
    return m


def mesh(name, verts, faces, finish, bevel=0, smooth=False):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    data.update()
    bm = bmesh.new()
    bm.from_mesh(data)
    if bevel and len(faces)>14:
        bmesh.ops.dissolve_limit(bm,angle_limit=.000025,verts=list(bm.verts),edges=list(bm.edges),
                                 use_dissolve_boundaries=False,delimit={'NORMAL'})
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(data)
    bm.free()
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    data.materials.append(material(finish))
    if smooth:
        for face in data.polygons:
            face.use_smooth = True
        data.set_sharp_from_angle(angle=.59)
    if bevel:
        mod = obj.modifiers.new("Machined or dressed edge", "BEVEL")
        mod.width = bevel
        mod.segments = 3 if bevel >= .007 else 2
        mod.limit_method = "ANGLE"
        mod.angle_limit = .47
        mod.harden_normals = True
        norm = obj.modifiers.new("Face-weighted corner normals", "WEIGHTED_NORMAL")
        norm.keep_sharp = True
    tile = scan_tile.get(finishes[finish][1], 1.)
    uv = data.uv_layers.new(name="Physical metres")
    grain=timber_grain(data) if finishes[finish][1]=="wood_planks_dirt" else {}
    for face in data.polygons:
        n = face.normal
        axis = max(range(3), key=lambda i: abs(n[i]))
        longitudinal=grain.get(face.vertices[0]);transverse=n.cross(longitudinal) if longitudinal is not None else None
        if transverse is not None and transverse.length>.22:
            transverse.normalize()
            for loop in face.loop_indices:
                p=data.vertices[data.loops[loop].vertex_index].co
                uv.data[loop].uv=((p.dot(transverse)+.317)/tile,(p.dot(longitudinal)+.183)/tile)
            continue
        for loop in face.loop_indices:
            p = data.vertices[data.loops[loop].vertex_index].co
            uv.data[loop].uv = ((p[(axis + 1) % 3] + .317) / tile,
                                (p[(axis + 2) % 3] + .183) / tile * (1 if n[axis] >= 0 else -1))
    return obj


def cubic(a, b, c, d, count=12):
    return [tuple((1-t)**3*x + 3*(1-t)**2*t*y + 3*(1-t)*t*t*z + t**3*w
                  for x,y,z,w in zip(a,b,c,d)) for t in (i/count for i in range(count + 1))]


def outline(start, segments):
    points = [start]
    for c1, c2, end in segments:
        points.extend(cubic(points[-1], c1, c2, end)[1:])
    if math.dist(points[0], points[-1]) < 1e-6:
        points.pop()
    return points


def inside(p, loop):
    x, y = p
    hit = False
    for a, b in zip(loop, loop[1:] + loop[:1]):
        if (a[1] > y) != (b[1] > y) and x < (b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]:
            hit = not hit
    return hit


def panel(name, boundary, lo, hi, finish, plane="XY", bevel=.005, holes=()):
    loops = [boundary, *holes]
    pts, edges, runs = [], [], []
    for ring in loops:
        rng = list(range(len(pts), len(pts) + len(ring)))
        runs.append(rng)
        edges.extend(zip(rng, rng[1:] + rng[:1]))
        pts.extend(Vector(p) for p in ring)
    coords, _, tris, provenance, _, _ = delaunay_2d_cdt(pts, list(edges), [], 0, 1e-6)
    remap = {j:i for i,origins in enumerate(provenance) for j in origins}
    size = len(coords)
    def world(p, h):
        return (p.x, p.y, h) if plane == "XY" else ((p.x, h, p.y) if plane == "XZ" else (h, p.x, p.y))
    verts = [world(p, h) for h in (lo, hi) for p in coords]
    faces = []
    for tri in tris:
        center = sum((coords[i] for i in tri), Vector((0,0))) / 3
        if inside(center, boundary) and not any(inside(center, hole) for hole in holes):
            faces.extend([tuple(reversed(tri)), tuple(i+size for i in tri)])
    for ids in runs:
        for i, j in zip(ids, ids[1:] + ids[:1]):
            a, b = remap[i], remap[j]
            faces.append((a,b,b+size,a+size))
    return mesh(name, verts, faces, finish, bevel)


def loft(name, rings, finish, bevel=0, smooth=True, closed=False):
    n = len(rings[0])
    verts = [v for ring in rings for v in ring]
    faces = []
    for i in range(len(rings) if closed else len(rings)-1):
        nxt = (i+1) % len(rings)
        for j in range(n):
            k = (j+1) % n
            faces.append((i*n+j, i*n+k, nxt*n+k, nxt*n+j))
    if not closed:
        faces.extend([tuple(reversed(range(n))), tuple(range(len(verts)-n,len(verts)))])
    return mesh(name, verts, faces, finish, bevel, smooth)


def clipped(x0, x1, y0, y1, cut):
    return [(x0+cut,y0),(x1-cut,y0),(x1,y0+cut),(x1,y1-cut),
            (x1-cut,y1),(x0+cut,y1),(x0,y1-cut),(x0,y0+cut)]


def cord(name, path, radius, finish, steps=8):
    path = [Vector(p) for p in path]
    rings = []
    last = None
    for i,p in enumerate(path):
        direction = (path[min(i+1,len(path)-1)] - path[max(i-1,0)]).normalized()
        if last is None:
            last = Vector((0,0,1)) if abs(direction.z)<.93 else Vector((0,1,0))
        normal = (last - direction*last.dot(direction)).normalized()
        across = direction.cross(normal)
        last = normal
        rings.append([p + radius*(normal*math.cos(j*math.tau/steps) + across*math.sin(j*math.tau/steps))
                      for j in range(steps)])
    return loft(name, rings, finish)
