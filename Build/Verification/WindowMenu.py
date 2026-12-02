"""Check title input through a native Windows window on a separate, non-interactive desktop."""
import argparse
import ctypes
import subprocess
import tempfile
import time
import uuid
from pathlib import Path

import win32api
import pywintypes
import win32con as win
import win32event
import win32gui
import win32process
import win32service
import winerror
from PIL import Image

def find_game_window(desktop):
    win32api.SetLastError(0)
    try:
        handles=desktop.EnumDesktopWindows()
    except pywintypes.error as error:
        if error.winerror==0:return None
        raise
    for handle in handles:
        try:
            if win32gui.IsWindowVisible(handle) and win32gui.GetClassName(handle)=="UnrealWindow":
                return handle
        except pywintypes.error as error:
            if error.winerror!=winerror.ERROR_INVALID_WINDOW_HANDLE:raise
    return None

def key(window, virtual_key):
    scan=win32api.MapVirtualKey(virtual_key,0)
    win32gui.PostMessage(window,win.WM_KEYDOWN,virtual_key,1|(scan<<16))
    time.sleep(.1)
    win32gui.PostMessage(window,win.WM_KEYUP,virtual_key,0xc0000001|(scan<<16))

def move_pointer(window, x, y):
    _,_,width,height=win32gui.GetClientRect(window)
    scale=min(width/1280,height/720)
    x,y=round(x*scale),round(y*scale)
    position=win32api.MAKELONG(x,y)
    win32gui.PostMessage(window,win.WM_MOUSEMOVE,0,position)
    return position

def click(window, x, y):
    position=move_pointer(window,x,y)
    time.sleep(.15)
    win32gui.PostMessage(window,win.WM_LBUTTONDOWN,win.MK_LBUTTON,position)
    time.sleep(.1)
    win32gui.PostMessage(window,win.WM_LBUTTONUP,0,position)

def await_marker(path, process, timeout=10):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        if path.is_file() and path.stat().st_size>0:return
        if win32event.WaitForSingleObject(process,80)==win.WAIT_OBJECT_0:break
    raise AssertionError(f"Missing {path.name}")

def selected_row(image, expected, other):
    with Image.open(image) as shot:
        scale=min(shot.width/1280,shot.height/720)
        def light(row):
            # The current menu uses a short thin cursor rather than a filled selection row.
            crop=shot.convert("RGB").crop(tuple(round(v*scale) for v in (64,347+49*row,73,352+49*row)))
            return max(sum(rgb) for rgb in crop.getdata())
        if light(expected)-light(other)<50:
            raise AssertionError(f"Row {expected} did not light up in {image.name}")

def settings_roundtrip(window, process, profile, results):
    key(window,win.VK_DOWN)
    key(window,win.VK_DOWN)
    await_marker(results/"Navigated.png",process)
    selected_row(results/"Title.png",0,2)
    selected_row(results/"Navigated.png",2,0)
    key(window,win.VK_UP)
    key(window,win.VK_UP)
    click(window,220,446)
    await_marker(results/"Settings.png",process)
    # The real Slate widget must commit both a click and a captured drag to disk.
    pos=move_pointer(window,338,238)
    win32gui.PostMessage(window,win.WM_LBUTTONDOWN,win.MK_LBUTTON,pos)
    time.sleep(.12)
    for px in (360,388,420,453,478):
        pos=move_pointer(window,px,238);time.sleep(.06)
    win32gui.PostMessage(window,win.WM_LBUTTONUP,0,pos);time.sleep(.22)
    click(window,369,286)
    click(window,487,385)
    click(window,220,335)
    options=profile/"Saved"/"Config"/"Windows"/"GameUserSettings.ini"
    end=time.monotonic()+3
    while time.monotonic()<end:
        if options.is_file() and "subtitles=false" in options.read_text("utf-8-sig",errors="replace").lower():
            break
        time.sleep(.06)
    else:raise AssertionError("Mouse click did not change the subtitles setting")
    from configparser import ConfigParser
    saved=ConfigParser(strict=False);saved.read(options,encoding="utf-8-sig")
    sens=saved.getfloat("RealmShift","Sensitivity");vol=saved.getfloat("RealmShift","Volume")
    if not (1.58<sens<1.74 and .20<vol<.30 and saved.getint("RealmShift","Quality")==3):
        raise AssertionError(f"Settings controls wrote unexpected values: {sens}, {vol}")
    print(f"Pointer input: sensitivity {sens:.3f}, volume {vol:.3f}, high quality",flush=True)
    click(window,220,482)
    await_marker(results/"TitleAgain.png",process)
    key(window,win.VK_RETURN)
    await_marker(results/"Street.png",process)
    key(window,win.VK_ESCAPE)
    await_marker(results/"Pause.png",process)
    for button in (win.VK_DOWN,win.VK_DOWN,win.VK_SPACE):key(window,button)
    await_marker(results/"PauseSettings.png",process)
    key(window,win.VK_ESCAPE)
    await_marker(results/"BackToPause.png",process)
    click(window,220,348)
    await_marker(results/"Resumed.png",process)
    scan=win32api.MapVirtualKey(ord("W"),0)
    win32gui.PostMessage(window,win.WM_KEYDOWN,ord("W"),1|(scan<<16))
    try:
        await_marker(results/"InGame.png",process)
    finally:
        if win32gui.IsWindow(window):
            win32gui.PostMessage(window,win.WM_KEYUP,ord("W"),0xc0000001|(scan<<16))

def ordinary_first_click(window, profile):
    saves=profile/"Saved"/"SaveGames"
    if any(saves.glob("*.sav")):raise AssertionError("A fresh profile was expected")
    click(window,220,348)
    deadline=time.monotonic()+8
    while not any(file.stat().st_size for file in saves.glob("*.sav")):
        if time.monotonic()>deadline:return False
        time.sleep(.1)
    time.sleep(.55)
    scan=win32api.MapVirtualKey(ord("W"),0)
    win32gui.PostMessage(window,win.WM_KEYDOWN,ord("W"),1|(scan<<16))
    try:
        deadline=time.monotonic()+6
        while time.monotonic()<deadline:
            if any(b"Awake" in f.read_bytes() for f in saves.glob("*.sav")):return True
            time.sleep(.1)
        return False
    finally:
        win32gui.PostMessage(window,win.WM_KEYUP,ord("W"),0xc0000001|(scan<<16))

def test(executable, method, width, height, artifact_root):
    name="RSMenu"+uuid.uuid4().hex[:12]
    profile=artifact_root/name
    profile.mkdir(parents=True)
    route=profile/"TitleInput.route"
    steps=["screen 0","wait .4","shot Title"]
    if method=="settings":
        steps+=["wait 1.7","shot Navigated","screen 3 10","shot Settings","screen 0 10","shot TitleAgain",
                "ready","shot Street","screen 2 10","shot Pause","screen 3 10","shot PauseSettings",
                "screen 2 10","shot BackToPause","screen 1 10","shot Resumed","untilx 145"]
    elif method=="hover":
        steps+=["wait .85","point 220 446","wait .45","shot Hovered","ready"]
    else:
        steps+=["ready","wait .35"]
    if method!="mouse":route.write_text("\n".join(steps+["shot InGame","waitsave"])+"\n",encoding="utf-8")
    results=profile/"Saved"/"Playtest"
    desktop=win32service.CreateDesktop(name,0,win.GENERIC_ALL,None)
    startup=win32process.STARTUPINFO()
    startup.lpDesktop="winsta0\\"+name
    display=["-windowed",f"-ResX={width}",f"-ResY={height}","-ForceRes"] if width else []
    options=[str(executable),*display,"-AudioMixerRenderToNull",f"-UserDir={profile}"]
    if method!="mouse":options+=["-NoSplash","-NoVSync",f"-RealmAcceptance={route}"]
    process=None
    window=None
    try:
        process,thread,pid,_=win32process.CreateProcess(str(executable),subprocess.list2cmdline(options),
            None,None,False,0,None,str(executable.parent),startup)
        thread.Close()
        started=time.monotonic()
        while time.monotonic()-started<25:
            window=find_game_window(desktop)
            if window and (method=="mouse" or (results/"Title.png").is_file()):break
            if win32event.WaitForSingleObject(process,120)==win.WAIT_OBJECT_0:break
        if not window or (method!="mouse" and not (results/"Title.png").exists()):
            raise RuntimeError("Game did not render its title on the test desktop")
        if method=="mouse":
            time.sleep(2.8)
            passed=ordinary_first_click(window,profile)
            print("PASS" if passed else "FAIL","ordinary launch, first mouse click, walking and awakening",win32gui.GetClientRect(window),flush=True)
            return passed
        time.sleep(.4)
        print("title",method,"size",win32gui.GetClientRect(window),"capture",profile,flush=True)
        if method=="settings":
            settings_roundtrip(window,process,profile,results)
        elif method=="refocus":
            click(window,720,300)
            time.sleep(.2)
            key(window,win.VK_RETURN)
        elif method=="hover":
            await_marker(results/"Hovered.png",process)
            selected_row(results/"Hovered.png",2,0)
            click(window,220,348)
        elif method=="keyboard":
            key(window,win.VK_RETURN)
        else:
            click(window,220,348)
        limit=time.monotonic()+7
        while time.monotonic()<limit:
            report=results/"TitleInput-result.txt"
            if report.exists() and report.read_text("utf-8").strip().endswith("PASS") and (results/"InGame.png").is_file():
                assert list((profile/"Saved"/"SaveGames").glob("*.sav"))
                print("PASS",method,"from native window to playable level and new save",flush=True)
                return True
            if win32event.WaitForSingleObject(process,120)==win.WAIT_OBJECT_0:break
        print("FAIL",method,"title did not enter the game",flush=True)
        return False
    finally:
        if process and not window:
            window=find_game_window(desktop)
        if window and win32gui.IsWindow(window):
            win32gui.PostMessage(window,win.WM_CLOSE,0,0)
        if process:
            if win32event.WaitForSingleObject(process,6500)==win.WAIT_TIMEOUT:win32api.TerminateProcess(process,2)
            process.Close()
        desktop.CloseDesktop()

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe",type=Path)
    parser.add_argument("--method",choices=["keyboard","mouse","refocus","settings","hover","all"],default="all")
    parser.add_argument("--size",nargs=2,type=int,default=[1280,800])
    parser.add_argument("--default-display",action="store_true")
    parser.add_argument("--output",type=Path,default=Path(tempfile.gettempdir())/"RealmShiftMenuChecks")
    args=parser.parse_args()
    ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    methods=["keyboard","mouse","refocus","settings","hover"] if args.method=="all" else [args.method]
    size=[0,0] if args.default_display else args.size
    passed=[test(args.exe.resolve(),m,*size,args.output.resolve()) for m in methods]
    raise SystemExit(0 if all(passed) else 1)
