"""ARCH · theme editor (live preview, export/import) and accessibility (large text, high contrast, read aloud)."""

import colorsys


def hex_to_hls(h):
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return colorsys.rgb_to_hls(r, g, b)


def hls_to_hex(hh, ll, ss):
    r, g, b = colorsys.hls_to_rgb(hh % 1.0, max(0.0, min(1.0, ll)), max(0.0, min(1.0, ss)))
    return "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))


def theme_from_accent(fg):
    """A whole matching theme from one main colour."""
    h, l, s = hex_to_hls(fg)
    return {"bg": hls_to_hex(h, 0.05, min(s, 0.35)), "fg": fg, "dim": hls_to_hex(h, max(0.25, l * 0.55), s * 0.6),
            "err": hls_to_hex(0.11 if (h < 0.06 or h > 0.92) else 0.0, 0.6, 0.85),   # red, or orange for red themes
            "info": hls_to_hex(h + 0.45, 0.65, 0.75), "bar": hls_to_hex(h, 0.08, min(s, 0.3)), "graph": fg}


HIGH_CONTRAST = {"bg": "#000000", "fg": "#ffffff", "dim": "#cfcfcf", "err": "#ff7070", "info": "#ffd400",
                 "bar": "#000000", "graph": "#ffffff"}
BUILTIN_THEMES["contrast"] = HIGH_CONTRAST


class Speaker:
    """Reads text aloud with the voice built into Windows (one PowerShell process, fed line by line)."""
    def __init__(self, rate=0):
        self.proc, self.rate = None, rate

    def _start(self):
        if self.proc and self.proc.poll() is None:
            return True
        if IS_WIN:
            ps = ("Add-Type -AssemblyName System.Speech;$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"
                  f"$s.Rate={int(self.rate)};"
                  "while(($l=[Console]::In.ReadLine()) -ne $null){$s.SpeakAsyncCancelAll();if($l){[void]$s.SpeakAsync($l)}}")
            args = ["powershell", "-NoProfile", "-Command", ps]
        elif shutil.which("espeak"):
            args = None                                       # espeak takes one utterance per run (see say)
        else:
            return False
        if args:
            try:
                self.proc = subprocess.Popen(args, stdin=subprocess.PIPE, text=True, encoding="utf-8",
                                             creationflags=NO_WINDOW)
            except OSError:
                self.proc = None
                return False
        return True

    def say(self, text):
        text = re.sub(r"\s+", " ", re.sub(r"[│─═▓░█▸·◈◎⏲◷★☆✓✗→←↑↓]", " ", text)).strip()[:400]
        if not text or not self._start():
            return
        if self.proc:
            try:
                self.proc.stdin.write(text + "\n")
                self.proc.stdin.flush()
            except (OSError, ValueError):
                self.proc = None
        elif shutil.which("espeak"):
            subprocess.Popen(["espeak", text], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def stop(self):
        p, self.proc = self.proc, None
        if p:
            try:
                p.stdin.close()
                p.terminate()
            except Exception:
                pass


def windows_accent():
    """Windows' accent colour as #rrggbb, or None."""
    if not IS_WIN:
        return None
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\DWM") as k:
            v = winreg.QueryValueEx(k, "AccentColor")[0]          # stored as 0xAABBGGRR
        return "#%02x%02x%02x" % (v & 255, (v >> 8) & 255, (v >> 16) & 255)
    except (OSError, ImportError, TypeError):
        return None


def bright_accent(hexc):
    """Lift a dull accent colour so it reads as text on a near-black background."""
    h, l, s = hex_to_hls(hexc)
    return hls_to_hex(h, max(0.55, min(0.7, l)), max(0.65, s))


def theme_for_hour(auto, hour):
    """Which theme the day/night schedule wants at this hour."""
    day_from, night_from = int(auto.get("from", 7)), int(auto.get("to", 19))
    daytime = day_from <= hour < night_from if day_from < night_from else not (night_from <= hour < day_from)
    return auto.get("day") if daytime else auto.get("night")


class _ThemeAccessMixin:
    # ── theme gallery ──

    def open_theme_gallery(self):
        """Every theme as a little preview card. Moving around tries each one on ARCH live."""
        start = self.cfg.get("theme", "green")
        c = tk.Canvas(self.body, bg=self.P["bg"], highlightthickness=0)
        ov = self.open_overlay("themes", c)
        names = [n for n in all_themes(self.cfg) if not n.startswith("_")]
        st = {"sel": names.index(start) if start in names else 0, "hits": [], "top": 0, "msg": "", "chosen": False}
        self.ui_sound.play("show")

        def themes():
            return all_themes(self.cfg)

        def card(x, y, w, h, name, T, on):
            c.create_rectangle(x, y, x + w, y + h, fill=T["bg"], outline=T["fg"] if on else T["dim"], width=3 if on else 1)
            c.create_rectangle(x + 1, y + 1, x + w - 1, y + 22, fill=T["bar"], outline="")
            c.create_text(x + 8, y + 12, text="◈ " + name, anchor="w", font=self.f_small, fill=T["fg"])
            auto = self.cfg.get("theme_auto") or {}
            marks = ("☀" if auto.get("day") == name else "") + ("☾" if auto.get("night") == name else "")
            label = (marks + (" ● in use" if name == start else "")).strip()
            if label:
                c.create_text(x + w - 8, y + 12, anchor="e", font=self.f_small, fill=T["info"], text=label)
            ly = y + 36
            for role, txt in (("dim", "arch~$ play"), ("fg", "▸ launching…"), ("info", "★ free game"), ("err", "✗ error")):
                if ly > y + h - 34:
                    break
                c.create_text(x + 10, ly, text=txt, anchor="w", font=self.f_small, fill=T[role])
                ly += 16
            pts = []
            for k in range(14):
                pts += [x + w * 0.55 + k * (w * 0.4) / 13, y + h - 46 + 16 * math.sin(k / 2.2 + hash(name) % 7)]
            c.create_line(*pts, fill=T["graph"], width=2)
            c.create_rectangle(x + 10, y + h - 26, x + 70, y + h - 8, fill=T["fg"], outline="")
            c.create_text(x + 40, y + h - 17, text="PLAY", font=self.f_small, fill=T["bg"])
            for i, k in enumerate(("bg", "bar", "dim", "fg", "info", "err")):
                c.create_rectangle(x + w - 10 - (6 - i) * 12, y + h - 22, x + w - 10 - (5 - i) * 12 - 2, y + h - 10,
                                   fill=T[k], outline=T["dim"])

        def draw():
            if self.overlay is not ov:
                return
            P = self.P
            c.configure(bg=P["bg"])
            c.delete("all")
            st["hits"] = []
            W, H = max(c.winfo_width(), 700), max(c.winfo_height(), 440)
            c.create_text(36, 32, text="themes", anchor="w", font=self.f_big, fill=P["fg"])
            auto = self.cfg.get("theme_auto") or {}
            sub = (f"day/night on · ☀ {auto.get('day')} from {auto.get('from', 7)}:00 · ☾ {auto.get('night')} from {auto.get('to', 19)}:00"
                   if auto.get("on") else "move around to try each one on · enter keeps it")
            c.create_text(36 + self.f_big.measure("themes") + 24, 34, text=sub, anchor="w", font=self.f_small, fill=P["dim"])
            T_ = themes()
            names[:] = [n for n in T_ if not n.startswith("_")]
            cw, ch, gap = 230, 150, 18
            cols = max(1, int((W - 72 + gap) // (cw + gap)))
            rows_fit = max(1, int((H - 150 + gap) // (ch + gap)))
            row = st["sel"] // cols
            if row < st["top"]:
                st["top"] = row
            elif row >= st["top"] + rows_fit:
                st["top"] = row - rows_fit + 1
            x0 = (W - (cols * cw + (cols - 1) * gap)) / 2
            for i, n in enumerate(names):
                r_, col = divmod(i, cols)
                if not st["top"] <= r_ < st["top"] + rows_fit:
                    continue
                x, y = x0 + col * (cw + gap), 70 + (r_ - st["top"]) * (ch + gap)
                card(x, y, cw, ch, n, T_[n], i == st["sel"])
                st["hits"].append((x, y, x + cw, y + ch, i))
            if st["top"] > 0:
                c.create_text(W - 36, 60, text="▲ more", anchor="e", font=self.f_small, fill=P["dim"])
            if (st["top"] + rows_fit) * cols < len(names):
                c.create_text(W - 36, H - 48, text="▼ more", anchor="e", font=self.f_small, fill=P["dim"])
            if st["msg"]:
                c.create_text(36, H - 48, text=st["msg"], anchor="w", font=self.f_small, fill=P["info"])
            c.create_text(W / 2, H - 18, font=self.f_small, fill=P["dim"],
                          text="arrows try · enter keep · e edit a copy · w Windows accent · r random · d day theme · n night theme · "
                               "a day/night on/off · del delete · esc back")

        def preview():
            n = names[st["sel"]]
            self.apply_theme(n)
            self.ui_sound.play("hack_move1")
            draw()

        def flash(msg):
            st["msg"] = msg
            draw()

        def keep():
            n = names[st["sel"]]
            st["chosen"] = True
            self.cfg["theme"] = n
            auto = self.cfg.get("theme_auto") or {}
            if auto.get("on") and n not in (auto.get("day"), auto.get("night")):
                auto["on"] = False                                    # picking by hand pauses the schedule
            self.save()
            self.ui_sound.play("done")
            self.close_overlay()
            self.line(f"Theme {n}." + ("  (day/night switching paused; theme auto on resumes it)" if auto and not auto.get("on")
                                       and auto.get("day") else ""), "good")

        def add_custom(name, T, msg):
            self.cfg.setdefault("custom_themes", {})[name] = T
            self.save()
            names[:] = [n for n in themes() if not n.startswith("_")]
            st["sel"] = names.index(name)
            preview()
            flash(msg)

        def key(ev):
            ks, ch = ev.keysym, (ev.char or "").lower()
            T_ = themes()
            cw, gap = 230, 18
            cols = max(1, int((max(c.winfo_width(), 700) - 72 + gap) // (cw + gap)))
            moves = {"Left": -1, "Right": 1, "Up": -cols, "Down": cols}
            if ks in moves:
                j = st["sel"] + moves[ks]
                if 0 <= j < len(names):
                    st["sel"] = j
                    preview()
            elif ks in ("Return", "KP_Enter"):
                keep()
            elif ks == "Escape":
                return None
            elif ch == "e":
                n = names[st["sel"]]
                self.close_overlay()
                self.open_theme_editor(n)
            elif ch == "w":
                acc = windows_accent()
                if not acc:
                    flash("couldn't read the Windows accent colour")
                else:
                    add_custom("windows", theme_from_accent(bright_accent(acc)), f"made from your Windows accent colour {acc}")
            elif ch == "r":
                k = 1
                while f"random{k}" in T_:
                    k += 1
                add_custom(f"random{k}", theme_from_accent(hls_to_hex(random.random(), random.uniform(0.55, 0.7), random.uniform(0.75, 1))),
                           "a random theme · r for another, del to drop it")
            elif ch in ("d", "n"):
                auto = self.cfg.setdefault("theme_auto", {"from": 7, "to": 19})
                auto["day" if ch == "d" else "night"] = names[st["sel"]]
                if auto.get("day") and auto.get("night"):
                    auto["on"] = True
                self.save()
                flash(f"{names[st['sel']]} is your {'day' if ch == 'd' else 'night'} theme" +
                      (" · day/night switching is on" if auto.get("on") else f" · now pick a {'night' if ch == 'd' else 'day'} theme"))
            elif ch == "a":
                auto = self.cfg.setdefault("theme_auto", {"from": 7, "to": 19})
                if not (auto.get("day") and auto.get("night")):
                    flash("pick a day theme (d) and a night theme (n) first")
                else:
                    auto["on"] = not auto.get("on")
                    self.save()
                    flash("day/night switching " + ("on" if auto["on"] else "off"))
            elif ks == "Delete":
                n = names[st["sel"]]
                if n in BUILTIN_THEMES:
                    flash("built-in themes stay; you can delete your own")
                else:
                    self.cfg.get("custom_themes", {}).pop(n, None)
                    self.save()
                    names[:] = [x for x in themes() if not x.startswith("_")]
                    st["sel"] = min(st["sel"], len(names) - 1)
                    preview()
                    flash(f"deleted {n}")
            return "break"

        def click(ev):
            c.focus_set()
            for x0, y0, x1, y1, i in st["hits"]:
                if x0 <= ev.x <= x1 and y0 <= ev.y <= y1:
                    if i == st["sel"]:
                        keep()
                    else:
                        st["sel"] = i
                        preview()
                    return

        def gone():
            if not st["chosen"]:
                self.apply_theme(self.cfg.get("theme", start) if self.cfg.get("theme") in themes() else "green")
        ov["on_close"] = gone
        c.bind("<KeyPress>", key)
        c.bind("<Button-1>", click)
        c.bind("<MouseWheel>", lambda e: (st.__setitem__("top", max(0, st["top"] - (1 if e.delta > 0 else -1))), draw()))
        c.bind("<Configure>", lambda e: draw())
        c.focus_set()
        draw()

    def _theme_auto_tick(self):
        """Every minute: follow the day/night schedule."""
        auto = self.cfg.get("theme_auto") or {}
        if not auto.get("on") or (self.overlay and self.overlay.get("kind") in ("themes", "themeedit")):
            return
        want = theme_for_hour(auto, dt.datetime.now().hour)
        if want and want != self.cfg.get("theme") and want in all_themes(self.cfg):
            self.cfg["theme"] = want
            self.apply_theme(want)
            self.save()

    # ── theme editor ──

    def open_theme_editor(self, base=None):
        themes = all_themes(self.cfg)
        start = self.cfg.get("theme", "green")
        src = dict(themes.get(base or start) or themes["green"])
        P0 = self.P
        c = tk.Canvas(self.body, bg=P0["bg"], highlightthickness=0)
        ov = self.open_overlay("themeedit", c)
        st = {"t": src, "sel": 1, "hex": None, "hits": [], "saved": False, "name": base if base and base not in BUILTIN_THEMES else ""}
        names = {"bg": "background", "fg": "main text", "dim": "quiet text", "err": "errors", "info": "highlights",
                 "bar": "bars & panels", "graph": "graphs"}

        def live():
            self.cfg.setdefault("custom_themes", {})["_editing"] = dict(st["t"])
            self.apply_theme("_editing")

        def draw():
            if self.overlay is not ov:
                return
            T = st["t"]
            c.configure(bg=T["bg"])
            c.delete("all")
            W, H = max(c.winfo_width(), 760), max(c.winfo_height(), 460)
            c.create_text(36, 32, text="theme editor", anchor="w", font=self.f_big, fill=T["fg"])
            c.create_text(W / 2, H - 20, font=self.f_small, fill=T["dim"],
                          text="↑↓ pick · ←→ hue · shift+↑↓ vivid · ctrl+↑↓ lighter/darker · type #hex · g match · r random · enter save · esc cancel")
            st["hits"] = []
            y = 84
            for i, k in enumerate(THEME_KEYS):
                on = i == st["sel"]
                if on:
                    c.create_rectangle(26, y - 6, 420, y + 34, outline=T["fg"], fill=mix_color(T["bg"], T["fg"], 0.08))
                c.create_rectangle(40, y, 68, y + 28, fill=T[k], outline=T["dim"])
                c.create_text(84, y + 14, text=names[k], anchor="w", font=self.f_main, fill=T["fg"] if on else T["dim"])
                shown = (st["hex"] + ("█" if int(time.time() * 2) % 2 == 0 else " ")) if on and st["hex"] is not None else T[k]
                c.create_text(404, y + 14, text=shown, anchor="e", font=self.f_main, fill=T["info"] if on else T["dim"])
                st["hits"].append((26, y - 6, 420, y + 34, ("slot", i)))
                y += 48
            bx = 40
            for label, act in (("save as…", "save"), ("g · match", "match"), ("r · random", "random"), ("cancel", "cancel")):
                tw = self.f_main.measure(label) + 24
                c.create_rectangle(bx, y + 10, bx + tw, y + 44, outline=T["fg"], fill=T["fg"] if act == "save" else T["bar"])
                c.create_text(bx + tw / 2, y + 27, text=label, font=self.f_main, fill=T["bg"] if act == "save" else T["fg"])
                st["hits"].append((bx, y + 10, bx + tw, y + 44, (act, None)))
                bx += tw + 10
            # live preview
            px, py, pw = 470, 84, min(W - 506, 620)
            ph = min(H - 130, 420)
            c.create_rectangle(px, py, px + pw, py + ph, fill=T["bg"], outline=T["dim"])
            c.create_rectangle(px, py, px + pw, py + 30, fill=T["bar"], outline="")
            c.create_text(px + 12, py + 15, text="◈ ARCH", anchor="w", font=self.f_small, fill=T["fg"])
            c.create_text(px + pw - 12, py + 15, text="12:34", anchor="e", font=self.f_small, fill=T["dim"])
            lines = [("arch~$ ", "dim", "weather"), ("  sunny, 21°C · light wind", "fg", ""), ("arch~$ ", "dim", "play portal"),
                     ("  ▸ launching Portal 2", "info", ""), ("arch~$ ", "dim", "kill nothing"),
                     ("  no process called nothing", "err", ""), ("  tip: help shows everything", "dim", "")]
            ly = py + 50
            for a, role, b in lines:
                c.create_text(px + 16, ly, text=a, anchor="w", font=self.f_main, fill=T[role])
                if b:
                    c.create_text(px + 16 + self.f_main.measure(a), ly, text=b, anchor="w", font=self.f_main, fill=T["fg"])
                ly += self.f_main.metrics("linespace") + 6
            gy = ly + 20
            pts = []
            for k in range(30):
                pts += [px + 16 + k * (pw - 32) / 29, gy + 40 - 30 * abs(math.sin(k / 4))]
            c.create_line(*pts, fill=T["graph"], width=2)
            c.create_rectangle(px + 16, gy + 64, px + 160, gy + 96, fill=T["fg"], outline=T["fg"])
            c.create_text(px + 88, gy + 80, text="◈ START", font=self.f_bold, fill=T["bg"])
            c.create_rectangle(px + 172, gy + 64, px + 300, gy + 96, outline=T["dim"], fill=T["bar"])
            c.create_text(px + 236, gy + 80, text="button", font=self.f_main, fill=T["fg"])

        def change(fn):
            k = THEME_KEYS[st["sel"]]
            h, l, s = hex_to_hls(st["t"][k])
            st["t"][k] = hls_to_hex(*fn(h, l, s))
            live()
            draw()

        def finish(save_name=None):
            self.cfg.get("custom_themes", {}).pop("_editing", None)
            if save_name:
                self.cfg.setdefault("custom_themes", {})[save_name] = dict(st["t"])
                self.cfg["theme"] = save_name
                self.save()
                self.apply_theme(save_name)
                self.line(f"Saved theme {save_name}. Share it: theme export {save_name}", "good")
            else:
                self.apply_theme(start)
            self.close_overlay()

        def act(a):
            if a == "save":
                self.close_overlay()

                def named(n):
                    n = re.sub(r"[^\w-]", "", n.strip().lower())[:24]
                    if not n or n in BUILTIN_THEMES:
                        self.cfg.get("custom_themes", {}).pop("_editing", None)
                        self.apply_theme(start)
                        self.line("That name won't work (letters and numbers, not a built-in theme name).", "err")
                        return
                    self.cfg.get("custom_themes", {}).pop("_editing", None)
                    self.cfg.setdefault("custom_themes", {})[n] = dict(st["t"])
                    self.cfg["theme"] = n
                    self.save()
                    self.apply_theme(n)
                    self.line(f"Saved theme {n}. Share it: theme export {n}", "good")
                self.ask("name for this theme:", named)
            elif a == "match":
                st["t"] = theme_from_accent(st["t"]["fg"])
                live()
                draw()
            elif a == "random":
                st["t"] = theme_from_accent(hls_to_hex(random.random(), random.uniform(0.55, 0.7), random.uniform(0.7, 1.0)))
                live()
                draw()
            elif a == "cancel":
                finish()

        def key(ev):
            ks, shift, ctrl = ev.keysym, getattr(ev, "state", 0) & 1, getattr(ev, "state", 0) & 4
            if st["hex"] is not None:
                if ks in ("Return", "KP_Enter"):
                    v = st["hex"].lower()
                    if re.fullmatch(r"#[0-9a-f]{6}", v):
                        st["t"][THEME_KEYS[st["sel"]]] = v
                        live()
                    else:
                        self.ui_sound.play("error")
                    st["hex"] = None
                elif ks == "Escape":
                    st["hex"] = None
                elif ks == "BackSpace":
                    st["hex"] = st["hex"][:-1] or None if len(st["hex"]) > 1 else None
                elif ev.char and re.fullmatch(r"[0-9a-fA-F]", ev.char) and len(st["hex"]) < 7:
                    st["hex"] += ev.char
                draw()
                return "break"
            if ks == "Escape":
                finish()
                return "break"
            if ks in ("Up", "Down") and (shift or ctrl):
                d = 1 if ks == "Up" else -1
                change((lambda h, l, s: (h, l, s + 0.06 * d)) if shift else (lambda h, l, s: (h, l + 0.04 * d, s)))
            elif ks in ("Up", "Down"):
                st["sel"] = (st["sel"] + (1 if ks == "Down" else -1)) % len(THEME_KEYS)
                self.ui_sound.play("hack_move1")
                draw()
            elif ks in ("Left", "Right"):
                change(lambda h, l, s: (h + (0.015 if ks == "Right" else -0.015), l, s))
            elif ev.char == "#":
                st["hex"] = "#"
                draw()
            elif ev.char in ("g", "G"):
                act("match")
            elif ev.char in ("r", "R"):
                act("random")
            elif ks in ("Return", "KP_Enter"):
                act("save")
            return "break"

        def click(ev):
            c.focus_set()
            for x0, y0, x1, y1, (a, i) in st["hits"]:
                if x0 <= ev.x <= x1 and y0 <= ev.y <= y1:
                    if a == "slot":
                        st["sel"] = i
                        draw()
                    else:
                        act(a)
                    return
        ov["on_close"] = lambda: (self.cfg.get("custom_themes", {}).pop("_editing", None),
                                  self.cfg.get("custom_themes", {}).get("_editing") or None)
        c.bind("<KeyPress>", key)
        c.bind("<Button-1>", click)
        c.bind("<Configure>", lambda e: draw())
        c.focus_set()
        live()
        draw()

    def _theme_file_cmd(self, parts):
        customs = self.cfg.setdefault("custom_themes", {})
        if parts[0] == "export":
            name = parts[1] if len(parts) > 1 else self.cfg.get("theme", "green")
            th = all_themes(self.cfg).get(name)
            if not th:
                self.line(f"No theme called {name}.", "err")
                return
            d = self._theme_file_dir()
            os.makedirs(d, exist_ok=True)
            path = os.path.join(d, f"{name}.archtheme")
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"name": name, "arch_theme": 1, **{k: th[k] for k in THEME_KEYS}}, f, indent=1)
            self.line(f"Saved {path} · send it to a friend; they type: theme import <file>", "good")
            self.last_results = [path]
        elif parts[0] == "import" and len(parts) > 1:
            path = expand_path(" ".join(parts[1:]).strip('"'))
            try:
                with open(path, encoding="utf-8") as f:
                    data = json.load(f)
                th = {k: str(data[k]).lower() for k in THEME_KEYS}
                if not all(re.fullmatch(r"#[0-9a-f]{6}", v) for v in th.values()):
                    raise ValueError("colours must look like #12ab34")
            except (OSError, ValueError, KeyError, TypeError) as e:
                self.line(f"That isn't an ARCH theme: {e}", "err")
                return
            name = re.sub(r"[^\w-]", "", str(data.get("name") or os.path.splitext(os.path.basename(path))[0]).lower())[:24] or "imported"
            if name in BUILTIN_THEMES:
                name += "2"
            customs[name] = th
            self.cfg["theme"] = name
            self.save()
            self.apply_theme(name)
            self.line(f"Imported and switched to {name}.", "good")
        elif parts[0] == "rm" and len(parts) > 1:
            if customs.pop(parts[1], None) is None:
                self.line(f"No custom theme called {parts[1]}.", "err")
                return
            if self.cfg.get("theme") == parts[1]:
                self.cfg["theme"] = "green"
                self.apply_theme("green")
            self.save()
            self.line(f"Removed {parts[1]}.", "good")
        else:
            self.line("theme export [name] · theme import <file> · theme rm <name>", "err")

    def _theme_file_dir(self):
        return os.path.join(os.path.expanduser("~"), "Documents", "ARCH themes")

    # ── accessibility ──

    def speak(self, text):
        if self.cfg.get("speak") and text.strip():
            if not self.speaker:
                self.speaker = Speaker(self.cfg.get("speak_rate", 0))
            self.speaker.say(text)

    def set_large_text(self, on):
        if on and not self.cfg.get("large_text"):
            self.cfg["large_text_prev"] = int(self.cfg.get("font_size", 13))
            size = min(32, round(self.cfg["large_text_prev"] * 1.4))
        elif not on and self.cfg.get("large_text"):
            size = int(self.cfg.get("large_text_prev") or 13)
        else:
            return
        self.cfg["large_text"] = on
        self.cfg["font_size"] = size
        self._set_font(size=size)
        self.save()

    def set_high_contrast(self, on):
        if on and self.cfg.get("theme") != "contrast":
            self.cfg["contrast_prev"] = self.cfg.get("theme", "green")
            self.cfg["theme"] = "contrast"
        elif not on and self.cfg.get("theme") == "contrast":
            self.cfg["theme"] = self.cfg.get("contrast_prev") or "green"
        else:
            return
        self.apply_theme(self.cfg["theme"])
        self.save()

    @command("access", "large text, high contrast, read aloud", "access | large on|off | contrast on|off | speak on|off",
             group="Look & feel", aliases=("accessibility",), complete=lambda a, h: ["large", "contrast", "speak"])
    def c_access(self, arg):
        sub, _, val = arg.partition(" ")
        on = val.strip() != "off"
        if sub == "large":
            self.set_large_text(on)
        elif sub == "contrast":
            self.set_high_contrast(on)
        elif sub == "speak":
            self.cfg["speak"] = on
            self.save()
            if on:
                self.speak("Read aloud is on.")
            elif self.speaker:
                self.speaker.stop()
        self.kv("large text", "on" if self.cfg.get("large_text") else "off")
        self.kv("high contrast", "on" if self.cfg.get("theme") == "contrast" else "off")
        self.kv("read aloud", "on" if self.cfg.get("speak") else "off")
        self.line("also: font 18 · settings → accessibility · say <text>", "dim")

    @command("say", "read text aloud", "say <text>", group="Look & feel")
    def c_say(self, arg):
        if not arg.strip():
            self.line("Usage: say hello there", "err")
            return
        was = self.cfg.get("speak")
        self.cfg["speak"] = True
        self.speak(arg)
        self.cfg["speak"] = was

