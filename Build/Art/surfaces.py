"""Compile the two horizon panoramas and metre-scale tri-planar construction materials."""
from pathlib import Path
import unreal as u
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
src=root/"Build"/"Art"/"Sources";lib=u.EditorAssetLibrary;ml=u.MaterialEditingLibrary
tools=u.AssetToolsHelpers.get_asset_tools();lib.make_directory("/Game/City/Surfaces")
def load_tex(name,file):
    full="/Game/City/Surfaces/"+name
    if not lib.does_asset_exist(full):
        t=u.AssetImportTask();t.filename=str(file);t.destination_path="/Game/City/Surfaces";t.destination_name=name;t.automated=True;t.save=True
        tools.import_asset_tasks([t])
    tex=lib.load_asset(full)
    if not tex:raise RuntimeError(full)
    tex.set_editor_property("never_stream",True);lib.save_loaded_asset(tex,False)
    return tex
def node(m,c,x,y):return ml.create_material_expression(m,c,x,y)
def inp(name):
    v=u.CustomInput();v.set_editor_property("input_name",name);return v
def custom(m,code,inputs):
    e=node(m,u.MaterialExpressionCustom,-460,-100);e.set_editor_property("code",code)
    e.set_editor_property("output_type",u.CustomMaterialOutputType.CMOT_FLOAT2);e.set_editor_property("inputs",[inp(k) for k,c in inputs])
    for i,(k,c) in enumerate(inputs):ml.connect_material_expressions(node(m,c,-750,i*140),"",e,k)
    return e
def scalar(m,v,x=-100,y=260):
    e=node(m,u.MaterialExpressionConstant,x,y);e.set_editor_property("r",v);return e
def sample(m,tex,uv):
    e=node(m,u.MaterialExpressionTextureSample,-210,-100);e.set_editor_property("texture",tex);ok=ml.connect_material_expressions(uv,"",e,"UVs")
    if not ok: raise RuntimeError("Texture coordinate pin was not connected")
    return e
def link(m,e,p,pin=""):ml.connect_material_property(e,pin,p)
def mul(m,e,k,pin="RGB",y=0):
    v=node(m,u.MaterialExpressionMultiply,40,y);ml.connect_material_expressions(e,pin,v,"A");ml.connect_material_expressions(scalar(m,k,-160,y+120),"",v,"B");return v
def setup(name):
    m=lib.load_asset("/Game/City/Materials/M_"+name);ml.delete_all_material_expressions(m)
    m.set_editor_property("used_with_instanced_static_meshes",True);return m
def save(m):ml.recompile_material(m);lib.save_loaded_asset(m,False)
sky=load_tex("T_HorizonAtlas",src/"CityHorizon.png")
for i,name in enumerate(["SkyIron","SkyCloud"]):
    m=setup(name);m.set_editor_property("two_sided",True);m.set_editor_property("is_sky",True);m.set_editor_property("shading_model",u.MaterialShadingModel.MSM_UNLIT)
    # Repeat every half-turn, reflecting the remote horizon at the back seam.
    code="float3 d = -normalize(Dir); float u = atan2(d.y,d.x)/3.14159265 + 0.5; u = 1-abs(frac(u*0.5)*2-1); float v = clamp(0.67-d.z*1.43,0.009,0.991); return float2(u, v*0.5+"+str(i*.5)+");"
    uv=custom(m,code,[("Dir",u.MaterialExpressionCameraVectorWS)]);s=sample(m,sky,uv)
    link(m,mul(m,s,.76 if i==0 else 1.08),u.MaterialProperty.MP_EMISSIVE_COLOR);save(m)
if (src/"SurfaceAtlas.png").exists():
    tex=load_tex("T_SurfaceAtlas",src/"SurfaceAtlas.png")
    for name,slot,meters,metal,rough,light in [("Plate",0,2.8,.55,.36,.23),("Grate",0,1.7,.52,.32,.23),("Stone",1,2.6,.02,.76,.24),("Pale",1,1.8,.04,.67,.3),("Iron",2,4.5,.46,.43,.19),("Tar",2,6,.28,.68,.12),("Wood",3,2.8,.04,.67,.22),("Bark",3,1.2,.02,.85,.15)]:
        m=setup(name)
        code=f"float3 n=abs(N);float2 uv=n.z>max(n.x,n.y)?P.xy:(n.x>n.y?P.yz:P.xz);uv=frac(uv/{meters*100});return (clamp(uv,0.009,0.991)+float2({slot%2},{slot//2}))*0.5;"
        uv=custom(m,code,[("P",u.MaterialExpressionWorldPosition),("N",u.MaterialExpressionPixelNormalWS)])
        s=sample(m,tex,uv);link(m,s,u.MaterialProperty.MP_BASE_COLOR,"RGB")
        link(m,mul(m,s,light),u.MaterialProperty.MP_EMISSIVE_COLOR)
        link(m,scalar(m,metal,-330,330),u.MaterialProperty.MP_METALLIC);link(m,scalar(m,rough,-280,470),u.MaterialProperty.MP_ROUGHNESS);save(m)
for p in lib.list_assets("/Game/City/Signs",True,False):
    tx=lib.load_asset(p);tx.set_editor_property("never_stream",True);lib.save_loaded_asset(tx,False)
u.log("REALM_SURFACES_READY")
