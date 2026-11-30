"""The lamellar closure, its aerial notice, and the three thermal wells in both histories."""
from pathlib import Path
from math import sin, cos, pi, tau, exp
import sys
import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
import northbridge_district as d
from northbridge_spring import member


def ring(batch,mat,origin,profile,segments=64,start=0,end=tau):
    x,y,z=origin
    rows=[]
    for i in range(segments+1):
        a=start+(end-start)*i/segments
        rows.append([(x+r*cos(a),y+r*sin(a),z+h) for r,h in profile])
    batch.strip(mat,rows,caps=end-start<tau-.0001)


def pivot(name,x,y,z,profile,mat):
    d.solid(name,[[(x+r*cos(i*tau/40),y+a,z+r*sin(i*tau/40)) for i in range(40)] for a,r in profile],mat)


def plated_skin(name,rows,base,highlight,edge):
    # Keep a single continuous surface and assign the contrasting finish to its existing bevel.
    body=d.solid(name,rows,base)
    body.data.materials.append(d.b.material(highlight))
    n=len(rows[0])
    for face in body.data.polygons:
        if len(face.vertices)==4 and {int(i)%n for i in face.vertices}=={edge,(edge+1)%n}:face.material_index=1


def gate():
    x=13.2
    d.group("GravityLamellarClosure",(x,0,0))
    g=d.Sections()
    def end_y(side,z):
        return side*(4.22-.38*sin(z*.82)+.095*sin(z*2.06))
    for side in (-1,1):
        def cheek(z,dx,dy):
            return Vector((x+dx+.34*sin(z*.91-.40),end_y(side,z)+side*dy,z))
        for n,(offset,depth,width,material) in enumerate([(.00,.30,.35,"GateViolet"),(.32,.25,.13,"GateIridescent"),
                                                           (-.27,.13,.14,"WarmTitanium")]):
            rings=[]
            for i in range(49):
                t=i/48;z=.22+t*3.89
                taper=(1-.87*t**4)*(.72+.21*sin(t*pi*1.37)+.46*(1-t)**4)
                rings.append([cheek(z,offset+a*depth*taper,b*width*taper+.055+.47*t**5) for a,b in
                              [(-1,-.41),(-.78,-.92),(.04,-1),(.94,-.32),(.81,.66),(.05,1),(-.83,.78)]])
            g.strip(material,rings)
        for layer,mat in [(0,"VioletAlloy"),(1,"GateViolet"),(2,"SatinNickel")]:
            lev=[(0,1.,1.),(.09,.98,.98),(.14,.97,.97)] if layer==0 else (
                [(.145,.985,.95),(.33,.88,.88),(.49,.68,.78)] if layer==1 else [(.49,.68,.78),(.516,.65,.76)])
            plan=[(-1,-.53),(-.84,-.87),(.17,-1),(.86,-.76),(1,.46),(.60,1),(-.78,.96)]
            g.strip(mat,[[(x+a*.94*sw,end_y(side,0)+side*(b*.62*dw+.12),z) for a,b in plan] for z,sw,dw in lev])
        for j in range(7):
            yy=end_y(side,0)+side*(-.29+j*.088)
            member(g,"RubberSeal",(x-.861,yy,.126),(x-.666,yy,.368),.036,.034)
        for j in range(16):
            z=.27+j*.227;yy=end_y(side,z);xx=x+.10*sin(j*.34)
            pivot("Ceramic thrust collar "+str(side)+" "+str(j),xx,yy,z,
                  [(side*.27,.125),(side*.17,.139),(side*.08,.138),(-side*.035,.118),(-side*.14,.104)],"RotorCopper")
            pivot("Levitation ceramic bearing",xx,yy,z,[(-side*.14,.094),(-side*.195,.103),(-side*.23,.079)],"VioletAlloy")
            pivot("Free spindle keyed to a single blade",xx,yy,z,[(-side*.21,.057),(-side*.42,.053)],"WarmTitanium")
            for q in range(3):
                a=tau*q/3+.2
                pivot("Recessed housing fastener",xx+.1*cos(a),yy+side*.148,z+.1*sin(a),
                      [(0,.017),(side*.017,.018)],"SatinNickel")
        centre=cheek(3.83,.05,-.02)
        d.lathe("Open collimator behind the upper magnetic cheek",centre,[(.15,0),(.143,.038),(.115,.05),(.095,.046)],"RotorCopper",28)
        d.lathe("Projection pupil",centre,[(.093,.047),(.086,.053),(.024,.061)],"NoticeAmber",28)
    for j in range(16):
        z=.27+j*.227;u=j/15
        rows=[]
        for i in range(65):
            t=i/64;s=2*t-1;env=sin(pi*t)**.76
            # Taper into two actual spindles. The folding seam travels across the gate rather than
            # running vertically down its centre, leaving genuine sightlines between the blades.
            sweep=(.21*cos(pi*u*1.61)+.065*sin(u*4*pi))*sin((t+.14)*pi)*env
            seam=1/(1+exp(-12*(t-.30-.34*u)))
            zc=z+env*(.17*(2*seam-1)*sin(u*1.8*pi)+sweep)
            yy=(abs(end_y(1,z))-.39)*s
            width=.041+.103*env*(.57+.43*abs(sin(u*5.5+t*4.1)))
            thick=.033+.105*env
            phi=-.28+.53*sin(1.7*pi*t+u*2.8)
            rows.append([(x-.11*env+xx*thick*cos(phi)-zz*width*sin(phi),yy,
                          zc+zz*width*cos(phi)+xx*thick*sin(phi)) for xx,zz in
                         [(-1,.38),(-.72,.86),(-.04,1),(.89,.20),(.92,-.38),(.17,-.89),(-.66,-.65)]])
        plated_skin("Interlocking suspension blade "+str(j+1),rows,
                    "GateViolet" if j%4!=1 else "VioletAlloy","GateIridescent",0)
        if j in (2,6,10,14):
            g.strip("WarmTitanium",[[Vector(r[1]).lerp(Vector(r[2]),.88)+Vector((-.002,0,.002)),r[2]]
                                    for r in rows[3:-3]],loop=False,caps=False)
    g.finish("Magnetic closure at the first crossing")


def aerial_text(name,words,centre,width,material):
    font=bpy.data.curves.new(name,"FONT")
    font.font=bpy.data.fonts.load(str(d.project/"Content/Fonts/NotoSansSC-Regular.otf"),check_existing=True)
    font.body=words;font.align_x='CENTER';font.align_y='CENTER'
    font.space_character=1.16;font.resolution_u=8;font.extrude=.0015
    if material=="NoticeAmber":font.offset=.0025;font.shear=.065
    source=bpy.data.objects.new(name,font);bpy.context.scene.collection.objects.link(source)
    bpy.context.view_layer.update()
    data=bpy.data.meshes.new_from_object(source.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    xs=[v.co.x for v in data.vertices];extent=max(xs)-min(xs);scale=width/extent
    for v in data.vertices:
        a,b,h=v.co;v.co=d.convert((centre[0]-h*scale,centre[1]+a*scale,centre[2]+b*scale))
    obj=bpy.data.objects.new(name+" | etched light",data);d.b.collection.objects.link(obj)
    data.materials.append(d.b.material(material));data.update()
    bpy.data.objects.remove(source,do_unlink=True);bpy.data.curves.remove(font)


def projection():
    x=13.2;d.group("GravityClosureTitle",(x,0,5.7))
    aerial_text("North Bridge municipal air notice","永久封死令",(x-.20,0,5.78),5.58,"NoticeAmber")
    d.group("GravityAerialNotice",(x,0,5.7));g=d.Sections()
    aerial_text("Reason for closure","北桥下层 B-07 已塌毁",(x-.19,0,5.13),2.57,"AmberGlass")
    aerial_text("Promenade direction","B-07  望楼  ›",(8.7,3.59,1.42),.84,"GlassAqua")
    for s in (-1,1):
        for high in (-1,1):
            y=s*3.00;z=5.79+high*.54
            member(g,"GlassAqua",(x-.23,y-s*.19,z),(x-.23,y,z),.011,.015)
            member(g,"GlassAqua",(x-.23,y,z),(x-.23,y,z-high*.10),.011,.013)
        origin=Vector((x+.02,s*4.23,3.87))
        for k in range(4):
            tip=Vector((x-.18,s*(2.92-k*.33),5.24+k*.21))
            width=.014+.012*k
            g.strip("ProjectorRay",[[origin,(origin+Vector((0,s*.007,0)))],
                                    [tip,tip+Vector((0,s*width,.024))]],loop=False,caps=False)
    g.finish("Four aerial registration corners and light fans")


def rotor():
    d.group("B07ThermalRotor",(0,0,0));g=d.Sections()
    ring(g,"RotorCopper",(0,0,0),[(.70,-.074),(.82,-.063),(.862,-.014),(.851,.054),(.82,.076),(.73,.055)])
    ring(g,"GateIridescent",(0,0,0),[(.843,-.046),(.858,-.031),(.858,-.016),(.846,-.014)])
    ring(g,"ThermalPulse",(0,0,0),[(.778,-.061),(.815,-.065),(.832,-.059),(.821,-.046)])
    ring(g,"WarmTitanium",(0,0,0),[(.045,.13),(.106,.11),(.149,.041),(.144,-.058),(.063,-.086)])
    for j in range(11):
        rows=[]
        for i in range(19):
            t=i/18;r=.129+.666*t
            a=j*tau/11+(.49*sin(t*pi*.8)+.12*t)*t
            w=(.104+.20*sin(t*pi*.72))*(1-.19*t)
            h=.079*(1-t)+.025*t+.082*sin(pi*t)
            rows.append([(rad*cos(a+w*q),rad*sin(a+w*q),h+z*(.06+.11*sin(pi*t))) for rad,q,z in
                         [(r,-.55,-.22),(r,-.48,.02),(r,.15,.65),(r,.58,.74),(r,.61,.43),(r,-.21,-.22)]])
        plated_skin("Blade with copper heat path "+str(j+1),rows,"GateViolet" if j%3 else "VioletAlloy","RotorCopper",2)
    g.finish("Eleven swept heat-exchanger blades and peripheral flux ring")


def water_jet():
    d.group("B07SpringJet",(0,0,0));g=d.Sections()
    for strand in range(7):
        angle=tau*strand/7
        rows=[]
        for j in range(27):
            t=j/26;aa=angle+.81*t;offset=.064+.29*t+.16*t*t
            x=offset*cos(aa);y=offset*sin(aa);z=(2.48+.26*sin(angle*3+.3))*t-1.51*t*t
            rad=(.132*(1-t)**.63+.013)*(1+.18*sin(t*22+angle))
            rows.append([(x+rad*cos(k*tau/9),y+rad*sin(k*tau/9),z+.023*sin(k*2+angle+t*3)) for k in range(9)])
        g.strip("MineralSpring",rows)
        for k in (1,5):
            g.strip("SpringSpume",[[Vector(row[k]).lerp(Vector(row[k+1]),.12),Vector(row[k]).lerp(Vector(row[k+1]),.37)]
                                   for row in rows[3:-2]],loop=False,caps=False)
        for q in range(4):
            t=.58+q*.115
            rad=.024+.012*(q%2)
            a=angle+.82*t
            cx=(.33+.23*t)*cos(a);cy=(.33+.23*t)*sin(a);height=(2.94+.35*sin(angle*3)) * t-2.13*t*t
            g.strip("SpringSpume",[[(cx+rad*rr*cos(k*tau/7),cy+rad*rr*sin(k*tau/7),height+zz*rad)
                                    for k in range(7)] for rr,zz in [(.12,-1.45),(.86,-.43),(1,.23),(.31,1.32)]])
    for j in range(7):
        r=.14+j*.087
        ring(g,"SpringSpume",(0,0,0),[(r,.014),(r+.021,.024),(r+.036,.008),(r+.019,-.002)],
             28,j*1.2,j*1.2+2.8)
    g.finish("Rising spring and broken standing waves")


def collecting_gallery(g,metal):
    if metal:
        # A shared coolant sump receives the three axial cartridges below their transparent rims.
        def section(x,scale):
            return [(x,-12.12+y*scale,z) for y,z in [(-1.59,-2.80),(-1.26,-2.61),(.95,-2.61),
                    (1.40,-2.84),(1.44,-3.15),(1.11,-3.76),(.63,-3.97),(-1.18,-3.97),(-1.55,-3.62)]]
        g.strip("GateViolet",[section(x,s) for x,s in [(123.47,.48),(123.85,.89),(124.4,1),(129.93,1),(130.5,.87),(130.84,.40)]])
        for y in [-11.13,-12.02,-13.12]:
            d.strut("Pipe under the shared heat sink",[(123.62,y,-3.4),(124.26,y,-3.63),(128.83,y,-3.64),(130.53,y,-3.34)],
                    [.12,.15,.15,.11],[.15,.20,.20,.14],"RotorCopper")
    else:
        # The three cut-stone spouts feed a continuous open channel, then spill back to the ravine.
        def centre(x):
            return Vector((x,-9.91-.27*((x-127.18)/4)**2,-1.02+.027*(x-127.2)))
        profile=[(-.37,.17),(-.265,.215),(-.190,.121),(-.17,-.021),(.17,-.021),(.20,.114),
                 (.265,.197),(.37,.155),(.335,-.195),(.23,-.273),(-.24,-.273),(-.34,-.194)]
        length=8.02
        for j in range(11):
            x0=123.09+j*length/11+.008;x1=123.09+(j+1)*length/11-.008
            g.strip("PaleCut" if j%4==2 else "BlueFlag",
                    [[centre(x)+Vector((0,y,h)) for y,h in profile] for x in [x0,x0+.035,x1-.035,x1]])
        stream=[centre(123.09+i*length/48) for i in range(49)]
        g.strip("MineralSpring",[[p+Vector((0,-.187,.012)),p+Vector((0,.190,.012))] for p in stream],loop=False,caps=False)
        for u in [-.13,.073]:
            g.strip("SpringSpume",[[p+Vector((0,u+.025*sin(i*.49),.015)),p+Vector((0,u+.025*sin(i*.49)+.012,.015))]
                                   for i,p in enumerate(stream)],loop=False,caps=False)
        spill=d.path([stream[0],stream[0]+Vector((-.28,.01,-.10)),stream[0]+Vector((-.59,.04,-.79)),
                      stream[0]+Vector((-.81,.13,-2.9)),stream[0]+Vector((-.83,.24,-4.7))],7)
        g.strip("MineralSpring",[[p+Vector((0,-.19,0)),p+Vector((0,.18,0))] for p in spill],loop=False,caps=False)
        for j in range(3):
            x=125.+j*2.22;top=centre(x)
            d.strut("Cantilever saddle beneath the carved channel",[(x,-12.08,-2.58),(x,-11.51,-2.47),(x,-10.50,-1.65),top+Vector((0,0,-.28))],
                    [.17,.16,.16,.23],[.23,.20,.19,.21],"CloudLimestone")


def station(side):
    metal=side=="Iron";prefix="Gravity" if metal else "Cloud"
    d.group(prefix+"B07Wells",(127.2,-11.8,-.6));g=d.Sections()
    collecting_gallery(g,metal)
    for i in range(3):
        x=125.+i*2.22;y=-12.1;z=-.45
        if metal:
            ring(g,"GateViolet",(x,y,z),[(.67,-.22),(.79,-.24),(.81,-.40),(.76,-2.49),(.67,-2.61)])
            for k in range(8):
                a=tau*k/8+.06
                ring(g,"AmberGlass" if k%2 else "ThermalPulse",(x,y,z),
                     [(.81,-.48),(.819,-.52),(.799,-1.86),(.784,-1.94)],9,a,a+.46)
            for r,h in [(1.02,.03),(1.04,-.22),(.989,-1.70),(1.09,-2.97)]:
                ring(g,"RotorCopper",(x,y,z),[(r-.08,h-.071),(r,h-.04),(r+.021,h),(r,h+.057),(r-.08,h+.06)])
            ring(g,"DichroicGlass",(x,y,z),[(.977,-.30),(.997,-.30),(.971,-2.9),(.946,-2.91)])
            for j in range(16):
                a=tau*j/16
                def p(r,h,tw=0):return (x+r*cos(a+tw),y+r*sin(a+tw),z+h)
                member(g,"VioletAlloy",p(1.01,-2.99,-.065),p(1,-.24),.055,.097)
                if j%2==0:member(g,"ThermalPulse",p(.87,-2.64,.09),p(.86,-.43,.10),.021,.041)
            ring(g,"VioletAlloy",(x,y,z),[(.08,.16),(.18,.18),(.20,.29),(.16,.43),(.13,.55)])
            ring(g,"RotorCopper",(x,y,z),[(.20,.57),(.29,.61),(.31,.78),(.21,.93),(.19,1.35)])
            ring(g,"FootfallOptic",(x,y,z),[(.296,.69),(.316,.70),(.316,.726),(.299,.731)])
            arm=[(x,y-.05,z+1.15),(x,y-.02,z+1.62),(x,y-.22,z+1.97),(x,y-.83,z+2.33),(x,y-1.18,z+2.48)]
            d.strut("Hanging heat collector "+str(i+1),arm,[.32,.27,.29,.40,.56],[.29,.25,.30,.37,.49],"GateViolet")
        else:
            ring(g,"KarstStratum",(x,y,z),[(.56,-4.72),(.74,-4.46),(.82,-2.96),(.87,-.86),(.95,-.69),(.93,-.44)])
            for j in range(10):
                a=tau*j/10+.016;b=tau*(j+1)/10-.014;ir=.76+.012*sin(j*2.3+i)
                ring(g,"AncientJade" if (i+j)%4 else "SpringJade",(x,y,z),
                     [(ir,-.58),(1.00,-.55),(1.06,-.23),(1.045,-.06),(1.01,.018),
                      (ir+.025,.025-.046*((j+2*i)%5==0)),(ir,-.075)],10,a,b)
                ring(g,"PaleCut",(x,y,z),[(1.032,-.32),(1.054,-.307),(1.058,-.292),(1.037,-.296)],
                     9,a+.026,b-.026)
            ring(g,"MineralSpring",(x,y,z),[(.02,-.105),(.71,-.103),(.757,-.066),(.75,-.14)],72)
            # A cut spout meets an open U-channel at the correct level below the water lip.
            pts=d.path([(x,y+.82,z-.10),(x+.04,y+1.16,z-.16),(x+.06,y+1.62,z-.41),
                        (x+.17,y+2.10,z-.48)],6)
            rows=[[(p.x+dx,p.y,p.z+h) for dx,h in [(-.20,.08),(-.14,.09),(-.10,-.016),
                  (.10,-.016),(.15,.09),(.20,.08),(.16,-.10),(-.16,-.10)]] for p in pts]
            g.strip("AncientJade",rows)
            g.strip("MineralSpring",[[p+Vector((-.12,0,-.002)),p+Vector((.12,0,-.002))] for p in pts],loop=False,caps=False)
    # Narrow outer walkway is curved around the wells. Its three cantilevered supports are visible from the book rest.
    for j in range(3):
        x=125.+j*2.22
        if metal:
            d.strut("Outer heat gallery corbel",[(x,-15.,-3.6),(x,-14.7,-1.2),(x,-14.25,.77),(x,-13.10,1.97)],
                    [.34,.29,.205,.58],[.44,.43,.27,.48],"GravityAlloy")
        else:
            d.strut("Dovetailed spring gallery corbel",[(x,-15.3,-3.8),(x,-14.71,-1.6),(x,-14.33,.07),(x,-13.1,1.94)],
                    [.48,.49,.39,.57],[.53,.60,.49,.63],"CloudLimestone")
    pts=d.path([(121.7,-14.45,2.02),(124.7,-14.21,2.06),(127.6,-14.13,2.08),(131.2,-14.67,2.02)],9)
    g.strip("GateViolet" if metal else "PaleCut",[[(p.x,p.y+dy,p.z+h) for dy,h in
            [(-.45,-.27),(.5,-.27),(.71,-.06),(.66,.02),(-.54,.02)]] for p in pts])
    for i in range(0,len(pts)-1,3):
        p,q=pts[i],pts[min(len(pts)-1,i+3)]
        if metal:
            g.strip("DichroicGlass",[[v+Vector((0,-.44,.04)),v+Vector((0,-.47,.04)),
                                     v+Vector((0,-.45,.72)),v+Vector((0,-.42,.74))] for v in (p,q)])
        member(g,"WarmTitanium" if metal else "PaleCut",p+Vector((0,-.45,.76)),q+Vector((0,-.45,.76)),.064,.083)
        member(g,"VioletAlloy" if metal else "CloudLimestone",p+Vector((0,-.45,.03)),p+Vector((0,-.45,.79)),
               .084 if metal else .165,.095 if metal else .15)
    g.finish(prefix+" three well basins and observation gallery")


def reader(metal):
    prefix="Gravity" if metal else "Cloud"
    x,y,z=124.85,-2.62,2.40
    d.group(prefix+"B07Reader",(x,y,z));g=d.Sections()
    for side in (-1,1):
        points=[(x+.03,y+side*.47,z+.016),(x+.16,y+side*.40,z+.33),(x+.36,y+side*.32,z+.78),
                (x+.34,y+side*.45,z+1.13)]
        d.strut("Reader twin "+("flying cheek" if metal else "cut stone cheek"),points,
                [.17,.13,.086,.13],[.22,.14,.10,.13],"GateViolet" if metal else "BlueFlag",.16*side)
    sections=[(.01,.39,.31),(.11,.47,.37),(.17,.51,.46),(.21,.48,.48)]
    for k,(h,a,b) in enumerate(sections[:-1]):
        hh,aa,bb=sections[k+1]
        g.strip(("RotorCopper" if k==1 else "VioletAlloy") if metal else ("AncientJade" if k==1 else "PaleCut"),
                [[(x+.28+ax*wa,y+ay*wb,z+1.13+he+ax*.075) for ax,ay in
                 [(-1,-.83),(-.82,-1),(.70,-1),(1,-.64),(1,.6),(.73,1),(-.78,1),(-1,.75)]]
                 for he,wa,wb in [(h,a,b),(hh,aa,bb)]])
    for j in range(3):
        p=(x+.29,y+(.22-j*.22),z+1.358)
        ring(g,"FootfallOptic" if metal else "SpringJade",p,[(.031,0),(.056,0),(.062,.015),(.037,.023)],28)
    aerial_text(prefix+" inspection reading","B-07 · 186°C" if metal else "北井听泉",
                (x-.22,y,z+1.325),.57 if metal else .43,"FootfallOptic" if metal else "SpringJade")
    g.finish(prefix+" B07 instrument sill")


if __name__=="__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system="METRIC"
    gate();projection();station("Iron");station("Cloud");reader(True);reader(False);rotor();water_jet()
    d.save_world("NorthBridgeMachinery")
