"""Exercise the gameplay HWND on a private desktop with Chinese input and a saved BridgeHead."""
import csv
import ctypes
from ctypes import wintypes
from functools import partial
from pathlib import Path
import sys
import time
import win32api
import win32con as win
import win32gui
import re
from NativeFrameProbe import run

WM_XBUTTONDOWN, WM_XBUTTONUP = 0x020B, 0x020C


def drive(window, profile, route, started_ns):
    report = profile / "Saved" / "Playtest" / (route.stem + "-result.txt")

    def wait_for(marker):
        deadline = time.monotonic() + 18
        while time.monotonic() < deadline:
            try:
                if report.stat().st_mtime_ns >= started_ns and marker in report.read_text(encoding="utf-8-sig"):
                    return
            except (FileNotFoundError, PermissionError):
                pass  # The game holds this private log exclusively while appending a line.
            time.sleep(.012)
        raise RuntimeError("Game did not reach " + marker)

    def key(vk, down, left_scan=None):
        scan = win32api.MapVirtualKey(left_scan or vk, 0)
        flags = 1 | (scan << 16) | (0 if down else 0xc0000000)
        win32gui.PostMessage(window, win.WM_KEYDOWN if down else win.WM_KEYUP, vk, flags)

    wait_for("untilmode 5")
    user = ctypes.windll.user32
    count = user.GetKeyboardLayoutList(0, None)
    layouts = (wintypes.HANDLE * count)()
    user.GetKeyboardLayoutList(count, layouts)
    chinese = next((layout for layout in layouts if (layout & 0xffff) == 0x0804), None)
    if not chinese:
        raise RuntimeError("No Simplified Chinese keyboard layout in this Windows session")
    # The application records the actual HKL from inside its own desktop.
    win32gui.PostMessage(window, win.WM_INPUTLANGCHANGEREQUEST, 0, chinese)
    time.sleep(.12)
    print(f"Gameplay HWND {int(window):#x}, Chinese input HKL {chinese:#x}", flush=True)
    key(win.VK_SHIFT, True, win.VK_LSHIFT)
    time.sleep(.060)
    key(win.VK_SHIFT, False, win.VK_LSHIFT)
    key(ord("C"), True)
    time.sleep(.060)
    key(ord("W"), True)
    wait_for("untilmode 0")
    key(ord("W"), False)
    key(ord("C"), False)
    wait_for("stamp NativeCtrl")
    key(win.VK_CONTROL, True, win.VK_LCONTROL)
    wait_for("stamp ReleaseCtrl")
    key(win.VK_CONTROL, False, win.VK_LCONTROL)
    wait_for("stamp NativeThumb")
    pos = win32api.MAKELONG(960, 540)
    win32gui.PostMessage(window, WM_XBUTTONDOWN, win32api.MAKELONG(0x20, 1), pos)
    wait_for("stamp ReleaseThumb")
    win32gui.PostMessage(window, WM_XBUTTONUP, win32api.MAKELONG(0, 1), pos)


if __name__ == "__main__":
    executable, profile = (Path(arg).resolve() for arg in sys.argv[1:3])
    route = Path(__file__).with_suffix(".route").resolve()
    run(executable, route, profile, partial(drive, started_ns=time.time_ns()))
    data = profile / "Saved" / "Playtest"
    with (data / "P1W2NativeIme.csv").open(encoding="utf-8-sig") as file:
        rows = list(csv.DictReader(file))
    report = (data / "P1W2NativeIme-result.txt").read_text(encoding="utf-8-sig")
    layouts = re.findall(r"ImmGetContext=NULL HKL=0x([0-9A-F]+)", report)
    assert len(layouts) == 2 and int(layouts[-1], 16) & 0xffff == 0x0804, layouts
    print("Window-thread HKL before/after real input", layouts)
    actions = [r["event"] for r in rows]
    assert actions.count("Shift") == 1 and actions.count("Slide") == 3, actions
    assert any(r["w_down"] == "1" and r["custom"] == "5" and float(r["horizontal_cm_s"]) >= 539 for r in rows)
    print("WM_KEYDOWN/UP LeftShift, C, W, LeftCtrl and WM_XBUTTON1 traversed the gameplay window; three Slide events.")
