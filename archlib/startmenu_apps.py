"""ARCH · start menu & app windows: part of the Arch class (see archlib/main.py)."""


class _StartAppsMixin:
    # ══════════════════════════════════════════════════════════════════════════
    # Start menu & app windows
    # ══════════════════════════════════════════════════════════════════════════

    def _fetch_news(self):
        self._news_at = time.time()

        def work():
            items = []
            try:
                ids = json.loads(self._http_get("https://hacker-news.firebaseio.com/v0/topstories.json", timeout=8))[:6]
                for i in ids:
                    it = json.loads(self._http_get(f"https://hacker-news.firebaseio.com/v0/item/{i}.json", timeout=8))
                    items.append((it.get("title", ""), it.get("url") or f"https://news.ycombinator.com/item?id={i}"))
            except Exception:
                pass
            self.call(lambda: setattr(self, "news_items", items or self.news_items))
        threading.Thread(target=work, daemon=True).start()

    @command("news", "top Hacker News headlines", group="Web", aliases=("hn",))
    def c_news(self, arg):
        def work():
            try:
                ids = json.loads(self._http_get("https://hacker-news.firebaseio.com/v0/topstories.json", timeout=8))[:12]
                res = []
                for i in ids:
                    it = json.loads(self._http_get(f"https://hacker-news.firebaseio.com/v0/item/{i}.json", timeout=8))
                    res.append(it)
            except Exception as e:
                self.plinel(f"Couldn't reach Hacker News: {e}", "err")
                return
            self.call(self._news_show, res)
        self.job("news", work)

    def _news_show(self, res):
        self.last_results = []
        for k, it in enumerate(res, 1):
            url = it.get("url") or f"https://news.ycombinator.com/item?id={it.get('id')}"
            self.w(f"  {k:>2}  ", "dim")
            self.w(f"{it.get('title', '')}\n", "info")
            self.w(f"      {it.get('score', 0)} points · {it.get('descendants', 0)} comments · {re.sub(r'^https?://(www\.)?', '', url).split('/')[0]}\n", "dim")
            self.last_results.append({"kind": "url", "url": url})
        self.news_items = [(it.get("title", ""), it.get("url") or f"https://news.ycombinator.com/item?id={it.get('id')}") for it in res]
        self.line("go <n> opens one", "dim")

    @command("countdown", "count down to dates", "countdown add <YYYY-MM-DD> <label> | rm <label> | list",
             group="Productivity", complete=lambda a, h: ["add", "rm", "list"])
    def c_countdown(self, arg):
        cds = self.cfg.setdefault("countdowns", [])
        sub, _, rest = arg.partition(" ")
        if sub == "add":
            m = re.match(r"(\d{4}-\d{2}-\d{2})\s+(.+)", rest.strip())
            if not m:
                self.line("Usage: countdown add 2026-12-20 winter break", "err")
                return
            try:
                dt.date.fromisoformat(m.group(1))
            except ValueError:
                self.line("That date isn't valid.", "err")
                return
            cds.append({"date": m.group(1), "label": m.group(2)})
            self.save()
            self.line(f"Counting down to {m.group(2)}.", "good")
        elif sub == "rm" and rest.strip():
            self.cfg["countdowns"] = [c_ for c_ in cds if c_["label"].lower() != rest.strip().lower()]
            self.save()
            self.line("Removed.", "good")
        else:
            today = dt.date.today()
            if not cds:
                self.line("No countdowns. countdown add 2026-12-20 winter break", "dim")
            for c_ in sorted(cds, key=lambda x: x["date"]):
                try:
                    d = (dt.date.fromisoformat(c_["date"]) - today).days
                except ValueError:
                    continue
                self.w(f"  {c_['label']:<24}", "info")
                self.w(f"{'passed' if d < 0 else 'today!' if d == 0 else f'{d} days'}  ({c_['date']})\n", "dim")

    def run_captured(self, cmd, console):
        """Runs a command with its output going to an ARCH console window."""
        self._capture = console
        try:
            if self.overlay and self.overlay.get("kind") != "sticky":
                self.close_overlay(_returning=False)
            self.execute(cmd, echo=False)
        finally:
            self._capture = None
        self.bump("commands")

    def save_windows(self):
        self.cfg["app_windows"] = self.app_windows
        self.save()

    def open_app(self, name):
        if name not in ARCH_APPS:
            self.line(f"No app called {name}. Apps: " + ", ".join(ARCH_APPS), "err")
            return
        if self.overlay and self.overlay.get("kind") != "sticky":
            self.close_overlay()
        self.root.update_idletasks()
        W, H = max(self.body.winfo_width(), 700), max(self.body.winfo_height(), 450)
        w, h = ARCH_APPS[name].size
        n = len(self.app_windows)
        spec = {"id": secrets.token_hex(4), "app": name, "w": w, "h": h,
                "x": max(20, min(W - w - 20, W - w - 60 - (n % 6) * 28)),
                "y": max(20, min(H - h - 40, 40 + (n % 6) * 28)), "min": False, "data": {}}
        self.app_windows.append(spec)
        self.app_wins[spec["id"]] = DeskWindow(self, self.body, spec)
        self.ui_sound.play("launch")
        self.save_windows()
        self.bump("apps_opened")

    def _restore_app_windows(self):
        """Reopen the app windows you had last time."""
        for spec in list(self.app_windows):
            if spec["id"] in self.app_wins:
                continue
            try:
                self.app_wins[spec["id"]] = DeskWindow(self, self.body, spec)
            except Exception:
                self._log_error()
                self.app_windows.remove(spec)
        self._desk_tabs_changed()

    def _desk_tabs_changed(self):
        """Minimized app windows show as tabs on the taskbar strip."""
        for wid in [k for k, w in self.app_wins.items() if not w.alive]:
            self.app_wins.pop(wid, None)
        if IS_WIN and self.cfg.get("taskbar", True):
            self._draw_strip()

    @command("app", "open an ARCH app in a window", "app notes|calc|music|console|monitor|clock|paint",
             group="Look & feel", complete=lambda a, h: list(ARCH_APPS))
    def c_app(self, arg):
        if not arg:
            for n, cls in ARCH_APPS.items():
                self.w(f"  {cls.glyph:>2}  ", "info")
                self.w(f"{n}\n")
            self.line("app <name> opens one on the desktop", "dim")
            return
        name = arg.split()[0].lower()
        name = {"calculator": "calc", "term": "console", "terminal": "console", "sysmon": "monitor"}.get(name, name)
        hidden = next((w for w in self.app_wins.values() if w.spec["app"] == name and w.spec.get("min")), None)
        if hidden and not arg.split()[1:] == ["new"]:
            hidden.restore()
            return
        self.open_app(name)

    @command("term", "a console in a window", group="Look & feel")
    def c_term(self, arg):
        self.open_app("console")

    @command("monitor", "live system monitor in a window", group="System")
    def c_monitor(self, arg):
        self.open_app("monitor")

    @command("paint", "a little sketchpad in a window", group="Productivity")
    def c_paint(self, arg):
        self.open_app("paint")

    @command("music", "music controls in a window", group="System")
    def c_music(self, arg):
        self.open_app("music")

    @command("clock", "clock and world times in a window", group="Productivity")
    def c_clock(self, arg):
        self.open_app("clock")

    def bump(self, stat, n=1):
        """Counts things you do (for achievements)."""
        st = self.cfg.setdefault("stats", {})
        st[stat] = st.get(stat, 0) + n
        if 2 <= dt.datetime.now().hour < 5:
            st["night"] = st.get("night", 0) + 1
        self.check_achievements()

    def _icons_ready(self):
        ov = self.overlay
        if ov and ov.get("kind") == "start" and ov.get("redraw_icons"):
            ov["redraw_icons"]()

    def toast(self, title, body="", icon="◈", click=None):
        """A small card that slides in at the bottom-right, stays a few seconds, then slides away."""
        if not self.cfg.get("toasts", True) or self.locked or self.root.state() == "withdrawn":
            return
        if self.focus and icon not in ("◎", "⏰", "★"):           # focus mode keeps things quiet
            return
        if icon != "⏰" and self._quiet_gaming():                 # mid-game: hold it until the game closes
            held = self.__dict__.setdefault("_held_toasts", [])
            held.append((title, body, icon))
            del held[:-20]
            return
        self.speak(f"{title}. {body}")
        P = self.P
        w, h = 340, 66
        card = tk.Canvas(self.body, width=w, height=h, bg=P["bar"], highlightthickness=1,
                         highlightbackground=P["fg"], cursor="hand2")
        card.create_text(18, h / 2, text=icon, font=self.f_big, fill=P["fg"])
        card.create_text(48, 20, text=title[:34], anchor="w", font=self.f_bold, fill=P["fg"])
        card.create_text(48, 44, text=body[:44], anchor="w", font=self.f_small, fill=P["dim"])
        bar = card.create_rectangle(0, h - 3, w, h, fill=P["dim"], outline="")
        t = {"w": card, "start": time.time(), "slot": len(self.toasts)}
        self.toasts.append(t)
        card.bind("<Button-1>", lambda e: (self._toast_gone(t), click() if click else (self.close_overlay(_returning=False), self.c_events(""))))
        self.ui_sound.play("done")
        life = 5.0

        def frame():
            if t not in self.toasts:
                return
            age = time.time() - t["start"]
            slide = min(1.0, age / 0.22) if age < life else max(0.0, 1 - (age - life) / 0.22)
            ease = 1 - (1 - slide) ** 3
            x = -16 + (1 - ease) * (w + 46)                # slides in from beyond the right edge
            y = -16 - self.toasts.index(t) * (h + 10)       # newer toasts stack above older ones
            try:
                card.place(in_=self.body, relx=1.0, rely=1.0, x=x, y=y, anchor="se")
                tk.Misc.lift(card)
                card.coords(bar, 0, h - 3, w * max(0.0, 1 - age / life), h)
            except tk.TclError:
                return
            if age > life + 0.25:
                self._toast_gone(t)
                return
            self.root.after(16, frame)
        frame()

    def _toast_gone(self, t):
        if t in self.toasts:
            self.toasts.remove(t)
        try:
            t["w"].destroy()
        except tk.TclError:
            pass

    def open_start(self):
        """The Start menu: a panel over the console. Search, ARCH apps, favorites, recent, power."""
        if self.overlay and self.overlay.get("kind") == "start":
            self.close_overlay()
            return
        P = self.P
        self.close_overlay()
        self.root.update_idletasks()
        SM = {"w": 470, "h": min(600, max(self.body.winfo_height(), 450) - 32)}
        c = tk.Canvas(self.body, width=SM["w"], height=SM["h"], bg=P["bar"], highlightthickness=0)
        c.place(in_=self.body, x=16, rely=1.0, y=-16, anchor="sw", width=SM["w"], height=SM["h"])
        tk.Misc.lift(c)
        ov = {"kind": "start", "widget": c, "after": None}
        self.overlay = ov
        st = {"start": {"q": "", "sel": 0, "results": [], "hits": [], "power": []}}

        # ── Start menu ──
        def start_rect():
            return 1, 1, SM["w"] - 1, SM["h"] - 1

        def draw_start_button():
            pass

        def start_results(q):
            out = []
            if not q:
                return out
            words = q.split()
            extra = {"settings": "settings", "browser": "web", "youtube": "video", "library": "audio", "games": "game", "home": "web",
                     "discord": "console"}
            names = list(ARCH_APPS) + [n for n in extra if n != "settings" or "settings" in COMMANDS]
            for nm in fuzzy_match(q.replace(" ", ""), names, 2):
                if fuzzy_score(q.replace(" ", ""), nm) >= 400:
                    out.append({"label": nm, "type": "archapp", "kind": ARCH_APPS[nm].kind if nm in ARCH_APPS else extra[nm]})
            if looks_like_url(q.strip()) and " " not in q.strip():
                out.append({"label": f"open {q.strip()}", "type": "web", "kind": "web", "url": q.strip()})
            if self.apps_ready:
                for name in fuzzy_match(q.replace(" ", ""), self.apps, 5):
                    out.append({"label": name, "type": "app", "path": self.apps[name], "kind": "app"})
            data = (self.steam_cache or {}).get("data")
            pool = [dict(g, source="steam") for g in (data or {}).get("games", [])] + list(self.other_games or [])
            if pool:
                names = {g["name"]: g for g in pool}
                for nm in fuzzy_match(q, names, 3):
                    out.append({"label": nm, "type": "game", "game": names[nm], "kind": "game"})
            for nm in [n for n in COMMANDS if n.startswith(words[0].lower())][:3]:
                out.append({"label": COMMANDS[nm].usage, "type": "command", "cmd": nm if len(words) == 1 else q, "kind": "console"})
            if self.index_ready:
                for path, isdir in self.index.search(words, 4):
                    out.append({"label": os.path.basename(path), "type": "folder" if isdir else "file", "path": path,
                                "kind": desk_kind(path, isdir)})
            return out[:10]

        def start_pinned():
            out = []
            for name in self.cfg.get("favorites", [])[:8]:
                if name in self.apps:
                    out.append({"label": name, "type": "app", "path": self.apps[name], "kind": "app"})
            return out[:12]

        def start_recent():
            seen, out = set(), []
            for e in reversed(self.cfg.get("launch_log", [])):
                name = e.get("app", "") if isinstance(e, dict) else str(e)
                if name and name not in seen:
                    seen.add(name)
                    if name.startswith("steam:"):
                        out.append({"label": name[6:], "type": "game", "kind": "game", "game_name": name[6:]})
                    else:
                        out.append({"label": name, "type": "app", "kind": "app", "path": self.apps.get(name)})
                if len(out) >= 5:
                    break
            return out

        def recent_games():
            data = (self.steam_cache or {}).get("data")
            if data is None and not st.get("asked_games"):        # not scanned yet: scan, then redraw
                st["asked_games"] = True
                self.all_games(lambda gs: self.overlay is ov and draw_start())
            pool = [dict(g, source="steam") for g in (data or {}).get("games", [])] + list(self.other_games or [])
            hidden = set(self.cfg.get("game_hidden", []))
            pool = [g for g in pool if game_id(g) not in hidden]
            return sorted(pool, key=lambda g: (-(g.get("last") or 0), -(g.get("minutes") or 0)))[:4]

        def game_logo(g):
            """The game's logo from Steam's own cache, shrunk to fit a tile (Tk reads PNG), or None."""
            cache = self.__dict__.setdefault("_start_logos", {})
            key = g.get("appid") or g["name"]
            if key not in cache:
                img = None
                root = ((self.steam_cache or {}).get("data") or {}).get("root")
                fp = steam_art_path(root, g.get("appid"), "logo") if g.get("appid") else None
                if fp:
                    try:
                        im = tk.PhotoImage(file=fp)
                        k = max(1, -(-im.width() // 92), -(-im.height() // 38))
                        img = im.subsample(k) if k > 1 else im
                    except tk.TclError:
                        img = None
                cache[key] = img
            return cache[key]

        def icon_at(item, x, y, s):
            img = self.icons.get(item.get("path")) if item.get("path") else None
            if img is not None:
                c.create_image(x, y, image=img, tags="start")
            else:
                draw_desk_icon(c, item["kind"], x, y, s, P["fg"], P["dim"], P["bar"], "start")

        def draw_power_icon(action, x, y, r=7):
            """Power-menu symbols drawn with shapes, so they never depend on a font having them."""
            fg, bg_ = P["fg"], P["bar"]
            if action == "shutdown":                             # ring with a bar through the top
                c.create_oval(x - r, y - r, x + r, y + r, outline=fg, width=2, tags="start")
                c.create_rectangle(x - 3, y - r - 2, x + 3, y - 1, fill=bg_, outline="", tags="start")
                c.create_line(x, y - r - 1, x, y + 1, fill=fg, width=2, tags="start")
            elif action == "restart":                            # ring with an arrowhead
                c.create_oval(x - r, y - r, x + r, y + r, outline=fg, width=2, tags="start")
                c.create_rectangle(x + 1, y - r - 2, x + r + 2, y - 1, fill=bg_, outline="", tags="start")
                c.create_polygon(x + 1, y - r - 3, x + 6, y - r + 1, x + 1, y - r + 5, fill=fg, outline="", tags="start")
            elif action == "sleep":                              # crescent moon
                c.create_oval(x - r, y - r, x + r, y + r, fill=fg, outline="", tags="start")
                c.create_oval(x - r + 5, y - r - 2, x + r + 4, y + r - 3, fill=bg_, outline="", tags="start")
            else:                                                # padlock
                c.create_oval(x - 4, y - r - 1, x + 4, y + 2, outline=fg, width=2, tags="start")
                c.create_rectangle(x - 6, y - 2, x + 6, y + r, fill=fg, outline=fg, tags="start")

        def draw_start():
            c.delete("start")
            sm = st["start"]
            draw_start_button()
            if sm is None:
                return
            x0, y0, x1, y1 = start_rect()
            c.create_rectangle(x0, y0, x1, y1, fill=P["bar"], outline=P["fg"], width=2, tags="start")
            # search
            c.create_rectangle(x0 + 14, y0 + 14, x1 - 14, y0 + 48, fill=mix_color(P["bar"], "#000000", 0.4),
                               outline=P["dim"], tags="start")
            q = sm["q"]
            cur = "█" if int(time.time() * 2) % 2 == 0 else " "
            c.create_text(x0 + 26, y0 + 31, text=("▸ " + q + cur) if q else "▸ search apps, games, files…",
                          anchor="w", font=self.f_main, fill=P["fg"] if q else P["dim"], tags="start")
            sm["hits"] = []
            y = y0 + 64
            lh = 40
            if q:
                res = sm["results"]
                if not res:
                    c.create_text(x0 + 24, y + 10, text="nothing found", anchor="w", font=self.f_main, fill=P["dim"], tags="start")
                for i, it in enumerate(res):
                    if y + lh > y1 - 60:
                        break
                    if i == sm["sel"]:
                        c.create_rectangle(x0 + 10, y, x1 - 10, y + lh - 4, fill=mix_color(P["bar"], P["fg"], 0.2),
                                           outline=P["fg"], tags="start")
                    icon_at(it, x0 + 34, y + lh / 2 - 2, 12)
                    c.create_text(x0 + 60, y + lh / 2 - 2, text=it["label"][:38], anchor="w", font=self.f_main,
                                  fill=P["fg"], tags="start")
                    c.create_text(x1 - 22, y + lh / 2 - 2, text=it["type"], anchor="e", font=self.f_small,
                                  fill=P["dim"], tags="start")
                    sm["hits"].append((x0 + 10, y, x1 - 10, y + lh - 4, it))
                    y += lh
            else:
                c.create_text(x0 + 18, y, text="APPS", anchor="nw", font=self.f_small, fill=P["dim"], tags="start")
                y += 20
                apps_row = [{"label": n, "type": "archapp", "kind": k} for n, k in
                            (("home", "web"), ("games", "game"), ("youtube", "video"), ("library", "audio"), ("discord", "console"))]
                apps_row += [{"label": n, "type": "archapp", "kind": cls.kind} for n, cls in ARCH_APPS.items()]
                if "settings" in COMMANDS:
                    apps_row.append({"label": "settings", "type": "archapp", "kind": "settings"})
                per = 6
                aw = (SM["w"] - 28) / per
                for i, it in enumerate(apps_row):
                    ax = x0 + 14 + (i % per) * aw + aw / 2
                    ay = y + (i // per) * 58
                    if len(sm["hits"]) == sm["sel"]:
                        c.create_rectangle(ax - aw / 2 + 2, ay - 2, ax + aw / 2 - 2, ay + 50,
                                           fill=mix_color(P["bar"], P["fg"], 0.2), outline=P["fg"], tags="start")
                    draw_desk_icon(c, it["kind"], ax, ay + 16, 11, P["fg"], P["dim"], P["bar"], "start")
                    c.create_text(ax, ay + 40, text=it["label"][:9], font=self.f_small, fill=P["fg"], tags="start")
                    sm["hits"].append((ax - aw / 2 + 2, ay - 2, ax + aw / 2 - 2, ay + 50, it))
                y += -(-len(apps_row) // per) * 58 + 8
                games = recent_games()
                if games:
                    c.create_text(x0 + 18, y, text="JUMP BACK IN", anchor="nw", font=self.f_small, fill=P["dim"], tags="start")
                    y += 22
                    gw = (SM["w"] - 28) / 4
                    for i, g in enumerate(games):
                        gx0, gx1 = x0 + 14 + i * gw + 3, x0 + 14 + (i + 1) * gw - 3
                        on = len(sm["hits"]) == sm["sel"]
                        c.create_rectangle(gx0, y, gx1, y + 52, fill=mix_color(P["bar"], "#000000", 0.45),
                                           outline=P["fg"] if on else mix_color(P["bar"], P["dim"], 0.6), width=2 if on else 1, tags="start")
                        img = game_logo(g)
                        if img is not None:
                            c.create_image((gx0 + gx1) / 2, y + 26, image=img, tags="start")
                        else:
                            c.create_text((gx0 + gx1) / 2, y + 26, text=g["name"], width=gw - 14, justify="center",
                                          font=self.f_small, fill=P["fg"], tags="start")
                        sm["hits"].append((gx0, y, gx1, y + 52, {"label": g["name"], "type": "game", "game": g, "kind": "game"}))
                    y += 64
                c.create_text(x0 + 18, y, text="PINNED", anchor="nw", font=self.f_small, fill=P["dim"], tags="start")
                y += 22
                pins = start_pinned()
                cols, cw_ = 4, (SM["w"] - 28) / 4
                base_i = len(sm["hits"])
                for i, it in enumerate(pins):
                    cx_, cy_ = x0 + 14 + (i % cols) * cw_ + cw_ / 2, y + (i // cols) * 74 + 22
                    if base_i + i == sm["sel"]:
                        c.create_rectangle(cx_ - cw_ / 2 + 4, cy_ - 22, cx_ + cw_ / 2 - 4, cy_ + 40,
                                           fill=mix_color(P["bar"], P["fg"], 0.2), outline=P["fg"], tags="start")
                    icon_at(it, cx_, cy_, 14)
                    c.create_text(cx_, cy_ + 28, text=it["label"][:12], font=self.f_small, fill=P["fg"], tags="start")
                    sm["hits"].append((cx_ - cw_ / 2 + 4, cy_ - 22, cx_ + cw_ / 2 - 4, cy_ + 40, it))
                if not pins:
                    c.create_text(x0 + 18, y + 8, text="fav add <app> or pin <thing> to fill this", anchor="nw",
                                  font=self.f_small, fill=P["dim"], tags="start")
                y += max(1, -(-len(pins) // cols)) * 74 + 16
                recent = start_recent()
                if recent and y < y1 - 140:
                    c.create_text(x0 + 18, y, text="RECENT", anchor="nw", font=self.f_small, fill=P["dim"], tags="start")
                    y += 22
                    for it in recent:
                        if y + 34 > y1 - 60:
                            break
                        k = len(sm["hits"])
                        if k == sm["sel"]:
                            c.create_rectangle(x0 + 10, y - 2, x1 - 10, y + 30, fill=mix_color(P["bar"], P["fg"], 0.2),
                                               outline=P["fg"], tags="start")
                        icon_at(it, x0 + 32, y + 14, 10)
                        c.create_text(x0 + 56, y + 14, text=it["label"][:40], anchor="w", font=self.f_main,
                                      fill=P["fg"], tags="start")
                        sm["hits"].append((x0 + 10, y - 2, x1 - 10, y + 30, it))
                        y += 34
            # footer: user + power
            c.create_line(x0 + 10, y1 - 50, x1 - 10, y1 - 50, fill=P["dim"], tags="start")
            user = (self.steam_cache or {}).get("data", {}) or {}
            name = os.environ.get("USERNAME") or os.environ.get("USER") or "user"
            c.create_text(x0 + 20, y1 - 26, text=f"◉ {name}", anchor="w", font=self.f_main, fill=P["fg"], tags="start")
            sm["power"] = []
            bx = x1 - 20
            for action in ("shutdown", "restart", "sleep", "lockpc"):
                c.create_rectangle(bx - 30, y1 - 40, bx, y1 - 12, outline=P["dim"], fill=P["bar"], tags="start")
                draw_power_icon(action, bx - 15, y1 - 26)
                sm["power"].append((bx - 30, y1 - 40, bx, y1 - 12, action))
                bx -= 38
            c.tag_raise("start")

        def toggle_start(open_=None):
            if open_ is False or (open_ is None and st["start"] is not None):
                st["start"] = None
                if self.overlay is ov:
                    self.close_overlay()
                self.ui_sound.play("hide")
                return
            draw_start()

        def start_open(it):
            toggle_start(False)
            t = it["type"]
            if t == "archapp":
                {"settings": self.open_settings, "browser": lambda: self.open_browser(), "discord": self.open_discord_app,
                 "home": lambda: self.open_browser(),
                 "games": lambda: self.c_games(""),
                 "youtube": lambda: self.open_youtube_grid(), "library": lambda: self.c_library("")}.get(
                    it["label"], lambda: self.open_app(it["label"]))()
                return
            if t == "app" and it.get("path"):
                self.launch(it["label"], it["path"])
            elif t == "app":
                self.fallback(it["label"])
            elif t == "game":
                g = it.get("game")
                if not g:
                    data = (self.steam_cache or {}).get("data") or {"games": []}
                    g = next((x for x in data["games"] if x["name"] == it.get("game_name")), None)
                if g:
                    self.launch_any_game(g)
            elif t == "command":
                self.close_overlay(_returning=False)
                self.execute(it["cmd"])
            elif t == "web":
                self.open_browser(it["url"])
            elif t == "folder":
                self.files_browser(it["path"])
            elif t == "file":
                self.open_file(it["path"])
            elif t == "pin":
                target = it["target"]
                if looks_like_url(target):
                    self.open_url(target)
                elif os.path.isdir(expand_path(target)):
                    self.files_browser(expand_path(target))
                elif os.path.exists(expand_path(target)) and self._remote_may_open(expand_path(target)):
                    open_target(expand_path(target))
                else:
                    self.fallback(target)

        def start_key(ev):
            sm = st["start"]
            if sm is None:                                    # the menu already closed
                return "break"
            ks = ev.keysym
            if ks in ("Escape", "Tab"):
                toggle_start(False)
                return "break"
            n = len(sm["hits"])
            if ks in ("Down", "Right", "Up", "Left") and n:
                cur = sm["hits"][min(sm["sel"], n - 1)]
                cx_, cy_ = (cur[0] + cur[2]) / 2, (cur[1] + cur[3]) / 2
                dx, dy = {"Down": (0, 1), "Up": (0, -1), "Right": (1, 0), "Left": (-1, 0)}[ks]
                best, bd = None, None
                for k, h in enumerate(sm["hits"]):
                    hx, hy = (h[0] + h[2]) / 2, (h[1] + h[3]) / 2
                    ddx, ddy = hx - cx_, hy - cy_
                    if (dx and ddx * dx <= 2) or (dy and ddy * dy <= 2):
                        continue
                    d = abs(ddx) * (1 if dx else 4) + abs(ddy) * (1 if dy else 4)
                    if bd is None or d < bd:
                        best, bd = k, d
                if best is not None:
                    sm["sel"] = best
                self.ui_sound.play("hack_move2")
            elif ks in ("Return", "KP_Enter"):
                if sm["hits"]:
                    start_open(sm["hits"][min(sm["sel"], n - 1)][4])
                elif sm["q"]:
                    q = sm["q"]
                    toggle_start(False)
                    self.close_overlay(_returning=False)
                    self.execute(q)
                return "break"
            elif ks == "BackSpace":
                sm["q"] = sm["q"][:-1]
                sm["results"], sm["sel"] = start_results(sm["q"]), 0
            elif ev.char and ev.char.isprintable():
                sm["q"] += ev.char
                sm["results"], sm["sel"] = start_results(sm["q"]), 0
                self.ui_sound.play(random.choice(("key1", "key2", "key3")))
            draw_start()
            return "break"

        def start_click(ev):
            sm = st["start"]
            if sm is None:
                return False
            for a, b, c_, d, action in sm["power"]:
                if a <= ev.x <= c_ and b <= ev.y <= d:
                    toggle_start(False)
                    self._power(action)
                    return True
            for a, b, c_, d, it in sm["hits"]:
                if a <= ev.x <= c_ and b <= ev.y <= d:
                    start_open(it)
                    return True
            return True

        c.bind("<KeyPress>", start_key)
        c.bind("<Button-1>", lambda e: (c.focus_set(), start_click(e)))
        ov["redraw_icons"] = draw_start

        def blink():
            if self.overlay is not ov:
                return
            draw_start()
            ov["after"] = self.root.after(500, blink)

        def focus_check():                      # clicking back into the console closes the menu
            if self.overlay is ov and self.root.focus_get() is not c:
                self.close_overlay()
        c.bind("<FocusOut>", lambda e: self.root.after(150, focus_check))
        self.ui_sound.play("show")
        c.focus_set()
        blink()

    @command("start", "the Start menu: search apps, games, files and commands", group="Look & feel")
    def c_start(self, arg):
        self.open_start()

    @command("icons", "real app icons in the Start menu", "icons tint|color|off", group="Look & feel",
             complete=lambda a, h: ["tint", "color", "off"])
    def c_icons(self, arg):
        if arg in ("tint", "color", "colour", "off"):
            self.cfg["icons"] = "color" if arg == "colour" else arg
            self.save()
            self.icons.images.clear()
            self.icons.failed.clear()
            self.line({"tint": "Icons tinted to your theme.", "color": "Icons in full color.",
                       "off": "Using ARCH's own line icons."}[self.cfg["icons"]], "good")
            return
        self.kv("icons", self.cfg.get("icons", "tint") + ("" if IS_WIN else " (Windows only)"))

    @command("toasts", "pop-up cards for finished jobs, updates, new songs", "toasts on|off | toasts music on|off",
             group="Look & feel", complete=lambda a, h: ["on", "off", "music"])
    def c_toasts(self, arg):
        parts = arg.split()
        if parts and parts[0] in ("on", "off"):
            self.cfg["toasts"] = parts[0] == "on"
        elif len(parts) == 2 and parts[0] == "music" and parts[1] in ("on", "off"):
            self.cfg["toast_music"] = parts[1] == "on"
        self.save()
        self.kv("toasts", "on" if self.cfg.get("toasts", True) else "off")
        self.kv("songs", "on" if self.cfg.get("toast_music", True) else "off")
