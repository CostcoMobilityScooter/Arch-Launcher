"""ARCH · steam: part of the Arch class (see archlib/main.py)."""


class _SteamMixin:
    # ══════════════════════════════════════════════════════════════════════════
    # Steam
    # ══════════════════════════════════════════════════════════════════════════

    def steam_data(self, cb, force=False):
        """Calls cb(data) on the UI thread, scanning in the background when the cache is stale."""
        cache = self.steam_cache
        if cache and not force and time.time() - cache["at"] < 300:
            cb(cache["data"])
            return

        def work():
            data = scan_steam()
            self.call(lambda: (self.__setattr__("steam_cache", {"at": time.time(), "data": data}), cb(data),
                               self.trim_memory()))
        self.job("steam", work)

    def _steam_names(self):
        data = (self.steam_cache or {}).get("data")
        return [g["name"] for g in data["games"]] if data else []

    # games: the library with cover art lives in games_library.py

    @command("play", "launch any installed game", "play <name|n|last>", group="Games",
             complete=lambda a, h: ["last"] + a._steam_names() + [g["name"] for g in (a.other_games or [])])
    def c_play(self, arg):
        if not arg:
            self.line("Usage: play <game name>  or  play <n> after games", "err")
            return

        def go(games):
            game = None
            if arg.lower() in ("last", "again", "continue"):            # the game you played most recently
                tracked = self._play_minutes()
                ranked = sorted(games, key=lambda g: -max(int(g.get("last") or 0), int(tracked.get(game_id(g), (0, 0))[1])))
                game = ranked[0] if ranked and (ranked[0].get("last") or game_id(ranked[0]) in tracked) else None
                if not game:
                    self.line("Nothing played yet. play <game name>", "dim")
                    return
            elif arg.isdigit():
                i = int(arg) - 1
                if 0 <= i < len(self.last_results) and isinstance(self.last_results[i], dict) \
                        and self.last_results[i].get("kind") == "game":
                    game = self.last_results[i]["game"]
                else:
                    self.line("Run games first, then play <n>.", "err")
                    return
            if game is None:
                names = {g["name"]: g for g in games}
                best = fuzzy_match(arg, names, 1)
                game = names[best[0]] if best else None
            if not game:
                self.line(f"No installed game like {arg}. See: games", "err")
                return
            self.launch_any_game(game)
        self.all_games(go)

    def launch_steam_game(self, game):
        try:
            open_target(f"steam://rungameid/{game['appid']}")
        except Exception as e:
            self.line(f"Couldn't start Steam: {e}", "err")
            return
        self.ui_sound.play("launch")
        self.progress_line("launching", game["name"], dur=0.7)
        log = self.cfg.setdefault("launch_log", [])
        log.append({"app": f"steam:{game['name']}", "t": dt.datetime.now().isoformat(timespec="seconds")})
        del log[:-500]
        self.save()
        self.bump("steam_launches")
        if self.cfg.get("autoclose"):
            self.root.after(700, self.hide_window)

    @command("steam", "Steam overview, store search and friends",
             "steam [store <search> | news <game> | price <game> | watch [game] | unwatch <game> | friends [on|off] | key | open]",
             group="Games", complete=lambda a, h: ["store", "news", "price", "watch", "unwatch", "friends", "key", "open", "refresh"])
    def c_steam(self, arg):
        sub, _, rest = arg.partition(" ")
        rest = rest.strip()
        if sub == "open":
            open_target("steam://open/main")
            return
        if sub == "store":
            url = "https://store.steampowered.com/" + (f"search/?term={urllib.parse.quote_plus(rest)}" if rest else "")
            open_target(f"steam://openurl/{url}")
            self.line(f"Opening the Steam store{' for ' + rest if rest else ''}.", "good")
            return
        if sub == "key":
            def store_key(k):
                k = k.strip()
                if not re.fullmatch(r"[0-9A-Fa-f]{32}", k):
                    self.line("That doesn't look like a Steam Web API key (32 hex characters).", "err")
                    return
                self.cfg["steam_api_key"] = k.upper()
                self.save()
                self._friends_reset()
                self.line("Steam key saved. You'll get a pop-up when a friend starts a game you own.", "good")
                self.steam_data(self._steam_friends)
            if rest:
                store_key(rest)
            else:
                self.line("Get a free key at steamcommunity.com/dev/apikey (any domain name works).", "dim")
                self.ask("steam api key: ", store_key, secret=True)
            return
        if sub == "friends" and rest in ("on", "off"):
            self.cfg["friends_notify"] = rest == "on"
            self.save()
            self.line(f"Pop-ups when a friend starts a game you own: {rest}.", "good")
            if rest == "on" and not self.cfg.get("steam_api_key"):
                self.line("They need a free Steam Web API key: steam key", "dim")
            return
        if sub == "friends":
            self.steam_data(self._steam_friends)
            return
        if sub == "news":
            if not rest:
                self.line("Usage: steam news <game>", "err")
                return
            self.steam_data(lambda d: self._steam_news(rest))
            return
        if sub == "price":
            if not rest:
                self.line("Usage: steam price <game>", "err")
                return
            self.steam_data(lambda d: self._steam_price(rest))
            return
        if sub == "watch":
            watch = self.cfg.setdefault("steam_watch", [])
            if rest:
                def add():
                    appid, title = self._steam_find(rest)
                    if not appid:
                        self.plinel(f"Couldn't find {rest} on Steam.", "err")
                        return
                    if any(w["appid"] == appid for w in watch):
                        self.plinel(f"Already watching {title}.", "dim")
                        return
                    watch.append({"appid": appid, "name": title, "last_discount": 0})
                    self.call(self.save)
                    self.plinel(f"Watching {title}. You'll get an alert when it goes on sale.", "good")
                    self.call(self._steam_watch_check)
                self.steam_data(lambda d: self.job("steam watch", add))
                return
            if not watch:
                self.line("Not watching anything. steam watch <game>", "dim")
            for w in watch:
                self.w(f"  {w['name'][:34]:<36}", "info")
                pct = w.get("last_discount", 0)
                self.w((f"-{pct}%  {w.get('price', '')}" if pct else (w.get("price") or "checking…")) + "\n", "bold" if pct else "dim")
            return
        if sub == "unwatch" and rest:
            self.cfg["steam_watch"] = [w for w in self.cfg.get("steam_watch", []) if rest.lower() not in w["name"].lower()]
            self.save()
            self.line("Removed.", "good")
            return

        def overview(data):
            if not data:
                self.line("Steam isn't installed (or ARCH couldn't find it).", "err")
                return
            games = data["games"]
            total = sum(g["minutes"] for g in games)
            self.kv("account", data.get("persona") or "unknown", width=12)
            self.kv("games", f"{len(games)} installed  ·  {fmt_bytes(sum(g['size'] for g in games))}", width=12)
            self.kv("played", f"{total / 60:,.0f} hours total", width=12)
            top = sorted(games, key=lambda g: -g["minutes"])[:5]
            if top and top[0]["minutes"]:
                peak = top[0]["minutes"]
                self.w("\n  most played\n", "bold")
                for g in top:
                    if not g["minutes"]:
                        break
                    self.w(f"  {g['name'][:30]:<32}", "info")
                    self.w(meter(g["minutes"] / peak, 20), "info")
                    self.w(f"  {g['minutes'] / 60:,.0f}h\n", "dim")
            recent = [g for g in games if g["last"]][:3]
            if recent:
                self.w("\n  recently played\n", "bold")
                for g in recent:
                    self.w(f"  {g['name'][:30]:<32}", "info")
                    self.w(f"{ago(g['last'])}\n", "dim")
            self.line("", None)
            self.line("games · play <name> · steam store <search> · steam friends", "dim")
        self.steam_data(overview, force=sub == "refresh")

    def _steam_friends(self, data):
        key = self.cfg.get("steam_api_key")
        if not key:
            self.line("Friends need a free Steam Web API key: steam key", "err")
            return
        if not data or not data.get("steamid"):
            self.line("Couldn't find your Steam account on this PC. Sign in to Steam once.", "err")
            return
        sid = data["steamid"]

        def work():
            base = "https://api.steampowered.com/ISteamUser"
            try:
                fl = json.loads(self._http_get(f"{base}/GetFriendList/v1/?key={key}&steamid={sid}&relationship=friend"))
            except urllib.error.HTTPError as e:
                msg = ("Your friends list is private, or the key is wrong." if e.code in (401, 403)
                       else f"Steam returned {e.code}.")
                self.plinel(msg, "err")
                return
            ids = [f["steamid"] for f in fl.get("friendslist", {}).get("friends", [])]
            people = []
            for i in range(0, len(ids), 100):
                chunk = ",".join(ids[i:i + 100])
                res = json.loads(self._http_get(f"https://api.steampowered.com/ISteamUser/GetPlayerSummaries/v2/?key={key}&steamids={chunk}"))
                people += res.get("response", {}).get("players", [])
            states = {0: "offline", 1: "online", 2: "busy", 3: "away", 4: "snooze", 5: "trading", 6: "looking to play"}
            playing = sorted([p for p in people if p.get("gameextrainfo")], key=lambda p: p["personaname"].lower())
            online = sorted([p for p in people if not p.get("gameextrainfo") and p.get("personastate", 0) > 0],
                            key=lambda p: p["personaname"].lower())
            offline = len(people) - len(playing) - len(online)
            if playing:
                self.plinel("playing", "bold")
                for p in playing:
                    self.post(f"  ● {p['personaname'][:24]:<26}", "info")
                    self.post(f"{p['gameextrainfo']}\n")
            if online:
                self.plinel("online", "bold")
                for p in online:
                    self.post(f"  ○ {p['personaname'][:24]:<26}", "info")
                    self.post(f"{states.get(p.get('personastate'), 'online')}\n", "dim")
            self.plinel(f"{len(playing)} playing · {len(online)} online · {offline} offline", "dim")
            on = self.cfg.get("friends_notify", True)
            err = self._friends_state()["error"]
            self.plinel(f"pop-ups: {'on' if on else 'off'} · steam friends {'off' if on else 'on'}" + (f" · {err}" if on and err else ""), "dim")
        self.job("friends", work)
