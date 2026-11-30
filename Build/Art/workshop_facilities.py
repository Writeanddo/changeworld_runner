from meshkit import *
def deck(iron):
    if iron:
        for j in range(3):
            y=(j-1)*173;box((0,y,-9),(296,169,17),"WetDeck",2)
            for x in [-133,133]:
                for yy in [-66,66]:
                    o=pin((x,y+yy,-1),(x,y+yy,1.2),3.7,3.7,"DarkCopper",12)
        for y in [-245,245]:
            box((0,y,-1.4),(292,18,4),"BluedSteel",1)
            grate=box((-124,y,1),(4,13,1.4),"MillSteel",.35);array(grate,17,(15,0,0))
    else:
        for row in range(5):
            y=(row-2)*105
            cuts=[-150,-22,150] if row%2 else [-150,-79,74,150]
            for a,b in zip(cuts,cuts[1:]):
                box(((a+b)/2,y,-10.5),(b-a-1.25,103.5,21),"NorthStone" if row!=0 else "LimeStone",1.9)
def mast(cloud):
    if cloud:
        lathe("Spring basin",(0,0,0),[(0,53),(8,57),(13,55),(19,40),(38,34),(48,22)],"CutStone",28)
        for i in range(7):
            a=i*2*pi/7;r=27
            path([(r*cos(a),r*sin(a),27),(37*cos(a+.2),37*sin(a+.2),55),(21*cos(a+.7),21*sin(a+.7),86)],5,"RootBark",[1.4,1,.31])
        orb((0,0,67),(18,18,33),"LampJade",2)
    else:
        box((0,0,7),(101,95,14),"BluedSteel",4)
        for j in range(8):lathe("Porcelain isolator",(0,0,14+j*13),[(0,20),(3,31),(7,32),(11,15)],"MillSteel",24)
        for s in [-1,1]:pin((s*35,0,10),(s*35,0,115),5,5,"DarkCopper")
        lathe("Corona discharge head",(0,0,110),[(0,21),(8,32),(16,31),(23,8)],"HazardCoil",24)
def shutoff():
    box((0,0,8),(93,144,16),"MillSteel",3)
    for y in [-49,49]:
        pin((0,y,10),(0,y,164),8,8,"DarkCopper")
        for z in [36,132]:ring((0,y,z),11,11,2,"AntiqueGold")
    box((0,0,82),(37,110,127),"BluedSteel",5)
    plate((0,0,143),(52,128,13),"MillSteel")
    ring((0,0,181),24,22,5.5,"Vermilion","Y");pin((0,0,140),(0,0,169),8,7,"AntiqueGold")
def cowl():
    lathe("Seamed copper stack cowl",(0,0,0),[(-50,48),(-48,50),(-44,50),(-41,45),(-34,45),(-6,36),(18,24),(39,14),(43,13),(46,16),(49,16)],"MillSteel",36)
    for z,r in [(-45,50),(-26,44),(43,16)]:ring((0,0,z),r,r,1.5,"DarkCopper")
    for i in range(12):
        a=i*2*pi/12
        path([(45*cos(a),45*sin(a),-38),(35*cos(a),35*sin(a),-4),(15*cos(a),15*sin(a),39)],1.15,"BluedSteel")
def fumarole():
    for j,(x,y,h,r) in enumerate([(0,0,60,43),(-20,16,21,21),(17,-18,30,18)]):
        rows=[]
        for z,k,twist in [(-50,1,.04),(-37,1.04,0),(-14,.80,.09),(-5,.85,.13),(6,.59,.17),(h-10,.21,.22),(h,.09,.24)]:
            rows.append([(x+r*k*(1+.20*sin(i*3.3+j))*cos(i*pi/6+twist)+.16*z,y+r*k*.77*sin(i*pi/6+twist),z+2.5*cos(i*2.2+j)) for i in range(12)])
        o=cage("Silica vent chimney",rows,"Karst" if j==0 else "CutStone",1);surface(o,4,2.4)
        for i in range(4):
            a=i*pi/2+.3
            path([(x+r*.82*cos(a),y+r*.62*sin(a),-22),(x+r*.58*cos(a+.09),y+r*.45*sin(a+.09),-1),(x+r*.24*cos(a+.15)+.13*h,y+r*.19*sin(a+.15),h-13)],1.1,"LimeStone",[.25,1,.14])
def latch():
    box((0,0,0),(13,32,29),"BluedSteel",2.1)
    pin((-9,-16,0),(-9,16,0),7,7,"DarkCopper",24)
    for y in [-10,0,10]:
        ring((-12,y,0),6.9,7.2,1.4,"HazardCoil","Y")
    for z in [-11,11]:beam((-2,-15,z),(-9,14,z),2.3,3,"AntiqueGold")
makers={"StackCowl":cowl,"Fumarole":fumarole,"ValveLatch":latch,"SteelDeck":lambda:deck(True),"StoneCourse":lambda:deck(False),"InterferenceMast":lambda:mast(False),"SpringEye":lambda:mast(True),"IsolationGate":shutoff}

