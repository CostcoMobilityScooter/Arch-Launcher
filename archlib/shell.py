"""ARCH · shell features: windows, taskbar strip, media, power, events, files: part of the Arch class (see archlib/main.py)."""


class _ShellMixin:
    # ══════════════════════════════════════════════════════════════════════════
    # Shell features: windows, taskbar strip, media, power, events, files
    # ══════════════════════════════════════════════════════════════════════════

    def _need_windows(self):
        if not IS_WIN:
            self.line("That's a Windows feature.", "dim")
        return IS_WIN

    def _windows(self):
        try:
            return list_windows(exclude_pid=os.getpid())
        except Exception:
            self._log_error()
            return []

    def _pick_window(self, query, wins):
        if query.isdigit():
            i = int(query) - 1
            if 0 <= i < len(self.last_results) and isinstance(self.last_results[i], dict) \
                    and self.last_results[i].get("kind") == "win":
                h = self.last_results[i]["hwnd"]
                return next((w for w in wins if w["hwnd"] == h), None)
            return wins[i] if 0 <= i < len(wins) else None
        labels = {f"{w['app']} {w['title']}": w for w in wins}
        best = fuzzy_match(query, labels, 1)
        return labels[best[0]] if best else None

    # ── windows ──

    @command("win", "list, switch to, or manage open windows", "win [name|n] | win close|min|max <name|n>",
             group="System", aliases=("windows",),
             complete=lambda a, h: ["close", "min", "max"] + sorted({w["app"] for w in a._strip_wins}))
    def c_win(self, arg):
        if not self._need_windows():
            return
        wins = self._windows()
        sub, _, rest = arg.partition(" ")
        if sub in ("close", "min", "max") and rest.strip():
            w = self._pick_window(rest.strip(), wins)
            if not w:
                self.line(f"No window like {rest.strip()}.", "err")
                return
            window_action(w["hwnd"], sub)
            self.line({"close": "Asked to close", "min": "Minimized", "max": "Maximized"}[sub] + f": {w['app']} — {w['title'][:60]}", "good")
            self.root.after(400, self._refresh_strip)
            return
        if arg:
            w = self._pick_window(arg, wins)
            if not w:
                self.line(f"No window like {arg}.", "err")
                return
            focus_window(w["hwnd"])
            self.ui_sound.play("show")
            self.line(f"→ {w['app']} — {w['title'][:70]}", "good")
            return
        if not wins:
            self.line("No other windows open.", "dim")
            return
        self.last_results = [{"kind": "win", "hwnd": w["hwnd"]} for w in wins]
        for i, w in enumerate(wins, 1):
            self.w(f"  {i:>2}  ", "dim")
            self.w(f"{w['app'][:16]:<18}", "info")
            self.w(w["title"][:70], "dim" if w["min"] else None)
            self.w("   (minimized)\n" if w["min"] else "\n", "dim")
        self.line("win <name> switches · go <n> · win close <n> · or click the strip at the bottom", "dim")

    # ── taskbar strip ──

    def _refresh_strip(self):
        if not IS_WIN or not self.cfg.get("taskbar", True) or not self.strip.winfo_ismapped():
            return
        self._strip_wins = self._strip_order(self._windows())
        if SHELL_MODE:
            self._shell_tidy_minimized([w["hwnd"] for w in self._strip_wins])
        try:
            self._strip_fg = foreground_window()
        except Exception:
            self._strip_fg = None
        self._draw_strip()

    def _draw_strip(self):
        c, P = self.strip, self.P
        c.delete("all")
        W = max(c.winfo_width(), 300)
        x, y0, y1 = 10, 4, 24
        self._strip_hits = []
        c.create_rectangle(x, y0, x + 34, y1, fill=P["fg"], outline=P["fg"])
        c.create_text(x + 17, (y0 + y1) / 2, text="◈", font=self.f_small, fill=P["bg"])
        x += 44
        self._strip_apps = []
        for w in [w for w in self.app_wins.values() if w.alive and w.spec.get("min")]:
            label = f"{w.app.glyph} {w.app.name}"
            tw = self.f_small.measure(label) + 18
            c.create_rectangle(x, y0, x + tw, y1, fill=mix_color(P["bar"], P["fg"], 0.1), outline=P["dim"], dash=(2, 2))
            c.create_text(x + tw / 2, (y0 + y1) / 2, text=label, font=self.f_small, fill=P["info"])
            self._strip_apps.append((x, x + tw, w))
            x += tw + 6
        if self._strip_apps:
            c.create_line(x + 2, y0, x + 2, y1, fill=P["dim"])
            x += 10
        shown = 0
        for w in self._strip_wins:
            label = w["app"] if w["app"] != "?" else w["title"][:14]
            icon = self._app_icon(w["pid"])
            tw = self.f_small.measure(label) + 18 + (20 if icon else 0)
            if x + tw > W - 260:
                break
            active = w["hwnd"] == self._strip_fg
            hover = w["hwnd"] == self._strip_hover
            fill = P["fg"] if active else (mix_color(P["bar"], P["fg"], 0.18) if hover else P["bar"])
            c.create_rectangle(x, y0, x + tw, y1, fill=fill, outline=P["fg"] if hover or active else P["dim"])
            if icon:
                c.create_image(x + 16, (y0 + y1) / 2, image=icon)
            c.create_text(x + tw / 2 + (10 if icon else 0), (y0 + y1) / 2, text=label, font=self.f_small,
                          fill=P["bg"] if active else (P["dim"] if w["min"] else P["fg"]))
            self._strip_hits.append((x, x + tw, w))
            x += tw + 6
            shown += 1
        self._strip_bg = None
        if self._bg_apps:
            label = f"{len(self._bg_apps)} in the background"
            tw = self.f_small.measure(label) + 18
            c.create_rectangle(x, y0, x + tw, y1, fill=P["bar"], outline=P["dim"], dash=(2, 2))
            c.create_text(x + tw / 2, (y0 + y1) / 2, text=label, font=self.f_small, fill=P["info"])
            self._strip_bg = (x, x + tw)
            x += tw + 6
        extra = len(self._strip_wins) - shown
        if extra > 0:
            c.create_text(x + 4, (y0 + y1) / 2, text=f"+{extra}", anchor="w", font=self.f_small, fill=P["dim"])
        hw = next((w for w in self._strip_wins if w["hwnd"] == self._strip_hover), None)
        right = hw["title"][:60] if hw else f"{len(self._strip_wins)} window{'s' if len(self._strip_wins) != 1 else ''}"
        c.create_text(W - 12, (y0 + y1) / 2, text=right, anchor="e", font=self.f_small, fill=P["dim"])

    def _strip_at(self, x):
        return next((w for a, b, w in self._strip_hits if a <= x <= b), None)

    def _strip_click(self, ev, action="focus"):
        if ev.x <= 44 and action == "focus":
            self.open_start()
            return
        for a, b, w in getattr(self, "_strip_apps", []):
            if a <= ev.x <= b:
                if action != "menu":
                    w.close() if action == "close" else w.restore()
                return
        bg = getattr(self, "_strip_bg", None)
        if bg and bg[0] <= ev.x <= bg[1] and action == "focus":
            self._background_menu(ev)
            return
        w = self._strip_at(ev.x)
        if not w:
            return
        if action == "menu":
            self._window_menu(ev, w)
        elif action == "close":
            window_action(w["hwnd"], "close")
            self.root.after(400, self._refresh_strip)
        elif w["hwnd"] == self._strip_fg and not w["min"]:
            window_action(w["hwnd"], "min")                    # clicking the active window minimizes it
            self.root.after(150, self._refresh_strip)
        else:
            focus_window(w["hwnd"])
            self.root.after(150, self._refresh_strip)

    def _strip_motion(self, ev):
        w = self._strip_at(ev.x)
        h = w["hwnd"] if w else None
        if h != self._strip_hover:
            self._strip_hover = h
            self._draw_strip()

    @command("taskbar", "the strip of open windows along the bottom", "taskbar on|off", group="Look & feel")
    def c_taskbar(self, arg):
        if arg in ("on", "off"):
            self.cfg["taskbar"] = arg == "on"
            self.save()
            self._apply_strip()
        self.kv("taskbar", "on" if self.cfg.get("taskbar", True) else "off")

    def _apply_strip(self):
        if IS_WIN and self.cfg.get("taskbar", True):
            self.strip.grid(row=3, column=0, sticky="ew")
            self.root.after(100, self._refresh_strip)
        else:
            self.strip.grid_remove()

    # ── volume and media ──

    @command("vol", "system volume", "vol <0-100> | vol up|down [steps] | vol mute", group="System",
             aliases=("volume",), complete=lambda a, h: ["up", "down", "mute"])
    def c_vol(self, arg):
        if not self._need_windows():
            return
        parts = arg.split()
        now = get_system_volume()
        if not parts:
            if now:
                self.kv("volume", f"{now[0]}%{'  (muted)' if now[1] else ''}")
            self.line("vol 40 · vol up · vol down 5 · mute · quick settings: F2", "dim")
            return
        if parts[0].isdigit() and now and set_system_volume(level=int(parts[0])):    # exact, straight away
            self.line(f"Volume set to {max(0, min(100, int(parts[0])))}%.", "good")
            return
        if parts[0] in ("up", "down"):
            n = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 5
            press_key(VK_VOL_UP if parts[0] == "up" else VK_VOL_DOWN, max(1, min(50, n)))
            self.line(f"Volume {parts[0]} {n * 2}%.", "good")
        elif parts[0] == "mute":
            press_key(VK_MUTE)
            self.line("Mute toggled.", "good")
        elif parts[0].isdigit():
            level = max(0, min(100, int(parts[0])))
            press_key(VK_VOL_DOWN, 50)                 # each key press is 2%: go to zero, then climb
            press_key(VK_VOL_UP, level // 2)
            self.line(f"Volume set to {level // 2 * 2}%.", "good")
        else:
            self.line(COMMANDS["vol"].usage, "err")

    @command("mute", "toggle system mute", group="System")
    def c_mute(self, arg):
        if self._need_windows():
            press_key(VK_MUTE)
            self.line("Mute toggled.", "good")

    def _media(self, action, label):
        if not self._need_windows():
            return
        press_key(VK_MEDIA[action])
        self.line(label, "good")
        self.root.after(700, self._poll_np)

    @command("pause", "play/pause whatever's playing (YouTube, Spotify, ...)", group="System", aliases=("pp",))
    def c_pause(self, arg):
        if self.player:
            self.player_cmd("toggle")
            self.line("⏯", "good")
        else:
            self._media("playpause", "⏯ play/pause")

    @command("next", "next track (or next video in ARCH's player)", group="System")
    def c_next(self, arg):
        if self.player:
            self.player_step(1)
        else:
            self._media("next", "⏭ next")

    @command("prev", "previous track (or previous video in ARCH's player)", group="System")
    def c_prev(self, arg):
        if self.player:
            self.player_step(-1)
        else:
            self._media("prev", "⏮ previous")

    @command("np", "now playing (title, artist, progress)", group="System", aliases=("nowplaying",))
    def c_np(self, arg):
        if not self._need_windows():
            return

        def work():
            info = now_playing()
            self.call(self._np_show, info)
        self.job("np", work)

    def _np_show(self, info):
        if info is None:
            self.line("Now-playing info needs an optional add-on:", "dim")
            self.line("pip install winrt-runtime winrt-Windows.Media.Control winrt-Windows.Foundation", "info")
            self.line("(play/pause, next, prev and vol work without it)", "dim")
            return
        if not info or not info.get("title"):
            self.line("Nothing is playing.", "dim")
            return
        self.w("  ♪ ", "dim")
        self.w(info["title"], "bold")
        self.w(f"  —  {info['artist']}\n" if info.get("artist") else "\n", "info")
        if info.get("end"):
            pos, end = info.get("pos", 0), info["end"]
            self.w(f"  {fmt_secs(pos)} ", "dim")
            self.w(meter(pos / end if end else 0, 30), "info")
            self.w(f" {fmt_secs(end)}\n", "dim")
        app = re.sub(r"[!_.].*$", "", info.get("app", "")).replace("Microsoft", "").strip()
        self.line(f"{'playing' if info.get('playing') else 'paused'} in {app or 'an app'}  ·  pause · next · prev", "dim")

    def _poll_np(self):
        """Keeps the top bar's ♪ ticker current (only when the optional add-on is installed)."""
        if not IS_WIN or self._np_available is False or self._np_busy:
            return
        self._np_busy = True

        def work():
            info = now_playing()
            self.call(self._np_store, info)
        threading.Thread(target=work, daemon=True).start()

    def _np_store(self, info):
        self._np_busy = False
        if info is None:
            self._np_available = False
            return
        self._np_available = True
        self.np_info = info if info and info.get("playing") and info.get("title") else None
        self._refresh_status()
        title = self.np_info["title"] if self.np_info else None
        if title and title != self._np_last_title and self._np_last_title is not None and self.cfg.get("toast_music", True):
            self.toast("Now playing", f"{title} — {self.np_info.get('artist', '')}".strip(" —"), "♪")
        if title:
            self._np_last_title = title
        elif self._np_last_title is None:
            self._np_last_title = ""

    # ── power ──

    POWER = [("lockpc", "lock Windows"), ("sleep", "sleep"), ("hibernate", "hibernate"),
             ("restart", "restart"), ("shutdown", "shut down"), ("signout", "sign out")]

    def _power(self, action):
        if not self._need_windows():
            return

        def do():
            import ctypes
            self.event(f"power: {action}", "power")
            self.save()
            if action == "lockpc":
                ctypes.windll.user32.LockWorkStation()
            elif action in ("sleep", "hibernate"):
                ctypes.windll.powrprof.SetSuspendState(action == "hibernate", False, False)
            else:
                flag = {"restart": "/r", "shutdown": "/s", "signout": "/l"}[action]
                subprocess.Popen(["shutdown", flag] + ([] if flag == "/l" else ["/t", "0"]), creationflags=NO_WINDOW)
        if action == "lockpc":
            do()
        else:
            label = dict(self.POWER)[action]
            self.confirm(f"{label[0].upper() + label[1:]} now?", do)

    @command("power", "power menu: lock, sleep, restart, shut down, sign out", group="System")
    def c_power(self, arg):
        if not self._need_windows():
            return
        for i, (key, label) in enumerate(self.POWER, 1):
            self.w(f"  {i}  ", "dim")
            self.w(f"{label}\n", "info")

        def pick(v):
            v = v.strip().lower()
            choice = self.POWER[int(v) - 1][0] if v.isdigit() and 1 <= int(v) <= len(self.POWER) else \
                next((k for k, l in self.POWER if v in (k, l)), None)
            if choice:
                self._power(choice)
            else:
                self.line("Cancelled.", "dim")
        self.ask("power option: ", pick)

    @command("lockpc", "lock Windows (not just ARCH)", group="System")
    def c_lockpc(self, arg):
        self._power("lockpc")

    @command("sleep", "put the PC to sleep (asks first)", group="System")
    def c_sleep(self, arg):
        self._power("sleep")

    @command("restart", "restart the PC (asks first)", group="System", aliases=("reboot",))
    def c_restart(self, arg):
        self._power("restart")

    @command("shutdown", "shut down the PC (asks first)", group="System", aliases=("poweroff",))
    def c_shutdown(self, arg):
        self._power("shutdown")

    @command("signout", "sign out of Windows (asks first)", group="System", aliases=("logoff",))
    def c_signout(self, arg):
        self._power("signout")

    # ── events (ARCH's notification log) ──

    def event(self, text, kind="info"):
        ev = {"t": dt.datetime.now().strftime("%Y-%m-%d %H:%M"), "text": text, "kind": kind}
        log = self.cfg.setdefault("events", [])
        log.append(ev)
        del log[:-100]
        self.unread_events += 1
        self._refresh_status()
        if kind in ("job", "cron", "update", "remote", "info"):
            icons = {"job": "✓", "cron": "↻", "update": "↑", "remote": "☎", "info": "◈"}
            self.toast({"job": "Finished", "cron": "Scheduled command", "update": "Update available",
                        "remote": "Phone remote", "info": "ARCH"}[kind], text, icons[kind])

    @command("events", "everything ARCH told you about: alarms, finished jobs, cron runs", "events [clear]",
             group="Console", aliases=("notifs",))
    def c_events(self, arg):
        log = self.cfg.get("events", [])
        if arg == "clear":
            self.cfg["events"] = []
            self.unread_events = 0
            self.save()
            self.line("Events cleared.", "good")
            self._refresh_status()
            return
        if not log:
            self.line("No events yet.", "dim")
        icons = {"alarm": "⏲", "job": "✓", "cron": "↻", "update": "↑", "remote": "📱", "power": "⏻"}
        start = len(log) - self.unread_events
        for i, ev in enumerate(log[-30:], max(0, len(log) - 30)):
            self.w(f"  {ev['t']}  ", "dim")
            self.w(f"{icons.get(ev['kind'], '·')} ", "info")
            self.w(f"{ev['text']}\n", "bold" if i >= start else None)
        self.unread_events = 0
        self._refresh_status()

    # ── file browser ──

    TEXT_EXT = {".txt", ".md", ".py", ".json", ".csv", ".log", ".ini", ".cfg", ".yaml", ".yml", ".xml", ".html",
                ".css", ".js", ".ts", ".bat", ".ps1", ".sh", ".c", ".cpp", ".h", ".java", ".cs", ".go", ".rs", ".toml"}

    @command("files", "keyboard file browser with preview", "files [path]", group="Files", aliases=("fm",))
    def c_files(self, arg):
        start = expand_path(arg) if arg else None
        if start and not os.path.isdir(start):
            self.line(f"No folder at {start}", "err")
            return
        self.files_browser(start)

    def _places(self):
        home = os.path.expanduser("~")
        out = [{"name": n, "path": os.path.join(home, n) if n != "Home" else home, "isdir": True, "place": True}
               for n in ("Home", "Desktop", "Documents", "Downloads", "Pictures", "Music", "Videos")]
        out = [e for e in out if os.path.isdir(e["path"])]
        drives = []
        if psutil:
            try:
                drives = [p.mountpoint for p in psutil.disk_partitions(all=False)]
            except Exception:
                pass
        elif IS_WIN:
            drives = [f"{d}:\\" for d in "CDEFGHIJ" if os.path.exists(f"{d}:\\")]
        for d in drives:
            label = d
            if psutil:
                try:
                    label = f"{d}   {fmt_bytes(psutil.disk_usage(d).free)} free"
                except Exception:
                    pass
            out.append({"name": label, "path": d, "isdir": True, "place": True})
        return out

    def files_browser(self, start=None):
        P = self.P
        c = tk.Canvas(self.body, bg=P["bg"], highlightthickness=0)
        ov = self.open_overlay("files", c)
        lh = self.f_main.metrics("linespace") + 4
        st = {"path": None, "entries": [], "sel": 0, "top": 0, "filter": "", "hidden": False, "msg": "",
              "preview_for": None, "preview": []}

        def is_hidden(e):
            if e.name.startswith("."):
                return True
            try:
                return bool(getattr(e.stat(follow_symlinks=False), "st_file_attributes", 0) & 2)
            except OSError:
                return False

        def load(path, select=None):
            if path is None:
                entries = self._places()
            else:
                try:
                    items = list(os.scandir(path))
                except OSError as ex:
                    st["msg"] = f"can't open: {ex.strerror}"
                    self.ui_sound.play("error")
                    draw()
                    return
                entries = []
                for e in items[:5000]:
                    if not st["hidden"] and is_hidden(e):
                        continue
                    try:
                        isdir = e.is_dir()
                        stt = e.stat() if not isdir else None
                    except OSError:
                        isdir, stt = False, None
                    entries.append({"name": e.name, "path": e.path, "isdir": isdir,
                                    "size": stt.st_size if stt else None, "mtime": stt.st_mtime if stt else None})
                entries.sort(key=lambda x: (not x["isdir"], x["name"].lower()))
            st.update(path=path, entries=entries, filter="", sel=0, top=0, msg="")
            if select:
                for i, e in enumerate(entries):
                    if e["path"].rstrip("\\/") == select.rstrip("\\/"):
                        st["sel"] = i
            draw()

        def shown():
            f = st["filter"].lower()
            return [e for e in st["entries"] if f in e["name"].lower()] if f else st["entries"]

        def preview(e):
            if st["preview_for"] == e["path"]:
                return st["preview"]
            lines = []
            try:
                if e["isdir"]:
                    try:
                        n = sum(1 for _ in zip(os.scandir(e["path"]), range(2000)))
                        lines = [f"folder · {n}{'+' if n >= 2000 else ''} items"]
                    except OSError as ex:
                        lines = [f"folder · {ex.strerror}"]
                else:
                    stt = os.stat(e["path"])
                    ext = os.path.splitext(e["name"])[1].lower()
                    lines = [f"{ext[1:].upper() or 'file'} · {fmt_bytes(stt.st_size)}",
                             "modified " + dt.datetime.fromtimestamp(stt.st_mtime).strftime("%Y-%m-%d %H:%M"), ""]
                    if ext in self.TEXT_EXT and stt.st_size < 2_000_000:
                        with open(e["path"], "rb") as fh:
                            data = fh.read(4096)
                        if b"\x00" not in data:
                            lines += data.decode("utf-8", "replace").splitlines()[:30]
            except OSError as ex:
                lines = [ex.strerror or "can't read"]
            st["preview_for"], st["preview"] = e["path"], lines
            return lines

        def draw():
            if self.overlay is not ov:
                return
            c.delete("all")
            W, H = max(c.winfo_width(), 600), max(c.winfo_height(), 400)
            x0, top = 30, 20
            title = st["path"] or "This PC"
            c.create_text(x0, top, text=title, anchor="nw", font=self.f_bold, fill=P["fg"])
            if st["filter"]:
                c.create_text(W - 30, top, text=f"filter: {st['filter']}█", anchor="ne", font=self.f_main, fill=P["info"])
            c.create_line(x0, top + lh * 1.4, W - 30, top + lh * 1.4, fill=P["dim"])
            items = shown()
            list_w = int(W * 0.56)
            rows = max(3, int((H - top - lh * 4) // lh))
            sel = st["sel"] = max(0, min(st["sel"], len(items) - 1)) if items else 0
            if sel < st["top"]:
                st["top"] = sel
            elif sel >= st["top"] + rows:
                st["top"] = sel - rows + 1
            y = top + lh * 2
            cw = self.f_main.measure("0")
            max_chars = max(10, (list_w - 140) // max(cw, 1))
            for i in range(st["top"], min(len(items), st["top"] + rows)):
                e = items[i]
                is_sel = i == sel
                if is_sel:
                    c.create_rectangle(x0 - 6, y - 1, x0 + list_w, y + lh - 3, fill=P["fg"], outline="")
                name = ("▸ " if e["isdir"] else "  ") + e["name"]
                c.create_text(x0, y, text=name[:max_chars], anchor="nw", font=self.f_main,
                              fill=P["bg"] if is_sel else (P["info"] if e["isdir"] else P["fg"]))
                right = "" if e["isdir"] else (fmt_bytes(e["size"]) if e.get("size") is not None else "")
                c.create_text(x0 + list_w - 8, y, text=right, anchor="ne", font=self.f_main,
                              fill=P["bg"] if is_sel else P["dim"])
                y += lh
            if not items:
                c.create_text(x0, y, text="(empty)" if not st["filter"] else "(nothing matches)", anchor="nw",
                              font=self.f_main, fill=P["dim"])
            # preview pane
            px = x0 + list_w + 30
            c.create_line(px - 15, top + lh * 2, px - 15, H - lh * 2, fill=P["dim"])
            if items:
                e = items[sel]
                c.create_text(px, top + lh * 2, text=e["name"][:40], anchor="nw", font=self.f_bold, fill=P["fg"])
                py = top + lh * 3.3
                pchars = max(10, (W - px - 30) // max(cw, 1))
                for ln in (preview(e) if not e.get("place") else ["shortcut to " + e["path"]]):
                    if py > H - lh * 2.5:
                        break
                    c.create_text(px, py, text=ln.replace("\t", "    ")[:pchars], anchor="nw", font=self.f_small,
                                  fill=P["dim"] if not ln.startswith(("folder", "modified")) else P["info"])
                    py += self.f_small.metrics("linespace") + 2
            hint = st["msg"] or (f"{len(items)} item{'s' if len(items) != 1 else ''}  ·  ↑↓ move  ·  enter open  ·  "
                                 "backspace up  ·  type to filter  ·  ctrl+r show in explorer  ·  ctrl+c copy path  ·  "
                                 "ctrl+h hidden  ·  esc close")
            c.create_text(x0, H - lh * 1.3, text=hint, anchor="nw", font=self.f_small, fill=P["err"] if st["msg"] else P["dim"])

        def current():
            items = shown()
            return items[st["sel"]] if items else None

        def go_up():
            p = st["path"]
            if p is None:
                return
            parent = os.path.dirname(p.rstrip("\\/")) if os.path.dirname(p.rstrip("\\/")) != p.rstrip("\\/") else None
            if parent and IS_WIN and len(parent) == 2 and parent.endswith(":"):
                parent += "\\"
            if not parent or os.path.normpath(parent) == os.path.normpath(p):
                parent = None
            self.ui_sound.play("tab")
            load(parent, select=p)

        def open_sel():
            e = current()
            if not e:
                return
            if e["isdir"]:
                self.ui_sound.play("enter")
                load(e["path"])
            else:
                self.open_file(e["path"])
                st["msg"] = f"opened {e['name']}"
                if self.overlay is ov:
                    draw()

        def key(ev):
            ks, ctrl = ev.keysym, bool(getattr(ev, "state", 0) & 4)
            n = len(shown())
            st["msg"] = ""
            if ks == "Escape":
                if st["filter"]:
                    st["filter"] = ""
                    draw()
                    return "break"
                return None
            if ctrl and ks.lower() == "r" and current():
                self._reveal(current()["path"])
            elif ctrl and ks.lower() == "c" and current():
                self.copy_to_clipboard(current()["path"])
                st["msg"] = "path copied"
            elif ctrl and ks.lower() == "h":
                st["hidden"] = not st["hidden"]
                load(st["path"])
                return "break"
            elif ks in ("Up", "Down", "Prior", "Next", "Home", "End"):
                step = {"Up": -1, "Down": 1, "Prior": -15, "Next": 15}.get(ks)
                st["sel"] = 0 if ks == "Home" else n - 1 if ks == "End" else max(0, min(n - 1, st["sel"] + step))
                self.ui_sound.play("key2")
            elif ks in ("Return", "KP_Enter", "Right"):
                open_sel()
                return "break"
            elif ks in ("BackSpace", "Left"):
                if ks == "BackSpace" and st["filter"]:
                    st["filter"] = st["filter"][:-1]
                    st["sel"] = 0
                else:
                    go_up()
                    return "break"
            elif ks == "F5":
                load(st["path"])
                return "break"
            elif ev.char and ev.char.isprintable() and not ctrl:
                st["filter"] += ev.char
                st["sel"] = 0
                self.ui_sound.play("key1")
            draw()
            return "break"

        def click(ev, double=False):
            rows_top = 20 + lh * 2
            i = st["top"] + int((ev.y - rows_top) // lh)
            if 0 <= i < len(shown()) and ev.x < max(c.winfo_width(), 600) * 0.6:
                st["sel"] = i
                if double:
                    open_sel()
                    return
                draw()

        c.bind("<KeyPress>", key)
        c.bind("<Button-1>", lambda e: (c.focus_set(), click(e)))
        c.bind("<Double-Button-1>", lambda e: click(e, True))
        c.bind("<MouseWheel>", lambda e: (st.__setitem__("sel", max(0, st["sel"] - (1 if e.delta > 0 else -1) * 3)), draw()))
        c.bind("<Configure>", lambda e: draw())
        c.focus_set()
        load(start)

    # ── desktop mode & autostart ──

    def _own_hwnd(self):
        try:
            return int(self.root.wm_frame(), 16)
        except Exception:
            return None

    def _restore_taskbar(self):
        before = self.cfg.get("taskbar_autohide_before")
        if before is None or not IS_WIN:
            return
        try:
            taskbar_autohide(bool(before))
        except Exception:
            self._log_error()
        self.cfg["taskbar_autohide_before"] = None
        self.save()

    @command("autostart", "start ARCH when you sign in to Windows", "autostart on|off", group="Look & feel")
    def c_autostart(self, arg):
        if not self._need_windows():
            return
        if arg not in ("on", "off"):
            self.kv("autostart", "on" if self.cfg.get("autostart") else "off")
            return
        if getattr(sys, "frozen", False):
            target, args = sys.executable, ""
        else:
            pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
            target, args = (pyw if os.path.exists(pyw) else sys.executable), f'"{os.path.abspath(__file__)}"'
        try:
            shell_startup_shortcut(arg == "on", target, args, BASE_DIR, os.path.join(BASE_DIR, "arch.ico"))
        except Exception as e:
            self.line(f"Couldn't change the startup shortcut: {e}", "err")
            return
        self.cfg["autostart"] = arg == "on"
        self.save()
        self.line("ARCH will start when you sign in." if arg == "on" else "ARCH won't start at sign-in anymore.", "good")
