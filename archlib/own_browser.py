"""ARCH · own browser: your everyday browser (logins, bookmarks and all) as a tab in ARCH's browser: part of the Arch class."""

# How each browser is told to open a new window. Others still work, just outside ARCH.
NEW_WINDOW = dict({b: ("--new-window",) for b in ("chrome", "msedge", "brave", "vivaldi", "opera", "chromium")},
                  **{b: ("-new-window", "about:newtab") for b in ("firefox", "librewolf", "waterfox", "zen")},
                  duckduckgo=("-OpenNewWindow",))
BROWSER_NAMES = {"msedge": "Edge", "duckduckgo": "DuckDuckGo", "librewolf": "LibreWolf"}


def default_browser():
    """Your default browser in Windows: {"name", "stem", "exe", "new"}, or None if ARCH can't work with it."""
    if not IS_WIN:
        return None
    import winreg

    def read(root, path, value=""):
        try:
            with winreg.OpenKey(root, path) as k:
                return winreg.QueryValueEx(k, value)[0]
        except OSError:
            return ""
    prog = read(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice", "ProgId")
    if not prog:
        return None
    inside = read(winreg.HKEY_CLASSES_ROOT, prog + r"\Shell\open", "PackageRelativeExecutable")
    if inside:                                            # a Store app: started through its alias
        exe = os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WindowsApps" + "\\" + ntpath.basename(inside))
    else:
        exe = command_exe(os.path.expandvars(read(winreg.HKEY_CLASSES_ROOT, prog + r"\shell\open\command")))
    stem = re.sub(r"\.exe$", "", ntpath.basename(exe), flags=re.I).lower()
    if stem not in NEW_WINDOW or not os.path.lexists(exe):
        return None
    return {"name": BROWSER_NAMES.get(stem, stem.title()), "stem": stem, "exe": exe, "new": NEW_WINDOW[stem]}


def page_title(title, name):
    """'GitHub - DuckDuckGo' -> 'GitHub'"""
    return re.sub(rf"\s+[-–—]\s+(Mozilla |Google |Microsoft\W* )?{re.escape(name)}$", "", title, flags=re.I) or name


def set_owner(hwnd, owner):
    """Owned by ARCH: stays above ARCH, but not above other apps. 0 makes it an ordinary window again."""
    import ctypes
    from ctypes import wintypes
    u = ctypes.WinDLL("user32")
    put = getattr(u, "SetWindowLongPtrW", None) or u.SetWindowLongW
    put.argtypes, put.restype = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t], ctypes.c_ssize_t
    put(hwnd, -8, owner)                                  # GWLP_HWNDPARENT


def without_shadow(hwnd, rect):
    """Windows counts an invisible border as part of a window. Grow rect so the part you see fills it."""
    import ctypes
    from ctypes import wintypes
    seen, full = wintypes.RECT(), get_window_rect(hwnd)
    if not full or ctypes.windll.dwmapi.DwmGetWindowAttribute(wintypes.HWND(hwnd), 9, ctypes.byref(seen), ctypes.sizeof(seen)):
        return rect                                       # DWMWA_EXTENDED_FRAME_BOUNDS
    fx, fy, fw, fh = full
    left, top, right, bottom = seen.left - fx, seen.top - fy, fx + fw - seen.right, fy + fh - seen.bottom
    if not all(0 <= m <= 24 for m in (left, top, right, bottom)):
        return rect
    x, y, w, h = rect
    return x - left, y - top, w + left + right, h + top + bottom


class _OwnBrowserMixin:
    def _own_on(self):
        """Websites go to your own browser. Focus mode can't block sites there, so it uses ARCH's."""
        return bool(IS_WIN and psutil and self.cfg.get("web_browser") == "own" and not self.focus and self.player_backend())

    def _own_takes(self, url):
        return bool(url and re.match(r"https?://", url, re.I) and not url.startswith("http://127.0.0.1") and self._own_on())

    def _own_tab(self):
        return next((t for t in self.browser["tabs"] if t.get("own")), None) if self.browser else None

    def _own_active(self):
        return bool(self.browser and self.browser["active"] == "own")

    def _arch_tab(self):
        """Leaves your browser's tab for one of ARCH's own pages."""
        if self._own_active():
            self.browser_switch(next(t["id"] for t in self.browser["tabs"] if not t.get("own")))

    def open_web(self):
        """The browser, without a page in mind."""
        if not (self._own_on() and self.own_open()):
            self.open_browser()

    def open_home(self):
        self._arch_tab()
        self.open_browser()

    def set_web_browser(self, own):
        self.cfg["web_browser"] = "own" if own else "arch"
        self.save()

    def own_open(self, url=None, count=True):
        """Shows your own browser as a tab in ARCH, at url if given. False if that can't work here."""
        info = default_browser()
        if not info:
            return False
        if not self.browser or self.browser["proc"].poll() is not None:
            self._browser_overlay()
            self._spawn_browser(self._hub_url("/home"), self.player_backend(), count)
            if not self.browser:
                return False
        self._browser_overlay()
        br, tab = self.browser, self._own_tab()
        br["visible"] = True
        if tab:
            if url:
                tab["pending"].append(url)
            self.browser_switch("own")
            self._position_browser()
            if tab["hwnd"]:
                self._own_send(tab)
            return True
        tab = {"id": "own", "own": True, "info": info, "url": "", "page_title": info["name"], "hwnd": None, "framed": False,
               "pending": [url] if url else []}
        before = {w["hwnd"] for w in list_windows()}
        try:
            subprocess.Popen([info["exe"], *info["new"]], creationflags=NO_WINDOW)
        except OSError:
            self._log_error()
            return False
        br["tabs"].append(tab)
        self.browser_switch("own")
        self._own_find(br, tab, before, time.time() + 25)
        return True

    def _own_find(self, br, tab, before, until):
        """Waits for the new window, then moves it into ARCH."""
        if self._quitting or self.browser is not br or tab not in br["tabs"]:
            return
        new = [w["hwnd"] for w in list_windows() if w["app"].lower() == tab["info"]["stem"] and w["hwnd"] not in before]
        if not new:
            if time.time() < until:
                self.root.after(150, self._own_find, br, tab, before, until)
                return
            self.line(f"{tab['info']['name']} didn't open a window for ARCH, so it opens on its own this time.", "err")
            self._own_drop(br, tab)
            for url in tab["pending"]:
                open_target(url)
            return
        fg = foreground_window()
        tab["hwnd"] = fg if fg in new else new[0]
        try:
            set_owner(tab["hwnd"], self._own_hwnd())
        except Exception:
            self._log_error()
        if self._own_active():
            self._br_sync()
            self._position_browser()
        else:
            self._hide_hwnd(tab["hwnd"])
        self._draw_browser_bar()
        self._own_send(tab)
        self.root.after(700, self._own_tick, br, tab)

    def _own_send(self, tab):
        """Addresses go to the window you used last, so bring ARCH's one forward first."""
        if tab["hwnd"]:
            focus_window(tab["hwnd"])

        def go():
            urls, tab["pending"] = tab["pending"], []
            for url in urls:
                try:
                    subprocess.Popen([tab["info"]["exe"], url], creationflags=NO_WINDOW)
                except OSError as e:
                    self.line(f"Couldn't open it: {e}", "err")
        if tab["pending"]:
            self.root.after(400, go)

    def _own_tick(self, br, tab):
        """Follows what you do in your browser's window: its title, and its own minimize, maximize and close buttons."""
        if self._quitting or not tab["hwnd"]:
            return
        if self.browser is not br:                        # ARCH's browser ended; yours stays open
            self._own_release(tab)
            return
        try:
            import ctypes
            u, hwnd = ctypes.windll.user32, tab["hwnd"]
            if not u.IsWindow(hwnd):
                tab["hwnd"] = None
                self._own_drop(br, tab)
                return
            buf = ctypes.create_unicode_buffer(400)
            u.GetWindowTextW(hwnd, buf, 400)
            title = page_title(buf.value, tab["info"]["name"])
            if title != tab["page_title"]:
                tab["page_title"] = title
                if self._own_active():
                    self._br_sync()
                self._draw_browser_bar()
            if self._own_active():
                for other in br["tabs"]:                  # ARCH's page can show itself late, after it was hidden
                    if other is not tab and other.get("hwnd") and u.IsWindowVisible(other["hwnd"]):
                        self._hide_hwnd(other["hwnd"])
            pressed = u.GetAsyncKeyState(1) & 0x8000
            if self._own_active() and br["visible"] and not pressed and br.get("layout") != "window":
                if u.IsIconic(hwnd):
                    if self.overlay and self.overlay.get("kind") == "browser":
                        self.close_overlay()
                elif not self._own_whole_screen(hwnd):
                    if u.IsZoomed(hwnd):
                        self.browser_fullscreen()
                    elif get_window_rect(hwnd) != self._own_spot(hwnd, br["layout"]):
                        self._position_browser()
        except Exception:
            self._log_error()
        self.root.after(700, self._own_tick, br, tab)

    def _own_whole_screen(self, hwnd):
        """A video playing fullscreen: no frame, or exactly the size of the screen. Leave it alone then."""
        import ctypes
        frame = ctypes.windll.user32.GetWindowLongW(hwnd, -16) & 0x00040000                     # WS_THICKFRAME
        return not frame or tuple(get_window_rect(hwnd) or ()) == tuple(monitor_rect(hwnd) or (0,))

    def _own_spot(self, hwnd, layout):
        return without_shadow(hwnd, (monitor_rect(hwnd) if layout == "full" else None) or self._browser_rect())

    def _own_place(self, br):
        """Puts your browser's window where its tab belongs, without taking the keyboard from you."""
        import ctypes
        u, hwnd, layout = ctypes.windll.user32, br["hwnd"], br.get("layout", "fit")
        if layout == "window":
            rect = tuple(self.cfg.get("browser_win_rect") or self._emb_default_rect(hwnd))
        else:
            if u.IsIconic(hwnd) or u.IsZoomed(hwnd):
                u.ShowWindow(hwnd, 9)                     # SW_RESTORE
            rect = self._own_spot(hwnd, layout)
        behind = SHELL_MODE and not self._shell_front     # as the desktop, stay behind your apps
        u.SetWindowPos(hwnd, 0, *rect, 0x0010 | 0x0040 | (0x0004 if behind else 0))             # no activate, show, keep order

    def _own_close(self, tab):
        """Asks your browser to close its window, as its own close button would."""
        if tab["hwnd"]:
            window_action(tab["hwnd"], "close")
        else:
            self._own_drop(self.browser, tab)

    def _own_drop(self, br, tab):
        """The window is gone: take its tab away and go back to ARCH's page."""
        if self.browser is not br or tab not in br["tabs"]:
            return
        was = self._own_active()
        br["tabs"].remove(tab)
        if was:
            br["active"], br["framed"] = "", False
            self.browser_switch(br["tabs"][-1]["id"])
        self._draw_browser_bar()

    def _own_release(self, tab=None):
        """Lets go of your browser's window, so it lives on as an ordinary window."""
        tab = tab or self._own_tab()
        hwnd = tab and tab["hwnd"]
        if not hwnd:
            return
        tab["hwnd"] = None
        try:
            import ctypes
            set_owner(hwnd, 0)
            ctypes.windll.user32.ShowWindow(hwnd, 8)      # SW_SHOWNA
        except Exception:
            self._log_error()
