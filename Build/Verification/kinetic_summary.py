"""Validate a continuous Shipping traversal against the North Bridge movement brief."""
import argparse,csv,json,math
from pathlib import Path
from collections import Counter

def read(path):
    with path.open(encoding="utf-8-sig",newline="") as source:return list(csv.DictReader(source))

def interval(rows,left,right):
    # Interpolate both end crossings. Variable-rate samples are weighted by elapsed play time.
    integral=duration=slow=longest=peak=0.
    for a,b in zip(rows,rows[1:]):
        x0,x1=(float(r["x_cm"]) for r in (a,b))
        if x1==x0:
            if not left<=x0<=right:continue
            lo,hi=0.,1.
        else:
            u,v=sorted(((left-x0)/(x1-x0),(right-x0)/(x1-x0)))
            lo,hi=max(0,u),min(1,v)
            if lo>=hi:continue
        dt=(float(b["seconds"])-float(a["seconds"]))*(hi-lo)
        s0,s1=(float(r["horizontal_cm_s"]) for r in (a,b))
        v0,v1=s0+lo*(s1-s0),s0+hi*(s1-s0)
        integral+=dt*(v0+v1)*.5;duration+=dt;peak=max(peak,v0,v1)
        if v0<650 and v1<650:slow+=dt
        elif v0<650:
            slow+=dt*(650-v0)/(v1-v0)
        elif v1<650:slow=dt*(650-v1)/(v0-v1)
        else:slow=0.
        longest=max(slow,longest)
        if v1>=650:slow=0.
    if not duration or float(rows[0]["x_cm"])>left or float(rows[-1]["x_cm"])<right:
        raise ValueError(f"Trace does not span {left} to {right}")
    return dict(duration_s=round(duration,4),average_cm_s=round(integral/duration,2),peak_cm_s=round(peak,2),
                longest_below_650_s=round(longest,4))

def analyze(motion,frames):
    rows=read(motion);times=sorted(float(r["wall_ms"]) for r in read(frames))
    spans={f"{a}-{b}":interval(rows,a,b) for a,b in [(1100,15500),(1400,15300)]}
    moves=[dict(name=r["event"],x_cm=float(r["x_cm"]),time_s=float(r["seconds"]),realm=["Iron","Cloud"][int(r["realm"])],
                horizontal_cm_s=float(r["event_horizontal_cm_s"]),vertical_cm_s=float(r["event_vertical_cm_s"])) for r in rows if r["event"]]
    pattern=["Slide","SlideJump","WallRun","WallKick","WallRun","WallKick","VaultExit","MagneticRelease","PulseBounce","PulseBounce",
             "Slide","SlideJump","MagneticRelease","SilkRelease","WallRun","WallKick"]
    events=[m["name"] for m in moves]
    contacts=[(r["target"],r["realm"]) for r in rows if r["event"]=="WallRun"]
    rail=[float(r["horizontal_cm_s"]) for r in rows if r["custom"]=="3" and r["target"]=="IntakeRail"]
    wind=[r for r in rows if r["wind"].startswith("IntakeUpdraft") and r["movement"]=="3" and r["custom"]=="0"]
    p95=times[math.ceil(len(times)*.95)-1]
    rail_cruise=[float(r["horizontal_cm_s"]) for r in rows if r["custom"]=="3" and 10700<=float(r["x_cm"])<=11400]
    air_landings=[dict(x_cm=float(b["x_cm"]),incoming_cm_s=float(a["horizontal_cm_s"]),
                       applied_cm_s=float(b["event_horizontal_cm_s"])) for a,b in zip(rows,rows[1:])
                  if b["event"]=="Slide" and a["movement"]=="3"]
    dry=longest_dry=0.
    for a,b in zip(rows,rows[1:]):
        if all(1350<=float(r["x_cm"])<=15500 and r["movement"] in ("1","2") and r["custom"]=="0" for r in (a,b)):
            dry+=math.hypot(float(b["x_cm"])-float(a["x_cm"]),float(b["y_cm"])-float(a["y_cm"]))
            longest_dry=max(dry,longest_dry)
        else:dry=0.
    vault=[float(r["horizontal_cm_s"]) for r in rows if r["custom"]=="4"]
    rolls={target:round(max(abs(float(r["wall_roll"])) for r in rows if r["custom"]=="6" and r["target"]==target),2) for target,_ in contacts}
    gates={"continuous_combo":events==pattern,"walls":contacts==[("WestInduction","0"),("EastEaves","1"),("GateEaves","1")],
           "rail_to_wind":bool(rail and wind) and max(rail)>=1650 and max(float(r["vertical_cm_s"]) for r in wind)>380,
           "no_respawn":all(r["retry"]=="0" for r in rows),
           "forward_crossing":all(float(b["x_cm"])>=float(a["x_cm"])-1 for a,b in zip(rows,rows[1:])
                                  if 1100<=float(a["x_cm"])<=15500),
           "air_slide_inherits_speed":bool(air_landings) and all(s["applied_cm_s"]+.05>=s["incoming_cm_s"] for s in air_landings),
           "native_frame_p95":p95<=16.67,"longest_ordinary_ground_below_10m":longest_dry<=1000,
           "speed_windows":all(v["average_cm_s"]>=950 and v["peak_cm_s"]>=1800 and v["longest_below_650_s"]<=1.5 for v in spans.values())}
    limits={"Slide":(1180,0),"SlideJump":(1260,560),"WallRun":(1150,0),"WallKick":(1220,590),"VaultExit":(980,0),
            "PulseBounce":(1320,640),"MagneticRelease":(1850,380),"SilkRelease":(1450,520)}
    for name,(h,z) in limits.items():
        instances=[m for m in moves if m["name"]==name]
        gates[name]=bool(instances) and all(m["horizontal_cm_s"]>=h-.02 and m["vertical_cm_s"]>=z-.02 for m in instances)
    return dict(windows=spans,actions=moves,mode_frames=dict(Counter(r["custom"] for r in rows)),
                air_slide_landings=air_landings,rail_cruise_cm_s=round(sum(rail_cruise)/len(rail_cruise),2) if rail_cruise else 0,
                rail_peak_cm_s=round(max(rail,default=0),2),wind_peak_vertical_cm_s=max((float(r["vertical_cm_s"]) for r in wind),default=0),
                wind_rise_cm=round(max((float(r["z_cm"]) for r in wind),default=0)-min((float(r["z_cm"]) for r in wind),default=0),2),
                longest_ordinary_ground_cm=round(longest_dry,2),wall_roll_degrees=rolls,
                fov_deg=[min(float(r["fov"]) for r in rows),max(float(r["fov"]) for r in rows)],
                vault_horizontal_range_cm_s=[min(vault),max(vault)] if vault else [],
                native_frames=len(times),native_average_ms=round(sum(times)/len(times),3),
                native_p95_ms=round(p95,3),native_max_ms=round(max(times),3),frames_over_33_33_ms=sum(t>1000/30 for t in times),checks=gates)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for field in ("motion","frames","output"):p.add_argument(field,type=Path)
    a=p.parse_args();out=analyze(a.motion,a.frames)
    a.output.write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(out["checks"],ensure_ascii=False))
    raise SystemExit(0 if all(out["checks"].values()) else 1)
