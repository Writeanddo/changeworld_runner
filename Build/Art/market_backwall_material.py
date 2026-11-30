"""Project the four signed shop interiors onto the rear walls behind the city's glazing."""
from pathlib import Path
import bpy


finishes = ("ChamberLantern", "InductionViolet", "NightAmber", "NightAmethyst", "NightIce", "NightLaminated")
project = Path(__file__).resolve().parents[2]


def shop_uv():
    name = "四间空店舱 · 世界坐标"
    group = bpy.data.node_groups.get(name)
    if group:
        return group
    group = bpy.data.node_groups.new(name, "ShaderNodeTree")
    group.interface.new_socket(name="UV", in_out="OUTPUT", socket_type="NodeSocketVector")
    nodes, links = group.nodes, group.links
    geom = nodes.new("ShaderNodeNewGeometry")
    geom.location = (-1300, 50)

    def split(output, x, y):
        node = nodes.new("ShaderNodeSeparateXYZ")
        node.location = (x, y)
        links.new(output, node.inputs[0])
        return node.outputs

    def math_node(op, a, b, x, y):
        node = nodes.new("ShaderNodeMath")
        node.operation = op
        node.location = (x, y)
        for socket, val in zip(node.inputs, (a, b)):
            if isinstance(val, (float, int)):
                socket.default_value = val
            else:
                links.new(val, socket)
        return node.outputs[0]

    p = split(geom.outputs["Position"], -1110, 220)
    n = split(geom.outputs["True Normal"], -1110, -120)
    nx = math_node("ABSOLUTE", n["X"], 0, -940, -50)
    ny = math_node("ABSOLUTE", n["Y"], 0, -940, -220)
    side = math_node("GREATER_THAN", nx, ny, -755, -100)
    ue_y = math_node("MULTIPLY", p["Y"], -1, -935, 190)
    mix = nodes.new("ShaderNodeMix"); mix.data_type = "FLOAT"; mix.location = (-565, 180)
    for inp, source in (("Factor", side), ("A", p["X"]), ("B", ue_y)):
        links.new(source, next(s for s in mix.inputs if s.name == inp and s.enabled))
    u = math_node("DIVIDE", next(s for s in mix.outputs if s.enabled), 5.55, -360, 200)
    v = math_node("DIVIDE", p["Z"], -3.27, -360, -140)
    cell_u = math_node("FLOOR", u, 0, -180, 170)
    cell_v = math_node("FLOOR", v, 0, -180, -70)
    hu = math_node("MULTIPLY", cell_u, 24.17, 0, 160)
    hv = math_node("MULTIPLY", cell_v, 77.61, 0, -50)
    cell = math_node("ADD", hu, hv, 170, 110)
    wave = math_node("SINE", cell, 0, 345, 110)
    noise = math_node("MULTIPLY", wave, 2761.2, 520, 110)
    variation = math_node("FRACT", noise, 0, 695, 110)
    four = math_node("MULTIPLY", variation, 4, 867, 110)
    k = math_node("FLOOR", four, 0, 1035, 110)
    col = math_node("MODULO", k, 2, 1200, 200)
    half = math_node("MULTIPLY", k, .5, 1200, -25)
    row = math_node("FLOOR", half, 0, 1370, -25)
    uv = []
    for coord, tile, y in ((u, col, 470), (v, row, -290)):
        interior = math_node("FRACT", coord, 0, 675, y)
        margin = math_node("MULTIPLY", interior, .95, 860, y)
        inset = math_node("ADD", margin, .025, 1035, y)
        quad = math_node("ADD", tile, inset, 1550, y)
        uv.append(math_node("MULTIPLY", quad, .5, 1720, y))
    up = math_node("SUBTRACT", 1, uv[1], 1890, -120)
    out = nodes.new("ShaderNodeCombineXYZ"); out.location = (2070, 140)
    links.new(uv[0], out.inputs["X"]); links.new(up, out.inputs["Y"])
    target = nodes.new("NodeGroupOutput"); target.location = (2250, 140)
    links.new(out.outputs[0], target.inputs["UV"])
    return group


def apply_glazing_finish(material):
    tree = material.node_tree
    tex = tree.nodes.new("ShaderNodeTexImage")
    tex.location = (-920, 720)
    tex.image = bpy.data.images.load(str(project / "ExternalArt/NorthBridge/MarketBackwalls.png"), check_existing=True)
    tex.image.pack()
    uv = tree.nodes.new("ShaderNodeGroup"); uv.node_tree = shop_uv(); uv.location = (-1160, 720)
    tree.links.new(uv.outputs["UV"], tex.inputs["Vector"])
    tint = tree.nodes.new("ShaderNodeMixRGB"); tint.blend_type = "MULTIPLY"; tint.location = (-650, 720)
    night = material.name.startswith("Night")
    tint.inputs[0].default_value = .87 if night else (.18 if material.name == "ChamberLantern" else .72)
    tree.links.new(tex.outputs["Color"], tint.inputs[1]); tint.inputs[2].default_value = material.diffuse_color
    bsdf = next(node for node in tree.nodes if node.type == "BSDF_PRINCIPLED")
    for slot in ("Base Color", "Emission Color"):
        tree.links.new(tint.outputs[0], bsdf.inputs[slot])
    bsdf.inputs["Emission Strength"].default_value = .67 if night else 1.16
