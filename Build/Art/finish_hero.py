"""Blender bind meshes, constraints, UV materials and gameplay morphs for the signed North Bridge heroes."""
import json
import struct
import sys
from math import cos,pi,sin
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


root=Path(__file__).resolve().parents[2]
work=root/"Saved/SculptSource"
landmarks=("FoldedMarketArcade","CloudBellGate")


def unit(v):
    return v/max(.00001,np.linalg.norm(v))


def rotation(a,b):
    return np.array(Vector(a).rotation_difference(Vector(b)).to_matrix())


def surface_tree(v,f):
    return BVHTree.FromPolygons(v.tolist(),f.tolist(),all_triangles=True)


def forearm_profile(vertices, normals):
    """Carry the wrist into a broad proximal forearm with a short rounded closure."""
    # Distances are metres. Each survey station carries the original and fitted XZ
    # centres and scale; the original closed surface, skin UVs and wrist folds survive.
    station=np.array([.034,.040,.046,.052,.058,.064,.070,.074,.077,.079,.0816])
    length=np.array([.034,.0422,.0548,.073,.098,.127,.158,.183,.201,.205,.2076])
    radius_x=np.array([1,1.003,1.033,1.128,1.275,1.535,1.99,2.52,3.02,3.22,3.22])
    radius_z=np.array([1,1.002,1.02,1.077,1.145,1.26,1.47,1.72,2.06,2.19,2.19])
    source_x=np.array([-7.5,-7.9,-7.7,-6.9,-5.5,-2.8,1.1,3.6,5.8,8.1,11.5])*.001
    source_z=np.array([1.7,2.1,2.6,3.6,5.1,6.9,8.7,9.6,10.1,10.2,9.0])*.001
    centre_x=np.array([-7.5,-7.9,-7.9,-9.,-10.,-12.,-13.8,-15.,-15.5,-15.9,-16.])*.001
    centre_z=np.array([1.7,2.1,2.7,4.,5.,6.4,8.1,9.8,10.2,10.8,11.2])*.001
    values=np.stack((length,radius_x,radius_z,centre_x-source_x*radius_x,centre_z-source_z*radius_z),axis=1)
    widths=np.diff(station)
    secants=np.diff(values,axis=0)/widths[:,None]
    slopes=np.empty_like(values)
    slopes[0]=(1,0,0,0,0);slopes[-1]=secants[-1]
    for i,(a,b) in enumerate(zip(secants,secants[1:]),start=1):
        slopes[i]=0
        steady=(a*b)>0
        w1,w2=2*widths[i]+widths[i-1],widths[i]+2*widths[i-1]
        slopes[i,steady]=(w1+w2)/(w1/a[steady]+w2/b[steady])
    mapped=vertices[:,1]>station[0]
    x,y,z=vertices[mapped].copy().T
    i=np.clip(np.searchsorted(station,y,side="right")-1,0,len(station)-2)
    h=widths[i,None];t=(y[:,None]-station[i,None])/h
    left,right=values[i],values[i+1]
    m0,m1=slopes[i],slopes[i+1]
    curve=(2*t**3-3*t*t+1)*left+(t**3-2*t*t+t)*h*m0+(-2*t**3+3*t*t)*right+(t**3-t*t)*h*m1
    deriv=(6*t*t-6*t)*(left-right)/h+(3*t*t-4*t+1)*m0+(3*t*t-2*t)*m1
    reach,sx,sz,dx,dz=curve.T
    dy,dsx,dsz,ddx,ddz=deriv.T
    vertices[mapped]=np.stack((sx*x+dx,reach,sz*z+dz),axis=1)
    nx,ny,nz=normals[mapped].copy().T
    nx/=sx;nz/=sz
    ny=(ny-nx*(dsx*x+ddx)-nz*(dsz*z+ddz))/dy
    n=np.stack((nx,ny,nz),axis=1)
    normals[mapped]=n/np.linalg.norm(n,axis=1,keepdims=True)


def wrist_fit(V,F):
    scene=bpy.context.scene
    with bpy.data.libraries.load(str(root/"ExternalArt/ResonanceCuff/ResonanceCuff.blend"),link=True) as (src,dst):
        dst.collections=[n for n in src.collections if n.startswith("01 ") and "CUFF" in n.upper()]
    assembly,=dst.collections;scene.collection.children.link(assembly)
    parts=[o for o in assembly.all_objects if o.type=="MESH"]
    def trees():
        dep=bpy.context.evaluated_depsgraph_get()
        result=[]
        for o in parts:
            ev=o.evaluated_get(dep);me=ev.to_mesh();world=ev.matrix_world
            result.append(BVHTree.FromPolygons([world@pt.co for pt in me.vertices],[tuple(p.vertices) for p in me.polygons]))
            ev.to_mesh_clear()
        return result
    scene.frame_set(1)
    static=trees();original=V.copy();skin=None
    for scale in [1,.985,.97,.95,.925,.90,.875,.85,.82,.78,.74]:
        V[:]=original
        fit=1-(1-scale)*np.exp(-(V[:,1]/.052)**4)
        V[:,0]*=fit;V[:,2]*=fit
        skin=surface_tree(V,F)
        if not any(skin.overlap(t) for t in static):break
    else:raise ValueError("No collision-free cuff fit on the relaxed hand")
    strikes=[]
    for i in range(1,61):
        scene.frame_set(i)
        if any(skin.overlap(t) for t in trees()):strikes.append(i)
    scene.frame_set(1);scene.collection.children.unlink(assembly)
    if strikes:raise ValueError("Moving cuff contacts at frames "+str(strikes))
    print("CUFF_ON_BARE_SKIN",len(parts),"moving pieces checked at all 60 frames, contact-free, wrist scale",scale,flush=True)


def weighted_bones(obj,V,chains,rootbone):
    weights=np.zeros((len(V),1+sum(len(c)-1 for c in chains.values())),np.float32)
    names=[rootbone];j=1
    for digit,points in chains.items():
        for k,(a,b) in enumerate(zip(points,points[1:])):
            direct=b-a
            s=np.clip(((V-a)@direct)/np.dot(direct,direct),0,1)
            gap=np.linalg.norm(V-(a+s[:,None]*direct),axis=1)
            weights[:,j]=np.exp(-.5*(gap/.0105)**2)
            names.append(digit+"_"+str(k+1));j+=1
    transport=np.clip((-V[:,1]-.053)/.045,0,1)
    transport=transport*transport*(3-2*transport)
    best=weights[:,1:].max(1);transport*=np.clip(best*2.4,0,1)
    total=weights[:,1:].sum(1)
    weights[:,1:]*=(transport/np.maximum(total,.00001))[:,None];weights[:,0]=1-transport
    # The exporter and the runtime both support four influences per vertex.
    keep=np.argsort(weights,axis=1)[:,-4:]
    selected=np.zeros_like(weights)
    np.put_along_axis(selected,keep,np.take_along_axis(weights,keep,axis=1),axis=1)
    selected/=np.maximum(.00001,selected.sum(1))[:,None]
    for idx,name in enumerate(names):
        group=obj.vertex_groups.new(name=name)
        for v in np.flatnonzero(selected[:,idx]>.00005):group.add([int(v)],float(selected[v,idx]),'REPLACE')
    return names,selected


def armature(obj,chains,rootbone,root_head,root_tail):
    arm=bpy.data.armatures.new(obj.name+" skeleton");rig=bpy.data.objects.new(obj.name+"Rig",arm)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active=rig;rig.select_set(True);bpy.ops.object.mode_set(mode="EDIT")
    root_bone=arm.edit_bones.new(rootbone);root_bone.head=root_head;root_bone.tail=root_tail
    for digit,points in chains.items():
        previous=root_bone
        for k,(a,b) in enumerate(zip(points,points[1:])):
            bone=arm.edit_bones.new(digit+"_"+str(k+1));bone.head=a;bone.tail=b;bone.parent=previous
            bone.use_connect=k>0;previous=bone
    bpy.ops.object.mode_set(mode="OBJECT")
    mod=obj.modifiers.new("Skin deformation","ARMATURE");mod.object=rig;obj.parent=rig
    arm.display_type="STICK";rig.show_in_front=True
    return rig


def morph(obj,name,vertices):
    block=obj.shape_key_add(name=name,from_mix=False)
    block.data.foreach_set("co",np.asarray(vertices,dtype=np.float32).ravel())
    block.value=0.
    return block


def hand(obj,V):
    chains={
        "Thumb":[(-2.6,-6.95,.75),(-4.25,-9.8,-.1),(-4.05,-12.18,-.91),(-3.58,-14.08,-1.65)],
        "Index":[(-.85,-8.65,1.8),(-.71,-12.36,2.54),(-.9,-14.67,2.03),(-1.73,-16.30,-.51)],
        "Middle":[(1.49,-8.72,1.7),(2.43,-12.39,2.62),(2.49,-15.42,2.30),(1.28,-18.56,.44)],
        "Ring":[(3.55,-8.15,.57),(5.35,-12.05,.38),(5.43,-14.10,-1.01),(3.40,-16.20,-3.74)],
        "Little":[(4.81,-7.65,-.52),(7.05,-10.18,-1.57),(7.36,-11.78,-2.80),(5.91,-13.67,-5.15)]}
    chains={k:np.array(v)*.01 for k,v in chains.items()}
    rig=armature(obj,chains,"Carpus",(0,.065,0),(0,-.058,0));names,w=weighted_bones(obj,V,chains,"Carpus")
    goal=V*w[:,0,None];index=1
    pull={"Thumb":(-.80,-.52,.18),"Index":(-.26,-1,.10),"Middle":(-.03,-1,.14),
          "Ring":(.13,-1,.035),"Little":(.38,-1,.02)}
    for digit,points in chains.items():
        new_a=points[0].copy()
        for k,(a,b) in enumerate(zip(points,points[1:])):
            v=b-a
            direction=unit(unit(v)*(.50 if k==0 else .35)+unit(np.array(pull[digit]))*(.50 if k==0 else .65))
            new_b=new_a+direction*np.linalg.norm(v)
            R=rotation(unit(v),direction)
            goal+=((V-a)@R.T+new_a)*w[:,index,None];new_a=new_b;index+=1
    morph(obj,"Reach",goal)
    return rig


def spider(obj,V,limbs):
    crouch=V.copy();crouch[:,2]-=.135;chains={}
    rounded=np.unique(limbs[limbs>0])
    if len(rounded)!=8:raise ValueError("The sentinel needs eight grounded walking legs")
    targetset={}
    for id in rounded:
        mask=limbs==id;pts=V[mask];side=-1 if id<=4 else 1
        out=pts[:,1]*side
        foot=np.median(pts[pts[:,2]<np.quantile(pts[:,2],.035)],axis=0)
        knee=np.median(pts[pts[:,2]>np.quantile(pts[:,2],.93)],axis=0)
        shoulder=np.median(pts[out<np.quantile(out,.085)],axis=0);shoulder[1]-=side*.13
        key=("Left" if side<0 else "Right")+str(1+(int(id)-1)%4)
        chains[key]=[shoulder,knee,foot]
        lower=shoulder-np.array([0,0,.135]);span=foot-lower;length=np.linalg.norm(span);axis=span/length
        a=np.linalg.norm(knee-shoulder);b=np.linalg.norm(foot-knee)
        cut=np.clip((a*a-b*b+length*length)/(2*length),-a,a)
        normal=unit(knee-lower-axis*np.dot(knee-lower,axis))
        bend=lower+axis*cut+normal*np.sqrt(max(.000001,a*a-cut*cut))
        upper_rot=rotation(unit(knee-shoulder),unit(bend-lower))
        lower_rot=rotation(unit(foot-knee),unit(foot-bend))
        def distance_to(a,b):
            v=b-a;t=np.clip(((pts-a)@v)/np.dot(v,v),0,1)
            return np.linalg.norm(pts-(a+t[:,None]*v),axis=1)
        u=np.clip(.5+(distance_to(knee,foot)-distance_to(shoulder,knee))/.14,0,1)
        new_upper=(pts-shoulder)@upper_rot.T+lower;new_lower=(pts-knee)@lower_rot.T+bend
        crouch[mask]=new_upper*u[:,None]+new_lower*(1-u[:,None])
        targetset[key]=(np.flatnonzero(mask),u)
    rig=armature(obj,chains,"Chassis",(-.41,0,.55),(.40,0,.55))
    g=obj.vertex_groups.new(name="Chassis");g.add(np.flatnonzero(limbs==0).tolist(),1,'REPLACE')
    for name,(ids,u) in targetset.items():
        ga=obj.vertex_groups.new(name=name+"_1");gb=obj.vertex_groups.new(name=name+"_2")
        for k,t in zip(ids,u):
            if t>.0001:ga.add([int(k)],float(t),'REPLACE')
            if t<.9999:gb.add([int(k)],float(1-t),'REPLACE')
    morph(obj,"SpringLoad",crouch)
    return rig


def lizard(obj,V,uv,signal,opened):
    rig=armature(obj,{},"Spine",(-.82,0,.34),(.59,0,.42))
    group=obj.vertex_groups.new(name="Spine");group.add(list(range(len(V))),1.,'REPLACE')
    h,w=signal.size[1],signal.size[0];pixels=np.empty(w*h*4,np.float32);signal.pixels.foreach_get(pixels)
    mask=pixels.reshape(h,w,4)[np.minimum((uv[:,1]*h).astype(int),h-1),np.minimum((uv[:,0]*w).astype(int),w-1),0]
    # A cheek-attached fan hinges posteriorly; the same UV mask controls the jade light in-engine.
    weights=np.clip(mask*1.9,0,1)*np.clip((V[:,0]-.27)/.31,0,1)
    keys=V.copy();keys[:,1]+=np.sign(V[:,1])*(.045+.115*np.clip((1.3-V[:,0])/.68,0,1))*weights
    keys[:,2]+=.075*weights;keys[:,0]-=.067*weights
    keys[-len(opened):]=opened
    morph(obj,"GillFan",keys)
    recover=V.copy()
    tail=np.clip((-V[:,0]-.21)/1.2,0,1)
    recover[:,1]+=.24*tail*tail;recover[:,2]+=.16*tail
    jaw=np.clip((V[:,0]-.32)/.82,0,1)*np.clip((V[:,2]-.29)/.35,0,1)
    recover[:,2]-=.12*jaw;recover[:,0]-=.065*jaw
    morph(obj,"Recoil",recover)
    print("GILL_SURFACE",int(np.count_nonzero(weights>.05)),len(V),flush=True)
    return rig


def art_material(name,folder,stem=None):
    stem=stem or name
    mat=bpy.data.materials.new(stem+"Surface");mat.use_nodes=True
    nodes=mat.node_tree.nodes;links=mat.node_tree.links
    p=nodes.get("Principled BSDF");p.location=(440,150)
    def picture(suffix,x,y,color):
        im=bpy.data.images.load(str(folder/(stem+"_"+suffix+".png")),check_existing=True)
        im.name=stem+"_"+suffix;im.colorspace_settings.name=color;im.pack()
        tex=nodes.new("ShaderNodeTexImage");tex.image=im;tex.interpolation='Linear';tex.location=(x,y)
        return tex
    base=picture("BaseColor",-740,390,"sRGB");links.new(base.outputs["Color"],p.inputs["Base Color"])
    surface=picture("Surface",-740,70,"Non-Color");split=nodes.new("ShaderNodeSeparateColor");split.location=(-390,80)
    links.new(surface.outputs["Color"],split.inputs[0]);links.new(split.outputs["Green"],p.inputs["Roughness"])
    links.new(split.outputs["Blue"],p.inputs["Metallic"])
    nm=nodes.new("ShaderNodeNormalMap");nm.location=(-370,-160)
    n=picture("Normal",-740,-180,"Non-Color");links.new(n.outputs["Color"],nm.inputs["Color"]);links.new(nm.outputs[0],p.inputs["Normal"])
    signal=None
    if name in ("WeldSpider","SteamLizard","FoldedMarketArcade"):
        sig=picture("Signal",-740,-440,"Non-Color");signal=sig.image
        links.new(sig.outputs["Color"],p.inputs["Emission Color"]);p.inputs["Emission Strength"].default_value=.45
    if name=="BareLeftHand":p.inputs["Subsurface Weight"].default_value=.095;p.inputs["Subsurface Scale"].default_value=.0017
    return mat,signal


def preserve_channels(path,name):
    raw=path.read_bytes();n=struct.unpack_from("<I",raw,12)[0];src=json.loads(raw[20:n+20]);binpart=raw[n+20:]
    for mat in src["materials"]:
        pbr=mat["pbrMetallicRoughness"]
        for key in ("baseColorTexture","metallicRoughnessTexture"):
            if key not in pbr:raise ValueError(name+" missing "+key)
        if "normalTexture" not in mat:raise ValueError(name+" missing the high-to-low normal")
        mat["occlusionTexture"]={**pbr["metallicRoughnessTexture"],"strength":.64}
        if name in ("WeldSpider","SteamLizard","FoldedMarketArcade"):
            if "emissiveTexture" not in mat:raise ValueError("Missing gameplay mask for "+name)
            mat["emissiveFactor"]={"WeldSpider":[1,.32,.042],"SteamLizard":[.29,.71,.40],
                                   "FoldedMarketArcade":[.55,.55,.55]}[name]
    doc=json.dumps(src,ensure_ascii=False,separators=(",",":")).encode("utf-8");doc+=b" "*(-len(doc)%4)
    path.write_bytes(struct.pack("<4sIIII",b"glTF",2,20+len(doc)+len(binpart),len(doc),0x4E4F534A)+doc+binpart)
    print("HERO_GLB",name,len(src["images"]),"embedded PBR images",
          [(x.get("name"),x.get("extras",{}).get("targetNames")) for x in src["meshes"]],flush=True)


def build(name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene;scene.unit_settings.system="METRIC"
    dest=root/"ExternalArt"/name;dest.mkdir(exist_ok=True)
    folder=work/name;data=np.load(folder/"AuthorMesh.npz");V=data["vertices"].copy();F=data["faces"];uv=data["uv"]
    normals=data["normals"].copy();opened=None
    if name=="CloudBellGate":
        sys.path.insert(0,str(Path(__file__).resolve().parent))
        from bell_roof_tiles import fitted_tiles
        v,f,n,t=fitted_tiles(V,F,uv)
        F=np.concatenate((F,f+len(V)));V=np.concatenate((V,v));uv=np.concatenate((uv,t));normals=np.concatenate((normals,n))
    if name=="SteamLizard":
        sys.path.insert(0,str(Path(__file__).resolve().parent))
        from gill_fans import geometry
        v,f,n,u,opened=geometry(V)
        F=np.concatenate((F,f+len(V)));V=np.concatenate((V,v));uv=np.concatenate((uv,u));normals=np.concatenate((normals,n))
    if name=="BareLeftHand":
        forearm_profile(V,normals)
        wrist_fit(V,F)
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(V.tolist(),[],F.tolist());mesh.validate();mesh.update(calc_edges=True)
    mesh.polygons.foreach_set("use_smooth",np.ones(len(mesh.polygons),dtype=bool))
    # UV splits live in the game mesh. Supply the original continuous sculpt normals across those splits.
    corners=np.empty(len(mesh.loops),dtype=np.int32);mesh.loops.foreach_get("vertex_index",corners)
    corner_normals=normals[corners].astype(np.float64)
    corner_normals/=np.maximum(np.linalg.norm(corner_normals,axis=1),1.e-8)[:,None]
    mesh.normals_split_custom_set(corner_normals.tolist())
    mapping=mesh.uv_layers.new(name="Paint");mapping.data.foreach_set("uv",np.ascontiguousarray(uv[corners],dtype=np.float32).ravel())
    mat,signal=art_material(name,folder);mesh.materials.append(mat)
    if opened is not None:
        jade,_=art_material(name,folder,"ThroatJade");mesh.materials.append(jade)
        starts=np.empty(len(mesh.polygons),np.int32);mesh.polygons.foreach_get("loop_start",starts)
        indices=(corners[starts]>=len(data["vertices"])).astype(np.int32);mesh.polygons.foreach_set("material_index",indices)
    obj=bpy.data.objects.new(name,mesh);scene.collection.objects.link(obj)
    rig=None
    if name not in (*landmarks,"GnarledTree"):obj.shape_key_add(name="Basis",from_mix=False)
    if name in landmarks:
        for i,title in enumerate(data["group_names"]):
            group=obj.vertex_groups.new(name=str(title))
            group.add(np.flatnonzero(data["regions"]==i).tolist(),1.,"REPLACE")
        if name=="CloudBellGate":
            obj.vertex_groups.new(name="Fitted glazed cover tiles").add(list(range(len(data["vertices"]),len(V))),1.,"REPLACE")
        obj.asset_mark()
        obj.asset_data.description=("Bridge-side gravity market with three recessed shop floors" if name=="FoldedMarketArcade"
                                   else "Twin carved stone piers, open bell chamber, timber bracket sets and two tiled eaves")
    if name=="BareLeftHand":rig=hand(obj,V)
    if name=="WeldSpider":rig=spider(obj,V,data["limbs"])
    if name=="SteamLizard":rig=lizard(obj,V,uv,signal,opened)
    bpy.ops.object.select_all(action="DESELECT");obj.select_set(True)
    if rig:rig.select_set(True)
    bpy.context.view_layer.objects.active=obj
    glb=dest/(name+".glb")
    bpy.ops.export_scene.gltf(filepath=str(glb),export_format="GLB",use_selection=True,
        export_image_format="AUTO",export_normals=True,export_tangents=True,export_animations=False,
        export_skins=True,export_morph=True,export_morph_normal=True,export_yup=True)
    preserve_channels(glb,name)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(dest/(name+".blend")),compress=True)


for subject in sys.argv[sys.argv.index("--")+1:]:build(subject)
