from meshkit import *

from bridge_sculpt import cuff as glove, spider, lizard as reptile

def crystal():
    rows=[]
    for z,r,twist in [(-1.5,.25,0),(-.84,1.99,.22),(.11,2.62,0),(1.20,2.03,.23),(2.14,.83,.04),(2.41,.19,.18)]:
        rows.append([(r*cos(i*2*pi/9+twist)*.93,r*sin(i*2*pi/9+twist),z+.09*cos(3*i)) for i in range(9)])
    o=cage("Rose cut bicolour tourmaline",rows,"Signal",0)
    m=o.modifiers.new("Brilliant facets",'TRIANGULATE')
    for f in o.data.polygons:f.use_smooth=False
    bevel(o,.034,2)

def hydraulic(a,b,r):
    a,b=Vector(a),Vector(b);q=a.lerp(b,.56)
    pin(a,q,r,r*.91,"BluedSteel",16);pin(q,b,r*.58,r*.48,"AntiqueGold",16)
    for t in [.13,.50]:pin(a.lerp(b,t),a.lerp(b,t+.045),r*1.12,r*1.12,"DarkCopper",16)
def hound():
    body("Tapered ribcage",[(-95,0,77,8,10),(-77,0,79,25,25),(-42,0,86,28,30),(-13,0,96,24,26),(23,0,96,37,38),(51,0,100,31,39),(66,0,111,21,26)],"CharcoalHide")
    for i,(x,w,z) in enumerate([(-69,51,87),(-39,56,92),(-9,62,101),(22,72,105),(45,57,110)]):
        plate((x,0,z),(46,w,22),"MillSteel" if i%2 else "BluedSteel",.05)
    body("Optical skull",[(48,0,116,16,20),(67,0,127,23,23),(88,0,127,25,24),(104,0,118,20,15),(128,0,112,13,10),(134,0,113,8,7)],"BluedSteel")
    beam((91,-20,128),(109,0,126),8,5,"HazardCoil");beam((109,0,126),(91,20,128),8,5,"HazardCoil")
    for s in [-1,1]:
        plate((68,s*15,140),(29,11,22),"MillSteel",s*.22)
        path([(-72,s*24,79),(-39,s*27,76),(9,s*28,83),(50,s*29,109)],3.4,"DarkCopper")
        for front in [-1,1]:
            x=front*56;a=(x,s*25,88);k=(x+(-24 if front<0 else -11),s*35,51);h=(x+(13 if front<0 else -3),s*38,23);f=(x+(5 if front<0 else 13),s*37,7)
            orb(a,(20,15,25),"MillSteel");hydraulic(a,k,10);orb(k,(10,10,10),"DarkCopper");beam(k,h,11,12,"BluedSteel");hydraulic(h,f,5)
            plate((f[0]+5,f[1],2),(32,19,10),"CharcoalHide")
            for j in [-1,0,1]:pin((f[0]+11,f[1]+j*5,7),(f[0]+23,f[1]+j*5,3),3,1,"AntiqueGold",12)
    path([(-76,0,86),(-100,1,91),(-118,6,111),(-142,12,124)],7,"BluedSteel",[1.2,1,.6,.19])

    for s in [-1,1]:
        path([(-72,s*22,102),(-32,s*26,111),(20,s*30,127),(48,s*21,132)],1.75,"AntiqueGold",name="Canine armour edge")
        path([(82,s*21,124),(99,s*19,119),(119,s*13,116)],2.4,"GuideIce",[.3,1,.3],name="Tracking optic")
        for x in [-51,-32,-13,6]:
            beam((x,s*27,99),(x+8,s*27,84),2.8,4,"MillSteel")
        for x in [95,105,115]:
            pin((x,s*10.5,107),(x+1,s*10,101),1.8,.35,"AntiqueGold",12)

def guardian():
    surface(body("Haunch and raised lion chest",[(-74,0,43,13,23),(-56,0,51,41,41),(-31,0,54,46,48),(1,0,67,37,42),(31,0,85,42,58),(58,0,104,34,49),(66,0,119,17,26)],"CutStone"),11,2.7)
    body("Brow and muzzle",[(34,0,124,22,28),(53,0,142,35,35),(79,0,146,37,33),(95,0,139,30,25),(109,0,130,24,14),(118,0,130,13,9)],"LimeStone")
    for s in [-1,1]:
        orb((91,s*25,150),(9,6,5),"HazardCoil");path([(78,s*32,154),(90,s*31,159),(99,s*22,156)],4,"CutStone")
        orb((102,s*12,131),(15,15,10),"LimeStone")
        orb((52,s*27,162),(13,12,16),"CutStone");orb((52,s*31,165),(8,7,9),"DarkCopper")
        for x in [-40,52]:
            a=(x,s*26,72);k=(x+(-20 if x<0 else 1),s*36,44);f=(x+(13 if x<0 else 9),s*35,11)
            skin("Carved weight-bearing limb",[a,k,f,(f[0]+16,f[1],8)],[(22,21),(18,17),(12,10),(14,9)],[(0,1),(1,2),(2,3)],"CutStone")
            for j in [-1,0,1]:orb((f[0]+16,f[1]+j*7,7),(10,6,5.6),"LimeStone")
        for j in range(8):
            x=38+j*3;z=90+j*9;y=s*(31+11*sin(j*.43))
            path([(x+14,y*.74,z+14),(x,y,z+11),(x-9,y*1.13,z),(x-7,y*1.02,z-10),(x-15,y*.98,z-16)],9.1,"LimeStone" if j%3 else "CutStone",[1,1.15,1,.62,.09],name="Carved flame mane")
        path([(26,s*36,100),(17,s*39,83),(26,s*40,77),(19,s*35,64)],1.7,"HazardCoil")
    orb((112,0,138),(8,12,6),"DarkCopper")
    path([(-56,0,54),(-92,8,65),(-116,12,101),(-100,7,128),(-78,1,124),(-79,0,107)],12,"CutStone",[1.4,1,.84,.8,.72,.41])
    orb((-79,0,107),(12,10,14),"LimeStone")

    for s in [-1,1]:
        for j in range(7):
            z=94+j*10;x=42+j*3;y=s*(38+8*sin(j*.50))
            scroll=[(x-10+8*cos(t*.51),y+s*2*sin(t*.5),z+8*sin(t*.51)) for t in range(11)]
            path(scroll,3.25,"CutStone",[.35,.7,1,1,1,1,1,.9,.7,.48,.18],name="Incised mane scroll")
        path([(90,s*14,132),(100,s*18,122),(110,s*13,119),(116,s*6,125)],2.6,"RootBark",[.4,1,1,.22])
        pin((102,s*17,126),(102,s*16,116),3.2,.6,"LimeStone",18)
        path([(54,s*22,168),(57,s*32,173),(63,s*37,177),(66,s*32,159)],4.7,"LimeStone",[1,.92,.36,.65])
        for j in range(4):
            z=92+j*10
            path([(59,s*31,z+10),(68,s*24,z+3),(71,s*11,z-4)],3.8,"LimeStone",[.22,1,.20])
    for j in [-1,0,1]:
        path([(64,j*10,169),(73,j*10,177),(85,j*9,169),(90,j*8,162)],2.8,"CutStone",[.16,1,1,.21])

def tree(bridge=False,rootwall=False):
    rng=random.Random(350 if bridge else 739 if rootwall else 145)
    clusters=[]
    if bridge:
        for j in [-2,-1,0,1,2]:
            ys=[j*40,j*75+27,j*67-45,j*73+42,j*60+31,j*74-26,j*67,j*45]
            xs=[-148,48,330,675,998,1344,1710,2056]
            levels=[-207,-117,-61,-76,-58,-88,-65,-76]
            points=[(x,y,levels[i]-8*cos(j+i*.8)) for i,(x,y) in enumerate(zip(xs,ys))]
            path(points,71,"RootBark",[1.84,1.46,1.1,.96,1.12,1.06,.92,.76],name="Braided bridge heartwood")
            for k in range(3):
                ridge=[(x,j*66+32*sin(x*.006+j)+38*cos(x*.011+k*2+j),-15+10*sin(x*.01+k*2)) for x in range(0,2050,145)]
                path(ridge,4.1,"Bough",[.30]+[1]*(len(ridge)-2)+[.17],name="Twisting cambium")
        for side in [-1,1]:
            for j in range(3):
                x=240+j*590+(70 if side==1 else 0)
                path([(x,side*90,-44),(x+94,side*178,-118),(x+196,side*249,-219-j*8),(x+320,side*268,-231),(x+451,side*192,-121),(x+550,side*116,-49)],26,"RootBark",[1.3,1,.78,.62,.6,.78],name="Fenestrated suspended root")
                for n in range(3):
                    xx=x+130+n*96
                    path([(xx,side*(176+20*n),-94-37*n),(xx+14,side*(189+21*n),-165-46*n),(xx-14,side*(193+27*n),-245-44*n)],7,"Bough",[1,.55,.04],name="Aerial rootlet")
        for j,(x,side,reach,height) in enumerate([(86,-1,335,437),(215,1,286,329),(788,-1,256,291),(1255,1,385,431),(1770,-1,288,364)]):
            trunk=[(x-110,side*64,-92),(x,side*145,-12),(x+54,side*185,height*.34),(x+109,side*(reach-57),height*.69),(x+171,side*reach,height)]
            path(trunk,43 if j in (0,3) else 32,"RootBark",[1.6,1.27,.99,.71,.30],name="Recurved canopy leader")
            for k in range(5):
                bearing=k*1.26+j*.83;length=rng.uniform(102,168);h=height+rng.uniform(-55,62);cx=x+144+length*cos(bearing);cy=side*reach+length*sin(bearing)
                elbow=(x+105+.48*length*cos(bearing),side*(reach-34)+.45*length*sin(bearing),h-71)
                path([trunk[2],trunk[3],elbow,(cx,cy,h)],12.5,"Bough",[1.35,1,.65,.12],name="Maple canopy fork")
                for v in [-1,1]:
                    tip=(cx+v*47*cos(bearing+.7),cy+v*47*sin(bearing+.7),h+16+rng.uniform(0,22))
                    path([elbow,(cx,cy,h),tip],4.1,"Bough",[1.25,.8,.10],name="Maple leaf spray")
                    clusters.append((tip,64))
    elif rootwall:
        for j in range(7):
            x=(j-3)*19;pts=[(x-90,-460,-28),(x-40,-290,56+j*8),(x+30,-96,146+j*9),(x-11,94,121+j*5),(x+30,272,67+j*7),(x+102,450,-19)]
            path(pts,27,"RootBark",[1.55,1.29,1,.85,.65,.18],name="Buttress root")
            for k in range(3):
                a=pts[k+1];end=(a[0]+80,a[1]+47,a[2]+57)
                path([a,(a[0]+19,a[1]+25,a[2]+40),end],9,"Bough",[1,.66,.1]);clusters.append((end,15))
    else:
        for j in range(3):
            a=2*pi*j/3
            pts=[(88*cos(a),83*sin(a),-25),(32*cos(a),28*sin(a),25),(16+19*cos(a+.6),20*sin(a+.6),139),(-16+18*cos(a+1),13*sin(a+1),256),(17*cos(a),29+15*sin(a),347),(32*cos(a),42*sin(a),415)]
            path(pts,32,"RootBark",[1.5,1.43,1.07,.86,.59,.18],name="Spiralling cambium")
        for j in range(13):
            a=j*2.39996;r=rng.uniform(142,235);h=rng.uniform(328,503)
            st=(14*cos(a),17*sin(a),178+rng.random()*133);el=(r*.50*cos(a),r*.52*sin(a),h-79);end=(r*cos(a),r*sin(a),h)
            path([st,el,end],17,"RootBark",[1,.69,.12],name="Scaffold bough")
            for k in range(4):
                ang=a+(k-1.5)*.62;tip=(end[0]+56*cos(ang),end[1]+56*sin(ang),h+32+rng.random()*28)
                path([el,((el[0]+tip[0])*.5,(el[1]+tip[1])*.5,h-5),tip],5.2,"Bough",[1.6,.80,.13]);clusters.append((tip,58))
    # Bake a low-frequency bark displacement into the large woody splines.
    for o in list(col_objects()):
        if o.type=='CURVE' and o.data.bevel_depth>=24:
            t=bpy.data.textures.get("Long bark furrows") or bpy.data.textures.new("Long bark furrows",'WOOD');t.wood_type='BANDNOISE'
            import meshkit
            bpy.context.view_layer.update()
            dg=bpy.context.evaluated_depsgraph_get()
            data=bpy.data.meshes.new_from_object(o.evaluated_get(dg))
            bark=bpy.data.objects.new("Rippled bark sleeve",data);meshkit.col.objects.link(bark)
            o["tool"]=True;o.hide_render=True;o.hide_set(True)
            m=bark.modifiers.new("Growth ridges",'DISPLACE');m.texture=t;m.strength=2.8
            relax=bark.modifiers.new("Soften bark crests",'CORRECTIVE_SMOOTH');relax.use_only_smooth=True;relax.factor=.12;relax.iterations=2
    trays=[[],[],[]]
    for center,rad in clusters:
        for i in range(54 if bridge else 51 if not rootwall else 26):
            a=rng.uniform(0,2*pi);r=rad*math.sqrt(rng.random());p=(center[0]+r*cos(a),center[1]+r*sin(a),center[2]+rng.uniform(-rad*.32,rad*.32))
            trays[rng.randrange(3)].append((p,rng.uniform(8,17) if not bridge else rng.uniform(12,24),rng.random()*pi*2,rng.uniform(-.9,.65)))
    for leaves,m in zip(trays,["LeafLight","Vermilion","LeafShade"]):
        if leaves:leaf_batch(leaves,m)
def col_objects():
    import meshkit
    return meshkit.col.objects
def bluff():
    rng=random.Random(411);rows=[]
    for z,rx,ry,phase in [(-111,27,27,.16),(-93,47,48,.12),(-68,62,73,.07),(-36,83,90,.04),(-15,100,101,0),(-4,104,98,.03),(0,89,83,.05),(2,62,57,.09),(2,21,22,0)]:
        rows.append([(rx*(1+.12*sin(i*4.4))*cos(i*pi/10+phase),ry*(1+.10*cos(i*5.4))*sin(i*pi/10+phase),z+rng.uniform(-4,4)) for i in range(20)])
    o=cage("Eroded stratified ledge",rows,"Karst",1);surface(o,12,7)
def briar():
    for i in range(8):
        a=(i-4)*4;pts=[(a,0,0),(a-4,34,42),(a+7,70,86+i*3),(a-2,103,136),(a+5,139,154+i*2)]
        path(pts,6.4,"RootBark",[1.4,1,.81,.54,.12])
        for j in range(1,4):
            x,y,z=pts[j];pin((x,y,z),(x+(-1)**i*12,y+15,z+24),4.7,.3,"Bough",13)
def leaves():
    r=random.Random(388);leaf_batch([((r.uniform(-53,52),r.uniform(-28,29),r.uniform(0,7)),r.uniform(9,19),r.random()*6,r.uniform(-.4,.5)) for _ in range(36)],"Vermilion")
makers={"SurveyCuff":glove,"ResonanceCrystal":crystal,"WeldSpider":spider,"Hound":hound,"Lizard":reptile,"Lion":guardian,"WindMaple":tree,"BridgeRoots":lambda:tree(rootwall=True),"TreeBridge":lambda:tree(bridge=True),"BluffShelf":bluff,"BriarHalf":briar,"LeafDrift":leaves}

