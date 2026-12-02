"""Import the short first-person cues losslessly, without reauthoring a map or mesh."""
import json
import os
from pathlib import Path
import unreal as u

root = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())) / "Saved/SourceArt"
reels = ["ReelIron", "ReelSilk"]
names = reels if os.environ.get("REALM_IMPORT_REELS") else json.loads((root / "ContactClips.json").read_text(encoding="utf-8")) + reels
folder = "/Game/City/Audio"
tasks = []
for name in names:
    task = u.AssetImportTask()
    task.filename = str(root / (name + ".wav"))
    task.destination_path = folder
    task.automated = True
    task.replace_existing = True
    task.save = True
    tasks.append(task)
u.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
for name, task in zip(names, tasks):
    if not task.imported_object_paths:
        raise RuntimeError("Sound import failed for " + name)
    clip = u.EditorAssetLibrary.load_asset(folder + "/" + name)
    if name in reels:
        clip.set_editor_property("looping", True)
    clip.set_sound_asset_compression_type(u.SoundAssetCompressionType.PCM)
    clip.set_editor_property("loading_behavior", u.SoundWaveLoadingBehavior.FORCE_INLINE)
    if not u.EditorAssetLibrary.save_loaded_asset(clip, False):
        raise RuntimeError("Could not save " + name)
    u.log("CONTACT_WAVE " + name + " " + str(clip.duration) + " PCM inline")
