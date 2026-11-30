from citykit import *


def build(c):
    backdrop=City();backdrop.sky(89,28000,39100,190);backdrop.end(cull=12600)
    # The two early breaks descend into the basement of the same street. Foundations below
    # the traversal shells meet the canyon bed and the surviving houses on each bank.
    for i,x in enumerate([16750,18700,20750,22850,24900,26500]):
        floor=-1510+82*math.sin(i*1.72)
        c.part(CLOUD,"BluffShelf",None,(x,0,floor),(17.1,16.0,4.1),(i*33,0,0))
        c.box(IRON,"FoundryStone",(x,0,floor-205),(2490,3840,430))
        for sign in [-1,1]:
            bay=sign*(1590+{0:160,1:0,2:250,3:120,4:210,5:110}[i])
            level=230+(i%3)*191+(175 if sign<0 and i in [1,3] else 0)
            c.part(CLOUD,"BluffShelf",None,(x,bay+sign*430,level-319),(15.5,8.9,7.8),(sign*19+i*24,0,0))
            c.part(CLOUD,"BluffShelf",None,(x+290,bay+sign*450,level+115),(12,7.0,5.2),(i*38,0,0))
            c.part(CLOUD,"WindMaple",None,(x+200,bay+sign*375,level+91),(1.42,1.42,1.68),(117*i,0,0))
            if i in [1,3,5]:
                c.part(CLOUD,"Pavilion",None,(x+470,bay+sign*570,level+90),(.83,.83,.83),(i*24,0,0))
                c.part(CLOUD,"Plane","FallingWater",(x+150,bay-sign*272,level-518),(2.8,12.1,1),(sign*27,0,90))
            c.box(IRON,"FoundryStone",(x,bay+sign*370,(level-1600)/2),(2110,910,level+1600))
            for bx in [-705,0,705]:
                c.part(IRON,"FacadeBay","PumpBay",(x+bx,bay-sign*96,level-284),(1,7.03,5.67),(sign*90,0,0))
            for elev in [level-610,level-48]:
                c.girder(IRON,"MillSteel",(x-1050,bay-sign*116,elev),(x+1050,bay-sign*116,elev),78,38)
            c.rod(IRON,"DarkCopper",(x-1060,bay-sign*142,level-393),(x+1060,bay-sign*142,level-393),33)
            if i%2:
                for j in range(4):
                    c.part(IRON,"TransferGallery",None,(x-780+j*520,bay,level+17),(1.05,1,1))
            c.part(CLOUD,"Plane","ValleyMist",(x+120,bay*.63,floor+359),(17,6.6,1),(i*53,0,78))
    # Two successive roofs offset the anchors. The player sees a safe landing beyond each hook.
    def street(a,b,w=610,sides=(IRON,CLOUD),rails=True):
        c.road(a,b,w,sides,rails,("steel","wood"))
    def landing(x,y,z,span,w=690):
        street((x-span/2,y,z),(x+span/2,y,z),w)
    street((15700,0,240),(17100,0,268),820)
    street((17100,0,268),(17820,0,235),660,(CLOUD,))
    street((17100,0,268),(17820,0,312),610,(IRON,))
    street((17820,0,275),(18600,0,240),610)
    street((19670,0,300),(20800,0,354))
    street((20800,0,354),(21450,0,300),570,(IRON,))
    street((20800,0,354),(21450,0,410),535,(CLOUD,))
    street((21450,0,350),(22550,520,320))
    street((23730,620,600),(24240,648,632),760,rails=False)
    street((24240,648,632),(24680,718,711),820,rails=False)
    street((24680,718,711),(25360,610,565),890,rails=False)
    # Each roof has a runway, a readable launch lip and an anchor above the opposite eave.
    chain=[("FoundryHook",IRON,(25920,-110,645),(26830,-240,515),"Hound","RooftopHound"),
           ("SilkMarket",CLOUD,(27900,390,815),(28670,470,655),"Lion","RoofGuardian"),
           ("PumpClip",IRON,(29750,-210,710),(30540,-310,548),"Spider","PumpWelder"),
           ("MapleLamp",CLOUD,(31630,310,815),(32360,345,635),"Lizard","EavesLizard"),
           ("ValveDavit",IRON,(33420,45,515),(34080,0,430),None,None)]
    for name,side,a,b,kind,key in chain:
        x,y,z=a
        # Either history supports the landing. Only its own anchor is available across the preceding gap.
        crest=(x+402,y+(39 if side==CLOUD else -26),z+65)
        street((x-160,y,z),crest,740,rails=False)
        street(crest,b,650,rails=False)
        c.node("Anchor",side,name,(x,y,z+242),chapter=1,dest=(0,0,-133),model="MagnetSocket" if side==IRON else "PalaceDrop")
        c.part(side,"TransferGallery" if side==IRON else "BellLookout",None,(x,y+420,z-465),(.76,.74,.55))
        c.girder(side,"MillSteel" if side==IRON else "Bough",(x,y+318,z+259),(x,y,z+263),16,20)
        if kind:c.threat(kind,side,key,(b[0]-95,b[1],b[2]+87),ch=1)
        c.stop(name+"Landing",(x+200,y,z+64),1)
    # Whole buildings carry each rooftop. Vaulted basements, columns and rock shelves meet the ravine floor.
    for i,(_,_,a,b,_,_) in enumerate(chain):
        x,y,z=a;xx,yy,zz=b;mid=(x+xx)/2;cy=(y+yy)/2;deck=min(z,zz)-64
        c.box(IRON,"FoundryStone",(mid,cy,(deck-1860)/2),(xx-x+230,647,deck+1860))
        for sign in [-1,1]:
            wall=cy+sign*326
            for j,elev in enumerate(range(-1400,int(deck)-20,344)):
                c.part(IRON,"FacadeBay","PumpBay",(mid,wall,elev),(1,(xx-x+205)/100,3.15),(sign*90,0,0))
                c.girder(IRON,"BluedSteel",(x-100,wall+sign*10,elev+158),(xx+100,wall+sign*10,elev+158),25,22)
            c.rod(IRON,"DarkCopper",(mid-184,wall+sign*35,-1740),(mid-184,wall+sign*35,deck),18)
            c.part(CLOUD,"BluffShelf",None,(mid,cy+sign*61,deck+12),(6.1,3.3,17),(i*61+sign*12,0,0))
        far=cy+(-1 if i%2 else 1)*545
        c.part(CLOUD,"WindMaple",None,(mid+50,far,deck-149),(.94,.94,1.3),(i*48,0,0))
        c.part(CLOUD,"BluffShelf",None,(mid,far,deck-151),(4.4,3.6,12),(i*53,0,0))
        c.part(IRON,"TransferGallery",None,(mid,cy+485,deck-360),(1.3,1,1))
    for j in range(6):
        x=25300+j*1690
        c.box(IRON,"FoundryStone",(x,0,-1980),(1700,10500,340))
        c.part(CLOUD,"BluffShelf",None,(x,-1650+(j%2)*3300,-1470),(11,15,7),(j*97,0,0))
        c.box(CLOUD,"Water",(x,0,-1855),(1700,6350,105))
    landing(34100,0,430,980,860)
    # Broad authorable targets top out on a platform rather than at the end of a dangling hook.
    for key,side,x,y,z in [("CraneClip",IRON,19870,0,300),("WindBranch",CLOUD,19870,0,300),("HighLantern",CLOUD,23950,620,600),("UpperCrane",IRON,23950,620,600)]:
        c.node("Anchor",side,key,(x,y,z+255),dest=(0,0,-142),model="MagnetSocket" if side==IRON else "PalaceDrop",scale=(.86,.86,.86))
        c.rod(side,"Copper" if side==IRON else "Wood",(x,y+290,z+8),(x,y+290,z+400),19)
        c.rod(side,"Plate" if side==IRON else "Bark",(x,y+290,z+400),(x,y,z+309),12)
        c.rod(side,"Yellow" if side==IRON else "Bronze",(x,y,z+309),(x,y,z+260),5)
    # Each cross-street has a lower welder ledge and a higher wind gallery. The centreline remains
    # accessible to a walker coming from the bridge without having learned the counter yet.
    for tag,lip,cy,base,far,far_y,far_z in [
        ("West",18600,0,240,19750,0,300),("East",22550,520,320,23775,620,600)]:
        low=cy-435;high=cy+460
        entry=cy if tag=="West" else 75
        def branch(side,a,b,width=310):
            dx,dy=b[0]-a[0],b[1]-a[1];dist=math.hypot(dx,dy)
            def offset(p,y,z):return (p[0]-dy/dist*y,p[1]+dx/dist*y,p[2]+z)
            c.girder(side,"Iron" if side==IRON else "Wood",offset(a,0,-19),offset(b,0,-19),width,38,True)
            for sign in [-1,1]:
                edge=sign*(width*.5-6)
                c.girder(side,"BluedSteel" if side==IRON else "Bough",offset(a,edge,-29),offset(b,edge,-29),15,49)
            for t in [.15,.74]:
                x=a[0]+dx*t;y=a[1]+dy*t;z=a[2]+(b[2]-a[2])*t
                c.girder(side,"MillSteel" if side==IRON else "Bough",(x,y+width*.42,z-31),(x-97,y+width*.84,z-145),18,21)
        branch(IRON,(lip-950,entry,base),(lip-435,low,base-9),350)
        branch(IRON,(lip-435,low,base-9),(lip-60,low,base-9),325)
        spider_x=lip-5
        c.threat("Spider",IRON,tag+"RoofWelder",(spider_x-50,low,base+60),ch=1)
        c.node("Anchor",IRON,tag+"ForgeClip",(far+45,far_y-435,far_z+218),chapter=1,dest=(0,0,-122),
               model="MagnetSocket",scale=(.93,.93,.93))
        branch(IRON,(far-115,far_y-435,far_z),(far+880,far_y-435,far_z),350)
        branch(IRON,(far+880,far_y-435,far_z),(far+1510,far_y,far_z),350)
        for x in [lip-470,lip-220,far,far+490]:
            c.box(IRON,"GuideIce",(x,low if x<far else far_y-435,(base-7 if x<far else far_z+2)),(57,5,2))
        for x in [far-115,far+615]:
            c.box(IRON,"FoundryStone",(x,far_y-686,far_z-603),(780,516,1152))
            c.part(IRON,"FacadeBay","PumpBay",(x-391,far_y-686,far_z-323),(1,5.14,6.0))
            c.part(IRON,"FacadeBay","PumpBay",(x,far_y-424,far_z-172),(1,6.85,3.05),(-90,0,0))
            c.girder(IRON,"MillSteel",(x,far_y-641,far_z-203),(x+175,far_y-442,far_z-36),21,25)
        c.rod(IRON,"MillSteel",(far+48,far_y-612,far_z),(far+48,far_y-612,far_z+286),11)
        c.girder(IRON,"BluedSteel",(far+48,far_y-612,far_z+286),(far+45,far_y-435,far_z+255),13,17)
        c.rod(IRON,"DarkCopper",(far+45,far_y-435,far_z+255),(far+45,far_y-435,far_z+238),3)
        # The upper approach is a short rising gallery. A two-part thorn gate blocks the launch end.
        branch(CLOUD,(lip-990,entry,base),(lip-470,high,base+119),350)
        branch(CLOUD,(lip-470,high,base+119),(lip-36,high,base+169),310)
        c.node("Thorns",CLOUD,tag+"Briars",(lip-174,high,base+153),extent=(65,146,120),chapter=1,
               model="BriarHalf",model_offset=(0,-127,0),effect="BriarHalf",effect_offset=(0,127,0),field_scale=(1,-1,1),
               shell=((0,0,88),(31,150,88)))
        top=far_z+390;uy=far_y+490
        c.node("Anchor",CLOUD,tag+"EavesLamp",(far+30,uy,top+213),chapter=1,dest=(0,0,-120),
               model="PalaceDrop",scale=(.87,.87,.87))
        branch(CLOUD,(far-115,uy,top),(far+1880,uy,top),370)
        branch(CLOUD,(far+1880,uy,top),(far+2910,far_y,far_z),355)
        for x in [far-65,far+355,far+775,far+1195,far+1615]:
            for d in [-195,195]:
                c.rod(CLOUD,"Bough",(x,uy+d,top-520),(x,uy+d,top+277),12)
                c.girder(CLOUD,"Bough",(x,uy+d,top-151),(x+141,uy+d,top-12),15,18)
            c.girder(CLOUD,"Bough",(x,uy-208,top+284),(x,uy+208,top+284),17,19)
            for d in [-1,1]:
                c.box(CLOUD,"Tile",(x,uy+d*152,top+305),(162,101,13),(0,0,d*10))
        for d in [-195,195]:c.girder(CLOUD,"Bough",(far-113,uy+d,top+280),(far+1710,uy+d,top+280),16,25)
        c.rod(CLOUD,"AntiqueGold",(far+30,uy,top+282),(far+30,uy,top+242),3)
        for x in [far+42,far+700,far+1375]:
            c.part(CLOUD,"BluffShelf",None,(x,uy+530,top-108),(5.0,4.85,4.75),(31,0,0))
        for x in [far+35,far+730,far+1410]:
            c.part(CLOUD,"JadeLantern",None,(x,uy+193,top),(.49,.49,.49))
            c.part(CLOUD,"LeafDrift",None,(x,uy-159,top+2),(.64,.64,.7))
        c.part(CLOUD,"WindMaple",None,(far+93,uy+285,top-65),(1.17,1.17,1.17))
    for x,y,z in [(17200,-690,240),(20490,1320,300),(21600,-870,300),(24400,-1150,600),(27220,460,460),(31900,-550,380)]:
        if x<25000:
            outside=1 if y>0 else -1
            c.box(IRON,"FoundryStone",(x,y+outside*292,z-838),(1150,1020,1520))
            c.part(IRON,"TransferGallery",None,(x,y+outside*712,z-102),(2.1,1,1))
            c.part(IRON,"FacadeBay","PumpBay",(x,y-outside*221,z-270),(1,9.2,4.20),(outside*90,0,0))
            c.part(CLOUD,"BluffShelf",None,(x,y+outside*110,z-78),(5.9,4.35,4.5),(x%55,0,0))
            c.part(CLOUD,"WindMaple",None,(x,y+outside*153,z-70),(1.47,1.47,1.52),(x%79,0,0))
        else:
            c.part(IRON,"WorksTower",None,(x,y,z-850),(1.8,1.6,1.3),(7,0,0))
            c.part(CLOUD,"Maple",None,(x,y,z-80),(2.1,2.1,1.9),(x%79,0,0))
    # The relief valve stays legible even after a completely nonviolent bridge crossing.
    c.node("Valve",IRON,"ReliefValve",(34055,-150,558),(330,250,205),chapter=1,label="拉下泄压手柄",model="ValveStand",model_offset=(0,0,-128),effect="ValveLatch",field_scale=(1,1,1),effect_offset=(-38,0,4))
    c.sign(IRON,"OldTown",(34155,-315,645),245,122)
    c.rod(IRON,"Copper",(34040,-155,442),(34040,-1100,442),38)
    c.rod(IRON,"Copper",(34040,-1100,442),(34040,-1100,-890),38)
    for x in [34820,35380,35880]:
        c.part(CLOUD,"Root",None,(x,65,-880),(.6,1.3,1.4),(87,0,0))
    # One mesh and one box grow from the west abutment. Deck collision commits at full extension.
    start,end=34500,36500;length=end-start
    c.node("TreeBridge",CLOUD,"OldTree",(start,0,430),chapter=1,model="TreeBridge",shell=((length/2,0,-24),(length/2,240,24)))
    street((36500,0,430),(37300,0,510),720)
    street((37300,0,510),(38100,0,490),690,(CLOUD,))
    street((37300,0,510),(38100,0,490),550,(IRON,),False)
    street((38100,0,490),(39600,0,490),960)
    for side,sign,key,words in [(IRON,"CivicIronSign","CivicIron","地涌元年，钟楼总闸砸下。他们把地基钉死，留下取热的泵。"),(CLOUD,"CivicCloudSign","CivicCloud","石上也是地涌元年。同一天，人们撞钟疏散，拆闸开渠。这是同一座城走出的两条路。")]:
        c.box(side,"Plate" if side==IRON else "Slate",(38070,-245,620),(74,225,250),solid=True)
        c.sign(side,sign,(38030,-245,640),228,114)
        c.node("Evidence",side,key,(37995,-245,632),(330,250,170),chapter=1,label="读市政回廊铭刻",words=words)
    for key,p in [("StreetMouth",(16120,0,333)),("CraneLanding",(20100,0,393)),("RoofLanding",(24300,620,693)),("ValveLanding",(33760,0,524)),("BranchLanding",(36730,0,540))]:c.stop(key,p,1)

    c.node("Threshold",SHARED,"IntoWaterworks",(39320,0,580),(195,490,190),chapter=2)

    c.guide([(15740,90,249),(17100,90,279),(18540,70,251),(19870,0,555),(21180,55,338),
             (22480,525,339),(23950,620,855),(24760,511,552),(25920,-110,887),(26750,-216,551),
             (27900,390,1057),(28620,450,681),(29750,-210,952),(30500,-289,579),
             (31630,310,1057),(32325,342,661),(33420,45,757),(34055,-150,558),
             (34500,0,455),(36260,0,468),(37700,100,510),(39330,90,508)],1)
