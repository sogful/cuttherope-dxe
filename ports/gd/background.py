import ctypes
import json
import os
from ctypes import wintypes

import win32api
import win32con
import win32event
import win32gui
import win32job
import win32process

from runtime import cache, executable, game, offline, offlinehash, verify

#//////////////////////////////////////////////////////////////////////#


def displays():
    result = []
    for index in range(32):
        try:
            device = win32api.EnumDisplayDevices(None, index)
        except win32api.error:
            break
        if device.StateFlags & 1:
            mode = win32api.EnumDisplaySettings(device.DeviceName, -1)
            result.append((device.DeviceName, mode.PelsWidth, mode.PelsHeight, mode.DisplayFrequency))
    return result


def run(interactive=False, audio=False):
    from gameprofile import prepare
    from pycaw.pycaw import AudioUtilities

    mutex = win32event.CreateMutex(None, False, "Local\\ctrgeometrydash-launcher")
    if win32api.GetLastError() == 183:
        raise RuntimeError("The isolated game launcher is already running")
    verify(offline, offlinehash)
    if audio:
        prepare(audio=True)
    else:
        prepare()
    before = displays()
    user = ctypes.WinDLL("user32", use_last_error=True)
    user.CreateDesktopW.restype = ctypes.c_void_p
    name = "default" if interactive else "ctrgeometrydash"
    if interactive:
        user.OpenDesktopW.restype = ctypes.c_void_p
        desktop = user.OpenDesktopW(name, 0, False, 0x0041)
    else:
        desktop = user.CreateDesktopW(name, None, None, 0, 0x1ff, None)
    if not desktop:
        raise ctypes.WinError(ctypes.get_last_error())
    job = win32job.CreateJobObject(None, f"ctrgeometrydash-{os.getpid()}")
    limits = win32job.QueryInformationJobObject(job, win32job.JobObjectExtendedLimitInformation)
    limits["BasicLimitInformation"]["LimitFlags"] |= win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    win32job.SetInformationJobObject(job, win32job.JobObjectExtendedLimitInformation, limits)
    startup = win32process.STARTUPINFO()
    startup.lpDesktop = "winsta0\\" + name
    environment = {**os.environ, "CTR_MENU_PLAYTEST": "1"} if interactive else None
    process, thread, pid, _ = win32process.CreateProcess(
        str(executable), None, None, None, False,
        win32con.CREATE_SUSPENDED | win32process.BELOW_NORMAL_PRIORITY_CLASS, environment, str(game), startup)
    try:
        win32job.AssignProcessToJobObject(job, process)
        win32process.ResumeThread(thread)
        last = None
        sized = set()
        soundready = False
        while win32event.WaitForSingleObject(process, 250) == win32con.WAIT_TIMEOUT:
            if displays() != before:
                raise RuntimeError("Display mode changed during the isolated run")
            def size(hwnd, _):
                if win32process.GetWindowThreadProcessId(hwnd)[1] != pid:
                    return True
                if hwnd in sized or win32gui.GetWindowText(hwnd) != "Geometry Dash":
                    return True
                style = win32gui.GetWindowLong(hwnd, win32con.GWL_STYLE)
                extra = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
                rect = wintypes.RECT(0, 0, 800, 450)
                if not user.AdjustWindowRectEx(ctypes.byref(rect), style, False, extra):
                    return True
                win32gui.SetWindowPos(hwnd, 0, 0, 0, rect.right-rect.left, rect.bottom-rect.top,
                                      win32con.SWP_NOACTIVATE | win32con.SWP_NOZORDER |
                                      (win32con.SWP_NOMOVE if interactive else 0))
                sized.add(hwnd)
                return True
            callback = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_ssize_t)(size)
            user.EnumDesktopWindows(ctypes.c_void_p(desktop), callback, 0)
            muted = False
            for session in AudioUtilities.GetAllSessions():
                if session.ProcessId == pid:
                    volume = session.SimpleAudioVolume
                    if audio and not soundready:
                        volume.SetMute(0, None)
                        soundready = True
                    elif not audio and not volume.GetMute():
                        volume.SetMute(1, None)
                    muted = bool(volume.GetMute())
            status = {"pid": pid, "desktop": name, "muted": muted,
                      "clients": [win32gui.GetClientRect(hwnd)[2:] for hwnd in sized if win32gui.IsWindow(hwnd)]}
            if status != last:
                (cache / "background.json").write_text(json.dumps(status), encoding="ascii")
                last = status
    finally:
        if win32event.WaitForSingleObject(process, 0) == win32con.WAIT_TIMEOUT:
            win32api.TerminateProcess(process, 1)
        job.Close()
        user.CloseDesktop(ctypes.c_void_p(desktop))
        (cache / "background.json").write_text(
            json.dumps({"pid": pid, "running": False}), encoding="ascii")
        mutex.Close()
