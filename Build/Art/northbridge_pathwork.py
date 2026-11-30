"""The six approved close-range bridge pieces. Local X follows travel and Z=0 is the walking surface."""
from pathlib import Path
from math import sin, cos, pi, tau
import math
import os
import sys
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bridge_modeling as b
from bridge_modeling import panel, loft, clipped, outline, cubic, cord

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
assets = {}


def begin(key):
    assets[key] = b.begin(key)


def prism(name, x0, x1, y0, y1, z0, z1, mat, cut=.012, bevel=.003):
    return panel(name, clipped(x0,x1,y0,y1,cut), z0,z1,mat,bevel=bevel)


def gravity_rail():
    begin("GravityBalustrade")
    prism("Recessed anchor shoe, graphite sole",-1.096,1.096,-.103,.103,0,.052,"RubberSeal",.042)
    for i,(x0,x1) in enumerate([(-1.10,-.54),(-.535,.432),(.437,1.10)]):
        prism(f"Machined sill, access section {i+1}",x0,x1,-.114,.114,.051,.124,"SatinNickel",.026,.007)
    outer = outline((-.81,.123),[
        ((-.59,.26),(-.52,.50),(-.42,.72)),((-.37,.82),(-.42,.875),(-.59,.882)),
        ((-.45,.931),(-.13,.997),(.15,.994)),((.22,.98),(.27,.969),(.32,.967)),
        ((.06,.912),(-.112,.815),(-.206,.659)),((-.325,.45),(-.417,.229),(-.467,.123)),
        ((-.53,.12),(-.72,.12),(-.81,.123))])
    slot = outline((-.55,.237),[
        ((-.503,.352),(-.397,.615),(-.267,.746)),((-.36,.666),(-.449,.412),(-.472,.3)),
        ((-.486,.242),(-.524,.227),(-.55,.237))])
    panel("Split rising reed, machined through-web",outer,-.052,.052,"GravityAlloy","XZ",.007,[slot])
    back = outline((.817,.122),[
        ((.846,.4),(.882,.78),(.953,.947)),((.986,.962),(1.022,.967),(1.047,.968)),
        ((.979,.722),(.956,.401),(.952,.122)),((.917,.119),(.86,.119),(.817,.122))])
    panel("Trailing reed receives folded handgrip",back,-.043,.043,"SatinNickel","XZ",.006)
    rings=[]
    for i in range(73):
        t=i/72; x=-1.1+2.2*t
        z=.951+.063*sin(pi*t)**2+.025*sin(tau*t)
        y=.017*sin(tau*t)
        w=.077+.034*math.exp(-((t-.31)/.18)**2)
        rings.append([(x,y-w*.82,z-.026), (x,y-w,z+.001), (x,y-w*.65,z+.026),
                      (x,y+w*.44,z+.035), (x,y+w,z+.008), (x,y+w*.80,z-.021),
                      (x,y-.004,z-.046)])
    grip=loft("Folded nickel runner grip, continuous convex crown",rings,"SatinNickel",.002)
    eye=outline((-.65,-.041),[
        ((-.56,-.064),(-.35,-.042),(-.215,.015)),((-.332,.019),(-.524,-.002),(-.65,-.041))])
    tool=panel("Finger recess cutting profile",eye,.81,1.16,"RubberSeal",bevel=0)
    mod=grip.modifiers.new("Pierced thumb rest","BOOLEAN");mod.operation='DIFFERENCE';mod.object=tool
    bpy.context.view_layer.objects.active=grip;bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(tool,do_unlink=True)
    cord("Cool polished seam on the grip",[(r[1][0],r[1][1]+.001,r[1][2]-.003) for r in rings],.0038,"GlassViolet")
    glass=outline((-.385,.167),[
        ((-.337,.301),(-.239,.528),(-.114,.613)),((.111,.677),(.465,.691),(.904,.704)),
        ((.917,.618),(.894,.35),(.883,.176)),((.48,.17),(-.107,.155),(-.385,.167))])
    panel("Laminated interference safety fin",glass,-.008,.008,"DichroicGlass","XZ",.002)
    cord("Ground aqua edge of the glass",[(x,-.007,z) for x,z in glass[11:25]],.0043,"GlassAqua")
    for i,x in enumerate([-.92,.72]):
        prism(f"Captive tongue {i+1}",x-.046,x+.046,-.117,-.101,.062,.092,"GravityAlloy",.006,.002)
    for x in (-.96,.62,1.015):
        pocket=[(x+.017*cos(k*tau/12),-.063+.017*sin(k*tau/12)) for k in range(12)]
        panel("Bronze captive fastener in sill",pocket,.1237,.126,"WarmTitanium",bevel=.001)


def gravity_tread(markers=True):
    begin("GravityTread" if markers else "GravityTreadQuiet")
    L,W=2.55,4.50
    prism("Sealed cassette below the walking surface",-L/2+.004,L/2-.004,-W/2+.014,W/2-.014,-.19,-.035,"GravityAlloy",.048,.009)
    for sign in (-1,1):
        y=sign*(W/2-.115)
        prism("Dissimilar-metal isolator", -1.267,1.267,y-.110,y+.110,-.063,-.019,"RubberSeal",.025)
        prism("Folded longitudinal wear strip",-1.268,1.268,y-.10,y+.10,-.038,-.001,"SatinNickel",.027,.004)
        for x in (-1.12,1.12):
            prism("Quarter-turn service catch",x-.034,x+.034,y-.020,y+.020,-.001,.002,"WarmTitanium",.009,.001)
    # Adjacent plates share a chevron boundary. The physical gaps expose the recessed gasket.
    ys=[-2.02,-1.52,-.88,0,.88,1.52,2.02]
    bounds=[]
    for i in range(13):
        x=-1.27+2.54*i/12
        amp=.345*sin(pi*i/12)**.70
        bounds.append([x+amp*(abs(y)/2.02)**.8 for y in ys])
    optics=[clipped(.208,.45,y-.050,y+.050,.012) for y in (-.32,.32)] if markers else []
    for i,(left,right) in enumerate(zip(bounds,bounds[1:])):
        perimeter=[(v+.006,y) for v,y in zip(left,ys)]+[(v-.006,y) for v,y in reversed(list(zip(right,ys)))]
        # The complete optic lies in a single relief pocket cut after plating.
        obj=panel(f"Chevron friction plate {i+1:02}",perimeter,-.039,-.004,"RunnerGraphite",bevel=.0022)
        for shape in optics:
            if min(v for v,y in shape)<max(right) and max(v for v,y in shape)>min(left):
                cut=panel("Optic pocket tool",shape,-.047,.035,"RubberSeal",bevel=0)
                mod=obj.modifiers.new("Blind lamp recess","BOOLEAN")
                mod.operation='DIFFERENCE';mod.solver='EXACT';mod.object=cut
                bpy.context.view_layer.objects.active=obj
                bpy.ops.object.modifier_apply(modifier=mod.name)
                bpy.data.objects.remove(cut,do_unlink=True)
    for hole in optics:
        panel("Milk-glass footfall insert",hole,-.030,-.005,"FootfallOptic",bevel=.002)
    for sign in (-1,1):
        for x in (-.93,.93):
            y=sign*1.67
            prism("Recessed dovetail coupling",x-.11,x+.11,y-.15,y+.15,-.227,-.19,"WarmTitanium",.031,.006)
        for x in (-1.04,-.62,.62,1.04):
            y=sign*2.207
            panel("Oblique edge service key",[(x-.032,y-.017),(x+.028,y-.011),(x+.041,y+.016),(x-.018,y+.013)],
                  -.0027,.0002,"GravityAlloy",bevel=.001)


def gravity_landing():
    begin("GravityLanding")
    outline_top=[(-1.27,-2.245),(.986,-2.245),(1.27,-2.025),(1.27,2.025),(.986,2.245),(-1.27,2.245)]
    panel("Landing shell, trimmed corners",outline_top,-.247,-.026,"GravityAlloy",bevel=.027)
    tread=[(-1.262,-2.034),(.953,-2.034),(1.186,-1.92),(1.186,1.92),(.953,2.034),(-1.262,2.034)]
    panel("One-piece landing anti-slip lamina",tread,-.052,-.001,"RunnerGraphite",bevel=.006)
    for y in (-1.78,1.78):
        for x in (-.97,-.85,-.73):
            prism("Tapered etched service index",x-.021,x+.021,y-.035,y+.035,-.001,.0006,"WarmTitanium",.012,.001)
    for s in (-1,1):
        side=[(-1.267,s*2.24),(.989,s*2.24),(1.27,s*2.025),(1.27,s*1.886),
              (.936,s*2.043),(-1.267,s*2.043)]
        panel("Swept bright lip return",side,-.064,-.002,"SatinNickel",bevel=.008)
    prism("Forward nose cap",1.186,1.273,-1.89,1.89,-.061,-.007,"SatinNickel",.016,.004)
    body=outline((-1.235,-.231),[
        ((-.64,-.254),(.72,-.239),(1.236,-.220)),((1.20,-.37),(.91,-.465),(.50,-.524)),
        ((-.024,-.62),(-.50,-1.05),(-.625,-1.53)),((-.77,-1.56),(-.98,-1.59),(-1.235,-1.57)),
        ((-1.22,-1.03),(-1.23,-.52),(-1.235,-.231))])
    for s in (-1,1):
        inner=s*1.61;outer=s*2.065
        panel("Broad cantilever haunch with swept compression fillet",body,min(inner,outer),max(inner,outer),"GravityAlloy","XZ",.027)
        access=[(-1.125,-1.40),(-.748,-1.38),(-.665,-1.18),(-.728,-1.13),(-1.123,-1.18)]
        panel("Removable underside inspection hatch",access,min(outer,outer+s*.012),max(outer,outer+s*.012),"WarmTitanium","XZ",.007)
    face=clipped(-1.988,1.988,-.336,-.084,.040)
    throat=[(-.69,-.160),(.71,-.160),(.57,-.276),(-.54,-.276)]
    panel("Front fascia with cut optical throat",face,1.244,1.263,"GravityAlloy","YZ",.005,[throat])
    panel("Recessed opal landing beacon",throat,1.236,1.244,"FootfallOptic","YZ",.002)
    prism("Nickel shadow reveal",1.254,1.268,-1.925,1.925,-.090,-.077,"WarmTitanium",.004,.002)


def cloud_rail(bound=True):
    begin("CloudBalustrade" if bound else "CloudBalustradeQuiet")
    prism("Continuous shallow plinth",-1.10,1.10,-.148,.148,0,.121,"CloudLimestone",.026,.010)
    prism("Drip course beneath pierced panel",-.96,.96,-.105,.105,.12,.197,"PaleCut",.019,.006)
    boundary=[(-.918,.192),(.918,.192),(.918,.774),(.63,.798),(-.60,.794),(-.918,.753)]
    hole=outline((-.850,.272),[
        ((-.823,.441),(-.645,.680),(-.432,.686)),((-.210,.691),(-.128,.541),(-.226,.489)),
        ((-.320,.451),(-.372,.518),(-.337,.563)),((-.414,.573),(-.469,.494),(-.435,.417)),
        ((-.373,.276),(-.154,.289),(-.021,.359)),((-.084,.296),(-.131,.261),(-.196,.253)),
        ((-.432,.247),(-.704,.255),(-.850,.272))])
    other=[(-x+.010, .973-z) for x,z in hole]
    panel("Single limestone panel pierced with two interlocking ruyi clouds",boundary,-.074,.074,
          "CloudLimestone","XZ",.010,[hole,other])
    coping=outline((-.925,.737),[
        ((-.61,.769),(.46,.758),(.92,.789)),((.926,.821),(.924,.846),(.912,.859)),
        ((.29,.826),(-.52,.849),(-.921,.807)),((-.928,.777),(-.92,.759),(-.925,.737))])
    panel("Hand-polished scalloped coping",coping,-.115,.115,"PaleCut","XZ",.009)
    for x,full in [(-.966,True),(.966,False)]:
        rows=[]
        for z,w,d in [(.105,.149,.158),(.177,.146,.156),(.205,.119,.125),(.70,.108,.117),
                      (.802,.119,.126),(.832,.147,.145),(.872,.146,.142)]:
            rows.append([(a,c,z) for a,c in clipped(x-w,x+w,-d,d,.022)])
        loft("Pier with collar, tapered ankle and water table",rows,"CloudLimestone",.007,False)
        if not full:
            prism("Square terminal with chamfered corners",x-.151,x+.151,-.151,.151,.87,.936,"PaleCut",.045,.013)
            continue
        crown=outline((x-.092,.859),[
            ((x-.194,.865),(x-.209,1.035),(x-.115,1.102)),((x+.027,1.230),(x+.200,1.127),(x+.176,.991)),
            ((x+.171,.931),(x+.14,.887),(x+.113,.859)),((x+.052,.85),(x-.046,.85),(x-.092,.859))])
        cap=panel("Scroll terminal carved from one stone",crown,-.120,.120,"PaleCut","XZ",.015)
        for s in (-1,1):
            path=[]
            for j in range(67):
                t=j/66;angle=-1.10+t*1.70*tau;r=.131*(1-t)+.011*t
                path.append((x+r*cos(angle),s*.120,1.017+r*.81*sin(angle)))
            tool=cord("Scroll cutting tool",path,.0085,"OldMortar",8)
            mod=cap.modifiers.new("Spiral gouge","BOOLEAN");mod.operation='DIFFERENCE';mod.object=tool
            bpy.context.view_layer.objects.active=cap;bpy.ops.object.modifier_apply(modifier=mod.name)
            bpy.data.objects.remove(tool,do_unlink=True)
        if not bound:continue
        rings=[]
        for i in range(65):
            t=tau*i/64
            # Rounded rectangular scarf hugs the four faces of the pier.
            co,si=cos(t),sin(t);xx=x+.153*math.copysign(abs(co)**.48,co);yy=.151*math.copysign(abs(si)**.48,si)
            zz=.851+.009*sin(t*3+.6)
            rings.append([(xx,yy,zz-.035),(xx+.002*co,yy+.002*si,zz-.021),
                          (xx+.005*co,yy+.005*si,zz+.019),(xx,yy,zz+.034)])
        loft("Cinnabar woven binding",rings[:-1],"CinnabarSilk",closed=True)
        for k in range(2):
            path=cubic((x+.046,-.150,.845),(x+.141,-.214,.718),(x+.253-.21*k,-.175-.067*k,.471),
                       (x+.188-.255*k,-.239-.054*k,.359+.065*k),28)
            rings=[]
            for j,(xx,yy,zz) in enumerate(path):
                t=j/(len(path)-1);w=.032*(1-.39*t)
                rings.append([(xx-w,yy,zz+.012*sin(t*9)),(xx,yy-.007,zz),(xx+w,yy+.006,zz-.005),
                              (xx+w,yy+.010,zz-.006),(xx,yy-.002,zz-.002),(xx-w,yy+.003,zz+.012*sin(t*9))])
            loft("Hand-tied guide ribbon, free end",rings,"CinnabarSilk")
        cord("Figure-eight tie at the pier",cubic((x-.065,-.158,.833),(x-.130,-.215,.917),(x+.135,-.226,.884),
                                                 (x+.060,-.155,.829),30),.022,"CinnabarSilk",10)


def inset(poly, amount):
    centre=Vector((sum(x for x,y in poly)/len(poly),sum(y for x,y in poly)/len(poly)))
    return [tuple(Vector(p)+(centre-Vector(p)).normalized()*amount) for p in poly]


def dressed_corners(poly,index):
    cut=[]
    for i,v in enumerate(poly):
        p=Vector(v); incoming=Vector(poly[i-1])-p; outgoing=Vector(poly[(i+1)%len(poly)])-p
        size=.011+.028*(.5+.5*sin(index*6.97+i*3.7))
        cut.extend([tuple(p+incoming.normalized()*min(size,incoming.length*.14)),
                    tuple(p+outgoing.normalized()*min(size*.8,outgoing.length*.14))])
    return cut


def cloud_deck(variant):
    begin(("CloudFlagging","CloudFlaggingTurn","CloudFlaggingRepair")[variant])
    prism("Bedded lime mortar",-1.274,1.274,-2.248,2.248,-.164,-.035,"OldMortar",.014,.003)
    # Side bands enclose a staggered field with a large centre flag and a fitted triangular repair.
    bands=[-2.25,-1.74,-.78,.79,1.69,2.25]
    stations=[[-1.275,-.84,-.17,.52,1.275],[-1.275,-.49,.42,1.275],
              [-1.275,-.82,.75,1.275],[-1.275,-.15,.55,1.275],[-1.275,-.68,.21,.85,1.275]]
    stone_id=0
    for row,(a,c) in enumerate(zip(bands,bands[1:])):
        line=stations[(row+variant)%5]
        def point(x,y):
            end=1-(abs(x)/1.275)**4
            xx=x+.050*end*sin(row*2.7+x*9+variant+3*y)
            # The long bed joint stays straight through staggered T-joints in the adjacent course.
            offset=.028*cos(y*2.3+variant)+.022*sin(y*3.2+variant)*xx if abs(y)<2.24 else 0
            return (xx,y+offset)
        for j,(l,r) in enumerate(zip(line,line[1:])):
            p=[point(l,a),point(r,a),point(r,c),point(l,c)]
            pieces=[p]
            if j==1 and row==(2+variant)%4:
                split=(.27*p[1][0]+.73*p[2][0],.27*p[1][1]+.73*p[2][1])
                bottom=(.64*p[2][0]+.36*p[3][0],.64*p[2][1]+.36*p[3][1])
                pieces=[[p[0],p[1],split,bottom,p[3]],[split,p[2],bottom]]
            for piece in pieces:
                stone_id+=1
                mat=("BlueFlag" if (row==2 and j==1) or (row+j+variant)%7==2 else
                     "PaleCut" if row in (0,4) and (j+variant)%3 else "CloudLimestone")
                panel(f"Hand-fitted flag {stone_id:02}",dressed_corners(inset(piece,.0085),stone_id),-.137,-.0017*(stone_id%3),mat,bevel=.008)
            if len(pieces)==2:
                center=(Vector(split)+Vector(bottom))*.5
                along=(Vector(split)-Vector(bottom)).normalized();across=Vector((-along.y,along.x))
                clamp=[(-.075,-.028),(-.041,-.023),(-.032,-.009),(.032,-.009),(.041,-.023),(.075,-.028),
                       (.075,.028),(.042,.023),(.032,.009),(-.032,.009),(-.042,.023),(-.075,.028)]
                panel("Butterfly repair cramp spanning the fitted wedge",
                      [tuple(center+across*x+along*y) for x,y in clamp],-.004,.0018,"WarmTitanium",bevel=.001)


def cloud_spring():
    begin("CloudArchSpring")
    n=10;cx=1.67;z0=-3.28
    def arc(t,outer):
        return (cx-(3.77 if outer else 3.30)*cos(t),z0+(3.01 if outer else 2.57)*sin(t))
    for i in range(n):
        t0=pi*.5*i/n+.0014;t1=pi*.5*(i+1)/n-.0014
        ts=[t0+(t1-t0)*j/6 for j in range(7)]
        curve=[arc(t,False) for t in ts]+[arc(t,True) for t in ts[::-1]]
        panel(f"Load-bearing arch voussoir {i+1:02}",curve,-2.15,2.15,
              "PaleCut" if i in (2,5,9) else "CloudLimestone","XZ",.008)
    outer_curve=[arc(pi*.5*i/64,True) for i in range(65)]
    panel("Limestone spandrel above the arch",outer_curve+[(cx,-.149),(-2.1,-.149)],
          -2.105,2.105,"CloudLimestone","XZ",.009)
    for k in range(5):
        x=-2.1+k*.754
        prism("Coped edge above the arch",x+.004,x+.75,-2.246,2.246,-.149,-.045,"PaleCut",.022,.007)
    for y in (-2.115,2.115):
        s=1 if y>0 else -1
        plinth=[(-2.20,-3.43),(-1.53,-3.43),(-1.53,-3.16),(-1.62,-3.11),(-2.21,-3.11)]
        panel("Skewback block with dressed bearing",plinth,min(y-.12,y+.12),max(y-.12,y+.12),"BlueFlag","XZ",.011)
        insert=[(-2.207,-3.159),(-1.605,-3.159),(-1.578,-3.120),(-2.195,-3.120)]
        panel("Jade vein set into the skewback",insert,min(y+s*.119,y+s*.122),max(y+s*.119,y+s*.122),
              "SpringJade","XZ",.001)
        for k in range(2):
            x=-1.90+.58*k;z=-.50-.31*k
            scroll=outline((x,z),[
                ((x+.07,z+.18),(x+.21,z+.18),(x+.26,z+.107)),((x+.36,z+.165),(x+.49,z+.10),(x+.48,z+.028)),
                ((x+.52,z+.018),(x+.51,z-.045),(x+.436,z-.054)),((x+.389,z+.029),(x+.343,z+.024),(x+.30,z+.001)),
                ((x+.23,z+.101),(x+.158,z+.123),(x+.115,z+.057)),((x+.076,z-.006),(x+.026,z-.024),(x,z))])
            panel("Low-relief carved cloud in the spandrel",scroll,min(y-s*.014,y+s*.013),max(y-s*.014,y+s*.013),"PaleCut","XZ",.003)


gravity_rail()
gravity_tread()
gravity_tread(False)
gravity_landing()
cloud_rail()
cloud_rail(False)
for variant in range(3):
    cloud_deck(variant)
cloud_spring()

out=b.project/"ExternalArt/NorthBridge"
interchange=b.project/"Saved/SourceArt/NorthBridge"
out.mkdir(parents=True,exist_ok=True);interchange.mkdir(parents=True,exist_ok=True)
for key, coll in assets.items():
    bpy.ops.object.select_all(action="DESELECT")
    for obj in coll.objects:obj.select_set(True)
    bpy.context.view_layer.objects.active=next(iter(coll.objects))
    bpy.ops.export_scene.fbx(filepath=str(interchange/(key+".fbx")),use_selection=True,object_types={'MESH'},
                             mesh_smooth_type='FACE',apply_unit_scale=True,axis_forward='-Y',axis_up='Z',add_leaf_bones=False)

# Separate assemblies spatially in the editable source and leave all constituent objects named.
from bridgehead_layout import pathwork_display as positions
for key,coll in assets.items():
    for obj in coll.objects:obj.location+=Vector(positions[key])
for im in bpy.data.images:
    if im.source=='FILE' and not im.packed_file:im.pack()
bpy.ops.object.select_all(action="DESELECT")
scene["model_units"]="metres"
scene["deck_width_m"]=4.50
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(out/"BridgePathwork.blend"),compress=True)
print("NORTH_PATHWORK", {k:len(c.objects) for k,c in assets.items()},flush=True)
