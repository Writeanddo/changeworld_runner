"""Run a Shipping frame-time route in a native window on a private Windows desktop."""
from pathlib import Path
import argparse
import subprocess
import time
import uuid
import win32api
import win32con
import win32event
import win32gui
import win32process
import win32service
from WindowMenu import find_game_window

def run(exe, route, profile, drive=None, captures=False):
    name = "RealmFrames"+uuid.uuid4().hex[:12]
    desktop = win32service.CreateDesktop(name,0,win32con.GENERIC_ALL,None)
    startup = win32process.STARTUPINFO()
    startup.lpDesktop = "winsta0\\"+name
    args=[str(exe),"-windowed","-ResX=1920","-ResY=1080","-ForceRes","-NoVSync","-AudioMixerRenderToNull","-NoSplash",f"-UserDir={profile}",f"-RealmAcceptance={route}"]
    if captures: args.append("-RealmFlowCaptures")
    proc=None
    try:
        started_ns=time.time_ns()
        proc,thread,_,_=win32process.CreateProcess(str(exe),subprocess.list2cmdline(args),None,None,False,0,None,str(exe.parent),startup)
        thread.Close()
        end=time.monotonic()+200
        dims=None
        while win32event.WaitForSingleObject(proc,150)==win32con.WAIT_TIMEOUT:
            if not dims:
                window=find_game_window(desktop)
                if window:
                    dims=win32gui.GetClientRect(window)
                    if drive:drive(window, profile, route)
            if time.monotonic()>end:
                win32api.TerminateProcess(proc,2)
                raise TimeoutError(route.stem)
        result=profile/"Saved"/"Playtest"/(route.stem+"-result.txt")
        if result.stat().st_mtime_ns<started_ns:
            raise RuntimeError("Missing a fresh result for "+route.stem)
        lines=result.read_text(encoding="utf-8-sig").splitlines()
        if dims!=(0,0,1920,1080) or win32process.GetExitCodeProcess(proc)!=0 or lines[-1]!="PASS":
            raise RuntimeError(str(dims)+" "+str(lines[-4:]))
        print("Native window",dims,"/ private Windows desktop / D3D presentation enabled")
        for line in lines:
            if line.startswith(("FRAMES","RENDERER")):print(line)
        print("PASS")
    finally:
        if proc:
            if win32event.WaitForSingleObject(proc,0)==win32con.WAIT_TIMEOUT:
                win32api.TerminateProcess(proc,2)
            proc.Close()
        desktop.CloseDesktop()

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for which in ("exe","route","profile"):p.add_argument(which,type=Path)
    p.add_argument("--captures", action="store_true")
    args=p.parse_args()
    run(args.exe.resolve(),args.route.resolve(),args.profile.resolve(), captures=args.captures)

