"""Editable metre-scale assemblies for the North Bridge movement course."""
from pathlib import Path
from math import sin, cos, pi, tau
import sys
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bridge_modeling as b
from kinetic_finishes import finishes

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.unit_settings.system="METRIC"
assemblies={}
for name,(rgb,scan,metal,coat,glow) in finishes.items():
    b.finishes[name]=("#ffffff",scan,1,.5,metal,1,glow,0)
    mat=bpy.data.materials.new(name)
    b.materials[name]=mat
    mat.use_nodes=True
    graph=mat.node_tree
    bs=graph.nodes.get("Principled BSDF")
    bs.inputs["Metallic"].default_value=metal
    bs.inputs["Coat Weight"].default_value=coat
    if metal>.7:bs.inputs["Anisotropic"].default_value=.46
    def texture(suffix,ext,space):
        file=b.surfaces/scan/(scan+"_"+suffix+"."+ext)
        tex=graph.nodes.new("ShaderNodeTexImage")
        tex.image=bpy.data.images.load(str(file),check_existing=True)
        tex.image.colorspace_settings.name=space
        return tex.outputs["Color"]
    mix=graph.nodes.new("ShaderNodeMixRGB")
    mix.blend_type="MULTIPLY";mix.inputs[0].default_value=1
    mix.inputs[2].default_value=(*rgb,1)
    graph.links.new(texture("Diffuse","jpg","sRGB"),mix.inputs[1])
    graph.links.new(mix.outputs[0],bs.inputs["Base Color"])
    norm=graph.nodes.new("ShaderNodeNormalMap")
    graph.links.new(texture("nor_gl","png","Non-Color"),norm.inputs["Color"])
    graph.links.new(norm.outputs["Normal"],bs.inputs["Normal"])
    arm=graph.nodes.new("ShaderNodeSeparateColor")
    graph.links.new(texture("arm","png","Non-Color"),arm.inputs[0])
    graph.links.new(arm.outputs["Green"],bs.inputs["Roughness"])
    bs.inputs["Emission Color"].default_value=(*rgb,1)
    bs.inputs["Emission Strength"].default_value=glow

def begin(key):assemblies[key]=b.begin(key)
def plate(name,x0,x1,y0,y1,z0,z1,mat,cut=.025,bev=.007):
    return b.panel(name,b.clipped(x0,x1,y0,y1,cut),z0,z1,mat,bevel=bev)
def section(name,profile,x0,x1,material,bevel=.012):
    return b.panel(name,profile,x0,x1,material,"YZ",bevel)
def bolt(x,y,z,r=.031):
    return b.panel("Recessed hexagonal keeper",[(x+r*cos(i*tau/6),z+r*sin(i*tau/6)) for i in range(6)],
                   y-.008,y+.008,"BrushedNickel","XZ",.002)

# The usable face is local y=0. Its curled crown and rolled toe lie outside the contact band.
begin("InductionRunWall")
for i in range(5):
    x=-2.5+i
    rings=[]
    for j in range(17):
        t=j/16;z=-1.65+3.30*t
        face=-.018-.015*(abs(2*t-1)**3)
        rings.append([(x+.012,face-.16,z),(x+.986,face-.16,z),(x+.986,face,z),(x+.012,face,z)])
    b.loft("Cambered brushed running shell %02d"%i,rings,"InductionSteel",.012)
    for z in (-1.26,.94):
        for xx in (x+.12,x+.86):bolt(xx,-.010,z)
    section("Pressed hat-section backing rib", [(-.34,-1.49),(-.15,-1.49),(-.1,1.43),(-.25,1.38)],x+.46,x+.54,"BrushedNickel")
for z in (-.70,.52):
    for i in range(2):
        x=-2.5+i*2.5
        outline=[(x+.04,z-.045),(x+1.9,z-.045),(x+2.46,z+.078),(x+2.35,z+.11),(x+1.87,z+.029),(x+.04,z+.029)]
        b.panel("Recessed conductor housing",outline,-.022,-.008,"RunnerGrip","XZ",.005)
        b.panel("Directional electroluminescent lens",[(x+.09,z-.018),(x+1.91,z-.018),(x+2.35,z+.075),(x+1.89,z+.01),(x+.09,z+.01)],-.008,-.002,"MagnetGlass","XZ",.002)
for z in (-1.67,1.65):
    section("Rolled and hemmed edge channel",[(-.28,z-.10),(-.064,z-.10),(-.025,z-.035),(-.032,z+.055),(-.28,z+.055)],-2.50,2.50,"BrushedNickel")

begin("LacquerRunEaves")
for j in range(12):
    z=-1.55+j*.37
    plate("Rebated travelling board %02d"%j,-2.50,2.50,-.18,-.036,z,z+.354,"VermilionElm",.018,.009)
for x in (-2.22,0,2.22):
    plate("Mortised upright",x-.12,x+.12,-.35,-.15,-1.78,2.90,"HoneyElm")
    for j in range(3):
        width=.22+j*.13
        plate("Overlapping eaves bracket",x-width,x+width,-.44,-.08+j*.077,2.66+j*.13,2.79+j*.13,"VermilionElm")
    for z in (-1.12,.63):bolt(x,-.022,z,.043)
for z in (-.58,.48):
    for i in range(2):
        x=-2.5+2.5*i
        path=b.cubic((x+.07,-.019,z),(x+.7,-.019,z+.13),(x+1.52,-.019,z-.09),(x+2.40,-.019,z+.10),28)
        b.cord("Inlaid gilt wind current",path,.016,"WindInlay")
        b.cord("Split tail of wind motif",b.cubic((x+1.58,-.021,z+.003),(x+1.77,-.021,z+.025),(x+2.12,-.021,z+.21),(x+2.31,-.021,z+.17),15),.011,"GiltBronze")
plate("Continuous carved eaves beam",-2.5,2.5,-.43,.09,3.05,3.24,"HoneyElm")
for i in range(18):
    x=-2.5+(i+.5)*5/18
    section("Lapped bronze weather apron",[(-.50,3.32),(.13,3.22),(.15,3.17),(.12,3.15),(-.50,3.27)],x-.136,x+.136,"GiltBronze",.004)

for iron in (True,False):
    begin("InductionSlide" if iron else "SpringSlide")
    skin="RunnerGrip" if iron else "BridgeAshlar"
    edge="BrushedNickel" if iron else "HoneyElm"
    lamp="MagnetGlass" if iron else "WindInlay"
    plate("Underside load tray",-1.50,1.50,-2.24,2.24,-.24,-.055,edge,.06,.017)
    for j in range(3):
        for i in range(2):
            x=-1.499+i*1.50;y=-2.04+j*1.36
            plate("Keyed anti-slip slide bed",x+.004,x+1.495,y+.005,y+1.354,-.061,0,skin,.019,.005)
    for sign in (-1,1):
        y=2.14*sign
        plate("Protected runner edge",-1.50,1.50,y-.094,y+.094,-.064,.018,edge)
        plate("Directional inset strip",-.96,.91,y-.029,y+.029,.018,.024,lamp,.015,.003)
        for x in (-1.32,1.26):plate("Access latch",x-.04,x+.04,y-.043,y+.043,.018,.025,"GiltBronze",.016,.002)

begin("InductionRailBent")
outline=[(-1.75,-2.68),(-1.45,-2.68),(-1.39,-1.55),(-.88,-.82),(.08,-.39),(.23,-.28),(.20,-.12),(-.83,-.25),(-1.55,-.50),(-1.76,-.64)]
opening=[(-1.42,-1.18),(-1.25,-.88),(-.78,-.51),(-1.40,-.62)]
for x in (-.28,.28):
    b.panel("Pierced cantilever cheek",outline,x-.043,x+.043,"InductionSteel","YZ",.018,[opening])
for z in (-2.37,-1.68):
    plate("Cross-tie between pier cheeks",-.36,.36,-1.78,-1.43,z,z+.11,"BrushedNickel")
plate("Isolated rail bearing",-.42,.42,-.29,.25,-.24,-.07,"RunnerGrip")
for x in (-.31,.31):plate("Runner clamp",x-.06,x+.06,-.24,.23,-.09,.032,"BrushedNickel")


# Deep foundations make the isolated catch decks and wall runners read as parts of one bridge.
begin("SpringRunnerPier")
for i in range(12):
    top=-.54-i*1.5
    half=.47+.013*i
    plate("Dressed ashlar course %02d"%i,-half,half,-half,half,top-1.48,top,"BridgeAshlar",.064,.016)
for width,top,low in ((.85,0,-.16),(.75,-.16,-.31),(.62,-.31,-.43),(.55,-.43,-.54)):
    plate("Stepped abacus and carved throat",-width,width,-width,width,low,top,"BridgeAshlar",.085,.018)
for level in (-3.56,-9.56):
    plate("Projecting drip course",-.60,.60,-.60,.60,level,level+.105,"BridgeAshlar",.075,.011)

begin("InductionRunnerPier")
for sign in (-1,1):
    y=sign*.49
    for x in (-.32,.32):
        plate("Rolled stanchion flange",x-.07,x+.07,y-.10,y+.10,-16.3,-.21,"BrushedNickel",.015,.008)
    plate("Girder rolled web",-.32,.32,y-.038,y+.038,-16.3,-.21,"InductionSteel",.015,.008)
for i in range(10):
    z=-.23-i*1.6
    for x in (-.32,.32):
        direction=1 if i%2==0 else -1
        ay=-direction*.48;by=direction*.48
        section("Knee-braced web lattice",[(ay-.065,z-.12),(ay+.065,z-.12),(by+.065,z-1.52),(by-.065,z-1.52)],x-.036,x+.036,"BrushedNickel",.006)
    plate("Batten ring",-.39,.39,-.59,.59,z-.13,z,"InductionSteel",.09,.014)
plate("Pier head spreader shoe",-.7,.7,-.78,.78,-.21,0,"InductionSteel",.08,.017)

from bridge_stage_fittings import build as stage_fittings
stage_fittings(begin, plate, section)

out=b.project/"Saved/SourceArt/Kinetic";out.mkdir(parents=True,exist_ok=True)
for n,(key,coll) in enumerate(assemblies.items()):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in coll.objects:obj.select_set(True)
    bpy.context.view_layer.objects.active=next(iter(coll.objects))
    bpy.ops.export_scene.fbx(filepath=str(out/(key+".fbx")),use_selection=True,object_types={"MESH"},mesh_smooth_type="FACE",axis_forward="-Y",axis_up="Z",add_leaf_bones=False)
    for obj in coll.objects:obj.location+=Vector((0,n*6,0))
for im in bpy.data.images:
    if im.source=="FILE" and not im.packed_file:im.pack()
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(b.project/"ExternalArt/NorthBridge/KineticPathwork.blend"),compress=True)
print("KINETIC_ASSEMBLIES",[(k,len(c.objects)) for k,c in assemblies.items()],flush=True)
