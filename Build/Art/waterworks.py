from citykit import *


def build(c):
    c.sky(733,39200,75200,390)
    c.road((39100,0,490),(40410,0,553),690)
    c.road((40410,0,553),(41300,-310,665),600,(IRON,),False)
    c.road((40410,0,553),(41300,-310,665),460,(CLOUD,),False)
    c.road((41300,-310,665),(42750,-230,565),610)
    c.road((42750,-230,565),(44360,-240,677),605)
    c.road((44360,-240,677),(45020,0,711),515)
    c.road((45460,15,692),(46400,185,769),570)
    c.road((46400,185,769),(47100,270,730),490)
    for i,x in enumerate(range(39500,46700,510)):
        for y in [-920,950]:
            c.rod(IRON,"Plate",(x,y,355),(x+510,y,355),118)
            c.rod(IRON,"Copper",(x+40,y,355),(x+64,y,355),124)
            c.box(CLOUD,"Water",(x,y,274-i*9),(505,269,71))
            if i%4==0:c.part(CLOUD,"Maple",None,(x,y+190,279),(1.4,1.4,1.4))
    for side,key in [(IRON,"CanalJammer"),(CLOUD,"SpringJammer")]:
        c.node("Jammer",side,key,(44140,-379,769),(1040,580,410),chapter=2,model="InterferenceMast" if side==IRON else "SpringEye",scale=(1,1,1.13),model_offset=(0,0,-91))
    c.threat("Spider",IRON,"PipeWelder",(44940,-10,779),ch=2)
    c.threat("Lizard",CLOUD,"SteamLizard",(44920,0,779),ch=2)
    for side,key,x,y,z in [(CLOUD,"GorgeLantern",48250,290,1095),(IRON,"GorgeCrane",49700,150,1050)]:
        c.node("Anchor",side,key,(x,y,z+195),chapter=2,model="PalaceDrop" if side==CLOUD else "MagnetSocket",scale=(1.1,1.1,1.1),dest=(0,0,-91))
        c.rod(side,"Wood" if side==CLOUD else "Copper",(x,y+310,z-420),(x,y+310,z+285),24)
        c.rod(side,"Bark" if side==CLOUD else "Plate",(x,y+310,z+285),(x,y,z+229),16)
    c.road((48100,290,1095),(48560,290,1095),500,(CLOUD,),False)
    c.road((49530,150,1050),(50580,62,1160),715)
    c.road((50580,62,1160),(51500,0,950),620)
    c.road((51500,0,950),(52480,-110,1110),625)
    c.road((52480,-110,1110),(53700,0,1020),690)
    c.road((53700,0,1020),(54600,0,1020),750)
    c.sign(IRON,"RailSign",(53890,-285,1220),256,128,-13)
    c.stop("CanalMouth",(39700,0,585),2);c.stop("JammerLanding",(42800,-230,663),2)
    c.stop("ChainLanding",(46900,250,822),2);c.stop("RailLanding",(53800,0,1114),2)
    # Each entry interval is deliberately wide enough for the half-second reaction window.
    for key,x1,x2,z1,z2 in [("RailOne",54130,57400,1210,1270),("RailTwo",59800,63300,1880,1940),("RailThree",65900,69700,2580,2590)]:
        dx=x2-x1; dz=z2-z1
        c.node("Rail",IRON,key,(x1,0,z1),(450 if key=="RailOne" else 790,295,570),dest=(dx,0,dz),chapter=2,model="MagnetSocket",scale=(1.1,1.1,1.1),model_offset=(0,0,35))
        count=math.ceil(dx/400)
        for i in range(count):
            f=(i+.5)/count;c.part(IRON,"FreightRail",None,(x1+dx*f,0,z1+dz*f-106),(dx/count/400,1,1),(0,math.degrees(math.atan2(dz,dx)),0))
        for i in range(0,dx,840):
            c.rod(IRON,"Iron",(x1+i,0,z1+dz*i/dx-130),(x1+i,-390,z1+dz*i/dx-510),23)
    for key,center,z in [("WindOne",57930,1450),("WindTwo",64000,2160)]:
        c.node("Wind",CLOUD,key,(center,0,z),(2570,510,1150),dest=(0,0,2150),chapter=2)
        for j in range(8):
            x=center-1920+j*510
            for s in [-1,1]:
                c.rod(CLOUD,"Jade",(x,s*250,z-430),(x+110,s*250,z-120),8)
                c.rod(CLOUD,"Pale",(x+110,s*250,z-120),(x+200,s*230,z-29),4)
            c.part(CLOUD,"Fumarole",None,(x,(-1)**j*490,z-708),(1.75,1.5,4.1))
    # A pair of illuminated broken ends makes the required departure visible at speed.
    for x,z in [(57320,1270),(63210,1940)]:
        for s in [-1,1]:c.box(IRON,"Iron",(x,195*s,z+50),(58,51,360))
        c.box(IRON,"Pink",(x,0,z+20),(24,400,35),solid=True)
    for x,z in [(58000,1220),(64300,1930)]:
        c.node("Anchor",CLOUD,"Rescue"+str(x),(x,340,z+60),chapter=2,model="PalaceDrop",dest=(0,0,-100))
        c.road((x-170,340,z-132),(x+230,340,z-132),195,(CLOUD,),False)
    c.road((69400,0,2440),(70600,0,2455),770)
    c.road((70600,0,2455),(71650,160,2580),650,(IRON,))
    c.road((70600,0,2455),(71650,160,2580),520,(CLOUD,))
    c.road((71650,160,2580),(73000,-90,2695),665)
    c.road((73000,-90,2695),(74300,220,2570),720)
    c.road((74300,220,2570),(75700,220,2570),785)
    c.stop("RailExit",(70400,0,2532),2)
    for side,sign,key,words in [(IRON,"CanalIronSign","CanalIron","刻度比百年前低了十九米。取热一直没停，下城区真的在沉。"),(CLOUD,"CanalCloudSign","CanalCloud","旧街一半已经归林。那些人把家搭在树冠上，桥下的热水照旧流着。")]:
        c.box(side,"Plate" if side==IRON else "Slate",(73960,-12,2705),(76,225,260),solid=True)
        c.sign(side,sign,(73920,-12,2720),243,122)
        c.node("Evidence",side,key,(73893,-12,2710),(325,250,205),chapter=2,label="查看山门的百年记录",words=words)
    c.node("Echo",SHARED,"PipeEcho",(74670,220,2672),(225,500,190),chapter=2,words="“……钟还在响。” 管线里飘出自己的尾音，和头顶的钟座同拍。")

    c.node("Threshold",SHARED,"IntoTower",(75430,220,2660),(190,470,190),chapter=3)

    c.guide([(39280,68,519),(40410,80,570),(41300,-240,685),(42850,-185,586),(44140,-379,769),
             (44900,-10,745),(45700,65,742),(47035,265,756),(48250,290,1290),(49700,150,1245),
             (51450,70,981),(53500,64,1045),(54130,0,1210),(57170,0,1290),(59560,0,1845),
             (63020,0,1950),(65780,0,2520),(69550,0,2590),(71550,140,2600),(73000,-48,2720),
             (74250,250,2600),(75430,250,2612)],2)
