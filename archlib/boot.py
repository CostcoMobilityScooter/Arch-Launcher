"""ARCH · boot screen: part of the Arch class (see archlib/main.py)."""


def hardware_names():
    """(CPU name, GPU name) from the registry; quick, and blank if Windows doesn't say."""
    cpu = gpu = ""
    if not IS_WIN:
        return cpu, gpu
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
            cpu = re.sub(r"\s+", " ", str(winreg.QueryValueEx(k, "ProcessorNameString")[0])).strip()
        base = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
        names = []
        for i in range(6):
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, f"{base}\\{i:04d}") as k:
                    names.append(str(winreg.QueryValueEx(k, "DriverDesc")[0]))
            except OSError:
                continue
        good = [n for n in names if not re.search(r"basic|virtual|remote|parsec|meta|idd", n, re.I)]
        gpu = next((n for n in good if re.search(r"nvidia|geforce|rtx|radeon|rx ", n, re.I)), good[0] if good else "")
    except (OSError, ImportError):
        pass
    return cpu, gpu


class _BootMixin:
    # ══════════════════════════════════════════════════════════════════════════
    # Boot screen
    # ══════════════════════════════════════════════════════════════════════════

    def _boot_lines(self, long_=True):
        """(text, tone, seconds until the next line). Built from the real system."""
        rnd = random.Random()
        L = []

        def add(text, tone="fg", gap=0.06):
            L.append((text, tone, gap))

        def hexline(gap=0.03):
            addr = rnd.randrange(0x10000000, 0x7FFFFFFF) & ~0xF
            add(f"{addr:08X}  " + " ".join(f"{rnd.randrange(256):02X}" for _ in range(16)), "dim", gap)

        user = (os.environ.get("USERNAME") or os.environ.get("USER") or "user").upper()
        threads = (psutil.cpu_count() if psutil else os.cpu_count()) or 1
        cpu, gpu = hardware_names()
        add(f"ARCH-OS BIOS  v{VERSION}", gap=0.15)
        add(f"(C) {dt.date.today().year}  {user}", "dim", 0.15)
        add("", gap=0.1)
        add("INITIALIZING HARDWARE ...", gap=0.35)
        if cpu:
            add(f"CPU ................ {cpu.upper()[:44]}", gap=0.12)
        add(f"CPU0 ............... {threads} THREADS ONLINE", gap=0.1)
        if gpu:
            add(f"GPU ................ {gpu.upper()[:44]}", gap=0.14)
        try:
            freq = psutil.cpu_freq() if psutil else None
            if freq and freq.max:
                add(f"CLOCK .............. {freq.max:,.0f} MHZ", gap=0.1)
        except Exception:
            pass
        total = psutil.virtual_memory().total if psutil else 8 * 1024 ** 3
        steps = 14 if long_ else 6
        for k in range(1, steps + 1):
            add(f"MEMORY TEST ........ {int(total * k / steps / 1024):>14,} K", "dim" if k < steps else "fg",
                0.09 if long_ else 0.05)
        add("MEMORY ............. OK", gap=0.25 if long_ else 0.1)
        for _ in range(18 if long_ else 6):
            hexline(0.03 if long_ else 0.02)
        add("LOADING MODULES ...", gap=0.2 if long_ else 0.08)
        for m in ("core.launcher", "games.library", "play.tracker", "deals.feed", "ui.phosphor", "themes", "vault.crypt",
                  "net.stack", "discord.ipc", "media.player", "files.index", "sound.synth"):
            add(f"LOAD {m:<18} ......... OK", gap=0.07 if long_ else 0.035)
        if long_:
            add("", gap=0.1)
            add("MOUNTING FILESYSTEMS ...", gap=0.3)
            if psutil:
                try:
                    for part in psutil.disk_partitions(all=False)[:4]:
                        du = psutil.disk_usage(part.mountpoint)
                        add(f"DISK {part.mountpoint[:10]:<10} {part.fstype[:6]:<6} ... {fmt_bytes(du.free)} FREE", gap=0.12)
                except Exception:
                    pass
            home = os.path.expanduser("~")
            for folder in user_folders()[:8]:
                add(f"MOUNT {folder.replace(home, '~', 1)[:34]:<34} OK", gap=0.08)
            for _ in range(10):
                hexline()
            add("", gap=0.1)
            add("ENUMERATING NETWORK ...", gap=0.3)
            if psutil:
                try:
                    for name, st in list(psutil.net_if_stats().items())[:5]:
                        add(f"NET  {name[:22]:<22} ......... {'UP' if st.isup else 'DOWN'}", gap=0.12)
                except Exception:
                    pass
            add("", gap=0.1)
            for svc in ("clock", "scheduler", "clipboard monitor", "file index", "hotkeys", "remote link",
                        "discord link", "sound engine", "vault", "theme engine", "app scanner"):
                add(f"[ OK ]  STARTED {svc.upper()}", gap=0.13)
        add("SCANNING LIBRARY ...", gap=0.2 if long_ else 0.08)
        steam = ((self.steam_cache or {}).get("data") or {}).get("games")
        n_games = (len(steam) if steam else 0) + len(self.other_games or [])
        add(f"GAMES .............. {n_games} INSTALLED" if self.steam_cache is not None else
            "GAMES .............. SCANNING STEAM, EPIC, GOG, RIOT, XBOX", gap=0.12)
        sessions = len(self.cfg.get("play_log", []))
        if sessions:
            add(f"PLAY SESSIONS ...... {sessions:,} LOGGED", gap=0.1)
        add(f"APPLICATIONS ....... {len(self.apps)} FOUND" if self.apps_ready else
            "APPLICATIONS ....... INDEXING", gap=0.12)
        open_todos = sum(1 for t in self.cfg.get("todos", []) if not (isinstance(t, dict) and t.get("done")))
        add(f"TASKS .............. {open_todos} OPEN", gap=0.12)
        add(f"THEME .............. {self.cfg.get('theme', 'green').upper()}", gap=0.12)
        for _ in range(8 if long_ else 4):
            hexline(0.025)
        add("", gap=0.15)
        add("ALL SYSTEMS NOMINAL", gap=0.4 if long_ else 0.2)
        add("INITIALIZING INTERFACE ...", gap=0.6 if long_ else 0.3)
        return L

    def _boot_plan(self, lines, welcome, status):
        long_ = self.cfg.get("boot_style", "long") != "short"
        p = {"long": long_, "crt_end": 2.1 if long_ else 0.7}
        times, t = [], p["crt_end"] + 0.15
        for _, _, gap in lines:
            times.append(t)
            t += gap
        p["times"] = times
        p["mascot_at"] = t + 0.15
        p["sub_at"] = p["mascot_at"] + (0.7 if long_ else 0.45)
        p["char"] = 0.035 if long_ else 0.025
        p["welcome_at"] = p["mascot_at"] + (1.1 if long_ else 0.6)
        p["status_at"] = p["welcome_at"] + len(welcome) * p["char"] + (0.3 if long_ else 0.1)
        p["end"] = p["status_at"] + len(status) * 0.02 + (2.0 if long_ else 0.5)
        return p

    @staticmethod
    def _round_rect(c, x1, y1, x2, y2, r, **kw):
        pts = [x1 + r, y1, x1 + r, y1, x2 - r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y1 + r, x2, y2 - r,
               x2, y2 - r, x2, y2, x2 - r, y2, x2 - r, y2, x1 + r, y2, x1 + r, y2, x1, y2, x1, y2 - r,
               x1, y2 - r, x1, y1 + r, x1, y1 + r, x1, y1]
        return c.create_polygon(*pts, smooth=True, **kw)

    def _draw_mascot(self, c, cx, cy, u, t, wave=True, color=None, msg=None):
        """ARCH's mascot, Archie: a little arch with a screen for a face (the logo come to life). It walks in,
        hops, lands with a squash, says hello and waves, then idles: breathing, blinking, antenna glowing.
        `t` is seconds since it appeared; wave=False draws a still pose; msg replaces its greeting."""
        P = self.P
        col = color or P["fg"]
        body = mix_color(P["bg"], col, 0.13)
        shade = mix_color(P["bg"], col, 0.07)
        shine = mix_color(P["bg"], col, 0.42)
        visor = mix_color(P["bg"], "#000000", 0.6)
        dimc = mix_color(P["bg"], col, 0.45)
        lw = max(2, int(u * 0.42))
        thin = max(1, int(u * 0.22))
        limb = max(3, int(u * 0.8))
        tg = "mascot"
        c.delete(tg)

        # ── motion ──
        bob, tilt, hop, sx, sy = 0.0, 0.0, 0.0, 1.0, 1.0
        lift, swing = [0.0, 0.0], [0.0, 0.0]
        happy = False                                              # ^ ^ eyes
        arm_r = 0.0                                                # right arm: 0 hanging, 1 raised to wave
        if wave:
            if 0.45 <= t < 2.7:                                    # walking in place
                ph = (t - 0.45) * 7.0
                step = math.sin(ph)
                bob = -abs(step) * 0.55 * u
                tilt = math.radians(3.2) * step
                lift = [max(0.0, step) * 1.6 * u, max(0.0, -step) * 1.6 * u]
                swing = [math.cos(ph) * 0.7 * u, -math.cos(ph) * 0.7 * u]
            elif 2.7 <= t < 3.3:                                   # hop
                k = (t - 2.7) / 0.6
                hop = math.sin(math.pi * k) * 3.4 * u
                sy = 1.0 + 0.08 * math.sin(math.pi * k)
                sx = 1.0 / sy
                lift = [hop + 0.6 * u * math.sin(math.pi * k)] * 2
                happy = True
            elif 3.3 <= t < 3.62:                                  # land and squash
                k = (t - 3.3) / 0.32
                sy = 1.0 - 0.15 * math.sin(math.pi * k)
                sx = 1.0 + 0.09 * math.sin(math.pi * k)
                happy = True
            elif t >= 3.62:                                        # idle: breathing
                bob = math.sin((t - 3.62) * 2.4) * 0.25 * u
                sy = 1.0 + math.sin((t - 3.62) * 2.4) * 0.012
            if 3.7 <= t < 5.6:                                     # wave hello
                arm_r = min(1.0, (t - 3.7) / 0.25, (5.6 - t) / 0.25)
        cs, sn = math.cos(tilt), math.sin(tilt)
        piv_y = 9 * u

        def W(x, y):
            """Local coords (in units, origin = middle of the body) -> canvas coords."""
            dx = x * u * sx
            dy = (y * u - piv_y) * sy
            return cx + dx * cs - dy * sn, cy + piv_y + dx * sn + dy * cs + bob - hop

        def poly(pts, **kw):
            flat = []
            for x, y in pts:
                flat += W(x, y)
            return c.create_polygon(*flat, tags=tg, **kw)

        def line(pts, **kw):
            flat = []
            for x, y in pts:
                flat += W(x, y)
            return c.create_line(*flat, tags=tg, **kw)

        def arc(cx_, cy_, r, a0, a1, n=24):
            return [(cx_ + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
                     cy_ - r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]

        def rrect(x1, y1, x2, y2, r, **kw):
            pts = (arc(x2 - r, y1 + r, r, 90, 0, 6) + arc(x2 - r, y2 - r, r, 0, -90, 6)
                   + arc(x1 + r, y2 - r, r, 270, 180, 6) + arc(x1 + r, y1 + r, r, 180, 90, 6))
            return poly(pts, **kw)

        ground = cy + 15.6 * u
        gw = 10 * u * (1 - min(0.5, hop / (8 * u)))                # floor glow, fainter while airborne
        c.create_oval(cx - gw, ground - 0.55 * u, cx + gw, ground + 0.75 * u, fill=mix_color(P["bg"], col, 0.1),
                      outline="", tags=tg)

        # legs: two-bone IK so the knees bend outward as the feet lift
        L = 3.0 * u
        for k, side_x in enumerate((-6.2, 6.2)):
            hx, hy = W(side_x, 9.2)
            fx = cx + side_x * u + swing[k]
            fy = ground - 0.9 * u - lift[k]
            dx, dy = fx - hx, fy - hy
            d = max(1e-6, math.hypot(dx, dy))
            if d > 2 * L:
                fx, fy = hx + dx / d * 2 * L, hy + dy / d * 2 * L
                d = 2 * L
            mx, my = (hx + fx) / 2, (hy + fy) / 2
            h = math.sqrt(max(0.0, L * L - (d / 2) ** 2))
            nx, ny = -dy / d, dx / d
            if (nx < 0) != (side_x < 0):
                nx, ny = -nx, -ny
            kx, ky = mx + nx * h, my + ny * h
            c.create_line(hx, hy, kx, ky, fx, fy, fill=col, width=limb, capstyle="round", joinstyle="round", tags=tg)
            toe = -1 if side_x < 0 else 1                          # round little shoes, pointing outward
            bx1, bx2 = (fx - 2.4 * u, fx + 1.1 * u) if toe < 0 else (fx - 1.1 * u, fx + 2.4 * u)
            self._round_rect(c, bx1, fy - 0.6 * u, bx2, fy + 1.1 * u, 0.8 * u, fill=col, outline=col, tags=tg)

        # arms: little nubs; the right one waves
        for side in (-1, 1):
            sx_, sy_ = side * 8.6, 1.4
            if side == 1 and arm_r > 0:
                ang = math.radians(-55 + 135 * arm_r + math.sin(t * 14) * 25 * arm_r)
                hx_, hy_ = sx_ + math.cos(ang) * 3.9, sy_ - math.sin(ang) * 3.9
            else:
                swing_a = math.sin(t * 7) * 0.5 if 0.45 <= t < 2.7 and wave else 0
                hx_, hy_ = sx_ + side * 1.7, sy_ + 2.9 + side * swing_a
            line([(sx_, sy_), (hx_, hy_)], fill=col, width=limb, capstyle="round")

        # antenna, wobbling behind the motion, with a glowing tip
        wob = math.sin(t * 5.0) * (1.4 if 0.45 <= t < 3.62 and wave else 0.4)
        tip = (wob * 0.9, -15.4)
        line([(0, -11.2), (wob * 0.3, -13.4), tip], fill=col, width=thin + 1, smooth=True, capstyle="round")
        pulse = 0.5 + 0.5 * math.sin(t * 3.2)
        tx_, ty_ = W(*tip)
        for r_, mixv in ((1.6, 0.12 + 0.1 * pulse), (0.85, 1.0)):
            c.create_oval(tx_ - r_ * u, ty_ - r_ * u, tx_ + r_ * u, ty_ + r_ * u, outline="",
                          fill=mix_color(P["bg"], col, mixv), tags=tg)

        # body: an arch, a round dome on two pillars with a doorway between them
        outline_pts = ([(-9, 9.2)] + arc(0, -2.2, 9, 180, 0, 32) + [(9, 9.2), (3.4, 9.2)]
                       + arc(0, 5.8, 3.4, 0, 180, 14) + [(-3.4, 9.2)])
        poly(outline_pts, fill=body, outline=col, width=lw, joinstyle="round")
        poly([(4.6, 9.2)] + arc(0, 5.8, 4.6, 0, 180, 14) + [(-4.6, 9.2), (-3.4, 9.2)]
             + arc(0, 5.8, 3.4, 180, 0, 14) + [(3.4, 9.2)], fill=shade, outline="")      # shadow round the doorway
        line(arc(0, -2.2, 7.6, 150, 112, 10), fill=shine, width=thin + 1, capstyle="round")  # shine on the dome
        # face: a screen with pixel eyes and a cursor for a mouth
        rrect(-6.4, -8.4, 6.4, -0.2, 2.0, fill=visor, outline=col, width=thin)
        for yy in (-7.0, -5.5, -4.0, -2.5, -1.0):                                         # scanlines
            line([(-5.6, yy), (5.6, yy)], fill=mix_color(visor, col, 0.06), width=1)
        look = math.sin(t * 7) * 0.35 if wave and 0.45 <= t < 2.7 else 0.0
        blink = wave and not happy and (t % 3.4) > 3.25
        for ex in (-2.7, 2.7):
            ex += look
            if happy:
                line([(ex - 1.1, -4.0), (ex, -5.4), (ex + 1.1, -4.0)], fill=col, width=thin + 1,
                     capstyle="round", joinstyle="round")
            elif blink:
                line([(ex - 1.0, -4.6), (ex + 1.0, -4.6)], fill=col, width=thin + 1, capstyle="round")
            else:
                rrect(ex - 1.0, -6.3, ex + 1.0, -3.0, 0.5, fill=col, outline="")
                x_, y_ = W(ex - 0.45, -5.7)                                               # glint
                c.create_rectangle(x_, y_, x_ + 0.4 * u, y_ + 0.4 * u, fill=visor, outline="", tags=tg)
        if int(t * 2.5) % 2 == 0 or happy:
            line([(-0.9 + look, -1.6), (0.9 + look, -1.6)], fill=col, width=thin + 1, capstyle="round")
        for ex in (-4.9, 4.9):                                                            # cheeks
            x_, y_ = W(ex, -1.9)
            c.create_oval(x_ - 0.8 * u, y_ - 0.35 * u, x_ + 0.8 * u, y_ + 0.35 * u, outline="",
                          fill=mix_color(visor, col, 0.25), tags=tg)

        # speech bubble: types its greeting
        if msg:
            text = msg
        elif wave and t > 0.9:
            hello = "hello!"
            text = hello[:max(1, min(len(hello), int((t - 0.9) / 0.1) + 1))]
        else:
            text = ""
        if text:
            font = getattr(self, "_mascot_font", None) or self.f_bold
            bx, by = W(9.5, -12.5)
            tw, th = font.measure(text + "_"), font.metrics("linespace")
            pad = 0.9 * u
            self._round_rect(c, bx, by - th / 2 - pad, bx + tw + 2 * pad, by + th / 2 + pad, 1.2 * u,
                             fill=mix_color(P["bg"], col, 0.08), outline=col, width=thin, tags=tg)
            c.create_polygon(bx + 1.2 * u, by + th / 2 + pad - 1, bx + 2.8 * u, by + th / 2 + pad - 1,
                             *W(7.2, -8.6), fill=mix_color(P["bg"], col, 0.08), outline=col, width=thin, tags=tg)
            c.create_line(bx + 1.2 * u + thin, by + th / 2 + pad - 1, bx + 2.8 * u - thin, by + th / 2 + pad - 1,
                          fill=mix_color(P["bg"], col, 0.08), width=thin + 1, tags=tg)
            cursor = "_" if int(t * 2.5) % 2 == 0 else " "
            c.create_text(bx + pad, by, text=text + cursor, anchor="w", fill=col, font=font, tags=tg)

    def boot_screen(self, after=None):
        """CRT warm-up, a long wall of boot text, then the mascot. Any key or click skips."""
        P = self.P
        c = tk.Canvas(self.root, bg="#000000", highlightthickness=0)
        ov = self.open_overlay("boot", c, cover_all=True)
        state = {"done": False}

        def finish():
            if state["done"]:
                return
            state["done"] = True
            if after:
                self.root.after(10, after)
        ov["on_close"] = finish
        c.bind("<Button-1>", lambda e: self.close_overlay())
        c.bind("<KeyPress>", lambda e: self.close_overlay())
        c.focus_set()
        self.root.update_idletasks()
        W, H = max(self.root.winfo_width(), 400), max(self.root.winfo_height(), 300)
        lh = self.f_main.metrics("linespace") + 3
        f_title = tkfont.Font(self.root, family=self.family, size=max(14, int(self.f_main.cget("size")) + 10), weight="bold")
        ov["fonts"] = f_title

        user = os.environ.get("USERNAME") or os.environ.get("USER") or "friend"
        welcome = f"welcome back, {user}"
        open_todos = sum(1 for t in self.cfg.get("todos", []) if not (isinstance(t, dict) and t.get("done")))
        now = dt.datetime.now()
        status = (f"{now.strftime('%A %d %B').lower()}  ·  {now.strftime('%H:%M')}  ·  "
                  f"{open_todos} open task{'s' if open_todos != 1 else ''}")
        long_ = self.cfg.get("boot_style", "long") != "short"
        lines = self._boot_lines(long_)
        p = self._boot_plan(lines, welcome, status)
        times = p["times"]

        margin_x, top = 60, 50
        max_rows = max(5, (H - top - 40) // lh)
        st = {"shown": 0, "rows": 0, "phase": "crt"}
        unit = max(3.0, min(W, H) / 70)
        self._mascot_font = tkfont.Font(self.root, family=self.family, size=-max(10, int(unit * 2.6)), weight="bold")
        self._mascot_badge_font = tkfont.Font(self.root, family=self.family, size=-max(7, int(unit * 1.1)), weight="bold")
        ov["mascot_fonts"] = (self._mascot_font, self._mascot_badge_font)
        m_cx, m_cy = W / 2, H / 2 - 6 * unit
        text_y = m_cy + 19 * unit
        rnd = random.Random()
        start = time.time()
        stages = [i for i, (txt, _, _) in enumerate(lines) if txt.endswith(" ...")]
        chips = []                                               # the "ready" card: last game, this week, free games
        try:
            last = None
            for gid, name, s_, secs in reversed(self.cfg.get("play_log", [])):
                last = name
                break
            for e in reversed(self.cfg.get("launch_log", [])):
                if isinstance(e, dict) and ":" in str(e.get("app", "")) and not last:
                    last = e["app"].split(":", 1)[1]
                    break
            if last:
                chips.append(("▶", "continue", last[:26]))
            ps_ = play_stats(self.cfg.get("play_log", []))
            if ps_["week"]:
                chips.append(("▮", "this week", self._fmt_play(ps_["week"]) + (f" · {ps_['streak']}d streak" if ps_["streak"] > 1 else "")))
            free = (self._deals_cached() or {}).get("free", []) if self.cfg.get("deals", True) else []
            if free:
                chips.append(("★", "free to keep", f"{len(free)} game{'s' if len(free) != 1 else ''} · type deals"))
        except Exception:
            chips = []

        def frame():
            if self.overlay is not ov:
                return
            t = time.time() - start
            crt = p["crt_end"]
            if not st.get("sounded") and t < 2.5:                # the first time ever it may still be working it out
                st["sounded"] = self.ui_sound.play("start")
            # 1. CRT warm-up: line, bloom, flickering static, settle
            if t < crt:
                c.delete("crt")
                cy = H / 2
                a, b_ = crt * 0.08, crt * 0.2
                if t < a:
                    half = W * (t / a) / 2
                    c.create_line(W / 2 - half, cy, W / 2 + half, cy, fill="#ffffff", width=2, tags="crt")
                elif t < b_:
                    h = max(2, H * ((t - a) / (b_ - a)) / 2)
                    c.create_rectangle(0, cy - h, W, cy + h, fill=mix_color(P["fg"], "#ffffff", 0.5), outline="", tags="crt")
                else:
                    k = (t - b_) / (crt - b_)
                    flicker = rnd.random() < 0.25 * (1 - k)
                    c.configure(bg=mix_color(P["fg"], P["bg"], min(1.0, k * 1.3)) if not flicker else "#000000")
                    for _ in range(int(160 * (1 - k)) + 10):     # static snow
                        x, y = rnd.uniform(0, W), rnd.uniform(0, H)
                        w_ = rnd.uniform(2, 40)
                        c.create_rectangle(x, y, x + w_, y + 2, outline="",
                                           fill=mix_color(P["bg"], "#ffffff", rnd.uniform(0.2, 0.8) * (1 - k * 0.7)),
                                           tags="crt")
                    if rnd.random() < 0.3:                       # rolling band
                        by = rnd.uniform(0, H)
                        c.create_rectangle(0, by, W, by + rnd.uniform(6, 40), outline="", tags="crt",
                                           fill=mix_color(P["bg"], P["fg"], 0.25 * (1 - k)))
            elif st["phase"] == "crt":
                st["phase"] = "log"
                c.delete("crt")
                c.configure(bg=P["bg"])
                for y in range(0, H, 3):
                    c.create_line(0, y, W, y, fill="#000000", tags="scan")
            # 2. Wall of boot text
            if st["phase"] == "log":
                while st["shown"] < len(lines) and times[st["shown"]] <= t:
                    txt, tone, _ = lines[st["shown"]]
                    if txt and t - st.get("ticked", 0) > 0.055:   # a click per line, but never a machine-gun rattle
                        st["ticked"] = t
                        self.ui_sound.play("tick")
                    st["shown"] += 1
                    if st["rows"] >= max_rows:
                        c.move("log", 0, -lh)
                        for item in c.find_withtag("log"):
                            if c.coords(item)[1] < top - lh / 2:
                                c.delete(item)
                    else:
                        st["rows"] += 1
                    c.create_text(margin_x, top + (st["rows"] - 1) * lh, text=txt, anchor="nw", font=self.f_main,
                                  fill=P["fg"] if tone == "fg" else P["dim"], tags=("log", tone))
                    c.tag_raise("scan")
                c.itemconfigure("fg", fill=P["dim"] if rnd.random() < 0.05 else P["fg"])
                c.delete("prog")                                 # loading bar along the bottom
                k = min(1.0, st["shown"] / max(1, len(lines)))
                stage = next((lines[i][0][:-4] for i in reversed(stages) if i < st["shown"]), "STARTING")
                bw_ = min(560, W - 2 * margin_x)
                bx_, by_ = W - margin_x - bw_, H - 34
                c.create_text(bx_, by_ - 14, text=stage, anchor="w", font=self.f_small, fill=P["dim"], tags="prog")
                c.create_text(bx_ + bw_, by_ - 14, text=f"{int(k * 100):>3}%", anchor="e", font=self.f_small, fill=P["fg"], tags="prog")
                c.create_rectangle(bx_, by_, bx_ + bw_, by_ + 6, outline=P["dim"], tags="prog")
                c.create_rectangle(bx_, by_, bx_ + bw_ * k, by_ + 6, fill=P["fg"], outline="", tags="prog")
                c.delete("cur")
                if int(t * 6) % 2 == 0:
                    c.create_text(margin_x, top + st["rows"] * lh, text="█", anchor="nw", font=self.f_main,
                                  fill=P["fg"], tags="cur")
                    c.tag_raise("scan")
                if t >= p["mascot_at"]:
                    c.delete("log", "cur", "prog")
                    st["phase"] = "mascot"
                    self.ui_sound.play("ready")
                    c.create_text(W / 2, text_y, text="", font=f_title, fill=P["fg"], tags="title")
                    c.create_text(W / 2, text_y + lh * 1.6, text="", font=self.f_main, fill=P["dim"], tags="sub")
                    c.create_text(W / 2, text_y + lh * 3.4, text="", font=self.f_main, fill=P["fg"], tags="welcome")
                    c.create_text(W / 2, text_y + lh * 4.6, text="", font=self.f_small, fill=P["dim"], tags="status")
            # 3. Mascot, name, welcome
            if st["phase"] == "mascot":
                mt = t - p["mascot_at"]
                if mt < 0.45:                                    # flicker in
                    on = int(mt / 0.07) % 2 == 1
                    self._draw_mascot(c, m_cx + (rnd.uniform(-3, 3) if not on else 0), m_cy, unit, mt,
                                      wave=False, color=P["fg"] if on else P["dim"])
                else:
                    self._draw_mascot(c, m_cx, m_cy, unit, mt)
                if t >= p["sub_at"]:
                    c.itemconfigure("title", text="ARCH")
                    c.itemconfigure("sub", text=f"ARCH-OS {VERSION}")
                if t >= p["welcome_at"]:
                    nchar = min(len(welcome), int((t - p["welcome_at"]) / p["char"]))
                    typing = nchar < len(welcome) or t < p["status_at"]
                    c.itemconfigure("welcome", text=welcome[:nchar] + ("█" if typing and int(t * 3) % 2 == 0 else " "))
                if t >= p["status_at"]:
                    c.itemconfigure("status", text=status[:min(len(status), int((t - p["status_at"]) / 0.02))])
                    if chips:
                        c.delete("chips")
                        cw_, gap_ = 230, 14
                        x_ = W / 2 - (len(chips) * cw_ + (len(chips) - 1) * gap_) / 2
                        y_ = text_y + lh * 6.2
                        for i, (glyph, k_, v_) in enumerate(chips):
                            a_ = max(0.0, min(1.0, (t - p["status_at"] - 0.25 - i * 0.18) / 0.35))
                            if a_ <= 0:
                                continue
                            col = mix_color(P["bg"], P["fg"], a_)
                            dy_ = (1 - a_) * 14
                            c.create_rectangle(x_, y_ + dy_, x_ + cw_, y_ + 52 + dy_, outline=mix_color(P["bg"], P["dim"], a_),
                                               fill=mix_color(P["bg"], P["bar"], a_), tags="chips")
                            c.create_text(x_ + 20, y_ + 26 + dy_, text=glyph, font=self.f_bold, fill=col, tags="chips")
                            c.create_text(x_ + 40, y_ + 16 + dy_, text=k_.upper(), anchor="w", font=self.f_small,
                                          fill=mix_color(P["bg"], P["dim"], a_), tags="chips")
                            c.create_text(x_ + 40, y_ + 34 + dy_, text=v_, anchor="w", font=self.f_small, fill=col, tags="chips")
                            x_ += cw_ + gap_
                c.tag_raise("scan")
            if st["phase"] != "crt" and t > 1.0:
                c.delete("skip")
                c.create_text(W - 16, H - 10 if st["phase"] == "mascot" else 16, text="any key skips", anchor="se" if st["phase"] == "mascot" else "ne",
                              font=self.f_small, fill=mix_color(P["bg"], P["dim"], 0.6), tags="skip")
            if t >= p["end"] + (1.2 if chips else 0):
                self.close_overlay()
                return
            ov["after"] = self.root.after(16, frame)
        frame()
