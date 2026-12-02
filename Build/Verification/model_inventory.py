"""Inventory the meshes actually placed in each shipped level, including instanced batches."""
from collections import Counter
from pathlib import Path
import json
import re
import unreal as u

project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
settings = (project / "Config/DefaultGame.ini").read_text(encoding="utf-8-sig")
maps = re.findall(r'^\+MapsToCook=\(FilePath="([^"]+)"\)', settings, re.M)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
report = {"levels": {}, "runtime_meshes": []}

def asset_name(asset):
    return asset.get_path_name().split(".", 1)[0]

for path in maps:
    if not levels.load_level(path):
        raise RuntimeError(f"Unable to read {path}")
    placed = []
    node_counts = Counter()
    for actor in actors.get_all_level_actors():
        if actor.get_outermost().get_name() != path:
            continue
        label = actor.get_actor_label()
        tags = set(map(str, actor.tags))
        side = actor.get_editor_property("side").name if isinstance(actor, (u.RealmBatch, u.RealmNode)) else ""
        if isinstance(actor, u.RealmNode):
            node_counts[actor.get_editor_property("kind").name] += 1
            # ThreatRig is created by BeginPlay. Its model is serialized on the node.
            threat = actor.get_editor_property("detailed_threat")
            if threat:
                placed.append({"actor": label, "role": "ThreatRig", "realm": side,
                               "mesh": asset_name(threat), "instances": 1, "collision_only": False,
                               "materials": [asset_name(slot.material_interface) if slot.material_interface else None
                                             for slot in threat.get_editor_property("materials")]})
        for cls in (u.StaticMeshComponent, u.SkeletalMeshComponent):
            for component in actor.get_components_by_class(cls):
                mesh = component.static_mesh if cls == u.StaticMeshComponent else component.get_skinned_asset()
                if not mesh:
                    continue
                count = component.get_instance_count() if isinstance(component, u.InstancedStaticMeshComponent) else 1
                placed.append({"actor": label, "role": component.get_name(), "realm": side,
                               "mesh": asset_name(mesh), "instances": count,
                               "collision_only": "ProbeShell" in tags,
                               "materials": [asset_name(m) if m else None for m in component.get_materials()]})
    report["levels"][path] = {"components": sorted(placed, key=lambda x: (x["actor"], x["role"])),
                              "interactions": dict(sorted(node_counts.items()))}
    u.log(f"MODEL_INVENTORY {path} {len(placed)} components, {sum(p['instances'] for p in placed)} placements")

for source in sorted((project / "Source/RealmShift").glob("*.cpp")):
    code = source.read_text(encoding="utf-8-sig")
    for match in re.finditer(r'LoadObject<U(?:Static|Skeletal)Mesh>\s*\(\s*nullptr,\s*TEXT\("([^"]+)"\)', code):
        report["runtime_meshes"].append({"source": source.name, "line": code.count("\n", 0, match.start()) + 1,
                                         "mesh": match.group(1).split(".", 1)[0]})
target = project / "验证/全场景模型重制/模型使用清单.json"
target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

