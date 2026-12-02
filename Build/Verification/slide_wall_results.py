"""Reproduce the P1-W measurements from the Shipping route logs copied into the evidence folder."""
import csv
import json
import math
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "验证/P1W-滑铲与跨界贴墙精修"
RECORDS = OUT / "运行记录"
FIXED, NATIVE, CAMPAIGN = (RECORDS / name for name in ("固定步长", "原生实时", "四章回归"))
LIVE_CAMPAIGN = RECORDS / "原生四章"
FACES = {"WestInduction": -240, "EastEaves": 240, "GateInduction": 735}


def rows(folder, name):
    with (folder / (name + ".csv")).open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source))


def event(trace, name, target=None):
    return next(row for row in trace if row["event"] == name and (target is None or row["target"] == target))


def num(row, field):
    return float(row[field])


def since(row, start):
    return round(num(row, "seconds") - num(start, "seconds"), 5)


def percentile(values, q):
    return sorted(values)[math.ceil(q * len(values)) - 1]


def flat_slide(folder):
    trace = rows(folder, "P1WFlat")
    start, end = event(trace, "Slide"), event(trace, "SlideEnd")
    active = [r for r in trace if since(r, start) >= 0 and since(r, end) <= 0]
    start_index = trace.index(start)
    released = next(r for r in active if r["slide_key"] == "0")
    mid = [r for r in active if .29 <= since(r, start) <= .57]
    deceleration = (num(mid[0], "horizontal_cm_s") - num(mid[-1], "horizontal_cm_s")) / since(mid[-1], mid[0])
    gate = [r for r in active if abs(num(r, "x_cm") - 3780) <= 24]
    blocked = next(r for r in trace if r["input"] == "noslide")
    first_decay = next(r for r in active if num(r, "horizontal_cm_s") < num(start, "event_horizontal_cm_s") - .01)
    curve = {r["seconds"]: [since(r, start), num(r, "horizontal_cm_s")] for r in active}
    return {
        "入滑前_cm_s": num(trace[start_index-1], "horizontal_cm_s"),
        "入滑爆发_cm_s": num(start, "event_horizontal_cm_s"),
        "首个衰减采样_s": since(first_decay, start),
        "点按采样时长_s": since(released, start),
        "滑至起身_s": since(end, start),
        "起身速度_cm_s": num(end, "event_horizontal_cm_s"),
        "稳定摩擦段实测_cm_s2": round(deceleration, 2),
        "门梁底面世界Z_cm": 270,
        "通过门梁时胶囊最高点世界Z_cm": round(max(num(r, "z_cm") + num(r, "capsule_half_cm") for r in gate), 2),
        "通过后起身X_cm": num(end, "event_x"),
        "贴门静止按C": {"速度_cm_s": num(blocked, "horizontal_cm_s"), "滑铲状态": blocked["custom"] == "5"},
        "最大滑铲姿态": max(num(r, "slide_pose") for r in active),
        "完整平地速度曲线_列为秒与cm_s": list(curve.values()),
    }


def contact(trace, wall):
    before, after = event(trace, "WallApproach", wall), event(trace, "WallContact", wall)
    face = FACES[wall]
    i = trace.index(after)
    settled = next(r for r in trace[i:] if abs(abs(num(r, "y_cm") - face) - 38) < .06)
    vz = num(before, "event_vertical_cm_s")
    return {
        "接触中心距工作面_cm": round(abs(num(before, "event_y") - face), 2),
        "沿墙入速_cm_s": abs(num(before, "event_vx")),
        "朝墙速度占比": round(abs(num(before, "event_vy")) / num(before, "event_horizontal_cm_s"), 4),
        "接触前后竖直速度_cm_s": [vz, num(after, "event_vertical_cm_s")],
        "按承接公式算得_cm_s": round(min(vz*.58, 260) if vz >= 0 else max(vz*.22, -90), 2),
        "贴合至38厘米采样时间_s": since(settled, after),
    }


def wall_run(folder):
    main, late, pro = (rows(folder, n) for n in ("P1WNormal", "P1WLate", "NorthBridgeProRoute"))
    kick = event(main, "WallKick")
    overlap, safe = event(late, "WallOverlap"), event(late, "WallClearance")
    key_log = (folder / "P1WSlideAndWall-result.txt").read_text(encoding="utf-8-sig").splitlines()
    key_presses = sum(line.startswith("LATE_SHIFT_KEY EastEaves ") for line in key_log)
    before_press = late[late.index(overlap)-1]
    accepted = before_press["shift_key"]=="0" and before_press["realm"]=="0" and any(
        r["seconds"]==overlap["seconds"] and r["event"]=="Shift" and r["shift_key"]=="1"
        and r["realm"]=="1" and r["target"]=="EastEaves" for r in late)
    yaw = [num(r, "yaw_deg") for r in main if r["target"] == "WestInduction" and r["custom"] == "6"]
    plant = next(r for r in pro if r["event"] == "VaultPlant" and 5650 < num(r, "event_x") < 5751)
    lift = next(r for r in pro[pro.index(plant):] if r["event"] == "VaultExit")
    samples = pro[pro.index(plant):pro.index(lift)+1]
    red = [r for r in pro if r["target"] == "EastEaves" and r["custom"] == "6"]
    mid_arc = [r for r in red if -225 < num(r, "vertical_cm_s") < -125]
    return {
        "正常接墙": {"WestInduction": contact(main, "WestInduction"), "EastEaves": contact(main, "EastEaves"),
                    "GateInduction": contact(late, "GateInduction")},
        "左墙视角范围_度": [min(yaw), max(yaw)],
        "蹬墙瞬间": {"视角_度": num(kick, "yaw_deg"), "沿墙_cm_s": abs(num(kick, "event_vx")),
                    "离墙_cm_s": abs(num(kick, "event_vy")), "竖直_cm_s": num(kick, "event_vertical_cm_s"),
                    "水平合速_cm_s": num(kick, "event_horizontal_cm_s")},
        "贴墙中段实测重力_cm_s2": round((num(mid_arc[0], "vertical_cm_s")-num(mid_arc[-1], "vertical_cm_s"))/since(mid_arc[-1], mid_arc[0]), 2),
        "贴墙最大下落速度_cm_s": -min(num(r, "vertical_cm_s") for r in red),
        "晚切": {"胶囊半径_cm": 34, "工作面Y_cm": 240, "侵入深度_cm": round(num(overlap, "event_y")-206, 2),
                 "纠偏后中心至工作面_cm": round(240-num(safe, "event_y"), 2),
                 "晚切按键次数": key_presses, "按下当帧切界成功": accepted, "接上": event(late, "WallContact", "EastEaves")["target"]},
        "墙尾登台": {"前缘X_cm": 5751, "启动X_cm": num(plant, "event_x"),
                     "前缘距离_cm": round(5751-num(plant, "event_x"), 2), "采样过渡_s": since(lift, plant),
                     "采样峰值竖直速度_cm_s": max(num(r, "vertical_cm_s") for r in samples)},
        "望楼路径": {"栖云风灯": any(r["target"] == "HomeBell" for r in main), "覆铁外墙": any(r["target"] == "GateInduction" for r in late)},
        "正常及晚切受伤或复位采样数": sum(r["retry"] == "1" or r["wounded"] == "1" for r in main+late),
    }


def controls():
    results = {}
    for name in ("P1WJumpTap", "P1WJumpHold"):
        trace = rows(NATIVE, name)
        jump = event(trace, "SlideJump")
        samples = trace[trace.index(jump):]
        foot = max(num(r, "z_cm") - num(r, "capsule_half_cm") for r in samples)
        base = trace[trace.index(jump)-1]
        height = foot - (num(base, "z_cm") - num(base, "capsule_half_cm"))
        results[name] = {"竖直初速_cm_s": num(jump, "event_vertical_cm_s"), "水平初速_cm_s": num(jump, "event_horizontal_cm_s"),
                         "脚底上升_cm": round(height, 2), "起跳至滑擦完成回调_s": since(event(trace, "SkidQuiet"), event(trace, "SlideEnd"))}
    brake = rows(NATIVE, "P1WSlideBrake")
    results["退键制动"] = {"入滑至取消_s": since(event(brake, "SlideEnd"), event(brake, "Slide")),
                             "取消至滑擦完成回调_s": since(event(brake, "SkidQuiet"), event(brake, "SlideEnd"))}
    for key, name in (("松W脱墙", "P1WWallBrake"), ("向墙外按D脱墙", "P1WWallStrafe")):
        results[key] = num(event(rows(NATIVE, name), "WallRelease"), "event_horizontal_cm_s")
    return results


def regular_jumps():
    trace = rows(NATIVE, "P1SJumpFeel")
    jumps = [r for r in trace if r["event"] == "Jump"]
    results = {}
    for name, takeoff in zip(("原地长按", "原地点按", "助跑长按"), jumps, strict=True):
        landing = next(r for r in trace[trace.index(takeoff):] if r["event"] in ("LandLight", "LandHeavy"))
        results[name] = {"竖直初速_cm_s": num(takeoff, "event_vertical_cm_s"),
                         "滞空采样_s": since(landing, takeoff),
                         "跨距_cm": round(num(landing, "event_x") - num(takeoff, "event_x"), 2)}
    return results


def frame_stats(data):
    values = [num(r, "wall_ms") for r in data]
    slow = [v > 1000/60 for v in values]
    run = longest = 0
    for over in slow:
        run = run+1 if over else 0
        longest = max(longest, run)
    return {"帧数": len(values), "平均fps": round(1000/statistics.mean(values), 2), "P95_ms": percentile(values, .95),
            "P99_ms": percentile(values, .99), "最长帧_ms": max(values), "超过16.667ms帧数": sum(slow), "最长连续超预算帧数": longest}


def performance(route):
    frames, motion = rows(NATIVE, route+"-frames"), rows(NATIVE, route)
    unique = list({r["seconds"]: r for r in motion}.values())
    # One motion sample precedes the start of measure and one follows endmeasure.
    paired = list(zip(frames, unique[1:-1], strict=True))
    result = {"全程": frame_stats(frames)}
    for title, start, end in (("1-2", 3260, 6240), ("1-5", 12450, 15520)):
        result[title] = frame_stats([r for r, m in paired if start <= num(m, "x_cm") <= end])
    result["超预算帧"] = [{"帧": i+1, "X_cm": num(m, "x_cm"), "耗时_ms": num(r, "wall_ms"),
                         "游戏线程_ms": num(r, "game_thread_ms"), "渲染线程_ms": num(r, "render_thread_ms"), "GPU_ms": num(r, "gpu_ms")}
                         for i, (r, m) in enumerate(paired) if num(r, "wall_ms")>1000/60]
    return result


def main():
    groups = {"固定步长": FIXED, "原生实时": NATIVE, "四章回归": CAMPAIGN, "原生四章": LIVE_CAMPAIGN}
    checks = {name: {p.stem.removesuffix("-result"): p.read_text(encoding="utf-8-sig").splitlines()[-1]
                     for p in sorted(root.glob("*-result.txt"))} for name, root in groups.items()}
    native_routes = {"P1WSlideAndWall", "P1WControlInputs", "NorthBridgeMainRoute", "NorthBridgeProRoute", "P1SJumpFeel"}
    campaign_routes = {"FoundryStreet", "FoundryClimb", "FoundryCall", "FoundryEndingSave"}
    required = {"固定步长": native_routes | {"P1WClearance", "NorthBridgeSafetyChecks"},
                "原生实时": native_routes, "四章回归": campaign_routes, "原生四章": campaign_routes}
    for group, names in required.items():
        assert all(checks[group].get(name) == "PASS" for name in names), group
    geometry = json.loads((FIXED / "NorthBridgeClearance.json").read_text(encoding="utf-8-sig"))
    result = {"发行入口": "发行/RealmShift-Win64/RealmShift.exe", "发行SHA256清单": "构建日志/发行文件校验.json",
              "测试": checks, "滑铲": {name: flat_slide(folder) for name,folder in list(groups.items())[:2]},
              "跨墙": {name: wall_run(folder) for name,folder in list(groups.items())[:2]}, "输入与声音": controls(),
              "普通跳回归": regular_jumps(), "包内网格净空": geometry,
              "建模与交互尺寸": {"实体碰撞厚度_cm": 96, "铜檐最大设计外挑_cm": 15, "预告距离_cm": 2800,
                            "外墙工作面Y_cm": 735, "贴墙走廊扫描起点公差_cm": .25, "贴墙走廊外缘_cm": 180},
              "帧时间": {route: performance(route) for route in ("NorthBridgeMainRoute","NorthBridgeProRoute")},
              "后续章节原生测速段": {s: frame_stats(rows(LIVE_CAMPAIGN, s+"-frames")) for s in ("StreetRoofChain", "RailAndWind", "TowerRise")},
              "采样说明": "帧时间来自 Win64 Shipping 私有桌面的 1920×1080 原生窗口，D3D12、100% 渲染比例。逐帧耗时是连续实时时钟之差。动作时间来自轨迹采样，音效使用原生实时音频混音完成回调，截图来自同版固定步长运行。"}
    flat = result["滑铲"]["原生实时"]
    wall = result["跨墙"]["原生实时"]
    jumps = result["输入与声音"]
    late = wall["晚切"]
    vault = wall["墙尾登台"]
    tests = {
        "平地点按钻门与起身": flat["点按采样时长_s"] <= .08 and .68 <= flat["滑至起身_s"] <= .74
                            and flat["通过门梁时胶囊最高点世界Z_cm"] < 270 and flat["通过后起身X_cm"] > 3835,
        "入滑、减速与原地门槛": 1160 <= flat["入滑爆发_cm_s"] <= 1240 and flat["起身速度_cm_s"] == 760
                                and abs(flat["稳定摩擦段实测_cm_s2"]-860)<2 and not flat["贴门静止按C"]["滑铲状态"],
        "双弧滑铲跳与声音": jumps["P1WJumpTap"]["脚底上升_cm"] < jumps["P1WJumpHold"]["脚底上升_cm"]
                            and all(jumps[key]["竖直初速_cm_s"] == 620 and jumps[key]["起跳至滑擦完成回调_s"] <= .08
                                    for key in ("P1WJumpTap","P1WJumpHold")) and jumps["退键制动"]["取消至滑擦完成回调_s"] <= .08,
        "三面墙的近身承接": all(c["接触中心距工作面_cm"] <= 60 and c["沿墙入速_cm_s"] >= 360 and c["朝墙速度占比"] >= .06
                            and c["贴合至38厘米采样时间_s"] <= .06 and abs(c["接触前后竖直速度_cm_s"][1] - c["按承接公式算得_cm_s"]) <= .02
                            for c in wall["正常接墙"].values()),
        "晚切、接墙与两条望楼线路": 15 <= late["侵入深度_cm"] <= 40 and late["纠偏后中心至工作面_cm"] == 38
                                 and late["晚切按键次数"] == 1 and late["按下当帧切界成功"]
                                 and all(wall["望楼路径"].values()) and wall["正常及晚切受伤或复位采样数"] == 0,
        "墙尾登台": 0 <= vault["前缘距离_cm"] <= 52 and abs(vault["采样过渡_s"]-.18)<.015 and vault["采样峰值竖直速度_cm_s"] <= 650,
        "可见三角面净空": geometry["illegal_instances"] == 0 and not geometry["errors"] and len(geometry["zones"]) == 7,
        "老北桥全程原生帧预算": all(v["全程"]["超过16.667ms帧数"]==0 for v in result["帧时间"].values()),
        "后续章节测速段原生帧预算": all(v["超过16.667ms帧数"]==0 for v in result["后续章节原生测速段"].values()),
    }
    result["验算"] = tests
    path=OUT / "P1W_滑铲贴墙与净空实测.json"
    path.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(path)


if __name__ == "__main__":
    main()

