"""Compile the bridge workshop shaders and bind the model sections by authored slot name."""
from pathlib import Path
import re, unreal as u
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
src=root/"Saved"/"SourceArt"/"BridgeWorkshop"
lib=u.EditorAssetLibrary; ml=u.MaterialEditingLibrary; tools=u.AssetToolsHelpers.get_asset_tools()
mp=u.MaterialProperty
def get(path,cls,factory):
    name=path.rsplit("/",1)[1]
    return lib.load_asset(path) if lib.does_asset_exist(path) else tools.create_asset(name,path.rsplit("/",1)[0],cls,factory())
def import_files(files,folder):
    batch=[]
    for f in files:
        task=u.AssetImportTask();task.filename=str(f);task.destination_path="/Game/City/"+folder
        task.destination_name=f.stem;task.automated=True;task.replace_existing=True;task.save=True
        if f.suffix==".fbx":
            opt=u.FbxImportUI();opt.import_as_skeletal=False;opt.import_materials=False;opt.import_textures=False
            opt.static_mesh_import_data.combine_meshes=True;opt.static_mesh_import_data.auto_generate_collision=False
            task.options=opt
        batch.append(task)
    tools.import_asset_tasks(batch)
import_files(sorted(src.glob("*.png")),"Surfaces")
for name in ["T_SoftPoint","T_EdgeFeather"]:
    tex=lib.load_asset("/Game/City/Surfaces/"+name)
    tex.set_editor_property("compression_settings",u.TextureCompressionSettings.TC_EDITOR_ICON)
    tex.set_editor_property("mip_gen_settings",u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    tex.set_editor_property("never_stream",True);lib.save_loaded_asset(tex,False)
def material(name,blend=None,unlit=False,two=False):
    global m,idx
    m=get("/Game/City/Materials/M_"+name,u.Material,u.MaterialFactoryNew);ml.delete_all_material_expressions(m);idx=0
    m.set_editor_property("blend_mode",blend or u.BlendMode.BLEND_OPAQUE)
    m.set_editor_property("two_sided",two);m.set_editor_property("used_with_instanced_static_meshes",True)
    m.set_editor_property("shading_model",u.MaterialShadingModel.MSM_UNLIT if unlit else u.MaterialShadingModel.MSM_DEFAULT_LIT)
    return m
def node(cls):
    global idx
    idx+=1;return ml.create_material_expression(m,cls,(idx%5)*190-850,(idx//5)*150)
def scalar(v):
    e=node(u.MaterialExpressionConstant);e.set_editor_property("r",v);return e
def color(rgb):
    e=node(u.MaterialExpressionConstant3Vector);e.set_editor_property("constant",u.LinearColor(*rgb,1));return e
def param(name,v):
    e=node(u.MaterialExpressionScalarParameter);e.set_editor_property("parameter_name",name);e.set_editor_property("default_value",v);return e
def shader(src,inputs,dim):
    e=node(u.MaterialExpressionCustom);e.set_editor_property("code",src);e.set_editor_property("output_type",getattr(u.CustomMaterialOutputType,"CMOT_FLOAT"+str(dim)))
    names=[]
    for k,_,_ in inputs:
        n=u.CustomInput();n.set_editor_property("input_name",k);names.append(n)
    e.set_editor_property("inputs",names)
    for k,obj,pin in inputs:
        if not ml.connect_material_expressions(obj,pin,e,k):raise RuntimeError("Missing input "+k)
    return e
def link(e,prop,pin=""):
    if not ml.connect_material_property(e,pin,prop):raise RuntimeError(str(prop))
def save():
    ml.recompile_material(m);lib.save_loaded_asset(m,False)
def texture(name):
    t=node(u.MaterialExpressionTextureObject);t.set_editor_property("texture",lib.load_asset("/Game/City/Surfaces/"+name));return t
def base(name,rgb,metal,rough,emission=0):
    material(name)
    v=color(rgb)
    if name in ("Bough","RootBark"):
        v=shader("float ring=sin(P.x*.043+P.y*.061+sin(P.z*.012));return C*(.975+.025*ring);",
                 [("P",node(u.MaterialExpressionWorldPosition),""),("C",v,"")],3)
    elif name in ("GorgeStone","GorgeChalk","GorgeShade"):
        v=shader("""float elevation=P.z+.079*P.x+13*sin(P.x*.0037)+5*sin(P.y*.0082);
float bed=.5+.5*cos(elevation*.085+.31*sin(elevation*.047));
float ledge=smoothstep(.79,.98,bed);
float layer=.978+.028*sin(elevation*.032)-.069*ledge;
return C*layer+float3(.012,.014,.012)*smoothstep(.33,.74,bed);""",
                 [("P",node(u.MaterialExpressionWorldPosition),""),("C",v,"")],3)
    link(v,mp.MP_BASE_COLOR)
    glow=shader("return C*"+str(emission)+";",[("C",v,"")],3) if emission else scalar(0)
    link(glow,mp.MP_EMISSIVE_COLOR)
    link(scalar(metal),mp.MP_METALLIC)
    link(scalar(rough),mp.MP_ROUGHNESS)
    save()

for args in [
    ("BluedSteel",(.083,.109,.125),.12,.39),("MillSteel",(.16,.194,.21),.27,.41),
    ("FoundryStone",(.208,.235,.24),0,.75),("AntiqueGold",(.78,.48,.231),1,.33),
    ("CharcoalHide",(.052,.061,.068),0,.64),("Seam",(.20,.146,.092),0,.66),
    ("CutStone",(.335,.387,.367),0,.73),("LimeStone",(.494,.506,.431),0,.69),
    ("Tile",(.06,.134,.14),.05,.45),("Bough",(.236,.123,.065),0,.59),
    ("Vermilion",(.46,.084,.044),0,.63),("LeafShade",(.245,.052,.057),0,.73),
    ("LeafLight",(.68,.206,.061),0,.67),("GuideIce",(.13,.68,.76),0,.27,2.45),
    ("ArcWhite",(.54,.88,.92),0,.28,2.70),("LampGlass",(.25,.59,.66),0,.24,1.42),
    ("LampJade",(.62,.76,.45),0,.26,1.15),("SiltMoss",(.177,.219,.15),0,.85),
    ("HazardCoil",(.85,.175,.049),0,.31,1.25),("WindowGlass",(.32,.42,.45),.14,.32,.64),
    ("AmberPane",(.72,.46,.265),0,.31,1.48),("PumpGlass",(.115,.19,.212),.28,.24,.15),
    ("DarkCopper",(.44,.245,.153),.78,.38),("BasaltFlank",(.183,.239,.226),0,.72),
    ("GorgeStone",(.236,.287,.278),0,.79),("GorgeChalk",(.306,.342,.316),0,.76),
    ("GorgeShade",(.182,.232,.228),0,.82),("NorthStone",(.391,.425,.396),0,.72),
    ("RootBark",(.191,.098,.053),0,.67)
]:base(*args)

material("NorthWater",u.BlendMode.BLEND_TRANSLUCENT,two=True)
m.set_editor_property("translucency_lighting_mode",u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
p=node(u.MaterialExpressionWorldPosition);t=node(u.MaterialExpressionTime)
froth=shader("""float lane=.5+.5*sin(P.x*.16+sin(P.z*.015+T*2.8)+.72*sin(P.x*.39));
float tear=.5+.5*sin(P.z*.033+T*5.8+P.x*.12);
return saturate(.14+.62*pow(lane,2.2)+.20*lane*tear);""",[("P",p,""),("T",t,"")],1)
link(shader("return lerp(float3(.20,.47,.48),float3(.82,.86,.80),F);",[("F",froth,"")],3),mp.MP_BASE_COLOR)
link(shader("return float3(.035,.075,.07)+float3(.22,.27,.25)*F;",[("F",froth,"")],3),mp.MP_EMISSIVE_COLOR)
link(shader("return .36+.47*F;",[("F",froth,"")],1),mp.MP_OPACITY)
link(shader("float wave=sin(P.z*.020+T*4.7+P.x*.073);return float3(1.6*wave,1.2*sin(P.z*.037+T*6),0);",
           [("P",p,""),("T",t,"")],3),mp.MP_WORLD_POSITION_OFFSET)
link(scalar(.23),mp.MP_ROUGHNESS);link(scalar(0),mp.MP_METALLIC);save()

material("RaceWater")
p=node(u.MaterialExpressionWorldPosition);t=node(u.MaterialExpressionTime)
flow=shader("return .5+.5*sin(P.y*.055+.28*sin(P.x*.043-T*3)+.50*sin(P.y*.13+P.x*.039-T*2));",
            [("P",p,""),("T",t,"")],1)
link(shader("return lerp(float3(.046,.12,.117),float3(.086,.206,.178),F);",[("F",flow,"")],3),mp.MP_BASE_COLOR)
link(shader("return .10+.12*F;",[("F",flow,"")],1),mp.MP_ROUGHNESS)
link(shader("float a=.031*sin(P.y*.11+F*2.2);return normalize(float3(a,F*.053-.024,1));",[("F",flow,""),("P",p,"")],3),mp.MP_NORMAL)
link(scalar(0),mp.MP_EMISSIVE_COLOR);save()

for name,pigment,transmission in [
    ("MapleLeafSun",(.69,.185,.045),(.94,.36,.09)),
    ("MapleLeafCopper",(.48,.085,.035),(.86,.23,.06)),
    ("MapleLeafShade",(.297,.048,.054),(.59,.14,.082))]:
    material(name,two=True)
    m.set_editor_property("shading_model",u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    link(color(pigment),mp.MP_BASE_COLOR)
    link(color(transmission),mp.MP_SUBSURFACE_COLOR)
    link(color((.036,.0055,.004)),mp.MP_EMISSIVE_COLOR)
    link(scalar(.70),mp.MP_ROUGHNESS)
    link(scalar(.42),mp.MP_OPACITY)
    save()

material("MapleSpray",u.BlendMode.BLEND_MASKED,two=True)
spray=node(u.MaterialExpressionTextureSample);spray.set_editor_property("texture",lib.load_asset("/Game/City/Surfaces/T_MapleSpray"))
m.set_editor_property("opacity_mask_clip_value",.32)
link(spray,mp.MP_OPACITY_MASK,"A")
tint=shader("float sun=saturate(.48+N.z*.28+sin(P.z*.014+P.x*.005)*.37);return lerp(C*float3(.43,.35,.64)+float3(.029,.008,.023),C*float3(1.21,1.02,.72)+float3(.12,.040,.004),sun);",[("C",spray,"RGB"),("N",node(u.MaterialExpressionVertexNormalWS),""),("P",node(u.MaterialExpressionWorldPosition),"")],3)
link(tint,mp.MP_BASE_COLOR)
link(shader("return C*.43;",[("C",tint,"")],3),mp.MP_EMISSIVE_COLOR);link(scalar(.77),mp.MP_ROUGHNESS);save()
for name,texname,metal,rough,ambient in [("PumpBay","T_PumpBay",.34,.48,.55),("CarvedElm","T_ElmFace",.06,.58,.41),("CloudFrieze","T_ElmFrieze",.13,.54,.43),("RiverRelief","T_RiverCarving",.02,.74,.39)]:
    material(name,two=True)
    sample=node(u.MaterialExpressionTextureSample);sample.set_editor_property("texture",lib.load_asset("/Game/City/Surfaces/"+texname))
    link(sample,mp.MP_BASE_COLOR,"RGB")
    link(shader("return C*"+str(ambient)+";",[("C",sample,"RGB")],3),mp.MP_EMISSIVE_COLOR)
    link(scalar(metal),mp.MP_METALLIC);link(scalar(rough),mp.MP_ROUGHNESS);save()
material("Karst")
stone=shader("float3 n=abs(N);float2 uv=n.z>.74?P.xy/480:(n.x>n.y?P.yz:P.xz)/float2(570,830);float3 c=Texture2DSample(Rock,RockSampler,uv).rgb;float lum=dot(c,float3(.25,.65,.10));float3 chalk=c*float3(.90,.93,.92)+float3(.047,.058,.057);return lerp(chalk,float3(.16,.188,.10),saturate((n.z-.61)*2.6));",[("Rock",texture("T_Karst"),""),("P",node(u.MaterialExpressionWorldPosition),""),("N",node(u.MaterialExpressionPixelNormalWS),"")],3)
link(stone,mp.MP_BASE_COLOR);link(shader("return C*.28;",[("C",stone,"")],3),mp.MP_EMISSIVE_COLOR);link(scalar(.82),mp.MP_ROUGHNESS);save()
material("WetDeck")
world=node(u.MaterialExpressionWorldPosition)
time=node(u.MaterialExpressionTime)
wet=shader("""float2 p=P.xy*.008;float2 i=floor(p),f=frac(p);f=f*f*(3-2*f);
float4 n=frac(sin(dot(i,float2(23.43,73.37))+float4(0,23.43,73.37,96.8))*17371.1);
return smoothstep(.2,.76,lerp(lerp(n.x,n.y,f.x),lerp(n.z,n.w,f.x),f.y));""",[("P",world,"")],1)
link(shader("return lerp(float3(.16,.185,.197),float3(.085,.114,.127),W);",[("W",wet,"")],3),mp.MP_BASE_COLOR)
link(shader("return lerp(.62,.03,W);",[("W",wet,"")],1),mp.MP_METALLIC)
link(shader("return lerp(.41,.085,W);",[("W",wet,"")],1),mp.MP_ROUGHNESS)
normal=shader("""float2 tile=floor(P.xy/48);float seed=frac(sin(dot(tile,float2(12.989,78.23)))*437.54);
float2 q=frac(P.xy/48)-float2(.20+.57*seed,.22+.53*frac(seed*15.1));float d=length(q),age=frac(T*.67+seed);
float slope=cos((d-age*.57)*68)*exp(-abs(d-age*.57)*22)*(1-age)*.047*W;
return normalize(float3(q/max(d,.002)*slope,1));""",[("P",world,""),("T",time,""),("W",wet,"")],3)
link(normal,mp.MP_NORMAL)
link(scalar(0),mp.MP_EMISSIVE_COLOR)
save()

material("Signal",u.BlendMode.BLEND_TRANSLUCENT)
m.set_editor_property("translucency_lighting_mode",u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
m.set_editor_property("refraction_method",u.RefractionMode.RM_INDEX_OF_REFRACTION)
link(color((.067,.088,.10)),mp.MP_BASE_COLOR)
link(scalar(.105),mp.MP_ROUGHNESS)
link(scalar(.68),mp.MP_SPECULAR)
local=node(u.MaterialExpressionTransformPosition)
space=u.MaterialPositionTransformSource
local.set_editor_property("transform_source_type",space.TRANSFORMPOSSOURCE_WORLD)
local.set_editor_property("transform_type",space.TRANSFORMPOSSOURCE_LOCAL)
if not ml.connect_material_expressions(node(u.MaterialExpressionWorldPosition),"",local,""):raise RuntimeError("Missing crystal coordinates")
tint=node(u.MaterialExpressionVectorParameter);tint.set_editor_property("parameter_name","Tint");tint.set_editor_property("default_value",u.LinearColor(.43,.89,.62,1))
crystal=shader("""
float face=saturate(dot(normalize(N),normalize(float3(-.35,-.46,.82)))*.46+.54);
float z=P.z;float vein=pow(.5+.5*cos(z*5.9+T*8.2+.75*sin(P.x*1.6+P.y*.83)),5);
float3 normal=normalize(N),view=normalize(V);
float fresnel=pow(1-saturate(abs(dot(normal,view))),3);
float glint=pow(saturate(dot(reflect(-view,normal),normalize(float3(-.30,-.46,.835)))),12);
float depth=saturate(.54+.165*z+.14*sin(P.x*1.55+P.y*.91));
float inclusion=1-smoothstep(.012,.11,abs(P.y*.80+P.x*.53+P.z*.44-.16+.13*sin(P.x*2.7)));
float heart=saturate(.54*face+.42*depth);
float3 calm=lerp(float3(.009,.037,.046),C,heart*.61)*(.28+.58*face)+C*(.34*inclusion+.35*fresnel);
float3 air=lerp(float3(.065,.022,.008),float3(.41,.122,.009),face)+vein*float3(.89,.38,.065);
float seal=max(fresnel,.80*(1-smoothstep(.055,.22,abs(z-.27))));
float jitter=step(.82,frac(sin(floor(T*22)+floor(z*9)*14.17)*347.9));
float3 locked=float3(.16,.012,.025)+float3(1.02,.052,.037)*seal*(.89+.19*sin(T*11))+jitter*float3(.45,.09,.073)*Jam;
float3 rgb=State<.5?calm:(State<1.5?air:locked);
return rgb*(.14+.86*Awake)+float3(.53,.82,.95)*glint;
""",[("C",tint,""),("State",param("State",0),""),("Jam",param("Interference",0),""),("Awake",param("Awake",1),""),("P",local,""),("N",node(u.MaterialExpressionVertexNormalWS),""),("V",node(u.MaterialExpressionCameraVectorWS),""),("T",node(u.MaterialExpressionTime),"")],3)
link(crystal,mp.MP_EMISSIVE_COLOR)
edge=node(u.MaterialExpressionFresnel)
link(shader("return .39+.39*E;",[("E",edge,"")],1),mp.MP_OPACITY)
link(scalar(1.125),mp.MP_REFRACTION);save()

material("ThroatGlass",u.BlendMode.BLEND_TRANSLUCENT,two=True)
m.set_editor_property("translucency_lighting_mode",u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
link(color((.31,.018,.026)),mp.MP_BASE_COLOR)
link(scalar(.62),mp.MP_OPACITY)
link(scalar(.38),mp.MP_ROUGHNESS)
link(shader("float fold=.5+.5*sin(P.x*.29+P.y*.18);return float3(.57,.020,.012)*(.38+.47*fold+.09*sin(T*3.2));",
            [("P",node(u.MaterialExpressionWorldPosition),""),("T",node(u.MaterialExpressionTime),"")],3),mp.MP_EMISSIVE_COLOR)
save()
for name,rgb,alpha in [("RainSilk",(.42,.59,.72),.38),("WindGlass",(.49,.84,.72),.31),("FallingWater",(.58,.73,.72),.56),("ValleyMist",(.70,.67,.56),.33)]:
    material(name,u.BlendMode.BLEND_TRANSLUCENT,True,True)
    link(color(rgb),mp.MP_EMISSIVE_COLOR)
    if name=="RainSilk":
        v=shader("return .41*pow(saturate(1-abs(U.x*2-1)),.7)*sin(saturate(U.y)*3.14159);",[("U",node(u.MaterialExpressionTextureCoordinate),"")],1)
    elif name in ["FallingWater","ValleyMist"]:
        v=shader("float fade=pow(saturate(sin(U.x*3.14159)*sin(U.y*3.14159)),.65);return fade*("+str(alpha)+")*(.77+.23*sin(P.y*.022+P.x*.011+sin(P.z*.016+T*2.2)));",[("U",node(u.MaterialExpressionTextureCoordinate),""),("T",node(u.MaterialExpressionTime),""),("P",node(u.MaterialExpressionWorldPosition),"")],1)
    else:v=scalar(alpha)
    link(v,mp.MP_OPACITY)
    if name=="WindGlass":link(scalar(1.024),mp.MP_REFRACTION)
    save()
u.log("BRIDGE_SURFACES_READY")
