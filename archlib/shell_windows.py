"""ARCH · windows in shell mode: Alt+Tab with previews, snapping and Win key shortcuts, which Explorer normally provides."""

# ── Keys ──────────────────────────────────────────────────────────────────────
# Each key combination is claimed from Windows by name, so ARCH never sees anything else you type and games aren't slowed
# down. Win+arrows can't be claimed, so ARCH looks at the arrow keys itself, but only while the Win key is held down.

_ALT, _SHIFT, _WIN = 1, 4, 8
SHELL_KEYS = [("switch", _ALT, 0x09), ("switch_back", _ALT | _SHIFT, 0x09), ("win", _WIN, 0x5B), ("win", _WIN, 0x5C),
              ("cancel", _ALT, 0x1B), ("switch", _WIN, 0x09), ("desktop", _WIN, 0x44), ("files", _WIN, 0x45), ("run", _WIN, 0x52),
              ("settings", _WIN, 0x49), ("search", _WIN, 0x53), ("snap", _WIN | _SHIFT, 0x53), ("clipboard", _WIN, 0x56),
              *[(f"window {n}", _WIN, 0x30 + n) for n in range(1, 10)]]
ARROWS = {0x25: "left", 0x27: "right", 0x26: "up", 0x28: "down"}


class ShellKeys:
    """A thread that owns the keys above and notices windows being dragged. post(what, *details) is called from it."""

    def __init__(self, post):
        self.post, self.tid, self.missing = post, None, []
        self.ready = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def stop(self):
        """Gives every key back, and waits for it, so Explorer can have them."""
        import ctypes
        self.ready.wait(2)
        if self.tid:
            ctypes.windll.user32.PostThreadMessageW(self.tid, 0x0012, 0, 0)          # WM_QUIT
            self.thread.join(2)

    def _run(self):
        import ctypes
        from ctypes import wintypes
        u = ctypes.WinDLL("user32")
        msg = wintypes.MSG()
        u.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)                             # gives this thread a message queue
        self.tid = ctypes.windll.kernel32.GetCurrentThreadId()
        for i, (name, mods, vk) in enumerate(SHELL_KEYS, 1):
            again = 0 if name.startswith("switch") else 0x4000                       # MOD_NOREPEAT; holding Tab keeps switching
            if not u.RegisterHotKey(None, i, mods | again, vk):
                self.missing.append(name)
        proto = ctypes.WINFUNCTYPE(None, wintypes.HANDLE, wintypes.DWORD, wintypes.HWND, wintypes.LONG, wintypes.LONG,
                                   wintypes.DWORD, wintypes.DWORD)

        def moved(_hook, event, hwnd, obj, _child, _thread, _ms):
            if hwnd and not obj:
                self.post("drag" if event == 0x000A else "drop", hwnd)
        callback = proto(moved)
        u.SetWinEventHook.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.HMODULE, proto, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD]
        u.SetWinEventHook.restype = wintypes.HANDLE
        hook = u.SetWinEventHook(0x000A, 0x000B, None, callback, 0, 0, 2)            # MOVESIZESTART..END, not ARCH's own windows
        self.ready.set()
        held, used, arrows = False, False, {}

        def down(vk):
            return u.GetAsyncKeyState(vk) & 0x8000
        try:
            while True:
                u.MsgWaitForMultipleObjects(0, None, False, 12 if held else 0xFFFFFFFF, 0x04FF)
                while u.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
                    if msg.message == 0x0012:
                        return
                    if msg.message == 0x0312:                                        # WM_HOTKEY
                        name = SHELL_KEYS[msg.wParam - 1][0]
                        u.keybd_event(0xFF, 0, 0, 0)                                 # a key that does nothing, so that letting go
                        u.keybd_event(0xFF, 0, 2, 0)                                 # of Alt doesn't open the app's menu
                        if name == "win":
                            held, used = True, False
                            arrows = {vk: True for vk in ARROWS}                     # only count presses from now on
                            for vk in range(1, 255):
                                u.GetAsyncKeyState(vk)
                        else:
                            used = True
                            self.post(name)
                    else:
                        u.DispatchMessageW(ctypes.byref(msg))
                if held:
                    for vk, side in ARROWS.items():
                        now = u.GetAsyncKeyState(vk)
                        if (now & 0x8000 and not arrows[vk]) or (now & 1 and not now & 0x8000):
                            used = True
                            self.post("arrow", side)
                        arrows[vk] = bool(now & 0x8000)
                    used = used or any(down(vk) for vk in range(1, 255) if vk not in (0x5B, 0x5C, 0xFF))
                    if not down(0x5B) and not down(0x5C):
                        held = False
                        if not used:
                            self.post("start")
        finally:
            for i in range(1, len(SHELL_KEYS) + 1):
                u.UnregisterHotKey(None, i)
            if hook:
                u.UnhookWinEvent.argtypes = [wintypes.HANDLE]
                u.UnhookWinEvent(hook)


# ── Snapping ──────────────────────────────────────────────────────────────────

ZONES = {"left": (0, 0, .5, 1), "right": (.5, 0, .5, 1), "max": (0, 0, 1, 1),
         "top left": (0, 0, .5, .5), "top right": (.5, 0, .5, .5), "bottom left": (0, .5, .5, .5), "bottom right": (.5, .5, .5, .5)}
NEXT_ZONE = {
    "left": {None: "left", "max": "left", "right": None, "top right": "top left", "bottom right": "bottom left"},
    "right": {None: "right", "max": "right", "left": None, "top left": "top right", "bottom left": "bottom right"},
    "up": {None: "max", "left": "top left", "right": "top right", "bottom left": "left", "bottom right": "right",
           "top left": "max", "top right": "max"},
    "down": {None: "min", "max": None, "left": "bottom left", "right": "bottom right", "top left": "left",
             "top right": "right", "bottom left": "min", "bottom right": "min"}}


def next_zone(zone, arrow):
    """Where Win+arrow takes a window, like in Windows. None is its own free size, 'min' is minimized."""
    return NEXT_ZONE[arrow].get(zone, zone)


def zone_rect(zone, area):
    fx, fy, fw, fh = ZONES[zone]
    x, y, w, h = area
    x0, y0 = x + round(w * fx), y + round(h * fy)
    return x0, y0, x + round(w * (fx + fw)) - x0, y + round(h * (fy + fh)) - y0


def edge_zone(px, py, screen):
    """The zone for letting go of a window with the mouse at (px, py), or None away from the edges."""
    x, y, w, h = screen
    top, bottom = py < y + h / 4, py >= y + h * 3 / 4
    for side, hit in (("left", px <= x + 1), ("right", px >= x + w - 2)):
        if hit:
            return f"top {side}" if top else f"bottom {side}" if bottom else side
    return "max" if py <= y + 1 else None


def screen_at(x, y):
    """(whole, usable) areas of the screen at a point, each as (x, y, w, h)."""
    import ctypes
    from ctypes import wintypes

    class INFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("whole", wintypes.RECT), ("usable", wintypes.RECT), ("dwFlags", wintypes.DWORD)]
    u = ctypes.WinDLL("user32")
    u.MonitorFromPoint.argtypes, u.MonitorFromPoint.restype = [wintypes.POINT, wintypes.DWORD], wintypes.HMONITOR
    u.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(INFO)]
    i = INFO(ctypes.sizeof(INFO))
    u.GetMonitorInfoW(u.MonitorFromPoint(wintypes.POINT(int(x), int(y)), 2), ctypes.byref(i))
    return tuple((r.left, r.top, r.right - r.left, r.bottom - r.top) for r in (i.whole, i.usable))


def mouse_at():
    import ctypes
    from ctypes import wintypes
    p = wintypes.POINT()
    ctypes.windll.user32.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def no_activate(top):
    """Keeps a small ARCH window from taking the keyboard. Returns its handle."""
    import ctypes
    u = ctypes.windll.user32
    top.update_idletasks()
    hwnd = int(top.wm_frame(), 16)
    u.SetWindowLongW(hwnd, -20, u.GetWindowLongW(hwnd, -20) | 0x08000000 | 0x80)     # WS_EX_NOACTIVATE, WS_EX_TOOLWINDOW
    return hwnd


class LivePreview:
    """A live picture of another window, drawn by Windows itself inside one of ARCH's windows."""

    def __init__(self, dest, source):
        import ctypes
        self.dwm, self.id = ctypes.WinDLL("dwmapi"), ctypes.c_void_p()
        if self.dwm.DwmRegisterThumbnail(ctypes.c_void_p(dest), ctypes.c_void_p(source), ctypes.byref(self.id)):
            self.id = None

    def show(self, x, y, w, h):
        """Fits the picture into the box. False if there's nothing to show."""
        import ctypes
        from ctypes import wintypes

        class PROPS(ctypes.Structure):
            _pack_ = 1
            _layout_ = "ms"
            _fields_ = [("flags", wintypes.DWORD), ("to", wintypes.RECT), ("of", wintypes.RECT), ("opacity", ctypes.c_ubyte),
                        ("visible", wintypes.BOOL), ("inside", wintypes.BOOL)]
        size = wintypes.SIZE()
        if not self.id or self.dwm.DwmQueryThumbnailSourceSize(self.id, ctypes.byref(size)) or size.cx < 40 or size.cy < 40:
            return False
        k = min(w / size.cx, h / size.cy, 1)
        tw, th = int(size.cx * k), int(size.cy * k)
        x, y = int(x + (w - tw) / 2), int(y + (h - th) / 2)
        p = PROPS(1 | 4 | 8, wintypes.RECT(x, y, x + tw, y + th), wintypes.RECT(), 255, True, False)
        return not self.dwm.DwmUpdateThumbnailProperties(self.id, ctypes.byref(p))

    def close(self):
        if self.id:
            self.dwm.DwmUnregisterThumbnail(self.id)
            self.id = None


class _ShellWindowsMixin:
    _shell_keys = None
    _switch = None
    _drag = None

    def _shell_keys_on(self):
        if not self._shell_keys and SHELL_MODE and not SAFE_MODE:
            self._shell_keys = ShellKeys(lambda what, *more: self.call(self._shell_key, what, *more))

    def _shell_keys_off(self):
        keys, self._shell_keys = self._shell_keys, None
        if keys:
            keys.stop()
        self._switch_close()
        self._drag_close()

    def _shell_key(self, what, *more):
        if not SHELL_MODE or self._quitting or self.locked:
            return
        try:
            if what in ("switch", "switch_back"):
                self._switch_step(-1 if what == "switch_back" else 1)
            elif what == "cancel":                        # Windows would jump to another window on Alt+Esc
                self._switch_close()
            elif what == "arrow":
                self.snap_window(foreground_window(), more[0])
            elif what == "drag":
                self._drag_start(*more)
            elif what == "drop":
                self._drag_end(*more)
            elif what == "desktop":
                self.toggle_window()
            elif what == "files":
                open_target(os.path.expanduser("~"))
            elif what == "snap":
                self.snap()
            elif what.startswith("window "):
                wins, n = self._strip_order(self._windows()), int(what.split()[1])
                if n <= len(wins):
                    self._window_toggle(wins[n - 1])
            elif what == "start" and self._shell_front and self.overlay and self.overlay.get("kind") == "start":
                self.close_overlay()
                self._shell_step_back()
            else:
                self.show_window(sound=False)
                focus_window(self._own_hwnd())
                self.root.after(80, self._shell_show, what)          # once the command line has had its turn with the keyboard
        except Exception:
            self._log_error()

    def _shell_show(self, what):
        if what == "start":
            if not (self.overlay and self.overlay.get("kind") == "start"):
                self.open_start()
        elif what == "run":
            self.close_overlay()
        elif what == "settings":
            self.open_settings()
        elif what == "search":
            if not (self.overlay and self.overlay.get("kind") == "palette"):
                self.open_palette()
        elif what == "clipboard":
            self.c_clipboard("")

    # ── the strip at the bottom ──

    def _window_toggle(self, w):
        """Brings a window up, or minimizes it if it's already in front."""
        if w["hwnd"] == foreground_window() and not w["min"]:
            window_action(w["hwnd"], "min")
        else:
            focus_window(w["hwnd"])
        self.root.after(150, self._refresh_strip)

    def _strip_order(self, wins):
        """Windows keep their place in the strip, instead of jumping about when you switch."""
        old = getattr(self, "_strip_places", [])
        now = {w["hwnd"]: w for w in wins}
        places = [h for h in old if h in now]
        places += [h for h in reversed(list(now)) if h not in places]                # reversed: the oldest windows first
        self._strip_places = places
        return [now[h] for h in places]

    def _app_icon(self, pid):
        """Small icon for a program, or None until it's ready."""
        known = self.__dict__.setdefault("_exe_paths", {})
        if pid not in known:
            if len(known) > 400:
                known.clear()
            try:
                known[pid] = psutil.Process(pid).exe()
            except Exception:
                known[pid] = None
        big = self.icons.get(known[pid])
        if not big:
            return None
        small = self.__dict__.setdefault("_small_icons", {})
        if big not in small:
            small[big] = big.subsample(max(1, round(big.width() / 16)))
        return small[big]

    def _window_menu(self, ev, w):
        m = tk.Menu(self.root, tearoff=0, bg=self.P["bar"], fg=self.P["fg"], activebackground=self.P["fg"],
                    activeforeground=self.P["bg"], font=self.f_small, bd=0)
        h = w["hwnd"]

        def put(zone):
            focus_window(h)
            self.snap_to(h, zone)
        m.add_command(label="Switch to", command=lambda: focus_window(h))
        m.add_command(label="Minimize", command=lambda: window_action(h, "min"))
        m.add_command(label="Maximize", command=lambda: window_action(h, "max"))
        m.add_separator()
        m.add_command(label="Left half", command=lambda: put("left"))
        m.add_command(label="Right half", command=lambda: put("right"))
        m.add_separator()
        m.add_command(label="Close", command=lambda: window_action(h, "close"))
        try:
            m.tk_popup(ev.x_root, ev.y_root)
        finally:
            m.grab_release()

    # ── Alt+Tab ──

    def _switch_held(self):
        import ctypes
        return any(ctypes.windll.user32.GetAsyncKeyState(vk) & 0x8000 for vk in (0x12, 0x5B, 0x5C))

    def _switch_step(self, step):
        sw = self._switch
        if sw:
            sw["at"] = (sw["at"] + step) % len(sw["wins"])
            self._switch_draw()
            return
        front, wins = foreground_window(), self._windows()
        arch = {"hwnd": self._own_hwnd(), "title": "ARCH", "app": "ARCH", "pid": os.getpid(), "min": False}
        on_arch = not any(w["hwnd"] == front for w in wins)
        wins = ([arch] + wins if on_arch else wins + [arch])[:24]
        self._switch = {"wins": wins, "at": step % len(wins), "top": None, "shots": []}
        if not self._switch_held():                       # a quick tap: no need to show anything
            self._switch_done()
            return
        self._switch_show()
        self._switch_wait()

    def _switch_show(self):
        sw, P = self._switch, self.P
        x, y, scr_w, scr_h = screen_at(*mouse_at())[0]
        n = len(sw["wins"])
        for cw in (250, 210, 170, 140, 110):
            cols = max(1, min(n, int((scr_w * .86) // (cw + 12))))
            rows, ch = -(-n // cols), int(cw * .62) + 34
            if rows * (ch + 12) < scr_h * .86:
                break
        W, H = cols * (cw + 12) + 12, rows * (ch + 12) + 12
        top = tk.Toplevel(self.root, bg=P["bar"])
        top.withdraw()
        top.overrideredirect(True)
        top.attributes("-topmost", True)
        c = tk.Canvas(top, width=W, height=H, bg=P["bar"], highlightthickness=1, highlightbackground=P["fg"])
        c.pack()
        top.geometry(f"+{x + (scr_w - W) // 2}+{y + (scr_h - H) // 2}")
        sw.update(top=top, canvas=c, cell=cw, hits=[])
        hwnd = no_activate(top)
        top.deiconify()
        top.lift()
        top.update_idletasks()
        for i, w in enumerate(sw["wins"]):
            cx, cy = 13 + (i % cols) * (cw + 12), 13 + (i // cols) * (ch + 12)
            sw["hits"].append((cx, cy, cx + cw, cy + ch))
            shot = None if w["min"] else LivePreview(hwnd, w["hwnd"])
            w["seen"] = bool(shot and shot.show(cx + 6, cy + 30, cw - 12, ch - 36))
            if shot:
                sw["shots"].append(shot)

        def click(ev):
            for i, (a, b, d, e) in enumerate(sw["hits"]):
                if a <= ev.x <= d and b <= ev.y <= e:
                    sw["at"] = i
                    self._switch_done()
                    return
        c.bind("<Button-1>", click)
        self._switch_draw()

    def _switch_draw(self):
        sw, P = self._switch, self.P
        if not sw["top"]:
            return
        c = sw["canvas"]
        c.delete("all")
        chars = max(6, int((sw["cell"] - 40) / max(1, self.f_small.measure("0"))))
        for i, (w, (a, b, d, e)) in enumerate(zip(sw["wins"], sw["hits"])):
            on = i == sw["at"]
            c.create_rectangle(a, b, d, e, fill=mix_color(P["bar"], P["fg"], 0.16) if on else P["bg"],
                               outline=P["fg"] if on else P["dim"], width=2 if on else 1)
            icon = self._app_icon(w["pid"]) if w["app"] != "ARCH" else None
            if icon:
                c.create_image(a + 16, b + 15, image=icon)
            else:
                c.create_text(a + 16, b + 15, text="◈" if w["app"] == "ARCH" else "▪", font=self.f_small, fill=P["fg"])
            title = w["title"] or w["app"]
            c.create_text(a + 30, b + 15, anchor="w", font=self.f_small, fill=P["fg"] if on else P["info"],
                          text=title if len(title) <= chars else title[:chars - 1] + "…")
            if not w["seen"]:
                c.create_text((a + d) / 2, (b + e) / 2 + 12, text="minimized" if w["min"] else w["app"], font=self.f_small, fill=P["dim"])

    def _switch_wait(self):
        """Switches when you let go of Alt. Esc leaves things as they were."""
        import ctypes
        if not self._switch:
            return
        if ctypes.windll.user32.GetAsyncKeyState(0x1B) & 0x8000 or self.locked:
            self._switch_close()
        elif not self._switch_held():
            self._switch_done()
        else:
            self.root.after(15, self._switch_wait)

    def _switch_done(self):
        sw = self._switch
        w = sw["wins"][sw["at"]]
        self._switch_close()
        if w["app"] == "ARCH":
            self.show_window(sound=False)
            focus_window(self._own_hwnd())
        else:
            focus_window(w["hwnd"])
        self.root.after(150, self._refresh_strip)

    def _switch_close(self):
        sw, self._switch = self._switch, None
        if sw:
            for shot in sw["shots"]:
                shot.close()
            if sw["top"]:
                sw["top"].destroy()

    # ── snapping ──

    _snaps = {}                                           # hwnd -> its zone, the rect ARCH gave it, and its own size before that

    def _snappable(self, hwnd):
        import ctypes
        return bool(hwnd and ctypes.windll.user32.GetWindowLongW(hwnd, -16) & 0x00040000              # WS_THICKFRAME: resizable
                    and any(w["hwnd"] == hwnd for w in self._windows()))

    def _zone_of(self, hwnd):
        import ctypes
        if ctypes.windll.user32.IsZoomed(hwnd):
            return "max"
        snap = self._snaps.get(hwnd)
        return snap["zone"] if snap and snap["rect"] == get_window_rect(hwnd) else None

    def snap_window(self, hwnd, arrow):
        if self._snappable(hwnd):
            zone = self._zone_of(hwnd)
            new = next_zone(zone, arrow)
            if new != zone:
                self.snap_to(hwnd, new)

    def snap_to(self, hwnd, zone, free=None):
        """Puts a window in a zone, remembering its own size (or free, if given) for later."""
        import ctypes
        if not self._snappable(hwnd):
            return
        if zone == "min":
            window_action(hwnd, "min")
            return
        u, was = ctypes.windll.user32, self._zone_of(hwnd)
        back = free or (self._snaps.get(hwnd, {}).get("back") if was else None)
        if was == "max" or u.IsIconic(hwnd):
            u.ShowWindow(hwnd, 9)                         # SW_RESTORE
        back = back or get_window_rect(hwnd)
        if zone == "max":
            self._snaps[hwnd] = {"zone": None, "rect": None, "back": back}
            u.ShowWindow(hwnd, 3)
            return
        if zone is None:
            u.SetWindowPos(hwnd, None, *back, 0x0004 | 0x0010)                        # keep order, don't activate
            self._snaps.pop(hwnd, None)
            return
        x, y, w, h = get_window_rect(hwnd)
        area = screen_at(x + w // 2, y + h // 2)[1]
        u.SetWindowPos(hwnd, None, *without_shadow(hwnd, zone_rect(zone, area)), 0x0004 | 0x0010)
        self._snaps[hwnd] = {"zone": zone, "rect": get_window_rect(hwnd), "back": back}
        if len(self._snaps) > 60:
            for h in [h for h in self._snaps if not u.IsWindow(h)]:
                del self._snaps[h]

    def _drag_start(self, hwnd):
        self._drag_close()
        if self._snappable(hwnd):
            self._drag = {"hwnd": hwnd, "rect": get_window_rect(hwnd), "zone": self._zone_of(hwnd), "top": None, "shown": None}
            self._drag_follow(self._drag)

    def _drag_follow(self, d):
        """While you drag a window by its title bar: shows where it would snap."""
        if self._drag is not d:
            return
        now, zone = get_window_rect(d["hwnd"]), None
        if now and now[:2] != d["rect"][:2] and (now[2:] == d["rect"][2:] or d["zone"] == "max"):
            at = mouse_at()
            screen, area = screen_at(*at)
            zone = edge_zone(*at, screen)
            if zone and zone != d["shown"]:
                if not d["top"]:
                    d["top"] = t = tk.Toplevel(self.root, bg=self.P["fg"])
                    t.overrideredirect(True)
                    t.attributes("-alpha", 0.22, "-topmost", True)
                    no_activate(t)
                x, y, w, h = zone_rect(zone, area)
                d["top"].geometry(f"{w}x{h}+{x}+{y}")
                d["top"].deiconify()
        if d["top"] and not zone and d["shown"]:
            d["top"].withdraw()
        d["shown"] = zone
        self.root.after(30, self._drag_follow, d)

    def _drag_end(self, hwnd):
        d = self._drag
        if d and d["hwnd"] == hwnd:
            at = mouse_at()
            self._drag_close()
            self.root.after(80, self._drag_drop, d, edge_zone(*at, screen_at(*at)[0]), at)

    def _drag_drop(self, d, zone, at):
        import ctypes
        u, hwnd, start, now = ctypes.windll.user32, d["hwnd"], d["rect"], get_window_rect(d["hwnd"])
        if not now or now == start or u.IsZoomed(hwnd):   # Windows handles the top edge by itself
            return
        back = self._snaps.get(hwnd, {}).get("back") if d["zone"] else None
        if now[2:] != start[2:]:                          # resized, or pulled out of being maximized
            if d["zone"] == "max" and zone:
                self.snap_to(hwnd, zone, free=now)
            else:
                self._snaps.pop(hwnd, None)
        elif zone:
            self.snap_to(hwnd, zone, free=back or start)
        elif back:                                        # pulled out of its zone: its own size again, under the mouse
            w, h = back[2:]
            left = now[0] if at[0] < now[0] + w else at[0] - w // 2
            u.SetWindowPos(hwnd, None, left, now[1], w, h, 0x0004 | 0x0010)
            self._snaps.pop(hwnd, None)

    def _drag_close(self):
        d, self._drag = self._drag, None
        if d and d["top"]:
            d["top"].destroy()
