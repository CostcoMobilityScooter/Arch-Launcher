"""ARCH · commands: part of the Arch class (see archlib/main.py)."""


class _CommandsMixin:
    # ══════════════════════════════════════════════════════════════════════════
    # Commands
    # ══════════════════════════════════════════════════════════════════════════

    # ── Console ───────────────────────────────────────────────────────────────

    @command("help", "find any command: topics, search and examples (or press F1)", "help [topic | command | words | all]",
             aliases=("commands",), complete=lambda a, h: [t for t, _, _ in HELP_TOPICS] + list(COMMANDS) + ["all"])
    def c_help(self, arg):
        arg = arg.strip().lower()
        if not arg and self._capture is None and not self._remote_ctx:
            self.open_help()
            return
        topics = {t: (b, cmds) for t, b, cmds in HELP_TOPICS}
        if not arg:                                            # short text overview (console window / phone)
            self.w("  topics\n", "bold")
            for t, b, cmds in HELP_TOPICS:
                self.w(f"    {t:<18}", "info")
                self.w(f"{b}\n", "dim")
            self.line("help <topic> · help <command> · help <words> to search · help all", "dim")
            return
        if arg == "all":
            for t, b, cmds in HELP_TOPICS[1:]:
                self.w(f"\n  {t}\n", "bold")
                self._help_rows(cmds)
            return
        if arg in topics:
            b, cmds = topics[arg]
            self.w(f"  {arg}", "bold")
            self.w(f"  ·  {b}\n", "dim")
            self._help_rows(cmds)
            self.line("help <command> shows examples", "dim")
            return
        cmd = find_command(arg.split()[0]) if len(arg.split()) == 1 else None
        if cmd:
            self._help_command(cmd)
            return
        hits = help_search(arg)
        if not hits:
            self.line(f"Nothing matches \"{arg}\". Try fewer words, or help all.", "dim")
            return
        self.w(f"  matching \"{arg}\"\n", "bold")
        self._help_rows(hits[:15])

    def _help_rows(self, names):
        width = max((len(n) for n in names), default=6) + 3
        for n in names:
            c = COMMANDS.get(n)
            if not c:
                continue
            self.w(f"    {n:<{width}}", "info")
            self.w(f"{c.summary}\n", "dim")

    def _help_command(self, cmd):
        self.w(f"  {cmd.name}", "bold")
        self.w(f"  ·  {cmd.summary}\n", "dim")
        self.w("    type   ", "dim")
        self.w(f"{cmd.usage}\n", "info")
        if cmd.aliases:
            self.w("    also   ", "dim")
            self.w(", ".join(a for a in cmd.aliases if not a.startswith("?")) + "\n")
        ex = HELP_EXAMPLES.get(cmd.name)
        if ex:
            self.w("    e.g.   ", "dim")
            self.w(ex[0] + "\n", None)
            for e in ex[1:]:
                self.w(f"           {e}\n")
        self.w("    in     ", "dim")
        self.w(help_topic_of(cmd.name) + "\n", "dim")

    def open_help(self, topic=0, query=""):
        """Help screen: topics, the commands in each, and details with clickable examples."""
        P = self.P
        c = tk.Canvas(self.body, bg=P["bg"], highlightthickness=0)
        ov = self.open_overlay("help", c)
        st = {"topic": topic, "sel": 0, "top": 0, "q": query, "rows": [], "nav": [], "ex": [], "list": []}
        self.ui_sound.play("show")
        freq = {}                                                # "yours": what you actually type most
        for line in self.cfg.get("history", []):
            word = line.split()[0].lower() if line.split() else ""
            cmd = find_command(word) if word else None
            if cmd and cmd.name != "help":
                freq[cmd.name] = freq.get(cmd.name, 0) + 1
        mine = sorted(freq, key=lambda n: -freq[n])[:14]
        TOPICS = HELP_TOPICS[:1] + [("yours", "the commands you use most", mine)] + HELP_TOPICS[1:] if mine else HELP_TOPICS

        def current_list():
            if st["q"].strip():
                return help_search(st["q"])
            return [n for n in TOPICS[st["topic"]][2] if n in COMMANDS]

        def draw():
            if self.overlay is not ov:
                return
            P_ = self.P
            c.delete("all")
            W, H = max(c.winfo_width(), 760), max(c.winfo_height(), 460)
            lh = self.f_main.metrics("linespace") + 10
            # header + search
            c.create_text(36, 32, text="help", anchor="w", font=self.f_big, fill=P_["fg"])
            sx = 36 + self.f_big.measure("help") + 30
            c.create_rectangle(sx, 16, min(W - 36, sx + 520), 48, fill=P_["bar"],
                               outline=P_["fg"] if st["q"] else P_["dim"])
            cur = "█" if int(time.time() * 2) % 2 == 0 else " "
            c.create_text(sx + 12, 32, anchor="w", font=self.f_main,
                          text=("⌕ " + st["q"] + cur) if st["q"] else "⌕ type to search all commands",
                          fill=P_["fg"] if st["q"] else P_["dim"])
            # topics
            nav_w, y = 210, 78
            st["nav"] = []
            for k, (t, _, cmds) in enumerate(TOPICS):
                on = k == st["topic"] and not st["q"]
                if on:
                    c.create_rectangle(26, y - 4, 26 + nav_w, y + 24, fill=mix_color(P_["bg"], P_["fg"], 0.14), outline=P_["fg"])
                c.create_text(40, y + 10, text=t, anchor="w", font=self.f_main, fill=P_["fg"] if on else P_["dim"])
                c.create_text(26 + nav_w - 10, y + 10, text=str(len(cmds)), anchor="e", font=self.f_small, fill=P_["dim"])
                st["nav"].append((26, y - 4, 26 + nav_w, y + 24, k))
                y += 32
            c.create_line(26 + nav_w + 22, 70, 26 + nav_w + 22, H - 40, fill=P_["dim"])
            # command list
            lx = 26 + nav_w + 44
            wide = W >= 1180
            list_w = int((W - lx - 40) * (0.46 if wide else 1.0))
            names = current_list()
            st["list"] = names
            title = f"{len(names)} matching \"{st['q']}\"" if st["q"] else TOPICS[st["topic"]][1]
            c.create_text(lx, 74, text=title, anchor="w", font=self.f_small, fill=P_["dim"])
            top_y = 96
            bottom = H - 50 if wide else int(H * 0.56)
            rows = max(3, (bottom - top_y) // lh)
            st["sel"] = max(0, min(st["sel"], len(names) - 1)) if names else 0
            if st["sel"] < st["top"]:
                st["top"] = st["sel"]
            elif st["sel"] >= st["top"] + rows:
                st["top"] = st["sel"] - rows + 1
            st["rows"] = []
            name_w = max((self.f_main.measure(n) for n in names), default=60) + 26
            for i in range(st["top"], min(len(names), st["top"] + rows)):
                n = names[i]
                yy = top_y + (i - st["top"]) * lh
                on = i == st["sel"]
                if on:
                    c.create_rectangle(lx - 10, yy - 3, lx + list_w, yy + lh - 7, fill=mix_color(P_["bg"], P_["fg"], 0.12),
                                       outline=P_["dim"])
                c.create_text(lx, yy + lh / 2 - 5, text=n, anchor="w", font=self.f_main, fill=P_["fg"])
                summ = COMMANDS[n].summary
                maxc = max(10, (list_w - name_w - 10) // max(self.f_small.measure("0"), 1))
                c.create_text(lx + name_w, yy + lh / 2 - 5, text=summ[:maxc] + ("…" if len(summ) > maxc else ""),
                              anchor="w", font=self.f_small, fill=P_["fg"] if on else P_["dim"])
                st["rows"].append((lx - 10, yy - 3, lx + list_w, yy + lh - 7, i))
            if not names:
                c.create_text(lx, top_y + 10, text="nothing matches; try fewer or different words", anchor="w",
                              font=self.f_main, fill=P_["dim"])
            if len(names) > rows:
                c.create_text(lx + list_w, bottom + 4, text=f"{st['top'] + 1}–{min(len(names), st['top'] + rows)} of {len(names)}",
                              anchor="ne", font=self.f_small, fill=P_["dim"])
            # detail
            st["ex"] = []
            if names:
                cmd = COMMANDS[names[st["sel"]]]
                dx, dy = (lx + list_w + 40, 96) if wide else (lx, bottom + 26)
                if wide:
                    c.create_line(dx - 20, 70, dx - 20, H - 40, fill=P_["dim"])
                dw = (W - 40 - dx)
                c.create_text(dx, dy, text=cmd.name, anchor="nw", font=self.f_big, fill=P_["fg"])
                dy += self.f_big.metrics("linespace") + 6
                c.create_text(dx, dy, text=cmd.summary, anchor="nw", font=self.f_main, fill=P_["info"], width=dw)
                dy += lh * (1 + len(cmd.summary) * self.f_main.measure("0") // max(dw, 1)) + 4
                c.create_text(dx, dy, text="TYPE", anchor="nw", font=self.f_small, fill=P_["dim"])
                c.create_text(dx + 70, dy, text=cmd.usage, anchor="nw", font=self.f_main, fill=P_["fg"], width=dw - 70)
                dy += lh + 6 * (len(cmd.usage) * self.f_main.measure("0") // max(dw - 70, 1))
                al = [a for a in cmd.aliases if not a.startswith("?")]
                if al:
                    c.create_text(dx, dy, text="ALSO", anchor="nw", font=self.f_small, fill=P_["dim"])
                    c.create_text(dx + 70, dy, text=", ".join(al), anchor="nw", font=self.f_main, fill=P_["fg"])
                    dy += lh
                ex = HELP_EXAMPLES.get(cmd.name, [])
                if ex:
                    dy += 6
                    c.create_text(dx, dy, text="TRY  (click one to run it)", anchor="nw", font=self.f_small, fill=P_["dim"])
                    dy += 22
                    for e in ex:
                        if dy > H - 50:
                            break
                        tw = self.f_main.measure("▸ " + e) + 16
                        c.create_rectangle(dx, dy - 3, dx + tw, dy + lh - 9, outline=P_["dim"], fill=P_["bar"])
                        c.create_text(dx + 8, dy + (lh - 12) / 2, text="▸ " + e, anchor="w", font=self.f_main, fill=P_["fg"])
                        st["ex"].append((dx, dy - 3, dx + tw, dy + lh - 9, e))
                        dy += lh
            c.create_text(W / 2, H - 20, font=self.f_small, fill=P_["dim"],
                          text="↑↓ choose · ←→ topics · type to search · enter puts it in your prompt · click an example to run it · esc close")

        def use(i):
            names = st["list"]
            if 0 <= i < len(names):
                name = names[i]
                self.close_overlay()
                self.entry.delete(0, "end")
                self.entry.insert(0, name + " ")
                self.focus_entry()
                self._update_hint()

        def run_example(e):
            self.close_overlay()
            self.ui_sound.play("enter")
            self.execute(e)

        def key(ev):
            ks = ev.keysym
            if ks == "Escape":
                if st["q"]:
                    st["q"], st["sel"], st["top"] = "", 0, 0
                    draw()
                    return "break"
                return None
            if ks in ("Up", "Down", "Prior", "Next"):
                d = {"Up": -1, "Down": 1, "Prior": -8, "Next": 8}[ks]
                st["sel"] = max(0, min(len(st["list"]) - 1, st["sel"] + d))
                self.ui_sound.play("hack_move1")
            elif ks in ("Left", "Right", "Tab", "ISO_Left_Tab"):
                d = -1 if ks in ("Left", "ISO_Left_Tab") or (ks == "Tab" and getattr(ev, "state", 0) & 1) else 1
                st["q"], st["topic"], st["sel"], st["top"] = "", (st["topic"] + d) % len(TOPICS), 0, 0
                self.ui_sound.play("hack_move2")
            elif ks in ("Return", "KP_Enter"):
                use(st["sel"])
                return "break"
            elif ks == "BackSpace":
                st["q"], st["sel"], st["top"] = st["q"][:-1], 0, 0
            elif ev.char and ev.char.isprintable():
                st["q"] += ev.char
                st["sel"], st["top"] = 0, 0
                self.ui_sound.play(random.choice(("key1", "key2", "key3")))
            draw()
            return "break"

        def click(ev, double=False):
            c.focus_set()
            for x0, y0, x1, y1, e in st["ex"]:
                if x0 <= ev.x <= x1 and y0 <= ev.y <= y1:
                    run_example(e)
                    return
            for x0, y0, x1, y1, k in st["nav"]:
                if x0 <= ev.x <= x1 and y0 <= ev.y <= y1:
                    st["q"], st["topic"], st["sel"], st["top"] = "", k, 0, 0
                    self.ui_sound.play("hack_move2")
                    draw()
                    return
            for x0, y0, x1, y1, i in st["rows"]:
                if x0 <= ev.x <= x1 and y0 <= ev.y <= y1:
                    if double or i == st["sel"] and getattr(ev, "_twice", False):
                        use(i)
                        return
                    st["sel"] = i
                    self.ui_sound.play("hack_move1")
                    draw()
                    return

        def blink():
            if self.overlay is not ov:
                return
            if st["q"]:
                draw()
            ov["after"] = self.root.after(500, blink)

        c.bind("<KeyPress>", key)
        c.bind("<Button-1>", click)
        c.bind("<Double-Button-1>", lambda e: click(e, True))
        c.bind("<MouseWheel>", lambda e: (st.__setitem__("sel", max(0, min(len(st["list"]) - 1, st["sel"] - (1 if e.delta > 0 else -1) * 3))), draw()))
        c.bind("<Configure>", lambda e: draw())
        c.focus_set()
        draw()
        blink()

    @command("clear", "clear the screen (Ctrl+L)", aliases=("cls",))
    def c_clear(self, arg):
        self.out.configure(state="normal")
        self.out.delete("1.0", "end")
        self.out.configure(state="disabled")
        self._echoed_once = False
        self._out_gen += 1

    @command("history", "show recent commands", "history [n]")
    def c_history(self, arg):
        n = int(arg) if arg.isdigit() else 20
        for i, h in enumerate(self.history[-n:], max(1, len(self.history) - n + 1)):
            self.w(f"  {i:4d}  ", "dim")
            self.w(f"{h}\n", "info")

    @command("stop", "stop running background jobs (or Ctrl+C)")
    def c_stop(self, arg):
        if self.jobs:
            self.cancel.set()
            self.line("Stopping " + ", ".join(self.jobs), "dim")
        else:
            self.line("Nothing is running.", "dim")

    @command("hide", "hide ARCH (bring it back with the hotkey or by opening it again)")
    def c_hide(self, arg):
        self.hide_window()

    @command("exit", "quit ARCH", aliases=("quit",))
    def c_exit(self, arg):
        if self._shell_exit_check(arg):
            self.quit()

    @command("config", "show, open or reload the config file", "config [open|reload]",
             complete=lambda a, h: ["open", "reload"])
    def c_config(self, arg):
        if arg == "open":
            self.save()
            open_target(CONFIG_PATH)
        elif arg == "reload":
            cfg, warn = load_config()
            if warn:
                self.line(warn, "err")
                return
            self.cfg.clear()
            self.cfg.update(cfg)
            self.line("Config reloaded.", "good")
        else:
            self.kv("file", CONFIG_PATH)

    @command("macro", "record and replay command sequences", "macro rec <name> | stop | run <name> | list | rm <name>",
             complete=lambda a, h: ["rec", "stop", "list"] if not h else list(a.cfg["macros"]))
    def c_macro(self, arg):
        sub, _, name = arg.partition(" ")
        macros = self.cfg.setdefault("macros", {})
        name = name.strip()
        if sub == "rec" and name:
            self.macro_rec = (name, [])
            self.line(f"Recording {name}. Type commands, then: macro stop", "good")
        elif sub == "stop":
            if not self.macro_rec:
                self.line("Not recording.", "dim")
                return
            n, lines = self.macro_rec
            self.macro_rec = None
            if lines:
                macros[n] = lines
                self.save()
                self.line(f"Saved {n} ({len(lines)} commands). Run it with: macro run {n}", "good")
            else:
                self.line("Nothing recorded.", "dim")
        elif sub in ("run", "play") and name:
            if name not in macros:
                self.line(f"No macro called {name}.", "err")
                return
            for ln in macros[name]:
                self.execute(ln)
        elif sub == "rm" and name:
            if macros.pop(name, None) is not None:
                self.save()
                self.line(f"Deleted {name}.", "good")
            else:
                self.line(f"No macro called {name}.", "err")
        elif sub in ("", "list"):
            if not macros:
                self.line("No macros yet: macro rec <name>", "dim")
            for n, lines in macros.items():
                self.w(f"  {n:<14}", "info")
                self.w(" && ".join(lines)[:90] + "\n", "dim")
        else:
            self.line(COMMANDS["macro"].usage, "err")

    @command("cron", "run a command on a schedule", "cron add every <min> <cmd> | add at <HH:MM> <cmd> | list | rm <n>",
             complete=lambda a, h: ["add", "list", "rm"] if not h else (["every", "at"] if h == "add" else []))
    def c_cron(self, arg):
        jobs = self.cfg.setdefault("cron_jobs", [])
        m = re.fullmatch(r"add\s+every\s+(\d+(?:\.\d+)?)\s+(.+)", arg, re.I)
        m2 = re.fullmatch(r"add\s+at\s+(\d{1,2}):(\d{2})\s+(.+)", arg, re.I)
        if m:
            jobs.append({"every": float(m.group(1)), "cmd": m.group(2)})
            self.save()
            self.line(f"Every {m.group(1)} min: {m.group(2)}", "good")
        elif m2:
            at = f"{int(m2.group(1)):02d}:{m2.group(2)}"
            jobs.append({"at": at, "cmd": m2.group(3)})
            self.save()
            self.line(f"Daily at {at}: {m2.group(3)}", "good")
        elif arg.startswith("rm"):
            n = arg[2:].strip()
            if n.isdigit() and 1 <= int(n) <= len(jobs):
                gone = jobs.pop(int(n) - 1)
                self.cron_state.clear()
                self.save()
                self.line(f"Removed: {gone.get('cmd')}", "good")
            else:
                self.line("Usage: cron rm <number from cron list>", "err")
        elif arg in ("", "list"):
            if not jobs:
                self.line("No scheduled commands. Example: cron add at 09:00 weather", "dim")
            for i, j in enumerate(jobs, 1):
                when = f"every {j['every']:g} min" if j.get("every") else f"daily {j.get('at')}"
                self.w(f"  {i}. ", "dim")
                self.w(f"{when:<16}", "info")
                self.w(f"{j.get('cmd')}\n")
        else:
            self.line(COMMANDS["cron"].usage, "err")

    # ── Launch ────────────────────────────────────────────────────────────────

    @command("apps", "list installed apps ARCH found", "apps [filter]", group="Launch")
    def c_apps(self, arg):
        if not self.apps_ready:
            self.line("Still scanning…", "dim")
            return
        names = fuzzy_match(arg, self.apps) if arg else sorted(self.apps)
        self.line(f"{len(names)} of {len(self.apps)} apps", "dim")
        self._columns(names)

    def _columns(self, items, tag="info"):
        if not items:
            return
        width = min(max(len(i) for i in items) + 3, 32)
        per_row = max(1, (self.out.winfo_width() - 60) // max(self.f_main.measure("0") * width, 1))
        for i in range(0, len(items), per_row):
            self.w("  " + "".join(f"{x[:width - 2]:<{width}}" for x in items[i:i + per_row]) + "\n", tag)

    @command("rescan", "scan for apps again", group="Launch")
    def c_rescan(self, arg):
        self.apps_ready = False
        self.job("scan", self._scan_job)

    @command("fav", "favorites: type a number to launch one", "fav [add|rm <app>] | fav <n>", group="Launch",
             aliases=("favs",), complete=lambda a, h: ["add", "rm"] if not h else
             (list(a.apps) if h == "add" else a.cfg["favorites"]))
    def c_fav(self, arg):
        favs = self.cfg.setdefault("favorites", [])
        sub, _, app = arg.partition(" ")
        app = app.strip().lower()
        if sub == "add" and app:
            if app not in favs:
                favs.append(app)
                self.save()
            self.line(f"{app} is favorite {favs.index(app) + 1}.", "good")
        elif sub in ("rm", "remove") and app:
            target = favs[int(app) - 1] if app.isdigit() and 1 <= int(app) <= len(favs) else app
            if target in favs:
                favs.remove(target)
                self.save()
                self.line(f"Removed {target}.", "good")
            else:
                self.line(f"{app} isn't a favorite.", "err")
        elif sub.isdigit():
            self.fallback(sub)
        elif sub in ("", "list"):
            if not favs:
                self.line("No favorites yet: fav add <app>", "dim")
            for i, f in enumerate(favs, 1):
                self.w(f"  {i}  ", "dim")
                self.w(f"{f}\n", "info")
        else:
            self.line(COMMANDS["fav"].usage, "err")

    @command("alias", "shortcuts to URLs or commands. Use {q} for searches", "alias [add <name> <target> | rm <name>]",
             group="Launch", complete=lambda a, h: ["add", "rm"] if not h else list(a.cfg["aliases"]))
    def c_alias(self, arg):
        al = self.cfg.setdefault("aliases", {})
        parts = arg.split(None, 2)
        if len(parts) == 3 and parts[0] == "add":
            name = parts[1].lower()
            if find_command(name):
                self.line(f"{name} is already a command; pick another name.", "err")
                return
            al[name] = parts[2]
            self.save()
            self.line(f"{name} → {parts[2]}", "good")
        elif len(parts) == 2 and parts[0] == "rm":
            if al.pop(parts[1].lower(), None) is not None:
                self.save()
                self.line(f"Removed {parts[1]}.", "good")
            else:
                self.line(f"No alias {parts[1]}.", "err")
        elif not parts:
            for k, v in sorted(al.items()):
                self.w(f"  {k:<10}", "info")
                self.w(f"{v}\n", "dim")
            self.line("example: alias add r https://reddit.com/search?q={q}  then: r tkinter", "dim")
        else:
            self.line(COMMANDS["alias"].usage, "err")

    @command("recent", "recently launched apps", group="Launch")
    def c_recent(self, arg):
        seen, out = set(), []
        for e in reversed(self.cfg.get("launch_log", [])):
            name = e.get("app") if isinstance(e, dict) else str(e)
            if name and name not in seen:
                seen.add(name)
                out.append((name, e.get("t", "") if isinstance(e, dict) else ""))
            if len(out) >= 10:
                break
        if not out:
            self.line("Nothing launched yet.", "dim")
        for name, t in out:
            self.w(f"  {name:<22}", "info")
            self.w(f"{t.replace('T', ' ')}\n", "dim")

    @command("top", "your most-launched apps", group="Launch")
    def c_top(self, arg):
        counts = {}
        for e in self.cfg.get("launch_log", []):
            name = e.get("app") if isinstance(e, dict) else str(e)
            counts[name] = counts.get(name, 0) + 1
        if not counts:
            self.line("Nothing launched yet.", "dim")
        best = sorted(counts.items(), key=lambda x: -x[1])[:10]
        peak = best[0][1] if best else 1
        for name, n in best:
            self.w(f"  {name:<18}", "info")
            self.w("█" * max(1, int(n / peak * 30)) + f" {n}\n", "dim")

    @command("open", "open a URL, file or folder", "open <url|path>", group="Launch")
    def c_open(self, arg):
        if not arg:
            self.line("Usage: open <url|path>", "err")
            return
        p = expand_path(arg)
        if os.path.exists(p):
            self.launch(os.path.basename(p) or p, p)
        else:
            self.open_url(arg)

    @command("run", "start a shell command in the background", "run <command>", group="Launch")
    def c_run(self, arg):
        if not arg:
            self.line("Usage: run <command>", "err")
            return
        subprocess.Popen(arg, shell=True, cwd=os.getcwd())
        self.line(f"started: {arg}", "good")

    @command("sh", "run a shell command and show its output here", "sh <command>", group="Launch")
    def c_sh(self, arg):
        if not arg:
            self.line("Usage: sh <command>", "err")
            return
        self.job("sh", lambda: self._stream(arg, shell=True))

    def _stream(self, args, shell=False, timeout=None):
        try:
            proc = subprocess.Popen(args, shell=shell, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    stdin=subprocess.DEVNULL, text=True, errors="replace",
                                    encoding="oem" if IS_WIN else None,
                                    creationflags=NO_WINDOW, cwd=os.getcwd())
        except FileNotFoundError:
            name = args if isinstance(args, str) else args[0]
            self.plinel(f"{name} isn't installed or isn't on PATH.", "err")
            return
        start = time.time()
        for ln in proc.stdout:
            if ln.strip():
                self.post(f"  {ln.rstrip()}\n", "info")
            if self.cancel.is_set() or (timeout and time.time() - start > timeout):
                proc.terminate()
                self.plinel("stopped", "dim")
                break
        proc.wait()

    @command("scripts", "list or run scripts from your scripts folder", "scripts [dir <path> | <name>]",
             group="Launch", complete=lambda a, h: ["dir"] + a._script_names())
    def c_scripts(self, arg):
        d = self.cfg.get("scripts_dir", "")
        if arg.startswith("dir "):
            p = expand_path(arg[4:])
            if not os.path.isdir(p):
                self.line(f"Not a folder: {p}", "err")
                return
            self.cfg["scripts_dir"] = p
            self.save()
            self.line(f"Scripts folder: {p}", "good")
            return
        if not d or not os.path.isdir(d):
            self.line("Set a scripts folder first: scripts dir <path>", "dim")
            return
        names = self._script_names()
        if not arg:
            self._columns(names) if names else self.line("No .py .bat .cmd .ps1 or .sh files there.", "dim")
            return
        match = [n for n in names if n.lower() == arg.lower()] or fuzzy_match(arg, names, 1)
        if not match:
            self.line(f"No script like {arg}.", "err")
            return
        path = os.path.join(d, match[0])
        ext = os.path.splitext(path)[1].lower()
        cmd = {".py": [sys.executable if not getattr(sys, "frozen", False) else "python", path],
               ".ps1": ["powershell", "-ExecutionPolicy", "Bypass", "-File", path]}.get(ext, [path])
        self.line(f"running {match[0]}", "good")
        self.job(match[0], lambda: self._stream(cmd))

    def _script_names(self):
        d = self.cfg.get("scripts_dir", "")
        if not d or not os.path.isdir(d):
            return []
        return sorted(f for f in os.listdir(d) if os.path.splitext(f)[1].lower() in (".py", ".bat", ".cmd", ".ps1", ".sh"))

    # ── Web ───────────────────────────────────────────────────────────────────

    @command("search", "search the web", "search <words>", group="Web", aliases=("g",))
    def c_search(self, arg):
        if not arg:
            self.line("Usage: search <words>", "err")
            return
        self.open_url("https://www.google.com/search?q=" + urllib.parse.quote_plus(arg))

    @command("weather", "current weather", "weather [city]", group="Web")
    def c_weather(self, arg):
        city = urllib.parse.quote(arg.strip()) if arg.strip() else ""
        fmt = urllib.parse.quote("%l: %c %t (feels %f), wind %w, humidity %h")

        def fetch():
            req = urllib.request.Request(f"https://wttr.in/{city}?format={fmt}", headers={"User-Agent": "curl/8"})
            with urllib.request.urlopen(req, timeout=8) as r:
                self.plinel(r.read().decode("utf-8", "replace").strip(), "info")
        self.job("weather", fetch)

    @command("ip", "local and public IP address", group="Web")
    def c_ip(self, arg):
        def fetch():
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                s.connect(("8.8.8.8", 80))
                local = s.getsockname()[0]
                s.close()
            except OSError:
                local = "unknown"
            self.post("  local   ", "dim")
            self.post(f"{local}\n", "info")
            with urllib.request.urlopen("https://api.ipify.org", timeout=5) as r:
                self.post("  public  ", "dim")
                self.post(f"{r.read().decode()}\n", "info")
        self.job("ip", fetch)

    @command("headers", "show a site's HTTP response headers", "headers <url>", group="Web")
    def c_headers(self, arg):
        if not arg:
            self.line("Usage: headers <url>", "err")
            return
        url = arg if re.match(r"^https?://", arg) else "https://" + arg

        def fetch():
            for method in ("HEAD", "GET"):
                req = urllib.request.Request(url, method=method, headers={"User-Agent": "ARCH/5"})
                try:
                    with urllib.request.urlopen(req, timeout=8) as r:
                        status, hdrs = r.status, r.headers.items()
                except urllib.error.HTTPError as e:
                    if method == "HEAD" and e.code in (403, 405):
                        continue
                    status, hdrs = e.code, e.headers.items()
                self.plinel(f"{status} {url}", "bold")
                for k, v in hdrs:
                    self.post(f"  {k}: ", "dim")
                    self.post(f"{v}\n", "info")
                return
        self.job("headers", fetch)

    # ── AI ────────────────────────────────────────────────────────────────────

    @command("ai", "ask Gemini. Remembers the conversation until ai clear", "ai <question> | clear | model [name]",
             group="AI", aliases=("ask", "?"))
    def c_ai(self, arg):
        if arg in ("clear", "reset"):
            self.ai_turns = []
            self.cfg["ai_history"] = []
            self.save()
            self.line("AI conversation cleared.", "good")
            return
        if arg == "model" or arg.startswith("model "):
            name = arg[5:].strip()
            if name:
                self.cfg["gemini_model"] = name
                self.save()
            self.kv("model", self.cfg.get("gemini_model"))
            return
        if not arg:
            self.line(COMMANDS["ai"].usage, "err")
            return
        key = self.cfg.get("gemini_api_key")
        if not key:
            self.line("Add a Gemini API key first: apikey set  (free at aistudio.google.com)", "err")
            return
        turns = self.ai_turns + [{"role": "user", "text": arg}]
        model = self.cfg.get("gemini_model") or "gemini-2.5-flash"

        def fetch():
            reply = self._gemini(key, model, turns)
            self.call(self._ai_done, arg, reply)
        self.job("ai", fetch)

    def _gemini(self, key, model, turns):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{urllib.parse.quote(model)}:generateContent"
        body = {
            "systemInstruction": {"parts": [{"text": (
                "You are the assistant inside ARCH, a terminal-style app launcher on the user's PC. "
                "Answer concisely in plain text: no markdown headings, bold or tables. Short lists are fine.")}]},
            "contents": [{"role": t["role"], "parts": [{"text": t["text"]}]} for t in turns],
        }
        req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json", "x-goog-api-key": key})
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                data = json.load(r)
        except urllib.error.HTTPError as e:
            try:
                msg = json.load(e).get("error", {}).get("message", "")
            except Exception:
                msg = ""
            raise RuntimeError(f"Gemini returned {e.code}. {msg}".strip()) from None
        cands = data.get("candidates") or []
        if not cands:
            reason = data.get("promptFeedback", {}).get("blockReason", "no answer")
            raise RuntimeError(f"Gemini gave no answer ({reason}).")
        text = "".join(p.get("text", "") for p in cands[0].get("content", {}).get("parts", []))
        return re.sub(r"\*\*(.+?)\*\*|__(.+?)__", lambda m: m.group(1) or m.group(2), text).strip()

    def _ai_done(self, question, reply):
        self.ai_turns += [{"role": "user", "text": question}, {"role": "model", "text": reply}]
        self.ai_turns = self.ai_turns[-40:]
        self.cfg["ai_history"] = self.ai_turns
        self.save()
        self.w("\n")
        for para in reply.split("\n"):
            self.w(f"{para}\n", "ai")

    @command("apikey", "set or clear your Gemini API key", "apikey [set [key] | clear]", group="AI",
             complete=lambda a, h: ["set", "clear"])
    def c_apikey(self, arg):
        sub, _, val = arg.partition(" ")
        if sub == "set":
            def store(k):
                k = k.strip()
                if not k:
                    self.line("Nothing changed.", "dim")
                    return
                self.cfg["gemini_api_key"] = k
                self.save()
                self.line("Gemini key saved. Try: ai hello", "good")
            store(val) if val.strip() else self.ask("gemini key: ", store, secret=True)
        elif sub == "clear":
            self.cfg["gemini_api_key"] = ""
            self.save()
            self.line("Key removed.", "good")
        else:
            k = self.cfg.get("gemini_api_key", "")
            self.kv("gemini", f"{k[:4]}…{k[-4:]}" if len(k) > 10 else "not set", tag="info" if k else "err")
            self.kv("model", self.cfg.get("gemini_model"))

    # ── Productivity ──────────────────────────────────────────────────────────

    @command("calc", "calculator (math functions, ^ for powers)", "calc <expression>", group="Productivity",
             aliases=("=",))
    def c_calc(self, arg):
        if not arg:
            self.open_app("calc")
            return
        try:
            result = safe_calc(arg)
        except ZeroDivisionError:
            self.line("Can't divide by zero.", "err")
            return
        except (ValueError, SyntaxError, TypeError, OverflowError) as e:
            self.line(f"Can't calculate that: {e}", "err")
            return
        self.w(f"  {arg} = ", "dim")
        self.w(f"{fmt_number(result)}\n", "bold")
        self._last_calc = result

    @command("unit", "convert units", "unit <n> <from> to <to>", group="Productivity", aliases=("convert",))
    def c_unit(self, arg):
        try:
            val, a, b = convert_units(arg)
        except ValueError as e:
            self.line(str(e), "err")
            return
        self.w(f"  {arg.split()[0]} {a} = ", "dim")
        self.w(f"{fmt_number(round(val, 6))} {b}\n", "bold")

    @command("note", "quick notes", "note [text] | note rm <n> | note clear", group="Productivity",
             aliases=("notes",))
    def c_note(self, arg):
        notes = self.cfg.setdefault("notes", [])
        if arg.startswith("rm ") and arg[3:].strip().isdigit():
            i = int(arg[3:]) - 1
            if 0 <= i < len(notes):
                notes.pop(i)
                self.save()
                self.line("Note removed.", "good")
            else:
                self.line("No note with that number.", "err")
        elif arg == "clear":
            def wipe():
                notes.clear()
                self.save()
                self.line("Notes cleared.", "good")
            self.confirm(f"Delete all {len(notes)} notes?", wipe)
        elif arg:
            notes.append({"text": arg, "t": dt.datetime.now().strftime("%Y-%m-%d %H:%M")})
            self.save()
            self.line(f"Saved as note {len(notes)}.", "good")
        else:
            if not notes:
                self.line("No notes. Add one: note <text>", "dim")
            for i, n in enumerate(notes, 1):
                text, t = (n.get("text", ""), n.get("t", "")) if isinstance(n, dict) else (str(n), "")
                self.w(f"  {i:>2}. ", "dim")
                self.w(text, "info")
                self.w(f"   {t}\n", "dim")

    @command("todo", "todo list", "todo [text] | done <n> | rm <n> | clear", group="Productivity",
             aliases=("todos",), complete=lambda a, h: ["done", "rm", "clear"])
    def c_todo(self, arg):
        todos = self.cfg.setdefault("todos", [])
        for i, t in enumerate(todos):  # upgrade plain strings from older versions
            if not isinstance(t, dict):
                todos[i] = {"text": str(t), "done": False}
        sub, _, rest = arg.partition(" ")
        if sub in ("done", "undo", "rm") and rest.strip().isdigit():
            i = int(rest) - 1
            if not 0 <= i < len(todos):
                self.line("No todo with that number.", "err")
                return
            if sub == "rm":
                gone = todos.pop(i)
                self.line(f"Removed: {gone['text']}", "good")
            else:
                todos[i]["done"] = sub == "done"
                if sub == "done":
                    self.bump("todos_done")
                self.line(("Done: " if sub == "done" else "Reopened: ") + todos[i]["text"], "good")
            self.save()
        elif arg == "clear":
            before = len(todos)
            todos[:] = [t for t in todos if not t["done"]]
            self.save()
            self.line(f"Cleared {before - len(todos)} finished todos.", "good")
        elif arg:
            todos.append({"text": arg, "done": False})
            self.save()
            self.line(f"Added as todo {len(todos)}.", "good")
        else:
            if not todos:
                self.line("Nothing to do. Add one: todo <text>", "dim")
            for i, t in enumerate(todos, 1):
                self.w(f"  {i:>2}. ", "dim")
                self.w("[x] " if t["done"] else "[ ] ", "dim" if t["done"] else "info")
                self.w(f"{t['text']}\n", "dim" if t["done"] else None)

    @command("timer", "countdown timer", "timer <5m|90s|1h30m|25:00> [label] | timer cancel <n>",
             group="Productivity")
    def c_timer(self, arg):
        if arg.startswith("cancel"):
            n = arg[6:].strip()
            if n.isdigit() and 1 <= int(n) <= len(self.timers):
                t = self.timers.pop(int(n) - 1)
                self.line(f"Cancelled {t['label'] or 'timer'}.", "good")
            else:
                self.line("Usage: timer cancel <n>", "err")
            return
        if not arg:
            if not self.timers:
                self.line("No timers. Start one: timer 10m tea", "dim")
            for i, t in enumerate(self.timers, 1):
                self.w(f"  {i}. ", "dim")
                self.w(f"{t['label'] or 'timer'} ", "info")
                self.w(f"{fmt_secs(t['end'] - time.time())} left\n", "dim")
            return
        dur, _, label = arg.partition(" ")
        secs = parse_duration(dur)
        self.timers.append({"label": label.strip(), "end": time.time() + secs})
        self.line(f"Timer set for {fmt_secs(secs)}{' — ' + label if label else ''}.", "good")
        self._refresh_status()

    @command("stopwatch", "stopwatch", "sw start | lap | stop | reset", group="Productivity", aliases=("sw",),
             complete=lambda a, h: ["start", "lap", "stop", "reset"])
    def c_stopwatch(self, arg):
        sw = self.stopwatch
        if arg in ("", "start"):
            if sw and sw["start"]:
                self.line(f"Running: {fmt_secs(self._sw_elapsed())}", "info")
                return
            if sw:
                sw["start"] = time.time()
            else:
                self.stopwatch = {"start": time.time(), "acc": 0.0, "laps": []}
            self.line("Stopwatch running.", "good")
        elif not sw:
            self.line("Start it first: sw start", "dim")
        elif arg == "lap":
            sw["laps"].append(self._sw_elapsed())
            prev = sw["laps"][-2] if len(sw["laps"]) > 1 else 0
            self.line(f"lap {len(sw['laps'])}   {fmt_secs(sw['laps'][-1])}   (+{fmt_secs(sw['laps'][-1] - prev)})", "info")
        elif arg == "stop":
            if sw["start"]:
                sw["acc"] = self._sw_elapsed()
                sw["start"] = None
            self.line(f"Stopped at {fmt_secs(sw['acc'])}. sw start resumes, sw reset clears.", "info")
        elif arg == "reset":
            self.stopwatch = None
            self.line("Stopwatch reset.", "good")
        self._refresh_status()

    @command("pomodoro", "focus timer: 25 min work, 5 min break", "pomo [start [work] [break]] | stop",
             group="Productivity", aliases=("pomo",), complete=lambda a, h: ["start", "stop"])
    def c_pomo(self, arg):
        parts = arg.split()
        if parts and parts[0] == "stop":
            if self.pomo:
                self.line(f"Pomodoro stopped after {self.pomo['count']} sessions.", "good")
            self.pomo = None
            if self.focus and self.focus.get("pomo"):
                self.end_focus()
        elif not parts or parts[0] == "start":
            nums = [float(p) for p in parts[1:] if re.fullmatch(r"\d+(\.\d+)?", p)]
            work = nums[0] if nums else 25
            short = nums[1] if len(nums) > 1 else 5
            if self.pomo and not parts:
                self.line(f"{self.pomo['phase']}: {fmt_secs(self.pomo['end'] - time.time())} left", "info")
                return
            self.pomo = {"phase": "focus", "end": time.time() + work * 60, "work": work, "short": short,
                         "long": 15, "count": 0, "span": work * 60}
            self.line(f"Focus for {work:g} minutes. Breaks: {short:g} min, 15 min every 4th.", "good")
            if self.cfg.get("focus_with_pomo"):
                self.start_focus(int(work), "pomodoro", from_pomo=True)
        else:
            self.line(COMMANDS["pomodoro"].usage, "err")
        self._refresh_status()

    @command("clip", "clipboard history", "clip [n] | clip clear", group="Productivity")
    def c_clip(self, arg):
        if arg == "clear":
            self.clip_history.clear()
            self.line("Clipboard history cleared.", "good")
        elif arg.isdigit():
            items = list(reversed(self.clip_history))
            i = int(arg) - 1
            if 0 <= i < len(items):
                self.copy_to_clipboard(items[i])
                self.line("Copied back to the clipboard.", "good")
            else:
                self.line("No clip with that number.", "err")
        else:
            if not self.clip_history:
                self.line("Nothing copied yet this session.", "dim")
            for i, c in enumerate(reversed(self.clip_history), 1):
                one = " ".join(c.split())
                self.w(f"  {i:>2}. ", "dim")
                self.w((one[:90] + "…" if len(one) > 90 else one) + "\n", "info")

    @command("tpl", "text snippets you can copy instantly", "tpl <name> | save <name> <text> | rm <name> | list",
             group="Productivity", aliases=("template",),
             complete=lambda a, h: ["save", "rm", "list"] + list(a.cfg["templates"]))
    def c_tpl(self, arg):
        tpls = self.cfg.setdefault("templates", {})
        parts = arg.split(None, 2)
        if len(parts) == 3 and parts[0] == "save":
            tpls[parts[1]] = parts[2].replace("\\n", "\n")
            self.save()
            self.line(f"Saved snippet {parts[1]}. Copy it with: tpl {parts[1]}", "good")
        elif len(parts) == 2 and parts[0] == "rm":
            if tpls.pop(parts[1], None) is not None:
                self.save()
                self.line(f"Removed {parts[1]}.", "good")
        elif not parts or parts[0] == "list":
            if not tpls:
                self.line("No snippets yet: tpl save sig Thanks,\\nAlex", "dim")
            for k, v in tpls.items():
                self.w(f"  {k:<12}", "info")
                self.w(" ".join(v.split())[:80] + "\n", "dim")
        elif parts[0] in tpls:
            self.copy_to_clipboard(tpls[parts[0]])
            self.line(f"Copied {parts[0]} to the clipboard.", "good")
        else:
            self.line(f"No snippet called {parts[0]}.", "err")

    @command("sticky", "a floating note that saves as you type", group="Productivity")
    def c_sticky(self, arg):
        self.sticky()

    @command("cal", "calendar", "cal [month] [year]", group="Productivity")
    def c_cal(self, arg):
        today = dt.date.today()
        nums = [int(x) for x in arg.split() if x.isdigit()]
        month = nums[0] if nums and 1 <= nums[0] <= 12 else today.month
        year = nums[1] if len(nums) > 1 else (nums[0] if nums and nums[0] > 12 else today.year)
        lines = calendar.TextCalendar(calendar.MONDAY).formatmonth(year, month).rstrip().split("\n")
        self.w(f"  {lines[0].strip()}\n", "bold")
        self.w(f"  {lines[1]}\n", "dim")
        for ln in lines[2:]:
            if (year, month) == (today.year, today.month):
                m = re.search(rf"(?<!\d){today.day}(?!\d)", ln)
                if m:
                    self.w("  " + ln[:m.start()], "info")
                    self.w(ln[m.start():m.end()], "bold")
                    self.w(ln[m.end():] + "\n", "info")
                    continue
            self.w(f"  {ln}\n", "info")

    @command("banner", "big block letters", "banner <text>", group="Productivity")
    def c_banner(self, arg):
        for row in make_banner(arg or "arch"):
            self.w(f"  {row}\n", "logo")

    # ── System ────────────────────────────────────────────────────────────────

    def _need_psutil(self):
        if not psutil:
            self.line("This needs psutil: pip install psutil", "err")
        return psutil is not None

    @command("sys", "system overview", group="System", aliases=("sysinfo",))
    def c_sys(self, arg):
        if not self._need_psutil():
            return
        import platform
        vm = psutil.virtual_memory()
        root = os.path.splitdrive(os.getcwd())[0] + os.sep if IS_WIN else "/"
        du = psutil.disk_usage(root)
        net = psutil.net_io_counters()
        boot = dt.datetime.fromtimestamp(psutil.boot_time())
        up = dt.datetime.now() - boot
        cpu = psutil.cpu_percent(interval=0.2)          # measured right now (ARCH no longer samples all the time)

        def row(label, frac, text):
            self.w(f"  {label:<10}", "dim")
            self.w(meter(frac, 24), "err" if frac >= 0.9 else "info")
            self.w(f"  {text}\n")
        self.kv("os", f"{platform.system()} {platform.release()} ({platform.machine()})")
        row("cpu", cpu / 100, f"{cpu:.0f}%  ·  {psutil.cpu_count(logical=False)} cores / {psutil.cpu_count()} threads")
        row("memory", vm.percent / 100, f"{vm.percent:.0f}%  ·  {fmt_bytes(vm.used)} of {fmt_bytes(vm.total)}")
        row("disk", du.percent / 100, f"{du.percent:.0f}%  ·  {fmt_bytes(du.free)} free on {root}")
        try:
            b = psutil.sensors_battery()
            if b:
                row("battery", b.percent / 100, f"{b.percent:.0f}%  ·  {'charging' if b.power_plugged else 'on battery'}")
        except Exception:
            pass
        self.kv("network", f"↑ {fmt_bytes(net.bytes_sent)}  ↓ {fmt_bytes(net.bytes_recv)} since boot")
        self.kv("uptime", f"{up.days}d {up.seconds // 3600}h {up.seconds % 3600 // 60}m")

    @command("mem", "how much memory ARCH is using, and where", "mem [trim]", group="System")
    def c_mem(self, arg):
        if not self._need_psutil():
            return
        me = psutil.Process()
        if arg == "trim":
            before = me.memory_info().rss
            self.trim_memory()
            time.sleep(0.2)
            self.line(f"Released {fmt_bytes(max(0, before - me.memory_info().rss))}.", "good")
            return
        rss = me.memory_info().rss
        self.kv("arch", fmt_bytes(rss), width=14)
        idx = self.index
        if self.index_ready:
            size = len(idx.names) + len(idx.starts) * 8 + len(idx.isdir) + sum(len(d) for d in idx.dirs)
            self.kv("file index", f"{len(idx):,} items · about {fmt_bytes(size)}", width=14)
        pl = self.player
        if pl:
            total = 0
            try:
                root = psutil.Process(pl["proc"].pid)
                procs = [root] + root.children(recursive=True)
                total = sum(p.memory_info().rss for p in procs if p.is_running())
                self.kv("video player", f"{fmt_bytes(total)} across {len(procs)} processes (closes with esc)", width=14)
            except Exception:
                self.kv("video player", "running", width=14)
        self.kv("output", f"{int(self.out.index('end-1c').split('.')[0]):,} lines (clear empties it)", width=14)
        self.line("mem trim hands unused memory back to Windows right now.", "dim")

    @command("battery", "battery status", group="System")
    def c_battery(self, arg):
        if not self._need_psutil():
            return
        b = psutil.sensors_battery()
        if not b:
            self.line("No battery found.", "dim")
            return
        left = ""
        if not b.power_plugged and b.secsleft not in (psutil.POWER_TIME_UNLIMITED, psutil.POWER_TIME_UNKNOWN) and b.secsleft > 0:
            left = f", about {b.secsleft // 3600}h {b.secsleft % 3600 // 60}m left"
        self.w("  battery   ", "dim")
        self.w(meter(b.percent / 100, 24), "err" if b.percent < 15 else "info")
        self.w(f"  {b.percent:.0f}% {'charging' if b.power_plugged else 'on battery'}{left}\n")

    @command("ps", "processes by memory use", "ps [filter]", group="System")
    def c_ps(self, arg):
        if not self._need_psutil():
            return
        filt = arg.lower()

        def gather():
            rows = []
            for p in psutil.process_iter(["pid", "name", "memory_info"]):
                name = p.info.get("name") or "?"
                if filt and filt not in name.lower():
                    continue
                mem = p.info["memory_info"].rss if p.info.get("memory_info") else 0
                rows.append((mem, p.info["pid"], name))
            rows.sort(reverse=True)
            self.post(f"  {'pid':>7}  {'name':<32}{'memory':>10}\n", "dim")
            for mem, pid, name in rows[:30]:
                self.post(f"  {pid:>7}  {name[:31]:<32}{fmt_bytes(mem):>10}\n", "info")
            if len(rows) > 30:
                self.plinel(f"…and {len(rows) - 30} more. Narrow it: ps <name>", "dim")
        self.job("ps", gather)

    PROTECTED = {"system", "system idle process", "csrss.exe", "wininit.exe", "winlogon.exe", "lsass.exe",
                 "services.exe", "smss.exe", "dwm.exe", "explorer.exe", "svchost.exe", "registry",
                 "fontdrvhost.exe", "init", "systemd", "launchd", "kernel_task"}

    @command("kill", "end a process by exact name or PID (asks first)", "kill <name|pid>", group="System")
    def c_kill(self, arg):
        if not self._need_psutil():
            return
        if not arg:
            self.line("Usage: kill <name|pid>", "err")
            return
        target = arg.lower()
        alt = target if target.endswith(".exe") or not IS_WIN else target + ".exe"
        procs = []
        for p in psutil.process_iter(["pid", "name"]):
            name = (p.info.get("name") or "").lower()
            if (target.isdigit() and p.info["pid"] == int(target)) or name in (target, alt):
                procs.append(p)
        if not procs:
            near = sorted({(p.info.get("name") or "") for p in psutil.process_iter(["name"])
                           if target in (p.info.get("name") or "").lower()})[:6]
            self.line(f"No process named exactly {arg}." + (f" Similar: {', '.join(near)}" if near else ""), "err")
            return
        names = {(p.info.get("name") or "").lower() for p in procs}
        if names & self.PROTECTED or any(p.info["pid"] == os.getpid() for p in procs):
            self.line("That's a core system process (or ARCH itself). Not killing it.", "err")
            return

        def end_them():
            n = 0
            for p in procs:
                try:
                    p.terminate()
                    n += 1
                except Exception:
                    pass
            gone, alive = psutil.wait_procs(procs, timeout=2)
            self.plinel(f"Ended {len(gone)} process{'es' if len(gone) != 1 else ''}."
                        + (f" {len(alive)} didn't respond." if alive else ""), "good")
        self.confirm(f"End {len(procs)} × {procs[0].info.get('name')}?", lambda: self.job("kill", end_them))

    @command("dash", "live dashboard: cpu, memory, disks, network, top processes", group="System",
             aliases=("graph", "dashboard"))
    def c_dash(self, arg):
        self.dashboard()

    @command("matrix", "digital rain", group="System")
    def c_matrix(self, arg):
        self.matrix()

    # ── Files ─────────────────────────────────────────────────────────────────

    @command("pwd", "current folder", group="Files")
    def c_pwd(self, arg):
        self.line(os.getcwd(), "info")

    @command("cd", "change folder", "cd <path>", group="Files",
             complete=lambda a, h: [d for d in os.listdir(".") if os.path.isdir(d)][:200])
    def c_cd(self, arg):
        p = expand_path(arg or "~")
        if not os.path.isdir(p):
            self.line(f"No folder at {p}", "err")
            return
        os.chdir(p)
        self.line(os.getcwd(), "good")

    @command("ls", "list a folder", "ls [path]", group="Files", aliases=("dir",))
    def c_ls(self, arg):
        p = expand_path(arg or ".")
        try:
            entries = list(os.scandir(p))
        except OSError as e:
            self.line(f"Can't read {p}: {e.strerror}", "err")
            return
        entries.sort(key=lambda e: (not e.is_dir(follow_symlinks=False), e.name.lower()))
        self.line(p, "dim")
        for e in entries[:400]:
            try:
                if e.is_dir(follow_symlinks=False):
                    self.w(f"  {e.name}{os.sep}\n", "info")
                else:
                    st = e.stat()
                    when = dt.datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M")
                    self.w(f"  {e.name:<48}", None)
                    self.w(f"{fmt_bytes(st.st_size):>10}   {when}\n", "dim")
            except OSError:
                self.w(f"  {e.name}\n", "dim")
        if len(entries) > 400:
            self.line(f"…{len(entries) - 400} more", "dim")

    @command("tree", "folder tree", "tree [path] [depth]", group="Files")
    def c_tree(self, arg):
        parts = arg.split()
        depth = int(parts.pop()) if parts and parts[-1].isdigit() else 3
        root = expand_path(" ".join(parts) or ".")
        if not os.path.isdir(root):
            self.line(f"No folder at {root}", "err")
            return

        def walk():
            count = [0]

            def rec(path, prefix, level):
                if self.cancel.is_set() or count[0] > 600:
                    return
                try:
                    items = sorted(os.scandir(path), key=lambda e: (not e.is_dir(follow_symlinks=False), e.name.lower()))
                except OSError:
                    return
                for i, e in enumerate(items):
                    last = i == len(items) - 1
                    is_dir = e.is_dir(follow_symlinks=False)
                    self.post(f"  {prefix}{'└── ' if last else '├── '}{e.name}{os.sep if is_dir else ''}\n",
                              "info" if is_dir else "dim")
                    count[0] += 1
                    if is_dir and level < depth:
                        rec(e.path, prefix + ("    " if last else "│   "), level + 1)
            self.plinel(root, "bold")
            rec(root, "", 1)
            if count[0] > 600:
                self.plinel("(stopped at 600 entries — try a smaller depth)", "dim")
        self.job("tree", walk)

    @command("find", "find files by name (wildcards ok)", "find <pattern> [in <path>]", group="Files")
    def c_find(self, arg):
        m = re.match(r"(.+?)\s+in\s+(.+)$", arg)
        pattern, root = (m.group(1), expand_path(m.group(2))) if m else (arg, os.getcwd())
        if not pattern:
            self.line("Usage: find *.pdf in ~/Documents", "err")
            return
        if not any(ch in pattern for ch in "*?["):
            pattern = f"*{pattern}*"
        pat = pattern.lower()

        def walk():
            found = 0
            self.plinel(f"searching {root} for {pattern}  (Ctrl+C to stop)", "dim")
            for dirpath, dirnames, files in os.walk(root):
                if self.cancel.is_set():
                    self.plinel("stopped", "dim")
                    break
                dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in ("node_modules", "__pycache__", "$Recycle.Bin")]
                for f in dirnames + files:
                    if fnmatch.fnmatch(f.lower(), pat):
                        self.post(f"  {os.path.join(dirpath, f)}\n", "info")
                        found += 1
                        if found >= 300:
                            self.plinel("showing the first 300 matches", "dim")
                            return
            self.plinel(f"{found} match{'es' if found != 1 else ''}", "dim")
        self.job("find", walk)

    @command("size", "size of a file or folder", "size <path>", group="Files")
    def c_size(self, arg):
        p = expand_path(arg or ".")
        if not os.path.exists(p):
            self.line(f"Nothing at {p}", "err")
            return

        def measure():
            if os.path.isfile(p):
                total, n = os.path.getsize(p), 1
            else:
                total = n = 0
                for d, _, files in os.walk(p):
                    if self.cancel.is_set():
                        self.plinel("stopped (partial)", "dim")
                        break
                    for f in files:
                        try:
                            total += os.path.getsize(os.path.join(d, f))
                            n += 1
                        except OSError:
                            pass
            self.post("  size  ", "dim")
            self.post(f"{fmt_bytes(total)}", "bold")
            self.post(f"  in {n:,} files\n", "dim")
        self.job("size", measure)

    @command("dupes", "find duplicate files in a folder", "dupes <path>", group="Files")
    def c_dupes(self, arg):
        root = expand_path(arg or ".")
        if not os.path.isdir(root):
            self.line(f"No folder at {root}", "err")
            return

        def scan():
            by_size = {}
            for d, _, files in os.walk(root):
                if self.cancel.is_set():
                    return
                for f in files:
                    fp = os.path.join(d, f)
                    try:
                        sz = os.path.getsize(fp)
                    except OSError:
                        continue
                    if sz > 0:
                        by_size.setdefault(sz, []).append(fp)
            by_hash = {}
            for sz, paths in by_size.items():  # only files with a same-size twin get hashed
                if len(paths) < 2:
                    continue
                for fp in paths:
                    if self.cancel.is_set():
                        self.plinel("stopped", "dim")
                        return
                    h = hashlib.blake2b()
                    try:
                        with open(fp, "rb") as fh:
                            for chunk in iter(lambda: fh.read(1 << 20), b""):
                                h.update(chunk)
                    except OSError:
                        continue
                    by_hash.setdefault((sz, h.hexdigest()), []).append(fp)
            groups = [(k[0], v) for k, v in by_hash.items() if len(v) > 1]
            groups.sort(key=lambda g: -g[0] * (len(g[1]) - 1))
            wasted = sum(sz * (len(v) - 1) for sz, v in groups)
            self.plinel(f"{len(groups)} sets of duplicates, {fmt_bytes(wasted)} reclaimable", "bold")
            for sz, paths in groups[:40]:
                self.plinel(fmt_bytes(sz), "dim")
                for fp in paths:
                    self.post(f"     {fp}\n", "info")
        self.job("dupes", scan)

    def _read_text(self, path, limit=2_000_000):
        with open(path, "rb") as f:
            data = f.read(limit)
        if b"\x00" in data[:4096]:
            raise ValueError("looks like a binary file")
        for enc in ("utf-8-sig", "cp1252", "latin-1"):
            try:
                return data.decode(enc)
            except UnicodeDecodeError:
                continue

    @command("preview", "first lines of a text file", "preview <file> [lines]", group="Files", aliases=("cat",))
    def c_preview(self, arg):
        parts = split_args(arg)
        if not parts:
            self.line("Usage: preview <file> [lines]", "err")
            return
        n = int(parts.pop()) if len(parts) > 1 and parts[-1].isdigit() else 25
        path = expand_path(" ".join(parts))
        try:
            text = self._read_text(path)
        except (OSError, ValueError) as e:
            self.line(f"Can't preview: {e}", "err")
            return
        lines = text.splitlines()
        for i, ln in enumerate(lines[:n], 1):
            self.w(f"  {i:>4}  ", "dim")
            self.w(f"{ln}\n", "info")
        if len(lines) > n:
            self.line(f"…{len(lines) - n} more lines", "dim")

    @command("diff", "compare two text files", "diff <file1> <file2>", group="Files")
    def c_diff(self, arg):
        parts = split_args(arg)
        if len(parts) != 2:
            self.line('Usage: diff a.txt b.txt   (quote paths with spaces)', "err")
            return
        try:
            a, b = (self._read_text(expand_path(p)).splitlines() for p in parts)
        except (OSError, ValueError) as e:
            self.line(f"Can't compare: {e}", "err")
            return
        diff = list(difflib.unified_diff(a, b, parts[0], parts[1], lineterm="", n=1))
        if not diff:
            self.line("The files are identical.", "good")
            return
        for ln in diff[:200]:
            tag = "info" if ln.startswith("+") else "err" if ln.startswith("-") else "dim"
            self.w(f"  {ln}\n", tag)
        if len(diff) > 200:
            self.line(f"…{len(diff) - 200} more lines", "dim")

    @command("zip", "zip a file or folder", "zip <path> [out.zip]", group="Files")
    def c_zip(self, arg):
        parts = split_args(arg)
        if not parts:
            self.line("Usage: zip <path> [out.zip]", "err")
            return
        src = expand_path(parts[0])
        dest = expand_path(parts[1]) if len(parts) > 1 else src.rstrip("\\/") + ".zip"
        if not os.path.exists(src):
            self.line(f"Nothing at {src}", "err")
            return

        def work():
            base = os.path.dirname(src.rstrip("\\/"))
            n = 0
            with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
                if os.path.isfile(src):
                    z.write(src, os.path.basename(src))
                    n = 1
                else:
                    for d, _, files in os.walk(src):
                        for f in files:
                            if self.cancel.is_set():
                                self.plinel("stopped; the zip is incomplete", "err")
                                return
                            fp = os.path.join(d, f)
                            if os.path.abspath(fp) != os.path.abspath(dest):
                                z.write(fp, os.path.relpath(fp, base))
                                n += 1
            self.plinel(f"{n} files → {dest} ({fmt_bytes(os.path.getsize(dest))})", "good")
        self.job("zip", work)

    @command("unzip", "extract a zip", "unzip <file.zip> [folder]", group="Files")
    def c_unzip(self, arg):
        parts = split_args(arg)
        if not parts:
            self.line("Usage: unzip <file.zip> [folder]", "err")
            return
        src = expand_path(parts[0])
        dest = expand_path(parts[1]) if len(parts) > 1 else os.path.splitext(src)[0]

        def work():
            with zipfile.ZipFile(src) as z:
                root = os.path.realpath(dest)
                for m in z.namelist():  # refuse entries that would land outside the folder
                    target = os.path.realpath(os.path.join(root, m))
                    if os.path.commonpath([root, target]) != root:
                        raise ValueError(f"unsafe path inside zip: {m}")
                z.extractall(dest)
                self.plinel(f"{len(z.namelist())} files → {dest}", "good")
        self.job("unzip", work)

    # ── Network ───────────────────────────────────────────────────────────────

    def _host_arg(self, arg, usage):
        host = arg.strip().split()[0] if arg.strip() else ""
        host = re.sub(r"^https?://", "", host).split("/")[0]
        if not valid_host(host):
            self.line(f"Usage: {usage}", "err")
            return None
        return host

    @command("ping", "ping a host", "ping <host>", group="Network")
    def c_ping(self, arg):
        host = self._host_arg(arg, "ping <host>")
        if host:
            self.job("ping", lambda: self._stream(["ping", "-n" if IS_WIN else "-c", "4", host]))

    @command("tracert", "trace the route to a host", "tracert <host>", group="Network", aliases=("traceroute",))
    def c_tracert(self, arg):
        host = self._host_arg(arg, "tracert <host>")
        if host:
            args = ["tracert", "-d", "-h", "20", host] if IS_WIN else ["traceroute", "-n", "-m", "20", host]
            self.job("tracert", lambda: self._stream(args))

    @command("dns", "look up a domain's addresses", "dns <domain>", group="Network", aliases=("nslookup",))
    def c_dns(self, arg):
        host = self._host_arg(arg, "dns <domain>")
        if not host:
            return

        def look():
            addrs = sorted({ai[4][0] for ai in socket.getaddrinfo(host, None)})
            for a in addrs:
                self.post(f"  {host}  ", "dim")
                self.post(f"{a}\n", "info")
        self.job("dns", look)

    @command("whois", "domain registration info", "whois <domain>", group="Network")
    def c_whois(self, arg):
        host = self._host_arg(arg, "whois <domain>")
        if not host:
            return

        def look():  # RDAP is the modern JSON replacement for whois and works on any OS
            req = urllib.request.Request(f"https://rdap.org/domain/{host}", headers={"Accept": "application/rdap+json"})
            try:
                with urllib.request.urlopen(req, timeout=10) as r:
                    d = json.load(r)
            except urllib.error.HTTPError as e:
                self.plinel("No registration record found." if e.code == 404 else f"Lookup failed ({e.code}).", "err")
                return
            ev = {e.get("eventAction"): e.get("eventDate", "")[:10] for e in d.get("events", [])}
            registrar = ""
            for ent in d.get("entities", []):
                if "registrar" in ent.get("roles", []):
                    for item in (ent.get("vcardArray") or [None, []])[1]:
                        if item[0] == "fn":
                            registrar = item[3]
            rows = [("domain", d.get("ldhName", host).lower()), ("registrar", registrar),
                    ("created", ev.get("registration", "")), ("expires", ev.get("expiration", "")),
                    ("updated", ev.get("last changed", "")),
                    ("status", ", ".join(d.get("status", []))),
                    ("nameservers", ", ".join(ns.get("ldhName", "").lower() for ns in d.get("nameservers", [])))]
            for k, v in rows:
                if v:
                    self.post(f"  {k:<12}", "dim")
                    self.post(f"{v}\n", "info")
        self.job("whois", look)

    COMMON_PORTS = {21: "ftp", 22: "ssh", 25: "smtp", 53: "dns", 80: "http", 110: "pop3", 143: "imap",
                    443: "https", 445: "smb", 3306: "mysql", 3389: "rdp", 5432: "postgres", 5900: "vnc",
                    6379: "redis", 8080: "http-alt", 8443: "https-alt", 27017: "mongodb"}

    @command("ports", "check which common ports are open on a host you own", "ports <host> [22,80,443]",
             group="Network")
    def c_ports(self, arg):
        parts = arg.split()
        host = self._host_arg(parts[0] if parts else "", "ports <host> [port,port]")
        if not host:
            return
        ports = sorted(self.COMMON_PORTS)
        if len(parts) > 1:
            ports = [int(p) for p in re.split(r"[,\s]+", " ".join(parts[1:])) if p.isdigit() and 0 < int(p) < 65536][:64]

        def probe(port):
            try:
                with socket.create_connection((host, port), timeout=0.8):
                    return port, True
            except OSError:
                return port, False

        def scan():
            with ThreadPoolExecutor(max_workers=32) as ex:
                results = list(ex.map(probe, ports))
            opened = [p for p, ok in results if ok]
            for p, ok in results:
                self.post(f"  {p:>5} {self.COMMON_PORTS.get(p, ''):<10}", "dim")
                self.post("open\n" if ok else "closed\n", "info" if ok else "dim")
            self.plinel(f"{len(opened)} open", "bold")
        self.job("ports", scan)

    @command("speedtest", "internet speed (needs speedtest-cli or Ookla speedtest)", group="Network")
    def c_speedtest(self, arg):
        exe = shutil.which("speedtest") or shutil.which("speedtest-cli")
        if not exe:
            self.line("Install one first: pip install speedtest-cli", "err")
            return
        args = [exe, "--simple"] if "cli" in os.path.basename(exe) else [exe, "--accept-license", "--accept-gdpr"]
        self.line("Testing, this takes about 30 seconds…", "dim")
        self.job("speedtest", lambda: self._stream(args, timeout=120))

    # ── Security ──────────────────────────────────────────────────────────────

    @command("lock", "password lock screen", "lock set | now | after <minutes|off> | clear | recovery | strict on|off", group="Security",
             complete=lambda a, h: ["set", "now", "after", "clear", "recovery", "strict"])
    def c_lock(self, arg):
        sub, _, rest = arg.partition(" ")
        has = bool(self.cfg.get("lock_hash"))
        if sub == "set":
            if rest.strip():
                self.line("Type the password at the masked prompt instead, so it isn't saved in history.", "dim")
            self._ask_new_password()
        elif sub == "now" or (sub == "" and has):
            if has:
                self.root.after(150, self.show_lock)
            else:
                self.line("No password yet: lock set", "err")
        elif sub == "clear":
            if not has:
                self.line("There's no lock set.", "dim")
            elif self.cfg.get("vault"):
                self.line("The vault is protected by this password. Empty it first (vault list, vault rm).", "err")
            else:
                def clear():
                    self.cfg.update(lock_hash="", recovery_hash="", vault_keys={})
                    self.vault_master = None
                    self.save()
                    self.line("Lock removed.", "good")
                self.confirm("Remove the password lock?", clear)
        elif sub == "recovery":
            if not has:
                self.line("Set a password first: lock set", "err")
                return

            def regen(pw):
                if not verify_password(pw, self.cfg["lock_hash"]):
                    self.line("Wrong password.", "err")
                    return
                if Fernet and self.vault_master is None:
                    self.vault_master = unwrap_key(self.cfg.get("vault_keys", {}).get("pw"), pw)
                self.set_password(pw, fresh_recovery=True)
            self.ask("current password: ", regen, secret=True)
        elif sub == "after":
            m = re.match(r"\d+", rest.strip())
            if not m and rest.strip().lower() not in ("off", "never"):
                self.line("Say how many minutes, like  lock after 10,  or  lock after off.", "err")
                return
            self.cfg["lock_after"] = mins = min(600, int(m.group())) if m else 0
            self.save()
            self.line(f"ARCH locks after {mins} minute{'s' if mins != 1 else ''} without the keyboard or mouse. It waits while you "
                      "play a game or watch something." if mins else "ARCH won't lock by itself.", "good")
            if mins and not has:
                self.line("It needs a password first: lock set", "err")
        elif sub == "strict":
            on = rest.strip().lower() in ("on", "true", "1", "yes")
            self.cfg["strict_lock"] = on
            self.save()
            self.line(f"Strict lock {'on: the Windows key and Alt+Tab are blocked while locked' if on else 'off'}.", "good")
            if on and not keyboard:
                self.line("Strict mode needs the keyboard package: pip install keyboard", "dim")
        else:
            self.kv("lock", "on" if has else "off", tag="info" if has else "dim")
            mins = self.cfg.get("lock_after", 0)
            self.kv("by itself", f"after {mins} min away" if mins and has else "off (lock after 10)")
            self.kv("strict", "on" if self.cfg.get("strict_lock", True) else "off")
            self.line("ARCH's lock hides your screen; it isn't a replacement for your Windows sign-in.", "dim")

    # ── Look & feel ───────────────────────────────────────────────────────────

    @command("theme", "change colors: a gallery with live previews, your own themes, day/night switching",
             "theme | theme <name|random|windows|list> | theme edit [name] | theme auto on|off|day <name>|night <name>|hours <7> <19> | "
             "theme create <name> <7 hex colors> | theme export|import|rm",
             group="Look & feel", complete=lambda a, h: list(all_themes(a.cfg)) + ["random", "windows", "list", "auto", "edit", "create"])
    def c_theme(self, arg):
        themes = all_themes(self.cfg)
        parts = arg.split()
        if not parts and self._capture is None and not self._remote_ctx:
            self.open_theme_gallery()
            return
        if parts and parts[0] == "windows":
            acc = windows_accent()
            if not acc:
                self.line("Couldn't read the Windows accent colour.", "err")
                return
            self.cfg.setdefault("custom_themes", {})["windows"] = theme_from_accent(bright_accent(acc))
            self.save()
            self.c_theme("windows")
            return
        if parts and parts[0] == "auto":
            auto = self.cfg.setdefault("theme_auto", {"from": 7, "to": 19})
            if len(parts) >= 3 and parts[1] in ("day", "night") and parts[2] in themes:
                auto[parts[1]] = parts[2]
                auto["on"] = bool(auto.get("day") and auto.get("night"))
            elif len(parts) == 4 and parts[1] == "hours" and parts[2].isdigit() and parts[3].isdigit():
                auto["from"], auto["to"] = int(parts[2]) % 24, int(parts[3]) % 24
            elif len(parts) == 2 and parts[1] in ("on", "off"):
                if parts[1] == "on" and not (auto.get("day") and auto.get("night")):
                    self.line("Pick both first: theme auto day <name> · theme auto night <name>", "err")
                    return
                auto["on"] = parts[1] == "on"
            self.save()
            self._theme_auto_tick()
            self.kv("day/night", "on" if auto.get("on") else "off")
            self.kv("day", f"{auto.get('day', '—')} from {auto.get('from', 7)}:00")
            self.kv("night", f"{auto.get('night', '—')} from {auto.get('to', 19)}:00")
            return
        if parts == ["list"]:
            parts, arg = [], ""
        if parts and parts[0] == "edit":
            self.open_theme_editor(parts[1] if len(parts) > 1 else None)
            return
        if parts and parts[0] in ("export", "import", "rm"):
            self._theme_file_cmd(parts)
            return
        if parts and parts[0] == "create":
            if len(parts) != 9 or not all(HEX_RE.match(c) for c in parts[2:]):
                self.line("Usage: theme create <name> " + " ".join(f"<{k}>" for k in THEME_KEYS), "err")
                self.line("example: theme create ocean #001018 #4fd1ff #1d5a75 #ff5566 #ffd27a #00141f #4fd1ff", "dim")
                return
            self.cfg["custom_themes"][parts[1]] = dict(zip(THEME_KEYS, parts[2:]))
            self.save()
            self.c_theme(parts[1])
            return
        name = random.choice([t for t in themes if t != self.cfg["theme"]]) if arg == "random" else arg
        if name in themes:
            self.cfg["theme"] = name
            self.apply_theme(name)
            auto = self.cfg.get("theme_auto") or {}
            paused = auto.get("on") and name not in (auto.get("day"), auto.get("night"))
            if paused:
                auto["on"] = False                                    # chosen by hand: stop switching it back
            self.save()
            self.w("  theme ", "dim")
            self.w(f"{name}\n", "info")
            if paused:
                self.line("Day/night switching paused (theme auto on resumes it).", "dim")
            return
        if arg:
            self.line(f"No theme called {arg}.", "err")
        for t, th in themes.items():
            self.w(f"  {'●' if t == self.cfg['theme'] else ' '} {t:<10}", "info")
            self.w(" ".join(th[k] for k in THEME_KEYS) + "\n", "dim")

    @command("font", "font size or family", "font <size> | font family <name> | font list", group="Look & feel")
    def c_font(self, arg):
        if arg.isdigit():
            size = max(8, min(32, int(arg)))
            self.cfg["font_size"] = size
            self._set_font(size=size)
            self.save()
            self.line(f"Font size {size}.", "good")
        elif arg.startswith("family "):
            fam = arg[7:].strip()
            fams = {f.lower(): f for f in tkfont.families(self.root)}
            if fam.lower() not in fams:
                close = fuzzy_match(fam, fams.values(), 5)
                self.line(f"Font not found. Close: {', '.join(close)}" if close else "Font not found.", "err")
                return
            self.cfg["font_family"] = fams[fam.lower()]
            self._set_font(family=fams[fam.lower()])
            self.save()
            self.line(f"Font {fams[fam.lower()]}.", "good")
        elif arg == "list":
            mono = sorted({f for f in tkfont.families(self.root) if re.search(r"mono|code|consol|courier|cascadia", f, re.I)})
            self._columns(mono)
        else:
            self.kv("font", f"{self.family} {self.f_main.cget('size')}")

    @command("opacity", "window transparency", "opacity <20-100>", group="Look & feel")
    def c_opacity(self, arg):
        if not arg.isdigit():
            self.kv("opacity", f"{self.cfg.get('opacity', 100)}%")
            return
        val = max(20, min(100, int(arg)))
        self.cfg["opacity"] = val
        self._apply_opacity(val)
        self.save()
        self.line(f"Opacity {val}%.", "good")

    @command("topmost", "keep ARCH above other windows", "topmost [on|off]", group="Look & feel")
    def c_topmost(self, arg):
        on = (not self.cfg.get("topmost")) if not arg else arg.lower() in ("on", "true", "1")
        self.cfg["topmost"] = on
        self.root.attributes("-topmost", on)
        self.save()
        self.line(f"Always on top {'on' if on else 'off'}.", "good")

    @command("prompt", "change the prompt text", "prompt <text>", group="Look & feel")
    def c_prompt(self, arg):
        text = (arg or "arch~$") + " "
        self.cfg["prompt_text"] = text
        self.prompt_lbl.configure(text=text)
        self.save()
        self.line(f"Prompt is now: {text}", "good")

    @command("mood", "a little status in the top bar", "mood <text|emoji> | mood clear", group="Look & feel")
    def c_mood(self, arg):
        mood = "" if arg in ("", "clear") else arg
        self.cfg["mood"] = mood
        self.mood_lbl.configure(text=mood)
        self.save()
        self.line(f"Mood {mood}" if mood else "Mood cleared.", "good")

    @command("motd", "message shown at startup", "motd <text> | motd clear", group="Look & feel")
    def c_motd(self, arg):
        self.cfg["motd"] = "" if arg == "clear" else arg
        self.save()
        self.line(f"Startup message: {arg}" if arg and arg != "clear" else "Startup message cleared.", "good")

    @command("quote", "random startup quotes", "quote [add <text> | rm <n>]", group="Look & feel", aliases=("quotes",))
    def c_quote(self, arg):
        qs = self.cfg.setdefault("splash_quotes", [])
        if arg.startswith("add "):
            qs.append(arg[4:].strip())
            self.save()
            self.line(f"Added quote {len(qs)}.", "good")
        elif arg.startswith("rm ") and arg[3:].strip().isdigit() and 1 <= int(arg[3:]) <= len(qs):
            qs.pop(int(arg[3:]) - 1)
            self.save()
            self.line("Removed.", "good")
        elif not arg:
            if not qs:
                self.line("No quotes yet: quote add <text>", "dim")
            for i, q in enumerate(qs, 1):
                self.w(f"  {i:>2}. ", "dim")
                self.w(f"{q}\n", "info")
        else:
            self.line(COMMANDS["quote"].usage, "err")

    @command("cursor", "block or thin text cursor", "cursor block|ibeam", group="Look & feel",
             complete=lambda a, h: ["block", "ibeam"])
    def c_cursor(self, arg):
        if arg not in ("block", "ibeam"):
            self.line("Usage: cursor block | cursor ibeam", "err")
            return
        self.cfg["cursor"] = arg
        self._apply_cursor()
        self.save()
        self.line(f"Cursor {arg}.", "good")

    @command("hotkey", "global show/hide shortcut", "hotkey [ctrl+space | off]", group="Look & feel")
    def c_hotkey(self, arg):
        if not keyboard:
            self.line("Global hotkeys need the keyboard package: pip install keyboard", "err")
            return
        if arg:
            self.cfg["hotkey"] = "" if arg == "off" else arg.lower()
            self._register_hotkey()
            if arg != "off" and self.hotkey_handle is None:
                self.line(f"Couldn't register {arg}. Try a combo like ctrl+alt+a.", "err")
                return
            self.save()
        self.kv("hotkey", self.cfg.get("hotkey") or "off")

    @command("autoclose", "hide ARCH after launching an app", "autoclose on|off", group="Look & feel")
    def c_autoclose(self, arg):
        on = (not self.cfg.get("autoclose")) if not arg else arg.lower() in ("on", "true", "1")
        self.cfg["autoclose"] = on
        self.save()
        self.line(f"Auto-hide after launch {'on' if on else 'off'}.", "good")

    @command("screensaver", "matrix screensaver after idle time", "screensaver <seconds> | off", group="Look & feel")
    def c_screensaver(self, arg):
        if arg == "off":
            self.cfg["inactivity_screensaver"] = 0
        elif arg.isdigit():
            self.cfg["inactivity_screensaver"] = max(30, int(arg))
        else:
            v = self.cfg.get("inactivity_screensaver", 0)
            self.kv("screensaver", f"after {v}s idle" if v else "off")
            return
        self.save()
        v = self.cfg["inactivity_screensaver"]
        self.line(f"Screensaver after {v}s idle." if v else "Screensaver off.", "good")

    PROFILE_KEYS = ("theme", "favorites", "aliases", "font_size", "font_family", "opacity", "prompt_text",
                    "mood", "motd", "cursor", "topmost", "autoclose")

    @command("profile", "save and switch whole setups", "profile save|load|rm <name> | profile list",
             group="Look & feel", complete=lambda a, h: ["save", "load", "rm", "list"] if not h else list(a.cfg["profiles"]))
    def c_profile(self, arg):
        profiles = self.cfg.setdefault("profiles", {})
        sub, _, name = arg.partition(" ")
        name = name.strip()
        if sub == "save" and name:
            profiles[name] = {k: _copy(self.cfg.get(k)) for k in self.PROFILE_KEYS}
            self.cfg["active_profile"] = name
            self.save()
            self.line(f"Saved profile {name}.", "good")
        elif sub == "load" and name:
            if name not in profiles:
                self.line(f"No profile {name}.", "err")
                return
            for k, v in profiles[name].items():
                if k in self.PROFILE_KEYS:
                    self.cfg[k] = _copy(v)
            self.cfg["active_profile"] = name
            self.save()
            if self.cfg["theme"] in all_themes(self.cfg):
                self.apply_theme(self.cfg["theme"])
            self._set_font(family=self.cfg.get("font_family") or None, size=int(self.cfg.get("font_size", 13)))
            self._apply_opacity(self.cfg.get("opacity", 100))
            self.root.attributes("-topmost", bool(self.cfg.get("topmost")))
            self.prompt_lbl.configure(text=self.cfg.get("prompt_text", "arch~$ "))
            self.mood_lbl.configure(text=self.cfg.get("mood", ""))
            self.line(f"Loaded profile {name}.", "good")
        elif sub == "rm" and name:
            if profiles.pop(name, None) is not None:
                self.save()
                self.line(f"Deleted profile {name}.", "good")
        elif sub in ("", "list"):
            if not profiles:
                self.line("No profiles yet: profile save work", "dim")
            for p in profiles:
                self.w(f"  {'●' if p == self.cfg.get('active_profile') else ' '} {p}\n", "info")
        else:
            self.line(COMMANDS["profile"].usage, "err")
