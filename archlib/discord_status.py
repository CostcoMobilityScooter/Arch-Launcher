"""ARCH · discord status: part of the Arch class (see archlib/main.py)."""


DISCORD_SHARE_DEFAULTS = {"videos": True, "music": True, "focus": True, "hack": True, "sites": False, "files": False,
                          "thumbs": True, "watch_button": True, "calendar": True, "calendar_titles": False, "apps": True,
                          "achievements": True, "games": True}

DISCORD_TYPES = {0: "Playing", 2: "Listening to", 3: "Watching", 5: "Competing in"}

# Every message Discord shows comes from a phrase. People can rewrite any of them (Discord app → Phrases).
# {placeholders} are filled in from what you're doing; ones with nothing to show simply disappear.
DISCORD_PHRASES = {
    "video":        {"label": "watching YouTube", "type": 3, "details": "{title}", "state": "by {channel}", "small": "video", "small_text": "watching",
                     "sample": {"title": "lofi hip hop radio", "channel": "Lofi Girl"}},
    "video_paused": {"label": "a paused video", "type": 3, "details": "{title}", "state": "Paused · by {channel}", "small": "video", "small_text": "paused",
                     "sample": {"title": "lofi hip hop radio", "channel": "Lofi Girl"}},
    "video_hidden": {"label": "YouTube (titles not shared)", "type": 3, "details": "Watching YouTube", "state": "in ARCH", "small": "video", "small_text": "watching"},
    "local_video":  {"label": "your own videos", "type": 3, "details": "Watching a video", "state": "{file}", "small": "video", "small_text": "watching",
                     "sample": {"file": ""}},
    "local_audio":  {"label": "your own music files", "type": 2, "details": "Listening to music", "state": "{file}", "small": "music", "small_text": "listening",
                     "sample": {"file": ""}},
    "music":        {"label": "music from any player", "type": 2, "details": "{title}", "state": "by {artist}", "small": "music", "small_text": "listening",
                     "sample": {"title": "Midnight City", "artist": "M83"}},
    "game":         {"label": "a game you started from ARCH", "type": 0, "details": "Playing {game}", "state": "{hours} played",
                     "small": "arch", "small_text": "launched from ARCH", "sample": {"game": "Warframe", "hours": "176 h"}},
    "focus":        {"label": "focus mode", "type": 0, "details": "Focusing", "state": "{label}", "small": "focus", "small_text": "focus mode",
                     "sample": {"label": "history essay"}},
    "pomo":         {"label": "a pomodoro session", "type": 0, "details": "In a focus session", "state": "Pomodoro #{n}", "small": "focus", "small_text": "pomodoro",
                     "sample": {"n": "3"}},
    "break":        {"label": "a pomodoro break", "type": 0, "details": "Taking a break", "state": "Pomodoro #{n}", "small": "focus", "small_text": "break",
                     "sample": {"n": "3"}},
    "meeting":      {"label": "a calendar event", "type": 0, "details": "In a meeting", "state": "{event}", "small": "idle", "small_text": "busy",
                     "sample": {"event": ""}},
    "hack":         {"label": "the hacking game", "type": 5, "details": "Hacking a terminal", "state": "{level} security · {attempts} attempts left",
                     "small": "hack", "small_text": "terminal hacking", "sample": {"level": "Master", "attempts": "2"}},
    "web":          {"label": "browsing", "type": 0, "details": "Browsing the web", "state": "{site}", "small": "web", "small_text": "browsing",
                     "sample": {"site": ""}},
    "notes":        {"label": "the notes window", "type": 0, "details": "Taking notes", "state": "", "small": "", "small_text": ""},
    "paint":        {"label": "the paint window", "type": 0, "details": "Drawing", "state": "", "small": "", "small_text": ""},
    "calc":         {"label": "the calculator", "type": 0, "details": "Doing some math", "state": "", "small": "", "small_text": ""},
    "console":      {"label": "the console window", "type": 0, "details": "Running commands", "state": "", "small": "", "small_text": ""},
    "monitor":      {"label": "the system monitor", "type": 3, "details": "their PC's vitals", "state": "", "small": "", "small_text": ""},
    "clipboard":    {"label": "the clipboard window", "type": 0, "details": "Sorting their clipboard", "state": "", "small": "", "small_text": ""},
    "achievement":  {"label": "a new achievement (1 minute)", "type": 0, "details": "Just unlocked: {achievement}", "state": "{desc}",
                     "small": "hack", "small_text": "achievement", "sample": {"achievement": "Night Owl", "desc": "Use ARCH between 2 and 5 am"}},
    "idle":         {"label": "idle (10 minutes)", "type": 0, "details": "Idle", "state": "", "small": "idle", "small_text": "idle"},
    "away":         {"label": "locked", "type": 0, "details": "Away from keyboard", "state": "", "small": "lock", "small_text": "locked"},
    "home":         {"label": "anything else", "type": 0, "details": "At the command line", "state": "{mood}", "small": "", "small_text": "",
                     "sample": {"mood": "green theme"}},
    "private":      {"label": "private mode", "type": 0, "details": "Using ARCH", "state": "", "small": "", "small_text": ""},
}
DISCORD_APP_WINDOWS = ("notes", "paint", "calc", "console", "monitor", "clipboard")


def fill_phrase(template, values):
    """'{title} by {channel}' with what's known; missing pieces vanish along with their little connecting words."""
    import string
    out = []
    for lit, field, spec, conv in string.Formatter().parse(template or ""):
        out.append(lit)
        if field is not None:
            out.append(str(values.get(field, "") or ""))
    text, prev = "".join(out), None
    while text != prev:                                       # tidy until nothing changes
        prev = text
        text = re.sub(r"(^|\s)(by|on|in|at)\s*(?=·|$)", r"\1", text)   # "by" with no name after it
        text = re.sub(r"\s*·\s*(?=·|$)", "", text)             # a separator with nothing after it
        text = re.sub(r"^\s*·\s*", "", text)
        text = re.sub(r"\s{2,}", " ", text).strip()
    return text


class _DiscordMixin:
    # ══════════════════════════════════════════════════════════════════════════
    # Discord status
    # ══════════════════════════════════════════════════════════════════════════

    def _discord_share(self, key):
        return bool(self.cfg.get("discord_share", {}).get(key, DISCORD_SHARE_DEFAULTS[key]))

    def discord_phrase(self, key):
        p = dict(DISCORD_PHRASES[key])
        if key == "home" and self.cfg.get("discord_text"):      # the old `discord text` setting
            p["details"] = self.cfg["discord_text"]
        p.update(self.cfg.get("discord_phrases", {}).get(key, {}))
        return p

    def _discord_context(self):
        """(phrase key, values, extras) for what you're doing right now."""
        now = time.time()
        p, f, pl, ov = self.pomo, self.focus, self.player, self.overlay or {}
        if self.cfg.get("discord_private"):
            return "private", {}, {}
        if self.locked:
            return "away", {}, {}
        flash = getattr(self, "_discord_flash", None)
        if flash and now < flash["until"] and self._discord_share("achievements"):
            return "achievement", {"achievement": flash["title"], "desc": flash["desc"]}, {}
        if pl and pl.get("state"):
            ps = pl["state"]
            ex = {}
            t, d = float(ps.get("t") or 0), float(ps.get("d") or 0)
            if not ps.get("paused") and d > 0:
                ex["timestamps"] = {"start": int(now - t), "end": int(now - t + d)}
            elif ps.get("paused"):
                ex["timestamps"] = None
            if ps.get("kind") == "local":
                vals = {"file": (ps.get("title") or "") if self._discord_share("files") else ""}
                return ("local_audio" if ps.get("audio") else "local_video"), vals, ex
            if not self._discord_share("videos"):
                return "video_hidden", {}, ex
            if self._discord_share("thumbs") and ps.get("id"):
                ex["large"] = (f"https://i.ytimg.com/vi/{ps['id']}/hqdefault.jpg", (ps.get("title") or "YouTube")[:120])
            if self._discord_share("watch_button") and ps.get("id"):
                ex["button"] = {"label": "Watch on YouTube", "url": f"https://www.youtube.com/watch?v={ps['id']}"}
            return ("video_paused" if ps.get("paused") else "video"), {"title": ps.get("title") or "YouTube", "channel": ps.get("channel") or ""}, ex
        game = self._running_game() if self._discord_share("games") else None
        if game:
            g, ex = game["game"], {"timestamps": {"start": int(game["since"])}}
            if g.get("appid"):
                ex["large"] = (STEAM_CDN.format(appid=g["appid"], name="library_600x900.jpg"), g["name"][:120])
            m = int(g.get("minutes") or 0)
            return "game", {"game": g["name"], "hours": (f"{m / 60:.0f} h" if m >= 600 else f"{m / 60:.1f} h") if m >= 60 else ""}, ex
        if f and self._discord_share("focus"):
            return "focus", {"label": f.get("label") if f.get("label") != "pomodoro" else ""}, {"timestamps": {"end": int(f["end"])}}
        if ov.get("kind") == "hack" and ov.get("hack") and self._discord_share("hack"):
            g = ov["hack"]
            return "hack", {"level": str(g.get("level", "novice")).title(), "attempts": g.get("attempts", 4)}, {}
        if self._discord_share("calendar"):
            tnow = dt.datetime.now()
            ev = next((e for e in getattr(self, "cal_events", []) if not e["allday"] and e["start"] <= tnow < e["end"]), None)
            if ev:
                return "meeting", {"event": ev["title"] if self._discord_share("calendar_titles") else ""}, \
                    {"timestamps": {"end": int(ev["end"].timestamp())}}
        if p:
            return ("pomo" if p["phase"] == "focus" else "break"), {"n": p["count"] + 1}, {"timestamps": {"end": int(p["end"])}}
        if self.np_info and self._discord_share("music"):
            return "music", {"title": self.np_info.get("title", ""), "artist": self.np_info.get("artist", "")}, {}
        if self.browser and ov.get("kind") == "browser":
            url = self.browser.get("url", "")
            site = re.sub(r"^www\.", "", urllib.parse.urlparse(url).netloc) if self._discord_share("sites") else ""
            if url.startswith("http://127.0.0.1"):
                site = {"/yt": "YouTube", "/library": "their library", "/games": "their games", "/home": ""}.get(urllib.parse.urlparse(url).path, "")
            return "web", {"site": site}, {}
        last = getattr(self, "_last_app", None)
        if last and now - last[1] < 90 and last[0] in DISCORD_APP_WINDOWS and self._discord_share("apps") and \
                any(w.alive and not w.spec.get("min") and w.spec["app"] == last[0] for w in self.app_wins.values()):
            return last[0], {}, {}
        if now - self.last_activity > 600:
            return "idle", {}, {}
        mood = self.cfg.get("mood", "")
        ws = self.cfg.get("workspace_current")
        return "home", {"mood": mood if len(mood) >= 2 else (f"in {ws} mode" if ws else f"{self.cfg.get('theme', 'green')} theme"),
                        "workspace": ws or "", "theme": self.cfg.get("theme", "green")}, {}

    def _discord_build(self, key, vals, ex):
        ph = self.discord_phrase(key)
        act = {"type": int(ph.get("type", 0)), "_kind": key,
               "assets": {"large_image": ph.get("large") or "arch", "large_text": ph.get("large_text") or f"ARCH {VERSION}"},
               "timestamps": {"start": int(self.launch_time)}}
        if ex.get("large") and not ph.get("large"):
            act["assets"].update(large_image=ex["large"][0], large_text=ex["large"][1])
        if ph.get("small"):
            act["assets"].update(small_image=ph["small"], small_text=ph.get("small_text") or ph["small"])
        if "timestamps" in ex:
            if ex["timestamps"] is None:
                act.pop("timestamps")
            else:
                act["timestamps"] = ex["timestamps"]
        details, state = fill_phrase(ph.get("details", ""), vals), fill_phrase(ph.get("state", ""), vals)
        if details:
            act["details"] = details[:128].ljust(2)
        if state:
            act["state"] = state[:128].ljust(2)
        buttons = [ex["button"]] if ex.get("button") else []
        for b in self.cfg.get("discord_buttons", []):
            if len(buttons) < 2:
                buttons.append(b)
        if buttons:
            act["buttons"] = [{"label": b["label"][:32], "url": b["url"]} for b in buttons[:2]]
        return act

    def _discord_custom(self, c):
        """A presence you wrote yourself (Discord app → Custom)."""
        act = {"type": int(c.get("type", 0)), "_kind": "custom",
               "assets": {"large_image": c.get("large") or "arch", "large_text": c.get("large_text") or f"ARCH {VERSION}"}}
        if c.get("small"):
            act["assets"].update(small_image=c["small"], small_text=c.get("small_text") or c["small"])
        for k in ("details", "state"):
            if c.get(k):
                act[k] = c[k][:128].ljust(2)
        timer = c.get("timer", "elapsed")
        if timer == "elapsed":
            act["timestamps"] = {"start": int(self.cfg.get("discord_custom_since") or self.launch_time)}
        elif timer == "until" and re.fullmatch(r"\d{1,2}:\d{2}", c.get("until", "")):
            h, m = map(int, c["until"].split(":"))
            end = dt.datetime.now().replace(hour=h % 24, minute=m % 60, second=0, microsecond=0)
            if end < dt.datetime.now():
                end += dt.timedelta(days=1)
            act["timestamps"] = {"end": int(end.timestamp())}
        m = re.fullmatch(r"\s*(\d+)\s*(?:/|of)\s*(\d+)\s*", c.get("party", "") or "")
        if m and 0 < int(m.group(1)) <= int(m.group(2)):
            act["party"] = {"id": "arch-party", "size": [int(m.group(1)), int(m.group(2))]}
        buttons = [b for b in c.get("buttons", []) if b.get("label") and re.match(r"https?://", b.get("url", ""))]
        if buttons:
            act["buttons"] = [{"label": b["label"][:32], "url": b["url"]} for b in buttons[:2]]
        return act

    def _discord_activity(self, sample=None):
        """What your friends see, as a Discord activity. sample= previews one kind of activity with example values."""
        if sample == "custom" or (sample is None and self.cfg.get("discord_mode") == "custom" and not self.locked):
            return self._discord_custom(self.cfg.get("discord_custom", {}))
        if sample:
            ex = {"timestamps": {"start": int(time.time() - 754)}}
            if sample == "game":
                ex["large"] = (STEAM_CDN.format(appid="230410", name="library_600x900.jpg"), "Warframe")
            if sample in ("video", "video_paused") and self._discord_share("thumbs"):
                ex["large"] = ("https://i.ytimg.com/vi/jfKfPfyJRdk/hqdefault.jpg", "lofi hip hop radio")
            if sample == "video" and self._discord_share("watch_button"):
                ex["button"] = {"label": "Watch on YouTube", "url": "https://www.youtube.com/watch?v=jfKfPfyJRdk"}
            return self._discord_build(sample, dict(DISCORD_PHRASES[sample].get("sample", {})), ex)
        key, vals, ex = self._discord_context()
        return self._discord_build(key, vals, ex)

    def _discord_payload(self, act, level):
        """Discord keeps changing what apps may send, so ARCH gives things up one at a time if something's rejected:
        1 picture links · 2 the party count · 3 Watching/Listening/Competing · 4 buttons."""
        a = json.loads(json.dumps(act))
        a.pop("_kind", None)
        if level >= 1 and str(a["assets"].get("large_image", "")).startswith("http"):
            a["assets"].update(large_image="arch", large_text=f"ARCH {VERSION}")
        if level >= 2:
            a.pop("party", None)
        if level >= 3:
            a.pop("type", None)
        if level >= 4:
            a.pop("buttons", None)
        return a

    def start_discord(self):
        if self.discord:
            return
        st = {"stop": threading.Event(), "status": "connecting…", "rpc": None, "level": int(self.cfg.get("discord_level", 0)),
              "sent": None}
        self.discord = st
        cid = self.cfg.get("discord_client_id") or ARCH_DISCORD_APP_ID

        def sig_of(a):
            b = json.loads(json.dumps(a))
            ts = b.get("timestamps", {})
            for k in ts:
                ts[k] = ts[k] // 10                      # small timing drift isn't worth an update
            return json.dumps(b, sort_keys=True)

        def loop():
            last_sig, last_send, last_kind = None, 0.0, None
            while not st["stop"].is_set():
                if st["rpc"] is None:
                    try:
                        rpc = DiscordRPC(cid)
                        rpc.connect()
                        st["rpc"], st["status"], last_sig = rpc, "connected", None
                    except Exception as e:
                        st["status"] = f"waiting for Discord ({e})"
                        st["stop"].wait(20)
                        continue
                try:
                    act = self._discord_activity()
                except Exception:
                    self._log_error()
                    st["stop"].wait(3)
                    continue
                sig = sig_of(act)
                gap = 4 if act.get("_kind") != last_kind else 15     # quick for big changes, gentle otherwise
                if sig != last_sig and time.time() - last_send >= gap:
                    payload = self._discord_payload(act, st["level"])
                    try:
                        st["rpc"].set_activity(payload)
                        last_sig, last_send, last_kind = sig, time.time(), act.get("_kind")
                        st["status"], st["sent"] = "connected", payload
                    except RuntimeError as e:                         # Discord said no: step down a level
                        if st["level"] < 4:
                            st["level"] += 1
                            self.cfg["discord_level"] = st["level"]
                            st["status"] = f"connected (simplified: {e})"
                            continue
                        st["status"] = f"Discord rejected the status: {e}"
                        last_sig = sig
                    except Exception as e:
                        st["rpc"].close()
                        st["rpc"], st["status"] = None, f"reconnecting ({e})"
                        continue
                st["stop"].wait(3)
            if st["rpc"]:
                try:
                    st["rpc"].clear() if hasattr(st["rpc"], "clear") else None
                except Exception:
                    pass
                st["rpc"].close()
        threading.Thread(target=loop, daemon=True).start()

    def stop_discord(self):
        if self.discord:
            self.discord["stop"].set()
            self.discord = None

    def _discord_preview(self):
        """A little card of what your friends see."""
        act = self._discord_activity()
        a = self.discord["sent"] if self.discord and self.discord.get("sent") else self._discord_payload(act, int(self.cfg.get("discord_level", 0)))
        verb = {2: "Listening to ARCH", 3: "Watching ARCH"}.get(a.get("type"), "Playing ARCH")
        lines = [verb, a.get("details", "").strip(), a.get("state", "").strip()]
        ts = a.get("timestamps", {})
        if "end" in ts:
            lines.append(f"{fmt_secs(max(0, ts['end'] - time.time()))} left")
        elif "start" in ts:
            lines.append(f"{fmt_secs(max(0, time.time() - ts['start']))} elapsed")
        lines += [f"[ {b['label']} ]" for b in a.get("buttons", [])]
        lines = [ln for ln in lines if ln]
        w = max(30, max(len(ln) for ln in lines) + 2)
        img = a["assets"].get("large_image", "arch")
        self.w("  ┌" + "─" * w + "┐\n", "dim")
        for k, ln in enumerate(lines):
            self.w("  │ ", "dim")
            self.w(f"{ln:<{w - 1}}", "bold" if k == 1 else ("info" if ln.startswith("[") else ("dim" if k == 0 else None)))
            self.w("│\n", "dim")
        self.w("  └" + "─" * w + "┘\n", "dim")
        self.w(f"  picture: {'video thumbnail' if str(img).startswith('http') else img}"
               + (f" · icon: {a['assets']['small_image']}" if a["assets"].get("small_image") else "") + "\n", "dim")

    # ── Boot screen settings ──────────────────────────────────────────────────

    @command("sound", "a click when you type, an old computer chime at startup, a low error sound", "sound [on|off] | sound keys on|off | sound volume <0-100> | sound test",
             group="Look & feel", complete=lambda a, h: ["on", "off", "keys", "volume", "test"])
    def c_sound(self, arg):
        parts = arg.lower().split()
        if parts and parts[0] in ("on", "off"):
            self.cfg["ui_sounds"] = parts[0] == "on"
            self.save()
            self.line(f"Sounds {parts[0]}.", "good")
            if parts[0] == "on":
                self.ui_sound.play("enter")
        elif len(parts) == 2 and parts[0] == "keys" and parts[1] in ("on", "off"):
            self.cfg["key_sounds"] = parts[1] == "on"
            self.save()
            self.line(f"Typing sounds {parts[1]}.", "good")
        elif len(parts) == 2 and parts[0] == "volume" and parts[1].isdigit():
            self.cfg["sound_volume"] = max(0, min(100, int(parts[1])))
            self.save()
            self.ui_sound.prepare()
            self.line(f"Volume {self.cfg['sound_volume']}.", "good")
            self.root.after(400, lambda: self.ui_sound.play("enter"))
        elif parts == ["test"]:
            demo = [(i * 130, "key1") for i in range(7)] + [(950, "space"), (1120, "key1"), (1260, "key1"), (1500, "enter"),
                                                            (2600, "error"), (4300, "start"), (7000, "ready")]
            for ms, name in demo:
                self.root.after(ms, lambda n=name: self.ui_sound.play(n))
            self.line("♪ typing · an error · startup", "dim")
        else:
            self.kv("sounds", "on" if self.cfg.get("ui_sounds", True) else "off")
            self.kv("typing", "on" if self.cfg.get("key_sounds", True) else "off")
            self.kv("volume", self.cfg.get("sound_volume", 70))
            self.kv("intro", "on" if self.cfg.get("boot_sound", True) else "off")

    @command("boot", "replay the intro, or change it", "boot [long|short|on|off] | boot sound on|off | boot home|console",
             group="Look & feel", complete=lambda a, h: ["long", "short", "on", "off", "sound", "home", "console"])
    def c_boot(self, arg):
        parts = arg.lower().split()
        if not parts:
            self.boot_screen()
        elif parts[0] in ("long", "short"):
            self.cfg["boot_style"] = parts[0]
            self.cfg["boot_screen"] = True
            self.save()
            self.line(f"Intro set to {parts[0]} ({'about 18' if parts[0] == 'long' else 'about 6'} seconds). Watch it: boot", "good")
        elif parts[0] in ("home", "console"):
            self.cfg["start_screen"] = parts[0]
            self.save()
            self.line("ARCH opens on the home screen." if parts[0] == "home" else "ARCH opens on the console.", "good")
        elif parts[0] in ("on", "off"):
            self.cfg["boot_screen"] = parts[0] == "on"
            self.save()
            self.line(f"Intro {parts[0]}.", "good")
        elif parts[0] == "sound" and len(parts) > 1 and parts[1] in ("on", "off"):
            self.cfg["boot_sound"] = parts[1] == "on"
            self.save()
            self.line(f"Intro sound {parts[1]}.", "good")
        else:
            self.line(COMMANDS["boot"].usage, "err")
