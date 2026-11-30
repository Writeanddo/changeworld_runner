"""Import the evaluated Blender parts, bind every named slot, and build distance LODs."""
import json,os,re
from pathlib import Path
import unreal as u

root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
src=root/"Saved"/"SourceArt"/"Foundry"
lib=u.EditorAssetLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
ed=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.get_default_object(u.StaticMeshEditorSubsystem)
folder="/Game/City/Workshop"
lib.make_directory(folder)
tasks=[]
requested=set(filter(None,os.environ.get("REALM_MESHES","").split(",")))
files=[f for f in sorted(src.glob("*.fbx")) if not requested or f.stem in requested]
missing=requested-{f.stem for f in files}
if missing:raise ValueError("FBX files missing: "+", ".join(sorted(missing)))
for f in files:
    cooked=root/"Content"/"City"/"Workshop"/(f.stem+".uasset")
    if cooked.exists() and cooked.stat().st_mtime>=f.stat().st_mtime:continue
    t=u.AssetImportTask();t.filename=str(f);t.destination_path=folder;t.destination_name=f.stem;t.automated=True;t.save=True;t.replace_existing=True
    opt=u.FbxImportUI();opt.import_as_skeletal=False;opt.import_materials=False;opt.import_textures=False
    opt.static_mesh_import_data.combine_meshes=True;opt.static_mesh_import_data.auto_generate_collision=False
    opt.static_mesh_import_data.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    t.options=opt;tasks.append(t)
tools.import_asset_tasks(tasks)
for f in files:
    mesh=lib.load_asset(folder+"/"+f.stem)
    if not mesh:raise ValueError("No imported Blender mesh "+f.stem)
    for i,slot in enumerate(mesh.get_editor_property("static_materials")):
        name=re.sub(r"[._]\d+$","",str(slot.get_editor_property("material_slot_name")))
        if f.stem in ("WindMaple","TreeBridge","BridgeRoots","LeafDrift"):
            name={"LeafLight":"MapleLeafSun","Vermilion":"MapleLeafCopper","LeafShade":"MapleLeafShade"}.get(name,name)
        material=lib.load_asset("/Game/City/Materials/M_"+name)
        if not material:raise ValueError(f.stem+": unresolved material "+name)
        mesh.set_material(i,material)
    if f.stem in ("CutStock","TurnedPipe"):
        ed.remove_collisions(mesh)
        ed.add_simple_collisions(mesh,u.ScriptingCollisionShapeType.BOX if f.stem=="CutStock" else u.ScriptingCollisionShapeType.NDOP10_Z)
    count=json.loads(f.with_suffix(".json").read_text(encoding="utf-8"))["triangles"]
    if count>1000 and f.stem not in ("SurveyCuff","TreeBridge"):
        options=u.StaticMeshReductionOptions();options.auto_compute_lod_screen_size=False
        settings=[]
        for fraction,screen in [(1,1),(.46,.23),(.18,.10),(.06,.039)]:
            step=u.StaticMeshReductionSettings();step.percent_triangles=fraction;step.screen_size=screen;settings.append(step)
        options.reduction_settings=settings;ed.set_lods(mesh,options)
    lib.save_loaded_asset(mesh,False)
    u.log("FOUNDRY_MESH "+f.stem+" "+str(mesh.get_bounds().box_extent)+" origin "+str(mesh.get_bounds().origin))

