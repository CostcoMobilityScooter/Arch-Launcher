"""ARCH · command palette (ctrl+k) and plugins: part of the Arch class (see archlib/main.py)."""


class _PaletteMixin:
    # ══════════════════════════════════════════════════════════════════════════
    # Command palette (Ctrl+K) and plugins
    # ══════════════════════════════════════════════════════════════════════════

    def _palette_results(self, q):
        """Everything that matches, best first: (label, kind, detail, action, icon_kind, path)."""
        q = q.strip()
        out = []
        words = q.lower().split()
        if not q:
            for h in reversed(self.history[-30:]):
                if len(out) >= 6:
                    break
                if not any(o[0] == h for o in out):
                    out.append((h, "recent", "run again", ("run", h), "console", None))
            for n in HELP_TOPICS[0][2]:
                if len(out) >= 12:
                    break
                c = COMMANDS.get(n)
                if c and not any(o[0] == n for o in out):
                    out.append((n, "command", c.summary, ("cmd", n), "console", None))
            return out
        first = words[0]
        if find_command(first) and (len(words) > 1 or first in COMMANDS):
            out.append((q, "run", "run this command", ("run", q), "console", None))
        if looks_like_url(q) and " " not in q:
            out.append((q, "web", "open in the browser", ("browse", q), "web", None))
        extra = {"browser": ("web", "a web browser inside ARCH"), "youtube": ("video", "videos with thumbnails"),
                 "library": ("audio", "your videos and music"), "settings": ("settings", "every option"),
                 "help": ("console", "find any command")}
        compact = q.replace(" ", "").lower()
        for nm in fuzzy_match(compact, list(ARCH_APPS) + list(extra), 3):
            if fuzzy_score(compact, nm) >= 300:
                kind, det = (ARCH_APPS[nm].kind, "ARCH app") if nm in ARCH_APPS else extra[nm]
                out.append((nm, "arch", det, ("arch", nm), kind, None))
        if self.apps_ready:
            for nm in fuzzy_match(compact, self.apps, 4):
                if fuzzy_score(compact, nm) >= 300:
                    out.append((nm, "app", "launch", ("app", nm), "app", self.apps[nm]))
        for nm in help_search(q)[:5]:
            if not any(o[3] == ("cmd", nm) for o in out):
                out.append((nm, "command", COMMANDS[nm].summary, ("cmd", nm), "console", None))
        for nm in fuzzy_match(compact, self.cfg.get("workspaces", {}), 2):
            if fuzzy_score(compact, nm) >= 300:
                out.append((nm, "workspace", "switch to this setup", ("run", f"ws {nm}"), "files", None))
        data = (self.steam_cache or {}).get("data")
        pool = [dict(g, source="steam") for g in (data or {}).get("games", [])] + list(self.other_games or [])
        if pool:
            names = {g["name"]: g for g in pool}
            for nm in fuzzy_match(q, names, 3):
                if fuzzy_score(q, nm) >= 300:
                    out.append((nm, "game", f"play · {names[nm].get('source', 'steam')}", ("game", nm), "game", None))
        try:
            for ci, (cat, rows) in enumerate(self._settings_model()):
                for ri, row in enumerate(rows):
                    label = row[0].strip()
                    if all(w in label.lower() for w in words):
                        out.append((label, "setting", f"settings › {cat.lower()}", ("setting", (ci, ri)), "settings", None))
        except Exception:
            pass
        seen = set()
        for b in list(self.cfg.get("browser_bookmarks", [])) + list(reversed(self.cfg.get("browser_history", [])))[:200]:
            text = f"{b.get('title', '')} {b['url']}".lower()
            if b["url"] not in seen and all(w in text for w in words):
                seen.add(b["url"])
                out.append(((b.get("title") or b["url"])[:60], "page", re.sub(r"^https?://(www\.)?", "", b["url"])[:50],
                            ("browse", b["url"]), "web", None))
                if len(seen) >= 3:
                    break
        if self.index_ready and len(q) >= 2:
            for path, isdir in self.index.search(words, 4):
                out.append((os.path.basename(path), "folder" if isdir else "file",
                            os.path.dirname(path).replace(os.path.expanduser("~"), "~", 1), ("path", path),
                            desk_kind(path, isdir), None))
        for h in reversed(self.history[-200:]):
            if q.lower() in h.lower() and not any(o[0] == h for o in out):
                out.append((h, "recent", "run again", ("run", h), "console", None))
                if sum(1 for o in out if o[1] == "recent") >= 2:
                    break
        exact = [o for o in out if o[1] == "setting" and o[0].lower() == q.lower()]
        if exact:                                      # "font size" means the setting, not `font size`
            out = exact + [o for o in out if o not in exact]
        return out[:14]

    def open_palette(self, _=None):
        if self.locked:
            return "break"
        if self.overlay and self.overlay.get("kind") == "palette":
            self.close_overlay()
            return "break"
        P = self.P
        self.close_overlay()
        self.root.update_idletasks()
        W = min(780, max(self.body.winfo_width(), 600) - 60)
        H = min(560, max(self.body.winfo_height(), 400) - 60)
        c = tk.Canvas(self.body, width=W, height=H, bg=P["bar"], highlightthickness=1, highlightbackground=P["fg"])
        c.place(in_=self.body, relx=0.5, y=40, anchor="n", width=W, height=H)
        tk.Misc.lift(c)
        ov = {"kind": "palette", "widget": c, "after": None}
        self.overlay = ov
        st = {"q": "", "sel": 0, "res": self._palette_results(""), "hits": []}
        tagc = {"run": P["fg"], "command": P["info"], "arch": P["fg"], "app": P["fg"], "game": P["info"],
                "setting": P["dim"], "page": P["info"], "file": P["dim"], "folder": P["dim"], "recent": P["dim"], "web": P["info"]}

        def draw():
            if self.overlay is not ov:
                return
            c.delete("all")
            cur = "█" if int(time.time() * 2) % 2 == 0 else " "
            c.create_text(22, 30, anchor="w", font=self.f_main, fill=P["fg"] if st["q"] else P["dim"],
                          text=("❯ " + st["q"] + cur) if st["q"] else "❯ search commands, apps, games, files, pages, settings…")
            c.create_line(14, 54, W - 14, 54, fill=P["dim"])
            y, rh = 64, max(34, self.f_main.metrics("linespace") + 16)
            st["hits"] = []
            if not st["res"]:
                c.create_text(22, y + 14, anchor="w", font=self.f_main, fill=P["dim"], text="nothing found. Enter runs it as a command.")
            for i, (label, kind, detail, act, ikind, path) in enumerate(st["res"]):
                if y + rh > H - 30:
                    break
                on = i == st["sel"]
                if on:
                    c.create_rectangle(8, y, W - 8, y + rh - 4, fill=mix_color(P["bar"], P["fg"], 0.18), outline=P["fg"])
                img = self.icons.get(path) if path else None
                if img is not None:
                    c.create_image(30, y + rh / 2 - 2, image=img)
                else:
                    draw_desk_icon(c, ikind, 30, y + rh / 2 - 2, 9, P["fg"], P["dim"], P["bar"], "pal")
                c.create_text(52, y + rh / 2 - 2, anchor="w", font=self.f_main, fill=P["fg"], text=label[:44])
                lw = self.f_main.measure(label[:44])
                c.create_text(64 + lw, y + rh / 2 - 2, anchor="w", font=self.f_small, fill=P["dim"],
                              text=detail[:max(0, (W - 180 - lw) // max(self.f_small.measure("0"), 1))])
                c.create_text(W - 20, y + rh / 2 - 2, anchor="e", font=self.f_small, fill=tagc.get(kind, P["dim"]), text=kind)
                st["hits"].append((8, y, W - 8, y + rh - 4, i))
                y += rh
            c.create_text(W / 2, H - 14, font=self.f_small, fill=P["dim"],
                          text="↑↓ choose · enter go · tab put in prompt · esc close · ctrl+k anywhere")

        def go(i=None):
            res = st["res"]
            if not res:
                q = st["q"].strip()
                self.close_overlay()
                if q:
                    self.execute(q)
                return
            label, kind, detail, act, ikind, path = res[st["sel"] if i is None else i]
            self.close_overlay()
            self.ui_sound.play("enter")
            what, val = act
            if what in ("run", "cmd"):
                cm = find_command(val.split()[0]) if " " not in val.strip() else None
                rest_usage = cm.usage.split(" ", 1)[-1] if cm and " " in cm.usage else ""
                if cm and rest_usage.startswith("<"):
                    self.entry.delete(0, "end")              # needs more typing: put it in the prompt
                    self.entry.insert(0, val + " ")
                    self.focus_entry()
                else:
                    self.execute(val)
            elif what == "arch":
                {"browser": lambda: self.open_browser(), "youtube": lambda: self.open_youtube_grid(),
                 "library": lambda: self.c_library(""), "settings": self.open_settings, "help": self.open_help}.get(
                    val, lambda: self.open_app(val))()
            elif what == "app":
                self.launch(val, self.apps[val])
            elif what == "game":
                data = (self.steam_cache or {}).get("data") or {"games": []}
                pool = [dict(x, source="steam") for x in data["games"]] + list(self.other_games or [])
                g = next((x for x in pool if x["name"] == val), None)
                if g:
                    self.launch_any_game(g)
            elif what == "setting":
                self.open_settings(*val)
            elif what == "browse":
                self.open_browser(val)
            elif what == "path":
                self.files_browser(val) if os.path.isdir(val) else self.open_file(val)

        def key(ev):
            ks = ev.keysym
            if ks == "Escape":
                if st["q"]:
                    st["q"], st["sel"], st["res"] = "", 0, self._palette_results("")
                    draw()
                    return "break"
                self.close_overlay()
                return "break"
            if ks in ("Down", "Up"):
                st["sel"] = max(0, min(len(st["res"]) - 1, st["sel"] + (1 if ks == "Down" else -1)))
                self.ui_sound.play("hack_move1")
            elif ks in ("Return", "KP_Enter"):
                go()
                return "break"
            elif ks == "Tab":
                text = st["res"][st["sel"]][0] if st["res"] and st["res"][st["sel"]][1] in ("command", "run", "recent") else st["q"]
                self.close_overlay()
                self.entry.delete(0, "end")
                self.entry.insert(0, text + ("" if text.endswith(" ") else " "))
                self.focus_entry()
                return "break"
            elif ks == "BackSpace":
                st["q"] = st["q"][:-1]
                st["res"], st["sel"] = self._palette_results(st["q"]), 0
            elif ev.char and ev.char.isprintable() and not (getattr(ev, "state", 0) & 4):
                st["q"] += ev.char
                st["res"], st["sel"] = self._palette_results(st["q"]), 0
                self.ui_sound.play(random.choice(("key1", "key2", "key3")))
            draw()
            return "break"

        def click(ev):
            for x0, y0, x1, y1, i in st["hits"]:
                if x0 <= ev.x <= x1 and y0 <= ev.y <= y1:
                    go(i)
                    return

        def blink():
            if self.overlay is not ov:
                return
            draw()
            ov["after"] = self.root.after(500, blink)
        c.bind("<KeyPress>", key)
        c.bind("<Button-1>", click)
        c.bind("<FocusOut>", lambda e: self.root.after(150, lambda: self.overlay is ov and self.root.focus_get() is not c
                                                         and self.close_overlay()))
        ov["redraw_icons"] = draw
        self.ui_sound.play("show")
        c.focus_set()
        blink()
        return "break"

    @command("palette", "search and run anything (or press Ctrl+K)", group="Console", aliases=("k",))
    def c_palette(self, arg):
        self.open_palette()

    # ── plugins ──

    PLUGIN_DIR = os.path.join(DATA_DIR, "plugins")

    def _seed_plugins(self):
        """Your plugins folder lives with your data; the first time, it gets the example (and any old plugins)."""
        if os.path.isdir(self.PLUGIN_DIR):
            return
        try:
            os.makedirs(self.PLUGIN_DIR)
            src = os.path.join(BASE_DIR, "plugins")
            for f in (os.listdir(src) if os.path.isdir(src) else []):
                if f.endswith(".py"):
                    shutil.copy2(os.path.join(src, f), os.path.join(self.PLUGIN_DIR, f))
        except OSError:
            pass

    def load_plugins(self, announce=False):
        """Runs each .py file in the plugins folder. They add commands with @command, like ARCH's own."""
        if SAFE_MODE:
            self.plugins, self.plugin_errors = {}, {}
            return
        self._seed_plugins()
        for stem, info in list(self.plugins.items()):          # unload what was there
            for name in info["commands"]:
                c = COMMANDS.pop(name, None)
                for a in getattr(c, "aliases", ()):
                    CMD_ALIASES.pop(a, None)
        self.plugins, self.plugin_errors = {}, {}
        try:
            files = sorted(f for f in os.listdir(self.PLUGIN_DIR) if f.endswith(".py") and not f.startswith("_"))
        except OSError:
            files = []
        for f in files:
            stem, path = f[:-3], os.path.join(self.PLUGIN_DIR, f)
            added = []

            def plugin_command(name, summary, usage="", group="Plugins", aliases=(), complete=None, _stem=stem, _added=added):
                def deco(fn):
                    taken = COMMANDS.get(name) or COMMANDS.get(CMD_ALIASES.get(name, ""))
                    if taken and getattr(taken, "plugin", None) != _stem:     # a plugin may replace its own old version
                        raise ValueError(f"the command name '{name}' is already taken")
                    command(name, summary, usage, "Plugins", aliases, complete)(fn)
                    COMMANDS[name].plugin = _stem
                    _added.append(name)
                    return fn
                return deco
            ns = {"__name__": f"arch_plugin_{stem}", "__file__": path, "command": plugin_command, "arch": self}
            try:
                with open(path, encoding="utf-8") as fh:
                    code = compile(fh.read(), path, "exec")
                exec(code, ns)
                if callable(ns.get("on_start")):
                    self.root.after(500, lambda fn=ns["on_start"]: self._plugin_call(stem, fn))
                self.plugins[stem] = {"path": path, "commands": added, "doc": (ns.get("__doc__") or "").strip()}
            except Exception as e:
                for name in added:
                    COMMANDS.pop(name, None)
                self.plugin_errors[stem] = f"{type(e).__name__}: {e}"
                self._log_error()
        # plugins get their own help topic
        HELP_TOPICS[:] = [t for t in HELP_TOPICS if t[0] != "plugins"]
        names = [n for info in self.plugins.values() for n in info["commands"]]
        if names:
            HELP_TOPICS.append(("plugins", "commands you added", names))
        if announce:
            self.line(f"Loaded {len(self.plugins)} plugin{'s' if len(self.plugins) != 1 else ''} "
                      f"({len(names)} command{'s' if len(names) != 1 else ''})"
                      + (f", {len(self.plugin_errors)} failed." if self.plugin_errors else "."),
                      "good" if not self.plugin_errors else "info")

    def _plugin_call(self, stem, fn):
        try:
            fn(self)
        except Exception as e:
            self.plugin_errors[stem] = f"on_start: {type(e).__name__}: {e}"
            self._log_error()

    @command("plugins", "your own commands from .py files in the plugins folder", "plugins | reload | folder",
             group="Console", complete=lambda a, h: ["reload", "folder"])
    def c_plugins(self, arg):
        if arg == "reload":
            self.load_plugins(announce=True)
            return
        if arg == "folder":
            os.makedirs(self.PLUGIN_DIR, exist_ok=True)
            open_target(self.PLUGIN_DIR)
            return
        if not self.plugins and not self.plugin_errors:
            self.line(f"No plugins yet. Put .py files in {self.PLUGIN_DIR} (see the example), then: plugins reload", "dim")
            return
        for stem, info in self.plugins.items():
            self.w(f"  ✓ {stem:<20}", "good")
            self.w(", ".join(info["commands"]) or "(no commands)", "info")
            self.w("\n")
        for stem, err in self.plugin_errors.items():
            self.w(f"  ✗ {stem:<20}", "err")
            self.w(f"{err}\n", "dim")
        self.line("plugins reload · plugins folder · only add plugins you trust: they can do anything ARCH can", "dim")
