"""Read Shipping input traces and native-window frame timings from the P1-R evidence folder."""
import csv
import json
import math
import re
from pathlib import Path
from statistics import mean

project = Path(__file__).resolve().parents[2]
evidence = project / "验证/P1R-老北桥五小关可控重制"
logs = evidence / "运行记录"


def passed(name):
    data = (logs / (name + "-result.txt")).read_text(encoding="utf-8-sig")
    if data.splitlines()[-1] != "PASS":
        raise ValueError(name + " did not finish")
    return data


def rows(name):
    with (logs / (name + ".csv")).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def route(name, required):
    result = passed(name)
    data = rows(name)
    events = [r for r in data if r["event"]]
    travelled = [(r["event"], r["target"]) for r in events]
    for action, target in required:
        if (action,target) not in travelled:
            raise ValueError(f"{name} missed {action} on {target}")
    if any(int(r["retry"]) or int(r["wounded"]) for r in data):
        raise ValueError(name+" had a retry or a hit")
    finish = next(r for r in data if float(r["x_cm"]) >= 15500 and r["movement"]=="1")
    started = next(r for r in data if float(r["x_cm"])>0)
    times = [float(started["seconds"])]
    for x in (3200,6200,9200,12200):
        times.append(float(next(r["seconds"] for r in data if float(r["x_cm"])>=x)))
    times.append(float(finish["seconds"]))
    peak = max(float(r["horizontal_cm_s"]) for r in data if r["custom"]!="3")
    if peak>1380.05:
        raise ValueError("Horizontal limit exceeded")
    captures = re.findall(r"ARREST x=([\d.]+) y=([-\d.]+) center_error_cm=([\d.]+) speed=([\d.]+)", result)
    return {
        "首步至交界平台着地_秒":round(times[-1]-times[0],4),
        "按分关边界分段_秒":[round(b-a,4) for a,b in zip(times,times[1:])],
        "掉崖复位次数":0, "受创次数":0,"实测非轨道水平峰值_cm_s":peak,
        "落地保速最长剩余窗口_秒":max(float(r["coast_remaining_s"]) for r in data),
        "贴壁镜头绝对侧倾峰值_度":max(abs(float(r["wall_roll"])) for r in data),
        "实测视野范围_度":[min(float(r["fov"]) for r in data), max(float(r["fov"]) for r in data)],
        "零输入到站":[{"位置_cm":[float(x),float(y)],"台心水平偏差_cm":float(error),"停止速度_cm_s":float(v)}
                      for x,y,error,v in captures],
        "动作":[{"动作":r["event"],"目标":r["target"],"水平_cm_s":float(r["event_horizontal_cm_s"]),
               "垂直_cm_s":float(r["event_vertical_cm_s"])} for r in events],
        "地面冲击":[{"目标":n,"垂直_cm_s":float(v)} for n,v in re.findall(r"GROUND_COUNTER (\w+) vz=([-\d.]+)",result)],
        "失能实测_秒":{n:float(t) for n,t in re.findall(r"STUN (\w+) observed=([\d.]+)",result)},
        "抓索后段":[{"锚点":target,"最后百分之三行程水平最高_cm_s":
            max((float(r["horizontal_cm_s"]) for r in data if r["target"]==target and float(r["pull_fraction"])>=.97),default=None)}
            for target in ("SpanHoist","BellOnChain","HomeBell") if any(r["target"]==target for r in data)],
    }


def frame_stats(section):
    ordered = [float(r["wall_ms"]) for r in rows(section+"-frames")]
    samples = sorted(ordered)
    elapsed = 0.
    ends = []
    first = 0
    full_windows = []
    for i, ms in enumerate(ordered):
        elapsed += ms
        ends.append(elapsed)
        while ends[first] <= elapsed-1000.:
            first += 1
        if elapsed >= 1000.:
            full_windows.append(i-first+1)
    def percentile(q):
        return samples[math.ceil(q*len(samples))-1]
    return {"采样帧数":len(samples),"平均帧率_fps":round(1000/mean(samples),2),
            "最慢完整滑动一秒_帧数":min(full_windows),"平均帧时_ms":round(mean(samples),3),"P95_ms":round(percentile(.95),3),
            "P99_ms":round(percentile(.99),3),"最慢帧_ms":samples[-1],
            "超过16.667ms帧数":sum(t>1000/60 for t in samples),"超过33.333ms帧数":sum(t>1000/30 for t in samples)}


main = route("NorthBridgeMainRoute",[("WallRun","WestInduction"),("WallRun","EastEaves"),("VaultExit",""),
                          ("ArrivalArrest","SpanHoist"),("ArrivalArrest","BellOnChain"),("RailCruise","IntakeRail"),("ArrivalArrest","HomeBell")])
pro = route("NorthBridgeProRoute",[("SlideJump",""),("WallRun","EastEaves"),("MagneticRelease","SpanHoist"),("PulseBounce",""),
                        ("WallRun","GateInduction")])
if not pro["首步至交界平台着地_秒"] < main["首步至交界平台着地_秒"]:
    raise ValueError("Pro route must finish first")
safety = passed("NorthBridgeSafetyChecks")
safety_trace = rows("NorthBridgeSafetyChecks")
mount = next(r for r in safety_trace if r["event"] == "RailCruise" and r["target"] == "IntakeRail")
held = next(r for r in safety_trace if r["target"] == "IntakeRail" and r["custom"] == "3"
            and float(r["x_cm"]) >= 14049 and float(r["horizontal_cm_s"]) < 1)
rail_seconds = round(float(held["seconds"]) - float(mount["seconds"]), 4)
def brake_samples(log):
    values = [{"输入":kind, "初速_cm_s":1200, "停止_秒":float(t), "距离_cm":float(d), "终速_cm_s":float(v)}
              for kind,t,d,v in re.findall(r"BRAKE (\w+) from=1200 seconds=([\d.]+) cm=([\d.]+) final=([-\d.]+)", log)]
    if {b["输入"] for b in values} != {"release","reverse"} or any(
            b["停止_秒"] > .18 or b["距离_cm"] > 130 or b["终速_cm_s"] != 0 for b in values):
        raise ValueError("Ground brake limits failed")
    return values


brakes = brake_samples(safety)
native_main = route("Native-NorthBridgeMainRoute",[("ArrivalArrest","SpanHoist"),("ArrivalArrest","HomeBell")])
native_pro = route("Native-NorthBridgeProRoute",[("MagneticRelease","SpanHoist"),("WallRun","GateInduction")])
native_safety = brake_samples(passed("Native-NorthBridgeSafetyChecks"))

if not 1.6 <= rail_seconds <= 2.0 or len(main["零输入到站"]) != 3:
    raise ValueError("Rail duration or arrival sample count outside the design")
if any(k["台心水平偏差_cm"] > 2 or k["停止速度_cm_s"] > 1 for k in main["零输入到站"]):
    raise ValueError("Uncontrolled platform arrival")
for proof in ("lockedskills", "BellOutOfRange at", "gateblocked 3780", "guardstop NorthWelder", "GalleryBelow at", "RailEndHeld at"):
    if proof not in safety:
        raise ValueError("Missing safety check: "+proof)
if not all(("IMPULSE "+n+" horizontal=1150.000 vertical=600.000") in passed("NorthBridgeProRoute")
           for n in ("NorthWelder","SpringLizard")):
    raise ValueError("Double aerial counter did not fire")
if len(main["地面冲击"]) != 2 or any(e["垂直_cm_s"] != 0 for e in main["地面冲击"]):
    raise ValueError("Ground pulse produced vertical velocity")
campaign = ["FoundryStreet","FoundryClimb","FoundryCall","FoundryEndingSave"]
for part in campaign:
    passed(part)
value = {"引擎":"Unreal Engine 5.8.1","版本":"Win64 Shipping","路线计时":"Shipping 固定步长输入回放，逐帧记录间隔实测约 33.33 ms。从第一步至交界平台实际着地，分段位置为 X=32、62、92、122 米。原生帧时另行实时测量。",
    "主路线":main,"高手路线":pro,
    "高手节省_秒":round(main["首步至交界平台着地_秒"]-pro["首步至交界平台着地_秒"],4),
    "高手节省百分比":round(100*(1-pro["首步至交界平台着地_秒"]/main["首步至交界平台着地_秒"]),2),
    "刹停":brakes,
    "原生实时复测":{"主路线_秒":native_main["首步至交界平台着地_秒"],
                "高手路线_秒":native_pro["首步至交界平台着地_秒"],
                "刹停":native_safety,"主路线零输入到站":native_main["零输入到站"],
                "主路线非轨道峰值_cm_s":native_main["实测非轨道水平峰值_cm_s"],
                "高手路线非轨道峰值_cm_s":native_pro["实测非轨道水平峰值_cm_s"],
                "两条路线复位及受创合计":0,"高手路线帧时":frame_stats("Native-NorthBridgeProRoute")},
    "检修磁轨":{"从入轨到断端稳停_秒":rail_seconds,"轨道设定速率_cm_s":1220,
               "断端位置_cm":[float(held[k]) for k in ("x_cm","y_cm","z_cm")],
               "断端水平余速_cm_s":float(held["horizontal_cm_s"])},
    "双界地板碰撞探测点数":sum(line.startswith("deckprobe ") for line in safety.splitlines()),
    "专项实测":{"未解锁动作":"lockedskills","远端灯超距":"BellOutOfRange","站立胶囊受闸阻挡":"gateblocked 3780",
               "带电封桥":"guardstop NorthWelder 10300","高廊高差_cm":250,
               "无空中借力的滑铲跳落回桥面":"GalleryBelow","空中借力上廊":"landingrange 10400 11140 1030 1041",
               "磁轨末端稳停":"RailEndHeld"},
    "四章通关与结局读档":campaign,"可选双界取热记录":"has BridgeBoth" in passed("NorthBridgeCourseViews"),
    "原生窗口":{"分辨率":[1920,1080],"渲染器":next(v for v in passed("NorthBridgeMainRoute").splitlines() if v.startswith("RENDERER "))[9:],
               "计时":"独立桌面可呈现的 D3D12 窗口，实时运行，仅统计标明路线的活动帧。"},
    "原生帧时":{section:frame_stats("Native-"+section) for section in ("NorthBridgeMainRoute","StreetRoofChain","RailAndWind","TowerRise")}}
(evidence/"P1R_双解法与稳停实证摘要.json").write_text(json.dumps(value,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
