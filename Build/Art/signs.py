from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import numpy as np
root=Path(__file__).resolve().parents[2]/"Saved"/"SourceArt"
font_path=r"D:\UnrealEngine\UE_5.8\Engine\Content\Slate\Fonts\DroidSansFallback.ttf"
def sign(name,top,title,body,warm=False):
    bg=(65,48,32) if warm else (18,36,44);fg=(244,226,180) if warm else (203,233,229);accent=(237,181,86) if warm else (79,217,214)
    im=Image.new("RGB",(1024,512),bg);d=ImageDraw.Draw(im)
    f=lambda s:ImageFont.truetype(font_path,s)
    d.rectangle((14,14,1009,497),outline=accent,width=3);d.rectangle((48,52,60,95),fill=accent)
    d.text((80,44),top,font=f(42),fill=accent);d.line((52,121,970,121),fill=accent,width=2)
    d.text((45,150),title,font=f(min(105,875//max(1,len(title)))),fill=fg)
    for i,line in enumerate(body.split("|")):d.text((53,310+i*64),line,font=f(39),fill=fg)
    rng=np.random.default_rng(len(name));a=np.asarray(im).astype(float);a+=rng.normal(0,2.5,a.shape[:2])[:,:,None]
    Image.fromarray(np.uint8(a.clip(0,255))).save(root/(name+".png"))
sign("Sealed","覆铁城  /  北桥分站","永久封死令","北桥下层 B-07  已塌毁|检修廊即日起禁止通行")
sign("Lookout","下城区检修线   B-07","北桥望楼   →","热风口   ·   对岸观察台")
sign("HeatLog","巡检台   /   当班抄表","北桥下层  B-07","取热中   186°C     回路在线|下一巡检点   沉陷旧街")
sign("Spring","栖云城   /   北桥望楼","桥下热渠","暖风自北井上行，闻钟可辨水向。",True)
sign("OldTown","管网检修   /   旧市政回廊","泄压总阀","带电锁闩接入护手脉冲|开锁后向下拉闸")
sign("CivicIronSign","地涌元年   /   镇压总工程","合上地脉总闸","百年取热，锚桩不得停泵。")
sign("CivicCloudSign","地涌元年   /   引脉石记","鸣钟疏散，开渠引脉","拆封堵之石，沿地隙修渠。",True)
sign("RailSign","货运磁轨  /  上行","断轨检修","右键挂轨   ·   缺口借风|对面轨段亮起时切回")
sign("CanalIronSign","山门水准标   /   沉降观测","旧街累计下沉  19 m","为维持全城供热，泵组照常运行。")
sign("CanalCloudSign","山门石坛   /   迁居名录","东街半数归林","营屋迁入树冠，栈道再升一层。",True)
sign("CoreIronSign","地涌原点  /  百年前","封死地脉","总闸到底。第一台地热泵启动。")
sign("CoreCloudSign","镇脉青铜钟  /  百年前","放开地脉","先鸣钟，再拆闸。城中人循声上山。",True)
