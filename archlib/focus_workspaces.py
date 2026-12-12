"""ARCH · focus mode (block distractions for a while) and workspaces (save and switch whole setups)."""


FOCUS_DEFAULT_BLOCK = ["discord", "steam", "epicgameslauncher", "youtube.com", "reddit.com", "x.com", "twitter.com",
                       "instagram.com", "tiktok.com", "twitch.tv", "netflix.com"]


def site_blocked(url, block):
    host = urllib.parse.urlparse(url).netloc.lower().split(":")[0]
    return next((b for b in block if "." in b and (host == b or host.endswith("." + b))), None)


class _FocusMixin:
    # ── focus mode ──

    def focus_blocklist(self):
        return self.cfg.setdefault("focus_block", list(FOCUS_DEFAULT_BLOCK))

    def start_focus(self, minutes, label="", from_pomo=False):
        self.end_focus(quiet=True)
        self.focus = {"start": time.time(), "end": time.time() + minutes * 60, "label": label, "closed": {},
                      "blocked_sites": 0, "pomo": from_pomo, "soft": self.cfg.get("focus_soft", False)}
        self.ui_sound.play("lock")
        self.event(f"focus started: {minutes} min{' · ' + label if label else ''}", "info")
        self.line(f"◎ Focus for {minutes} min{' on ' + label if label else ''}. "
                  f"{'Distractions get a nudge.' if self.focus['soft'] else 'Distracting apps get closed'} · focus stop ends it.", "good")
        self._focus_sweep()
        self._refresh_status()

    def end_focus(self, quiet=False, done=False):
        f, self.focus = self.focus, None
        if not f:
            return
        mins = max(0, int((min(time.time(), f["end"]) - f["start"]) // 60))
        self.cfg.setdefault("stats", {})["focus_minutes"] = self.cfg.get("stats", {}).get("focus_minutes", 0) + mins
        self.save()
        if quiet:
            return
        closed = ", ".join(f"{k} ×{v}" if v > 1 else k for k, v in f["closed"].items()) or "nothing"
        summary = f"{mins} min focused · closed: {closed} · sites stopped: {f['blocked_sites']}"
        self.event(("focus done: " if done else "focus ended: ") + summary, "info")
        self.toast("Focus complete" if done else "Focus ended", summary, "◎")
        self.ui_sound.play("granted" if done else "unlock")
        self.line(("◎ Done! " if done else "◎ Focus ended. ") + summary, "good")
        if self.overlay and self.overlay.get("kind") == "focus":
            self.close_overlay()
        self._refresh_status()

    def _focus_tick(self):
        """Called every second from the main tick."""
        f = self.focus
        if not f:
            return
        if time.time() >= f["end"]:
            self.end_focus(done=True)
            return
        if int(time.time()) % 5 == 0:
            self._focus_sweep()

    def _focus_sweep(self):
        f = self.focus
        if not f or not psutil:
            return
        apps = [b for b in self.focus_blocklist() if "." not in b]
        if not apps:
            return

        def work():
            hits = []
            me = os.getpid()
            for p in psutil.process_iter(["name", "pid"]):
                try:
                    name = (p.info["name"] or "").lower()
                    if p.info["pid"] == me:
                        continue
                    tok = next((a for a in apps if a.lower() in name), None)
                    if tok:
                        hits.append((tok, p))
                except (psutil.Error, KeyError):
                    continue
            self.call(self._focus_hits, hits)
        threading.Thread(target=work, daemon=True).start()

    def _focus_hits(self, hits):
        f = self.focus
        if not f or not hits:
            return
        seen = set()
        for tok, p in hits:
            if f["soft"]:
                if tok not in seen and time.time() - f.get(f"nudged_{tok}", 0) > 120:
                    f[f"nudged_{tok}"] = time.time()
                    self.toast("Focus", f"{tok} is open. Back to it?", "◎")
                seen.add(tok)
                continue
            try:
                p.terminate()
                if tok not in seen:
                    f["closed"][tok] = f["closed"].get(tok, 0) + 1
                    self.toast("Focus", f"Closed {tok} · {fmt_secs(f['end'] - time.time())} left", "◎")
                seen.add(tok)
            except Exception:
                pass

    def focus_allows_url(self, url):
        """False (and a message) when focus mode blocks this site."""
        f = self.focus
        if not f:
            return True
        hit = site_blocked(url, self.focus_blocklist())
        if not hit:
            return True
        f["blocked_sites"] += 1
        if f["soft"]:
            self.toast("Focus", f"{hit} is on your focus list", "◎")
            return True
        self.toast("Blocked for focus", f"{hit} · {fmt_secs(f['end'] - time.time())} left", "◎")
        self.ui_sound.play("error")
        return False

    def focus_screen(self):
        P = self.P
        c = tk.Canvas(self.body, bg=P["bg"], highlightthickness=0)
        ov = self.open_overlay("focus", c)

        def draw():
            if self.overlay is not ov:
                return
            f = self.focus
            c.delete("all")
            W, H = max(c.winfo_width(), 600), max(c.winfo_height(), 400)
            if not f:
                c.create_text(W / 2, H / 2, text="not focusing · focus 25m starts", font=self.f_main, fill=P["dim"])
            else:
                left = max(0, f["end"] - time.time())
                total = f["end"] - f["start"]
                c.create_text(W / 2, H / 2 - 70, text="focus" + (f" · {f['label']}" if f["label"] else ""),
                              font=self.f_main, fill=P["dim"])
                c.create_text(W / 2, H / 2, text=fmt_secs(left), font=(self.f_big.cget("family"), -int(min(W, H) * 0.16), "bold"),
                              fill=P["fg"])
                bw = min(560, W - 120)
                c.create_rectangle(W / 2 - bw / 2, H / 2 + 70, W / 2 + bw / 2, H / 2 + 76, outline=P["dim"])
                c.create_rectangle(W / 2 - bw / 2, H / 2 + 70, W / 2 - bw / 2 + bw * (1 - left / total), H / 2 + 76,
                                   fill=P["fg"], outline="")
                closed = sum(f["closed"].values())
                c.create_text(W / 2, H / 2 + 104, font=self.f_small, fill=P["dim"],
                              text=f"{closed} app{'s' if closed != 1 else ''} closed · {f['blocked_sites']} site{'s' if f['blocked_sites'] != 1 else ''} stopped · esc hides · focus stop ends")
            ov["after"] = self.root.after(500, draw)
        c.bind("<Configure>", lambda e: draw())
        draw()

    @command("focus", "block distractions for a while (apps get closed, sites stopped)",
             "focus [25m] [what] | stop | show | block [add|rm <app or site>] | soft on|off | pomo on|off",
             group="Productivity", complete=lambda a, h: ["stop", "show", "block", "soft", "pomo"])
    def c_focus(self, arg):
        sub, _, rest = arg.partition(" ")
        rest = rest.strip()
        if sub == "stop":
            if not self.focus:
                self.line("Not focusing.", "dim")
            self.end_focus()
            return
        if sub == "show":
            self.focus_screen()
            return
        if sub == "block":
            bl = self.focus_blocklist()
            act, _, item = rest.partition(" ")
            item = item.strip().lower().replace("https://", "").replace("http://", "").strip("/")
            if act == "add" and item:
                if item not in bl:
                    bl.append(item)
                self.save()
                self.line(f"Added {item}.", "good")
            elif act == "rm" and item:
                self.cfg["focus_block"] = [b for b in bl if b != item]
                self.save()
                self.line(f"Removed {item}.", "good")
            apps = [b for b in self.focus_blocklist() if "." not in b]
            sites = [b for b in self.focus_blocklist() if "." in b]
            self.kv("apps", ", ".join(apps) or "none")
            self.kv("sites", ", ".join(sites) or "none")
            self.line("apps get closed if opened during focus · sites are stopped in ARCH's browser and player", "dim")
            return
        if sub in ("soft", "pomo") and rest in ("on", "off"):
            self.cfg["focus_soft" if sub == "soft" else "focus_with_pomo"] = rest == "on"
            self.save()
            self.line({"soft": "Focus will only nudge, not close things." if rest == "on" else "Focus closes distracting apps.",
                       "pomo": "Pomodoro focus phases turn on focus mode." if rest == "on" else "Pomodoro stays separate."}[sub], "good")
            return
        if not arg:
            f = self.focus
            if f:
                self.kv("focusing", f"{fmt_secs(f['end'] - time.time())} left" + (f" · {f['label']}" if f["label"] else ""))
            else:
                self.line("focus 25m starts a session · focus block shows what gets blocked", "dim")
            return
        m = re.match(r"(\d+(?:\.\d+)?\s*[hm]?(?:\s*\d+\s*m)?)\s*(.*)", arg)
        secs = None
        if m:
            try:
                secs = parse_duration(m.group(1).replace(" ", "")) if re.search(r"[hm]", m.group(1)) else float(m.group(1)) * 60
            except (ValueError, TypeError):
                secs = None
        if not secs:
            secs, label = 25 * 60, arg
        else:
            label = m.group(2)
        self.start_focus(max(1, int(secs // 60)), label.strip())

    # ── workspaces ──

    def _ws_capture(self):
        tabs = []
        br = self.browser
        if br:
            for t in br["tabs"]:
                u = t["url"]
                if t.get("own"):                          # your browser keeps track of its own tabs
                    continue
                if u.startswith("http://127.0.0.1"):
                    u = "arch://" + urllib.parse.urlparse(u).path.strip("/")
                tabs.append(u)
        wins = [{k: v for k, v in w.items() if k != "id"} for w in self.app_windows]
        return {"windows": wins, "tabs": tabs, "commands": [], "close": []}

    def ws_open(self, name):
        ws = self.cfg.get("workspaces", {}).get(name)
        if not ws:
            self.line(f"No workspace called {name}. ws lists them.", "err")
            return
        for w in list(self.app_wins.values()):            # replace ARCH's app windows with the saved ones
            if w.alive:
                w.close()
        self.app_wins.clear()
        for spec in ws.get("windows", []):
            spec = dict(spec, id=secrets.token_hex(4))
            if spec.get("app") in ARCH_APPS:
                self.app_windows.append(spec)
        self.save_windows()
        self._restore_app_windows()
        tabs = ws.get("tabs") or []
        if tabs:
            def real(u):
                return self._hub_url("/" + u[7:]) if u.startswith("arch://") else u
            self.close_browser()
            self.open_browser(real(tabs[0]))
            for k, u in enumerate(tabs[1:]):
                self.root.after(1200 + k * 400, lambda u=u: self.browser_new_tab(real(u)))
        for tok in ws.get("close", []):
            if psutil:
                for p in psutil.process_iter(["name"]):
                    try:
                        if tok.lower() in (p.info["name"] or "").lower() and p.pid != os.getpid():
                            p.terminate()
                    except psutil.Error:
                        pass
        for k, cmd in enumerate(ws.get("commands", [])):
            self.root.after(300 + k * 300, lambda c_=cmd: self.execute(c_))
        self.cfg["workspace_current"] = name
        self.save()
        self.ui_sound.play("launch")
        self.toast("Workspace", name, "▦")
        self.bump("workspaces")

    @command("ws", "workspaces: save a whole setup and switch to it", "ws [name] | save <name> | add <name> <command> | close <name> <app> | show <name> | rm <name>",
             group="Apps", aliases=("workspace",), complete=lambda a, h: ["save", "add", "close", "show", "rm"] + list(a.cfg.get("workspaces", {})))
    def c_ws(self, arg):
        spaces = self.cfg.setdefault("workspaces", {})
        sub, _, rest = arg.partition(" ")
        rest = rest.strip()
        if sub == "save" and rest:
            old = spaces.get(rest, {})
            ws = self._ws_capture()
            ws["commands"], ws["close"] = old.get("commands", []), old.get("close", [])
            spaces[rest] = ws
            self.save()
            self.line(f"Saved workspace {rest}: {len(ws['windows'])} window{'s' if len(ws['windows']) != 1 else ''}, "
                      f"{len(ws['tabs'])} tab{'s' if len(ws['tabs']) != 1 else ''}.", "good")
            self.line(f"add things to do when it opens: ws add {rest} vol 30 · ws add {rest} play portal · ws close {rest} discord", "dim")
            return
        if sub in ("add", "close") and rest:
            name, _, what = rest.partition(" ")
            if name not in spaces or not what.strip():
                self.line(f"Usage: ws {sub} <workspace> <{'command' if sub == 'add' else 'app'}> (save it first: ws save {name})", "err")
                return
            spaces[name]["commands" if sub == "add" else "close"].append(what.strip())
            self.save()
            self.line(f"{name} will {'run' if sub == 'add' else 'close'}: {what.strip()}", "good")
            return
        if sub == "rm" and rest:
            if spaces.pop(rest, None) is None:
                self.line(f"No workspace called {rest}.", "err")
                return
            self.save()
            self.line(f"Removed {rest}.", "good")
            return
        if sub == "show" and rest in spaces:
            ws = spaces[rest]
            self.w(f"  {rest}\n", "bold")
            self.kv("windows", ", ".join(w["app"] for w in ws.get("windows", [])) or "none")
            self.kv("tabs", ", ".join(ws.get("tabs", [])) or "none")
            self.kv("runs", " · ".join(ws.get("commands", [])) or "nothing")
            self.kv("closes", ", ".join(ws.get("close", [])) or "nothing")
            return
        if arg and arg in spaces:
            self.ws_open(arg)
            return
        if arg:
            self.line(f"No workspace called {arg}. ws save {arg} saves what's open now.", "err")
            return
        if not spaces:
            self.line("No workspaces yet. Set things up (app windows, browser tabs), then: ws save homework", "dim")
            return
        cur = self.cfg.get("workspace_current")
        for n, ws in spaces.items():
            self.w(f"  {'▸' if n == cur else ' '} {n:<16}", "info" if n == cur else None)
            self.w(f"{len(ws.get('windows', []))} windows · {len(ws.get('tabs', []))} tabs · "
                   f"{len(ws.get('commands', []))} commands\n", "dim")
        self.line("ws <name> switches · ws show <name> · ws save <name>", "dim")

