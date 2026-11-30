"""Build the engine finishes from the original 2K maps and import the two cities' Blender meshes."""
import sys
import re
from pathlib import Path
import unreal as u

project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0,str(project/"Build/Art"))
from northbridge_palette import finishes,linear_rgb

lib=u.EditorAssetLibrary
ml=u.MaterialEditingLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
base="/Game/City/ExternalArt/NorthBridge"
texdir=base+"/Surfaces";matdir=base+"/Materials";meshdir="/Game/City/Workshop"
props=u.MaterialProperty


def import_task(path,folder,options=None):
    t=u.AssetImportTask();t.filename=str(path);t.destination_path=folder
    t.automated=True;t.save=True;t.replace_existing=True
    if options:t.options=options
    return t


maps=list((project/"ExternalArt/Surfaces").glob("*/*"))
textures=[f for f in maps if f.suffix in (".png",".jpg")]
textures.append(project/"ExternalArt/NorthBridge/MarketBackwalls.png")
tasks=[import_task(f,texdir) for f in textures if not lib.does_asset_exist(texdir+"/"+f.stem)]
if tasks:tools.import_asset_tasks(tasks)
for f in textures:
    t=lib.load_asset(texdir+"/"+f.stem)
    normal="_nor_gl" in f.stem
    mask=f.stem.endswith("_arm")
    if normal or mask:
        t.set_editor_property("srgb",False)
        t.set_editor_property("compression_settings",u.TextureCompressionSettings.TC_NORMALMAP if normal else u.TextureCompressionSettings.TC_MASKS)
        if normal:t.set_editor_property("flip_green_channel",True)
        lib.save_loaded_asset(t,True)


def build_material(name,recipe):
    code,scan,strength,rough,metal,relief,glow,transmit=recipe
    path=matdir+"/M_"+name
    m=lib.load_asset(path) if lib.does_asset_exist(path) else tools.create_asset("M_"+name,matdir,u.Material,u.MaterialFactoryNew())
    ml.delete_all_material_expressions(m)
    transparent=name in ("DichroicGlass","MineralSpring","SpringSpume","ProjectorRay")
    m.set_editor_property("used_with_instanced_static_meshes",True)
    m.set_editor_property("two_sided",name in ("MineralSpring","SpringSpume","MapleCarmine","MapleVermilion","MapleSun",
                                              "JadeRoofTile","UmberEaves","GlassAqua","GlassViolet","TransitMagenta","AmberGlass","ProjectorRay","NoticeAmber",
                                              "ChamberLantern","InductionViolet","PineShade","PineNeedles","PineTips"))
    m.set_editor_property("blend_mode",u.BlendMode.BLEND_TRANSLUCENT if transparent else u.BlendMode.BLEND_OPAQUE)
    if transparent:
        m.set_editor_property("translucency_lighting_mode",u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
        m.set_editor_property("refraction_method",u.RefractionMode.RM_INDEX_OF_REFRACTION)
    def expr(cls,x,y):
        return ml.create_material_expression(m,cls,x,y)
    def const(val,x,y):
        e=expr(u.MaterialExpressionConstant,x,y);e.r=val;return e
    def connect(node,prop,pin=""):
        if not ml.connect_material_property(node,pin,prop):
            raise RuntimeError(name+" could not connect "+str(prop))
    def custom(code,inputs,dimension,x,y):
        e=expr(u.MaterialExpressionCustom,x,y)
        e.set_editor_property("code",code)
        e.set_editor_property("output_type",getattr(u.CustomMaterialOutputType,"CMOT_FLOAT"+str(dimension)))
        names=[]
        for label,_,_ in inputs:
            p=u.CustomInput();p.set_editor_property("input_name",label);names.append(p)
        e.set_editor_property("inputs",names)
        for label,n,pin in inputs:
            if not ml.connect_material_expressions(n,pin,e,label):raise RuntimeError(label)
        return e
    rgb=expr(u.MaterialExpressionConstant3Vector,-760,0)
    rgb.constant=u.LinearColor(*linear_rgb(code),1)
    if scan:
        def sample(suffix,typ,y):
            tex=expr(u.MaterialExpressionTextureSample,-760,y)
            tex.texture=lib.load_asset(texdir+"/"+scan+suffix)
            tex.sampler_type=typ
            return tex
        types=u.MaterialSamplerType
        col=sample("_Diffuse",types.SAMPLERTYPE_COLOR,150);arm=sample("_arm",types.SAMPLERTYPE_MASKS,420)
        normal=sample("_nor_gl",types.SAMPLERTYPE_NORMAL,680)
        grading=("g=saturate((g-.115)/.515);float3 shadow=float3(.94,.94,1.08),sun=float3(1.05,.96,.88);"
                 if scan in ("sandstone_cracks","marble_rock_02","rock_face_03") else "float3 shadow=1,sun=1;")
        if scan=="wood_planks_dirt":
            grading="g=saturate((g-.052)/.18);float3 shadow=float3(.76,.68,.70),sun=float3(1.20,1.10,.97);"
        tone=custom("float g=dot(C,float3(.2126,.7152,.0722));"+grading+
                    f"return Tint*lerp(shadow*{1-.83*strength},sun*{1+.84*strength},g);",
                    [("C",col,"RGB"),("Tint",rgb,"")],3,-220,40)
        connect(tone,props.MP_BASE_COLOR)
        connect(custom(f"return lerp({max(.08,rough-.16)},{min(.98,rough+.11)},V);",
                       [("V",arm,"G")],1,-220,260),props.MP_ROUGHNESS)
        connect(arm,props.MP_AMBIENT_OCCLUSION,"R")
        connect(custom(f"return normalize(float3(N.xy*{relief},max(.05,N.z)));",
                       [("N",normal,"RGB")],3,-220,610),props.MP_NORMAL)
        if name=="RunnerGraphite":
            pos=expr(u.MaterialExpressionWorldPosition,-1160,890)
            weather=custom("float w=sin(P.x*.024+sin(P.y*.031))+.59*cos(P.y*.035-P.x*.005)"
                           "+.31*sin(P.x*.061+P.y*.037);return smoothstep(.29,.67,w+.40*(.5-R));",
                           [("P",pos,""),("R",arm,"G")],1,-650,850)
            connect(custom("return lerp(.34+.16*R,.06+.025*R,W);",
                           [("R",arm,"G"),("W",weather,"")],1,-205,770),props.MP_ROUGHNESS)
            connect(custom("return C*(1-.35*W);",[("C",tone,""),("W",weather,"")],3,-200,48),props.MP_BASE_COLOR)
            connect(custom("return normalize(float3(N.xy*(.65-.48*W),max(.04,N.z)));",
                           [("N",normal,"RGB"),("W",weather,"")],3,-180,915),props.MP_NORMAL)
        if name in ("KarstStratum","CliffChalk"):
            wp=expr(u.MaterialExpressionWorldPosition,-1520,20)
            wn=custom("return normalize(Parameters.TangentToWorld[2]);",[],3,-1520,120)
            def tex_object(suffix,sampler,y):
                obj=expr(u.MaterialExpressionTextureObject,-1520,y)
                obj.texture=lib.load_asset(texdir+"/"+scan+suffix);obj.sampler_type=sampler
                return obj
            shared=[("P",wp,""),("W",wn,"")]
            axes="float3 w=pow(abs(normalize(W)),4);w/=max(dot(w,float3(1,1,1)),.0001);float3 p=P/255.;"
            mix_axes=("float3 a=Texture2DSample(Tex,TexSampler,p.yz).rgb;"
                      "float3 b=Texture2DSample(Tex,TexSampler,p.xz).rgb;"
                      "float3 c=Texture2DSample(Tex,TexSampler,p.xy).rgb;float3 v=a*w.x+b*w.y+c*w.z;")
            pigment=tex_object("_Diffuse",types.SAMPLERTYPE_COLOR,245)
            weather=tex_object("_arm",types.SAMPLERTYPE_MASKS,440)
            relief_tex=tex_object("_nor_gl",types.SAMPLERTYPE_NORMAL,610)
            mineral=custom(axes+mix_axes+
                "float g=dot(v,float3(.2126,.7152,.0722));float mass=Texture2DSample(Tex,TexSampler,p.xz*.105).g;"
                "float lenses=Texture2DSample(Tex,TexSampler,float2(p.x*.14+p.y*.087,p.z*.32)).r;"
                "float bed=.5+.5*sin(p.z*3.1+p.x*.29+p.y*.22+5*lenses);"
                "float seam=smoothstep(.88,.99,bed)*smoothstep(.09,.35,lenses);"
                "float f=saturate((g-.055)/.47);float3 mineral=Tint*lerp(float3(.33,.43,.53),float3(1.37,1.27,1.11),f);"
                "mineral*=lerp(.61,1.32,saturate(2.3*mass))*(1-.32*seam);"
                "float moss=smoothstep(.38,.86,W.z)*smoothstep(.12,.41,lenses+.32*g-.063*sin(p.x));"
                "return lerp(mineral,mineral*float3(.44,.76,.46),moss*.72);",
                shared+[("Tex",pigment,""),("Tint",rgb,"")],3,-450,810)
            connect(mineral,props.MP_BASE_COLOR)
            weathered=custom(axes+mix_axes+"return v;",shared+[("Tex",weather,"")],3,-450,1000)
            connect(custom("return saturate(.56+.40*M.g);",[("M",weathered,"")],1,-160,975),props.MP_ROUGHNESS)
            connect(custom("return M.r;",[("M",weathered,"")],1,-160,1060),props.MP_AMBIENT_OCCLUSION)
            der=custom(axes+
                "float2 x=Texture2DSample(Tex,TexSampler,p.yz).rg*2-1;"
                "float2 y=Texture2DSample(Tex,TexSampler,p.xz).rg*2-1;"
                "float2 z=Texture2DSample(Tex,TexSampler,p.xy).rg*2-1;"
                "float3 n=normalize(W);float3 d=w.x*float3(0,x.x,x.y)+w.y*float3(y.x,0,y.y)+w.z*float3(z.x,z.y,0);"
                "return normalize(n+.64*(d-n*dot(n,d)));",shared+[("Tex",relief_tex,"")],3,-480,1240)
            m.set_editor_property("tangent_space_normal",False)
            connect(der,props.MP_NORMAL)
    else:
        connect(rgb,props.MP_BASE_COLOR);connect(const(rough,-220,200),props.MP_ROUGHNESS)
    connect(const(metal,-220,380),props.MP_METALLIC)
    if glow:
        connect(custom(f"return Tint*{glow};",[("Tint",rgb,"")],3,-220,-160),props.MP_EMISSIVE_COLOR)
    if name in ("NoticeAmber","ProjectorRay"):
        pos=expr(u.MaterialExpressionWorldPosition,-850,-340);tick=expr(u.MaterialExpressionTime,-850,-500)
        if name=="NoticeAmber":
            m.set_editor_property("shading_model",u.MaterialShadingModel.MSM_UNLIT)
            light=expr(u.MaterialExpressionConstant3Vector,-170,-350)
            light.constant=u.LinearColor(4.7,1.83,.49,1);connect(light,props.MP_EMISSIVE_COLOR)
        else:
            connect(custom("float n=.5+.5*sin(P.z*.094+P.y*.15-T*.81);return .013+.026*n;",
                           [("P",pos,""),("T",tick,"")],1,-170,-370),props.MP_OPACITY)
    if name=="ThermalPulse":
        phase=expr(u.MaterialExpressionScalarParameter,-780,-320)
        phase.set_editor_property("parameter_name","ThermalCharge");phase.set_editor_property("default_value",.4)
        connect(custom("return C*(.34+4.5*S);",[("C",rgb,""),("S",phase,"")],3,-160,-315),props.MP_EMISSIVE_COLOR)
    if name in ("ChamberLantern","InductionViolet"):
        pos=expr(u.MaterialExpressionWorldPosition,-820,-320)
        emission=custom("float s=(P.x+P.y)*.004;float2 u=float2(s,P.z*.0083);float2 bay=floor(u);"
                        "float2 xy=frac(u);float rack=frac(sin(dot(bay,float2(11.23,31.73)))*7291.3);"
                        "float frame=smoothstep(.025,.049,min(xy.x,1-xy.x))*smoothstep(.045,.085,min(xy.y,1-xy.y));"
                        "float slat=pow(.5+.5*cos(P.z*.16+sin(s*.75)),13);"
                        "float contact=smoothstep(.28,.39,xy.x)*smoothstep(.73,.67,xy.x)*smoothstep(.84,.87,xy.y);"
                        "float l=.46+.54*cos(P.z*.029+sin((P.x-P.y)*.003));"
                        "return C*(.10+frame*(.32+.52*max(0,l)+.49*rack)+slat*.24*frame)+float3(.15,.42,.51)*contact;",
                        [("P",pos,""),("C",rgb,"")],3,-180,-315)
        connect(emission,props.MP_EMISSIVE_COLOR)
    if name=="DichroicGlass":
        fres=expr(u.MaterialExpressionFresnel,-760,-310)
        connect(custom("return .095+.33*F;",[("F",fres,"")],1,-220,-270),props.MP_OPACITY)
        connect(custom("return lerp(float3(.012,.032,.046),float3(.093,.023,.087),F)*.65;",
                       [("F",fres,"")],3,-220,-420),props.MP_EMISSIVE_COLOR)
        connect(const(1.035,-220,-560),props.MP_REFRACTION)
    if name in ("NightAmber","NightAmethyst","NightIce","NightLaminated"):
        pos=expr(u.MaterialExpressionWorldPosition,-820,-420)
        mask=custom("float2 p=float2((P.x+P.y*.63)*.0062,P.z*.0083);float2 k=frac(p);"
                    "float rnd=frac(sin(dot(floor(p),float2(23.13,4.71)))*1246.13);"
                    "float frame=smoothstep(.045,.10,min(k.x,1-k.x))*smoothstep(.045,.12,min(k.y,1-k.y));"
                    "float b=.59+.41*cos((P.x+P.y)*.079-P.z*.015);"
                    "return Tint*(.09+frame*(.26+.78*rnd+.41*b))*.83;",
                    [("P",pos,""),("Tint",rgb,"")],3,-220,-515)
        connect(mask,props.MP_EMISSIVE_COLOR)
    if name in ("ChamberLantern","InductionViolet","NightAmber","NightAmethyst","NightIce","NightLaminated"):
        # The observer looks past a distinct front glazing surface and steel reveals. A
        # registered finish only occupies the recessed rear wall of each unstaffed booth.
        pos=expr(u.MaterialExpressionWorldPosition,-1390,-680)
        wn=custom("return normalize(Parameters.TangentToWorld[2]);",[],3,-1390,-785)
        mapping=custom("float h=abs(N.x)>abs(N.y)?P.y:P.x;float2 uv=float2(h/555.,-P.z/327.);"
                       "float2 cell=floor(uv);float rnd=frac(sin(dot(cell,float2(24.17,77.61)))*2761.2);"
                       "float k=floor(rnd*4);float2 box=float2(fmod(k,2),floor(k/2));"
                       "return (box+.025+.95*frac(uv))*.5;",[("P",pos,""),("N",wn,"")],2,-1150,-720)
        wall=expr(u.MaterialExpressionTextureSample,-865,-710);wall.texture=lib.load_asset(texdir+"/MarketBackwalls")
        wall.sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR
        if not ml.connect_material_expressions(mapping,"",wall,"UVs"):raise RuntimeError("Market facade mapping")
        inputs=[("Wall",wall,"RGB"),("C",rgb,""),("P",pos,"")]
        night=name.startswith("Night")
        detail=("float lum=dot(Wall,float3(.25,.6,.15));float3 paint=C*(.09+lum*1.19)+Wall*.086;"
                if night else "float lum=dot(Wall,float3(.25,.6,.15));float3 paint=.69*Wall+.19*C*lum;"
                if name=="ChamberLantern" else "float lum=dot(Wall,float3(.25,.6,.15));float3 paint=.21*Wall+C*lum*.80;")
        connect(custom(detail+"return paint;",inputs,3,-490,-690),props.MP_BASE_COLOR)
        light=("float d=frac(sin(dot(floor(float2((P.x+P.y)/505.,P.z/327.)),float2(72.43,15.21)))*2381.1);"
               "float power=d>.63?1.18:(d>.29?.34:.045);return paint*(.055+power*(.22+2.85*lum));"
               if night else "return paint*(.30+1.75*lum);")
        connect(custom(detail+light,inputs,3,-440,-885),props.MP_EMISSIVE_COLOR)
    if name=="WindowPaper":
        pos=expr(u.MaterialExpressionWorldPosition,-820,-330)
        paper=custom("float a=sin(P.z*8.7+sin(P.x*.43+P.y*.51));float f=sin((P.y+P.x)*6.1+sin(P.z*.57));"
                     "return C*(.83+.075*a+.045*f);",[("P",pos,""),("C",rgb,"")],3,-270,-340)
        connect(paper,props.MP_BASE_COLOR)
    if name=="TransitPrism":
        pos=expr(u.MaterialExpressionWorldPosition,-800,350);fr=expr(u.MaterialExpressionFresnel,-800,590)
        light=custom("float s=P.x*.006+P.y*.011+P.z*.021;float q=.5+.5*sin(s+1.3*sin(P.x*.008-P.z*.009));"
                     "float cell=pow(.5+.5*cos(P.x*.059+P.y*.052+P.z*.018),18);"
                     "float etch=pow(.5+.5*cos(P.z*.20+sin(P.x*.03)),13);"
                     "float3 c=lerp(float3(.66,.028,.24),float3(.018,.52,.67),smoothstep(.34,.81,q));"
                     "return c*(.38+.82*F+1.07*cell+.21*etch);",[("P",pos,""),("F",fr,"")],3,-170,-280)
        connect(light,props.MP_EMISSIVE_COLOR)
    if name in ("MineralSpring","SpringSpume"):
        position=expr(u.MaterialExpressionWorldPosition,-790,-380);clock=expr(u.MaterialExpressionTime,-790,-580)
        surf=custom("float a=P.z*.025-T*3.4+sin(P.x*.009+P.y*.014+P.z*.004);"
                    "float f=.5+.5*sin(a);float crest=pow(f,7);return saturate(.21+.29*f+.23*crest);",
                    [("P",position,""),("T",clock,"")],1,-200,-500)
        connect(surf,props.MP_OPACITY)
        connect(custom("return C*(.13+.58*R);",[("C",rgb,""),("R",surf,"")],3,-160,-630),props.MP_EMISSIVE_COLOR)
        connect(const(1.023,-210,-820),props.MP_REFRACTION)
    ml.recompile_material(m)
    lib.save_loaded_asset(m,False)
    return m


palette={name:build_material(name,recipe) for name,recipe in finishes.items()}
fbxs=sorted((project/"Saved/SourceArt/NorthBridge").glob("*.fbx"))
if not fbxs:raise ValueError("No north bridge Blender exports")
tasks=[]
for f in fbxs:
    disk=project/"Content/City/Workshop"/(f.stem+".uasset")
    if disk.is_file() and disk.stat().st_mtime>=f.stat().st_mtime:continue
    opt=u.FbxImportUI();opt.import_materials=False;opt.import_textures=False;opt.import_as_skeletal=False
    opt.static_mesh_import_data.combine_meshes=True
    opt.static_mesh_import_data.auto_generate_collision=False
    opt.static_mesh_import_data.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    tasks.append(import_task(f,meshdir,opt))
if tasks:tools.import_asset_tasks(tasks)
for f in fbxs:
    mesh=lib.load_asset(meshdir+"/"+f.stem)
    if not mesh:raise ValueError("Missing combined mesh "+f.stem)
    for i,slot in enumerate(mesh.get_editor_property("static_materials")):
        key=re.sub(r"[._]\d+$","",str(slot.material_slot_name))
        mesh.set_material(i,palette[key])
    lib.save_loaded_asset(mesh,False)
    u.log("NORTH_ASSET "+f.stem+" "+str(mesh.get_bounds().box_extent))
