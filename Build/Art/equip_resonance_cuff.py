"""Make the approved Blender wrist assembly playable with its original rigid movement."""
from pathlib import Path
import json
import struct



project = Path(__file__).resolve().parents[2]
target = project / "Saved/SourceArt/Equipped"
target.mkdir(parents=True, exist_ok=True)


def equip_cuff():
    # The original GLB animates two assembly nodes. UE plays an AnimSequence on a skin.
    # Keep the original vertices, shading, embedded textures and animation samplers verbatim.
    raw = (project / "ExternalArt/ResonanceCuff/ResonanceCuff.glb").read_bytes()
    size = struct.unpack_from("<I", raw, 12)[0]
    gltf = json.loads(raw[20:20 + size])
    data = bytearray(raw[28 + size:28 + size + gltf["buffers"][0]["byteLength"]])
    nodes = gltf["nodes"]
    mesh_nodes = {i: n for i, n in enumerate(nodes) if "mesh" in n}
    bone_names = ["Wrist", "Crown", "Lip", "Crystal"]
    bone_by_parent = {"Crown slider | proximal": 1, "Lip slider | distal": 2}
    joint = {i: bone_by_parent.get(n["name"], 0) for n in nodes for i in n.get("children", [])}
    crystal = next(i for i, n in mesh_nodes.items() if n["name"].startswith("09  "))
    joint[crystal] = 3
    gem_primitive = gltf["meshes"][nodes[crystal]["mesh"]]["primitives"][0]
    gem_bounds = gltf["accessors"][gem_primitive["attributes"]["POSITION"]]
    centre = [(a + b) / 2 for a, b in zip(gem_bounds["min"], gem_bounds["max"])]

    def accessor(payload, component, shape, count, normalized=False):
        data.extend(bytes(-len(data) % 4))
        index = len(gltf["bufferViews"])
        gltf["bufferViews"].append({"buffer": 0, "byteOffset": len(data), "byteLength": len(payload)})
        data.extend(payload)
        item = {"bufferView": index, "componentType": component, "type": shape, "count": count}
        if normalized:
            item["normalized"] = True
        gltf["accessors"].append(item)
        return len(gltf["accessors"]) - 1

    primitives = []
    for i, n in mesh_nodes.items():
        if any(k in n for k in ("matrix", "scale", "rotation", "translation")):
            raise ValueError("Expected the authored rest pose at the wrist origin: " + n["name"])
        for primitive in gltf["meshes"][n["mesh"]]["primitives"]:
            attrs = primitive["attributes"]
            count = gltf["accessors"][attrs["POSITION"]]["count"]
            attrs["JOINTS_0"] = accessor(bytes((joint[i], 0, 0, 0)) * count, 5121, "VEC4", count)
            attrs["WEIGHTS_0"] = accessor(bytes((255, 0, 0, 0)) * count, 5121, "VEC4", count, True)
            primitives.append(primitive)
    inverse = []
    for bone in range(4):
        matrix = [float(i % 5 == 0) for i in range(16)]
        if bone == 3:
            matrix[12:15] = [-v for v in centre]
        inverse.extend(matrix)
    bind = accessor(struct.pack("<64f", *inverse), 5126, "MAT4", 4)
    for anim in gltf["animations"]:
        for channel in anim["channels"]:
            channel["target"]["node"] = bone_by_parent[nodes[channel["target"]["node"]]["name"]]
        anim["name"] = "RealmShiftReveal"
    gltf["nodes"] = [{"name": name} for name in bone_names]
    gltf["nodes"][0]["children"] = [1, 2, 3]
    gltf["nodes"][3]["translation"] = centre
    gltf["nodes"].append({"name": "ResonanceCuff", "mesh": 0, "skin": 0})
    gltf["skins"] = [{"name": "CuffMechanism", "skeleton": 0, "joints": [0, 1, 2, 3], "inverseBindMatrices": bind}]
    gltf["meshes"] = [{"name": "ResonanceCuff", "primitives": primitives}]
    gltf["scenes"] = [{"nodes": [0, 4]}]
    gltf["scene"] = 0
    gltf["buffers"][0]["byteLength"] = len(data)
    header = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    header += b" " * (-len(header) % 4)
    data.extend(bytes(-len(data) % 4))
    out = struct.pack("<4sII", b"glTF", 2, 28 + len(header) + len(data))
    out += struct.pack("<I4s", len(header), b"JSON") + header
    out += struct.pack("<I4s", len(data), b"BIN\0") + data
    (target / "ResonanceCuff.glb").write_bytes(out)
    print("EQUIPPED_CUFF", len(primitives), "material sections; optical centre (glTF metres)", centre)


equip_cuff()
