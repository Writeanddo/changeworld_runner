"""Author and persist the Blueprint response graphs used by gameplay encounters."""
import unreal as u
world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
u.SystemLibrary.execute_console_command(world,"Realm.AuthorFeedback")
for actor in ["Spider","Hound","Lizard","Lion","Thorns","Valve","Jammer"]:
    bp=u.EditorAssetLibrary.load_asset("/Game/City/Blueprints/BP_"+actor)
    if not u.EditorAssetLibrary.save_loaded_asset(bp,False):
        raise RuntimeError("Could not save Blueprint "+actor)
