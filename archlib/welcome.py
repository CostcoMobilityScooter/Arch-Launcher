"""ARCH · the first-run tour, and the About screen."""


TOUR_APPS = ["chrome", "firefox", "edge", "brave", "opera", "discord", "spotify", "steam", "epic", "code", "obs",
             "notepad", "word", "excel", "powerpoint", "teams", "zoom", "whatsapp", "telegram", "vlc", "minecraft",
             "roblox", "photoshop", "blender", "explorer"]

THIRD_PARTY = [("Python", "PSF License"), ("psutil", "BSD"), ("keyboard", "MIT"), ("cryptography", "Apache 2.0 / BSD"),
               ("pywebview", "BSD"), ("pystray", "LGPL 3"), ("Pillow", "HPND (MIT-style)"), ("tzdata", "Apache 2.0"),
               ("winrt (now playing)", "MIT"), ("YouTube nocookie player, Steam, Discord, Hacker News", "their own terms of use")]


class _WelcomeMixin:
    # ── first-run tour ──

    def _old_settings_candidates(self):
        """Older ARCH folders on this PC that still have settings in them."""
        home = os.path.expanduser("~")
        found = []
        for base in ("Desktop", "Downloads", "Documents", ""):
            b = os.path.join(home, base)
            for pat in ("ARCH*", os.path.join("*", "ARCH*")):
                for d in glob.glob(os.path.join(b, pat)):
                    for name in ("arch_config.json", "arch_config.json.moved-to-appdata"):
                        p = os.path.join(d, name)
                        if os.path.isfile(p) and os.path.abspath(p) != os.path.abspath(CONFIG_PATH):
                            found.append(p)
        out = []
        for p in sorted(set(found), key=os.path.getmtime, reverse=True)[:4]:
            try:
                with open(p, encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    out.append((p, data))
            except (OSError, ValueError):
                continue
        return out

    def open_tour(self):
        P = self.P
        c = tk.Canvas(self.body, bg=P["bg"], highlightthickness=0)
        ov = self.open_overlay("tour", c)
        st = {"page": 0, "row": 0, "hits": [], "picked": None, "old": None, "t0": time.time()}
        cfg = self.cfg
        LOOKS = ["green", "synthwave", "toxic", "ember", "arctic", "bloodmoon", "gold", "vapor", "stealth", "contrast"]

        def games_found():
            if self.steam_cache is None or self.other_games is None:
                if not st.get("asked_games"):
                    st["asked_games"] = True
                    self.all_games(lambda g: None)
                return None
            steam = ((self.steam_cache or {}).get("data") or {}).get("games", [])
            by = {"steam": len(steam)} if steam else {}
            for g in self.other_games or []:
                by[g["source"]] = by.get(g["source"], 0) + 1
            return by

        def games_text():
            by = games_found()
            if by is None:
                return ["Looking through Steam, Epic, GOG, Riot, Xbox, Battle.net, EA and Ubisoft…"]
            if not by:
                return ["No games found yet. ARCH picks them up as soon as you install some."]
            total = sum(by.values())
            return [f"Found {total} game{'s' if total != 1 else ''}: " + " · ".join(f"{k} {v}" for k, v in sorted(by.items(), key=lambda x: -x[1])),
                    "They're all in one library with cover art: type games. Here's what ARCH can do around them:"]

        def favs():
            if not self.apps_ready:
                return []
            names = []
            for tok in TOUR_APPS:
                hit = next((n for n in self.apps if tok in n.lower()), None)
                if hit and hit not in names:
                    names.append(hit)
            for n in cfg.get("favorites", []):
                if n not in names and n in self.apps:
                    names.append(n)
            return names[:14]

        def toggle_fav(n):
            f = cfg.setdefault("favorites", [])
            f.remove(n) if n in f else f.append(n)
            self.save()

        def quiet(fn, *a):
            self._quietly(fn, *a)

        def bring_over(p, data):
            def go():
                try:
                    self.make_backup(auto=True)
                except Exception:
                    pass
                data.pop("_backup", None)
                data["tour_done"] = True
                save_config(data)
                self.cfg.clear()
                self.cfg.update(data)
                self.line("Your old settings are back. Restarting ARCH…", "good")
                self.root.after(800, self.restart)
            self.confirm(f"Replace these fresh settings with the ones from {os.path.dirname(p)}?", go)

        def pages():
            out = [
                {"title": "welcome to ARCH", "mascot": True,
                 "text": ["Your games, your launcher and a terminal, in one place.",
                          "Every game from every launcher, play stats, free games, Discord status,",
                          "a password vault and a Start menu, all from the keyboard.", "",
                          "This takes a minute. Esc skips it; type tour to see it again.", "", "Press Enter (or →) to start."], "rows": []},
                {"title": "your games", "text": games_text(),
                 "rows": [("Track playtime from every launcher (stats)", "toggle", lambda: cfg.get("play_track", True),
                           lambda v: (cfg.__setitem__("play_track", v), self.save()), None),
                          ("Show the game you're playing on Discord", "toggle",
                           lambda: bool(cfg.get("discord_share", {}).get("games", True)),
                           lambda v: (cfg.setdefault("discord_share", {}).__setitem__("games", v), self.save()), None),
                          ("Go quiet while a game runs (hold pop-ups, no sounds)", "toggle", lambda: cfg.get("game_quiet", True),
                           lambda v: (cfg.__setitem__("game_quiet", v), self.save()), None),
                          ("Tell me about free games to keep", "toggle", lambda: cfg.get("deals", True) and cfg.get("deals_notify", True),
                           lambda v: (cfg.__setitem__("deals", v), cfg.__setitem__("deals_notify", v), self.save()), None),
                          ("Hide ARCH when I launch a game", "toggle", lambda: cfg.get("autoclose", False),
                           lambda v: (cfg.__setitem__("autoclose", v), self.save()), None)]},
                {"title": "pick your look", "text": ["← → to try them. ARCH changes as you go; there are more in the theme gallery later."],
                 "rows": [("Theme", "swatches", lambda: cfg.get("theme", "green"), lambda v: quiet(self.c_theme, v),
                           lambda: [t for t in LOOKS if t in all_themes(cfg)]),
                          ("Large text", "toggle", lambda: bool(cfg.get("large_text")), lambda v: self.set_large_text(v), None)]},
                {"title": "how it sounds", "text": ["A click when you type, an old computer chime at startup, a low one for errors. That's all of it."],
                 "rows": [("Sounds", "toggle", lambda: cfg.get("ui_sounds", True), lambda v: quiet(self.c_sound, "on" if v else "off"), None),
                          ("Click when typing", "toggle", lambda: cfg.get("key_sounds", True), lambda v: quiet(self.c_sound, f"keys {'on' if v else 'off'}"), None)]},
                {"title": "your favourite apps", "text": ["Tick the ones you open most. They go in the Start menu, and fav 1, fav 2… launch them."
                                                          if favs() else "Still looking for your apps… (this page updates in a moment)"],
                 "rows": [(n, "check", (lambda n=n: n in cfg.get("favorites", [])), (lambda v, n=n: toggle_fav(n)), None) for n in favs()]},
                {"title": "a password", "text": ["It locks ARCH when you step away (lockpc / your hotkey) and protects the vault,",
                                                 "where your logins and 2FA codes live. You can skip this and do it later: lock set."],
                 "rows": [("✓ password is set · change it" if cfg.get("lock_hash") else "set a password", "button",
                           None, lambda v=None: self._ask_new_password(), None)]},
                {"title": "extras", "text": ["Turn on what you'd like. Everything is in Settings later."],
                 "rows": [("Start with Windows", "toggle", lambda: cfg.get("autostart", False), lambda v: quiet(self.c_autostart, "on" if v else "off"), None),
                          ("Tray icon", "toggle", lambda: cfg.get("tray", True), lambda v: quiet(self.c_tray, "on" if v else "off"), None),
                          ("Intro animation when ARCH starts", "toggle", lambda: cfg.get("boot_screen", True),
                           lambda v: quiet(self.c_boot, "on" if v else "off"), None),
                          ("Phone remote at startup", "toggle", lambda: cfg.get("remote_autostart", False),
                           lambda v: (cfg.__setitem__("remote_autostart", v), self.save()), None),
                          ("set up the Discord status (after the tour)", "button", None,
                           lambda v=None: st.__setitem__("after", "discord setup"), None)]},
            ]
            if st["old"]:
                p, data = st["old"][0]
                info = f"theme {data.get('theme', '?')} · {len(data.get('todos', []))} todos · {len(data.get('vault', {}))} vault logins"
                out.append({"title": "bring your old settings?", "text": ["Found settings from an older ARCH:", p, info],
                            "rows": [("bring them over (ARCH restarts)", "button", None, lambda v=None, p=p, d=data: bring_over(p, d), None)]})
            out.append({"title": "you're set", "mascot": True, "text": ["Things to try:", "",
                                                        "  games        your library with cover art",
                                                        "  play last    jump straight back into your last game",
                                                        "  stats        hours this week, streaks, your year in games",
                                                        "  deals        free games to keep and sales",
                                                        "  ctrl+k       search and run anything · F1 for help",
                                                        "  vault        your logins and 2FA codes", "",
                                                        "Press Enter to finish."], "rows": []})
            return out

        def draw():
            if self.overlay is not ov:
                return
            P_ = self.P
            c.configure(bg=P_["bg"])
            c.delete("all")
            ps = pages()
            st["page"] = max(0, min(st["page"], len(ps) - 1))
            pg = ps[st["page"]]
            W, H = max(c.winfo_width(), 760), max(c.winfo_height(), 460)
            x, y = max(60, W / 2 - 380), max(70, H / 2 - 220)
            if pg.get("mascot") and W > 1000:
                x = max(60, W / 2 - 520)
                u = max(3.0, min(W, H) / 80)
                self._draw_mascot(c, x + 760 + 12 * u, H / 2 - 4 * u, u, time.time() - st["t0"],
                                  msg="gg!" if st["page"] else None)
            c.create_text(x, y, text=pg["title"], anchor="w", font=self.f_big, fill=P_["fg"])
            y += self.f_big.metrics("linespace") + 18
            for ln in pg["text"]:
                c.create_text(x, y, text=ln, anchor="w", font=self.f_main, fill=P_["fg"] if ln.startswith("  ") else P_["dim"])
                y += self.f_main.metrics("linespace") + 6
            y += 14
            st["hits"] = []
            rows = pg["rows"]
            st["row"] = max(0, min(st["row"], len(rows) - 1)) if rows else 0
            for i, (label, kind, get, setv, extra) in enumerate(rows):
                on = i == st["row"]
                if on and kind != "swatches":
                    c.create_rectangle(x - 12, y - 6, x + 620, y + 28, fill=mix_color(P_["bg"], P_["fg"], 0.1), outline=P_["dim"])
                if kind == "swatches":
                    opts, cur = extra(), get()
                    T_ = all_themes(cfg)
                    sw, sh, gap = 104, 66, 10
                    for k, name in enumerate(opts):
                        T = T_[name]
                        sx, sy = x + (k % 5) * (sw + gap), y + (k // 5) * (sh + gap)
                        sel = name == cur
                        c.create_rectangle(sx, sy, sx + sw, sy + sh, fill=T["bg"], outline=T["fg"] if sel else T["dim"], width=3 if sel else 1)
                        c.create_rectangle(sx + 1, sy + 1, sx + sw - 1, sy + 16, fill=T["bar"], outline="")
                        c.create_text(sx + 6, sy + 9, text=name, anchor="w", font=self.f_small, fill=T["fg"])
                        c.create_text(sx + 8, sy + 30, text="arch~$", anchor="w", font=self.f_small, fill=T["dim"])
                        c.create_rectangle(sx + 8, sy + 44, sx + 50, sy + 58, fill=T["fg"], outline="")
                        c.create_line(sx + 58, sy + 56, sx + 72, sy + 44, sx + 84, sy + 52, sx + 96, sy + 40, fill=T["graph"], width=2)
                        st["hits"].append((sx, sy, sx + sw, sy + sh, ("swatch", (i, name))))
                    y += ((len(opts) + 4) // 5) * (sh + gap) + 10
                    continue
                if kind == "button":
                    tw = self.f_main.measure(label) + 26
                    c.create_rectangle(x, y - 2, x + tw, y + 24, outline=P_["fg"], fill=P_["fg"] if on else P_["bar"])
                    c.create_text(x + tw / 2, y + 11, text=label, font=self.f_main, fill=P_["bg"] if on else P_["fg"])
                else:
                    val = get()
                    mark = {"toggle": "●" if val else "○", "check": "☑" if val else "☐"}.get(kind, "")
                    if kind == "choice":
                        c.create_text(x + 560, y + 11, text=f"◀ {val} ▶", anchor="e", font=self.f_main, fill=P_["info"])
                    else:
                        c.create_text(x, y + 11, text=mark, anchor="w", font=self.f_main, fill=P_["fg"] if val else P_["dim"])
                    c.create_text(x + (0 if kind == "choice" else 30), y + 11, text=label, anchor="w", font=self.f_main,
                                  fill=P_["fg"] if on else mix_color(P_["dim"], P_["fg"], 0.7))
                st["hits"].append((x - 12, y - 6, x + 620, y + 28, ("row", i)))
                y += 40
            # dots + nav
            n = len(ps)
            dx = W / 2 - (n - 1) * 11
            for k in range(n):
                r = 5 if k == st["page"] else 3
                c.create_oval(dx - r, H - 70 - r, dx + r, H - 70 + r, fill=P_["fg"] if k == st["page"] else P_["dim"], outline="")
                dx += 22
            for label, act, bx in (("‹ back", "back", W / 2 - 220), ("next ›" if st["page"] < n - 1 else "finish", "next", W / 2 + 140)):
                if act == "back" and st["page"] == 0:
                    continue
                tw = self.f_main.measure(label) + 30
                c.create_rectangle(bx, H - 52, bx + tw, H - 20, outline=P_["fg"], fill=P_["fg"] if act == "next" else P_["bar"])
                c.create_text(bx + tw / 2, H - 36, text=label, font=self.f_main, fill=P_["bg"] if act == "next" else P_["fg"])
                st["hits"].append((bx, H - 52, bx + tw, H - 20, (act, None)))
            c.create_text(W / 2, H - 6, anchor="s", font=self.f_small, fill=P_["dim"],
                          text="← → pages · ↑ ↓ choose · space change · enter next · esc skip")

        def change(i, step=1):
            rows = pages()[st["page"]]["rows"]
            if not 0 <= i < len(rows):
                return
            label, kind, get, setv, extra = rows[i]
            try:
                if kind in ("toggle", "check"):
                    setv(not get())
                elif kind in ("choice", "swatches"):
                    opts = extra()
                    cur = get()
                    setv(opts[((opts.index(cur) if cur in opts else 0) + step) % len(opts)])
                elif kind == "button":
                    setv()
            except Exception:
                self._log_error()
            self.ui_sound.play("tab")
            draw()

        def finish():
            cfg["tour_done"] = True
            self.save()
            if self.overlay is ov:
                self.close_overlay()
            self.ui_sound.play("granted")
            after = st.get("after")
            if after:
                self.execute(after)
            else:
                self.line("All set. ctrl+k or help whenever you're not sure.", "good")

        def nav(d):
            n = len(pages())
            if st["page"] + d >= n:
                finish()
                return
            st["page"], st["row"], st["t0"] = max(0, st["page"] + d), 0, time.time()
            self.ui_sound.play("hack_move2")
            draw()

        def key(ev):
            ks = ev.keysym
            rows = pages()[st["page"]]["rows"]
            if ks == "Escape":
                finish()
            elif ks in ("Right", "Next"):
                if rows and rows[st["row"]][1] in ("choice", "swatches") and ks == "Right":
                    change(st["row"], 1)
                else:
                    nav(1)
            elif ks in ("Left", "Prior"):
                if rows and rows[st["row"]][1] in ("choice", "swatches") and ks == "Left":
                    change(st["row"], -1)
                else:
                    nav(-1)
            elif ks in ("Up", "Down"):
                st["row"] += -1 if ks == "Up" else 1
                draw()
            elif ks == "space":
                change(st["row"])
            elif ks in ("Return", "KP_Enter"):
                if rows and rows[st["row"]][1] == "button":
                    change(st["row"])
                else:
                    nav(1)
            return "break"

        def click(ev):
            c.focus_set()
            for x0, y0, x1, y1, (a, i) in st["hits"]:
                if x0 <= ev.x <= x1 and y0 <= ev.y <= y1:
                    if a == "swatch":
                        st["row"] = i[0]
                        pages()[st["page"]]["rows"][i[0]][3](i[1])
                        self.ui_sound.play("tab")
                        draw()
                    elif a == "row":
                        st["row"] = i
                        change(i)
                    else:
                        nav(1 if a == "next" else -1)
                    return

        def look_for_old():
            found = self._old_settings_candidates()
            self.call(lambda: (st.__setitem__("old", found or None), draw()))
        if not cfg.get("vault") and len(cfg.get("todos", [])) == 0:
            threading.Thread(target=look_for_old, daemon=True).start()

        def refresh():                                      # keeps pages current (found apps, a password just set)
            if self.overlay is not ov:
                return
            draw()
            ov["after"] = self.root.after(40 if pages()[st["page"]].get("mascot") else 700, refresh)
        c.bind("<KeyPress>", key)
        c.bind("<Button-1>", click)
        c.bind("<Configure>", lambda e: draw())
        c.focus_set()
        self.ui_sound.play("show")
        refresh()

    @command("tour", "the welcome tour: set up the basics in a minute", group="Console")
    def c_tour(self, arg):
        self.open_tour()

    # ── About ──

    def open_about(self):
        P = self.P
        c = tk.Canvas(self.body, bg=P["bg"], highlightthickness=0)
        ov = self.open_overlay("about", c)
        st = {"hits": []}

        def draw():
            if self.overlay is not ov:
                return
            c.delete("all")
            W, H = max(c.winfo_width(), 760), max(c.winfo_height(), 460)
            x, y = max(60, W / 2 - 400), 60
            c.create_text(x, y, text="ARCH", anchor="nw", font=(self.f_big.cget("family"), -72, "bold"), fill=P["fg"])
            c.create_text(x + 4, y + 92, text=f"version {VERSION} · a keyboard-first terminal for Windows", anchor="nw",
                          font=self.f_main, fill=P["dim"])
            y += 140
            rows = [("made by", self.cfg.get("author_name") or "CostcoMobilityScooter"),
                    ("license", "MIT · free to use, change and share"),
                    ("your data", DATA_DIR + (" (portable)" if PORTABLE else "")),
                    ("ARCH itself", BASE_DIR),
                    ("updates", f"github.com/{self.cfg['update_repo']}" if self.cfg.get("update_repo") else "not set up yet (see PUBLISHING.txt)"),
                    ("mode", "safe mode" if SAFE_MODE else "normal")]
            for k, v in rows:
                c.create_text(x, y, text=k.upper(), anchor="nw", font=self.f_small, fill=P["dim"])
                c.create_text(x + 140, y - 2, text=v[:90], anchor="nw", font=self.f_main, fill=P["fg"])
                y += 30
            y += 12
            st["hits"] = []
            bx = x
            for label, cmd in (("check for updates", "update check"), ("what's new", "whatsnew"), ("report a problem", "report"),
                               ("open data folder", "data open"), ("shortcuts", "keys")):
                tw = self.f_main.measure(label) + 24
                c.create_rectangle(bx, y, bx + tw, y + 32, outline=P["fg"], fill=P["bar"])
                c.create_text(bx + tw / 2, y + 16, text=label, font=self.f_main, fill=P["fg"])
                st["hits"].append((bx, y, bx + tw, y + 32, cmd))
                bx += tw + 10
            y += 60
            c.create_text(x, y, text="BUILT WITH", anchor="nw", font=self.f_small, fill=P["dim"])
            y += 22
            for name, lic in THIRD_PARTY:
                c.create_text(x, y, text=name, anchor="nw", font=self.f_small, fill=P["fg"])
                c.create_text(x + 360, y, text=lic, anchor="nw", font=self.f_small, fill=P["dim"])
                y += 20
            c.create_text(W / 2, H - 16, font=self.f_small, fill=P["dim"], text="click a button · esc closes")

        def click(ev):
            for x0, y0, x1, y1, cmd in st["hits"]:
                if x0 <= ev.x <= x1 and y0 <= ev.y <= y1:
                    self.close_overlay()
                    self.execute(cmd)
                    return
        c.bind("<Button-1>", click)
        c.bind("<Configure>", lambda e: draw())
        c.focus_set()
        draw()

    @command("about", "version, credits, licenses and where things are", group="Console", aliases=("version",))
    def c_about(self, arg):
        if self._capture is not None or self._remote_ctx:
            self.kv("version", VERSION)
            self.kv("data", DATA_DIR)
            return
        self.open_about()
