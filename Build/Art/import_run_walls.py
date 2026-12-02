"""Reimport the wall course and adjacent architecture with their original finishes."""
import re
from pathlib import Path
import unreal as u

root = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
base = "/Game/City/ExternalArt/NorthBridge/"
for name, source, finishes in (
    ("InductionRunWall", "Kinetic", "Kinetic"),
    ("LacquerRunEaves", "Kinetic", "Kinetic"),
    ("CloudSpillwayArch", "NorthBridge", "Materials"),
    ("GravityDeepCity", "NorthBridge", "Materials"),
    ("GravityMarketLandings", "NorthBridge", "Materials"),
    ("SpringLookoutLintel", "Kinetic", "Kinetic"),
):
    options = u.FbxImportUI()
    options.import_materials = options.import_textures = options.import_as_skeletal = False
    mesh_options = options.static_mesh_import_data
    mesh_options.combine_meshes = True
    mesh_options.auto_generate_collision = False
    mesh_options.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    task = u.AssetImportTask()
    task.filename = str(root / "Saved/SourceArt" / source / (name + ".fbx"))
    task.destination_path = "/Game/City/Workshop"
    task.automated = task.replace_existing = task.save = True
    task.options = options
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    if not task.imported_object_paths:
        raise RuntimeError("Import failed: " + name)
    mesh = u.load_asset(task.destination_path + "/" + name)
    for i, slot in enumerate(mesh.static_materials):
        finish = re.sub(r"[._]\d+$", "", str(slot.material_slot_name))
        material = u.load_asset(base + finishes + "/M_" + finish)
        if not material:
            raise ValueError(finish)
        mesh.set_material(i, material)
    u.EditorAssetLibrary.save_loaded_asset(mesh, False)
    u.log("RUN_WALL_IMPORTED " + name + " " + str(mesh.get_bounds().box_extent))
