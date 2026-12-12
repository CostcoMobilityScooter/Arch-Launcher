"""ARCH · arch apps: windows over the console."""

# ── ARCH apps: windows over the console ─────────────────────────────────────────

class DeskWindow:
    """A draggable, resizable, minimizable window floating over the console."""
    BAR = 26
    MIN_W, MIN_H = 220, 150

    def __init__(self, arch, desk, spec):
        self.arch, self.desk, self.spec = arch, desk, spec
        P = arch.P
        self.alive = True
        self.app = ARCH_APPS[spec["app"]](arch, self)
        self.frame = tk.Frame(desk, bg=P["fg"])
        inner = tk.Frame(self.frame, bg=P["bg"])
        inner.pack(fill="both", expand=True, padx=1, pady=1)
        self.bar = tk.Canvas(inner, height=self.BAR, bg=P["bar"], highlightthickness=0)
        self.bar.pack(fill="x")
        self.body = tk.Frame(inner, bg=P["bg"])
        self.body.pack(fill="both", expand=True)
        self.grip = tk.Canvas(inner, width=14, height=14, bg=P["bg"], highlightthickness=0, cursor="size_nw_se")
        self.grip.place(relx=1.0, rely=1.0, anchor="se")
        self.grip.create_line(3, 12, 12, 3, fill=P["dim"])
        self.grip.create_line(7, 12, 12, 7, fill=P["dim"])
        self.bar.bind("<Button-1>", self._bar_press)
        self.bar.bind("<B1-Motion>", self._bar_drag)
        self.bar.bind("<ButtonRelease-1>", self._bar_release)
        self.bar.bind("<Double-Button-1>", lambda e: self.minimize())
        self.grip.bind("<Button-1>", self._grip_press)
        self.grip.bind("<B1-Motion>", self._grip_drag)
        self.grip.bind("<ButtonRelease-1>", lambda e: self.arch.save_windows())
        self.frame.bind("<Button-1>", lambda e: self.raise_())
        self.app.build(self.body)
        tk.Misc.lift(self.grip)
        self.draw_bar()
        if not spec.get("min"):
            self.show()

    # ── geometry ──
    def show(self):
        s = self.spec
        self.frame.place(x=s["x"], y=s["y"], width=s["w"], height=s["h"])
        self.raise_()

    def raise_(self):
        self.arch._last_app = (self.spec["app"], time.time())
        tk.Misc.lift(self.frame)
        wins = self.arch.app_windows
        if self.spec in wins and wins[-1] is not self.spec:
            wins.remove(self.spec)
            wins.append(self.spec)

    def draw_bar(self):
        P, b = self.arch.P, self.bar
        b.delete("all")
        w = max(int(self.spec["w"]), self.MIN_W)
        b.create_text(10, self.BAR / 2, text=f"{self.app.glyph}  {self.app.title()}", anchor="w",
                      font=self.arch.f_small, fill=P["fg"])
        # minimize and close, drawn as shapes
        b.create_rectangle(w - 58, 5, w - 34, self.BAR - 5, outline=P["dim"], fill=P["bar"])
        b.create_line(w - 51, self.BAR - 9, w - 41, self.BAR - 9, fill=P["fg"], width=2)
        b.create_rectangle(w - 28, 5, w - 4, self.BAR - 5, outline=P["dim"], fill=P["bar"])
        b.create_line(w - 21, 9, w - 11, self.BAR - 9, fill=P["fg"], width=2)
        b.create_line(w - 11, 9, w - 21, self.BAR - 9, fill=P["fg"], width=2)

    def _bar_press(self, ev):
        self.raise_()
        w = int(self.spec["w"])
        if w - 58 <= ev.x <= w - 34:
            self._drag = None
            self.minimize()
            return
        if w - 28 <= ev.x <= w - 4:
            self._drag = None
            self.close()
            return
        self._drag = (ev.x_root - self.spec["x"], ev.y_root - self.spec["y"])

    def _bar_drag(self, ev):
        d = getattr(self, "_drag", None)
        if not d:
            return
        W, H = max(self.desk.winfo_width(), 400), max(self.desk.winfo_height(), 300)
        self.spec["x"] = max(-int(self.spec["w"]) + 80, min(W - 80, ev.x_root - d[0]))
        self.spec["y"] = max(0, min(H - self.BAR, ev.y_root - d[1]))
        self.frame.place(x=self.spec["x"], y=self.spec["y"])

    def _bar_release(self, ev):
        if getattr(self, "_drag", None):
            self.arch.save_windows()
        self._drag = None

    def _grip_press(self, ev):
        self.raise_()
        self._size0 = (ev.x_root, ev.y_root, self.spec["w"], self.spec["h"])

    def _grip_drag(self, ev):
        x0, y0, w0, h0 = self._size0
        self.spec["w"] = max(self.MIN_W, w0 + ev.x_root - x0)
        self.spec["h"] = max(self.MIN_H, h0 + ev.y_root - y0)
        self.frame.place(width=self.spec["w"], height=self.spec["h"])
        self.draw_bar()
        self.app.on_resize()

    def minimize(self):
        self.spec["min"] = True
        self.frame.place_forget()
        self.arch.ui_sound.play("hide")
        self.arch.save_windows()
        self.arch._desk_tabs_changed()

    def restore(self):
        self.spec["min"] = False
        self.show()
        self.arch.ui_sound.play("show")
        self.arch.save_windows()
        self.arch._desk_tabs_changed()

    def close(self):
        self.alive = False
        try:
            self.app.on_close()
        except Exception:
            self.arch._log_error()
        if self.spec in self.arch.app_windows:
            self.arch.app_windows.remove(self.spec)
        try:
            self.frame.destroy()
        except tk.TclError:
            pass
        self.arch.ui_sound.play("hide")
        self.arch.save_windows()
        self.arch._desk_tabs_changed()

    def every(self, ms, fn):
        """Repeat fn while the window exists."""
        def loop():
            if not self.alive:
                return
            try:
                if not self.frame.winfo_exists():
                    self.alive = False
                    return
                fn()
            except tk.TclError:
                self.alive = False
                return
            except Exception:
                self.arch._log_error()
            self.arch.root.after(ms, loop)
        self.arch.root.after(ms, loop)


class ArchApp:
    """Base for apps that run in a DeskWindow."""
    name, glyph, size, kind = "app", "◈", (360, 260), "app"

    def __init__(self, arch, win):
        self.arch, self.win, self.P = arch, win, arch.P

    def title(self):
        return self.name

    def build(self, body):
        pass

    def on_resize(self):
        pass

    def on_close(self):
        pass

    def canvas(self, body):
        c = tk.Canvas(body, bg=self.P["bg"], highlightthickness=0)
        c.pack(fill="both", expand=True)
        c.bind("<Configure>", lambda e: self.draw())
        c.bind("<Button-1>", lambda e: (self.win.raise_(), c.focus_set(), self.click(e)), add="+")
        return c

    def click(self, ev):
        pass

    def draw(self):
        pass


class NotesApp(ArchApp):
    name, glyph, size, kind = "notes", "✎", (300, 260), "doc"

    def build(self, body):
        nid = self.win.spec.setdefault("data", {}).setdefault("id", secrets.token_hex(4))
        store = self.arch.cfg.setdefault("note_windows", {})
        P = self.P
        self.text = tk.Text(body, bg=mix_color(P["bg"], P["fg"], 0.06), fg=P["fg"], insertbackground=P["fg"],
                            font=self.arch.f_main, relief="flat", wrap="word", padx=12, pady=10,
                            highlightthickness=0, undo=True)
        self.text.pack(fill="both", expand=True)
        self.text.insert("1.0", store.get(nid, ""))
        self.text.bind("<KeyRelease>", lambda e: self._later())
        self.text.bind("<Button-1>", lambda e: self.win.raise_(), add="+")
        self.text.bind("<Escape>", lambda e: (self.arch.focus_entry(), "break")[1])
        self._pending, self.nid = None, nid

    def _later(self):
        self.arch._last_app = ("notes", time.time())
        if self._pending:
            self.arch.root.after_cancel(self._pending)
        self._pending = self.arch.root.after(700, self.save)

    def save(self):
        self.arch.cfg.setdefault("note_windows", {})[self.nid] = self.text.get("1.0", "end-1c")
        self.arch.save()

    def on_close(self):
        txt = self.text.get("1.0", "end-1c").strip()
        if txt:
            self.save()
            self.arch.bump("notes")
        else:
            self.arch.cfg.setdefault("note_windows", {}).pop(self.nid, None)


class CalcApp(ArchApp):
    name, glyph, size, kind = "calculator", "#", (280, 360), "calc"
    KEYS = [["C", "(", ")", "^"], ["7", "8", "9", "/"], ["4", "5", "6", "*"], ["1", "2", "3", "-"], ["0", ".", "=", "+"]]

    def build(self, body):
        self.expr, self.result, self.history = "", "", []
        self.c = self.canvas(body)
        self.c.bind("<KeyPress>", self.key)
        self.hits = []

    def press(self, k):
        snd = self.arch.ui_sound
        if k == "C":
            self.expr, self.result = "", ""
        elif k == "=":
            if self.expr:
                try:
                    self.result = fmt_number(safe_calc(self.expr))
                    self.history = (self.history + [f"{self.expr} = {self.result}"])[-3:]
                    snd.play("enter")
                except Exception:
                    self.result = "error"
                    snd.play("error")
                self.draw()
                return
        elif k == "⌫":
            self.expr = self.expr[:-1]
        else:
            if self.result and self.result != "error" and k in "+-*/^":
                self.expr = self.result.replace(",", "")
            elif self.result:
                self.expr = ""
            self.result = ""
            self.expr += k
        snd.play(random.choice(("key1", "key2", "key3")))
        self.draw()

    def key(self, ev):
        ch, ks = ev.char, ev.keysym
        if ks in ("Return", "KP_Enter"):
            self.press("=")
        elif ks == "BackSpace":
            self.press("⌫")
        elif ks == "Escape":
            self.arch.focus_entry()
        elif ch and ch in "0123456789.+-*/^()":
            self.press(ch)
        elif ch and ch.lower() == "c":
            self.press("C")
        return "break"

    def click(self, ev):
        for x0, y0, x1, y1, k in self.hits:
            if x0 <= ev.x <= x1 and y0 <= ev.y <= y1:
                self.press(k)
                return

    def draw(self):
        c, P = self.c, self.P
        c.delete("all")
        W, H = max(c.winfo_width(), 200), max(c.winfo_height(), 250)
        c.create_rectangle(10, 10, W - 10, 78, fill=mix_color(P["bg"], "#000000", 0.4), outline=P["dim"])
        for k, h in enumerate(self.history[-2:]):
            c.create_text(W - 18, 18 + k * 13, text=h[-34:], anchor="ne", font=self.arch.f_small, fill=P["dim"])
        line = self.result or self.expr or "0"
        c.create_text(W - 18, 70, text=line[-18:], anchor="se", font=self.arch.f_big,
                      fill=P["err"] if line == "error" else P["fg"])
        top, rows, cols = 90, len(self.KEYS), 4
        bw, bh = (W - 20 - (cols - 1) * 6) / cols, (H - top - 10 - (rows - 1) * 6) / rows
        self.hits = []
        for r, row in enumerate(self.KEYS):
            for col, k in enumerate(row):
                x0, y0 = 10 + col * (bw + 6), top + r * (bh + 6)
                op = k in "/*-+^=C()"
                c.create_rectangle(x0, y0, x0 + bw, y0 + bh, outline=P["fg"] if k == "=" else P["dim"],
                                   fill=P["fg"] if k == "=" else (mix_color(P["bg"], P["fg"], 0.1) if op else P["bg"]))
                c.create_text(x0 + bw / 2, y0 + bh / 2, text=k, font=self.arch.f_bold,
                              fill=P["bg"] if k == "=" else (P["info"] if op else P["fg"]))
                self.hits.append((x0, y0, x0 + bw, y0 + bh, k))


class MusicApp(ArchApp):
    """Now playing: ARCH's own player (with shuffle, repeat and up next) or whatever Windows is playing."""
    name, glyph, size, kind = "music", "♪", (460, 270), "audio"

    def build(self, body):
        self.c = self.canvas(body)
        self.hits, self.seek_box = [], None
        self.c.bind("<KeyPress>", self.key)
        self.win.every(1000, self.tick)
        self.win.every(90, self.animate)

    def tick(self):
        if not self.arch.player and int(time.time()) % 2 == 0:
            self.arch._poll_np()

    def animate(self):
        inf = self.info()
        if inf and inf.get("playing") or getattr(self, "_drawn_idle", False) is False:
            self._drawn_idle = not (inf and inf.get("playing"))
            self.draw()

    def info(self):
        pl = self.arch.player
        if pl:
            st = pl["state"]
            tags = st.get("tags") or {}
            return {"title": tags.get("title") or re.sub(r"\.[a-z0-9]{2,4}$", "", st.get("title", ""), flags=re.I),
                    "artist": tags.get("artist") or st.get("channel", ""), "album": tags.get("album", ""), "src": "ARCH player",
                    "pos": st.get("t", 0), "end": st.get("d", 0), "playing": not st.get("paused"), "arch": True,
                    "local": st.get("kind") == "local" and st.get("audio"), "upnext": st.get("upnext") or [],
                    "shuffle": st.get("shuffle"), "repeat": st.get("repeat", "off")}
        ni = self.arch.np_info
        if ni:
            app = re.sub(r"[!_.].*$", "", ni.get("app", "")).replace("Microsoft", "").strip()
            return {"title": ni.get("title", ""), "artist": ni.get("artist", ""), "album": ni.get("album", ""),
                    "src": app or "Windows", "pos": ni.get("pos", 0), "end": ni.get("end", 0),
                    "playing": ni.get("playing", True), "arch": False, "local": False, "upnext": []}
        return None

    def act(self, a):
        arch = self.arch
        if a == "prev":
            arch.c_prev("")
        elif a == "play":
            arch.c_pause("")
        elif a == "next":
            arch.c_next("")
        elif a == "shuffle":
            arch.music_mode(shuffle="0" if arch.cfg.get("music_shuffle") else "1")
        elif a == "repeat":
            arch.music_mode(repeat={"off": "all", "all": "one", "one": "off"}[arch.cfg.get("music_repeat", "off")])
        elif a == "library":
            arch.c_library("music")
        elif isinstance(a, tuple) and a[0] == "jump":
            arch.music_jump(a[1])
        arch.ui_sound.play("tab")
        arch.root.after(400, self.draw)

    def key(self, ev):
        k = ev.keysym.lower()
        a = {"space": "play", "n": "next", "right": "next", "p": "prev", "left": "prev", "s": "shuffle", "r": "repeat"}.get(k)
        if a:
            self.act(a)
        elif k == "escape":
            self.arch.focus_entry()
        return "break"

    def click(self, ev):
        sb = self.seek_box
        inf = self.info()
        if sb and inf and inf.get("arch") and inf.get("end") and sb[0] <= ev.x <= sb[2] and sb[1] - 6 <= ev.y <= sb[3] + 6:
            self.arch.player_cmd("seek", (ev.x - sb[0]) / (sb[2] - sb[0]) * inf["end"])
            return
        for x0, y0, x1, y1, act in self.hits:
            if x0 <= ev.x <= x1 and y0 <= ev.y <= y1:
                self.act(act)
                return

    def draw(self):
        c, P, A = self.c, self.arch.P, self.arch
        c.delete("all")
        W, H = max(c.winfo_width(), 260), max(c.winfo_height(), 170)
        inf = self.info()
        self.hits, self.seek_box = [], None
        if not inf:
            c.create_text(W / 2, H / 2 - 22, text="♪", font=A.f_big, fill=P["dim"])
            c.create_text(W / 2, H / 2 + 6, text="nothing playing", font=A.f_main, fill=P["dim"])
            tw = A.f_small.measure("open your music") + 20
            c.create_rectangle(W / 2 - tw / 2, H / 2 + 26, W / 2 + tw / 2, H / 2 + 50, outline=P["fg"], fill=P["bar"])
            c.create_text(W / 2, H / 2 + 38, text="open your music", font=A.f_small, fill=P["fg"])
            self.hits.append((W / 2 - tw / 2, H / 2 + 26, W / 2 + tw / 2, H / 2 + 50, "library"))
            return
        # art tile: a steady colour per album/artist, with an animated equalizer when it's playing
        key = inf.get("album") or inf.get("artist") or inf["title"]
        h = int(hashlib.md5(key.lower().encode("utf-8", "ignore")).hexdigest()[:6], 16)
        tint = mix_color(f"#{(h >> 16) & 255:02x}{(h >> 8) & 255:02x}{h & 255:02x}", P["fg"], 0.5)
        s = min(96, H - 90)
        c.create_rectangle(16, 16, 16 + s, 16 + s, fill=mix_color(P["bg"], tint, 0.3), outline=tint)
        t = time.time()
        n = 7
        for i in range(n):
            v = (0.25 + 0.75 * abs(math.sin(t * 3.1 + i * 0.9) * math.cos(t * 1.7 + i * 0.4))) if inf["playing"] else 0.12
            bw = (s - 20) / n
            x = 26 + i * bw
            c.create_rectangle(x, 16 + s - 10 - v * (s - 30), x + bw - 3, 16 + s - 10, fill=tint, outline="")
        tx = 16 + s + 16
        c.create_text(tx, 18, text=inf["src"].upper(), anchor="nw", font=A.f_small, fill=P["dim"])
        c.create_text(tx, 36, text=inf["title"][:34], anchor="nw", font=A.f_bold, fill=P["fg"], width=W - tx - 14)
        c.create_text(tx, 60 + (16 if len(inf["title"]) > 30 and W - tx < 300 else 0),
                      text=" · ".join(x for x in (inf.get("artist"), inf.get("album")) if x)[:46], anchor="nw", font=A.f_small, fill=P["info"])
        if inf.get("end"):
            k = max(0.0, min(1.0, inf["pos"] / inf["end"]))
            y = 16 + s - 14
            c.create_text(tx, y + 6, text=fmt_secs(inf["pos"]), anchor="w", font=A.f_small, fill=P["dim"])
            x0, x1 = tx + 44, W - 56
            c.create_rectangle(x0, y + 3, x1, y + 8, fill=mix_color(P["bg"], P["dim"], 0.5), outline="")
            c.create_rectangle(x0, y + 3, x0 + (x1 - x0) * k, y + 8, fill=P["fg"], outline="")
            c.create_oval(x0 + (x1 - x0) * k - 5, y + 1, x0 + (x1 - x0) * k + 5, y + 11, fill=P["fg"], outline="")
            c.create_text(W - 16, y + 6, text=fmt_secs(inf["end"]), anchor="e", font=A.f_small, fill=P["dim"])
            self.seek_box = (x0, y + 3, x1, y + 8)
        # controls
        cy, r = 16 + s + 30, 17
        btns = (("shuffle", -2), ("prev", -1), ("play", 0), ("next", 1), ("repeat", 2)) if inf.get("local") else \
            (("prev", -1), ("play", 0), ("next", 1))
        for act, k in btns:
            cx = W / 2 + k * 56
            if act in ("shuffle", "repeat"):
                on = inf.get("shuffle") if act == "shuffle" else inf.get("repeat", "off") != "off"
                glyph = "⤮" if act == "shuffle" else ("↻¹" if inf.get("repeat") == "one" else "↻")
                c.create_text(cx, cy, text=glyph, font=A.f_bold, fill=P["fg"] if on else P["dim"])
                if on:
                    c.create_oval(cx - 2, cy + 13, cx + 2, cy + 17, fill=P["fg"], outline="")
                self.hits.append((cx - 16, cy - 16, cx + 16, cy + 16, act))
                continue
            rr = r + 4 if act == "play" else r
            c.create_oval(cx - rr, cy - rr, cx + rr, cy + rr, outline=P["fg"], width=2,
                          fill=P["fg"] if act == "play" else P["bg"])
            col = P["bg"] if act == "play" else P["fg"]
            if act == "play":
                if inf.get("playing"):
                    c.create_rectangle(cx - 6, cy - 8, cx - 2, cy + 8, fill=col, outline="")
                    c.create_rectangle(cx + 2, cy - 8, cx + 6, cy + 8, fill=col, outline="")
                else:
                    c.create_polygon(cx - 5, cy - 9, cx + 9, cy, cx - 5, cy + 9, fill=col, outline="")
            else:
                d = 1 if act == "next" else -1
                c.create_polygon(cx - 6 * d, cy - 7, cx + 3 * d, cy, cx - 6 * d, cy + 7, fill=col, outline="")
                c.create_rectangle(cx + 4 * d, cy - 7, cx + 7 * d, cy + 7, fill=col, outline="")
            self.hits.append((cx - rr, cy - rr, cx + rr, cy + rr, act))
        # up next
        y = cy + 30
        up = inf.get("upnext") or []
        if up and y + 18 < H:
            c.create_text(16, y, text="UP NEXT", anchor="nw", font=A.f_small, fill=P["dim"])
            y += 18
            for i, u in enumerate(up[:4]):
                if y + 16 > H - 4:
                    break
                c.create_text(16, y, text=f"{i + 1}  {u['title'][:40]}", anchor="nw", font=A.f_small, fill=P["fg"])
                if u.get("artist"):
                    c.create_text(W - 14, y, text=u["artist"][:20], anchor="ne", font=A.f_small, fill=P["dim"])
                self.hits.append((10, y - 2, W - 10, y + 16, ("jump", i)))
                y += 18


class ConsoleApp(ArchApp):
    name, glyph, size, kind = "console", ">_", (520, 300), "console"

    def build(self, body):
        P = self.P
        self.out = tk.Text(body, bg=mix_color(P["bg"], "#000000", 0.35), fg=P["fg"], font=self.arch.f_small,
                           relief="flat", wrap="word", padx=10, pady=8, highlightthickness=0, state="disabled")
        self.out.pack(fill="both", expand=True)
        for tag, color in (("dim", P["dim"]), ("err", P["err"]), ("info", P["info"]), ("bold", P["fg"]),
                           ("prmt", P["dim"]), ("ai", P["info"]), ("good", P["fg"]), ("logo", P["fg"])):
            self.out.tag_config(tag, foreground=color)
        row = tk.Frame(body, bg=P["bar"])
        row.pack(fill="x")
        tk.Label(row, text=" > ", bg=P["bar"], fg=P["dim"], font=self.arch.f_small).pack(side="left")
        self.entry = tk.Entry(row, bg=P["bar"], fg=P["fg"], insertbackground=P["fg"], relief="flat",
                              font=self.arch.f_small, highlightthickness=0)
        self.entry.pack(side="left", fill="x", expand=True, ipady=4)
        self.entry.bind("<Return>", self.run)
        self.entry.bind("<Escape>", lambda e: (self.arch.focus_entry(), "break")[1])
        self.entry.bind("<Button-1>", lambda e: self.win.raise_(), add="+")
        self.entry.bind("<KeyPress>", self.arch._key_fx, add="+")
        self.write("ARCH console · commands run here; panels like files or dash open full screen\n", "dim")

    def write(self, text, tag=None):
        o = self.out
        o.configure(state="normal")
        o.insert("end", text, (tag,) if tag else ())
        if int(o.index("end-1c").split(".")[0]) > 1500:
            o.delete("1.0", "500.0")
        o.see("end")
        o.configure(state="disabled")

    def run(self, ev=None):
        cmd = self.entry.get().strip()
        self.entry.delete(0, "end")
        if not cmd:
            return "break"
        self.arch.ui_sound.play("enter")
        self.write(f"> {cmd}\n", "prmt")
        self.arch.run_captured(cmd, self)
        return "break"


class MonitorApp(ArchApp):
    name, glyph, size, kind = "monitor", "∿", (420, 300), "monitor"

    def build(self, body):
        self.c = self.canvas(body)
        self.procs, self.busy, self.net = [], False, None
        self.win.every(1000, self.tick)

    def tick(self):
        self.arch._sample_stats(force=True)
        if psutil and not self.busy:
            self.busy = True

            def gather():
                try:
                    ps = []
                    for p in psutil.process_iter(["name", "cpu_percent", "memory_info"]):
                        i = p.info
                        if i.get("memory_info"):
                            ps.append((i.get("cpu_percent") or 0, i["memory_info"].rss, i.get("name") or "?"))
                    ps.sort(reverse=True)
                    self.procs = ps[:5]
                finally:
                    self.busy = False
            threading.Thread(target=gather, daemon=True).start()
        self.draw()

    def draw(self):
        c, P = self.c, self.P
        c.delete("all")
        W, H = max(c.winfo_width(), 260), max(c.winfo_height(), 180)
        if not psutil:
            c.create_text(W / 2, H / 2, text="needs psutil", font=self.arch.f_main, fill=P["dim"])
            return
        gw = (W - 36) / 2
        for k, (label, hist) in enumerate((("cpu", self.arch.cpu_hist), ("ram", self.arch.ram_hist))):
            x0, y0, gh = 12 + k * (gw + 12), 26, max(50, H * 0.38)
            c.create_text(x0, y0 - 6, text=f"{label} {hist[-1]:.0f}%", anchor="sw", font=self.arch.f_small, fill=P["fg"])
            c.create_rectangle(x0, y0, x0 + gw, y0 + gh, outline=P["dim"])
            data = list(hist)[-60:]
            pts = []
            for i, v in enumerate(data):
                pts += [x0 + i * gw / max(len(data) - 1, 1), y0 + gh - v / 100 * gh]
            if len(pts) >= 4:
                c.create_line(*pts, fill=P["graph"], width=2)
        y = 26 + max(50, H * 0.38) + 18
        net = psutil.net_io_counters()
        now = time.time()
        if self.net:
            t0, s0, r0 = self.net
            d = max(0.1, now - t0)
            c.create_text(12, y, text=f"net ↑ {fmt_bytes((net.bytes_sent - s0) / d)}/s   ↓ {fmt_bytes((net.bytes_recv - r0) / d)}/s",
                          anchor="nw", font=self.arch.f_small, fill=P["info"])
        self.net = (now, net.bytes_sent, net.bytes_recv)
        y += 20
        for cpu, rss, name in self.procs:
            if y > H - 14:
                break
            c.create_text(12, y, text=name[:24], anchor="nw", font=self.arch.f_small, fill=P["fg"])
            c.create_text(W - 90, y, text=f"{cpu:4.1f}%", anchor="ne", font=self.arch.f_small, fill=P["info"])
            c.create_text(W - 12, y, text=fmt_bytes(rss), anchor="ne", font=self.arch.f_small, fill=P["dim"])
            y += 16


class ClockApp(ArchApp):
    name, glyph, size, kind = "clock", "◷", (320, 240), "clock"

    def build(self, body):
        self.c = self.canvas(body)
        self.win.every(1000, self.draw)

    def draw(self):
        c, P = self.c, self.P
        c.delete("all")
        W, H = max(c.winfo_width(), 220), max(c.winfo_height(), 160)
        now = dt.datetime.now()
        c.create_text(W / 2, 40, text=now.strftime("%H:%M:%S"), font=self.arch.f_big, fill=P["fg"])
        c.create_text(W / 2, 70, text=now.strftime("%A %d %B %Y").lower(), font=self.arch.f_small, fill=P["dim"])
        y = 98
        for label, zone in self.arch.cfg.get("world_clocks", []):
            if y > H - 14:
                break
            t = world_time(zone)
            c.create_text(20, y, text=label, anchor="w", font=self.arch.f_main, fill=P["info"])
            c.create_text(W - 20, y, text=t.strftime("%H:%M  %a") if t else "?", anchor="e", font=self.arch.f_main, fill=P["fg"])
            y += 22


class PaintApp(ArchApp):
    name, glyph, size, kind = "paint", "✐", (460, 360), "paint"

    def build(self, body):
        self.strokes, self.cur, self.colour, self.width_ = [], None, "fg", 3
        self.c = self.canvas(body)
        self.c.bind("<B1-Motion>", self.drag)
        self.c.bind("<ButtonRelease-1>", lambda e: setattr(self, "cur", None))
        self.hits = []

    def click(self, ev):
        for x0, y0, x1, y1, act in self.hits:
            if x0 <= ev.x <= x1 and y0 <= ev.y <= y1:
                if act in ("fg", "info", "dim", "err", "bg"):
                    self.colour = act
                elif act in (2, 4, 8):
                    self.width_ = act
                elif act == "clear":
                    self.strokes = []
                elif act == "save":
                    self.save()
                self.arch.ui_sound.play("tab")
                self.draw()
                return
        if ev.y > 34:
            self.cur = [self.colour, self.width_, [ev.x, ev.y, ev.x + 0.1, ev.y]]
            self.strokes.append(self.cur)
            self.draw_stroke(self.cur)

    def drag(self, ev):
        self.arch._last_app = ("paint", time.time())
        if self.cur is not None and ev.y > 34:
            self.cur[2] += [ev.x, ev.y]
            pts = self.cur[2][-4:]
            self.c.create_line(*pts, fill=self.P[self.cur[0]], width=self.cur[1], capstyle="round", tags="ink")

    def draw_stroke(self, s):
        if len(s[2]) >= 4:
            self.c.create_line(*s[2], fill=self.P[s[0]], width=s[1], capstyle="round", joinstyle="round", tags="ink")

    def draw(self):
        c, P = self.c, self.P
        c.delete("all")
        W = max(c.winfo_width(), 300)
        c.create_rectangle(0, 0, W, 34, fill=P["bar"], outline="")
        self.hits, x = [], 10
        for col in ("fg", "info", "dim", "err", "bg"):
            c.create_rectangle(x, 8, x + 18, 26, fill=P[col], outline=P["fg"] if self.colour == col else P["dim"],
                               width=2 if self.colour == col else 1)
            self.hits.append((x, 8, x + 18, 26, col))
            x += 24
        x += 8
        for wd in (2, 4, 8):
            c.create_oval(x + 9 - wd / 2, 17 - wd / 2, x + 9 + wd / 2, 17 + wd / 2, fill=P["fg"], outline="")
            if self.width_ == wd:
                c.create_rectangle(x, 8, x + 18, 26, outline=P["fg"])
            self.hits.append((x, 8, x + 18, 26, wd))
            x += 24
        for label, act in (("save", "save"), ("clear", "clear")):
            tw = self.arch.f_small.measure(label) + 14
            c.create_rectangle(W - 10 - tw, 7, W - 10, 27, outline=P["dim"])
            c.create_text(W - 10 - tw / 2, 17, text=label, font=self.arch.f_small, fill=P["fg"])
            self.hits.append((W - 10 - tw, 7, W - 10, 27, act))
            W -= tw + 8
        for s in self.strokes:
            self.draw_stroke(s)

    def save(self):
        """Rasterises the strokes into a PNG in Pictures."""
        c = self.c
        w, h = max(c.winfo_width(), 300), max(c.winfo_height() - 34, 100)
        bg = self.P["bg"]
        rgba = bytearray(bytes((int(bg[1:3], 16), int(bg[3:5], 16), int(bg[5:7], 16), 255)) * (w * h))
        for col, wd, pts in self.strokes:
            hexc = self.P[col]
            px = bytes((int(hexc[1:3], 16), int(hexc[3:5], 16), int(hexc[5:7], 16), 255))
            r = max(1, wd // 2)
            for i in range(0, len(pts) - 2, 2):
                x0, y0, x1, y1 = pts[i], pts[i + 1] - 34, pts[i + 2], pts[i + 3] - 34
                steps = max(1, int(max(abs(x1 - x0), abs(y1 - y0))))
                for k in range(steps + 1):
                    cx, cy = int(x0 + (x1 - x0) * k / steps), int(y0 + (y1 - y0) * k / steps)
                    for dy in range(-r, r + 1):
                        for dx in range(-r, r + 1):
                            if dx * dx + dy * dy <= r * r and 0 <= cx + dx < w and 0 <= cy + dy < h:
                                o = ((cy + dy) * w + cx + dx) * 4
                                rgba[o:o + 4] = px
        folder = os.path.join(os.path.expanduser("~"), "Pictures")
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, f"ARCH paint {dt.datetime.now():%Y-%m-%d %H%M%S}.png")
        write_png(path, w, h, rgba)
        self.arch.toast("Saved", os.path.basename(path), "✐")
        self.arch.bump("paintings")


def world_time(zone):
    try:
        from zoneinfo import ZoneInfo
        return dt.datetime.now(ZoneInfo(zone))
    except Exception:
        m = re.fullmatch(r"UTC([+-]\d{1,2})?", zone or "")
        if m:
            return dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=int(m.group(1) or 0))
        return None


ARCH_APPS = {"notes": NotesApp, "calc": CalcApp, "music": MusicApp, "console": ConsoleApp,
             "monitor": MonitorApp, "clock": ClockApp, "paint": PaintApp}
