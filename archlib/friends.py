"""ARCH · Steam friends: a pop-up when a friend starts a game you own too."""

FRIENDS_EVERY = 90              # seconds between checks
FRIENDS_REPEAT = 1800           # the same friend restarting the same game isn't news for half an hour


def friend_news(prev, people, owned, told, now):
    """What changed since the last check. prev is {steamid: appid} (None on the first check, which only takes note).
    Returns (news, current); news is [(friend, game name, appid)], and told remembers who was already announced."""
    news, cur = [], {}
    for p in people:
        sid, appid = str(p.get("steamid", "")), str(p.get("gameid") or "")
        if not sid or not appid:
            continue
        cur[sid] = appid
        if prev is None:
            told[(sid, appid)] = now
        elif prev.get(sid) != appid and appid in owned and now - told.get((sid, appid), -FRIENDS_REPEAT) >= FRIENDS_REPEAT:
            news.append((p.get("personaname") or "A friend", p.get("gameextrainfo") or owned[appid] or "a game", appid))
            told[(sid, appid)] = now
    return news, cur


def screen_busy():
    """True while a true-fullscreen game or a presentation has the screen."""
    if not IS_WIN:
        return False
    try:
        import ctypes
        state = ctypes.c_int(0)
        ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state))
        return state.value in (3, 4)
    except Exception:
        return False


class _FriendsMixin:
    def _friends_reset(self):
        self._fr = {"prev": None, "told": {}, "owned": {}, "owned_at": 0, "ids": [], "ids_at": 0, "next": 0, "fails": 0,
                    "error": "", "ok_at": 0}

    def _friends_state(self):
        if not hasattr(self, "_fr"):
            self._friends_reset()
        return self._fr

    def _friends_tick(self, now):
        """Checks every 90 s. It waits while you're in a game, focusing or locked, then tells you what's still going on."""
        st = self._friends_state()
        key = self.cfg.get("steam_api_key")
        if (not key or not self.cfg.get("friends_notify", True) or now < st["next"] or getattr(self, "_friends_busy", False)
                or now - self.launch_time < 20 or self.locked or self.focus or self.cfg.get("play_active")):
            return
        st["next"] = now + FRIENDS_EVERY
        if self.steam_cache is None:                            # needs your account and installed games first
            self.steam_data(lambda d: None)
            st["next"] = now + 15
            return
        data = self.steam_cache.get("data") or {}
        sid = str(data.get("steamid") or "")
        if not sid.isdigit():
            st["error"] = "Couldn't find your Steam account on this PC. Sign in to Steam once."
            return
        self._friends_busy = True

        def work():
            try:
                people = self._friends_fetch(st, key, sid, data.get("games", []), now)
                self.call(self._friends_update, st, people)
            except urllib.error.HTTPError as e:
                st["fails"] += 1
                st["error"] = ("Steam said no: your friends list is private, or the key is wrong." if e.code in (401, 403)
                               else f"Steam returned {e.code}.")
                st["next"] = time.time() + (3600 if e.code in (401, 403) else 600)
            except Exception:                                   # offline, or Steam is down: try again later
                st["fails"] += 1
                st["error"] = "Couldn't reach Steam."
                st["next"] = time.time() + min(1800, FRIENDS_EVERY * 2 ** min(st["fails"], 5))
            finally:
                self._friends_busy = False
        threading.Thread(target=work, daemon=True).start()

    def _friends_fetch(self, st, key, sid, installed, now):
        api = "https://api.steampowered.com"
        if not st["owned_at"] or now - st["owned_at"] > 6 * 3600:
            owned = {}
            try:
                r = self._get_json(f"{api}/IPlayerService/GetOwnedGames/v1/?key={key}&steamid={sid}"
                                   "&include_appinfo=1&include_played_free_games=1")
                owned = {str(g["appid"]): g.get("name", "") for g in (r.get("response") or {}).get("games", [])}
            except urllib.error.HTTPError as e:
                if e.code in (401, 403):
                    raise
            st["owned"], st["owned_at"] = owned, now
        owned = {**st["owned"], **{str(g["appid"]): g["name"] for g in installed}}
        st["all_owned"] = owned
        if not st["ids_at"] or now - st["ids_at"] > 3600:
            r = self._get_json(f"{api}/ISteamUser/GetFriendList/v1/?key={key}&steamid={sid}&relationship=friend")
            st["ids"] = [f["steamid"] for f in (r.get("friendslist") or {}).get("friends", [])]
            st["ids_at"] = now
        people = []
        for i in range(0, len(st["ids"]), 100):
            r = self._get_json(f"{api}/ISteamUser/GetPlayerSummaries/v2/?key={key}&steamids={','.join(st['ids'][i:i + 100])}")
            people += (r.get("response") or {}).get("players", [])
        return people

    def _friends_update(self, st, people):
        if st is not self._friends_state():
            return                                              # the key changed while this was on its way
        st["fails"], st["error"], st["ok_at"] = 0, "", time.time()
        if self.cfg.get("play_active") or self.locked or self.focus:
            return                                              # got busy meanwhile: look again afterwards
        news, st["prev"] = friend_news(st["prev"], people, st.get("all_owned", {}), st["told"], time.time())
        if not news:
            return
        for who, game, _ in news:
            self.event(f"{who} started {game}", "friend")
        who, game, appid = news[0]
        if len(news) == 1:
            self.notice(f"{who} is playing", f"{game} · click to play", "☻", lambda: self._friend_join(appid, game))
        else:
            self.notice(f"{len(news)} friends are playing your games", " · ".join(f"{w}: {g}" for w, g, _ in news[:3]), "☻",
                        lambda: (self.show_window(), self.execute("steam friends")))

    def _friend_join(self, appid, name):
        games = ((self.steam_cache or {}).get("data") or {}).get("games", [])
        game = next((g for g in games if str(g["appid"]) == appid), None)
        self.launch_any_game(game or {"appid": appid, "name": name, "source": "steam"})   # not installed: Steam offers to install it

    # ── pop-ups that also show when ARCH is hidden ──

    def notice(self, title, body="", icon="◈", click=None):
        """A toast in ARCH when you're using it, otherwise the same card in the corner of the screen."""
        if not self.cfg.get("toasts", True) or self.locked:
            return
        if self.root.state() != "withdrawn" and self.root.focus_displayof() is not None:
            self.toast(title, body, icon, click)
        elif not screen_busy():
            self._desk_card(title, body, icon, click)

    def _desk_card(self, title, body, icon, click=None, life=8.0):
        P = self.P
        cards = self.__dict__.setdefault("_desk_cards", [])
        w, h = 360, 76
        top = tk.Toplevel(self.root)
        top.withdraw()
        top.overrideredirect(True)
        top.attributes("-topmost", True)
        c = tk.Canvas(top, width=w, height=h, bg=P["bar"], highlightthickness=1, highlightbackground=P["fg"], cursor="hand2")
        c.pack()
        c.create_text(24, h / 2, text=icon, font=self.f_big, fill=P["fg"])
        c.create_text(52, 25, text=title[:36], anchor="w", font=self.f_bold, fill=P["fg"])
        c.create_text(52, 50, text=body[:46], anchor="w", font=self.f_small, fill=P["dim"])
        c.create_text(w - 14, 14, text="×", font=self.f_main, fill=P["dim"], tags="x")
        bar = c.create_rectangle(0, h - 3, w, h, fill=P["dim"], outline="")
        right, bottom = self.root.winfo_screenwidth(), self.root.winfo_screenheight() - 48
        if IS_WIN:
            try:                                                # the part of the screen the taskbar leaves free
                import ctypes
                from ctypes import wintypes
                r = wintypes.RECT()
                if ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0):
                    right, bottom = r.right, r.bottom
            except Exception:
                pass
        slot = next(i for i in range(len(cards) + 1) if i not in [k["slot"] for k in cards])
        card = {"w": top, "slot": slot}
        cards.append(card)
        top.geometry(f"+{right - w - 18}+{bottom - (slot + 1) * (h + 10) - 8}")

        def close():
            if card in cards:
                cards.remove(card)
                try:
                    top.destroy()
                except tk.TclError:
                    pass

        def clicked(ev):
            close()
            if click and not (ev.x > w - 28 and ev.y < 28):
                click()
        c.bind("<Button-1>", clicked)
        if IS_WIN:
            try:                                                # show it without taking the keyboard from what you're doing
                import ctypes
                top.update_idletasks()
                u = ctypes.windll.user32
                hwnd = u.GetParent(top.winfo_id()) or top.winfo_id()
                u.SetWindowLongW(hwnd, -20, u.GetWindowLongW(hwnd, -20) | 0x08000000 | 0x80)   # NOACTIVATE | TOOLWINDOW
            except Exception:
                pass
        top.deiconify()
        self.ui_sound.play("done")
        start = time.time()

        def frame():
            if card not in cards:
                return
            age = time.time() - start
            if age > life:
                close()
                return
            try:
                c.coords(bar, 0, h - 3, w * (1 - age / life), h)
            except tk.TclError:
                return
            self.root.after(50, frame)
        frame()
