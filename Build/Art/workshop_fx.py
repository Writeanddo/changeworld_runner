"""Native Niagara sprite passes and the materials that shape their light, flow and refraction."""
import unreal as u
lib=u.EditorAssetLibrary;tools=u.AssetToolsHelpers.get_asset_tools();ml=u.MaterialEditingLibrary
fx="/Game/City/FX";lib.make_directory(fx)
mp=u.MaterialProperty
def material(name,folder=fx,blend=None,lit=False):
    global m,idx
    p=folder+"/M_"+name
    m=lib.load_asset(p) if lib.does_asset_exist(p) else tools.create_asset("M_"+name,folder,u.Material,u.MaterialFactoryNew())
    ml.delete_all_material_expressions(m);m.set_editor_property("two_sided",True);idx=0
    m.set_editor_property("blend_mode",blend or u.BlendMode.BLEND_ADDITIVE)
    m.set_editor_property("shading_model",u.MaterialShadingModel.MSM_DEFAULT_LIT if lit else u.MaterialShadingModel.MSM_UNLIT)
    if folder==fx:m.set_editor_property("used_with_niagara_sprites",True)
    return m
def node(c):
    global idx
    idx+=1
    return ml.create_material_expression(m,c,-850+160*(idx%5),-350+130*(idx//5))
def k(v):
    a=node(u.MaterialExpressionConstant);a.set_editor_property("r",v);return a
def rgb(c):
    a=node(u.MaterialExpressionConstant3Vector);a.set_editor_property("constant",u.LinearColor(*c,1));return a
def scalar(name,v):
    a=node(u.MaterialExpressionScalarParameter);a.set_editor_property("parameter_name",name);a.set_editor_property("default_value",v);return a
def vector(name,c):
    a=node(u.MaterialExpressionVectorParameter);a.set_editor_property("parameter_name",name);a.set_editor_property("default_value",u.LinearColor(*c,1));return a
def calc(code,inputs,n=1):
    a=node(u.MaterialExpressionCustom);a.set_editor_property("code",code);a.set_editor_property("output_type",getattr(u.CustomMaterialOutputType,"CMOT_FLOAT"+str(n)))
    names=[]
    for label,v in inputs:
        dest=u.CustomInput();dest.set_editor_property("input_name",label);names.append(dest)
    a.set_editor_property("inputs",names)
    for label,v in inputs:
        if not ml.connect_material_expressions(v,"",a,label):raise RuntimeError(label)
    return a
def link(v,p):
    if not ml.connect_material_property(v,"",p):raise RuntimeError(str(p))
def save():ml.recompile_material(m);lib.save_loaded_asset(m,False)
def refraction():
    enum=u.RefractionMode
    m.set_editor_property("refraction_method",next(getattr(enum,n) for n in dir(enum) if 'INDEX_OF_REFRACTION' in n.upper()))
def soft(alpha,fade):
    depth=node(u.MaterialExpressionDepthFade);depth.set_editor_property("fade_distance_default",fade)
    ml.connect_material_expressions(alpha,"",depth,"Opacity");return depth
def sprite(name,code,color,blend=None,lens=False):
    material(name,blend=blend)
    uv=node(u.MaterialExpressionTextureCoordinate);age=node(u.MaterialExpressionParticleRelativeTime);time=node(u.MaterialExpressionTime)
    a=calc(code,[("U",uv),("A",age),("T",time)])
    link(rgb(color),mp.MP_EMISSIVE_COLOR);link(soft(a,11 if name!="Chime" else 75),mp.MP_OPACITY)
    if lens:
        refraction()
        link(calc("float2 p=U*2-1;return normalize(float3(p*.8*(1-A),1));",[("U",uv),("A",age)],3),mp.MP_NORMAL)
        link(calc("return 1+.087*saturate(G);",[("G",a)]),mp.MP_REFRACTION)
    save()
material("Filament")
uv=node(u.MaterialExpressionTextureCoordinate);time=node(u.MaterialExpressionTime);start=vector("Start",(0,0,0));end=vector("Finish",(100,0,0));width=scalar("Width",8);style=scalar("Pattern",0)
link(calc("""float3 d=E-S;float3 dir=d/max(.001,length(d));float3 crossAxis=cross(dir,normalize(C-lerp(S,E,U.x)));
float3 side=length(crossAxis)>.001?normalize(crossAxis):float3(0,1,0);
return lerp(S,E,U.x)+side*((U.y*2-1)*W)-P;""",[("U",uv),("S",start),("E",end),("W",width),("C",node(u.MaterialExpressionCameraPositionWS)),("P",node(u.MaterialExpressionWorldPosition))],3),mp.MP_WORLD_POSITION_OFFSET)
alpha=calc("""float x=U.x,y=U.y*2-1;float endFade=saturate(x*34+.12)*saturate((1-x)*30+.12);
float carrier=.5+.5*cos(6.28318*(x*(K==4?3:7)-T*(K==3?2.8:1.5)));
if(K>3.5 && K<4.5){float axis=abs(y)/(1+.5*x);return (exp(-axis*7)*.90+exp(-axis*2.4)*.17)*lerp(.85,.16,x)*(.80+.2*carrier);}
if(K>5.5){
    float2 p=float2(y,(x-.49)*2.32);float radius=length(p);
    float t=frac(T*.43);float u=frac(t+.5);
    float w=max(.011,fwidth(radius)*1.20);
    float a=abs(radius-(.07+.90*t));float b=abs(radius-(.07+.90*u));
    float ringA=(exp(-a/w)+.22*exp(-a/(w*3)))*pow(sin(t*3.14159),.72);
    float ringB=(exp(-b/w)+.22*exp(-b/(w*3)))*pow(sin(u*3.14159),.72);
    return saturate(.90*ringA+.70*ringB+.33*exp(-radius*24));
}
float bend=K<.5?0:K<1.5?.18*sin(floor(T*22)*4+floor(x*16)*2)*sin(x*3.14159):.44*sin(x*13-T*5)*sin(x*3.14159);
float strand=exp(-abs(y-bend)*(K==3?18:11));float twin=(K==2||K==5)?exp(-abs(y+.63*bend-.22*sin(21*x-T*4))*19)*.56:0;
return endFade*(strand+twin)*(.27+.73*pow(carrier,2));""",[("U",uv),("K",style),("T",time)])
link(calc("return C*2.7;",[("C",vector("Tint",(.1,.8,1)))],3),mp.MP_EMISSIVE_COLOR);link(alpha,mp.MP_OPACITY);save()
sprite("ForkedArc","""float x=U.x*2-1,y=U.y;float phase=floor(T*44);float z=y*9;float i=floor(z),t=frac(z);
float a=frac(sin((i+phase)*91.3)*1831.7)-.5,b=frac(sin((i+1+phase)*91.3)*1831.7)-.5;
float strandDistance=abs(x-.72*lerp(a,b,t));float fork=abs(x-.72*lerp(a,b,t)-.8*(y-.49));
return (exp(-strandDistance*58)+.21*exp(-strandDistance*12)+.6*exp(-fork*57)*smoothstep(.48,.65,y))*sin(y*3.14159)*sqrt(saturate(1-A));""",(.48,2.8,4.4))
sprite("FluxRing","float r=length(U*2-1);float k=.24+.72*sqrt(A);return (exp(-abs(r-k)*73)+.24*exp(-abs(r-k+.06)*30))*(1-A);",(.22,1.7,2.4))
sprite("AirLens","float2 p=U*2-1;float r=length(p);float edge=.21+.74*sqrt(A);return (exp(-abs(r-edge)*22)*.62+.12*saturate(1-r/edge))*(1-A);",(.37,.60,.53),u.BlendMode.BLEND_TRANSLUCENT,True)
sprite("AirSpiral","float2 p=U*2-1;float r=length(p);float phi=atan2(p.y,p.x);float ridge=abs(sin(phi*1.5-r*9+A*6));return exp(-ridge*26)*saturate(1-r)*smoothstep(.08,.4,r)*sin(saturate(A+.05)*3.14159);",(.52,1.32,.99))
sprite("LeafFlight","""float2 p=U*2-1;p.x*=1+.28*sin(A*15);float r=length(p);float a=atan2(p.x,p.y);float l=.45+.36*pow(abs(cos(3.4*a)),3)+.13*cos(a);
float blade=1-smoothstep(l-.032,l,r);float stem=exp(-abs(p.x)*78)*smoothstep(.32,.82,-p.y);
return saturate(blade+stem)*smoothstep(0,.07,A+.035)*(1-smoothstep(.65,1,A));""",(.94,.24,.067),u.BlendMode.BLEND_TRANSLUCENT)
sprite("HotSpark","float2 p=U*2-1;return exp(-p.x*p.x*19-p.y*p.y*3)*(1-A);",(.56,2.4,2.7))
sprite("Vapour","float2 p=U*2-1;float r=dot(p,p);return .27*exp(-r*4)*sin(A*3.14159)*(.71+.29*sin(p.x*11+p.y*5+T*3));",(.68,.77,.70),u.BlendMode.BLEND_TRANSLUCENT)
sprite("Chime","float2 p=U*2-1;float r=length(p);float edge=.15+.80*A;return (exp(-abs(r-edge)*91)+.21*exp(-abs(r-edge+.046)*43))*sin(A*3.14159);",(2.1,1.05,.28))
sprite("Rain","float2 p=U*2-1;return exp(-p.x*p.x*22)*saturate(1-abs(p.y))*(1-A)*.42;",(.34,.58,.72))
material("ThroatGlass","/Game/City/Materials",u.BlendMode.BLEND_TRANSLUCENT,True);refraction()
edge=node(u.MaterialExpressionFresnel);link(rgb((.23,.046,.019)),mp.MP_BASE_COLOR)
link(calc("return lerp(float3(.23,.026,.009),float3(1.2,.21,.035),pow(1-E,1.6));",[("E",edge)],3),mp.MP_EMISSIVE_COLOR);link(k(.76),mp.MP_OPACITY);link(k(.28),mp.MP_ROUGHNESS);link(k(1.048),mp.MP_REFRACTION);save()
stone=lib.load_asset("/Game/City/Materials/M_Signal");m=stone;idx=0;refraction();link(k(1.115),mp.MP_REFRACTION);save()
# Only foliage meshes bind these shaders. Painted vermilion joinery keeps its opaque finish.
for name,pigment,transmission in [
    ("MapleLeafSun",(.60,.15,.027),(.91,.33,.055)),
    ("MapleLeafCopper",(.34,.069,.023),(.64,.19,.036)),
    ("MapleLeafShade",(.21,.039,.037),(.49,.12,.042))]:
    material(name,"/Game/City/Materials",u.BlendMode.BLEND_OPAQUE,True)
    m.set_editor_property("blend_mode",u.BlendMode.BLEND_OPAQUE)
    m.set_editor_property("shading_model",u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    link(rgb(pigment),mp.MP_BASE_COLOR);link(rgb(transmission),mp.MP_SUBSURFACE_COLOR)
    link(k(.64),mp.MP_ROUGHNESS);link(k(.39),mp.MP_OPACITY);save()
for name in ["Filament","CurrentLeaf","ArcBurst","MagneticWave","PressureFront","AirSpiral","Contact","Growth","Chime","DriftingLeaves","Rain"]:
    p=fx+"/NS_"+name
    if not lib.does_asset_exist(p):
        if not tools.duplicate_asset("NS_"+name,fx,u.load_asset("/Niagara/DefaultAssets/Templates/Systems/MinimalLightweight")):raise RuntimeError(p)
world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
u.SystemLibrary.execute_console_command(world,"Realm.AuthorParticles")
for p in lib.list_assets(fx,True,False):lib.save_asset(p,False)
u.log("FOUNDRY_NIAGARA_READY")

