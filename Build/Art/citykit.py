"""Level authoring helpers. Lengths are centimetres and all realm geometry shares editor coordinates."""
import math,random
import json
from collections import defaultdict
from pathlib import Path
import unreal as u
V=u.Vector
IRON,CLOUD,SHARED="IRON","CLOUD","SHARED"
lib=u.EditorAssetLibrary
ed=u.get_editor_subsystem(u.EditorActorSubsystem)
levels=u.get_editor_subsystem(u.LevelEditorSubsystem)
cache={}
def asset(path):
    if path not in cache:
        cache[path]=lib.load_asset(path)
        if not cache[path]:raise RuntimeError("Missing asset "+path)
    return cache[path]
def shape(name):
    if name.startswith("/Game/"):return asset(name)
    name={"Maple":"WindMaple","Root":"BridgeRoots","Cliff":"BluffShelf","Pavilion":"BellLookout","WorksTower":"SonarLookout","RelayLamp":"ServiceLight","ShrineLamp":"JadeLantern"}.get(name,name)
    return asset("/Engine/BasicShapes/"+name if name in ["Cube","Sphere","Cylinder","Plane","Cone"] else "/Game/City/Workshop/"+name)
def material(name):return asset("/Game/City/Materials/M_"+name)
def hero_mesh(name):
    path=Path(__file__).resolve().parents[2]/"Saved/SourceArt/HeroImports.json"
    return json.loads(path.read_text(encoding="utf-8"))[name]["mesh"]
def rot(yaw=0,pitch=0,roll=0):return u.Rotator(roll=roll,pitch=pitch,yaw=yaw)
def transform(p,s,r):
    t=u.Transform();t.translation=V(*p);t.scale3d=V(*s);t.rotation=rot(*r).quaternion();return t
def spawn(cls,p=(0,0,0),r=(0,0,0)):return ed.spawn_actor_from_class(cls,V(*p),rot(*r))
def startmap(name):
    path="/Game/Maps/"+name
    if lib.does_asset_exist(path):
        if not levels.load_level(path):raise RuntimeError("Cannot load "+path)
        for a in ed.get_all_level_actors():
            if a.get_actor_label().startswith("RS_") and a.get_path_name().startswith(path+"."+name+":PersistentLevel."):ed.destroy_actor(a)
    elif not levels.new_level(path):raise RuntimeError("Cannot create "+path)
class City:
    def __init__(self,appears_after=""):
        self.items=defaultdict(list);self.n=0;self.appears_after=appears_after
        self.vista_batches=set()
    def part(self,side,mesh,mat,p,s=(1,1,1),r=(0,0,0),solid=False,after="",until=""):
        self.items[(side,mesh,mat,solid,after or self.appears_after,until)].append(transform(p,s,r))
    def box(self,side,mat,p,size,r=(0,0,0),solid=False,after="",until=""):
        self.part(side,"Cube" if mat=="Shell" else "CutStock",mat,p,tuple(x/100 for x in size),r,solid,after,until)
    def rod(self,side,mat,a,b,r1,solid=False):
        d=[b[i]-a[i] for i in range(3)];length=math.sqrt(sum(i*i for i in d));yaw=math.degrees(math.atan2(d[1],d[0]))
        pitch=math.degrees(math.atan2(d[2],math.hypot(d[0],d[1])))
        self.part(side,"TurnedPipe",mat,tuple((a[i]+b[i])/2 for i in range(3)),(r1/50,r1/50,length/100),(yaw,pitch-90,0),solid)
    def girder(self,side,mat,a,b,w,h,solid=False):
        d=[b[i]-a[i] for i in range(3)];length=math.sqrt(sum(i*i for i in d))
        yaw=math.degrees(math.atan2(d[1],d[0]));pitch=math.degrees(math.atan2(d[2],math.hypot(d[0],d[1])))
        self.box(side,mat,tuple((a[i]+b[i])/2 for i in range(3)),(length,w,h),(yaw,pitch,0),solid)
    def sign(self,side,name,p,w=240,h=120,yaw=0):
        # The top face of the plane faces approaching walkers along the local -X axis.
        self.part(side,"Plane",name,p,(-w/100,h/100,1),(yaw-90,0,90))
    def node(self,kind,side,key,p,extent=(230,240,200),dest=(0,0,0),yaw=0,chapter=0,requires="",label="",words="",model=None,scale=(1,1,1),model_offset=(0,0,0),effect=None,field_scale=(1,1,1),effect_offset=(0,0,0),shell=None):
        cname="/Game/City/Blueprints/BP_"+kind
        cls=lib.load_blueprint_class(cname)
        a=spawn(cls,p,(yaw,0,0));a.set_actor_label("RS_"+key)
        for k,val in {"side":getattr(u.RealmSide,side),"key":key,"chapter":chapter,"prerequisite":requires or "None","extent":V(*extent),"destination":V(*dest),"heading":yaw,"label":label,"inscription":words}.items():a.set_editor_property(k,val)
        for part,m,sc,off in [(a.body,model,scale,model_offset),(a.effect,effect,field_scale,effect_offset)]:
            if m:
                mesh,mat=m if isinstance(m,tuple) else (m,None)
                part.set_static_mesh(shape(mesh))
                if mat:part.set_material(0,material(mat))
                part.set_relative_scale3d(V(*sc));part.set_relative_location(V(*off),False,False)
        if shell:
            local,half=shell;a.shell.set_box_extent(V(*half));a.shell.set_relative_location(V(*local),False,False)
        if kind=="Rail":
            a.track.clear_spline_points(False);a.track.add_spline_point(V(0,0,0),u.SplineCoordinateSpace.LOCAL,False)
            a.track.add_spline_point(V(*dest),u.SplineCoordinateSpace.LOCAL,True)
        return a
    def end(self,cull=0):
        for (side,mesh,mat,solid,after,until),transforms in self.items.items():
            a=spawn(u.RealmBatch);a.set_actor_label("RS_"+side+"_"+mesh.rsplit("/",1)[-1].split(".")[0]+"_"+str(mat)+"_"+str(self.n));self.n+=1
            a.set_editor_property("side",getattr(u.RealmSide,side));a.set_editor_property("solid",solid)
            if after:a.set_editor_property("appears_after",after)
            if until:a.set_editor_property("disappears_after",until)
            comp=a.pieces;comp.set_static_mesh(shape(mesh));comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            if (side,mesh,mat,solid,after,until) in self.vista_batches:a.tags=["BridgeVista"]
            if mesh=="SteelDeck":a.set_editor_property("tags",["WetDeck"])
            if mat=="Shell":a.set_editor_property("tags",["ProbeShell"])
            elif mat:
                comp.set_material(0,material(mat))
                if mat=="WetDeck":a.set_editor_property("tags",["WetDeck"])
            if cull:comp.set_cull_distances(cull-900,cull)
            comp.add_instances(transforms,False,False,False)
            if mesh in ["Sphere","Plane"] or mat in ["Ice","Pink","Amber","SkyIron","SkyCloud"]:comp.set_cast_shadow(False)
        levels.save_current_level()
    def deck(self,side,a,b,width):
        dx,dy,dz=(b[i]-a[i] for i in range(3));run=math.hypot(dx,dy);length=math.hypot(run,dz)
        yaw=math.degrees(math.atan2(dy,dx));pitch=math.degrees(math.atan2(dz,run))
        self.girder(side,"Shell",(a[0],a[1],a[2]-21),(b[0],b[1],b[2]-21),width,42,True)
        count=max(1,round(length/300))
        for j in range(count):
            f=(j+.5)/count
            self.part(side,"SteelDeck" if side==IRON else "StoneCourse",None,(a[0]+dx*f,a[1]+dy*f,a[2]+dz*f),(length/count/296,width/520,1),(yaw,pitch,0))
    def road(self,a,b,width=670,sides=(IRON,CLOUD),rails=True,styles=("steel","stone"),lamps=True,viewing_gap=None):
        x0,y0,z0=a;x1,y1,z1=b
        run=math.hypot(x1-x0,y1-y0);yaw=math.atan2(y1-y0,x1-x0);dx,dy=math.cos(yaw),math.sin(yaw)
        def pt(t,v=0,h=0):return (x0+(x1-x0)*t-dy*v,y0+(y1-y0)*t+dx*v,z0+(z1-z0)*t+h)
        n=max(1,round(run/300));deg=math.degrees(yaw)
        for side in sides:
            iron=side==IRON;stone=styles[1]=="stone";skin="Plate" if iron else "Stone" if stone else "Wood";rim="Iron" if iron else "Slate" if stone else "Bark"
            self.deck(side,a,b,width)
            for v in [-1,1]:
                e=v*(width/2-9);self.girder(side,rim,pt(0,e,-24),pt(1,e,-24),28,72)
                spans=[(0,1)]
                if viewing_gap and v<0:
                    cut=[max(0,min(1,(x-x0)/(x1-x0))) for x in viewing_gap]
                    spans=[(0,cut[0]),(cut[1],1)]
                if rails:
                    for a0,b0 in spans:
                        if b0-a0<.001:continue
                        self.girder(side,"Copper" if iron else "Pale" if stone else "Red",pt(a0,e,91),pt(b0,e,91),13,13)
                        if iron:self.girder(side,"Plate",pt(a0,e,47),pt(b0,e,47),7,7)
                for i in range(n+1):
                    t=i/n;cx,cy,cz=pt(t,e)
                    open_bay=viewing_gap and v<0 and viewing_gap[0]<cx<viewing_gap[1]
                    if rails and not open_bay:self.box(side,rim,(cx,cy,cz+46),(21,23,94),(deg,0,0),True)
                    if i<n and (i%4==0) and lamps and rails and not open_bay:
                        self.part(side,"RelayLamp" if iron else "ShrineLamp",None,pt(t,e*1.08,-3),(.67,.67,.67),(deg,0,0))
            for i in range(n):
                if i%3==0:
                    for e in [-1,1]:
                        q=e*width*.38
                        if iron:
                            self.girder(side,"Iron",pt(i/n,q,-57),pt(min(1,(i+2)/n),q,-410),28,33)
                            self.rod(side,"Plate",pt(i/n,q,-45),pt(i/n,q,-2040),32)
                        else:self.rod(side,"Slate",pt(i/n,q,-62),pt(i/n,q,-1990),66)
    def sky(self,seed,start,end,base=0):
        rng=random.Random(seed)
        for i in range(math.ceil((end-start)/1500)):
            x=start+i*1500
            for s in [-1,1]:
                y=s*(rng.uniform(1900,6000) if seed==17 else rng.uniform(10800,15700));w=rng.uniform(400,1100);depth=rng.uniform(420,1100);z=base-1800;h=rng.uniform(1350,4900)
                self.box(IRON,"Tar",(x,y,z+h/2),(w,depth,h));self.box(IRON,"Iron",(x,y,z+h),(w*1.13,depth*1.12,90))
                for j in range(max(1,int(h//270))):
                    zz=z+j*270
                    self.box(IRON,"Plate",(x,y,zz),(w*1.04,depth*1.04,42))
                    for k in [-.31,0,.31]:
                        self.box(IRON,"Ice" if j%4 else "Pink",(x+k*w,y-s*(depth*.5+4),zz+60),(w*.11,8,19))
                if i%3==0:self.box(IRON,"Pink",(x-w*.46,y-s*(depth*.51),z+h*.63),(16,9,h*.54))
                cx=x+rng.uniform(-650,650);cy=y*1.34;r=rng.uniform(460,900);peak=base+rng.uniform(-310,1580)
                self.part(CLOUD,"Cliff",None,(cx,cy,peak),(r/100,r*.86/100,r*.72/100),(rng.randrange(360),0,0))
                self.rod(CLOUD,"Water",(cx+r*.55,cy,peak-15),(cx+r*.66,cy,peak-910),13)
                if i%2==0:self.part(CLOUD,"Pavilion",None,(cx,cy,peak-40),(.97,.97,.97),(rng.randrange(-25,25),0,0))
                self.part(CLOUD,"Maple",None,(cx+r*.36,cy,peak+3),(1.5,1.5,1.5),(rng.randrange(360),0,0))
    def guide(self,points,chapter,targets=None):
        # Segment destinations bend the visible path. A resonance pulse points through to its next actual encounter.
        milestones=[
            [(1,"WakeStone"),(4,"RootFar"),(6,"NorthWelder"),(9,"SpringLizard"),(14,"IntoOldStreet")],
            [(3,"CraneClip"),(6,"HighLantern"),(8,"FoundryHook"),(10,"SilkMarket"),(12,"PumpClip"),(14,"MapleLamp"),(16,"ValveDavit"),(17,"ReliefValve"),(19,"OldTree"),(30,"IntoWaterworks")],
            [(4,"CanalJammer"),(5,"PipeWelder"),(8,"GorgeLantern"),(9,"GorgeCrane"),(12,"RailOne"),(14,"RailTwo"),(16,"RailThree"),(24,"IntoTower")],
            [(3,"TowerFoot"),(6,"TowerHound"),(8,"SpireHookCLOUD4"),(11,"TowerLion"),(15,"TowerSpider"),(17,"SpireHookCLOUD13"),(19,"TowerLizard"),(28,"CallHome")]]
        for i,(a,b) in enumerate(zip(points,points[1:])):
            delta=tuple(b[j]-a[j] for j in range(3))
            n=spawn(u.RealmNode,a);n.set_actor_label(f"RS_Flow_{chapter}_{i:02}")
            n.set_editor_property("kind",u.RealmKind.GUIDE);n.set_editor_property("side",u.RealmSide.SHARED)
            n.set_editor_property("chapter",chapter);n.set_editor_property("destination",V(*delta))
            if targets:
                key=targets[i]
            elif chapter==0:
                key=next(key for station,key in ((1060,"WakeStone"),(4650,"RootFar"),(6420,"NorthWelder"),
                         (9360,"SpringLizard"),(16100,"IntoOldStreet")) if b[0]<=station)
            else:
                key=next(key for limit,key in milestones[chapter] if i+1<=limit)
            n.set_editor_property("guide_target",key)
    def stop(self,key,p,ch=0,yaw=0):
        return self.node("Checkpoint",SHARED,key,p,(185,300,145),(0,0,0),yaw=yaw,chapter=ch)
    def threat(self,kind,side,key,p,yaw=0,ch=0,sculpt=None):
        models={"Spider":"WeldSpider","Hound":"Hound","Lizard":"Lizard","Lion":"Lion","Thorns":"Root"}
        fixed=kind in ("Spider","Lizard")
        ext=(110,157,115) if fixed else (125,110,130)
        n=self.node(kind,side,key,p,ext,yaw=yaw,chapter=ch,model=None if sculpt else models[kind],model_offset=(0,0,-70),
                    shell=((-19,0,4),(48,44,20)))
        if sculpt:
            n.body.set_static_mesh(None)
            n.body.set_relative_location(V(0,0,-70),False,False)
            n.set_editor_property("detailed_threat",asset(hero_mesh(sculpt)))
        if fixed:n.body.set_relative_rotation(rot(180),False,False)
        return n
