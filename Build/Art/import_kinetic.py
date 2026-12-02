"""Import only the additions used by the North Bridge parkour course."""
from pathlib import Path
import os,re,sys
import unreal as u
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0,str(root/"Build/Art"))
from kinetic_finishes import finishes
ml=u.MaterialEditingLibrary
lib=u.EditorAssetLibrary
assets=u.AssetToolsHelpers.get_asset_tools()
base="/Game/City/ExternalArt/NorthBridge"
material_dir=base+"/Kinetic"
lib.make_directory(material_dir)
def task(file,folder,options=None):
    t=u.AssetImportTask();t.filename=str(file);t.destination_path=folder
    t.automated=True;t.save=True;t.replace_existing=True
    if options:t.options=options
    return t
def material(name,recipe):
    rgb,scan,metal,coat,glow=recipe
    key=material_dir+"/M_"+name
    m=lib.load_asset(key) if lib.does_asset_exist(key) else assets.create_asset("M_"+name,material_dir,u.Material,u.MaterialFactoryNew())
    ml.delete_all_material_expressions(m)
    m.set_editor_property("used_with_instanced_static_meshes",True)
    m.set_editor_property("shading_model",u.MaterialShadingModel.MSM_CLEAR_COAT)
    def node(cls,x,y):return ml.create_material_expression(m,cls,x,y)
    m.set_editor_property("use_material_attributes",True)
    attr=node(u.MaterialExpressionMakeMaterialAttributes,20,100)
    pins={str(pin).replace(" ","").lower():str(pin) for pin in ml.get_material_expression_input_names(attr)}
    def plug(a,output,prop):
        if not ml.connect_material_expressions(a,output,attr,pins[prop]):raise RuntimeError(prop)
    def scalar(val,prop,y):
        v=node(u.MaterialExpressionConstant,-200,y);v.r=val;plug(v,"",prop)
    def sample(suffix,kind,y):
        n=node(u.MaterialExpressionTextureSample,-750,y)
        n.texture=lib.load_asset(base+"/Surfaces/"+scan+suffix)
        if not n.texture:raise ValueError(scan+suffix)
        n.sampler_type=kind;return n
    types=u.MaterialSamplerType;p=u.MaterialProperty
    col=sample("_Diffuse",types.SAMPLERTYPE_COLOR,0);arm=sample("_arm",types.SAMPLERTYPE_MASKS,250)
    normal=sample("_nor_gl",types.SAMPLERTYPE_NORMAL,500)
    tint=node(u.MaterialExpressionConstant3Vector,-750,-205);tint.constant=u.LinearColor(*rgb,1)
    mix=node(u.MaterialExpressionMultiply,-320,0)
    ml.connect_material_expressions(col,"RGB",mix,"A");ml.connect_material_expressions(tint,"",mix,"B")
    plug(mix,"","basecolor");plug(normal,"RGB","normal");plug(arm,"G","roughness");plug(arm,"R","ambientocclusion")
    scalar(metal,"metallic",690);scalar(coat,"clearcoat",790);scalar(.23,"clearcoatroughness",890)
    if metal>.7:scalar(.46,"anisotropy",990)
    if glow:
        em=node(u.MaterialExpressionConstant3Vector,-320,-230)
        em.constant=u.LinearColor(*(v*glow for v in rgb),1);plug(em,"","emissivecolor")
    if not ml.connect_material_property(attr,"",p.MP_MATERIAL_ATTRIBUTES):raise RuntimeError("Material attributes")
    ml.recompile_material(m);lib.save_loaded_asset(m,False)
    return m
fittings_only=os.environ.get("REALM_STAGE_FITTINGS")=="1"
palette={key:(lib.load_asset(material_dir+"/M_"+key) if fittings_only else material(key,value))
         for key,value in finishes.items()}
src=root/"Saved/SourceArt/Kinetic"
opt=u.FbxImportUI();opt.import_materials=False;opt.import_textures=False;opt.import_as_skeletal=False
opt.static_mesh_import_data.combine_meshes=True;opt.static_mesh_import_data.auto_generate_collision=False
opt.static_mesh_import_data.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
meshes=sorted(src.glob("*.fbx"));audio=sorted(src.glob("*.wav"))
if fittings_only:
    meshes=[src/(name+".fbx") for name in ("HalfFloodGate","SpringLookoutLintel")]
    audio=[]
elif len(meshes)!=9 or len(audio)!=3:raise ValueError("Incomplete source export")
assets.import_asset_tasks([task(f,"/Game/City/Workshop",opt) for f in meshes]+[task(f,"/Game/City/Audio") for f in audio])
for f in meshes:
    mesh=lib.load_asset("/Game/City/Workshop/"+f.stem)
    for i,slot in enumerate(mesh.get_editor_property("static_materials")):
        mesh.set_material(i,palette[re.sub(r"[._]\d+$","",str(slot.material_slot_name))])
    lib.save_loaded_asset(mesh,False)
    u.log("KINETIC_MESH "+f.stem+" "+str(mesh.get_bounds().box_extent))
if not fittings_only:
    rush=lib.load_asset("/Game/City/Audio/Slipstream");rush.set_editor_property("looping",True);lib.save_loaded_asset(rush,False)
u.log("KINETIC_IMPORTED")
