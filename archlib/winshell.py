"""ARCH · windows shell helpers (ctypes, no extra packages)."""

# ── Windows shell helpers (ctypes, no extra packages) ─────────────────────────

VK_MEDIA = {"playpause": 0xB3, "next": 0xB0, "prev": 0xB1, "stop": 0xB2}
VK_VOL_UP, VK_VOL_DOWN, VK_MUTE = 0xAF, 0xAE, 0xAD


def monitor_rect(hwnd):
    """Windows: (x, y, w, h) of the monitor a window is on (falls back to the primary screen)."""
    import ctypes
    from ctypes import wintypes

    class MONITORINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                    ("dwFlags", wintypes.DWORD)]
    user32 = ctypes.WinDLL("user32")
    user32.MonitorFromWindow.argtypes, user32.MonitorFromWindow.restype = [wintypes.HWND, wintypes.DWORD], wintypes.HMONITOR
    user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(MONITORINFO)]
    mon = user32.MonitorFromWindow(hwnd, 2)                       # MONITOR_DEFAULTTONEAREST
    mi = MONITORINFO()
    mi.cbSize = ctypes.sizeof(MONITORINFO)
    if not mon or not user32.GetMonitorInfoW(mon, ctypes.byref(mi)):
        return None
    r = mi.rcMonitor
    return r.left, r.top, r.right - r.left, r.bottom - r.top


def set_window_frame(hwnd, framed):
    """Windows: turn a borderless window into a normal one (title bar, resizable edges, max button) or back."""
    import ctypes
    from ctypes import wintypes
    u = ctypes.WinDLL("user32")
    get = getattr(u, "GetWindowLongPtrW", None) or u.GetWindowLongW
    put = getattr(u, "SetWindowLongPtrW", None) or u.SetWindowLongW
    get.argtypes, get.restype = [wintypes.HWND, ctypes.c_int], ctypes.c_ssize_t
    put.argtypes, put.restype = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t], ctypes.c_ssize_t
    FRAME = 0x00C00000 | 0x00040000 | 0x00080000 | 0x00020000 | 0x00010000   # caption, thick frame, sysmenu, min, max
    POPUP = 0x80000000
    style = get(hwnd, -16) & 0xFFFFFFFF
    style = ((style | FRAME) & ~POPUP) if framed else ((style & ~FRAME) | POPUP)
    if style >= 0x80000000:
        style -= 0x100000000                                                      # back to a signed LONG_PTR
    put(hwnd, -16, style)
    u.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT]
    u.SetWindowPos(hwnd, None, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0004 | 0x0020)   # nomove, nosize, nozorder, framechanged


def get_window_rect(hwnd):
    import ctypes
    from ctypes import wintypes
    r = wintypes.RECT()
    if not ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(r)):
        return None
    return r.left, r.top, r.right - r.left, r.bottom - r.top


def press_key(vk, times=1):
    import ctypes
    u = ctypes.windll.user32
    for _ in range(times):
        u.keybd_event(vk, 0, 0, 0)
        u.keybd_event(vk, 0, 2, 0)            # KEYEVENTF_KEYUP


def list_windows(exclude_pid=None):
    """Visible, titled, top-level app windows (what a taskbar would show), most recently used first."""
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    dwm = getattr(ctypes.windll, "dwmapi", None)
    out = []

    def cb(h, _):
        if not u.IsWindowVisible(h) or u.GetWindow(h, 4):            # GW_OWNER: skip dialogs/owned windows
            return True
        if u.GetWindowLongW(h, -20) & 0x80:                           # WS_EX_TOOLWINDOW
            return True
        n = u.GetWindowTextLengthW(h)
        if not n:
            return True
        if dwm:
            cloaked = wintypes.DWORD(0)
            try:
                dwm.DwmGetWindowAttribute(h, 14, ctypes.byref(cloaked), 4)   # DWMWA_CLOAKED (hidden UWP)
            except Exception:
                pass
            if cloaked.value:
                return True
        buf = ctypes.create_unicode_buffer(n + 1)
        u.GetWindowTextW(h, buf, n + 1)
        pid = wintypes.DWORD()
        u.GetWindowThreadProcessId(h, ctypes.byref(pid))
        title = buf.value
        if pid.value == exclude_pid or title in ("Program Manager",) or title.startswith("ARCH player"):
            return True
        out.append({"hwnd": h, "title": title, "pid": pid.value, "min": bool(u.IsIconic(h))})
        return True
    proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(cb)
    u.EnumWindows(proc, 0)
    names = {}
    for w in out:
        if w["pid"] not in names:
            try:
                names[w["pid"]] = re.sub(r"\.exe$", "", psutil.Process(w["pid"]).name(), flags=re.I) if psutil else "?"
            except Exception:
                names[w["pid"]] = "?"
        w["app"] = names[w["pid"]]
    return out


def foreground_window():
    import ctypes
    return ctypes.windll.user32.GetForegroundWindow()


def focus_window(hwnd):
    import ctypes
    u = ctypes.windll.user32
    if u.IsIconic(hwnd):
        u.ShowWindow(hwnd, 9)                                          # SW_RESTORE
    u.keybd_event(0x12, 0, 0, 0)                                       # a tap of Alt lets us take the foreground
    u.SetForegroundWindow(hwnd)
    u.keybd_event(0x12, 0, 2, 0)


def window_action(hwnd, action):
    import ctypes
    u = ctypes.windll.user32
    if action == "close":
        u.PostMessageW(hwnd, 0x0010, 0, 0)                             # WM_CLOSE (apps may ask to save)
    elif action == "min":
        u.ShowWindow(hwnd, 6)
    elif action == "max":
        u.ShowWindow(hwnd, 3)
        focus_window(hwnd)


def taskbar_autohide(enable=None):
    """Reads (enable=None) or sets the Windows taskbar's auto-hide. Returns the state before the call."""
    import ctypes
    from ctypes import wintypes

    class APPBARDATA(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("hWnd", wintypes.HWND), ("uCallbackMessage", wintypes.UINT),
                    ("uEdge", wintypes.UINT), ("rc", wintypes.RECT), ("lParam", wintypes.LPARAM)]
    shell32 = ctypes.windll.shell32
    abd = APPBARDATA()
    abd.cbSize = ctypes.sizeof(APPBARDATA)
    abd.hWnd = ctypes.windll.user32.FindWindowW("Shell_TrayWnd", None)
    before = bool(shell32.SHAppBarMessage(0x4, ctypes.byref(abd)) & 0x1)       # ABM_GETSTATE & ABS_AUTOHIDE
    if enable is not None:
        abd.lParam = 0x1 if enable else 0x2                                     # ABS_AUTOHIDE / ABS_ALWAYSONTOP
        shell32.SHAppBarMessage(0xA, ctypes.byref(abd))                         # ABM_SETSTATE
    return before


def send_to_bottom(hwnd):
    import ctypes
    ctypes.windll.user32.SetWindowPos(hwnd, 1, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)   # HWND_BOTTOM, no move/size/activate


def parse_wifi_networks(text):
    """netsh wlan show networks mode=bssid -> [{ssid, auth, signal}] strongest first."""
    nets, cur = [], None
    for line in text.splitlines():
        m = re.match(r"^SSID \d+\s*:\s*(.*)$", line.strip())
        if m:
            cur = {"ssid": m.group(1).strip(), "auth": "", "signal": 0}
            nets.append(cur)
            continue
        if cur is None:
            continue
        m = re.match(r"^\s*Authentication\s*:\s*(.+)$", line)
        if m and not cur["auth"]:
            cur["auth"] = m.group(1).strip()
        m = re.match(r"^\s*Signal\s*:\s*(\d+)%", line)
        if m:
            cur["signal"] = max(cur["signal"], int(m.group(1)))
    best = {}
    for n in nets:
        if n["ssid"] and (n["ssid"] not in best or n["signal"] > best[n["ssid"]]["signal"]):
            best[n["ssid"]] = n
    return sorted(best.values(), key=lambda n: -n["signal"])


def wifi_profile_xml(ssid, password):
    from xml.sax.saxutils import escape
    return f"""<?xml version="1.0"?>
<WLANProfile xmlns="http://www.microsoft.com/networking/WLAN/profile/v1">
  <name>{escape(ssid)}</name>
  <SSIDConfig><SSID><name>{escape(ssid)}</name></SSID></SSIDConfig>
  <connectionType>ESS</connectionType>
  <connectionMode>auto</connectionMode>
  <MSM><security>
    <authEncryption><authentication>WPA2PSK</authentication><encryption>AES</encryption><useOneX>false</useOneX></authEncryption>
    <sharedKey><keyType>passPhrase</keyType><protected>false</protected><keyMaterial>{escape(password)}</keyMaterial></sharedKey>
  </security></MSM>
</WLANProfile>"""


def now_playing():
    """Title/artist of whatever Windows says is playing (YouTube in a browser, Spotify, ...). Needs the
    optional winrt packages; returns None when they aren't installed."""
    try:
        import asyncio
        try:
            from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as M
        except ImportError:
            from winsdk.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as M
    except Exception:
        return None

    async def get():
        mgr = await M.request_async()
        s = mgr.get_current_session()
        if not s:
            return {}
        props = await s.try_get_media_properties_async()
        info = s.get_playback_info()
        out = {"title": props.title or "", "artist": props.artist or "", "app": s.source_app_user_model_id or "",
               "playing": int(info.playback_status) == 4}
        try:
            tl = s.get_timeline_properties()
            out["pos"], out["end"] = tl.position.total_seconds(), tl.end_time.total_seconds()
        except Exception:
            pass
        return out
    try:
        return asyncio.run(get())
    except Exception:
        return None


def make_shortcut(lnk, target, args, workdir, icon, description="ARCH"):
    """Creates or overwrites a Windows .lnk via PowerShell, passing every value through environment
    variables so paths with spaces, quotes or odd characters can't break the command."""
    env = dict(os.environ, ARCH_T=target, ARCH_A=args, ARCH_W=workdir, ARCH_I=icon, ARCH_L=lnk, ARCH_D=description)
    ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:ARCH_L);$s.TargetPath=$env:ARCH_T;"
          "$s.Arguments=$env:ARCH_A;$s.WorkingDirectory=$env:ARCH_W;$s.IconLocation=$env:ARCH_I;"
          "$s.Description=$env:ARCH_D;$s.Save()")
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps], env=env,
                       creationflags=NO_WINDOW, timeout=30, capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(lnk):
        raise RuntimeError((r.stderr or r.stdout or "PowerShell couldn't create the shortcut").strip().splitlines()[0])
    return lnk


def shell_startup_shortcut(enable, target, args, workdir, icon):
    """Adds or removes an 'ARCH' shortcut in the user's Startup folder."""
    folder = os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup")
    lnk = os.path.join(folder, "ARCH.lnk")
    if not enable:
        if os.path.exists(lnk):
            os.remove(lnk)
        return lnk
    os.makedirs(folder, exist_ok=True)
    return make_shortcut(lnk, target, args, workdir, icon)


def find_desktop_folder():
    """The user's real Desktop, even when OneDrive or a folder move has redirected it."""
    cands = []
    if IS_WIN:
        try:
            import winreg
            for key in (r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders",
                        r"Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders"):
                try:
                    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
                        cands.append(os.path.expandvars(winreg.QueryValueEx(k, "Desktop")[0]))
                except OSError:
                    pass
        except ImportError:
            pass
    home = os.environ.get("USERPROFILE") or os.path.expanduser("~")
    for od in [os.environ.get("OneDrive"), os.environ.get("OneDriveConsumer"), os.environ.get("OneDriveCommercial")]:
        if od:
            cands.append(os.path.join(od, "Desktop"))
    cands.append(os.path.join(home, "Desktop"))
    cands += glob.glob(os.path.join(home, "OneDrive*", "Desktop"))
    for c in cands:
        if c and os.path.isdir(c):
            return c
    return None


def install_shortcuts():
    """`python arch.py --install-shortcuts`: Desktop and Start Menu shortcuts that run ARCH through pythonw."""
    here = os.path.dirname(os.path.abspath(__file__))
    pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    if not os.path.exists(pyw):
        pyw = sys.executable
        print("  note: pythonw.exe not found, the shortcut will use python.exe (a console window will show)")
    target, args = pyw, f'"{os.path.join(here, "arch.py")}"'
    icon = os.path.join(here, "arch.ico")
    places = []
    desk = find_desktop_folder()
    if desk:
        places.append(("Desktop", desk))
    else:
        print("  skipped the Desktop shortcut: Windows doesn't know where your Desktop folder is")
    appdata = os.environ.get("APPDATA")
    if appdata:
        places.append(("Start Menu", os.path.join(appdata, "Microsoft", "Windows", "Start Menu", "Programs")))
    else:
        print("  skipped the Start Menu shortcut: %APPDATA% isn't set")
    made = 0
    for label, folder in places:
        try:
            os.makedirs(folder, exist_ok=True)
            make_shortcut(os.path.join(folder, "ARCH.lnk"), target, args, here, icon, "ARCH launcher")
            print(f"  {label} shortcut: {os.path.join(folder, 'ARCH.lnk')}")
            made += 1
        except Exception as e:
            print(f"  couldn't make the {label} shortcut: {e}")
    return 0 if made else 1
