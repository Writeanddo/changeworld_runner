"""Build the project materials, blueprint archetypes and import generated city assets."""
from pathlib import Path
import re
import unreal as u
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
art=root/"Saved"/"SourceArt"
lib=u.EditorAssetLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
ml=u.MaterialEditingLibrary
for path in ["Materials","Meshes","Audio","Blueprints","Signs"]:
    lib.make_directory("/Game/City/"+path)
lib.make_directory("/Game/Maps")
def make(name,path,cls,factory):
    obj=lib.load_asset(path+"/"+name) if lib.does_asset_exist(path+"/"+name) else None
    return obj or tools.create_asset(name,path,cls,factory)
def mat(name,color=(.2,.2,.2),light=.12,metal=0,rough=.6,signal=False):
    path="/Game/City/Materials"
    if lib.does_asset_exist(path+"/"+name): return lib.load_asset(path+"/"+name)
    m=make(name,path,u.Material,u.MaterialFactoryNew())
    def node(cls,x,y):return ml.create_material_expression(m,cls,x,y)
    def scalar(v,x,y):
        s=node(u.MaterialExpressionConstant,x,y);s.set_editor_property("r",v);return s
    tint=node(u.MaterialExpressionVectorParameter,-650,-30);tint.set_editor_property("parameter_name","Tint");tint.set_editor_property("default_value",u.LinearColor(*color,1))
    if signal:m.set_editor_property("shading_model",u.MaterialShadingModel.MSM_UNLIT)
    else:
        ml.connect_material_property(tint,"",u.MaterialProperty.MP_BASE_COLOR)
        ml.connect_material_property(scalar(metal,-200,150),"",u.MaterialProperty.MP_METALLIC)
        ml.connect_material_property(scalar(rough,-200,235),"",u.MaterialProperty.MP_ROUGHNESS)
    e=node(u.MaterialExpressionMultiply,-200,-180);ml.connect_material_expressions(tint,"",e,"A")
    ml.connect_material_expressions(scalar(light,-430,-220),"",e,"B");ml.connect_material_property(e,"",u.MaterialProperty.MP_EMISSIVE_COLOR)
    ml.recompile_material(m);lib.save_loaded_asset(m);return m
palette={
    "Iron":((.06,.096,.13),.22,.6,.4),"Plate":((.12,.19,.225),.23,.48,.43),"Grate":((.13,.245,.27),.22,.48,.37),
    "Tar":((.027,.055,.074),.3,.35,.46),"Copper":((.43,.207,.07),.22,.49,.36),"Yellow":((.78,.45,.075),.42,.32,.39),
    "Ice":((.045,.75,.91),2.7,.13,.27),"Pink":((.83,.09,.34),2.3,.16,.36),"Amber":((1,.385,.08),2.1,.12,.34),
    "Slate":((.29,.31,.3),.27,.03,.76),"Stone":((.48,.46,.37),.25,.04,.81),"Pale":((.64,.58,.43),.26,.03,.73),
    "Wood":((.255,.12,.052),.32,.04,.75),"Bark":((.153,.076,.036),.34,.01,.85),"Red":((.48,.096,.047),.37,.05,.58),
    "Leaf":((.63,.16,.044),.3,.015,.86),"Moss":((.19,.29,.13),.38,.01,.85),"Jade":((.14,.46,.36),.69,.16,.45),
    "Water":((.058,.28,.29),.62,.28,.24),"Roof":((.075,.17,.16),.39,.3,.59),"Bronze":((.52,.31,.105),.4,.47,.42),
    "Mist":((.45,.42,.39),.8,.02,.9),"Black":((.018,.029,.033),.36,.13,.69),"Bone":((.72,.6,.42),.33,.02,.81)}
for k,(c,a,b,r) in palette.items():mat("M_"+k,c,a,b,r)
mat("M_Signal",(.18,.9,.75),1.75,signal=True)
for name,col in [("SkyIron",(.089,.17,.26)),("SkyCloud",(.65,.49,.36))]:
    mat("M_"+name,col,1,signal=True)
def import_files(pattern,where):
    tasks=[]
    for f in sorted(art.glob(pattern)):
        if f.stem in ("Recorded","RelicsSheet","CityHorizon","SurfaceAtlas","Pigments"):continue
        path="/Game/City/"+where
        if lib.does_asset_exist(path+"/"+f.stem):continue
        t=u.AssetImportTask();t.set_editor_property("filename",str(f));t.set_editor_property("destination_path",path)
        t.set_editor_property("destination_name",f.stem);t.set_editor_property("automated",True);t.set_editor_property("save",True)
        if f.suffix==".fbx":
            opt=u.FbxImportUI();opt.set_editor_property("import_as_skeletal",False);opt.set_editor_property("import_materials",False);opt.set_editor_property("import_textures",False)
            opt.static_mesh_import_data.set_editor_property("vertex_color_import_option",u.VertexColorImportOption.REPLACE);opt.static_mesh_import_data.set_editor_property("combine_meshes",True);opt.static_mesh_import_data.set_editor_property("auto_generate_collision",False)
            t.set_editor_property("options",opt)
        tasks.append(t)
    if tasks:tools.import_asset_tasks(tasks)
import_files("*.wav","Audio")

import_files("*.png","Signs")
for f in art.glob("*.png"):
    if f.stem in ("RelicsSheet","CityHorizon","SurfaceAtlas","Pigments"):continue
    path="/Game/City/Materials/M_"+f.stem
    if lib.does_asset_exist(path):continue
    m=make("M_"+f.stem,"/Game/City/Materials",u.Material,u.MaterialFactoryNew())
    m.set_editor_property("shading_model",u.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided",True)
    t=ml.create_material_expression(m,u.MaterialExpressionTextureSample,-330,0);t.set_editor_property("texture",lib.load_asset("/Game/City/Signs/"+f.stem))
    ml.connect_material_property(t,"RGB",u.MaterialProperty.MP_EMISSIVE_COLOR);ml.recompile_material(m);lib.save_loaded_asset(m)
for name in ["IronRain","CloudAir"]:
    a=lib.load_asset("/Game/City/Audio/"+name)
    if a:a.set_editor_property("looping",True);lib.save_loaded_asset(a)
kinds=["Checkpoint","Awakening","Evidence","Anchor","Rail","Wind","Valve","TreeBridge","Jammer","Spider","Hound","Lizard","Lion","Thorns","Threshold","Echo","Rift","Finale"]
for name in kinds:
    path="/Game/City/Blueprints/BP_"+name
    if lib.does_asset_exist(path):continue
    f=u.BlueprintFactory();f.set_editor_property("parent_class",u.RealmNode)
    bp=make("BP_"+name,"/Game/City/Blueprints",u.Blueprint,f)
    cdo=u.get_default_object(bp.generated_class());cdo.set_editor_property("kind",getattr(u.RealmKind,name.upper() if name!="TreeBridge" else "TREE_BRIDGE"))
    u.BlueprintEditorLibrary.compile_blueprint(bp);lib.save_loaded_asset(bp)
u.log("REALM_ASSETS_READY")
