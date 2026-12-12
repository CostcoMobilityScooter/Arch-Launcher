"""ARCH · the Discord mini app: a live preview, custom presences, presets, phrases, sharing, channels and setup."""


WEBHOOK_RE = r"https://(?:ptb\.|canary\.)?discord(?:app)?\.com/api/webhooks/\d+/[\w-]+"
DISCORD_ICONS = ["", "arch", "focus", "video", "music", "hack", "web", "idle", "lock"]
ICON_GLYPH = {"arch": "◈", "focus": "◎", "video": "▶", "music": "♪", "hack": ">_", "web": "◍", "idle": "☾", "lock": "▣"}


def post_webhook(url, content="", file_path=None, username="ARCH"):
    """Sends a message (and optionally a file) to a Discord channel through its webhook."""
    payload = {"content": content[:2000], "username": username, "allowed_mentions": {"parse": []}}
    if not file_path:
        req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST",
                                     headers={"Content-Type": "application/json", "User-Agent": "ARCH"})
    else:
        boundary = "----arch" + secrets.token_hex(12)
        with open(file_path, "rb") as f:
            blob = f.read()
        if len(blob) > 24 * 1024 * 1024:
            raise ValueError("that file is too big for Discord (25 MB)")
        name = os.path.basename(file_path).replace('"', "")
        ctype = "image/png" if name.lower().endswith(".png") else "application/octet-stream"
        body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"payload_json\"\r\nContent-Type: application/json\r\n\r\n"
                f"{json.dumps(payload)}\r\n--{boundary}\r\nContent-Disposition: form-data; name=\"files[0]\"; filename=\"{name}\"\r\n"
                f"Content-Type: {ctype}\r\n\r\n").encode() + blob + f"\r\n--{boundary}--\r\n".encode()
        req = urllib.request.Request(url, data=body, method="POST",
                                     headers={"Content-Type": f"multipart/form-data; boundary={boundary}", "User-Agent": "ARCH"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.status


class _DiscordStudioMixin:
    # ── sending to channels ──

    def _hooks(self):
        return self.cfg.setdefault("discord_hooks", {})

    def discord_post(self, content="", file_path=None, hook=None, done=None):
        hooks = self._hooks()
        if not hooks:
            self.line("No Discord channels yet: discord hook add <name> <webhook link> (the Discord app → Post explains)", "err")
            return
        name = hook if hook in hooks else next(iter(hooks))

        def work():
            try:
                post_webhook(hooks[name], content, file_path)
                self.plinel(f"Posted to {name}.", "good")
                self.call(self.toast, "Posted to Discord", f"#{name}" + (f" · {os.path.basename(file_path)}" if file_path else ""), "↗")
                if done:
                    self.call(done)
            except urllib.error.HTTPError as e:
                self.plinel(f"Discord refused it ({e.code}). If the channel's webhook was deleted, add it again.", "err")
            except ValueError as e:
                self.plinel(str(e), "err")
        self.job("discord post", work)

    def _latest_snap(self):
        snaps = sorted(glob.glob(os.path.join(self.SNAP_DIR, "*.png")), key=os.path.getmtime)
        return snaps[-1] if snaps else None

    def _song_line(self):
        pl = self.player
        if pl and pl.get("state") and pl["state"].get("kind") != "local":
            ps = pl["state"]
            return f"🎵 now playing: **{ps.get('title', '')}** · {ps.get('channel', '')}\nhttps://www.youtube.com/watch?v={ps.get('id', '')}"
        if self.np_info:
            return f"🎵 now playing: **{self.np_info.get('title', '')}** by {self.np_info.get('artist', '')}"
        return None

    # ── the mini app ──

    def open_discord_app(self, section=0):
        P = self.P
        c = tk.Canvas(self.body, bg=P["bg"], highlightthickness=0)
        ov = self.open_overlay("discordapp", c)
        st = {"sec": section, "row": 0, "hits": [], "nav": [], "msg": ""}
        cfg = self.cfg
        SECTIONS = ["Status", "Custom", "Phrases", "Share", "Post", "Setup"]
        custom = cfg.setdefault("discord_custom", {"type": 0, "details": "Vibing", "state": "in ARCH", "timer": "elapsed"})

        def quiet(*args):
            self._quietly(self.c_discord, " ".join(args))

        def ask_field(label, cur, setter):
            def got(v):
                if v.strip() == "-":
                    setter("")
                elif v.strip():
                    setter(v.strip())
                self.save()
                c.focus_set()
            self.ask(f"{label} (enter keeps it · - clears it) [{str(cur)[:40]}]: ", got)

        def setc(k):
            return lambda v: custom.__setitem__(k, v)

        def edit_button(store, i):
            def label_got(lbl):
                lbl = lbl.strip()
                if lbl == "-":
                    if i < len(store):
                        store.pop(i)
                    self.save()
                    return
                if not lbl:
                    return

                def url_got(u):
                    u = u.strip()
                    if not re.match(r"https?://", u):
                        flash("a button needs a link starting with https://")
                        return
                    b = {"label": lbl[:32], "url": u}
                    store[i:i + 1] = [b]
                    self.save()
                    c.focus_set()
                self.ask(f"button link for “{lbl[:32]}”: ", url_got)
            cur = store[i]["label"] if i < len(store) else ""
            self.ask(f"button text (- removes it) [{cur}]: ", label_got)

        def edit_phrase(key):
            ph = self.discord_phrase(key)
            keys = sorted(DISCORD_PHRASES[key].get("sample", {}))
            hint = (" use " + " ".join("{" + k + "}" for k in keys)) if keys else ""
            over = cfg.setdefault("discord_phrases", {}).setdefault(key, {})

            def save_val(field):
                def got(v):
                    v = v.strip()
                    if v == "-":
                        over[field] = ""
                    elif v:
                        over[field] = v
                    self.save()
                return got

            def step3(_=None):
                types = {"playing": 0, "listening": 2, "watching": 3, "competing": 5}

                def got(v):
                    if v.strip().lower() in types:
                        over["type"] = types[v.strip().lower()]
                    self.save()

                    def icon_got(icon):
                        icon = icon.strip().lower()
                        if icon == "-":
                            over["small"] = ""
                        elif icon:
                            over["small"] = icon
                        self.save()
                        c.focus_set()
                    self.ask(f"little icon ({', '.join(i for i in DISCORD_ICONS if i)}, - for none) [{ph.get('small') or 'none'}]: ", icon_got)
                self.ask(f"shows as playing / watching / listening / competing [{DISCORD_TYPES[int(ph.get('type', 0))].split()[0].lower()}]: ", got)
            self.ask(f"{ph['label']} · top line{hint} [{ph['details']}]: ",
                     lambda v: (save_val("details")(v), self.ask(f"second line{hint} [{ph['state']}]: ",
                                                                 lambda v2: (save_val("state")(v2), step3()))))

        def flash(msg):
            st["msg"] = msg
            draw()
            self.root.after(3000, lambda: st["msg"] == msg and (st.__setitem__("msg", ""), draw()))

        def rows():
            sec = SECTIONS[st["sec"]]
            on = bool(self.discord)
            if sec == "Status":
                running = None
                if psutil:
                    try:
                        running = any("discord" in (p.info["name"] or "").lower() for p in psutil.process_iter(["name"]))
                    except Exception:
                        running = None
                cid = cfg.get("discord_client_id") or ARCH_DISCORD_APP_ID
                status = self.discord["status"] if on else "off"
                return [("Discord status", "toggle", lambda: on, lambda v: quiet("on" if v else "off"), None),
                        ("Mode", "choice", lambda: cfg.get("discord_mode", "auto"),
                         lambda v: (cfg.__setitem__("discord_mode", v), v == "custom" and cfg.__setitem__("discord_custom_since", time.time()), self.save()),
                         ["auto", "custom"]),
                        ("Private (only “Using ARCH”)", "toggle", lambda: bool(cfg.get("discord_private")),
                         lambda v: (cfg.__setitem__("discord_private", v), self.save()), None),
                        ("connection: " + status, "info", None, None, None),
                        (("✓" if running else "✗" if running is False else "?") + " the Discord app is open (the browser version can't show statuses)", "info", None, None, None),
                        (("✓" if cid else "✗") + (" an app ID is set" if cid else " no app ID yet: see Setup"), "info", None, None, None),
                        ("· in Discord: Settings → Activity Privacy → “Share your detected activities with others” is on", "info", None, None, None),
                        ("· ARCH and Discord both run normally (not one of them as administrator)", "info", None, None, None),
                        ("· pictures need the icons uploaded to your app (Setup), and take a few minutes to appear", "info", None, None, None)]
            if sec == "Custom":
                tnames = {0: "playing", 2: "listening", 3: "watching", 5: "competing"}
                pres = cfg.setdefault("discord_presets", {})
                presets = [("Saved statuses (enter uses one · del removes it)", "info", None, None, None)] + \
                          [(f"★ {name} · {p.get('details', '')} {('· ' + p['state']) if p.get('state') else ''}", "action", None,
                            (lambda v=None, n=name: self.c_discord(f"preset {n}")), ("preset", name)) for name, p in pres.items()] + \
                          [("Save this custom status…", "action", None,
                            lambda v=None: self.ask("name it (like studying): ",
                                                    lambda n: n.strip() and (pres.__setitem__(n.strip()[:24], json.loads(json.dumps(custom))),
                                                                             self.save(), flash(f"saved {n.strip()[:24]}"))), None),
                           ("Back to automatic", "action", None, lambda v=None: (cfg.__setitem__("discord_mode", "auto"), self.save(),
                                                                               flash("back to automatic")), None)]
                return [("Use this custom status now", "action", None,
                         lambda v=None: (cfg.__setitem__("discord_mode", "custom"), cfg.__setitem__("discord_custom_since", time.time()),
                                         self.save(), flash("now showing your custom status")), None),
                        ("Shows as", "choice", lambda: tnames.get(int(custom.get("type", 0)), "playing"),
                         lambda v: custom.__setitem__("type", {n: k for k, n in tnames.items()}[v]), list(tnames.values())),
                        (f"Top line · {custom.get('details') or '—'}", "edit", None, lambda v=None: ask_field("top line", custom.get("details", ""), setc("details")), None),
                        (f"Second line · {custom.get('state') or '—'}", "edit", None, lambda v=None: ask_field("second line", custom.get("state", ""), setc("state")), None),
                        (f"Big picture · {custom.get('large') or 'arch'}", "edit", None,
                         lambda v=None: ask_field("big picture: an icon name (arch, focus, video…) or an https image link", custom.get("large", ""), setc("large")), None),
                        (f"Big picture hover text · {custom.get('large_text') or '—'}", "edit", None,
                         lambda v=None: ask_field("text when you hover the picture", custom.get("large_text", ""), setc("large_text")), None),
                        ("Little icon", "choice", lambda: custom.get("small", ""), setc("small"), DISCORD_ICONS),
                        (f"Little icon hover text · {custom.get('small_text') or '—'}", "edit", None,
                         lambda v=None: ask_field("text when you hover the icon", custom.get("small_text", ""), setc("small_text")), None),
                        ("Timer", "choice", lambda: custom.get("timer", "elapsed"), setc("timer"), ["none", "elapsed", "until"]),
                        (f"Count down until · {custom.get('until') or '—'}", "edit", None,
                         lambda v=None: ask_field("count down until (like 17:30)", custom.get("until", ""), setc("until")), None),
                        (f"Party · {custom.get('party') or '—'}", "edit", None,
                         lambda v=None: ask_field("party size like 2/5 (shows “2 of 5”)", custom.get("party", ""), setc("party")), None)] + \
                       [(f"Button {i + 1} · {(custom.get('buttons') or [{}] * 2)[i].get('label', '—') if i < len(custom.get('buttons', [])) else '—'}",
                         "edit", None, (lambda v=None, i=i: edit_button(custom.setdefault("buttons", []), i)), None) for i in range(2)] + presets
            if sec == "Phrases":
                return [(f"{ph['label']} · {self.discord_phrase(k)['details']}" + (f" | {self.discord_phrase(k)['state']}" if self.discord_phrase(k)['state'] else ""),
                         "edit", None, (lambda v=None, k=k: edit_phrase(k)), ("phrase", k)) for k, ph in DISCORD_PHRASES.items()]
            if sec == "Share":
                labels = {"videos": "YouTube titles", "thumbs": "video thumbnails", "watch_button": "a Watch on YouTube button",
                          "music": "songs you're playing", "focus": "focus sessions", "hack": "the hacking game",
                          "calendar": "“In a meeting” during calendar events", "calendar_titles": "the names of those events",
                          "apps": "ARCH windows you use (notes, paint…)", "achievements": "achievements you unlock",
                          "games": "games you start from ARCH, with their cover art",
                          "sites": "websites you visit", "files": "names of your own video and music files"}
                b = cfg.setdefault("discord_buttons", [])
                return [(label, "toggle", (lambda k=k: self._discord_share(k)),
                         (lambda v, k=k: (cfg.setdefault("discord_share", {}).__setitem__(k, v), self.save())), None) for k, label in labels.items()] + \
                       [("Buttons on your automatic status (friends see them, you don't)", "info", None, None, None)] + \
                       [(f"Button {i + 1} · " + (f"{b[i]['label']} → {b[i]['url']}" if i < len(b) else "—"), "edit", None,
                         (lambda v=None, i=i: edit_button(b, i)), None) for i in range(2)]
            if sec == "Post":
                hooks = self._hooks()
                r = [(f"#{n} · send a test message", "action", None, (lambda v=None, n=n: self.discord_post("👋 ARCH can post here.", hook=n)),
                      ("hook", n)) for n in hooks]
                r += [("Add a channel…", "action", None, lambda v=None: self.ask("channel nickname (like general): ",
                                                                                lambda n: n.strip() and self.ask("webhook link (from the channel's settings): ",
                                                                                                                 lambda u: self.c_discord(f"hook add {n.strip()} {u.strip()}"))), None)]
                if hooks:
                    r += [("Post a message…", "action", None, lambda v=None: self.ask("message: ", lambda m: m.strip() and self.discord_post(m.strip())), None),
                          ("Post my latest snap", "action", None, lambda v=None: self.c_discord("post snap"), None),
                          ("Post the song that's playing", "action", None, lambda v=None: self.c_discord("post song"), None)]
                r += [("in Discord: channel ⚙ → Integrations → Webhooks → New Webhook → Copy Webhook URL", "info", None, None, None),
                      ("anyone with that link can post there, so keep it private", "info", None, None, None)]
                return r
            if sec == "Setup":
                cid = cfg.get("discord_client_id") or ARCH_DISCORD_APP_ID
                return [(f"app ID: {cid or 'not set'}" + (" (built into ARCH)" if ARCH_DISCORD_APP_ID and not cfg.get("discord_client_id") else ""), "info", None, None, None),
                        ("1 · Open the Discord Developer Portal", "action", None, lambda v=None: self.open_url("https://discord.com/developers/applications"), None),
                        ("2 · New Application → name it ARCH → copy the Application ID", "info", None, None, None),
                        ("3 · Paste the app ID here…", "action", None,
                         lambda v=None: self.ask("application ID: ", lambda i: self.c_discord(f"appid {i.strip()}")), None),
                        ("4 · Rich Presence → Art Assets: upload the icons (opens the folder)", "action", None,
                         lambda v=None: open_target(os.path.join(BASE_DIR, "discord_assets")), None),
                        ("5 · Make it built-in, so everyone you share ARCH with skips all this", "action", None,
                         lambda v=None: self.c_discord("appid builtin"), None)]
            return []

        def preview_activity():
            sec = SECTIONS[st["sec"]]
            r = rows()
            if sec == "Phrases" and r:
                return self._discord_activity(sample=r[min(st["row"], len(r) - 1)][4][1]), f"preview: {DISCORD_PHRASES[r[min(st['row'], len(r) - 1)][4][1]]['label']}"
            if sec == "Custom":
                tag = r[min(st["row"], len(r) - 1)][4] if r else None
                if tag and tag[0] == "preset" and tag[1] in cfg.get("discord_presets", {}):
                    return self._discord_custom(cfg["discord_presets"][tag[1]]), f"preview: {tag[1]}"
                return self._discord_activity(sample="custom"), "preview: your custom status"
            return self._discord_activity(), "your friends see"

        def draw_card(x, y, act, title):
            BG, CARD, TXT, MUT, BTN = "#232428", "#2b2d31", "#f2f3f5", "#b5bac1", "#4e5058"
            w = 440
            a = self._discord_payload(act, int(cfg.get("discord_level", 0)))
            c.create_text(x, y - 10, text=title.upper(), anchor="sw", font=self.f_small, fill=P["dim"])
            buttons = a.get("buttons", [])
            h = 170 + len(buttons) * 38
            c.create_rectangle(x, y, x + w, y + h, fill=CARD, outline=BG, width=2)
            c.create_text(x + 16, y + 16, text=(DISCORD_TYPES.get(a.get("type", 0), "Playing") + " ARCH").upper()
                          if a.get("type", 0) != 0 else "PLAYING A GAME", anchor="nw", font=self.f_small, fill=MUT)
            ix, iy = x + 16, y + 42
            c.create_rectangle(ix, iy, ix + 92, iy + 92, fill="#111214", outline=BTN)
            large = str(a["assets"].get("large_image", "arch"))
            if large.startswith("http"):
                c.create_polygon(ix + 36, iy + 30, ix + 36, iy + 62, ix + 62, iy + 46, fill=TXT, outline="")
                c.create_text(ix + 46, iy + 84, text="thumbnail", font=self.f_small, fill=MUT)
            else:
                c.create_text(ix + 46, iy + 46, text=ICON_GLYPH.get(large, large[:4]), font=self.f_big, fill="#00ff88")
            small = a["assets"].get("small_image")
            if small:
                c.create_oval(ix + 68, iy + 68, ix + 100, iy + 100, fill="#111214", outline=CARD, width=3)
                c.create_text(ix + 84, iy + 84, text=ICON_GLYPH.get(small, small[:2]), font=self.f_small, fill="#00ff88")
            tx = ix + 112
            c.create_text(tx, iy + 2, text="ARCH", anchor="nw", font=self.f_bold, fill=TXT)
            ly = iy + 26
            state = a.get("state", "").strip()
            if a.get("party"):
                state += f" ({a['party']['size'][0]} of {a['party']['size'][1]})"
            for line in (a.get("details", "").strip(), state):
                if line:
                    c.create_text(tx, ly, text=line[:34] + ("…" if len(line) > 34 else ""), anchor="nw", font=self.f_small, fill=TXT if ly == iy + 26 else MUT)
                    ly += 20
            ts = a.get("timestamps", {})
            if "end" in ts:
                c.create_text(tx, ly, text=f"{fmt_secs(max(0, ts['end'] - time.time()))} left", anchor="nw", font=self.f_small, fill=MUT)
            elif "start" in ts:
                c.create_text(tx, ly, text=f"{fmt_secs(max(0, time.time() - ts['start']))} elapsed", anchor="nw", font=self.f_small, fill=MUT)
            by = y + 148
            for b in buttons:
                c.create_rectangle(x + 16, by, x + w - 16, by + 30, fill=BTN, outline="")
                c.create_text(x + w / 2, by + 15, text=b["label"], font=self.f_small, fill=TXT)
                by += 38
            if cfg.get("discord_level", 0):
                c.create_text(x, y + h + 8, anchor="nw", font=self.f_small, fill=P["dim"],
                              text="simplified: your Discord turned down some parts (discord on retries the full version)")

        def draw():
            if self.overlay is not ov:
                return
            c.delete("all")
            W, H = max(c.winfo_width(), 900), max(c.winfo_height(), 520)
            c.create_text(36, 32, text="discord", anchor="w", font=self.f_big, fill=P["fg"])
            c.create_text(36 + self.f_big.measure("discord") + 18, 34, anchor="w", font=self.f_small, fill=P["dim"],
                          text=("● " + self.discord["status"]) if self.discord else "○ off")
            st["nav"], st["hits"] = [], []
            y = 80
            for k, name in enumerate(SECTIONS):
                sel = k == st["sec"]
                if sel:
                    c.create_rectangle(26, y - 4, 196, y + 26, fill=mix_color(P["bg"], P["fg"], 0.14), outline=P["fg"])
                c.create_text(40, y + 11, text=name, anchor="w", font=self.f_main, fill=P["fg"] if sel else P["dim"])
                st["nav"].append((26, y - 4, 196, y + 26, k))
                y += 36
            act, title = preview_activity()
            cx = W - 480
            draw_card(cx, 92, act, title)
            rx, rw = 230, cx - 260
            rs = rows()
            st["row"] = max(0, min(st["row"], len(rs) - 1)) if rs else 0
            y = 84
            lh = self.f_main.metrics("linespace") + 14
            maxc = max(20, int(rw / max(self.f_main.measure("0"), 1)))
            vis = max(3, (H - 70 - 84) // lh)                    # scroll so the chosen row stays on screen
            top = st.get("top", 0)
            top = min(top, st["row"]) if st["row"] < top else (st["row"] - vis + 1 if st["row"] >= top + vis else top)
            st["top"] = top = max(0, top)
            if top:
                c.create_text(rx + rw, 70, anchor="e", text="▲ more", font=self.f_small, fill=P["dim"])
            for i, (label, kind, get, setv, tag) in enumerate(rs):
                if i < top:
                    continue
                if y > H - 70:
                    c.create_text(rx + rw, H - 62, anchor="e", text="▼ more", font=self.f_small, fill=P["dim"])
                    break
                sel = i == st["row"]
                if sel and kind != "info":
                    c.create_rectangle(rx - 10, y - 5, rx + rw, y + lh - 9, fill=mix_color(P["bg"], P["fg"], 0.1), outline=P["dim"])
                text = label if len(label) <= maxc else label[:maxc - 1] + "…"
                color = P["dim"] if kind == "info" else (P["fg"] if sel else mix_color(P["dim"], P["fg"], 0.75))
                if kind == "toggle":
                    v = get()
                    c.create_text(rx, y + 6, anchor="nw", text="●" if v else "○", font=self.f_main, fill=P["fg"] if v else P["dim"])
                    c.create_text(rx + 26, y + 6, anchor="nw", text=text, font=self.f_main, fill=color)
                elif kind == "choice":
                    c.create_text(rx, y + 6, anchor="nw", text=text, font=self.f_main, fill=color)
                    c.create_text(rx + rw - 10, y + 6, anchor="ne", text=f"◀ {get() or 'none'} ▶", font=self.f_main, fill=P["info"])
                else:
                    c.create_text(rx, y + 6, anchor="nw", text=("› " if kind in ("edit", "action") else "  ") + text,
                                  font=self.f_main if kind != "info" else self.f_small, fill=color)
                st["hits"].append((rx - 10, y - 5, rx + rw, y + lh - 9, i))
                y += lh if kind != "info" else lh - 6
            if st["msg"]:
                c.create_text(rx, H - 48, anchor="w", text=st["msg"], font=self.f_small, fill=P["info"])
            c.create_text(W / 2, H - 16, font=self.f_small, fill=P["dim"],
                          text="↑↓ choose · ←→ or tab: sections · enter / space: change · del: remove a preset, channel or phrase change · esc close")

        def change(i, step=1):
            rs = rows()
            if not 0 <= i < len(rs):
                return
            label, kind, get, setv, tag = rs[i]
            try:
                if kind == "toggle":
                    setv(not get())
                elif kind == "choice":
                    opts = tag
                    cur = get()
                    setv(opts[((opts.index(cur) if cur in opts else 0) + step) % len(opts)])
                    self.save()
                elif kind in ("edit", "action"):
                    setv()
            except Exception:
                self._log_error()
            self.ui_sound.play("tab")
            draw()

        def delete_row():
            rs = rows()
            if not rs:
                return
            tag = rs[min(st["row"], len(rs) - 1)][4]
            if not tag:
                return
            kind, name = tag
            if kind == "preset":
                cfg["discord_presets"].pop(name, None)
                flash(f"removed preset {name}")
            elif kind == "hook":
                self._hooks().pop(name, None)
                flash(f"removed #{name}")
            elif kind == "phrase":
                cfg.setdefault("discord_phrases", {}).pop(name, None)
                flash("back to the original wording")
            self.save()
            draw()

        def key(ev):
            ks = ev.keysym
            if ks == "Escape":
                return None
            if ks in ("Up", "Down"):
                rs = rows()
                st["row"] += -1 if ks == "Up" else 1
                while 0 <= st["row"] < len(rs) and rs[st["row"]][1] == "info" and any(r[1] != "info" for r in rs):
                    st["row"] += -1 if ks == "Up" else 1
                st["row"] = max(0, min(st["row"], len(rs) - 1))
                self.ui_sound.play("hack_move1")
            elif ks in ("Tab", "ISO_Left_Tab") or (ks in ("Left", "Right") and not (rows() and rows()[st["row"]][1] == "choice")):
                d = -1 if ks in ("Left", "ISO_Left_Tab") or getattr(ev, "state", 0) & 1 else 1
                st["sec"], st["row"], st["top"] = (st["sec"] + d) % len(SECTIONS), 0, 0
                self.ui_sound.play("hack_move2")
            elif ks in ("Left", "Right"):
                change(st["row"], -1 if ks == "Left" else 1)
                return "break"
            elif ks in ("Return", "KP_Enter", "space"):
                change(st["row"])
                return "break"
            elif ks == "Delete":
                delete_row()
                return "break"
            draw()
            return "break"

        def click(ev):
            c.focus_set()
            for x0, y0, x1, y1, k in st["nav"]:
                if x0 <= ev.x <= x1 and y0 <= ev.y <= y1:
                    st["sec"], st["row"], st["top"] = k, 0, 0
                    self.ui_sound.play("hack_move2")
                    draw()
                    return
            for x0, y0, x1, y1, i in st["hits"]:
                if x0 <= ev.x <= x1 and y0 <= ev.y <= y1:
                    st["row"] = i
                    change(i)
                    return

        def tick():
            if self.overlay is not ov:
                return
            draw()
            ov["after"] = self.root.after(1000, tick)
        c.bind("<KeyPress>", key)
        c.bind("<Button-1>", click)
        c.bind("<Configure>", lambda e: draw())
        c.focus_set()
        self.ui_sound.play("show")
        tick()

    @command("discord", "your Discord status: a mini app for everything it shows, plus posting to channels",
             "discord | on [app id] | off | auto | custom | preset <name> | private on|off | share [what on|off] | "
             "hook add <name> <link> | hook rm <name> | post <message> | post snap | post song | appid <id> | setup",
             group="Connect", complete=lambda a, h: ["on", "off", "auto", "custom", "preset", "private", "share", "hook", "post", "appid", "setup"])
    def c_discord(self, arg):
        sub, _, rest = arg.partition(" ")
        rest = rest.strip()
        cfg = self.cfg
        if not sub:
            if self._capture is None and not self._remote_ctx:
                self.open_discord_app()
                return
            self.kv("discord", self.discord["status"] if self.discord else "off")
            self._discord_preview()
            return
        if sub == "on":
            if rest:
                if not rest.isdigit():
                    self.line("The application ID is a long number from the Discord Developer Portal.", "err")
                    return
                cfg["discord_client_id"] = rest
            if not (cfg.get("discord_client_id") or ARCH_DISCORD_APP_ID):
                self.line("First the one-time setup: discord → Setup (or discord setup).", "dim")
                return
            cfg["discord_enabled"], cfg["discord_level"] = True, 0
            self.save()
            self.stop_discord()
            self.start_discord()
            self.line("Discord status on. It shows up within a few seconds while the Discord app is open.", "good")
        elif sub == "off":
            cfg["discord_enabled"] = False
            self.save()
            self.stop_discord()
            self.line("Discord status off.", "good")
        elif sub in ("auto", "custom"):
            cfg["discord_mode"] = sub
            if sub == "custom":
                cfg["discord_custom_since"] = time.time()
            self.save()
            self.line("Discord shows what you're doing." if sub == "auto" else "Discord shows your custom status (discord → Custom to edit it).", "good")
        elif sub == "preset":
            pres = cfg.get("discord_presets", {})
            name = next((n for n in pres if n.lower() == rest.lower()), None)
            if not name:
                self.line(f"No preset called {rest}. Presets: {', '.join(pres) or 'none yet (discord → Presets)'}", "err")
                return
            cfg["discord_custom"] = json.loads(json.dumps(pres[name]))
            cfg["discord_mode"], cfg["discord_custom_since"] = "custom", time.time()
            self.save()
            self.line(f"Discord now shows your “{name}” status. discord auto goes back to automatic.", "good")
        elif sub == "private":
            cfg["discord_private"] = rest != "off"
            self.save()
            self.line("Private: Discord only shows “Using ARCH”." if cfg["discord_private"] else "Private mode off.", "good")
        elif sub == "share":
            share = cfg.setdefault("discord_share", {})
            what, _, val = rest.partition(" ")
            if what in DISCORD_SHARE_DEFAULTS and val.strip() in ("on", "off"):
                share[what] = val.strip() == "on"
                self.save()
            for k in DISCORD_SHARE_DEFAULTS:
                on = self._discord_share(k)
                self.w(f"  {'●' if on else '○'} {k}\n", "info" if on else "dim")
        elif sub == "hook":
            act, _, more = rest.partition(" ")
            name, _, url = more.strip().partition(" ")
            if act == "add" and name and re.fullmatch(WEBHOOK_RE, url.strip()):
                self._hooks()[name.lstrip("#")[:24]] = url.strip()
                self.save()
                self.line(f"Added #{name.lstrip('#')}. Try: discord post hello", "good")
            elif act == "add":
                self.line("That doesn't look like a Discord webhook link (it starts with https://discord.com/api/webhooks/).", "err")
            elif act == "rm" and name:
                self._hooks().pop(name.lstrip("#"), None)
                self.save()
                self.line(f"Removed #{name.lstrip('#')}.", "good")
            else:
                for n in self._hooks():
                    self.w(f"  #{n}\n", "info")
                if not self._hooks():
                    self.line("No channels yet: discord hook add <name> <webhook link>", "dim")
        elif sub == "post":
            to = None
            m = re.match(r"to\s+#?(\S+)\s+(.*)$", rest)
            if m:
                to, rest = m.group(1), m.group(2)
            if rest == "snap":
                snap = self._latest_snap()
                if not snap:
                    self.line("No snaps yet. snap takes one.", "dim")
                    return
                self.discord_post("", snap, to)
            elif rest == "song":
                line = self._song_line()
                if not line:
                    self.line("Nothing is playing.", "dim")
                    return
                self.discord_post(line, None, to)
            elif rest:
                self.discord_post(rest, None, to)
            else:
                self.line("Usage: discord post hello · post snap · post song · post to #name <message>", "err")
        elif sub == "appid":
            if rest == "builtin":
                cid = cfg.get("discord_client_id")
                if not cid:
                    self.line("Paste your app ID first (Setup step 3).", "err")
                    return
                base = os.path.join(BASE_DIR, "archlib", "base.py")

                def write():
                    try:
                        with open(base, encoding="utf-8") as f:
                            src = f.read()
                        src = re.sub(r'^ARCH_DISCORD_APP_ID = ".*"$', f'ARCH_DISCORD_APP_ID = "{cid}"', src, count=1, flags=re.M)
                        with open(base, "w", encoding="utf-8", newline="") as f:
                            f.write(src)
                        self.line("Built in. Copies of ARCH you share from now on use it with no setup.", "good")
                    except OSError as e:
                        self.line(f"Couldn't write it: {e}", "err")
                self.confirm(f"Build app ID {cid} into ARCH for everyone you share it with?", write)
            elif rest.isdigit():
                cfg["discord_client_id"] = rest
                self.save()
                self.line("App ID saved. discord on to start.", "good")
            else:
                self.line("Usage: discord appid <application id>", "err")
        elif sub == "setup":
            if self._capture is None and not self._remote_ctx:
                self.open_discord_app(section=5)
            else:
                self.line("Open discord on the PC: the Setup section walks through it.", "dim")
        else:
            self.line(COMMANDS["discord"].usage, "err")
