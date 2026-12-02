"""Twin shores of North Bridge. X follows the route; all heights are walking-surface heights."""
import math
from citykit import IRON, CLOUD,hero_mesh
from bridgehead_layout import market_site,gate_site


def deck(c,a,b,w,rails,gap,sides=(IRON,CLOUD),open_start=(),open_end=(),rail_inset=12.4,rail_sides=(-1,1)):
    dx,dy,dz=(b[i]-a[i] for i in range(3))
    run=math.hypot(dx,dy)
    yaw=math.degrees(math.atan2(dy,dx))
    pitch=math.degrees(math.atan2(dz,run))
    length=math.hypot(run,dz)
    def pt(t,lateral=0,rise=0):
        return (a[0]+t*dx-lateral*dy/run,a[1]+t*dy+lateral*dx/run,a[2]+t*dz+rise)
    for side in sides:
        c.girder(side,"Shell",pt(0,0,-21),pt(1,0,-21),w,42,True)
        count=max(1,round(length/255))
        for j in range(count):
            t=(j+.5)/count
            flip=False
            if side==IRON:
                is_lip=(side in open_start and j==0) or (side in open_end and j==count-1)
                piece="GravityLanding" if is_lip else "GravityTread" if j%3==1 else "GravityTreadQuiet"
                flip=is_lip and side in open_start and j==0
            else:
                piece=("CloudFlagging","CloudFlaggingTurn","CloudFlaggingRepair")[(int(a[0]//255)+j)%3]
            c.part(side,piece,None,pt(t),(length/count/255,w/450,1),
                   (yaw+180,-pitch,0) if flip else (yaw,pitch,0))
        for sign in rail_sides:
            y=sign*(w/2-rail_inset)
            if not rails:continue
            count=max(1,round(length/220))
            for i in range(count):
                t,u=i/count,(i+1)/count
                middle=(t+u)/2
                if gap and sign<0 and gap[0]<pt(middle)[0]<gap[1]:continue
                rail=("GravityBalustrade" if side==IRON else "CloudBalustrade" if
                      i==0 and (side in open_start or side in open_end or int(a[0])%3==0) else "CloudBalustradeQuiet")
                faces_forward = (sign < 0) != (rail == "CloudBalustrade")
                c.part(side,rail,None,
                       pt(middle,y),(length/count/220,1,1), (yaw,pitch,0) if faces_forward else (yaw+180,-pitch,0))
        if side==CLOUD and run>=350:
            arches=max(1,round(length/754))
            half=length/(2*arches)
            for i in range(arches):
                crown=(i+.5)/arches
                # Each spring spans local x=-210..167 cm. The two key blocks meet below the crown.
                for direction in (1,-1):
                    origin=crown-direction*(167/377)*(half/length)
                    c.part(CLOUD,"CloudArchSpring",None,pt(origin,0,-13),
                           (half/377,w/450,min(1.35,max(.59,half/377))),
                           (yaw,pitch,0) if direction==1 else (yaw+180,-pitch,0))


def vista(c):
    import json
    from pathlib import Path
    source=Path(__file__).resolve().parents[2]/"ExternalArt/NorthBridge"
    for realm,city in [(IRON,"GravityCity"),(CLOUD,"ReturningSpring")]:
        placement=json.loads((source/(city+"_placement.json")).read_text(encoding="utf-8"))
        for mesh,origin in placement.items():
            crown=mesh in ("GravityBellCrown","CloudBellCrown")
            c.part(realm,mesh,None,origin,until="ReachedOldStreet" if crown else "")
    for side,name,site,until in ((IRON,"FoldedMarketArcade",market_site,""),(CLOUD,"CloudBellGate",gate_site,"ReachedOldStreet")):
        c.part(side,hero_mesh(name),None,tuple(n*100 for n in site[:3]),r=(site[3],0,0),until=until)
