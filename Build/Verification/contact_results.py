"""Measure the isolated Win64 runs and the PCM files delivered with turn 005."""
from collections import Counter
import csv
import hashlib
import itertools
import json
import math
from pathlib import Path
import re
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFont

PROJECT = Path(__file__).resolve().parents[2]
OUT = PROJECT / "验证/P1S-干脆重量感打磨"
LOGS = OUT / "运行记录"
OLD, LIVE, FIXED = (LOGS / n for n in ("004-Realtime", "005-Realtime", "005-Fixed"))
MAIN, PRO, SAFE = ("NorthBridgeMainRoute", "NorthBridgeProRoute", "NorthBridgeSafetyChecks")


def rows(folder, name):
    with (folder / (name + ".csv")).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def passed(folder, name):
    log = (folder / (name+"-result.txt")).read_text(encoding="utf-8-sig")
    if log.splitlines()[-1] != "PASS":
        raise ValueError(f"{folder.name}/{name} did not pass")
    return log


def unique_frames(samples):
    return [list(group)[-1] for _, group in itertools.groupby(samples, key=lambda r: r["seconds"])]


def jumps(folder):
    passed(folder, "P1SJumpFeel")
    data = unique_frames(rows(folder, "P1SJumpFeel"))
    result = []
    for airborne, group in itertools.groupby(enumerate(data), key=lambda p: p[1]["movement"] == "3"):
        if not airborne:
            continue
        flight = list(group)
        start = data[flight[0][0]-1]
        end = data[flight[-1][0]+1]
        apex = max((r for _, r in flight), key=lambda r: float(r["z_cm"]))
        t0, top, land = [float(r["seconds"]) for r in (start, apex, end)]
        result.append({
            "上升_s": round(top-t0, 4), "下落_s": round(land-top, 4),
            "滞空_s": round(land-t0, 4), "跳高_cm": round(float(apex["z_cm"])-float(start["z_cm"]), 2),
            "水平跨距_cm": round(math.hypot(float(end["x_cm"])-float(start["x_cm"]),
                                          float(end["y_cm"])-float(start["y_cm"])), 2),
            "触地末帧分辨率_ms": round(1000*(land-float(flight[-1][1]["seconds"])), 2),
        })
    if len(result) != 3:
        raise ValueError(f"Expected three distinct jumps, found {len(result)}")
    return dict(zip(("原地长按", "原地短按", "助跑长按"), result))


def rope_curves(folder):
    data = rows(folder, MAIN)
    points = unique_frames(data)
    result = {}
    at = lambda r: np.array([float(r[k]) for k in ("x_cm", "y_cm", "z_cm")])
    for name in ("SpanHoist", "BellOnChain", "HomeBell"):
        indices = [i for i,r in enumerate(points) if r["target"]==name and r["custom"] in ("1", "2")]
        if not indices:
            raise ValueError(f"Missing pull on {name}")
        path = points[indices[0]-1:indices[-1]+2]
        t = np.array([float(r["seconds"]) for r in path])
        distance = np.r_[0., np.cumsum(np.linalg.norm(np.diff([at(r) for r in path], axis=0), axis=1))]
        length = distance[-1]
        split = np.interp(.86*length, distance, t)
        item = {"实走弧长_cm": round(length, 2), "前86%平均三维速度_cm_s":round(.86*length/(split-t[0]), 1),
                "末14%耗时_s":round(t[-1]-split, 4), "全程_s":round(t[-1]-t[0],4)}
        if "pull_elapsed_s" in data[0]:
            flight = [r for r in data if r["target"]==name and r["custom"] in ("1","2")]
            speed = np.array([float(r["pull_speed_cm_s"]) for r in flight])
            clock = np.array([float(r["pull_elapsed_s"]) for r in flight])
            peak = np.max(speed)
            first = int(np.flatnonzero(speed>=peak-.01)[0])
            landing = next(r for r in data if r["event"]=="ArrivalArrest" and r["target"]==name)
            item["牵引巡航_cm_s"] = round(peak, 1)
            item["进入巡航的相邻采样_s"] = [round(float(clock[max(0,first-1)]),5), round(float(clock[first]),5)]
            item["运动组件实测末14%_s"] = round(float(landing["pull_elapsed_s"])-float(np.interp(
                .86,[float(r["pull_fraction"]) for r in flight],clock)),4)
            item["到站剩余速度_cm_s"] = float(landing["event_horizontal_cm_s"])
        result[name] = item
    return result


def landing_errors(log):
    return [{"台心X_cm":float(x),"台心Y_cm":float(y),"水平偏差_cm":float(error),"余速_cm_s":float(speed)}
            for x,y,error,speed in re.findall(r"ARREST x=([\d.]+) y=([-\d.]+) center_error_cm=([\d.]+) speed=([\d.]+)",log)]


def runs(folder):
    summary = {}
    for name in (MAIN, PRO, SAFE):
        log = passed(folder,name)
        data = rows(folder,name)
        errors = landing_errors(log)
        if not errors or any(r["水平偏差_cm"]!=0 or r["余速_cm_s"]!=0 for r in errors):
            raise ValueError(f"{name} did not stop exactly on its targets")
        wounds = [r for r in data if int(r["wounded"])]
        retries = [r for r in data if int(r["retry"])]
        if retries or (wounds and name != SAFE):
            raise ValueError(f"{name} had an unexpected hit or recovery")
        item = {"结果":"PASS","到站":errors,"复位帧数":len(retries)}
        if name != SAFE:
            item["受创帧数"] = len(wounds)
        if name == MAIN:
            sounds = [r for r in data if r["event"] in ("Footstep","WallStep","LandLight","LandHeavy","WallContact")]
            if any(not r["cue"] for r in sounds):
                raise ValueError("A contact occurred without a loaded sound")
            item["实际声音触发"] = dict(Counter(r["event"] for r in sounds))
            item["按动作和素材分计"] = {e:dict(Counter(r["cue"] for r in sounds if r["event"]==e)) for e in sorted({r["event"] for r in sounds})}
            item["地面冲击"] = {n:float(z) for n,z in re.findall(r"GROUND_COUNTER (\w+) vz=([-\d.]+)",log)}
        if name == PRO:
            item["空中冲击"] = {n:[float(h),float(v)] for n,h,v in re.findall(r"IMPULSE (\w+) horizontal=([\d.]+) vertical=([\d.]+)",log)}
            item["第一次贴右壁"] = next({k:float(r[k]) for k in ("x_cm","y_cm","z_cm")}
                for r in data if r["event"]=="WallRun" and r["target"]=="EastEaves")
        if name == SAFE:
            item["1200起速制动"] = {action:{"停时_s":float(t),"距离_cm":float(d),"余速_cm_s":float(v)}
                for action,t,d,v in re.findall(r"BRAKE (\w+) from=1200 seconds=([\d.]+) cm=([\d.]+) final=([\d.]+)",log)}
            item["双界地面探点数"] = len(re.findall(r"^deckprobe ",log,re.M))
        stats = re.search(r"FRAMES \w+ (\d+x\d+) quality (\d+) count (\d+) avg ([\d.]+) ms p95 ([\d.]+) ms max ([\d.]+)",log)
        if stats:
            res,quality,count,avg,p95,maximum = stats.groups()
            item["渲染采样"] = {"分辨率":res,"画质":int(quality),"帧数":int(count),"均值_ms":float(avg),"P95_ms":float(p95),"最慢_ms":float(maximum)}
        summary[name] = item
    return summary


def audio_metrics():
    assets = OUT / "音效"
    names = json.loads((assets/"ContactClips.json").read_text(encoding="utf-8"))
    imported = (LOGS/"SoundImport.log").read_text(encoding="utf-8-sig")
    result = {}
    for name in names:
        if not re.search(r"CONTACT_WAVE "+name+r" [\d.]+ PCM inline",imported):
            raise ValueError("Missing imported PCM " + name)
        with wave.open(str(assets/(name+".wav"))) as w:
            samples = np.frombuffer(w.readframes(w.getnframes()),"<i2").astype(float) / 32768
            peak = np.max(abs(samples))
            time = np.argmax(abs(samples))*1000/w.getframerate()
            if peak == 0 or time > 5 or peak >= 1:
                raise ValueError(f"{name} peak at {time} ms")
            result[name] = {"起音到全片绝对峰值_ms":round(float(time),3),"长度_ms":round(w.getnframes()*1000/w.getframerate()),
                            "峰值_dBFS":round(20*math.log10(peak),2)}
    with wave.open(str(OUT/"实机混音.wav")) as w:
        a = np.frombuffer(w.readframes(w.getnframes()),"<i2").astype(float).reshape(-1,w.getnchannels())/32768
        if np.max(abs(a))<.01:
            raise ValueError("The in-game master recording is silent")
        mix = {"声道":w.getnchannels(),"采样率_Hz":w.getframerate(),"时长_s":round(w.getnframes()/w.getframerate(),3),
               "峰值_dBFS":round(20*math.log10(np.max(abs(a))),2),"到达PCM满刻度的样本数":int(np.sum((a<=-1)|(a>=32767/32768)))}
    # Match the transients at their in-game pitches against the independently recorded master bus.
    mono=a.mean(axis=1)
    length=3400
    fft_size=1 << (len(mono)+length-2).bit_length()
    master_fft=np.fft.rfft(mono,fft_size)
    energy=np.r_[0.,np.cumsum(mono**2)]
    window_energy=energy[length:]-energy[:-length]
    matches={}
    for name,pitch in (("StepIron1",1.035),("StepStone1",1.035),("StepWood1",1.035),("Hook",1.),("Silk",1.),("LandStone",.92)):
        with wave.open(str(assets/(name+".wav"))) as w:
            dry=np.frombuffer(w.readframes(w.getnframes()),"<i2").astype(float)/32768
        template=np.interp(np.arange(length)*pitch,np.arange(len(dry)),dry)
        dot=np.fft.irfft(master_fft*np.fft.rfft(template[::-1],fft_size),fft_size)[length-1:len(mono)]
        correlation=dot/np.maximum(np.sqrt(window_energy*np.sum(template**2)),1e-10)
        best=int(np.argmax(correlation))
        matches[name]={"归一化互相关":round(float(correlation[best]),3),"总线时刻_s":round(best/mix["采样率_Hz"],3)}
    mix["源音前71毫秒在总线录音中的匹配"]=matches
    return result,mix


def swing_windows():
    folder = LOGS/"SwingWindows"
    result = {}
    for name in ("P1SEarlySwing","P1SLateSwing","P1SLateArrest"):
        log = passed(folder,name)
        data = rows(folder,name)
        start = next(i for i,r in enumerate(data) if r["event"]=="PullStart")
        presses = [round(float(r["pull_fraction"])*100,3) for i,r in enumerate(data)
                   if i>start and r["input"]=="key" and data[i-1]["input"]!="key" and r["custom"]=="1"]
        releases = [r for r in data[start:] if r["event"]=="MagneticRelease"]
        if name=="P1SEarlySwing":
            assert len(presses)==2 and presses[0]<15<=presses[1]<18 and len(releases)==1
        elif name=="P1SLateSwing":
            assert len(presses)==1 and 82<presses[0]<=88 and len(releases)==1
        else:
            assert len(presses)==1 and presses[0]>88 and not releases and landing_errors(log)[0]["水平偏差_cm"]==0
        result[name]={"按下空格前实测行程_pct":presses,"主动脱手次数":len(releases),
                      "主动脱手水平与垂直_cm_s":[[float(r["event_horizontal_cm_s"]),float(r["event_vertical_cm_s"])] for r in releases]}
    return result


def pose_samples():
    data=rows(LIVE,MAIN)
    result={"地面出掌":[]}
    for i,r in enumerate(data):
        if r["event"] not in ("GroundCounter","LandHeavy"):
            continue
        t=float(r["seconds"])
        window=list(itertools.takewhile(lambda p:float(p["seconds"])-t<.2,data[i:]))
        if r["event"]=="GroundCounter":
            peak=max(window,key=lambda p:float(p["hand_x_cm"]))
            result["地面出掌"].append({"界":r["realm"],"近身手根X峰值_cm":float(peak["hand_x_cm"]),
                 "距命中事件_s":round(float(peak["seconds"])-t,4)})
        else:
            peak=max(window,key=lambda p:float(p["land_compression"]))
            result["望楼着地"]={"入射竖直速度_cm_s":float(r["event_vertical_cm_s"]),
                "采样最大镜头下沉_cm":round(float(peak["land_depth_cm"])*float(peak["land_compression"]),3),
                "距接触事件_s":round(float(peak["seconds"])-t,4),"末采样回弹剩余比例":float(window[-1]["land_compression"])}
    return result


def contact_sheet():
    pairs = [
        (("004-HeldJump","004  ·  起跳"),("005-HeldJump","005  ·  起跳提臂")),
        (("004-Land","004  ·  触地"),("005-Land","005  ·  屈膝着地")),
        (("005-Run","钢桥起步  ·  摆臂"),("005-Twist","越过封锁墙  ·  换界旋腕")),
        (("005-IronWall","覆铁城  ·  左壁着手"),("005-WoodWall","栖云城  ·  飞檐踏墙")),
        (("005-Hook","覆铁城  ·  棘爪绷绳"),("005-Palm","覆铁城  ·  地面破防")),
        (("005-Slide","防洪闸  ·  滑铲收腕"),("005-HeavyLand","望楼  ·  风柱重落")),
    ]
    margin, gutter, width, height = 40, 20, 960, 540
    top, row_pitch = 112, 607
    sheet = Image.new("RGB",(2*margin+2*width+gutter,top+row_pitch*len(pairs)+10),(20,24,29))
    draw = ImageDraw.Draw(sheet)
    regular = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc",25)
    title = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc",44)
    draw.text((margin,24),"老北桥  ·  发力与落地",font=title,fill=(243,245,246))
    draw.text((sheet.width-margin,56),"Win64 Shipping   /   1920 × 1080",font=regular,fill=(164,180,190),anchor="rm")
    for row,pair in enumerate(pairs):
        for col,(name,caption) in enumerate(pair):
            x,y = margin+col*(width+gutter),top+row*row_pitch
            with Image.open(OUT/"实机原图"/(name+".png")) as shot:
                if shot.size != (1920,1080):
                    raise ValueError(f"{name} resolution {shot.size}")
                sheet.paste(shot.convert("RGB").resize((width,height),Image.Resampling.LANCZOS),(x,y))
            draw.text((x+2,y+height+8),caption,font=regular,fill=(227,233,235))
    sheet.save(OUT/"P1S_发力与落地瞬间对比.jpg",quality=93,subsampling=0)


def main():
    previous,current = jumps(OLD),jumps(LIVE)
    held,old_held = current["原地长按"],previous["原地长按"]
    if not (held["下落_s"]<held["上升_s"] and held["跳高_cm"]>=102 and current["原地短按"]["跳高_cm"]<held["跳高_cm"]):
        raise ValueError("Held and released jumps did not separate")
    layout = {}
    for row in json.loads((LOGS/"Turn004-baseline.json").read_text(encoding="utf-8-sig")):
        path = PROJECT / row["file"]
        if path.suffix==".exe":
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest().upper()
        if digest!=row["Hash"]:
            raise ValueError(f"Layout changed: {path}")
        layout[path.name]=digest
    clips,mix = audio_metrics()
    campaign = {name:passed(LOGS/"Campaign",name).splitlines()[-1]
                for name in ("FoundryStreet","FoundryClimb","FoundryCall","FoundryEndingSave")}
    report = {"测试环境":"Windows x64 Shipping，1920×1080，D3D12，独立测试存档。004 与 005 使用相同跳跃输入。",
        "测量口径":"实时轨迹取离地前最后一帧、胶囊最高帧和首个着地帧。抓索速度按实际三维点列弧长与时间计算，86% 处分帧插值。游戏声音计数在动作发声时记录已载入的 SoundWave。轻重落点以接触物理步的竖向速度区分。",
        "普通跳":{"004":previous,"005":current,"原地长按滞空缩短_pct":round(100*(1-held["滞空_s"]/old_held["滞空_s"]),2)},
        "抓索":{"004":rope_curves(OLD),"005":rope_curves(LIVE)},
        "实时路线":runs(LIVE),"固定步长路线":runs(FIXED),"抓索窗口按键实测":swing_windows(),"手部与镜头采样":pose_samples(),
        "实机总线混音":mix,"48kHz动作音效":clips,"关卡与生成脚本SHA256":layout,"同档连续通关和重启":campaign}
    (OUT/"P1S_干脆体感实测对比.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    contact_sheet()


if __name__=="__main__":
    main()
