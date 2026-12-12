"""ARCH · quick settings (F2): Wi-Fi, Bluetooth, volume, mute, brightness and battery in one panel."""

# ── System controls (Windows, no extra packages, no admin) ────────────────────
# Volume and mute: the Core Audio API through ctypes (instant).
# Wi-Fi and Bluetooth: Windows' radio switches (the same ones as Windows' own quick settings), via PowerShell.
# Brightness: WMI, via PowerShell. Only built-in screens (laptops, tablets) support it.
# PowerShell takes a second or two, so those run on a background thread.

_CLSCTX_ALL = 0x17


def _com():
    import ctypes

    class GUID(ctypes.Structure):
        _fields_ = [("a", ctypes.c_ulong), ("b", ctypes.c_ushort), ("c", ctypes.c_ushort), ("d", ctypes.c_ubyte * 8)]

    def guid(s):
        g = GUID()
        ctypes.oledll.ole32.CLSIDFromString(ctypes.c_wchar_p(s), ctypes.byref(g))
        return g

    def call(obj, index, argtypes, *args):
        vtbl = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
        return ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, *argtypes)(vtbl[index])(obj, *args)

    def release(obj):
        if obj:
            vtbl = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
            ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtbl[2])(obj)
    return ctypes, GUID, guid, call, release


def _endpoint_volume(fn):
    """Runs fn(call, vol, ctypes) on the default speakers' IAudioEndpointVolume."""
    ctypes, GUID, guid, call, release = _com()
    try:
        ctypes.oledll.ole32.CoInitialize(None)
    except OSError:
        pass                                              # already set up on this thread in another mode: fine
    enum, dev, vol = ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_void_p()
    try:
        ctypes.oledll.ole32.CoCreateInstance(ctypes.byref(guid("{BCDE0395-E52F-467C-8E3D-C4579291692E}")), None,
                                             _CLSCTX_ALL, ctypes.byref(guid("{A95664D2-9614-4F35-A746-DE8DB63617E6}")),
                                             ctypes.byref(enum))
        # IMMDeviceEnumerator::GetDefaultAudioEndpoint(eRender, eMultimedia)
        call(enum, 4, [ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p)], 0, 1, ctypes.byref(dev))
        # IMMDevice::Activate(IAudioEndpointVolume)
        call(dev, 3, [ctypes.POINTER(GUID), ctypes.c_uint, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)],
             ctypes.byref(guid("{5CDF2C82-841E-4546-9722-0CF74078229A}")), _CLSCTX_ALL, None, ctypes.byref(vol))
        return fn(call, vol, ctypes)
    finally:
        for o in (vol, dev, enum):
            release(o)


def get_system_volume():
    """(level 0-100, muted) of the default speakers, or None if there are none."""
    if not IS_WIN:
        return None

    def read(call, vol, ctypes):
        f, m = ctypes.c_float(), ctypes.c_int()
        call(vol, 9, [ctypes.POINTER(ctypes.c_float)], ctypes.byref(f))   # GetMasterVolumeLevelScalar
        call(vol, 15, [ctypes.POINTER(ctypes.c_int)], ctypes.byref(m))    # GetMute
        return round(f.value * 100), bool(m.value)
    try:
        return _endpoint_volume(read)
    except OSError:
        return None


def set_system_volume(level=None, mute=None):
    """Sets the volume (0-100) and/or mute. False if there are no speakers."""
    if not IS_WIN:
        return False

    def write(call, vol, ctypes):
        if level is not None:
            call(vol, 7, [ctypes.c_float, ctypes.c_void_p], max(0, min(100, level)) / 100, None)
        if mute is not None:
            call(vol, 14, [ctypes.c_int, ctypes.c_void_p], int(bool(mute)), None)
        return True
    try:
        return _endpoint_volume(write)
    except OSError:
        return False


_QS_PS = r"""
$ErrorActionPreference = 'SilentlyContinue'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$m = ([System.WindowsRuntimeSystemExtensions].GetMethods() | ? { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($t, $r) { $n = $m.MakeGenericMethod($r).Invoke($null, @($t)); $null = $n.Wait(8000); $n.Result }
[void][Windows.Devices.Radios.Radio, Windows.System.Devices, ContentType = WindowsRuntime]
$null = Await ([Windows.Devices.Radios.Radio]::RequestAccessAsync()) ([Windows.Devices.Radios.RadioAccessStatus])
$rs = Await ([Windows.Devices.Radios.Radio]::GetRadiosAsync()) ([System.Collections.Generic.IReadOnlyList[Windows.Devices.Radios.Radio]])
if ($env:ARCH_KIND) {
  $r = $rs | ? { "$($_.Kind)" -eq $env:ARCH_KIND } | Select -First 1
  if ($r) { "set=" + (Await ($r.SetStateAsync($env:ARCH_STATE)) ([Windows.Devices.Radios.RadioAccessStatus])) }
}
if ($env:ARCH_BRIGHT) {
  $null = Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightnessMethods | Invoke-CimMethod -MethodName WmiSetBrightness -Arguments @{ Timeout = [uint32]1; Brightness = [byte]$env:ARCH_BRIGHT }
}
foreach ($r in $rs) { "radio:$($r.Kind)=$($r.State)" }
$b = Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightness | Select -First 1
if ($b) { "brightness=$($b.CurrentBrightness)" }
"""


def parse_quick_status(text):
    """{"wifi": "On"/"Off"/…, "bluetooth": …, "brightness": int, "set": "Allowed"/…} from the script's output."""
    out = {}
    for ln in text.splitlines():
        key, _, val = ln.strip().partition("=")
        if key.startswith("radio:"):
            kind = key[6:].lower()
            kind = {"wifi": "wifi", "bluetooth": "bluetooth"}.get(kind)
            if kind and kind not in out:                  # the first radio of each kind
                out[kind] = val
        elif key == "brightness" and val.isdigit():
            out["brightness"] = int(val)
        elif key == "set":
            out["set"] = val
    return out


def quick_status(radio=None, state=None, brightness=None):
    """Reads (and optionally changes first) the radios and brightness. {} when unavailable."""
    if not IS_WIN:
        return {}
    env = dict(os.environ, ARCH_KIND=radio or "", ARCH_STATE=state or "",
               ARCH_BRIGHT="" if brightness is None else str(max(0, min(100, int(brightness)))))
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", _QS_PS], env=env,
                           capture_output=True, text=True, timeout=25, creationflags=NO_WINDOW)
    except (OSError, subprocess.TimeoutExpired):
        return {}
    return parse_quick_status(r.stdout or "")


class _QuickSettingsMixin:
    # ══════════════════════════════════════════════════════════════════════════
    # Quick settings
    # ══════════════════════════════════════════════════════════════════════════

    QS_LINKS = [("Wi-Fi networks", lambda self: self.execute("wifi list")),
                ("Bluetooth devices", lambda self: open_target("ms-settings:bluetooth")),
                ("Sound settings", lambda self: open_target("ms-settings:sound")),
                ("Display settings", lambda self: open_target("ms-settings:display")),
                ("Power", lambda self: self.execute("power"))]

    @command("quick", "quick settings: Wi-Fi, Bluetooth, volume, brightness (or press F2)",
             "quick [wifi on|off | bt on|off | bright <0-100>]", group="System", aliases=("qs",),
             complete=lambda a, h: ["wifi", "bt", "bright"])
    def c_quick(self, arg):
        if not self._need_windows():
            return
        parts = arg.lower().split()
        if not parts:
            return self.open_quick_settings()
        what, val = parts[0], (parts[1] if len(parts) > 1 else "")
        if what in ("wifi", "bt", "bluetooth") and val in ("on", "off"):
            kind = "WiFi" if what == "wifi" else "Bluetooth"
            label = "Wi-Fi" if what == "wifi" else "Bluetooth"

            def work():
                st = quick_status(kind, val.capitalize())
                now = st.get("wifi" if what == "wifi" else "bluetooth")
                if now is None:
                    self.plinel(f"No {label} found on this PC.", "err")
                elif now.lower() == val:
                    self.plinel(f"{label} {val}.", "good")
                else:
                    self.plinel(f"Windows didn't switch {label} {val} (it says {now}).", "err")
            self.job("quick", work)
        elif what in ("bright", "brightness") and val.isdigit():
            def work():
                st = quick_status(brightness=int(val))
                if "brightness" in st:
                    self.plinel(f"Brightness {st['brightness']}%.", "good")
                else:
                    self.plinel("This screen's brightness can't be changed from Windows (external monitors "
                                "usually use their own buttons).", "err")
            self.job("quick", work)
        else:
            self.line(COMMANDS["quick"].usage, "err")

    def open_quick_settings(self, _=None):
        if self.locked or not IS_WIN:
            return "break"
        if self.overlay and self.overlay.get("kind") == "quick":
            self.close_overlay()
            return "break"
        P = self.P
        c = tk.Canvas(self.body, bg=P["bg"], highlightthickness=0)
        ov = self.open_overlay("quick", c)
        vol = get_system_volume()
        st = {"row": 0, "hits": [], "card": (0, 0, 0, 0), "loading": True,
              "wifi": None, "bluetooth": None, "brightness": None, "busy": set(),
              "vol": vol[0] if vol else None, "mute": vol[1] if vol else None, "bright_after": None}
        self.ui_sound.play("show")

        def rows():
            r = [("wifi", "Wi-Fi", "toggle"), ("bluetooth", "Bluetooth", "toggle"),
                 ("vol", "Volume", "slider"), ("mute", "Mute", "toggle"), ("brightness", "Brightness", "slider")]
            return r + [(f"link{i}", name, "link") for i, (name, _) in enumerate(self.QS_LINKS)]

        def refresh(**change):
            """Re-reads the radios and brightness on a thread (after changing one, if asked)."""
            def work():
                res = quick_status(**change)
                self.call(loaded, res)
            threading.Thread(target=work, daemon=True).start()

        def loaded(res):
            st["loading"] = False
            st["busy"].clear()
            for k in ("wifi", "bluetooth", "brightness"):
                st[k] = res.get(k)
            draw()

        def draw():
            if self.overlay is not ov:
                return
            P_ = self.P
            c.configure(bg=P_["bg"])
            c.delete("all")
            W, H = max(c.winfo_width(), 500), max(c.winfo_height(), 420)
            cw = 440
            x0, x1, y = W - cw - 30, W - 30, 24
            items = rows()
            ch = 120 + len(items) * 38
            st["card"] = (x0, y, x1, y + ch)
            c.create_rectangle(x0, y, x1, y + ch, fill=mix_color(P_["bg"], P_["fg"], 0.05), outline=P_["fg"])
            c.create_text(x0 + 20, y + 26, text="quick settings", anchor="w", font=self.f_big, fill=P_["fg"])
            if st["loading"]:
                c.create_text(x1 - 20, y + 26, text="checking…", anchor="e", font=self.f_small, fill=P_["dim"])
            y += 56
            bat = None
            if psutil:
                try:
                    bat = psutil.sensors_battery()
                except Exception:
                    bat = None
            info = []
            if self._sysbar_wifi_name():
                info.append(f"on {self._sysbar_wifi_name()}")
            if bat:
                info.append(f"battery {bat.percent:.0f}% {'· charging' if bat.power_plugged else ''}".strip())
            c.create_text(x0 + 20, y + 4, text="  ·  ".join(info) or " ", anchor="w", font=self.f_small, fill=P_["info"])
            y += 30
            st["hits"] = []
            st["row"] = max(0, min(st["row"], len(items) - 1))
            lx0, rx = x0 + 20, x1 - 20
            for k, (key_, label, kind) in enumerate(items):
                sel = k == st["row"]
                if kind == "link" and (k == 0 or items[k - 1][2] != "link"):
                    c.create_line(lx0, y - 6, rx, y - 6, fill=P_["dim"])
                    y += 6
                if sel:
                    c.create_rectangle(lx0 - 8, y - 4, rx + 8, y + 28, fill=mix_color(P_["bg"], P_["fg"], 0.12), outline=P_["dim"])
                val = st.get(key_)
                missing = kind != "link" and val is None and not st["loading"]
                fg = P_["dim"] if missing else (P_["fg"] if sel else mix_color(P_["dim"], P_["fg"], 0.75))
                c.create_text(lx0, y + 12, text=label, anchor="w", font=self.f_main, fill=fg)
                if kind == "link":
                    c.create_text(rx, y + 12, text="↗", anchor="e", font=self.f_small, fill=P_["dim"])
                elif key_ in st["busy"] or (val is None and st["loading"]):
                    c.create_text(rx, y + 12, text="…", anchor="e", font=self.f_small, fill=P_["dim"])
                elif missing:
                    c.create_text(rx, y + 12, text="not on this PC", anchor="e", font=self.f_small, fill=P_["dim"])
                elif kind == "toggle":
                    on = str(val).lower() == "on" if isinstance(val, str) else bool(val)
                    if isinstance(val, str) and val.lower() not in ("on", "off"):
                        c.create_text(rx - 64, y + 12, text=val.lower(), anchor="e", font=self.f_small, fill=P_["dim"])
                    c.create_rectangle(rx - 52, y + 1, rx, y + 23, fill=P_["fg"] if on else P_["bar"],
                                       outline=P_["fg"] if on else P_["dim"])
                    kx = rx - 13 if on else rx - 39
                    c.create_rectangle(kx - 9, y + 4, kx + 9, y + 20, fill=P_["bg"] if on else P_["dim"], outline="")
                elif kind == "slider":
                    bw = 200
                    frac = max(0, min(1, (val or 0) / 100))
                    c.create_rectangle(rx - bw, y + 9, rx, y + 15, outline=P_["dim"], fill=P_["bar"])
                    c.create_rectangle(rx - bw, y + 9, rx - bw + bw * frac, y + 15, outline="", fill=P_["fg"])
                    kx = rx - bw + bw * frac
                    c.create_rectangle(kx - 5, y + 4, kx + 5, y + 20, fill=P_["fg"], outline=P_["bg"])
                    c.create_text(rx - bw - 12, y + 12, text=f"{val}%", anchor="e", font=self.f_small, fill=P_["info"])
                    st["hits"].append((rx - bw, y - 4, rx, y + 28, k, "slider", (rx - bw, bw)))
                st["hits"].append((lx0 - 8, y - 4, rx + 8, y + 28, k, kind, None))
                y += 38
            c.create_text(x0 + 20, st["card"][3] - 16, text="↑↓ choose · ←→ adjust · enter switch · esc close",
                          anchor="w", font=self.f_small, fill=P_["dim"])

        def set_slider(key_, value):
            value = max(0, min(100, int(value)))
            st[key_] = value
            if key_ == "vol":
                set_system_volume(level=value)
                if st.get("mute") and value > 0:
                    set_system_volume(mute=False)
                    st["mute"] = False
            else:                                         # brightness is slow: apply once you stop moving
                if st["bright_after"]:
                    self.root.after_cancel(st["bright_after"])
                st["bright_after"] = self.root.after(350, lambda: refresh(brightness=st["brightness"]))
            draw()

        def change(k, how, x=None):
            items = rows()
            if not 0 <= k < len(items):
                return
            key_, label, kind = items[k]
            val = st.get(key_)
            if kind == "link":
                if how == "enter":
                    self.close_overlay()
                    self.QS_LINKS[int(key_[4:])][1](self)
                return
            if val is None or key_ in st["busy"]:
                return
            if kind == "toggle" and how in ("enter", "left", "right", "click"):
                if key_ == "mute":
                    st["mute"] = not val
                    set_system_volume(mute=st["mute"])
                else:
                    on = str(val).lower() == "on"
                    st[key_] = "Off" if on else "On"           # show it straight away; the re-read confirms it
                    st["busy"].add(key_)
                    refresh(radio="WiFi" if key_ == "wifi" else "Bluetooth", state=st[key_])
                self.ui_sound.play("tab")
                draw()
            elif kind == "slider":
                if x is not None:
                    rx0, bw, px = x
                    set_slider(key_, round((px - rx0) / bw * 20) * 5)
                elif how in ("left", "right"):
                    set_slider(key_, (val or 0) + (5 if how == "right" else -5))

        def key(ev):
            ks = ev.keysym
            if ks == "Escape":
                return None
            if ks == "F2":
                self.close_overlay()
                return "break"
            if ks == "Up":
                st["row"] = max(0, st["row"] - 1)
                self.ui_sound.play("hack_move1")
            elif ks == "Down":
                st["row"] = min(len(rows()) - 1, st["row"] + 1)
                self.ui_sound.play("hack_move1")
            elif ks in ("Left", "Right", "Return", "KP_Enter", "space"):
                change(st["row"], {"Left": "left", "Right": "right"}.get(ks, "enter"))
                return "break"
            draw()
            return "break"

        def hit(ev, kinds=None):
            for x0_, y0_, x1_, y1_, k, kind, arg in st["hits"]:
                if x0_ <= ev.x <= x1_ and y0_ <= ev.y <= y1_ and (kinds is None or kind in kinds):
                    return k, kind, arg
            return None

        def click(ev):
            c.focus_set()
            cx0, cy0, cx1, cy1 = st["card"]
            if not (cx0 <= ev.x <= cx1 and cy0 <= ev.y <= cy1):
                self.close_overlay()                       # a click outside the card closes it
                return
            h = hit(ev)
            if not h:
                return
            k, kind, arg = h
            st["row"] = k
            if kind == "slider":
                change(k, "set", x=(arg[0], arg[1], ev.x))
            else:
                change(k, "enter" if kind == "link" else "click")
            draw()

        def drag(ev):
            h = hit(ev, ("slider",))
            if h and h[0] == st["row"]:
                change(h[0], "set", x=(h[2][0], h[2][1], ev.x))

        c.bind("<KeyPress>", key)
        c.bind("<Button-1>", click)
        c.bind("<B1-Motion>", drag)
        c.bind("<Configure>", lambda e: draw())
        c.focus_set()
        draw()
        refresh()
        return "break"

    def _sysbar_wifi_name(self):
        return getattr(self, "_sysbar_wifi", None)
