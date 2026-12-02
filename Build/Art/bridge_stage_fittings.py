"""North Bridge's suspended flood leaf and the low spring lookout pailou, in metres."""
from math import sin, cos, pi, tau
import bridge_modeling as b


def build(begin, plate, section):
    begin("HalfFloodGate")
    for sign in (-1, 1):
        y = sign*2.96
        plate("Grouted sole and four anchor washers", -.43,.43,y-.27,y+.27,0,.105,"RunnerGrip",.06)
        plate("Machined guide column", -.25,.25,y-.16,y+.16,.105,3.98,"BrushedNickel")
        for x in (-.28,.28):
            plate("U-channel cheeks",x-.045,x+.045,y-.20,y+.20,.12,3.96,"InductionSteel")
        for z in (.24,1.16,2.10,3.05,3.80):
            outline=[(y+.048*cos(t*tau/6),z+.048*sin(t*tau/6)) for t in range(6)]
            b.panel("Captive guide pin",outline,-.338,-.325,"GiltBronze","YZ",.002)
        b.cord("Polished lift ram",[(0,y*.67,2.43),(0,y*.67,3.76)],.051,"BrushedNickel",16)
        b.cord("Ram barrel",[(0,y*.67,3.12),(0,y*.67,3.88)],.087,"InductionSteel",16)
    plate("Overhead winding bridge",-.31,.31,-3.27,3.27,3.62,3.94,"InductionSteel",.06,.014)
    for x in (-.34,.34):
        plate("Flanged headstock cap",x-.022,x+.022,-3.31,3.31,3.59,3.68,"BrushedNickel")
    # A closed backskin takes the head of water, pressed ribs stiffen the front face.
    plate("Watertight back skin",.048,.122,-2.96,2.96,1.28,3.60,"InductionSteel")
    for i in range(6):
        y=-2.94+i*.98
        section("Stamped field with recessed shoulders",
                [(y+.012,1.34),(y+.94,1.34),(y+.96,1.37),(y+.96,3.42),
                 (y+.85,3.53),(y+.13,3.53),(y+.012,3.41)],-.045,.046,"RunnerGrip",.012)
        for z in (1.57,2.55,3.23):
            section("Folded horizontal stiffener",[(y+.04,z),(y+.88,z),(y+.78,z+.075),(y+.13,z+.075)],
                    -.13,-.035,"BrushedNickel",.008)
        for x in (.09,.84):
            for z in (1.44,3.39):
                ring=[(y+x+.032*cos(k*tau/6),z+.032*sin(k*tau/6)) for k in range(6)]
                b.panel("Removable cover bolt",ring,-.066,-.043,"GiltBronze","YZ",.002)
    plate("Replaceable lower edge seal",-.19,.18,-3.03,3.03,1.25,1.332,"RunnerGrip")
    plate("Rolled edge clamp",-.215,.20,-3.03,3.03,1.332,1.43,"BrushedNickel")
    for y in (-2.38,-1.13,1.13,2.38):
        section("Recessed passage light",[(y-.29,1.355),(y+.29,1.355),(y+.24,1.400),(y-.24,1.400)],
                -.224,-.218,"MagnetGlass",.003)

    begin("SpringLookoutLintel")
    for sign in (-1,1):
        y=4.48*sign
        for half,lo,hi in ((.28,0,.15),(.24,.15,.24),(.21,.24,.36)):
            plate("Dressed stone column shoe",-half,half,y-half,y+half,lo,hi,"BridgeAshlar",.055,.012)
        plate("Lacquered jamb",-.19,.19,y-.19,y+.19,.36,3.05,"VermilionElm")
        for z,length in ((2.05,.33),(2.25,.51),(2.45,.73)):
            plate("Stepped cantilever arm",-.27,.27,y-length,y+length,z,z+.15,"HoneyElm",.054)
        for z in (.48,1.98):
            plate("Bronze column binding",-.204,.204,y-.204,y+.204,z,z+.07,"GiltBronze")
    plate("Lower mortised crossbeam",-.22,.22,-4.54,4.54,1.25,1.57,"VermilionElm",.045,.012)
    plate("Gold slip under carved fascia",-.231,-.221,-4.48,4.48,1.33,1.356,"WindInlay",.006,.002)
    plate("Top tie beam",-.27,.27,-4.72,4.72,2.65,2.93,"HoneyElm",.045,.012)
    for y in (-3.55,-2.15,0,2.15,3.55):
        plate("Open transom mullion",-.095,.095,y-.065,y+.065,1.56,2.67,"VermilionElm")
    for i in range(18):
        y=-4.41+i*.49
        pts=[(-.13,y,2.03),(-.13,y+.245,2.39),(-.13,y+.49,2.03),(-.13,y+.245,1.68),(-.13,y,2.03)]
        b.cord("Open diamond transom",pts,.026,"GiltBronze",6)
    # Each roof strip rises to a swept corner; the open transom leaves sky between the beams.
    for i in range(31):
        cy=(i-15)*.32
        up=.32*(abs(cy)/4.8)**3
        for sign in (-1,1):
            b.loft("Overlapped bronze roof pan",[[(-.03*sign,y,3.24+up),(.19*sign,y,3.16+up),
                        (.52*sign,y,3.01+up),(.70*sign,y,2.99+up),(.70*sign,y,2.94+up),
                        (.49*sign,y,2.96+up),(-.03*sign,y,3.19+up)] for y in (cy-.158,cy+.158)],
                   "GiltBronze",.006,False)
        b.cord("Raised ridge cap",[(0,cy-.16,3.25+up),(0,cy+.16,3.25+up)],.060,"BrushedNickel",12)
