"""ARCH · desktop shell mode: ARCH replaces Windows Explorer as your desktop (shell on|off), with a safety net."""

# ── How it works ──────────────────────────────────────────────────────────────
# Windows starts whatever the per-user value HKCU\...\Winlogon\Shell names when you sign in (normally
# explorer.exe). `shell on` points it at ARCH, so ARCH is the whole desktop: no taskbar, no Start menu.
# Explorer normally also starts your startup apps, so ARCH does that too in shell mode.
#
# Safety net, so a broken ARCH can never leave you on a black screen:
#   · every shell start counts a "strike"; a clean quit or 60 s of running clears it. Two strikes in a
#     row means ARCH failed to start twice, so the next sign-in turns shell mode off and starts Explorer.
#   · if ARCH crashes while starting in shell mode, it turns shell mode off and starts Explorer at once.
#   · signing in with Ctrl+Alt+Del → Task Manager → Run new task → explorer.exe always works too.

import ntpath

SHELL_MODE = "--shell" in sys.argv                                # turns False when Explorer comes back
WINLOGON_KEY = r"Software\Microsoft\Windows NT\CurrentVersion\Winlogon"
SHELL_STRIKES = os.path.join(DATA_DIR, ".shell_strikes")
SHELL_NOTE = os.path.join(DATA_DIR, "shell_fallback.txt")
SHELL_MAX_STRIKES = 2


def shell_value():
    """The per-user shell Windows starts at sign-in, or None when it's the normal one (Explorer)."""
    if not IS_WIN:
        return None
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, WINLOGON_KEY) as k:
            return winreg.QueryValueEx(k, "Shell")[0] or None
    except OSError:
        return None


def set_shell_value(command):
    """Sets the per-user shell (no admin needed), or removes it with None so Explorer is used again."""
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, WINLOGON_KEY) as k:
        if command:
            winreg.SetValueEx(k, "Shell", 0, winreg.REG_SZ, command)
        else:
            try:
                winreg.DeleteValue(k, "Shell")
            except FileNotFoundError:
                pass


def shell_command_line():
    """How Windows should start ARCH as the shell: the exe, or pythonw with arch.py."""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --shell'
    pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return f'"{pyw if os.path.exists(pyw) else sys.executable}" "{os.path.abspath(__file__)}" --shell'


def is_arch_shell(value):
    return bool(value) and "--shell" in value


def desktop_running():
    """True while Explorer is the desktop: its taskbar exists. (An explorer.exe that only shows a folder doesn't count.)"""
    if not IS_WIN:
        return False
    import ctypes
    return bool(ctypes.windll.user32.FindWindowW("Shell_TrayWnd", None))


def hide_minimized_windows():
    """Explorer tells Windows to hide minimized windows; without it they'd shrink to little title bars on the screen."""
    import ctypes

    class METRICS(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_uint), ("iWidth", ctypes.c_int), ("iHorzGap", ctypes.c_int),
                    ("iVertGap", ctypes.c_int), ("iArrange", ctypes.c_int)]
    m = METRICS(ctypes.sizeof(METRICS))
    spi = ctypes.windll.user32.SystemParametersInfoW
    if spi(0x2B, m.cbSize, ctypes.byref(m), 0):                   # SPI_GETMINIMIZEDMETRICS
        m.iArrange |= 8                                           # ARW_HIDE
        spi(0x2C, m.cbSize, ctypes.byref(m), 0)                   # SPI_SETMINIMIZEDMETRICS


def set_work_area(x, y, w, h):
    """The part of a screen maximized windows may cover. Does nothing when it's already right."""
    import ctypes
    from ctypes import wintypes

    class INFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]
    u = ctypes.WinDLL("user32")
    u.MonitorFromPoint.argtypes, u.MonitorFromPoint.restype = [wintypes.POINT, wintypes.DWORD], wintypes.HMONITOR
    u.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(INFO)]
    i = INFO(ctypes.sizeof(INFO))
    if u.GetMonitorInfoW(u.MonitorFromPoint(wintypes.POINT(x + w // 2, y + h // 2), 2), ctypes.byref(i)):
        r = i.rcWork
        if (r.left, r.top, r.right, r.bottom) == (x, y, x + w, y + h):
            return
    r = wintypes.RECT(x, y, x + w, y + h)
    u.SystemParametersInfoW(0x2F, 0, ctypes.byref(r), 2)          # SPI_SETWORKAREA, and tell the open windows


def activate_store_app(appid):
    """Starts a packaged app by its ID straight through Windows; the usual way goes through Explorer."""
    import ctypes
    from ctypes import wintypes

    class GUID(ctypes.Structure):
        _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]
    ole = ctypes.OleDLL("ole32")                                  # failures raise OSError
    cls, iid, mgr, pid = GUID(), GUID(), ctypes.c_void_p(), wintypes.DWORD()
    ole.CLSIDFromString("{45BA127D-10A8-46EA-8AB7-56EA9078943C}", ctypes.byref(cls))      # ApplicationActivationManager
    ole.CLSIDFromString("{2E941141-7F97-4756-BA1D-9DECDE894A3D}", ctypes.byref(iid))      # IApplicationActivationManager
    started = ctypes.WinDLL("ole32").CoInitializeEx(None, 2) >= 0
    try:
        ole.CoCreateInstance(ctypes.byref(cls), None, 5, ctypes.byref(iid), ctypes.byref(mgr))
        table = ctypes.cast(ctypes.cast(mgr, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
        go = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
                                ctypes.POINTER(wintypes.DWORD))(table[3])
        try:
            go(mgr, appid, None, 0, ctypes.byref(pid))
        finally:
            ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(table[2])(mgr)            # Release
    finally:
        if started:
            ole.CoUninitialize()
    return pid.value


NO_BACKGROUND = {"arch", "python", "pythonw", "explorer", "securityhealthsystray", "taskmgr", "msedgewebview2"}


def command_exe(cmd):
    """The program in a startup command: '"C:\\a b\\x.exe" -silent' -> C:\\a b\\x.exe"""
    m = re.match(r'\s*"([^"]+)"|\s*(.+?\.exe)\b', cmd, re.I)
    return (m.group(1) or m.group(2)) if m else cmd.split(" ")[0]


def background_apps(procs, window_pids, startup, apps):
    """Running apps with no window to click: [(name, what to open to bring them up)].
    procs is [{"pid", "ppid", "name", "exe"}]; startup is startup_items_to_run(); apps is {name: target}."""
    stem = lambda p: _norm_name(re.sub(r"\.exe$", "", ntpath.basename(p or ""), flags=re.I))
    known = {_norm_name(n): (n, t) for n, t in apps.items() if n not in WIN_BUILTINS}
    folders = {}
    for name, cmd, kind in startup:
        exe = cmd if kind == "file" else command_exe(os.path.expandvars(cmd))
        key = _norm_name(name) if kind == "file" else stem(exe)
        known[key] = (name, exe)
        if kind != "file":
            folders[ntpath.dirname(exe).lower()] = key
    by_pid = {p["pid"]: p for p in procs}
    windows = os.environ.get("SystemRoot", r"C:\Windows").lower() + "\\"
    shown = set()
    for pid in window_pids:                                       # a helper's window counts as its parent's (Steam does this)
        p, seen = by_pid.get(pid), set()
        while p and p["pid"] not in seen:
            seen.add(p["pid"])
            shown.add(p["pid"])
            up = by_pid.get(p["ppid"])
            home = ntpath.dirname((up or {}).get("exe") or "").lower()
            exe = (p.get("exe") or "").lower()
            p = up if home and exe.startswith(home + "\\") and "\\steamapps\\" not in exe[len(home):] else None
    out, visible = {}, set()
    for p in procs:
        key = stem(p["name"])
        if key not in known:
            key = folders.get(ntpath.dirname(p.get("exe") or "").lower())
        if not key or key in NO_BACKGROUND or stem(p["name"]) in NO_BACKGROUND:
            continue
        if not p.get("exe") or p["exe"].lower().startswith(windows):      # part of Windows itself, not an app you use
            continue
        if p["pid"] in shown:
            visible.add(key)
        name, target = known[key]
        out[key] = (name, "steam://open/main" if key == "steam" else target)
    return sorted((v for k, v in out.items() if k not in visible), key=lambda v: v[0].lower())


def start_explorer():
    subprocess.Popen(["explorer.exe"], close_fds=True)


def shell_fallback(reason):
    """Gives the desktop back to Explorer: shell mode off, Explorer started, and a note for next time."""
    try:
        set_shell_value(None)
    except OSError:
        pass
    try:
        start_explorer()
    except OSError:
        pass
    try:
        with open(SHELL_NOTE, "w", encoding="utf-8") as f:
            f.write(f"{dt.datetime.now().isoformat(timespec='seconds')} {reason}\n")
    except OSError:
        pass


def _read_strikes():
    try:
        with open(SHELL_STRIKES, encoding="utf-8") as f:
            return int(f.read().strip() or 0)
    except (OSError, ValueError):
        return 0


def _write_strikes(n):
    try:
        if n:
            with open(SHELL_STRIKES, "w", encoding="utf-8") as f:
                f.write(str(n))
        elif os.path.exists(SHELL_STRIKES):
            os.remove(SHELL_STRIKES)
    except OSError:
        pass


def shell_guard():
    """Called first thing when started as the shell. False means: don't start ARCH, Explorer took over."""
    strikes = _read_strikes()
    if strikes >= SHELL_MAX_STRIKES:
        _write_strikes(0)
        shell_fallback(f"ARCH didn't start properly {strikes} times in a row, so shell mode was turned off.")
        return False
    _write_strikes(strikes + 1)
    return True


def windows_startup_items():
    """What Explorer would start at sign-in: [(name, command, scope, enabled, kind)], kind "reg" or "file"."""
    if not IS_WIN:
        return []
    import winreg
    base = r"Software\Microsoft\Windows\CurrentVersion"
    approved = base + r"\Explorer\StartupApproved"
    HKCU, HKLM = winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE

    def enabled(hive, sub, name):
        try:
            with winreg.OpenKey(hive, f"{approved}\\{sub}") as k:
                data = winreg.QueryValueEx(k, name)[0]
                return not (isinstance(data, bytes) and data and data[0] % 2 == 1)
        except OSError:
            return True
    items = []
    for hive, path, scope, sub in ((HKCU, base + r"\Run", "you", "Run"),
                                   (HKLM, base + r"\Run", "all users", "Run"),
                                   (HKLM, r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run", "all users", "Run32")):
        try:
            with winreg.OpenKey(hive, path) as k:
                i = 0
                while True:
                    try:
                        name, cmd, _ = winreg.EnumValue(k, i)
                    except OSError:
                        break
                    items.append((name, str(cmd), scope, enabled(hive, sub, name), "reg"))
                    i += 1
        except OSError:
            pass
    for folder, scope, hive in ((r"%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup", "you", HKCU),
                                (r"%ProgramData%\Microsoft\Windows\Start Menu\Programs\Startup", "all users", HKLM)):
        for f in glob.glob(os.path.join(os.path.expandvars(folder), "*")):
            if f.lower().endswith(".ini"):
                continue
            items.append((os.path.splitext(os.path.basename(f))[0], f, scope,
                          enabled(hive, "StartupFolder", os.path.basename(f)), "file"))
    return items


def startup_items_to_run(items):
    """The enabled ones, minus ARCH itself (it's already running)."""
    out = []
    for name, cmd, scope, on, kind in items:
        if not on:
            continue
        if name.lower() == "arch" or (kind == "file" and os.path.basename(cmd).lower() == "arch.lnk"):
            continue
        out.append((name, cmd, kind))
    return out


def parse_wifi_name(netsh_text):
    """The connected network's name from `netsh wlan show interfaces`, or None."""
    connected = False
    name = None
    for ln in netsh_text.splitlines():
        key, _, val = ln.partition(":")
        key, val = key.strip().lower(), val.strip()
        if key == "state":
            connected = val.lower() == "connected"
        elif key == "ssid" and val:
            name = val
    return name if connected else None


class _DesktopShellMixin:
    # ══════════════════════════════════════════════════════════════════════════
    # Desktop shell mode
    # ══════════════════════════════════════════════════════════════════════════

    @command("shell", "make ARCH your whole desktop instead of Windows Explorer",
             "shell [on | off | startup | bar on|off]", group="System",
             complete=lambda a, h: ["on", "off", "startup", "bar"])
    def c_shell(self, arg):
        if not self._need_windows():
            return
        sub, _, rest = arg.strip().partition(" ")
        if sub == "on":
            return self._shell_on()
        if sub == "off":
            return self._shell_off()
        if sub == "startup":
            items = startup_items_to_run(windows_startup_items())
            if not items:
                self.line("No startup apps to run.", "dim")
                return
            for name, _, _ in items:
                self.w(f"  {name}\n", "info")
            self.line("In shell mode ARCH starts these when you sign in, like Explorer does.", "dim")
            return
        if sub == "bar":
            if rest.strip() in ("on", "off"):
                self.cfg["status_bar"] = rest.strip() == "on"
                self.save()
                self._shell_bar_refresh()
                self.line(f"System info in the top bar {'on' if self.cfg['status_bar'] else 'off'}.", "good")
            else:
                self.kv("bar", "on" if self._shell_bar_wanted() else "off")
            return
        value = shell_value()
        self.kv("shell mode", "on" if is_arch_shell(value) else "off")
        self.kv("right now", "ARCH is the desktop" if SHELL_MODE else "Explorer is the desktop", tag="dim")
        if value and not is_arch_shell(value):
            self.kv("note", f"another shell is set: {value}", tag="err")
        self.line("shell on: ARCH replaces Explorer from your next sign-in · shell off: Explorer comes back", "dim")

    def _shell_on(self):
        if SAFE_MODE:
            self.line("Turn shell mode on outside safe mode.", "err")
            return
        current = shell_value()
        if current and not is_arch_shell(current):
            self.line(f"Another program is already set as your desktop: {current}", "err")
            return

        def go():
            try:
                set_shell_value(shell_command_line())
            except OSError as e:
                self.line(f"Couldn't turn shell mode on: {e}", "err")
                return
            if not is_arch_shell(shell_value()):
                self.line("Windows didn't keep the change. Shell mode is still off.", "err")
                return
            _write_strikes(0)
            self.cfg["shell_mode"] = True
            self.save()
            self.event("shell mode turned on", "info")
            self.line("Shell mode is on. From your next sign-in, ARCH is your desktop.", "good")
            self.line("Getting back: type  shell off,  or press Ctrl+Alt+Del → Task Manager → "
                      "Run new task → explorer.exe", "dim")
        self.w("  Shell mode makes ARCH your whole desktop: no Windows taskbar or Start menu.\n", "info")
        self.w("  ARCH starts your startup apps, and if it fails to start twice, Explorer comes back by itself.\n", "dim")
        self.w("  Apps that live by the clock, like Steam and Discord, are in the background list at the bottom right.\n", "dim")
        self.confirm("Make ARCH your desktop from the next sign-in?", go)

    def _shell_off(self):
        try:
            set_shell_value(None)
        except OSError as e:
            self.line(f"Couldn't turn shell mode off: {e}", "err")
            return
        _write_strikes(0)
        self.cfg["shell_mode"] = False
        self.save()
        self.event("shell mode turned off", "info")
        if SHELL_MODE:
            self._shell_keys_off()                        # before Explorer starts, so it can have Alt+Tab and the Win key
            if not desktop_running():
                try:
                    start_explorer()
                except OSError as e:
                    self.line(f"Shell mode is off, but Explorer didn't start: {e}", "err")
                    self.line("Sign out and back in to get it back: signout", "dim")
                    self._shell_keys_on()
                    return
            self.line("Shell mode is off, and Explorer is your desktop again. ARCH is a normal app now.", "good")
            self._shell_leave()
            self.root.after(12000, lambda: None if desktop_running() else
                            self.line("Explorer hasn't come back yet. Sign out and back in to get it: signout", "err"))
            return
        self.line("Shell mode is off. Explorer is your desktop from the next sign-in.", "good")

    # ── start-up, quitting ──

    def _shell_boot(self):
        """Runs once ARCH is up: the fallback note, startup apps, and clearing the strike when stable."""
        try:
            with open(SHELL_NOTE, encoding="utf-8") as f:
                note = f.read().strip()
            os.remove(SHELL_NOTE)
            self.event("shell mode was turned off for safety", "info")
            self.line(note.partition(" ")[2] or note, "err")
            self.line("Fix what's wrong (try doctor), then  shell on  again.", "dim")
        except OSError:
            pass
        self._shell_bar_refresh()
        if not SHELL_MODE:
            return
        self._refresh_esc_label()
        try:
            hide_minimized_windows()
        except Exception:
            self._log_error()
        self._shell_keys_on()
        self._shell_layer_tick()
        self._shell_watch_tick()
        self.root.after(60000, lambda: _write_strikes(0))
        # Explorer runs startup apps once per sign-in; ARCH restarting itself mustn't run them again.
        if not SAFE_MODE and self.cfg.get("shell_startup_apps", True) and not os.environ.get("ARCH_STARTUP_DONE"):
            os.environ["ARCH_STARTUP_DONE"] = "1"          # inherited by ARCH's own restarts
            self._shell_run_startup(startup_items_to_run(windows_startup_items()))

    def _shell_run_startup(self, items):
        def one(i=0):
            if i >= len(items):
                if items:
                    self.event(f"started {len(items)} startup apps", "info")
                return
            name, cmd, kind = items[i]
            try:
                if kind == "file":
                    open_target(cmd)
                else:
                    subprocess.Popen(os.path.expandvars(cmd), cwd=os.path.expanduser("~"), close_fds=True)
            except Exception as e:
                self.event(f"couldn't start {name}: {e}", "info")
            self.root.after(400, lambda: one(i + 1))        # one at a time, so sign-in stays smooth
        self.root.after(3000, one)

    # ── being the desktop: behind every other window, and always there ──

    def _shell_layer_tick(self):
        """Keeps ARCH behind your apps, like a desktop, unless you called it up with the hotkey."""
        if not SHELL_MODE or self._quitting:
            return
        try:
            if self._shell_keys and desktop_running():    # someone started Explorer: let it have its keys straight away
                self._shell_keys_off()
            self._shell_layer()
        except Exception:
            self._log_error()
        self.root.after(200, self._shell_layer_tick)

    def _shell_tidy_minimized(self, hwnds):
        """Moves any minimized window that still shows as a little title bar off the screen (Windows doesn't always hide them)."""
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        for hwnd in hwnds:
            h, r = wintypes.HWND(hwnd), wintypes.RECT()
            if u.IsIconic(h) and u.GetWindowRect(h, ctypes.byref(r)) and r.left > -30000:
                u.SetWindowPos(h, None, -32000, -32000, 0, 0, 0x0001 | 0x0004 | 0x0010 | 0x4000)     # only move; don't wait for it

    def _shell_layer(self, force=False):
        import ctypes
        from ctypes import wintypes
        if self.locked or self.root.state() == "withdrawn":
            return
        u, fg, own = ctypes.windll.user32, foreground_window(), self._own_hwnd()
        if not own or (fg == getattr(self, "_shell_fg", None) and not force):
            return
        if getattr(self, "_shell_fg", None):
            self._shell_tidy_minimized([self._shell_fg])          # the one you just left, if you minimized it
        self._shell_fg = fg
        pid = wintypes.DWORD(0)
        u.GetWindowThreadProcessId(wintypes.HWND(fg), ctypes.byref(pid))
        mine = pid.value == os.getpid() or u.GetWindow(wintypes.HWND(fg), 4) == own        # GW_OWNER: ARCH's browser and player
        if fg and not mine:
            self._shell_front = False                             # you went to another app, so ARCH steps back
        if self._shell_front:
            return
        br = self.browser
        if br and br.get("hwnd") and br.get("visible"):
            send_to_bottom(wintypes.HWND(br["hwnd"]))
        send_to_bottom(wintypes.HWND(own))

    _shell_front = False

    def _shell_step_back(self):
        self._shell_front = False
        self._shell_layer(force=True)

    def _shell_work_area(self, whole=False):
        """Maximized windows leave the strip of open windows at the bottom uncovered."""
        if not IS_WIN:
            return
        rect = monitor_rect(self._own_hwnd())
        if rect:
            x, y, w, h = rect
            strip = self.strip.winfo_height() if not whole and self.strip.winfo_ismapped() and self.is_fullscreen() else 0
            set_work_area(x, y, w, h - strip)

    def _shell_watch_tick(self):
        """Every few seconds: which apps run in the background, and whether Explorer took the desktop back."""
        if not SHELL_MODE or self._quitting:
            return
        try:
            if desktop_running():
                self.line("Explorer is running again, so ARCH is a normal app until your next sign-in.", "info")
                self._shell_leave()
                return
            self._shell_work_area()
        except Exception:
            self._log_error()

        def look():
            try:
                found = self._find_background()
            except Exception:
                return
            self.call(setattr, self, "_bg_apps", found)
        threading.Thread(target=look, daemon=True).start()
        self.root.after(6000, self._shell_watch_tick)

    def _shell_leave(self):
        """Explorer is the desktop again: ARCH becomes an ordinary app, without a restart."""
        global SHELL_MODE
        SHELL_MODE = False
        self._shell_keys_off()
        self._bg_apps = []
        self._shell_bar_refresh()
        self._refresh_esc_label()
        self._draw_strip()
        self.root.after(5000, lambda: None if SAFE_MODE or self._quitting else self.start_tray())

    def _store_app_shown(self, name, before):
        """Some Store apps run but stay invisible without Explorer. Better to say so than to look broken."""
        if SHELL_MODE and not {w["hwnd"] for w in self._windows()} - before:
            self.line(f"If {name} didn't show up: some Store apps only work with Explorer. shell off brings it back.", "info")

    # ── apps running in the background (they'd be icons by the clock) ──

    _bg_apps = ()

    def _find_background(self):
        if not psutil:
            return []
        procs = []
        for p in psutil.process_iter(["pid", "ppid", "name", "exe"]):
            procs.append({k: p.info.get(k) for k in ("pid", "ppid", "name", "exe")})
        return background_apps([p for p in procs if p["name"]], {w["pid"] for w in list_windows()},
                               startup_items_to_run(windows_startup_items()), dict(self.apps))

    def _open_background(self, name, target):
        self._shell_front = False
        self.launch(name, target)

    def _background_menu(self, ev):
        m = tk.Menu(self.root, tearoff=0, bg=self.P["bar"], fg=self.P["fg"], activebackground=self.P["fg"],
                    activeforeground=self.P["bg"], font=self.f_small, bd=0)
        for name, target in self._bg_apps:
            m.add_command(label=f"Open {name}", command=lambda n=name, t=target: self._open_background(n, t))
        try:
            m.tk_popup(ev.x_root, ev.y_root)
        finally:
            m.grab_release()

    @command("background", "apps running without a window, like Steam and Discord by the clock", "background [name|n]",
             group="System", complete=lambda a, h: [n for n, _ in a._bg_apps])
    def c_background(self, arg):
        if not self._need_windows():
            return

        def work():
            found = self._find_background()

            def show():
                self._bg_apps = found if SHELL_MODE else []
                if not arg:
                    for i, (name, _) in enumerate(found, 1):
                        self.w(f"  {i:>2}  ", "dim")
                        self.w(f"{name}\n", "info")
                    self.line("Open one:  background <name or number>" if found else "Nothing is running in the background.", "dim")
                    return
                names = dict(found)
                best = [found[int(arg) - 1][0]] if arg.isdigit() and 1 <= int(arg) <= len(found) else fuzzy_match(arg, names, 1)
                if best:
                    self._open_background(best[0], names[best[0]])
                else:
                    self.line(f"Nothing like {arg} is running in the background.", "err")
            self.call(show)
        self.job("background", work)

    def _shell_clean_exit(self):
        if SHELL_MODE:
            _write_strikes(0)
            try:
                self._shell_keys_off()
                self._shell_work_area(whole=True)
            except Exception:
                pass

    def _shell_exit_check(self, arg):
        """In shell mode, quitting would leave an empty screen, so say how to leave properly."""
        if not SHELL_MODE or arg.strip() == "force":
            return True
        self.line("ARCH is your desktop right now, so quitting would leave an empty screen.", "err")
        self.line("Use  signout,  restart  or  shutdown,  or  shell off  to bring Explorer back. "
                  "exit force  quits anyway.", "dim")
        return False

    # ── system info in the top bar ──

    def _shell_bar_wanted(self):
        return bool(self.cfg.get("status_bar", SHELL_MODE))

    def _shell_bar_refresh(self):
        lbl = getattr(self, "_sysbar_lbl", None)
        if not self._shell_bar_wanted():
            if lbl is not None:
                lbl.grid_remove()
            return
        if lbl is None:
            lbl = self._sysbar_lbl = self._reg(tk.Label(self.bar, text="", font=self.f_small), bg="bar", fg="dim")
            self._sysbar_wifi = None
            self._sysbar_tick()
        lbl.grid(row=0, column=4, padx=8)

    def _sysbar_tick(self):
        if self._quitting:
            return
        if self._shell_bar_wanted():
            parts = []
            if self._sysbar_wifi:
                parts.append(f"wifi {self._sysbar_wifi}")
            if psutil:
                try:
                    b = psutil.sensors_battery()
                    if b:
                        parts.append(f"{'⚡' if b.power_plugged else '▮'} {b.percent:.0f}%")
                except Exception:
                    pass
            self._sysbar_lbl.configure(text="  ·  ".join(parts))
            threading.Thread(target=self._sysbar_wifi_poll, daemon=True).start()
        self.root.after(15000, self._sysbar_tick)

    def _sysbar_wifi_poll(self):
        try:
            r = subprocess.run(["netsh", "wlan", "show", "interfaces"], capture_output=True, text=True,
                               timeout=8, creationflags=NO_WINDOW)
            self._sysbar_wifi = parse_wifi_name(r.stdout or "")
        except Exception:
            self._sysbar_wifi = None
