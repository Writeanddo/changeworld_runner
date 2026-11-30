import unreal as u
lib=u.EditorAssetLibrary
for p in lib.list_assets("/Game/City/Materials",True,False):
    m=lib.load_asset(p)
    if not m.get_editor_property("used_with_instanced_static_meshes"):
        m.set_editor_property("used_with_instanced_static_meshes",True);u.MaterialEditingLibrary.recompile_material(m);lib.save_loaded_asset(m)
u.log("REALM_MATERIALS_READY")
