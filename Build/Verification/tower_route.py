"""Write the route around the numbered spiral landings for an input-only journey check."""
from pathlib import Path
from math import cos,sin,radians,atan2,degrees
base=Path(__file__).parent
points=[(80300+2150*cos(radians(-135+i*45)),1050+2150*sin(radians(-135+i*45)),2850+176*i) for i in range(21)]
steps=["continue","wait .55","walk 77900 220","walk 78500 -510"]
def go(p):return f"walk {p[0]:.1f} {p[1]:.1f} 45"
steps.append(go(points[0]))
for i,(a,b) in enumerate(zip(points,points[1:])):
    if i in [2,9,16]:steps+=["realm 0"]
    if i in [5,12,18]:steps+=["realm 1"]
    steps.append(go(b))
steps+=["walk 80300 1720","walk 79720 1770","wait .21","realm 0","face 79551 1950 6585","use","has CoreIron","realm 1","face 79551 1950 6585","use","has CoreCloud","walk 78900 1720","wait .44","checkpoint Terrace","waitsave","title","continue","checkpoint Terrace","walk 78780 1720","wait .26","face 78630 1720 6561","shot 08-Terrace","use","wait 8.4","has Ending","waitsave"]
(base/"TowerEnding.route").write_text("\n".join(steps)+"\n",encoding="utf-8")
