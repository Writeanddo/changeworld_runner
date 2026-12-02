"""Old North Bridge. Site coordinates in metres, X down the street and Y to its east."""
from math import exp, pi, sin

# The approaches, transverse arch, exchange decks and fog catchments share this survey.
# These stations are part of the bridge design; the two histories share the playable centreline.
bridge_stations=[(-9.5,0,0),(12.4,0,0),(23.4,0,0),(28.4,.12,.58),(31.5,.31,1.35),
                 (37.2,.57,2.36),(42.1,.77,2.93),(49.6,1.03,3.13),(53.1,1.23,2.86),
                 (56.5,1.35,2.42),(60.1,1.85,1.98),(64.2,2.66,1.40),
                 (72.2,3.80,1.65),(91.0,4.45,1.65),(107.,1.70,2.05),(125.,0,2.40),
                 (143.5,0,2.40),(161.,0,2.40)]

def route_at(x):
    for a,b in zip(bridge_stations,bridge_stations[1:]):
        if x<=b[0]:
            t=max(0,min(1,(x-a[0])/(b[0]-a[0])))
            return (a[1]+(b[1]-a[1])*t,a[2]+(b[2]-a[2])*t)
    return bridge_stations[-1][1:]


def valley_opening(x,side):
    if side>0:
        return 1-.78*exp(-((x-77)/26)**2)-.61*exp(-((x-124)/22)**2)
    return 1-.57*exp(-((x-58)/20)**2)-.50*exp(-((x-106)/26)**2)

# Individual towers of the far escarpment. Adjacent formations meet below the cloud deck.
karst_sites=[
    ("West knife-edge above the intake",118,-64,10,12,44,1.21),
    ("West shoulder of the upper spring",147,-78,13,10,59,.64),
    ("West fractured needle",169,-82,6.1,8.4,70,2.73),
    ("Notched saddle above the pilgrim way",182,-52,14,12,48,1.89),
    ("East cliff of the spillway",120,77,11,13,34,2.01),
    ("East pine summit",154,89,13,11,47,3.40),
    ("Twin quarry needle",183,86,7.2,9.1,60,.45),
    ("Ridge of the far shrines",210,75,12,15,66,2.26),
    ("Sunlit cliff beyond the turnaround",222,-32,9,10,64,3.15)]

# Urban skyline planes flank the bell sightline. Each tuple defines a complete closed building.
# name, X, Y, half width, half depth, foundation, crest, vertical twist, forward lean.
city_towers=[
    ("West induction exchange",74,-39,13,12,-34,91,.64,7),
    ("North relay lens",116,-35,15,12,-40,132,-.58,12),
    ("Crescent archive",154,-21,9,14,-36,165,.47,-9),
    ("Split antenna court",187,10,12,11,-35,184,-.65,8),
    ("East magnetic switchyard",99,50,15,13,-36,89,.66,-10),
    ("East signal chamber",148,59,15,14,-40,136,-.62,12),
    ("Cold storage loom",192,67,12,16,-35,178,.52,-11),
    ("Upper foundry terminal",228,-52,11,14,-40,196,-.48,9),
    ("Reservoir observatory",238,31,13,15,-37,209,.37,7)]

fog_banks=[(51,-7,-14,21),(79,22,-10,24),(96,-24,-4,23),(124,13,-8,29),
           (148,-25,2,32),(164,43,-1,33),(193,10,7,38),(220,-25,12,43)]

market_site=(57.,-16.4,-6.38,-22.)
gate_site=(112.,26.,13.8,16.5)

pathwork_display={"GravityBalustrade":(-5,3,0),"GravityTread":(0,3,0),"GravityLanding":(5,3,0),
                  "CloudBalustrade":(-5,-3,0),"CloudFlagging":(0,-3,0),"CloudArchSpring":(5,-3,0),
                  "GravityTreadQuiet":(-5,10,0),"CloudFlaggingTurn":(0,10,0),"CloudFlaggingRepair":(5,10,0),
                  "CloudBalustradeQuiet":(-5,-8,0)}
