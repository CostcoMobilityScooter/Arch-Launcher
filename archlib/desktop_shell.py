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

SHELL_MODE = "--shell" in sys.argv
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


def explorer_running():
    if not psutil:
        return False
    try:
        return any((p.info["name"] or "").lower() == "explorer.exe" for p in psutil.process_iter(["name"]))
    except Exception:
        return False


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
        self.w("  Apps that only live in the system tray (by the clock) won't show their tray icons.\n", "dim")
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
        if SHELL_MODE and not explorer_running():
            try:
                start_explorer()
                self.line("Shell mode is off, and Explorer is starting now.", "good")
                return
            except OSError:
                pass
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

    def _shell_clean_exit(self):
        if SHELL_MODE:
            _write_strikes(0)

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
