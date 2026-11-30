from citykit import *

def build(c):
    c.sky(941,75000,85000,1250)
    c.road((75400,220,2570),(77900,220,2710),800)
    c.road((77900,220,2710),(78500,-510,2850),610)
    # The core stays inside the spiral on every landing. Alternate missing outer spans expose each history.
    cx,cy=80300,1050;rad=2150;points=[]
    for i in range(21):
        a=math.radians(-135+i*45);points.append((cx+math.cos(a)*rad,cy+math.sin(a)*rad,2850+i*176))
    c.road((78500,-510,2850),points[0],610)
    for i,(a,b) in enumerate(zip(points,points[1:])):
        require=IRON if i in [2,9,16] else CLOUD if i in [5,12,18] else None
        sides=(require,) if require else (IRON,CLOUD)
        def mix(t):return tuple(a[k]+(b[k]-a[k])*t for k in range(3))
        if i in [3,7,11,15]:
            c.road(a,mix(.59),560,sides,rails=False);c.road(mix(.82),b,560,sides,rails=False)
        elif i in [4,8,12,16]:
            c.road(a,mix(.34),660,(IRON,CLOUD),rails=False,styles=("steel","wood"))
            c.road(mix(.34),mix(.80),660,sides,rails=False,styles=("steel","wood"))
            c.road(mix(.80),b,610,sides,styles=("steel","wood"))
        else:c.road(a,b,610,sides,styles=("steel","wood"))
        mid=tuple((a[j]+b[j])*.5 for j in range(3))
        if i in [3,7,11,15]:
            k="Hound" if i==3 else "Spider" if i==11 else "Lion" if i==7 else "Lizard"
            side=IRON if k in ["Hound","Spider"] else CLOUD
            c.threat(k,side,"Tower"+k,(mid[0],mid[1],mid[2]+82),yaw=math.degrees(math.atan2(b[1]-a[1],b[0]-a[0])),ch=3)
            arrival=mix(.94);travel_yaw=math.degrees(math.atan2(b[1]-a[1],b[0]-a[0]))
            for world in [IRON,CLOUD]:
                c.node("Anchor",world,"Catch"+world+str(i),(arrival[0],arrival[1],arrival[2]+222),chapter=3,
                       model="MagnetSocket" if world==IRON else "PalaceDrop",dest=(0,0,-130))
                # A silk release still carries its apex hang beyond the corner. The balcony follows that exit tangent.
                ux,uy=math.cos(math.radians(travel_yaw)),math.sin(math.radians(travel_yaw))
                def runout(t,side=0,depth=0):
                    return (b[0]+ux*t-uy*side,b[1]+uy*t+ux*side,b[2]+depth)
                c.deck(world,runout(-332),runout(1320,0,65),1450)
                onward=points[i+2]
                merge_fraction=.44 if i in (11,15) else .80
                merge_end=tuple(b[j]+(onward[j]-b[j])*merge_fraction for j in range(3))
                c.deck(world,runout(850,0,47),merge_end,980)
                for side_offset in [-675,675]:
                    mat="MillSteel" if world==IRON else "CutStone"
                    c.girder(world,mat,runout(-200,side_offset,-158),runout(1290,side_offset,-26),34,42)
                    for t in [200,830]:c.girder(world,mat,runout(t-185,side_offset,-267),runout(t+180,side_offset,-35),32,37)

        if i in [1,6,10,14,18]:
            toward=math.degrees(math.atan2(b[1]-a[1],b[0]-a[0]))
            c.stop("Spiral"+str(i),(mid[0],mid[1],mid[2]+94),3,toward)
        if i in [4,13]:
            for side in [IRON,CLOUD]:
                c.node("Anchor",side,"SpireHook"+side+str(i),(b[0],b[1],b[2]+229),chapter=3,model="MagnetSocket" if side==IRON else "PalaceDrop",dest=(0,0,-120))
    last=points[-1];top=last[2]+80
    c.road(last,(cx,cy+670,top),625)
    c.road((cx,cy+670,top),(cx-870,cy+670,top+76),870)
    c.road((cx-870,cy+670,top+76),(cx-1690,cy+670,top),845)
    c.stop("CoreLanding",(cx-450,cy+670,top+93),3,180)
    x,y=cx-850,cy+900
    for side,key,sign,words in [(IRON,"CoreIron","CoreIronSign","总闸仍压在最低一格。百年前的这只手合上闸门，留给后来的人一座必须不断取热的城。"),(CLOUD,"CoreCloud","CoreCloudSign","同一块基座上悬着青铜钟。另一条历史里，人们先敲钟疏散，再让地脉重新流过城中。")]:
        c.box(side,"Plate" if side==IRON else "Stone",(x,y,top+72),(155,155,142),solid=True)
        c.sign(side,sign,(x+81,y,top+135),183,92,180)
        c.node("Evidence",side,key,(x+101,y,top+135),(330,250,180),chapter=3,label="触摸分岔原点的基座",words=words)
        if side==CLOUD:c.part(side,"Bell",None,(x,y,top+200),(.72,.72,.72))
        else:
            c.part(side,"IsolationGate",None,(x,y,top+141))
    c.stop("Terrace",(cx-1400,cy+670,top+94),3,180)
    c.node("Finale",SHARED,"CallHome",(cx-1670,cy+670,top+111),(265,255,190),chapter=3,label="向街口的自己呼喊")
    # A miniature of the opening corner exists only within the time rift, below the final parapet.
    wx,wy=cx-2730,cy+670;h=top-470
    rift=City("At_Terrace")
    for side in [IRON,CLOUD]:
        for s in [-1,1]:
            rift.rod(side,"Jade" if side==CLOUD else "Ice",(wx-90,wy+s*490,h-60),(wx-90,wy+s*335,h+530),17)
        rift.box(side,"Plate",(wx-170,wy,h-17),(1530,1300,32))
        rift.box(side,"SkyIron",(wx-915,wy,h+402),(18,1550,810))
        for s in [-1,1]:
            rift.box(side,"Iron",(wx-100,wy+s*562,h+125),(1230,46,250))
            rift.box(side,"Ice" if s<0 else "Pink",(wx-130,wy+s*534,h+179),(580,12,9))
            rift.rod(side,"Copper",(wx-610,wy+s*485,h+234),(wx+475,wy+s*485,h+234),13)
        rift.box(side,"Iron",(wx-574,wy+85,h+145),(47,795,290))
        rift.sign(side,"Sealed",(wx-543,wy+85,h+178),234,117,180)
        for j in range(-3,4):
            rift.box(side,"Yellow",(wx-545,wy+85+j*95,h+42),(9,67,12))
        for j in range(14):
            ax=wx-600+(j*79)%930;ay=wy-430+(j*127)%850
            rift.girder(side,"Ice",(ax,ay,h+327+j%3*59),(ax-3,ay,h+298+j%3*59),.9,.9)
    rift.end()
    c.node("Rift",SHARED,"EarlierSelf",(wx-28,wy,h),chapter=3,requires="At_Terrace",model="Inspector",scale=(1.22,1.22,1.22))
    c.stop("TowerFoot",(75800,220,2685),3)

    c.guide([(75500,260,2610),(77890,230,2740),(78530,-475,2875)]+[(x,y,z+20) for x,y,z in points]+[(cx,cy+670,top+22),(cx-1450,cy+670,top+26),(cx-1670,cy+670,top+110)],3)
