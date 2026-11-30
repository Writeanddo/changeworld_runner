"""Import the signed cuff and original textured hero models, preserving their UVs and surface maps."""
from pathlib import Path
import json
import hashlib
import struct
import unreal as u

project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
source = project / "Saved/SourceArt/Equipped"
folder = "/Game/City/ExternalArt/ResonanceCuff"
lib = u.EditorAssetLibrary
lib.make_directory(folder)
def import_model(path,destination):
    task = u.AssetImportTask()
    task.filename = str(path)
    task.destination_path = destination
    task.automated = True
    task.save = True
    task.replace_existing = True
    if path.suffix == ".fbx":
        options = u.FbxImportUI()
        options.import_materials = True
        options.import_textures = True
        options.static_mesh_import_data.combine_meshes = True
        options.static_mesh_import_data.auto_generate_collision = False
        options.static_mesh_import_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        task.options = options
    return task


cuff_input=source/"ResonanceCuff.glb"
cuff_mesh=project/"Content/City/ExternalArt/ResonanceCuff/ResonanceCuff/SkeletalMeshes/ResonanceCuff.uasset"
if not cuff_input.is_file():raise FileNotFoundError(cuff_input)
if not cuff_mesh.exists() or cuff_mesh.stat().st_mtime<cuff_input.stat().st_mtime:
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([import_model(cuff_input,folder)])

assets = [lib.load_asset(p) for p in lib.list_assets(folder, True, False)]
for t in (o for o in assets if isinstance(o, u.Texture2D)):
    key=t.get_name()
    # Unreal's hue-based importer can mistake actual violet quartz pigment for a tangent normal.
    if "_Color" in key:
        t.set_editor_property("compression_settings",u.TextureCompressionSettings.TC_DEFAULT)
        t.set_editor_property("srgb",True)
    elif "_Normal" in key:
        t.set_editor_property("compression_settings",u.TextureCompressionSettings.TC_NORMALMAP)
        t.set_editor_property("srgb",False)
    elif "_Surface" in key:
        t.set_editor_property("compression_settings",u.TextureCompressionSettings.TC_MASKS)
        t.set_editor_property("srgb",False)
    lib.save_loaded_asset(t,True)
skin, = [o for o in assets if isinstance(o, u.SkeletalMesh)]
clip, = [o for o in assets if isinstance(o, u.AnimSequence)]
u.log("EQUIPPED_WRIST " + skin.get_path_name() + " " + clip.get_path_name())
for o in assets:
    u.log("EQUIPPED_ASSET " + o.get_class().get_name() + " " + o.get_path_name())
u.log("EQUIPPED_MATERIALS " + repr([str(s.material_slot_name) for s in skin.materials]))

# Add gameplay light inside the real cut stone, retaining the authored two-colour quartz UV image.
ml = u.MaterialEditingLibrary
mp = u.MaterialProperty
signal_path = folder + "/M_EquippedCrystal"
signal = lib.load_asset(signal_path) if lib.does_asset_exist(signal_path) else u.AssetToolsHelpers.get_asset_tools().create_asset(
    "M_EquippedCrystal", folder, u.Material, u.MaterialFactoryNew())
ml.delete_all_material_expressions(signal)
signal.set_editor_property("used_with_skeletal_mesh", True)
signal.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
signal.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
signal.set_editor_property("refraction_method", u.RefractionMode.RM_INDEX_OF_REFRACTION)
def node(cls, x, y):
    return ml.create_material_expression(signal, cls, x, y)
def link(expression, prop, output=""):
    if not ml.connect_material_property(expression, output, prop):
        raise ValueError(prop)
tex = node(u.MaterialExpressionTextureSample,-830,-110)
tex.texture = lib.load_asset(folder + "/ResonanceCuff/Textures/Quartz_Color")
link(tex, mp.MP_BASE_COLOR, "RGB")
for i,(prop,value) in enumerate([(mp.MP_ROUGHNESS,.21),(mp.MP_METALLIC,.17),(mp.MP_OPACITY,.88),(mp.MP_REFRACTION,1.055)]):
    e=node(u.MaterialExpressionConstant,-230,220+i*90);e.r=value;link(e,prop)
inputs=[("Quartz",tex,"RGB"),("Edge",node(u.MaterialExpressionFresnel,-820,0),""),
        ("UV",node(u.MaterialExpressionTextureCoordinate,-820,110),""),
        ("T",node(u.MaterialExpressionTime,-820,220),"")]
for i,(key,default) in enumerate([("State",0.),("Interference",0.),("Awake",1.)]):
    e=node(u.MaterialExpressionScalarParameter,-580,210+i*100)
    e.set_editor_property("parameter_name",key);e.set_editor_property("default_value",default)
    inputs.append((key,e,""))
e=node(u.MaterialExpressionVectorParameter,-820,340);e.set_editor_property("parameter_name","Tint")
e.set_editor_property("default_value",u.LinearColor(.39,.16,.72,1));inputs.append(("Tint",e,""))
ink=node(u.MaterialExpressionCustom,-115,0)
ink.set_editor_property("output_type",u.CustomMaterialOutputType.CMOT_FLOAT3)
ink.set_editor_property("code","""
float vein=pow(.5+.5*cos(UV.x*18.+UV.y*7.-T*6.),5.);
float3 calm=Quartz*(.34+.42*Edge)+Tint*(.08+.23*Edge);
float3 air=float3(.83,.30,.035)*(.33+1.15*vein)+Quartz*.14;
float flicker=step(.83,frac(sin(floor(T*21.)+floor(UV.x*12.)*11.23)*4187.17));
float3 lock=float3(1.0,.033,.024)*(.42+1.7*Edge+.33*vein+.25*Interference*flicker);
return (State<.5?calm:(State<1.5?air:lock))*(.18+.82*Awake);
""")
names=[]
for name,_,_ in inputs:
    arg=u.CustomInput();arg.set_editor_property("input_name",name);names.append(arg)
ink.set_editor_property("inputs",names)
for name,e,pin in inputs:
    if not ml.connect_material_expressions(e,pin,ink,name):raise ValueError(name)
link(ink,mp.MP_EMISSIVE_COLOR)
ml.recompile_material(signal);lib.save_loaded_asset(signal,False)


def surface_with_controls(name,tex,membrane=False):
    owner="/Game/City/ExternalArt/Heroes/"+name
    key="M_"+name+("_JadeGill" if membrane else "_Gameplay")
    graph=lib.load_asset(owner+"/"+key) if lib.does_asset_exist(owner+"/"+key) else u.AssetToolsHelpers.get_asset_tools().create_asset(
        key,owner,u.Material,u.MaterialFactoryNew())
    ml.delete_all_material_expressions(graph)
    if name in ("GnarledTree","CloudBellGate","FoldedMarketArcade"):
        graph.set_editor_property("used_with_instanced_static_meshes",True)
        graph.set_editor_property("two_sided",True)
    else:
        graph.set_editor_property("used_with_skeletal_mesh",True)
        graph.set_editor_property("used_with_morph_targets",True)
    def make(cls,x,y):return ml.create_material_expression(graph,cls,x,y)
    def wire(e,p,pin=""):
        if not ml.connect_material_property(e,pin,p):raise ValueError((name,p,pin))
    def sample(role,sampler,y):
        e=make(u.MaterialExpressionTextureSample,-830,y);e.texture=tex[role];e.sampler_type=sampler;return e
    kinds=u.MaterialSamplerType
    colour=sample("BaseColor",kinds.SAMPLERTYPE_COLOR,-50);wire(colour,mp.MP_BASE_COLOR,"RGB")
    surf=sample("Surface",kinds.SAMPLERTYPE_MASKS,150)
    for ch,p in [("R",mp.MP_AMBIENT_OCCLUSION),("G",mp.MP_ROUGHNESS),("B",mp.MP_METALLIC)]:wire(surf,p,ch)
    n=sample("Normal",kinds.SAMPLERTYPE_NORMAL,360);wire(n,mp.MP_NORMAL,"RGB")
    if name=="BareLeftHand":
        graph.set_editor_property("shading_model",u.MaterialShadingModel.MSM_SUBSURFACE)
        skin_tint=make(u.MaterialExpressionConstant3Vector,-300,560);skin_tint.constant=u.LinearColor(.33,.12,.064,1)
        wire(skin_tint,mp.MP_SUBSURFACE_COLOR)
        diffusion=make(u.MaterialExpressionConstant,-300,690);diffusion.r=.84;wire(diffusion,mp.MP_OPACITY)
    elif name=="FoldedMarketArcade":
        mask=sample("Signal",kinds.SAMPLERTYPE_MASKS,565)
        tint=make(u.MaterialExpressionMultiply,-530,485)
        ml.connect_material_expressions(mask,"R",tint,"A");ml.connect_material_expressions(colour,"RGB",tint,"B")
        power=make(u.MaterialExpressionMultiply,-290,485);power.set_editor_property("const_b",2.8)
        ml.connect_material_expressions(tint,"",power,"A");wire(power,mp.MP_EMISSIVE_COLOR)
    elif name in ("WeldSpider","SteamLizard"):
        mask=sample("Signal",kinds.SAMPLERTYPE_MASKS,590)
        inputs=[("Mask",mask,"R")]
        for i,k in enumerate(("Charge","Stunned")):
            e=make(u.MaterialExpressionScalarParameter,-790,760+i*110)
            e.set_editor_property("parameter_name",k);e.set_editor_property("default_value",0.);inputs.append((k,e,""))
        glow=make(u.MaterialExpressionCustom,-300,610)
        glow.set_editor_property("output_type",u.CustomMaterialOutputType.CMOT_FLOAT3)
        code=("float3 c=lerp(float3(1.8,.43,.044),float3(.04,1.85,2.22),Stunned);return Mask*c*(.80+3.0*Charge+.65*Stunned);"
              if name=="WeldSpider" else "return Mask*lerp(float3(.025,.072,.034),float3(.68,3.4,1.13),Charge)*(.95+.28*Stunned);")
        glow.set_editor_property("code",code)
        args=[]
        for k,_,_ in inputs:
            arg=u.CustomInput();arg.set_editor_property("input_name",k);args.append(arg)
        glow.set_editor_property("inputs",args)
        for k,e,pin in inputs:
            if not ml.connect_material_expressions(e,pin,glow,k):raise ValueError(k)
        wire(glow,mp.MP_EMISSIVE_COLOR)
    ml.recompile_material(graph);lib.save_loaded_asset(graph,False)
    return graph


def embedded_textures(model,imported,prior):
    if model.suffix!=".glb":return {}
    raw=model.read_bytes();size=struct.unpack_from("<I",raw,12)[0]
    gltf=json.loads(raw[20:20+size]);binary=raw[28+size:]
    images=project/"Saved/SourceArt/Embedded"/model.stem;images.mkdir(parents=True,exist_ok=True)
    by_name={t.get_name():t for t in imported if isinstance(t,u.Texture2D)}
    checksums={};tasks=[]
    for entry in gltf.get("images",[]):
        name=entry.get("name","")
        if name not in by_name or "bufferView" not in entry:continue
        suffix={"image/png":".png","image/jpeg":".jpg"}.get(entry.get("mimeType"))
        if not suffix:continue
        tex=by_name[name];view=gltf["bufferViews"][entry["bufferView"]];start=view.get("byteOffset",0)
        payload=binary[start:start+view["byteLength"]];digest=hashlib.sha256(payload).hexdigest();checksums[name]=digest
        if prior.get(name)==digest:continue
        file=images/(tex.get_name()+suffix);file.write_bytes(payload)
        # Interchange reimports the skeletal mesh but keeps previously created image assets.
        # Reimport changed image bytes at their existing package paths so all material references survive.
        task=u.AssetImportTask();task.filename=str(file);task.destination_path=tex.get_path_name().rsplit("/",1)[0]
        task.destination_name=tex.get_name();task.automated=True;task.replace_existing=True;task.save=True
        task.factory=u.TextureFactory();tasks.append(task)
    if tasks:
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
        for task in tasks:
            if not task.imported_object_paths:raise RuntimeError("No texture imported from "+task.filename)
        u.log("EMBEDDED_REFRESH "+model.stem+" "+str(len(tasks)))
    return checksums


def import_heroes():
    art=project/"ExternalArt";storage="/Game/City/ExternalArt/Heroes";lib.make_directory(storage)
    defs=("BareLeftHand","GauntletHand","WeldSpider","SteamLizard","MechHound","StoneLion","GnarledTree","PastInspector",
          "FoldedMarketArcade","CloudBellGate")
    cache=project/"Saved/SourceArt/HeroImports.json"
    manifest=json.loads(cache.read_text(encoding="utf-8")) if cache.exists() else {}
    for name in defs:
        paths=[f for ext in (".glb",".fbx") for f in (art/name/(name+ext),art/(name+ext)) if f.is_file()]
        if not paths:continue
        model=paths[0];old=manifest.get(name,{})
        if old.get("mtime_ns")!=model.stat().st_mtime_ns or not lib.does_asset_exist(old.get("mesh","/Game/Absent")):
            u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([import_model(model,storage if model.suffix==".glb" else storage+"/"+name)])
        objects=[lib.load_asset(p) for p in lib.list_assets(storage+"/"+name,True,False)]
        checksums=embedded_textures(model,objects,old.get("image_sha256",{}))
        objects=[lib.load_asset(p) for p in lib.list_assets(storage+"/"+name,True,False)]
        meshes=[o for o in objects if isinstance(o,(u.SkeletalMesh,u.StaticMesh))]
        if len(meshes)!=1:raise RuntimeError("Expected one bound hero model for "+name+", got "+str([o.get_path_name() for o in meshes]))
        mesh=meshes[0];textures={};gill_textures={}
        for t in (o for o in objects if isinstance(o,u.Texture2D)):
            role=next((k for k in ("BaseColor","Surface","Normal","Signal") if k.lower() in t.get_name().lower()),None)
            if not role:continue
            t.set_editor_property("compression_settings",u.TextureCompressionSettings.TC_NORMALMAP if role=="Normal" else
                                  u.TextureCompressionSettings.TC_DEFAULT if role=="BaseColor" else u.TextureCompressionSettings.TC_MASKS)
            if role=="Normal" and model.suffix==".glb":t.set_editor_property("flip_green_channel",True)
            t.set_editor_property("srgb",role=="BaseColor");lib.save_loaded_asset(t,True)
            target=gill_textures if "throatjade" in t.get_name().lower() else textures
            target[role]=t
        if name in ("BareLeftHand","WeldSpider","SteamLizard") and all(k in textures for k in ("BaseColor","Surface","Normal")):
            if name!="BareLeftHand" and "Signal" not in textures:raise ValueError(name+" lacks its tell mask")
            slots=list(mesh.get_editor_property("materials"))
            for slot in slots:
                membrane="throatjade" in str(slot.material_slot_name).lower()
                slot.set_editor_property("material_interface",surface_with_controls(name,gill_textures if membrane else textures,membrane))
            mesh.set_editor_property("materials",slots)
            for slot in mesh.get_editor_property("materials"):
                if not isinstance(slot.material_interface,u.Material):
                    raise RuntimeError("Gameplay material was not bound to "+name+"/"+str(slot.material_slot_name))
            lib.save_loaded_asset(mesh,False)
        if name in ("GnarledTree","CloudBellGate","FoldedMarketArcade") and all(k in textures for k in ("BaseColor","Surface","Normal")):
            mesh.set_material(0,surface_with_controls(name,textures))
            lib.save_loaded_asset(mesh,False)
        manifest[name]={"mesh":mesh.get_path_name(),"type":mesh.get_class().get_name(),"mtime_ns":model.stat().st_mtime_ns,"image_sha256":checksums,
                        "textures":{k:v.get_path_name() for k,v in {**textures,**{"ThroatJade"+k:v for k,v in gill_textures.items()}}.items()}}
        u.log("SIGNED_HERO "+name+" "+json.dumps(manifest[name]))
    cache.parent.mkdir(parents=True,exist_ok=True);cache.write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")


import_heroes()
