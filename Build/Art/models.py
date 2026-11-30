"""Run inside the dedicated Blender MCP scene. Leave the user's open scenes untouched."""
from pathlib import Path
import sys, bpy, traceback
sys.path.insert(0,str(Path(__file__).parent))
import meshkit as w, workshop_organics, workshop_architecture, workshop_facilities, bridge_modules
def generate(names=None):
    if bpy.data.filepath or any(o.name not in ("Cube","Light","Camera") for o in bpy.context.scene.objects):
        raise RuntimeError("Open an empty workshop scene before generating")
    for o in list(bpy.context.scene.objects):bpy.data.objects.remove(o,do_unlink=True)
    makers={**workshop_organics.makers,**workshop_architecture.makers,**workshop_facilities.makers,**bridge_modules.makers}
    queue=iter(names or makers)
    def tick():
        name=next(queue,None)
        if name is None:return None
        try:
            w.begin(name);makers[name]();w.finish()
        except Exception:
            (w.out/(name+".error")).write_text(traceback.format_exc(),encoding="utf-8")
            if w.col and w.col.name in bpy.data.collections:
                for piece in list(w.col.objects):bpy.data.objects.remove(piece,do_unlink=True)
                bpy.data.collections.remove(w.col)
        return .16
    bpy.app.timers.register(tick,first_interval=.15)

