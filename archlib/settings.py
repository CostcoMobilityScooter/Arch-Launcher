"""ARCH · settings app: part of the Arch class (see archlib/main.py)."""


class _SettingsMixin:
    # ══════════════════════════════════════════════════════════════════════════
    # Settings app
    # ══════════════════════════════════════════════════════════════════════════

    class _Quiet:
        """Swallows the console messages commands print, while Settings drives them."""
        def write(self, text, tag=None):
            pass

    def _quietly(self, fn, *args):
        old, self._capture = self._capture, Arch._Quiet()
        try:
            fn(*args)
        finally:
            self._capture = old

    def _settings_model(self):
        cfg, q = self.cfg, self._quietly
        tog = lambda key, default=True: (lambda: bool(cfg.get(key, default)))
        flip = lambda key, default=True: (lambda v: (cfg.__setitem__(key, v), self.save()))
        on_off = lambda v: "on" if v else "off"
        cats = [
            ("Look", [
                ("Fullscreen (F11)", "toggle", lambda: self.is_fullscreen(),
                 lambda v: (self.toggle_fullscreen() if v != self.is_fullscreen() else None), None),
                ("Theme", "choice", lambda: cfg.get("theme", "green"), lambda v: q(self.c_theme, v),
                 lambda: [t for t in all_themes(cfg) if not t.startswith("_")]),
                ("Day/night themes (theme gallery: d / n)", "toggle", lambda: bool((cfg.get("theme_auto") or {}).get("on")),
                 lambda v: q(self.c_theme, "auto " + on_off(v)), None),
                ("Font size", "slider", lambda: int(cfg.get("font_size", 13)), lambda v: q(self.c_font, str(v)), (10, 20, 1)),
                ("Cursor", "choice", lambda: cfg.get("cursor", "block"), lambda v: q(self.c_cursor, v), lambda: ["block", "ibeam"]),
                ("Opacity", "slider", lambda: int(cfg.get("opacity", 100)), lambda v: q(self.c_opacity, str(v)), (40, 100, 5)),
                ("App icons", "choice", lambda: cfg.get("icons", "tint"), lambda v: q(self.c_icons, v), lambda: ["tint", "color", "off"]),
                ("Taskbar strip", "toggle", tog("taskbar"), lambda v: q(self.c_taskbar, on_off(v)), None),
                ("Pop-up toasts", "toggle", tog("toasts"), flip("toasts"), None),
                ("Song-change toasts", "toggle", tog("toast_music"), flip("toast_music"), None),
                ("Wi-Fi and battery in the top bar", "toggle", tog("status_bar", SHELL_MODE),
                 lambda v: q(self.c_shell, "bar " + on_off(v)) if "shell" in COMMANDS else None, None),
            ]),
            ("Accessibility", [
                ("Large text", "toggle", lambda: bool(cfg.get("large_text")), lambda v: self.set_large_text(v), None),
                ("High contrast", "toggle", lambda: cfg.get("theme") == "contrast", lambda v: self.set_high_contrast(v), None),
                ("Read results aloud", "toggle", tog("speak", False),
                 lambda v: (cfg.__setitem__("speak", v), self.save(), v and self.speak("Read aloud is on.")), None),
                ("Speaking speed", "slider", lambda: int(cfg.get("speak_rate", 0)),
                 lambda v: (cfg.__setitem__("speak_rate", v), self.save(), self.speaker and self.speaker.stop(),
                            setattr(self, "speaker", None)), (-5, 5, 1)),
            ]),
            ("Security", [
                ("Lock ARCH when away (min)" + ("" if cfg.get("lock_hash") else " (type: lock set)"), "choice",
                 lambda: str(cfg.get("lock_after", 0) or "off"), lambda v: q(self.c_lock, "after " + v),
                 lambda: ["off", "1", "5", "10", "15", "30", "60"]),
                ("Block the Windows key and Alt+Tab while locked", "toggle", tog("strict_lock"), lambda v: q(self.c_lock, "strict " + on_off(v)), None),
                ("Vault locks after (min)", "choice", lambda: str(cfg.get("vault_timeout", 15)),
                 lambda v: (cfg.__setitem__("vault_timeout", int(v)), self.save()), lambda: ["5", "15", "30", "60", "0"]),
                ("Allow breach checks", "toggle", tog("vault_breach_ok", False), flip("vault_breach_ok", False), None),
                ("Vault animation", "choice", lambda: cfg.get("vault_anim_style", "long") if cfg.get("vault_anim", True) else "off",
                 lambda v: (cfg.__setitem__("vault_anim", v != "off"), v != "off" and cfg.__setitem__("vault_anim_style", v), self.save()),
                 lambda: ["long", "short", "off"]),
            ]),
            ("Sound", [
                ("Sounds", "toggle", tog("ui_sounds"), lambda v: q(self.c_sound, on_off(v)), None),
                ("Click when typing", "toggle", tog("key_sounds"), lambda v: q(self.c_sound, "keys " + on_off(v)), None),
                ("Volume", "slider", lambda: int(cfg.get("sound_volume", 70)), lambda v: q(self.c_sound, f"volume {v}"), (0, 100, 10)),
                ("Startup sound", "toggle", tog("boot_sound"), lambda v: q(self.c_boot, "sound " + on_off(v)), None),
            ]),
            ("Startup", [
                ("Intro", "toggle", tog("boot_screen"), lambda v: q(self.c_boot, on_off(v)), None),
                ("Intro length", "choice", lambda: cfg.get("boot_style", "long"), lambda v: q(self.c_boot, v), lambda: ["long", "short"]),
                ("Open on", "choice", lambda: cfg.get("start_screen", "home"), lambda v: q(self.c_boot, v), lambda: ["home", "console"]),
                ("Start with Windows", "toggle", tog("autostart", False), lambda v: q(self.c_autostart, on_off(v)), None),
                ("Screensaver", "choice", lambda: str(cfg.get("inactivity_screensaver", 300) or "off"),
                 lambda v: q(self.c_screensaver, v), lambda: ["off", "60", "120", "300", "600", "1800"]),
            ]),
            ("Games", [
                ("Track playtime (every launcher)", "toggle", tog("play_track"), flip("play_track"), None),
                ("Quiet while gaming", "toggle", tog("game_quiet"), flip("game_quiet"), None),
                ("Recap when a game closes", "toggle", tog("play_recap"), flip("play_recap"), None),
                ("Free games & deals", "toggle", tog("deals"), flip("deals"), None),
                ("Tell me about new free games", "toggle", tog("deals_notify"), flip("deals_notify"), None),
                ("Steam wishlist sales", "toggle", tog("deals_wishlist"),
                 lambda v: (cfg.__setitem__("deals_wishlist", v), self.save(), setattr(self, "_deals_mem", {})), None),
                ("A friend starts a game you own" + ("" if cfg.get("steam_api_key") else " (type: steam key)"), "toggle",
                 tog("friends_notify"), flip("friends_notify"), None),
                ("Hide ARCH after launching a game or app", "toggle", tog("autoclose", False), flip("autoclose", False), None),
                ("Discord shows your game", "toggle", lambda: bool(cfg.get("discord_share", {}).get("games", True)),
                 lambda v: (cfg.setdefault("discord_share", {}).__setitem__("games", v), self.save()), None),
            ]),
            ("Media", [
                ("Play videos and music in ARCH", "toggle", tog("media_in_arch"), flip("media_in_arch"), None),
                ("Player opens as", "choice", lambda: cfg.get("player_layout", "fit"),
                 lambda v: (cfg.__setitem__("player_layout", v), self.save(), self.player and self.emb_layout("player", v)),
                 lambda: list(self.EMB_LAYOUTS["player"])),
                ("Websites open in", "choice", lambda: "your browser" if cfg.get("web_browser") == "own" else "ARCH",
                 lambda v: self.set_web_browser(v != "ARCH"), lambda: ["ARCH", "your browser"]),
                ("Browser opens as", "choice", lambda: cfg.get("browser_layout", "fit"),
                 lambda v: (cfg.__setitem__("browser_layout", v), self.save(), self.browser and self.emb_layout("browser", v)),
                 lambda: list(self.EMB_LAYOUTS["browser"])),
                ("Autoplay next video", "toggle", tog("yt_autoplay"), flip("yt_autoplay"), None),
                ("Tray icon", "toggle", tog("tray", True), lambda v: q(self.c_tray, on_off(v)) if "tray" in COMMANDS else None, None),
                ("Discord status", "toggle", tog("discord_enabled", False), lambda v: q(self.c_discord, on_off(v)), None),
                ("Phone remote at startup", "toggle", tog("remote_autostart", False), lambda v: q(self.c_remote, "auto " + on_off(v)), None),
                ("Check for updates", "toggle", tog("update_check"), flip("update_check"), None),
                ("Install updates when ARCH starts", "toggle", tog("update_auto"), flip("update_auto"), None),
            ]),
            ("About", []),
        ]
        return cats

    def open_settings(self, cat=0, row=0):
        P = self.P
        c = tk.Canvas(self.body, bg=P["bg"], highlightthickness=0)
        ov = self.open_overlay("settings", c)
        st = {"cat": cat, "row": row, "hits": [], "nav": [], "q": "", "top": 0}
        self.ui_sound.play("show")

        def visible(cats):
            """(category index, row) for what's on screen: one section, or every match when you type."""
            q = st["q"].strip().lower()
            if q:
                return [(ci, r) for ci, (name, rows) in enumerate(cats) for r in rows
                        if all(w in (r[0] + " " + name).lower() for w in q.split())]
            return [(st["cat"], r) for r in cats[st["cat"]][1]]

        def draw():
            if self.overlay is not ov:
                return
            P_ = self.P
            c.configure(bg=P_["bg"])
            c.delete("all")
            cats = self._settings_model()
            W, H = max(c.winfo_width(), 700), max(c.winfo_height(), 450)
            c.create_text(40, 30, text="settings", anchor="w", font=self.f_big, fill=P_["fg"])
            sx = 40 + self.f_big.measure("settings") + 30
            c.create_rectangle(sx, 14, min(W - 40, sx + 420), 46, fill=P_["bar"], outline=P_["fg"] if st["q"] else P_["dim"])
            cur = "█" if int(time.time() * 2) % 2 == 0 else " "
            c.create_text(sx + 12, 30, anchor="w", font=self.f_main, fill=P_["fg"] if st["q"] else P_["dim"],
                          text=("⌕ " + st["q"] + cur) if st["q"] else "⌕ type to search every setting")
            c.create_text(W / 2, H - 14, text="type to search · ↑↓ choose · ←→ change · enter toggle · tab next section · esc close",
                          font=self.f_small, fill=P_["dim"])
            nav_w = 200
            st["nav"] = []
            y = 80
            for k, (name, _) in enumerate(cats):
                on = k == st["cat"] and not st["q"]
                if on:
                    c.create_rectangle(30, y - 4, 30 + nav_w, y + 30, fill=mix_color(P_["bg"], P_["fg"], 0.15), outline=P_["fg"])
                c.create_text(46, y + 13, text=name, anchor="w", font=self.f_main, fill=P_["fg"] if on else P_["dim"])
                st["nav"].append((30, y - 4, 30 + nav_w, y + 30, k))
                y += 40
            c.create_line(30 + nav_w + 30, 70, 30 + nav_w + 30, H - 30, fill=P_["dim"])
            x0, x1 = 30 + nav_w + 60, min(W - 40, 30 + nav_w + 60 + 720)
            name = cats[st["cat"]][0]
            vis = visible(cats)
            rows = [r for _, r in vis]
            st["hits"] = []
            y = 80
            if st["q"]:
                c.create_text(x0, 66, text=f"{len(rows)} matching" if rows else "nothing matches; try other words",
                              anchor="w", font=self.f_small, fill=P_["dim"])
                y = 92
            if name == "About" and not st["q"]:
                stats = self.cfg.get("stats", {})
                info = [("version", VERSION), ("config", CONFIG_PATH), ("python", sys.version.split()[0]),
                        ("psutil", "yes" if psutil else "no"), ("keyboard", "yes" if keyboard else "no"),
                        ("vault", "yes" if Fernet else "no"), ("video player", self.player_backend() or "browser"),
                        ("achievements", f"{len(self.cfg.get('achievements', {}))} unlocked"),
                        ("commands run", stats.get("commands", 0)), ("apps launched", len(self.cfg.get("launch_log", [])))]
                for k_, v in info:
                    c.create_text(x0, y, text=k_, anchor="w", font=self.f_main, fill=P_["dim"])
                    c.create_text(x0 + 200, y, text=str(v)[:60], anchor="w", font=self.f_main, fill=P_["fg"])
                    y += 30
                return
            st["row"] = max(0, min(st["row"], len(rows) - 1))
            fit = max(3, (H - 40 - y) // 40)                     # scroll so the chosen row stays on screen
            if st["row"] < st["top"]:
                st["top"] = st["row"]
            elif st["row"] >= st["top"] + fit:
                st["top"] = st["row"] - fit + 1
            st["top"] = max(0, min(st["top"], max(0, len(rows) - fit)))
            for k, (label, kind, get, setv, extra) in enumerate(rows):
                if k < st["top"]:
                    continue
                if y > H - 40:
                    break
                sel = k == st["row"]
                if sel:
                    c.create_rectangle(x0 - 12, y - 6, x1 + 12, y + 28, fill=mix_color(P_["bg"], P_["fg"], 0.1), outline=P_["dim"])
                c.create_text(x0, y + 11, text=label, anchor="w", font=self.f_main, fill=P_["fg"] if sel else mix_color(P_["dim"], P_["fg"], 0.7))
                if st["q"]:
                    c.create_text(x0 + self.f_main.measure(label) + 14, y + 12, text=cats[vis[k][0]][0], anchor="w",
                                  font=self.f_small, fill=P_["dim"])
                try:
                    val = get()
                except Exception:
                    val = None
                rx = x1
                if kind == "toggle":
                    on = bool(val)
                    c.create_rectangle(rx - 52, y + 1, rx, y + 23, fill=P_["fg"] if on else P_["bar"], outline=P_["fg"] if on else P_["dim"])
                    kx = rx - 13 if on else rx - 39
                    c.create_rectangle(kx - 9, y + 4, kx + 9, y + 20, fill=P_["bg"] if on else P_["dim"], outline="")
                    c.create_text(rx - 64, y + 11, text="on" if on else "off", anchor="e", font=self.f_small, fill=P_["dim"])
                    st["hits"].append((x0 - 12, y - 6, x1 + 12, y + 28, k, "toggle", None))
                elif kind == "choice":
                    opts = extra()
                    c.create_text(rx - 18, y + 11, text="▶", font=self.f_small, fill=P_["fg"])
                    c.create_text(rx - 34, y + 11, text=str(val), anchor="e", font=self.f_main, fill=P_["info"])
                    lw = self.f_main.measure(str(val))
                    c.create_text(rx - 48 - lw, y + 11, text="◀", font=self.f_small, fill=P_["fg"])
                    st["hits"].append((rx - 60 - lw, y - 6, rx - 34 - lw, y + 28, k, "choice", -1))
                    st["hits"].append((rx - 30, y - 6, rx, y + 28, k, "choice", 1))
                    st["hits"].append((x0 - 12, y - 6, rx - 64 - lw, y + 28, k, "choice", 1))
                elif kind == "slider":
                    lo, hi, step = extra
                    bw = 220
                    frac = (val - lo) / (hi - lo) if val is not None and hi > lo else 0
                    c.create_rectangle(rx - bw, y + 8, rx, y + 14, outline=P_["dim"], fill=P_["bar"])
                    c.create_rectangle(rx - bw, y + 8, rx - bw + bw * frac, y + 14, outline="", fill=P_["fg"])
                    kx = rx - bw + bw * frac
                    c.create_rectangle(kx - 5, y + 3, kx + 5, y + 19, fill=P_["fg"], outline=P_["bg"])
                    c.create_text(rx - bw - 14, y + 11, text=str(val), anchor="e", font=self.f_small, fill=P_["info"])
                    st["hits"].append((rx - bw, y - 6, rx, y + 28, k, "slider", (lo, hi, step, rx - bw, bw)))
                    st["hits"].append((x0 - 12, y - 6, rx - bw - 40, y + 28, k, "select", None))
                y += 40

        def change(k, how, arg=None, x=None):
            rows = [r for _, r in visible(self._settings_model())]
            if not 0 <= k < len(rows):
                return
            label, kind, get, setv, extra = rows[k]
            try:
                val = get()
                if kind == "toggle" and how in ("toggle", "enter", "left", "right"):
                    setv(not val)
                elif kind == "choice":
                    opts = extra()
                    d = -1 if how == "left" else (arg or 1)
                    i = (opts.index(str(val)) if str(val) in opts else 0) + d
                    setv(opts[i % len(opts)])
                elif kind == "slider":
                    lo, hi, step = extra[:3]
                    if x is not None:
                        rx0, bw = extra[3], extra[4]
                        nv = lo + round((x - rx0) / bw * (hi - lo) / step) * step
                    else:
                        nv = (val or lo) + (step if how in ("right", "enter") else -step)
                    setv(max(lo, min(hi, nv)))
            except Exception:
                self._log_error()
            self.ui_sound.play("tab")
            draw()

        def key(ev):
            ks = ev.keysym
            cats = self._settings_model()
            if ks == "Escape":
                if st["q"]:
                    st["q"], st["row"], st["top"] = "", 0, 0
                    draw()
                    return "break"
                return None
            if ks == "Tab" or ks == "ISO_Left_Tab":
                d = -1 if (getattr(ev, "state", 0) & 1 or ks == "ISO_Left_Tab") else 1
                st["cat"], st["row"], st["top"], st["q"] = (st["cat"] + d) % len(cats), 0, 0, ""
                self.ui_sound.play("hack_move1")
            elif ks == "Up":
                st["row"] = max(0, st["row"] - 1)
                self.ui_sound.play("hack_move1")
            elif ks == "Down":
                st["row"] = min(len(visible(cats)) - 1, st["row"] + 1)
                self.ui_sound.play("hack_move1")
            elif ks in ("Left", "Right", "Return", "KP_Enter", "space"):
                change(st["row"], {"Left": "left", "Right": "right"}.get(ks, "enter"))
                return "break"
            elif ks == "BackSpace":
                st["q"], st["row"], st["top"] = st["q"][:-1], 0, 0
            elif ev.char and ev.char.isprintable():
                st["q"] += ev.char
                st["row"], st["top"] = 0, 0
                self.ui_sound.play(random.choice(("key1", "key2", "key3")))
            draw()
            return "break"

        def click(ev):
            c.focus_set()
            for x0_, y0_, x1_, y1_, k in st["nav"]:
                if x0_ <= ev.x <= x1_ and y0_ <= ev.y <= y1_:
                    st["cat"], st["row"], st["top"], st["q"] = k, 0, 0, ""
                    self.ui_sound.play("hack_move1")
                    draw()
                    return
            for x0_, y0_, x1_, y1_, k, kind, arg in st["hits"]:
                if x0_ <= ev.x <= x1_ and y0_ <= ev.y <= y1_:
                    st["row"] = k
                    if kind == "select":
                        draw()
                    elif kind == "slider":
                        change(k, "set", x=ev.x)
                    else:
                        change(k, kind, arg)
                    return

        c.bind("<KeyPress>", key)
        c.bind("<Button-1>", click)
        c.bind("<B1-Motion>", lambda e: next((change(k, "set", x=e.x) for x0_, y0_, x1_, y1_, k, kind, a in st["hits"]
                                               if kind == "slider" and k == st["row"]), None))
        c.bind("<Configure>", lambda e: draw())
        c.focus_set()
        draw()

        def blink():                                             # the search cursor
            if self.overlay is not ov:
                return
            if st["q"]:
                draw()
            ov["after"] = self.root.after(500, blink)
        blink()

    @command("fullscreen", "F11: fullscreen the playing video, or ARCH's own window", "fullscreen [on|off|video|arch]",
             group="Look & feel", aliases=("fs", "windowed"))
    def c_fullscreen(self, arg):
        self._fs_arch_only = arg.strip().lower() in ("arch", "window")
        if arg.strip().lower() == "video" or (self.player and arg.strip().lower() not in ("arch", "window")):
            if arg.strip().lower() in ("on", "off"):
                self.player_fullscreen(arg.strip().lower() == "on")
            else:
                self.player_fullscreen()
            return
        arg = "" if arg.strip().lower() in ("arch", "window") else arg
        want = {"on": True, "off": False}.get(arg.strip().lower())
        if want is None or want != self.is_fullscreen():
            self.toggle_fullscreen()
        self._fs_arch_only = False
        self.kv("window", "fullscreen" if self.is_fullscreen() else "normal window (F11 for fullscreen)")

    @command("settings", "all of ARCH's settings in one place", group="Look & feel", aliases=("prefs", "options"))
    def c_settings(self, arg):
        self.open_settings()
