"""Derive P1-W2 acceptance measurements from the copied Win64 Shipping recordings."""
import csv
import json
import math
import re
from pathlib import Path
from slide_wall_results import frame_stats

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "验证/P1W2-同侧续墙与顺滑滑铲"
RECORDS = OUT / "运行记录"
LIVE, FIXED, STORY, IME = (RECORDS / k for k in ("原生实时", "固定步长", "四章回归", "中文输入"))
STORY_ROUTES = ("FoundryStreet", "FoundryClimb", "FoundryCall", "FoundryEndingSave")


def read(folder, stem):
    with (folder / (stem + ".csv")).open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def log(folder, stem):
    text = (folder / (stem + "-result.txt")).read_text(encoding="utf-8-sig")
    assert text.rstrip().endswith("PASS"), stem
    return text


def n(row, key):
    return float(row[key])


def action(trace, name, target=None, after=0):
    return next(r for r in trace if r["event"] == name and n(r, "event_x") > after
                and (target is None or r["target"] == target))


def coord(row):
    return [n(row, "event_" + axis) for axis in "xyz"]


def delta(end, start):
    return round(n(end, "seconds") - n(start, "seconds"), 5)


def wall(trace, target):
    start = action(trace, "WallRun", target)
    center = n(start, "event_y")
    close = next(r for r in trace[trace.index(start):] if abs(n(r, "y_cm") + 107) <= .3)
    return {"接墙坐标_cm": coord(start), "初始中心至墙面_cm": round(center + 145, 2),
            "贴至38cm所用_s": delta(close, start), "切向入速_cm_s": n(start, "event_vx")}


def lands(trace):
    return next(r for r in trace if r["event"] in ("LandHeavy", "LandLight") and n(r, "event_x") > 5840)


def measurements(folder):
    standing, braking, relay, early = (read(folder, "P1W2"+s) for s in ("Standing", "Braking", "Relay", "EarlyKick"))
    text = log(folder, "P1W2Intuitive")
    zero = action(standing, "Slide")
    crawl = [r for r in standing if 3735 < n(r, "x_cm") < 3790 and r["custom"] == "5"]
    first, end = action(braking, "Slide"), action(braking, "SlideEnd")
    active = braking[braking.index(first):braking.index(end)+1]
    cruise = next(r for r in active if n(r, "horizontal_cm_s") >= 919.8)
    stood = next(r for r in braking[braking.index(end):] if n(r, "capsule_half_cm") >= 87.75)
    match = re.search(r"SLIDE_BRAKE elapsed=(\S+) travel_cm=(\S+) x=(\S+)", text)
    tm, cm, stop_x = map(float, match.groups())
    grab = action(relay, "WallRun", "WestInduction")
    joint = action(relay, "WallRelay", "EastEaves")
    shift = action(relay, "Shift", after=4900)
    z = [n(grab, "event_z")] + [n(r, "z_cm") for r in relay[relay.index(grab):]
                                if delta(r, grab) <= .8]
    both = [r for r in relay if r["d_down"] == r["w_down"] == "1" and n(r, "x_cm") > 4350]
    next_release = next(r for r in relay[relay.index(both[-1])+1:] if r["d_down"] == "0")
    early_shift = action(early, "Shift", after=4780)
    early_relay = action(early, "WallRelay")
    kick = action(early, "WallKick")
    release = action(relay, "WallRelease", after=5790)
    normal_land, kick_land = lands(relay), lands(early)
    result = {
        "静止钻门": {"开始速度_cm_s": n(zero, "event_horizontal_cm_s"), "胶囊半高_cm": n(zero, "capsule_half_cm"),
                  "闸下实测速度_cm_s": [min(n(r, "horizontal_cm_s") for r in crawl), max(n(r, "horizontal_cm_s") for r in crawl)]},
        "滑铲与制动": {"按键X_cm": n(first, "event_x"), "入速_cm_s": n(first, "event_horizontal_cm_s"),
                   "达到920_s": delta(cruise, first), "最高速度_cm_s": max(n(r, "horizontal_cm_s") for r in active),
                   "侧倾峰值_deg": max(abs(n(r, "camera_roll_deg")) for r in active),
                   "开始起身X_cm": n(end, "event_x"), "恢复跑速_cm_s": n(end, "event_horizontal_cm_s"),
                   "恢复全高X_cm": n(stood, "x_cm"), "松W至站稳_s": tm, "松W至站稳_cm": cm,
                   "停止X_cm": stop_x, "距崖边_cm": round(4450-stop_x, 2)},
        "直行与同侧换界": {"首墙": wall(relay, "WestInduction"), "接墙前A键采样数": sum(int(r["a_down"]) for r in relay[:relay.index(grab)+1]),
                      "入墙视角偏航_deg": n(grab, "yaw_deg"), "前0.8秒高度极差_cm": round(max(z)-min(z), 2),
                      "侧倾峰值_deg": max(abs(n(r, "camera_roll_deg")) for r in relay if r["custom"] == "6"),
                      "W加D持续_s": delta(next_release, both[0]), "W加D期间离墙采样数": sum(r["custom"] != "6" for r in both),
                      "换界按键X_cm": n(shift, "event_x"), "钢墙换木墙同帧同坐标": shift["seconds"] == joint["seconds"] and coord(shift) == coord(joint),
                      "换界前后切向速度_cm_s": [n(shift, "event_vx"), n(joint, "event_vx")],
                      "换界时跳跃键": int(joint["jump_key"]), "各次墙步_s": [n(r, "seconds") for r in relay if r["event"]=="WallStep"],
                      "提前换界X_cm": n(early_shift, "event_x"), "提前换界至接墙_s": delta(early_relay, early_shift),
                      "不跳出墙坐标_cm": coord(release), "不跳落台坐标_cm": coord(normal_land), "蹬跳落台坐标_cm": coord(kick_land),
                      "蹬跳切向_法向_合速_竖直_cm_s": [n(kick, f) for f in ("event_vx","event_vy","event_horizontal_cm_s","event_vertical_cm_s")]},
    }
    checks = {
        "静止按键钻门": n(zero, "event_horizontal_cm_s") == 0 and n(zero, "capsule_half_cm") == 54 and all(abs(n(r, "horizontal_cm_s")-540) < .5 for r in crawl),
        "过门收铲及崖前制动": n(stood, "x_cm") < 4250 and abs(n(end, "event_horizontal_cm_s")-760) < .5 and tm <= .18 and cm <= 95 and stop_x < 4450,
        "无A直上墙及水平首段": all(r["a_down"] == "0" for r in relay[:relay.index(grab)+1]) and max(z)-min(z) < 8 and -10 <= n(grab, "yaw_deg") <= 0,
        "同帧换界及早切接墙": result["直行与同侧换界"]["钢墙换木墙同帧同坐标"] and joint["jump_key"] == "0" and 0 < delta(early_relay,early_shift) <= .22,
        "外侧方向键及两种落台": len(both)>0 and delta(next_release,both[0]) >= .39 and all(r["custom"] == "6" for r in both) and
                          all(5840 <= n(r,"event_x") <= 6880 and abs(n(r,"event_y")) < 410 for r in (normal_land,kick_land)),
        "镜头和速度": result["滑铲与制动"]["侧倾峰值_deg"] <= 1.5 and result["直行与同侧换界"]["侧倾峰值_deg"] <= 4.51 and
                   919.8 <= max(n(r,"horizontal_cm_s") for r in active) <= 920.2,
    }
    return result, checks


def main():
    live, live_ok = measurements(LIVE)
    fixed, fixed_ok = measurements(FIXED)
    controls = {k:read(LIVE,"P1W2"+k) for k in ("AirQueue","LateRelay","CoyoteKick","UnderGate","WallIdle")}
    log(LIVE,"P1W2Controls")
    late = controls["LateRelay"]
    coyote = controls["CoyoteKick"]
    pro = read(LIVE,"NorthBridgeProRoute")
    pro_wood = action(pro,"WallRun","EastEaves")
    pro_kick = action(pro,"WallKick",after=5400)
    gate = action(pro,"WallRun","GateInduction")
    gate_kick = action(pro,"WallKick",after=14500)
    jumps = {}
    for kind in ("Tap","Hold"):
        trace = read(LIVE,"P1W2SlideJump"+kind)
        start = action(trace,"SlideJump")
        airborne = trace[trace.index(start):]
        foot = n(start,"event_z") - 54
        heading = math.degrees(math.atan2(n(start,"event_vy"),n(start,"event_vx")))
        jumps[kind] = {"发射航向_deg":round(heading,3),"水平_cm_s":n(start,"event_horizontal_cm_s"),
                       "竖直_cm_s":n(start,"event_vertical_cm_s"),"脚底上升_cm":round(max(n(r,"z_cm")-n(r,"capsule_half_cm") for r in airborne)-foot,2)}
    queue = controls["AirQueue"]
    queued = action(queue,"Slide",after=3000)
    game_ime = log(IME, "P1W2NativeIme")
    windows = read(IME, "P1W2NativeIme")
    clearance = json.loads((FIXED/"NorthBridgeClearance.json").read_text(encoding="utf-8-sig"))
    perf = {k:frame_stats(read(f,k+"-frames")) for f, keys in ((LIVE,("NorthBridgeMainRoute","NorthBridgeProRoute")),
                                          (STORY,("StreetRoofChain","RailAndWind","TowerRise"))) for k in keys}
    repeats = RECORDS/"帧时间复测"
    repeated = {f.stem.removesuffix("-frames"): frame_stats(read(repeats,f.stem)) for f in sorted(repeats.glob("*-frames.csv"))}
    baseline_dir = RECORDS/"换界帧节奏调整前"
    baseline = {f.stem.removesuffix("-frames"):frame_stats(read(baseline_dir,f.stem)) for f in sorted(baseline_dir.glob("*-frames.csv"))}
    for route in STORY_ROUTES:log(STORY,route)
    for route in ("NorthBridgeMainRoute","NorthBridgeProRoute"):log(LIVE,route)
    for route in ("P1WClearance","NorthBridgeSafetyChecks"):log(FIXED,route)
    tests = {"原生实时":live_ok,"固定步长":fixed_ok,"回归":{
        "中文窗口三条滑铲绑定": game_ime.count("ImmGetContext=NULL HKL=0x08040804") == 2 and sum(r["event"]=="Slide" for r in windows)==3,
        "空中解锁且松开后仍在落地当帧压低": n(queued,"capsule_half_cm")==54 and queued["slide_key"]=="0" and any(r["event"] in ("LandLight","LandHeavy") and r["seconds"]==queued["seconds"] for r in queue),
        "迟切与独立左右键": action(late,"WallRelay")["target"]=="EastEaves" and any(r["d_down"]=="1" and r["w_down"]=="0" and r["custom"]=="6" for r in late) and any(r["a_down"]=="1" and r["w_down"]=="0" and r["custom"]=="6" for r in controls["WallIdle"]),
        "离墙宽限蹬跳": .14 <= delta(action(coyote,"WallKick"),action(coyote,"WallRelease")) <= .22,
        "闸下稳停": any(r["input"]=="stamp" and r["custom"]=="5" and n(r,"horizontal_cm_s")<1 and abs(n(r,"x_cm")-3760)<54 for r in controls["UnderGate"]),
        "高手直达后半面及望楼蹬跳": n(pro_wood,"event_x")>=5470 and not any(r["event"]=="WallRun" and r["target"]=="WestInduction" for r in pro) and n(pro_kick,"event_x")<5840 and n(gate_kick,"event_x")>n(gate,"event_x"),
        "滑铲跳随视角且支持短跳": all(abs(v["发射航向_deg"]-18)<.1 and 1080<=v["水平_cm_s"]<=1160 and v["竖直_cm_s"]==620 for v in jumps.values()) and jumps["Hold"]["脚底上升_cm"]>jumps["Tap"]["脚底上升_cm"]+20,
        "模型净空": len(clearance["zones"])==7 and not clearance["errors"] and not clearance["intersections"],
        "四章同档及结局重载": True,
        "五段原生帧时间与首章复测": len(repeated)==2 and all(v["超过16.667ms帧数"]==0 for v in (*perf.values(),*repeated.values()))}}
    cfg = (LIVE/"实测画质.ini").read_text(encoding="utf-8-sig")
    assert "sg.ResolutionQuality=100" in cfg and "bUseDynamicResolution=False" in cfg
    result = {"项目":"双界调律","构建":"Win64 Shipping","渲染配置":{"显卡":"NVIDIA GeForce RTX 5070 Ti Laptop GPU","RHI":"D3D12","客户区像素":[1920,1080],"渲染比例_pct":100,"动态分辨率":False,"画质档":2},"采样说明":"动作来自玩家控制器或原生窗口消息。坐标为 UE 世界厘米，动作事件位置为胶囊中心。帧时间来自 1920×1080 原生 D3D12 窗口的逐帧墙钟。固定步长不用于帧率。",
              "关卡尺寸_cm":{"过闸门至引桥末端":690,"覆铁起跑桥":[3550,4450,560,145],"左侧墙面Y":-145,"重叠X":[5020,5180],"RootFar平台X_宽_标高":[5840,6880,820,205]},
              "原生窗口":live,"固定步长":fixed,"滑铲跳":jumps,"补充控制":{"提前按铲且松手后落地事件坐标_cm":coord(queued),
              "迟切X_cm":n(action(late,"WallRelay"),"event_x"),"自然离墙后按跳_s":delta(action(coyote,"WallKick"),action(coyote,"WallRelease")),
              "高手滑铲跳坐标_cm":coord(action(pro,"SlideJump")),"高手直达红木墙坐标_cm":coord(pro_wood),"高手尾端蹬跳坐标_cm":coord(pro_kick),
              "望楼入墙坐标_cm":coord(gate),"望楼蹬跳坐标_cm":coord(gate_kick)},
              "原生输入":{"隔离旧存档":"Turn 006 发行版正常游玩保存至 BridgeHead，再由本版继续。",
                         "窗口语言及输入法上下文":re.findall(r"IME native gameplay HWND: ([^\r\n]+)",game_ime),
                         "Windows消息":"WM_KEYDOWN/UP LeftShift、C、W、LeftCtrl，WM_XBUTTONDOWN/UP XBUTTON1","触发滑铲次数":sum(r["event"]=="Slide" for r in windows)},
              "净空扫描":clearance,"连续四章":{k:"PASS" for k in STORY_ROUTES},"原生帧时间":perf,
              "同版本帧时间复测":repeated,"调整前帧时间":baseline,
              "换界帧节奏":"老北桥进入游玩及换界后的 0.28 秒内使用引擎 90 fps 节奏，随后恢复玩家原上限。已有更低的上限优先。",
              "五段均未超过16.667ms":all(v["超过16.667ms帧数"]==0 for v in perf.values()),"验算":tests}
    (OUT/"P1W2_同侧续墙与滑铲实测.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    missing=[group+"/"+k for group, checks in tests.items() for k,v in checks.items() if not v]
    if missing:raise SystemExit(", ".join(missing))
    print("PASS",sum(len(c) for c in tests.values()),"checks")


if __name__ == "__main__":
    main()
