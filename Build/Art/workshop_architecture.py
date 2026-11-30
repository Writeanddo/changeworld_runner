from meshkit import *

def ibeam(a,b,w,h):
    a,b=Vector(a),Vector(b);q=(b-a).to_track_quat('X','Z');up=q @ Vector((0,0,h*.445))
    for shift in [up,-up]:beam(a+shift,b+shift,w,h*.11,"BluedSteel")
    beam(a,b,w*.19,h*.87,"MillSteel")
def gallery(bridge=False):
    length,half,height=(1000,223,206) if bridge else (500,92,152)
    z=-237 if bridge else 0;step=length/6
    for s in [-1,1]:
        y=s*half
        for h in [0,height]:ibeam((-length/2,y,z+h),(length/2,y,z+h),22,28)
        for j in range(6):
            x=-length/2+j*step
            beam((x,y,z+8),(x+step,y,z+height-8),12,15,"MillSteel")
            beam((x,y,z+height-8),(x+step,y,z+8),6,8,"DarkCopper")
        for h in [0,height]:
            riv=orb((-length*.5,y+s*12,z+h),(4.1,2.9,4.1),"DarkCopper",0);array(riv,25,(length/24,0,0))
        if bridge:
            for x in [-488,488]:ibeam((x,y,-1060),(x,y,-27),47,59)
        else:
            for off in [0,26]:
                pin((-254,y*.64,-23-off),(254,y*.64,-23-off),12,12,"DarkCopper",18)
    for j in range(7):
        x=-length*.5+j*step;ibeam((x,-half,z),(x,half,z),17,22)
    if not bridge:box((0,0,-6),(503,191,15),"FoundryStone",2)
def arch():
    for i in range(25):
        a=i*pi/25+.002;b=(i+1)*pi/25-.002
        rows=[]
        for y in [-273,273]:
            rows.append([(486*cos(a),y,-495+417*sin(a)),(486*cos(b),y,-495+417*sin(b)),(535*cos(b),y,-495+470*sin(b)),(535*cos(a),y,-495+470*sin(a))])
        bevel(cage("Dressed arch voussoir",rows,"LimeStone" if i%4 else "CutStone",0),2.0)
    for s in [-1,1]:
        for course in range(6):
            box((s*491,0,-1015+course*90),(141+(course==5)*21,560,87),"CutStone" if course%3 else "LimeStone",4.6)
        # Spandrel blocks rise to the deck without filling in the opening.
        for j in range(5):
            x=s*(225+j*64);zb=-495+473*math.sqrt(max(.014,1-(abs(x)/535)**2))
            if zb<-38:box((x,0,(zb-30)/2),(61,526,-30-zb),"CutStone",2.5)
    box((0,0,-26),(1005,566,19),"LimeStone",3.1)
def parapet():
    for x in [-118.5,118.5]:
        lathe("Lotus pier",(x,0,0),[(0,17),(6,19),(12,15),(18,12),(65,11),(76,14),(81,15),(86,10),(91,14),(98,17),(105,13),(115,4),(119,1)],"LimeStone",12,1)
    for z,w,h in [(13,20,13),(23,13,7),(70,17,12),(80,21,9)]:box((0,0,z),(237,w,h),"LimeStone",2)
    fascia=box((0,0,46),(212,10,43),"CutStone",2.1)
    cutter=pin((-75,-12,47),(-75,12,47),14,14,"CutStone",24)
    # Repeated openwork holes, carved in one Boolean pass.
    for x in [-76,-25,26,77]:
        ob=cutter if x==-76 else pin((x,-12,47),(x,12,47),13,13,"CutStone",24)
        cut(fascia,ob)
        for s in [-1,1]:
            path([(x-22,s*7,32),(x-17,s*8.5,47),(x-8,s*8.5,60),(x+3,s*8.5,65),(x+19,s*7,57)],2.3,"LimeStone")
def roof(p,span):
    x,y,z=p
    def coord(u,v,s):
        return (x+span*.53*u*(.70+.30*v),y+s*span*.51*v,z+span*(.30*(1-v)**1.75+.115*abs(u)**3*v*v))
    for s in [-1,1]:
        bm=bmesh.new();rows=[[bm.verts.new(coord(i/8-1,j/7,s)) for i in range(17)] for j in range(8)]
        for a,b in zip(rows,rows[1:]):
            for i in range(16):bm.faces.new((a[i],a[i+1],b[i+1],b[i]) if s>0 else (b[i],b[i+1],a[i+1],a[i]))
        o=mesh("Swept pantile bedding",bm,"Tile",True);subdiv(o,1)
        m=o.modifiers.new("Deep eave soffit",'SOLIDIFY');m.thickness=span*.023
        for i in range(19):
            u=i/9-1;path([coord(u,j/4,s) for j in range(5)],span*.009,"Tile",name="Half-round tile course",resolution=3)
        path([coord(i/8-1,1,s) for i in range(17)],span*.018,"Bough",name="Cambered fascia",resolution=3)
        for side in [-1,1]:
            tip=coord(side,1,s);path([coord(side,.5,s),coord(side,.82,s),tip,(tip[0]+side*span*.035,tip[1]+s*span*.028,tip[2]+span*.057)],span*.012,"AntiqueGold",[1,1,.79,.13])
    path([coord(-1,0,1),coord(-.55,0,1),coord(0,0,1),coord(.55,0,1),coord(1,0,1)],span*.021,"AntiqueGold")
def lantern(cloud,post):
    lift=153 if post else 0
    if post:
        lathe("Socket and column",(0,0,0),[(0,24),(6,25),(9,20),(15,15),(18,11),(107,8),(114,14),(120,14),(126,22),(131,20)],"CutStone" if cloud else "BluedSteel",16)
    if cloud:
        lathe("Silk lantern panes",(0,0,lift),[(-21,12),(-15,20),(5,22),(19,17),(22,14)],"LampJade",8,0)
        for i in range(8):
            a=i*pi/4;path([(14*cos(a),14*sin(a),lift-23),(22*cos(a),22*sin(a),lift-6),(21*cos(a),21*sin(a),lift+9),(16*cos(a),16*sin(a),lift+23)],1.45,"AntiqueGold")
        for z,r in [(-22,16),(-17,21),(2,23),(21,19)]:ring((0,0,lift+z),r,r,1.35,"AntiqueGold")
        roof((0,0,lift+22),59)
        for i in [-1,0,1]:path([(i*3,0,lift-22),(i*3.3,1,lift-31),(i*3.7,-2,lift-47)],.87,"Vermilion",[1,.85,.25])
    else:
        lathe("Finned luminaire",(0,0,lift),[(-20,14),(-17,21),(-10,22),(-7,17),(15,12),(21,8)],"MillSteel",24)
        for z,r in [(-14,22),(-6,20),(1,18),(8,16)]:ring((0,0,lift+z),r,r,1.65,"BluedSteel")
        orb((0,0,lift-19),(15,15,4.0),"LampGlass",1)
        for i in [-1,1]:beam((0,i*21,lift-8),(0,i*21,lift+28),6,6,"DarkCopper")
        box((0,0,lift+28),(8,48,6),"BluedSteel")
def building(cloud,lookout=False):
    for k in range(3):box((0,0,12+k*17),(480-k*24,465-k*24,24),"CutStone" if cloud else "FoundryStone",4)
    for level in range(3):
        z=56+level*247;span=425-level*66
        box((0,0,z),(span*1.08,span*1.04,22),"Bough" if cloud else "MillSteel",4)
        for sx in [-1,1]:
            for sy in [-1,1]:
                x=sx*span*.39;y=sy*span*.39
                if cloud:
                    lathe("Vermilion tapered pillar",(x,y,z+8),[(0,17),(8,18),(16,12),(175,10),(184,15),(192,15)],"Bough",20)
                    for j in range(3):
                        box((x+sx*j*5,y,z+166+j*10),(26+j*18,31,11),"Vermilion",2)
                        box((x,y+sy*j*6,z+171+j*10),(26,32+j*18,9),"Bough",1.7)
                    beam((x,y,z+129),(x+sx*37,y+sy*36,z+197),12,14,"Bough")
                else:
                    ibeam((x,y,z),(x,y,z+216),27,32)
                    for j in [19,156]:box((x,y,z+j),(43,43,8),"DarkCopper",1.5)
        if cloud:
            for s in [-1,1]:
                box((0,s*span*.37,z+155),(span*.76,13,18),"Vermilion")
                array(box((-span*.30,s*span*.35,z+75),(7,7,100),"Bough",1.1),7,(span*.1,0,0))
                box((0,s*span*.35,z+65),(span*.70,8,7),"Bough",1.2)
            roof((0,0,z+198),span*1.32)
        else:
            core=box((0,0,z+103),(span*.68,span*.62,195),"BluedSteel",7)
            for s in [-1,1]:
                array(box((-span*.265,s*span*.318,z+119),(span*.079,5,69),"WindowGlass",1.8),6,(span*.106,0,0))
                array(box((-span*.28,s*span*.331,z+51),(span*.14,7,5),"MillSteel",1),5,(span*.14,0,0))
                for j in range(3):pin((-span*.42,s*(span*.27+j*9),z+20),(-span*.42,s*(span*.27+j*9),z+189),5,5,"DarkCopper",16)
            box((0,0,z+211),(span*1.1,span*1.04,19),"MillSteel",3)
    if cloud:lathe("Roof finial",(0,0,810),[(0,18),(11,15),(24,21),(40,10),(53,13),(86,2)],"AntiqueGold",20)
    else:
        lathe("Beacon machinery",(0,0,754),[(0,89),(8,96),(18,75),(38,71),(57,44),(70,42)],"MillSteel",32)
        for j in [-1,0,1]:pin((j*21,0,786),(j*21,0,862+24*(j==0)),7,2,"GuideIce",16)
def bell():
    o=lathe("Resonator cast in bronze",(0,0,0),[(0,107),(2,122),(7,126),(12,123),(18,113),(33,104),(60,97),(111,84),(150,69),(171,54),(182,33),(187,12)],"AntiqueGold",56,2)
    cut(o,pin((0,0,-8),(0,0,160),108,41,"DarkCopper",48))
    for z,r in [(10,124),(21,113),(61,98),(126,80),(155,68)]:ring((0,0,z),r,r,2.2,"DarkCopper")
    for j in range(12):
        a=j*pi/6
        pts=[((92-8*t)*cos(a+.09*sin(t*pi)),(92-8*t)*sin(a+.09*sin(t*pi)),79+41*t) for t in [0,.25,.5,.75,1]]
        path(pts,2.4,"DarkCopper")
        for k in range(3):orb(((87-k*4)*cos(a),(87-k*4)*sin(a),100+k*13),(3.1,3.1,3.1),"AntiqueGold",0)
    ring((0,0,192),18,20,5,"DarkCopper","Y");orb((0,0,-7),(16,16,24),"DarkCopper")
def valve():
    box((0,0,7),(148,138,14),"MillSteel",3);base=box((0,0,102),(105,77,176),"BluedSteel",6)
    cut(base,box((0,-38,116),(79,17,103),"BluedSteel",8))
    for s in [-1,1]:
        pin((s*63,0,55),(s*63,0,143),9,9,"DarkCopper")
        for x in [-59,59]:pin((x,s*52,12),(x,s*52,20),7,7,"AntiqueGold",12)
    ring((0,-52,119),43,43,5.4,"Vermilion","Y")
    for i in range(6):
        a=i*pi/3;path([(6*cos(a),-50,119+6*sin(a)),(25*cos(a+.09),-48,119+25*sin(a+.09)),(42*cos(a),-52,119+42*sin(a))],3.3,"DarkCopper")
    pin((0,-36,119),(0,-58,119),12,10,"AntiqueGold")
    lathe("Manometer housing",(0,0,189),[(0,19),(6,20),(15,16)],"MillSteel",24);beam((18,-12,182),(41,-12,220),8,8,"AntiqueGold");orb((42,-12,221),(11,9,7),"HazardCoil")
def anchor():
    base=box((0,0,3),(77,49,18),"BluedSteel",5);cut(base,pin((0,0,-18),(0,0,23),11,11,"MillSteel",24))
    ring((0,0,-11),24,31,5.6,"AntiqueGold","Y")
    for s in [-1,1]:
        box((s*31,0,1),(7,38,9),"GuideIce",1.4)
        for y in [-17,17]:pin((s*29,y,10),(s*29,y,14),3.7,3.7,"DarkCopper",12)
def inspector():
    body("Work coat",[(-13,0,103,11,23),(-5,0,113,26,35),(10,0,115,24,34),(18,0,112,8,22)],"BluedSteel")
    orb((1,0,158),(14,13,19),"DarkCopper");orb((0,0,168),(17,17,10),"AntiqueGold")
    for s in [-1,1]:
        for p,r in [([(0,s*13,88),(4,s*14,49),(2,s*15,9)],[(12,12),(9,9),(7,7)]), ([(0,s*24,134),(6,s*31,107),(12,s*29,86)],[(10,10),(7,7),(5,6)])]:
            skin("Tailored workwear",p,r,[(0,1),(1,2)],"CharcoalHide")
        box((7,s*15,6),(26,15,11),"BluedSteel",3)
def bay():
    box((0,0,0),(1.5,100,100),"PumpBay",.16)
def stock(roundbar=False):
    if roundbar:pin((0,0,-50),(0,0,50),50,50,"MillSteel",32,1.4)
    else:box((0,0,0),(100,100,100),"MillSteel",1.15)
def rail():
    for y in [-59,59]:
        ibeam((-200,y,0),(200,y,0),25,27)
        box((0,y,16),(400,8,4),"GuideIce",1.0)
    for x in [-150,-50,50,150]:
        box((x,0,-18),(17,167,12),"DarkCopper",2)
        for y in [-59,59]:pin((x,y+15,-12),(x,y+15,-5),4,4,"AntiqueGold",12)
def gate():
    for y in [-260,260]:
        lathe("Stone gate pier",(0,y,0),[(0,41),(15,42),(18,34),(37,31),(42,23),(300,21),(318,26)],"CutStone",16)
        for j in range(3):box((0,y,302+j*11),(70+j*24,71+j*45,14),"Bough",2)
    box((0,0,339),(77,645,37),"Vermilion",4)
    roof((0,0,358),205)
makers={"RivetSpan":lambda:gallery(True),"TransferGallery":gallery,"RiverArch":arch,"CarvedParapet":parapet,"BellLookout":lambda:building(True,True),"SonarLookout":lambda:building(False,True),"JadeLantern":lambda:lantern(True,True),"ServiceLight":lambda:lantern(False,True),"PalaceDrop":lambda:lantern(True,False),"FloodSpot":lambda:lantern(False,False),"Bell":bell,"ValveStand":valve,"MagnetSocket":anchor,"Inspector":inspector,"FacadeBay":bay,"CutStock":stock,"TurnedPipe":lambda:stock(True),"FreightRail":rail,"CloudGate":gate}

