"""ARCH · terminal hacking game: part of the Arch class (see archlib/main.py)."""


class _HackMixin:
    # ══════════════════════════════════════════════════════════════════════════
    # Terminal hacking game
    # ══════════════════════════════════════════════════════════════════════════

    @command("hack", "terminal hacking game: find the password in the memory dump",
             "hack [novice|advanced|expert|master|daily] | hack stats", group="Games",
             complete=lambda a, h: list(HACK_LEVELS) + ["daily", "stats"])
    def c_hack(self, arg):
        arg = arg.strip().lower()
        st = self.cfg.get("hack_stats") or {}
        if arg == "stats":
            if not st:
                self.line("No games yet. Try: hack novice", "dim")
                return
            xp = st.get("xp", 0)
            rank, nxt = hack_rank(xp)
            self.kv("rank", f"{rank}", width=13, tag="bold")
            self.w(f"  {'xp':<13}", "dim")
            self.w(meter((xp - rank_floor(xp)) / max(1, nxt - rank_floor(xp)) if nxt else 1.0, 20), "info")
            self.w(f"  {xp}" + (f" / {nxt}" if nxt else " (max rank)") + "\n")
            self.kv("hacked", st.get("wins", 0), width=13)
            self.kv("locked out", st.get("losses", 0), width=13)
            self.kv("streak", f"{st.get('streak', 0)}  (best {st.get('best', 0)})", width=13)
            if st.get("daily_streak") or st.get("daily_last"):
                self.kv("daily streak", f"{st.get('daily_streak', 0)}  (last played {st.get('daily_last', '-')})", width=13)
            for lvl in HACK_LEVELS:
                w, l = st.get(f"{lvl}_w", 0), st.get(f"{lvl}_l", 0)
                if w or l:
                    best = st.get(f"{lvl}_time")
                    self.kv(lvl, f"{w} hacked · {l} locked out" + (f" · best {fmt_secs(best)}" if best else ""), width=13)
            return
        if arg == "daily":
            today = dt.date.today().isoformat()
            if st.get("daily_last") == today:
                self.line(f"Today's terminal is done ({st.get('daily_result', 'played')}). New one at midnight.", "dim")
                self.line(f"Daily streak: {st.get('daily_streak', 0)}", "info")
                return
            self.hack_game(HACK_DAILY_LEVELS[dt.date.today().weekday()], daily=True)
            return
        if arg and arg not in HACK_LEVELS:
            self.line(COMMANDS["hack"].usage, "err")
            return
        self.hack_game(arg or random.choice(["novice", "advanced", "expert"]))

    def _hack_record(self, level, won, attempts=0, secs=0.0, assisted=False, daily=False):
        """Updates stats; returns (xp gained, new best time?)."""
        st = self.cfg.setdefault("hack_stats", {})
        key = "wins" if won else "losses"
        st[key] = st.get(key, 0) + 1
        st[f"{level}_{'w' if won else 'l'}"] = st.get(f"{level}_{'w' if won else 'l'}", 0) + 1
        st["streak"] = st.get("streak", 0) + 1 if won else 0
        st["best"] = max(st.get("best", 0), st["streak"])
        gained, record = 0, False
        if won:
            self.root.after(10, lambda: (self.bump("hacks"), level == "master" and self.bump("hack_master")))
            gained = HACK_XP[level] + attempts * 5
            if assisted:
                gained //= 2
            if daily:
                gained *= 2
            st["xp"] = st.get("xp", 0) + gained
            best = st.get(f"{level}_time")
            if not assisted and (best is None or secs < best):
                st[f"{level}_time"] = round(secs, 1)
                record = best is not None
        if daily:
            today = dt.date.today()
            yesterday = (today - dt.timedelta(days=1)).isoformat()
            st["daily_streak"] = (st.get("daily_streak", 0) + 1 if st.get("daily_last") == yesterday else 1) if won else 0
            st["daily_last"] = today.isoformat()
            st["daily_result"] = "hacked" if won else "locked out"
        self.save()
        return gained, record

    def hack_game(self, level, daily=False):
        P = self.P
        c = tk.Canvas(self.body, bg=P["bg"], highlightthickness=0, cursor="arrow")
        ov = self.open_overlay("hack", c)
        self.root.update_idletasks()
        W, H = max(c.winfo_width(), 700), max(c.winfo_height(), 500)
        cw = self.f_main.measure("0")
        lh = self.f_main.metrics("linespace") + 4
        seed_rnd = random.Random(f"arch-daily-{dt.date.today().isoformat()}") if daily else random.Random()
        dump, words, answer, positions = make_hack_puzzle(level, seed_rnd)
        dump = list(dump)
        owner = {i: w for w, ps in positions.items() for i in ps}
        base = seed_rnd.randrange(0xF000, 0xFC00) & ~0xF
        width_chars = 7 + 12 + 3 + 7 + 12 + 3 + 18
        x0 = max(30, (W - width_chars * cw) // 2)
        top = max(24, (H - (HACK_ROWS + 6) * lh) // 2)
        dump_y = top + 5 * lh
        chars_x = [x0 + 7 * cw, x0 + 29 * cw]
        log_x = x0 + 44 * cw
        g = {"attempts": 4, "over": False, "removed": set(), "used": set(), "log": [], "pending": [],
             "cursor": 0, "target": [0], "hl": [], "ready": False, "level": level, "clues": [],
             "assist": bool(self.cfg.get("hack_assist")), "assisted": bool(self.cfg.get("hack_assist")),
             "t_play": None, "fx": False}
        ov["hack"] = g

        def pos(i):
            col, k = divmod(i, HACK_ROWS * HACK_COLS)
            r, x = divmod(k, HACK_COLS)
            return chars_x[col] + x * cw, dump_y + r * lh

        title = c.create_text(x0, top, text="", anchor="nw", font=self.f_main, fill=P["fg"])
        sub = c.create_text(x0, top + lh, text="", anchor="nw", font=self.f_main, fill=P["fg"])
        att = c.create_text(x0, top + 3 * lh, text="", anchor="nw", font=self.f_main, fill=P["fg"])
        badge = c.create_text(x0 + width_chars * cw, top, text="", anchor="ne", font=self.f_small, fill=P["dim"])
        label = "DAILY TERMINAL" if daily else "ARCH TERMINAL ACCESS"
        header = [(title, f"{label}  ·  SECURITY LEVEL: {level.upper()}"), (sub, "PASSWORD REQUIRED"), (att, "")]
        addr_ids, char_ids = [], []
        for col in range(2):
            for r in range(HACK_ROWS):
                a = base + (col * HACK_ROWS + r) * HACK_COLS
                addr_ids.append((c.create_text(chars_x[col] - 7 * cw, dump_y + r * lh, text="", anchor="nw",
                                               font=self.f_main, fill=P["fg"]), f"0x{a:04X}"))
        for i in range(HACK_SIZE):
            x, y = pos(i)
            char_ids.append(c.create_text(x, y, text="", anchor="nw", font=self.f_main, fill=P["fg"]))
        log_ids = [c.create_text(log_x, dump_y + r * lh, text="", anchor="nw", font=self.f_main, fill=P["fg"])
                   for r in range(HACK_ROWS)]
        hint = c.create_text(W // 2, H - 22, text="", font=self.f_small, fill=P["dim"])
        for y in range(0, H, 3):
            c.create_line(0, y, W, y, fill=mix_color(P["bg"], "#000000", 0.5), tags="scan")

        # ── state helpers ──
        def possible(w):
            return all(likeness(w, cw_) == n for cw_, n in g["clues"])

        def base_color(i):
            w = owner.get(i)
            if g["assist"] and w and w not in g["removed"] and not possible(w):
                return P["dim"]
            return P["fg"]

        def recolor():
            for i in range(HACK_SIZE):
                if i not in g["hl"]:
                    c.itemconfigure(char_ids[i], fill=base_color(i))

        def draw_attempts():
            n = g["attempts"]
            c.itemconfigure(att, text=f"{n} ATTEMPT(S) LEFT: " + " ".join("■" * n))
            if not g["over"]:
                c.itemconfigure(sub, text="!!! WARNING: ONE ATTEMPT BEFORE LOCKOUT !!!" if n == 1 else "PASSWORD REQUIRED")

        def draw_hint():
            if g["over"] or not g["ready"]:
                return
            left = sum(1 for w in words if w not in g["removed"] and possible(w))
            assist = f"H assist: {'on · ' + str(left) + ' possible' if g['assist'] else 'off'}"
            c.itemconfigure(hint, text=f"arrows/mouse move  ·  tab next word  ·  enter select  ·  {assist}  ·  esc quit")

        def draw_badge():
            if g["t_play"] and not g["over"]:
                c.itemconfigure(badge, text=f"T+{fmt_secs(time.time() - g['t_play'])}")

        def target_text():
            return "".join(dump[i] for i in g["target"]) if g["ready"] and g["target"] else ""

        def draw_log():
            entries = g["log"][-(HACK_ROWS - 1):]
            for r in range(HACK_ROWS - 1):
                k = r - (HACK_ROWS - 1 - len(entries))
                c.itemconfigure(log_ids[r], text=entries[k] if k >= 0 else "")
            cur = "█" if int(time.time() * 2.5) % 2 == 0 and not g["over"] else ""
            c.itemconfigure(log_ids[-1], text=">" + target_text() + cur)

        def log(*lines):
            g["pending"].extend(">" + ln for ln in lines)
            if not g.get("typing"):
                type_log()

        def type_log():
            """New log lines type out a character at a time."""
            if self.overlay is not ov:
                return
            if not g["pending"]:
                g["typing"] = False
                return
            g["typing"] = True
            full = g["pending"][0]
            if not g["log"] or g.get("cur_line") is None:
                g["log"].append("")
                g["cur_line"] = full
            n = len(g["log"][-1]) + 1
            g["log"][-1] = full[:n]
            if n % 2 == 1:
                self.ui_sound.play("hack_print")
            if n >= len(full):
                g["pending"].pop(0)
                g["cur_line"] = None
            draw_log()
            self.root.after(14, type_log)

        def after_log(ms, fn):
            """Run fn once the log has finished typing, plus a pause."""
            def wait():
                if self.overlay is not ov:
                    return
                if g["pending"] or g.get("typing"):
                    self.root.after(40, wait)
                else:
                    self.root.after(ms, fn)
            wait()

        def target_at(i):
            w = owner.get(i)
            if w and w not in g["removed"]:
                return positions[w]
            span = hack_bracket_span(dump, i)
            if span and i not in g["used"]:
                return span
            return [i]

        def highlight(t):
            for i in g["hl"]:
                c.itemconfigure(char_ids[i], fill=base_color(i))
            c.delete("hl")
            for i in t:
                x, y = pos(i)
                c.create_rectangle(x, y, x + cw, y + lh - 3, fill=P["fg"], outline="", tags="hl")
                c.itemconfigure(char_ids[i], fill=P["bg"])
            c.tag_lower("hl")
            g["hl"] = list(t)

        def kind_of(t):
            if owner.get(t[0]) and owner[t[0]] not in g["removed"] and len(t) > 1:
                return "word"
            return "bracket" if len(t) > 1 else "char"

        def move_to(i, sound=True):
            if g["over"] or not g["ready"]:
                return
            i = max(0, min(HACK_SIZE - 1, i))
            g["cursor"] = i
            t = target_at(i)
            if t != g["target"]:
                g["target"] = t
                highlight(t)
                if sound:
                    k = kind_of(t)
                    self.ui_sound.play("hack_word" if k == "word" else "hack_bracket" if k == "bracket"
                                       else f"hack_move{1 + (i % HACK_COLS) % 3}")
            draw_log()

        # ── movement ──
        def step(dx=0, dy=0):
            i = g["cursor"]
            col, k = divmod(i, HACK_ROWS * HACK_COLS)
            r, x = divmod(k, HACK_COLS)
            if dy:
                r = max(0, min(HACK_ROWS - 1, r + dy))
            if dx:
                t = g["target"] or [i]
                if dx > 0:
                    edge = max(t) if col == max(t) // (HACK_ROWS * HACK_COLS) else i
                    r2, x2 = divmod(edge % (HACK_ROWS * HACK_COLS), HACK_COLS)
                    r, x = (r2, x2 + 1)
                else:
                    edge = min(t)
                    if edge // (HACK_ROWS * HACK_COLS) == col:
                        r2, x2 = divmod(edge % (HACK_ROWS * HACK_COLS), HACK_COLS)
                        r, x = r2, x2 - 1
                    else:
                        x -= 1
                if x >= HACK_COLS:
                    if col == 0:
                        col, x = 1, 0
                    elif r < HACK_ROWS - 1:
                        r, x = r + 1, 0
                    else:
                        x = HACK_COLS - 1
                elif x < 0:
                    if col == 1:
                        col, x = 0, HACK_COLS - 1
                    elif r > 0:
                        r, x = r - 1, HACK_COLS - 1
                    else:
                        x = 0
            new = col * HACK_ROWS * HACK_COLS + r * HACK_COLS + x
            if target_at(new) == g["target"]:
                self.ui_sound.play("hack_bump")
            move_to(new)

        def next_word(direction=1):
            starts = sorted(positions[w][0] for w in words if w not in g["removed"])
            cur = g["cursor"]
            later = [s for s in starts if (s > max(g["target"]) if direction > 0 else s < min(g["target"]))]
            dest = (later[0] if direction > 0 else later[-1]) if later else (starts[0] if direction > 0 else starts[-1])
            move_to(dest)

        def at_mouse(ev):
            for col in range(2):
                if chars_x[col] <= ev.x < chars_x[col] + HACK_COLS * cw:
                    r = int((ev.y - dump_y) // lh)
                    if 0 <= r < HACK_ROWS:
                        return col * HACK_ROWS * HACK_COLS + r * HACK_COLS + int((ev.x - chars_x[col]) // cw)
            return None

        def on_motion(ev):
            i = at_mouse(ev)
            if i is not None and i != g["cursor"]:
                move_to(i)

        def on_click(ev):
            if g["over"]:
                return end_choice(True)
            i = at_mouse(ev)
            if i is not None:
                move_to(i, sound=False)
                select()

        # ── effects ──
        def glitch(frames=6):
            """Rows jitter and characters flicker for a moment."""
            rows = random.sample(range(HACK_ROWS * 2), 5)
            noise = random.sample(range(HACK_SIZE), 14)

            def frame(k=0):
                if self.overlay is not ov:
                    return
                for row in rows:
                    dx = random.choice((-1, 1)) * cw * 0.5 if k < frames - 1 else 0
                    for i in range(row * HACK_COLS, (row + 1) * HACK_COLS):
                        x, y = pos(i)
                        c.coords(char_ids[i], x + dx, y)
                for i in noise:
                    c.itemconfigure(char_ids[i], text=random.choice(HACK_JUNK) if k < frames - 1 else dump[i])
                if k < frames - 1:
                    self.root.after(40, frame, k + 1)
            frame()

        def decrypt(then):
            """Win: everything but the password scrambles faster and faster, then clears away."""
            keep = set(positions[answer])
            start = time.time()
            self.ui_sound.play("hack_scramble")

            def frame():
                if self.overlay is not ov:
                    return
                t = time.time() - start
                for i in range(HACK_SIZE):
                    if i in keep:
                        continue
                    if t < 0.75:
                        if random.random() < 0.35 + t:
                            c.itemconfigure(char_ids[i], text=random.choice(HACK_JUNK + "0123456789ABCDEF"),
                                            fill=P["dim"] if random.random() < 0.5 else P["fg"])
                    else:
                        cleared = (t - 0.75) / 0.4 * HACK_SIZE
                        c.itemconfigure(char_ids[i], text="" if i < cleared else random.choice(HACK_JUNK))
                if t < 1.2:
                    self.root.after(40, frame)
                else:
                    then()
            frame()

        def corrupt(then):
            """Lockout: corruption spreads down the dump in red."""
            start = time.time()
            self.ui_sound.play("hack_corrupt")
            highlight([])

            def frame():
                if self.overlay is not ov:
                    return
                t = time.time() - start
                reach = int(t / 0.9 * HACK_ROWS)
                for col in range(2):
                    for r in range(min(HACK_ROWS, reach + 1)):
                        for x in range(HACK_COLS):
                            i = col * HACK_ROWS * HACK_COLS + r * HACK_COLS + x
                            if random.random() < 0.6:
                                c.itemconfigure(char_ids[i], text=random.choice(HACK_JUNK + "█▓▒░"), fill=P["err"])
                if t < 1.1:
                    self.root.after(45, frame)
                else:
                    then()
            frame()

        # ── selecting ──
        def select():
            if g["over"] or not g["ready"]:
                return
            t = g["target"]
            text = "".join(dump[i] for i in t)
            w = owner.get(t[0]) if len(t) > 1 or text.isalpha() else None
            if w and w not in g["removed"] and positions[w] == t:
                if w == answer:
                    win(w)
                    return
                g["attempts"] -= 1
                g["clues"].append((w, likeness(w, answer)))
                self.ui_sound.play("hack_wrong")
                glitch()
                log(w, "Entry denied.", f"Likeness={likeness(w, answer)}")
                draw_attempts()
                if g["assist"]:
                    recolor()
                draw_hint()
                if g["attempts"] <= 0:
                    lose()
                return
            if len(t) > 1:
                g["used"].add(t[0])
                dump[t[0]] = "."
                c.itemconfigure(char_ids[t[0]], text=".")
                duds = [x for x in words if x != answer and x not in g["removed"]]
                if (g["attempts"] < 4 and random.random() < 0.25) or not duds:
                    g["attempts"] = 4
                    self.ui_sound.play("hack_reset")
                    log(text, "Allowance", "replenished.")
                    draw_attempts()
                else:
                    dud = random.choice(duds)
                    g["removed"].add(dud)
                    for i in positions[dud]:
                        dump[i] = "."
                        c.itemconfigure(char_ids[i], text=".", fill=P["fg"])
                    self.ui_sound.play("hack_dud")
                    log(text, "Dud removed.")
                g["target"] = None
                move_to(g["cursor"], sound=False)
                draw_hint()
                return
            self.ui_sound.play("hack_wrong")
            log(text, "Error")

        def win(w):
            g["over"] = True
            secs = time.time() - (g["t_play"] or time.time())
            gained, record = self._hack_record(level, True, g["attempts"], secs, g["assisted"], daily)
            g["result"] = {"won": True, "secs": secs, "xp": gained, "record": record}
            self.ui_sound.play("hack_word")
            log(w, "Exact match!", "Please wait", "while system", "is accessed.")
            after_log(300, lambda: decrypt(lambda: end_screen(True)))

        def lose():
            g["over"] = True
            self._hack_record(level, False, daily=daily)
            g["result"] = {"won": False}
            c.itemconfigure(sub, text="")
            log("Lockout in", "progress.")
            after_log(250, lambda: corrupt(lambda: end_screen(False)))

        def end_screen(won):
            if self.overlay is not ov:
                return
            self.ui_sound.play("granted" if won else "denied")
            for item in [title, sub, att, hint, badge] + log_ids + char_ids + [a for a, _ in addr_ids]:
                c.itemconfigure(item, text="")
            c.delete("hl")
            st = self.cfg.get("hack_stats", {})
            res = g["result"]
            rank, nxt = hack_rank(st.get("xp", 0))
            if won:
                lines = ["ACCESS GRANTED", "", f"password: {answer}",
                         f"time: {fmt_secs(res['secs'])}" + ("   NEW RECORD" if res["record"] else ""),
                         f"+{res['xp']} xp" + ("  (daily x2)" if daily else "") + ("  (assist ½)" if g["assisted"] else ""),
                         f"rank: {rank}" + (f"   {st.get('xp', 0)}/{nxt} xp" if nxt else ""),
                         f"streak: {st.get('streak', 0)}   best: {st.get('best', 0)}"]
            else:
                lines = ["TERMINAL LOCKED", "", "too many failed attempts", f"the password was {answer}",
                         f"rank: {rank}"]
            if daily:
                lines.append(f"daily streak: {st.get('daily_streak', 0)}")
            ids = []
            y = H // 2 - (len(lines) // 2 + 1) * lh
            for k, ln in enumerate(lines):
                ids.append(c.create_text(W // 2, y, text="", font=self.f_big if k == 0 else self.f_main,
                                         fill=(P["err"] if not won and k == 0 else
                                               P["info"] if "RECORD" in ln or ln.startswith("+") else P["fg"]),
                                         tags="end"))
                y += lh * (1.8 if k == 0 else 1)
            lines.append("esc: exit" if daily else "enter: new terminal   ·   esc: exit")
            ids.append(c.create_text(W // 2, y + lh, text="", font=self.f_small, fill=P["dim"], tags="end"))
            c.tag_raise("scan")

            def type_out(k=0, n=0):
                if self.overlay is not ov:
                    return
                if k >= len(lines):
                    g["end_ready"] = True
                    return
                c.itemconfigure(ids[k], text=lines[k][:n])
                if n % 3 == 0 and lines[k]:
                    self.ui_sound.play("hack_print")
                if n < len(lines[k]):
                    self.root.after(20, type_out, k, n + 1)
                else:
                    self.root.after(110, type_out, k + 1, 0)
            type_out()

        def end_choice(again):
            if not g.get("end_ready"):
                return
            if again and not daily:
                self.hack_game(level)
            elif not again:
                self.close_overlay()

        def key(ev):
            ks = ev.keysym
            if ks == "Escape":
                return None
            if g["over"]:
                if ks in ("Return", "KP_Enter", "space"):
                    end_choice(True)
                return "break"
            if not g["ready"]:
                g["skip"] = True
                return "break"
            moves = {"Left": (-1, 0), "Right": (1, 0), "Up": (0, -1), "Down": (0, 1),
                     "a": (-1, 0), "d": (1, 0), "w": (0, -1), "s": (0, 1)}
            if ks in moves:
                step(*moves[ks])
            elif ks in ("Return", "KP_Enter", "space"):
                select()
            elif ks == "ISO_Left_Tab" or (ks == "Tab" and getattr(ev, "state", 0) & 1):
                next_word(-1)
            elif ks == "Tab":
                next_word(1)
            elif ks in ("h", "H"):
                g["assist"] = not g["assist"]
                g["assisted"] = g["assisted"] or g["assist"]
                self.cfg["hack_assist"] = g["assist"]
                self.save()
                self.ui_sound.play("hack_assist")
                recolor()
                highlight(g["target"])
                draw_hint()
            return "break"

        c.bind("<KeyPress>", key)
        c.bind("<Motion>", on_motion)
        c.bind("<Button-1>", on_click)
        c.focus_set()

        def reveal(k=0, n=0):
            if self.overlay is not ov:
                return
            if g.get("skip"):
                for item, text in header + addr_ids:
                    c.itemconfigure(item, text=text)
                k = len(header) + HACK_ROWS * 2
            if k < len(header):
                item, text = header[k]
                c.itemconfigure(item, text=text[:n])
                if n % 2 == 0:
                    self.ui_sound.play("hack_print")
                if n < len(text):
                    self.root.after(18, reveal, k, n + 1)
                else:
                    self.root.after(90, reveal, k + 1, 0)
                return
            row = k - len(header)
            if row < HACK_ROWS * 2:
                item, text = addr_ids[row]
                c.itemconfigure(item, text=text)
                for i in range(row * HACK_COLS, (row + 1) * HACK_COLS):
                    c.itemconfigure(char_ids[i], text=dump[i])
                self.ui_sound.play("hack_print")
                self.root.after(28, reveal, k + 1, 0)
                return
            for i in range(HACK_SIZE):
                c.itemconfigure(char_ids[i], text=dump[i])
            draw_attempts()
            g["ready"], g["t_play"], g["target"] = True, time.time(), None
            recolor()
            draw_hint()
            move_to(0, sound=False)
            tick()

        def tick():
            if self.overlay is not ov:
                return
            if not g["over"]:
                draw_log()
                draw_badge()
                c.itemconfigure(sub, fill=P["err"] if g["attempts"] == 1 and int(time.time() * 2) % 2 == 0 else P["fg"])
            ov["after"] = self.root.after(200, tick)
        reveal()
