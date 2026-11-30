"""Read the placed visible game meshes for the two editable Blender layout scenes."""
import json
from pathlib import Path
import unreal as u

root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
path="/Game/Maps/NorthBridge"
if not u.get_editor_subsystem(u.LevelEditorSubsystem).load_level(path):raise RuntimeError(path)
layout=[]
def place(side,mesh,t):
    p=t.translation;q=t.rotation;s=t.scale3d
    layout.append({"side":side,"mesh":mesh.get_name(),"position_cm":[p.x,p.y,p.z],
                   "rotation_xyzw":[q.x,q.y,q.z,q.w],"scale":[s.x,s.y,s.z]})
for actor in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors():
    if actor.get_outermost().get_name()!=path:continue
    if isinstance(actor,u.RealmBatch):
        if "ProbeShell" in map(str,actor.tags):continue
        mesh=actor.pieces.static_mesh
        if not mesh:continue
        for i in range(actor.pieces.get_instance_count()):
            place(actor.side.name,mesh,actor.pieces.get_instance_transform(i,world_space=True))
    elif isinstance(actor,u.RealmNode):
        threat=actor.get_editor_property("detailed_threat")
        if threat:place(actor.side.name,threat,actor.body.get_world_transform())
        if actor.body.static_mesh:place(actor.side.name,actor.body.static_mesh,actor.body.get_world_transform())
(root/"Saved/SourceArt/NorthBridgeLayout.json").write_text(json.dumps(layout,indent=1)+"\n",encoding="utf-8")
u.log("BRIDGE_LAYOUT "+str(len(layout))+" "+str(sorted(set(row["mesh"] for row in layout))))
