"""ARCH · tray icon, steam news & sale alerts, achievements: part of the Arch class (see archlib/main.py)."""


class _TrayExtrasMixin:
    # ══════════════════════════════════════════════════════════════════════════
    # Tray icon, Steam news & sale alerts, achievements
    # ══════════════════════════════════════════════════════════════════════════

    def start_tray(self):
        if not IS_WIN or not self.cfg.get("tray", True) or self.tray or SHELL_MODE:      # as the desktop, there's no tray
            return
        try:
            import pystray
            from PIL import Image
        except Exception:
            return
        try:
            try:
                img = Image.open(resource("arch.ico"))
            except Exception:
                img = Image.new("RGB", (64, 64), self.P["fg"])
            item = pystray.MenuItem
            menu = pystray.Menu(
                item("Show / hide ARCH", lambda *a: self.call(self.toggle_window), default=True),
                item("Start menu", lambda *a: self.call(lambda: (self.show_window(), self.open_start()))),
                item("Settings", lambda *a: self.call(lambda: (self.show_window(), self.open_settings()))),
                item("Lock", lambda *a: self.call(self.c_lock, "now")),
                pystray.Menu.SEPARATOR,
                item("Quit ARCH", lambda *a: self.call(self.quit)))
            self.tray = pystray.Icon("ARCH", img, f"ARCH {VERSION}", menu)
            threading.Thread(target=self.tray.run, daemon=True).start()
        except Exception:
            self.tray = None
            self._log_error()

    def stop_tray(self):
        t, self.tray = self.tray, None
        if t:
            try:
                t.stop()
            except Exception:
                pass

    @command("tray", "ARCH icon in the Windows system tray", "tray on|off", group="Look & feel")
    def c_tray(self, arg):
        if arg in ("on", "off"):
            self.cfg["tray"] = arg == "on"
            self.save()
            self.start_tray() if arg == "on" else self.stop_tray()
            if arg == "on" and not self.tray and IS_WIN:
                self.line("The tray icon needs two small add-ons: pip install pystray pillow", "dim")
        self.kv("tray", "on" if self.tray else ("off" if not self.cfg.get("tray", True) else "unavailable"))

    # ── Steam news, prices and sale alerts ──

    def _steam_find(self, name):
        """(appid, name) from your library first, then the Steam store."""
        data = (self.steam_cache or {}).get("data")
        if data:
            names = {g["name"]: g for g in data["games"]}
            best = fuzzy_match(name, names, 1)
            if best and fuzzy_score(name, best[0]) >= 400:
                return names[best[0]]["appid"], best[0]
        cc = self.cfg.get("steam_cc", self.cfg.get("yt_region", "US"))
        res = json.loads(self._http_get("https://store.steampowered.com/api/storesearch/?" +
                                        urllib.parse.urlencode({"term": name, "cc": cc, "l": "english"}), timeout=10))
        items = res.get("items") or []
        return (str(items[0]["id"]), items[0]["name"]) if items else (None, None)

    def _steam_news(self, name):
        def work():
            appid, title = self._steam_find(name)
            if not appid:
                self.plinel(f"Couldn't find {name} on Steam.", "err")
                return
            res = json.loads(self._http_get(f"https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/?appid={appid}"
                                            "&count=6&maxlength=320&format=json", timeout=10))
            items = res.get("appnews", {}).get("newsitems", [])
            self.call(self._steam_news_show, title, items)
        self.job("steam news", work)

    def _steam_news_show(self, title, items):
        if not items:
            self.line(f"No news for {title}.", "dim")
            return
        self.w(f"  {title}\n", "bold")
        self.last_results = []
        for k, it in enumerate(items, 1):
            when = dt.datetime.fromtimestamp(it.get("date", 0)).strftime("%d %b %Y")
            body = re.sub(r"\s+", " ", re.sub(r"\[/?[^\]]*\]|<[^>]+>|\{STEAM_CLAN_IMAGE\}\S*", " ", it.get("contents", ""))).strip()
            self.w(f"  {k:>2}  ", "dim")
            self.w(f"{html.unescape(it.get('title', ''))}\n", "info")
            self.w(f"      {when} · {it.get('feedlabel', '')}\n", "dim")
            if body:
                self.w(f"      {html.unescape(body)[:150]}{'…' if len(body) > 150 else ''}\n", None)
            self.last_results.append({"kind": "url", "url": it.get("url", "")})
        self.line("go <n> opens the full post", "dim")

    def _steam_prices(self, appids):
        cc = self.cfg.get("steam_cc", self.cfg.get("yt_region", "US"))
        res = json.loads(self._http_get("https://store.steampowered.com/api/appdetails?" + urllib.parse.urlencode(
            {"appids": ",".join(appids), "cc": cc, "filters": "price_overview"}), timeout=12))
        out = {}
        for a in appids:
            d = (res.get(a) or {}).get("data") or {}
            po = d.get("price_overview") if isinstance(d, dict) else None
            out[a] = po
        return out

    def _steam_price(self, name):
        def work():
            appid, title = self._steam_find(name)
            if not appid:
                self.plinel(f"Couldn't find {name} on Steam.", "err")
                return
            po = self._steam_prices([appid]).get(appid)
            if not po:
                self.plinel(f"{title}: free, or not sold in your region.", "info")
                return
            self.post(f"  {title}  ", "bold")
            if po.get("discount_percent"):
                self.post(f"{po['final_formatted']}", "info")
                self.post(f"  (-{po['discount_percent']}%, was {po['initial_formatted']})\n", "dim")
            else:
                self.post(f"{po.get('final_formatted', '?')}\n", "info")
        self.job("steam price", work)

    def _steam_watch_check(self, announce=False):
        watch = self.cfg.get("steam_watch", [])
        if not watch:
            return
        self.cfg["steam_watch_at"] = time.time()

        def work():
            try:
                prices = self._steam_prices([w["appid"] for w in watch])
            except Exception:
                return
            self.call(self._steam_watch_done, prices, announce)
        threading.Thread(target=work, daemon=True).start()

    def _steam_watch_done(self, prices, announce):
        for w in self.cfg.get("steam_watch", []):
            po = prices.get(w["appid"]) or {}
            pct = po.get("discount_percent", 0) or 0
            if pct and pct != w.get("last_discount"):
                msg = f"{w['name']} is {pct}% off: {po.get('final_formatted', '')}"
                self.event(msg, "sale")
                self.toast("Steam sale", msg, "$")
            w["last_discount"], w["price"] = pct, po.get("final_formatted", "")
        self.save()
        if announce:
            self.c_steam("watch")

    # ── achievements ──

    ACHIEVEMENTS = [
        ("first_boot", "Hello, World", "Start ARCH for the first time", "boots", 1),
        ("boots_50", "Regular", "Start ARCH 50 times", "boots", 50),
        ("commands_100", "Power User", "Run 100 commands", "commands", 100),
        ("commands_1000", "Terminal Native", "Run 1,000 commands", "commands", 1000),
        ("launch_50", "Launcher", "Launch 50 apps", "launches", 50),
        ("hack_1", "Script Kiddie", "Hack your first terminal", "hacks", 1),
        ("hack_10", "Netrunner", "Hack 10 terminals", "hacks", 10),
        ("hack_master", "Ghost", "Hack a master-level terminal", "hack_master", 1),
        ("pomo_1", "Focused", "Finish a focus session", "pomodoros", 1),
        ("pomo_25", "Deep Work", "Finish 25 focus sessions", "pomodoros", 25),
        ("todos_10", "Getting Things Done", "Finish 10 todos", "todos_done", 10),
        ("notes_5", "Note Taker", "Write 5 desktop notes", "notes", 5),
        ("paint_1", "Artist", "Save a painting", "paintings", 1),
        ("videos_10", "Couch Potato", "Play 10 videos in ARCH", "videos", 10),
        ("apps_10", "Multitasker", "Open 10 ARCH app windows", "apps_opened", 10),
        ("games_10", "Gamer", "Launch 10 Steam games", "steam_launches", 10),
        ("night_owl", "Night Owl", "Use ARCH between 2 and 5 am", "night", 1),
    ]

    def check_achievements(self):
        stats, got = self.cfg.get("stats", {}), self.cfg.setdefault("achievements", {})
        for aid, title, desc, stat, need in self.ACHIEVEMENTS:
            if aid not in got and stats.get(stat, 0) >= need:
                got[aid] = dt.date.today().isoformat()
                self.save()
                self.event(f"achievement unlocked: {title}", "achievement")
                self._discord_flash = {"title": title, "desc": desc, "until": time.time() + 60}
                self.toast("Achievement unlocked", f"★ {title} — {desc}", "★")
                self.ui_sound.play("granted")

    @command("achievements", "badges for things you do in ARCH", group="Games", aliases=("ach",))
    def c_achievements(self, arg):
        stats, got = self.cfg.get("stats", {}), self.cfg.get("achievements", {})
        self.line(f"{len(got)} of {len(self.ACHIEVEMENTS)} unlocked", "bold")
        for aid, title, desc, stat, need in self.ACHIEVEMENTS:
            have = min(need, stats.get(stat, 0))
            done = aid in got
            self.w(f"  {'★' if done else '☆'} ", "info" if done else "dim")
            self.w(f"{title:<20}", "bold" if done else None)
            self.w(f"{desc:<34}", "dim")
            self.w(f"unlocked {got[aid]}\n" if done else (meter(have / need, 10) + f" {have}/{need}\n"),
                   "dim" if done else "info")
