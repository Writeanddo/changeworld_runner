"""Compare the actual Unreal material bindings and game textures with the embedded signed GLBs."""
from pathlib import Path
import json
import hashlib
import struct
import unreal as u

root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
manifest=json.loads((root/"Saved/SourceArt/HeroImports.json").read_text(encoding="utf-8"))
for name in ("BareLeftHand","WeldSpider","SteamLizard","GnarledTree","FoldedMarketArcade","CloudBellGate"):
    raw=(root/"ExternalArt"/name/(name+".glb")).read_bytes()
    size=struct.unpack_from("<I",raw,12)[0];doc=json.loads(raw[20:20+size]);binary=raw[28+size:]
    textures=manifest[name]["textures"]
    if any(any(abs(w)>1.e-6 for w in m.get("weights",[])) for m in doc["meshes"]):
        raise ValueError(name+" has a precharged bind pose")
    for m in doc["materials"]:
        assert "metallicRoughnessTexture" in m["pbrMetallicRoughness"] and "baseColorTexture" in m["pbrMetallicRoughness"]
        assert "normalTexture" in m and "occlusionTexture" in m
    model=u.load_asset(manifest[name]["mesh"])
    slots=model.get_editor_property("materials" if isinstance(model,u.SkeletalMesh) else "static_materials")
    bound=set()
    properties=u.MaterialProperty
    for slot in slots:
        material=slot.material_interface
        lookup=u.MaterialEditingLibrary
        pending=[lookup.get_material_property_input_node(material,prop) for prop in
                 (properties.MP_BASE_COLOR,properties.MP_ROUGHNESS,properties.MP_METALLIC,properties.MP_NORMAL,
                  properties.MP_AMBIENT_OCCLUSION,properties.MP_EMISSIVE_COLOR)]
        visited=set()
        while pending:
            current=pending.pop()
            if not current or current in visited:continue
            visited.add(current)
            if isinstance(current,u.MaterialExpressionTextureSample):bound.add(current.texture.get_path_name())
            else:pending.extend(lookup.get_inputs_for_material_expression(material,current))
    if any(path not in bound for path in textures.values()):
        raise AssertionError((name,"texture exists but is disconnected",set(textures.values())-bound))
    dimensions={}
    for image in doc["images"]:
        view=doc["bufferViews"][image["bufferView"]];start=view.get("byteOffset",0)
        if binary[start:start+8]!=b"\x89PNG\r\n\x1a\n":raise ValueError(image["name"]+" is not a packed PNG")
        w,h=struct.unpack_from(">II",binary,start+16)
        texture=next((u.load_asset(path) for path in textures.values() if path.split(".")[-1]==image["name"]),None)
        if not texture:raise ValueError(image["name"])
        source=Path(texture.get_editor_property("asset_import_data").get_first_filename())
        expected=hashlib.sha256(binary[start:start+view["byteLength"]]).hexdigest()
        if not source.is_file() or hashlib.sha256(source.read_bytes()).hexdigest()!=expected:
            raise ValueError("Unreal texture source differs from the embedded image: "+image["name"])
        if texture.blueprint_get_size_x()!=w or texture.blueprint_get_size_y()!=h:raise ValueError("Texture downsized: "+image["name"])
        if image["name"].endswith("Normal"):
            assert texture.compression_settings==u.TextureCompressionSettings.TC_NORMALMAP and not texture.srgb
        if image["name"].endswith("BaseColor"):
            assert texture.srgb
            dest=root/"Saved/SourceArt/Decoded";dest.mkdir(parents=True,exist_ok=True)
            task=u.AssetExportTask();task.object=texture;task.filename=str(dest/(image["name"]+".png"))
            task.automated=True;task.prompt=False;task.replace_identical=True
            if not u.Exporter.run_asset_export_task(task):raise ValueError("Failed pixel readback for "+image["name"])
        dimensions[image["name"]]=[w,h]
    names=doc["meshes"][0].get("extras",{}).get("targetNames",[])
    u.log("PBR_IMPORT_PASS "+json.dumps(dict(hero=name,asset=model.get_path_name(),materials=len(slots),maps=dimensions,
                                            bounds_cm=str(model.get_bounds().box_extent) if isinstance(model,u.StaticMesh) else None,
                                            morphs=names,triangles=sum(doc["accessors"][p["indices"]]["count"]//3
                                            for m in doc["meshes"] for p in m["primitives"]))))
