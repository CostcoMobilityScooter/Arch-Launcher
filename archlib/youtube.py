"""ARCH · youtube: part of the Arch class (see archlib/main.py)."""


class _YouTubeMixin:
    # ══════════════════════════════════════════════════════════════════════════
    # YouTube
    # ══════════════════════════════════════════════════════════════════════════

    def _yt_api(self, endpoint, **params):
        params["key"] = self.cfg.get("youtube_api_key", "")
        url = f"https://www.googleapis.com/youtube/v3/{endpoint}?" + urllib.parse.urlencode(params)
        try:
            return json.loads(self._http_get(url, timeout=12))
        except urllib.error.HTTPError as e:
            try:
                err = json.load(e).get("error", {})
                reason = (err.get("errors") or [{}])[0].get("reason", "")
            except Exception:
                reason = ""
            if reason == "quotaExceeded":
                raise RuntimeError("today's YouTube API quota is used up (resets at midnight Pacific).") from None
            if reason in ("keyInvalid", "badRequest") or e.code == 400:
                raise RuntimeError("YouTube rejected the API key. Set it again: yt key") from None
            raise RuntimeError(f"YouTube returned {e.code} {reason}".strip()) from None

    def _yt_show(self, query, music=False, trending=False):
        def work():
            if trending:
                res = self._yt_api("videos", part="snippet,contentDetails,statistics,status", chart="mostPopular",
                                   regionCode=self.cfg.get("yt_region", "US"), maxResults=12,
                                   **({"videoCategoryId": "10"} if music else {}))
                items = res.get("items", [])
            else:
                extra = {"videoCategoryId": "10"} if music else {}
                found = self._yt_api("search", part="snippet", type="video", q=query, maxResults=12,
                                     safeSearch="moderate", **extra)
                ids = [it["id"]["videoId"] for it in found.get("items", []) if it.get("id", {}).get("videoId")]
                if not ids:
                    self.plinel("No results.", "dim")
                    return
                det = self._yt_api("videos", part="snippet,contentDetails,statistics,status", id=",".join(ids))
                by_id = {it["id"]: it for it in det.get("items", [])}
                items = [by_id[i] for i in ids if i in by_id]
            self.call(self._yt_render, items, music)
        self.job("youtube", work)

    def _yt_render(self, items, music):
        results = []
        for i, it in enumerate(items, 1):
            sn, cd, stt = it.get("snippet", {}), it.get("contentDetails", {}), it.get("statistics", {})
            title = html.unescape(sn.get("title", ""))
            channel = html.unescape(sn.get("channelTitle", ""))
            live = sn.get("liveBroadcastContent") == "live"
            dur = "LIVE" if live else iso_duration(cd.get("duration", ""))
            embeddable = it.get("status", {}).get("embeddable", True)
            age = ""
            try:
                age = ago(dt.datetime.fromisoformat(sn.get("publishedAt", "").replace("Z", "+00:00")).timestamp())
            except ValueError:
                pass
            results.append({"kind": "yt", "id": it["id"], "title": title, "channel": channel, "music": music,
                            "embed": embeddable})
            self.w(f"  {i:>2}  ", "dim")
            self.w(title[:78] + ("…" if len(title) > 78 else ""), "info")
            self.w("" if embeddable else "  ↗", "dim")
            self.w("\n")
            meta = " · ".join(x for x in (channel, dur, f"{short_count(stt.get('viewCount'))} views" if stt.get("viewCount") else "", age) if x)
            self.w(f"      {meta}\n", "dim")
        self.last_results = results
        self.yt_results = results
        where = "the player" if self.player_backend() else "your browser"
        self.line(f"go <n> plays it in {where}" + ("  ·  ↗ = embedding off, opens in the browser" if any(not r["embed"] for r in results) else ""), "dim")

    @command("yt", "YouTube: search and watch inside ARCH",
             "yt <search> | trending | queue <n> | pause | play | seek <t> | vol <n> | next | prev | autoplay on|off | close | key",
             group="Web", complete=lambda a, h: ["trending", "queue", "pause", "play", "seek", "vol", "next", "prev", "autoplay", "close", "key", "region"])
    def c_yt(self, arg):
        self._yt_command(arg, music=False)

    @command("video", "play your own video or music files inside ARCH", "video <file|folder> | pause | play | seek <t> | vol <n> | close",
             group="Web", aliases=("media",), complete=lambda a, h: ["pause", "play", "seek", "vol", "close"])
    def c_video(self, arg):
        sub, _, rest = arg.partition(" ")
        if sub == "close":
            self.close_player()
            return
        if sub in ("full", "fullscreen"):
            self.player_fullscreen()
            return
        if sub in ("size", "layout"):
            self._size_cmd("player", rest)
            return
        if sub in ("pause", "play", "toggle", "seek", "vol", "volume") and self._player_control(sub, rest):
            return
        if not arg:
            self.line("video D:\\Movies\\film.mp4 · video ~/Music (plays the whole folder) · pause · seek 1:30", "dim")
            if not self.player_backend():
                self.line("ARCH's player needs Windows (with Edge or pywebview); files will open in your usual player.", "dim")
            return
        self.play_media(arg)

    @command("ytm", "YouTube Music: search and play inside ARCH", "ytm <search> | trending | close",
             group="Web", complete=lambda a, h: ["trending", "close"])
    def c_ytm(self, arg):
        self._yt_command(arg, music=True)

    def _yt_command(self, arg, music):
        sub, _, rest = arg.partition(" ")
        site = "https://music.youtube.com" if music else "https://www.youtube.com"
        if not arg and not music and self.player_backend():
            self.open_youtube_grid()
            return
        if not arg or arg == "status":
            self.kv("api key", "set" if self.cfg.get("youtube_api_key") else "not set (yt key)", width=12)
            self.kv("player", {"webview": "built-in (pywebview)", "edge": "Edge app window",
                               None: "browser (pip install pywebview for the built-in player)"}[self.player_backend()], width=12)
            self.line(f"examples: {'ytm daft punk' if music else 'yt lofi beats'}  ·  {'ytm' if music else 'yt'} trending", "dim")
            return
        if sub == "key":
            def store_key(k):
                k = k.strip()
                if len(k) < 30:
                    self.line("That doesn't look like a YouTube Data API key.", "err")
                    return
                self.cfg["youtube_api_key"] = k
                self.save()
                self.line("YouTube key saved. Try: yt lofi beats", "good")
            if rest.strip():
                store_key(rest)
            else:
                self.line("Free key: console.cloud.google.com → new project → enable YouTube Data API v3 → Credentials → API key.", "dim")
                self.ask("youtube api key: ", store_key, secret=True)
            return
        if sub == "region":
            if re.fullmatch(r"[A-Za-z]{2}", rest.strip()):
                self.cfg["yt_region"] = rest.strip().upper()
                self.save()
            self.kv("region", self.cfg.get("yt_region", "US"))
            return
        if sub == "close":
            self.close_player()
            return
        if sub in ("full", "fullscreen"):
            self.player_fullscreen()
            return
        if sub in ("size", "layout"):
            self._size_cmd("player", rest)
            return
        if sub in ("next", "prev"):
            self.player_step(1 if sub == "next" else -1)
            return
        if self._player_control(sub, rest):
            return
        if sub == "queue":
            self._yt_queue_cmd(rest.strip())
            return
        if sub == "autoplay":
            if rest.strip() in ("on", "off"):
                self.cfg["yt_autoplay"] = rest.strip() == "on"
                self.save()
            self.kv("autoplay", "on" if self.cfg.get("yt_autoplay", True) else "off")
            return
        if sub == "open":
            open_target(site)
            return
        if not self.cfg.get("youtube_api_key"):
            q = "" if sub == "trending" else arg
            url = (f"{site}/search?q={urllib.parse.quote_plus(q)}" if music else
                   f"{site}/results?search_query={urllib.parse.quote_plus(q)}") if q else site
            self.open_url(url)
            self.line("Add a free API key to see results here and watch inside ARCH: yt key", "dim")
            return
        self._yt_show(arg, music=music, trending=sub == "trending")

    # ── embedded player ──

    def player_backend(self):
        if not IS_WIN:
            return None
        if self._has_webview is None:
            import importlib.util
            self._has_webview = importlib.util.find_spec("webview") is not None
        if self._has_webview:
            return "webview"
        return "edge" if edge_path() else None

    def play_video(self, item):
        """Plays a YouTube result in the embedded player (or the browser when that isn't possible)."""
        if self.yt_results and item in self.yt_results:
            self.player_index = self.yt_results.index(item)
        if item.get("kind_") != "local" and not self.focus_allows_url("https://youtube.com"):
            return
        site = "https://music.youtube.com/watch?v=" if item.get("music") else "https://www.youtube.com/watch?v="
        backend = self.player_backend()
        if item.get("kind_") == "local":
            if not backend:
                open_target(item["file"])
                return
        elif not item.get("embed", True) or not backend:
            self.open_url(site + item["id"])
            return
        self.bump("videos")
        self.ui_sound.play("launch")
        self.progress_line("playing", item["title"][:60], dur=0.4)
        if self.player:
            self.player["state"].update(id=item["id"], title=item["title"], channel=item["channel"],
                                        pos=self._player_pos(), kind=item.get("kind_", "yt"), file=item.get("file"),
                                        audio=item.get("audio", False), t=0.0, d=0.0)
            self.player["state"].update(self._music_info(item))
            self.player_set_visible(True)
            self._refresh_status()
            return
        self._open_player(item, backend)

    def _player_pos(self):
        if not self.yt_results:
            return ""
        return f"{self.player_index + 1} of {len(self.yt_results)}"

    def _open_player(self, item, backend):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        app = self
        token = secrets.token_hex(4)
        state = {"id": item["id"], "title": item["title"], "channel": item["channel"], "pos": self._player_pos(),
                 "closed": False, "kind": item.get("kind_", "yt"), "file": item.get("file"), "audio": item.get("audio", False),
                 "t": 0.0, "d": 0.0, "paused": False, "cmd": {"n": 0}, "full": False}
        state.update(self._music_info(item))

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, code, body, ctype="application/json"):
                data = body.encode()
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                path = self.path.split("?")[0]
                if path == "/":
                    page = PLAYER_PAGE.replace("%TITLE%", f"ARCH player {token}")
                    for k in ("bg", "fg", "dim", "bar"):
                        page = page.replace(f"%{k.upper()}%", app.P[k])
                    self._send(200, page, "text/html; charset=utf-8")
                elif path == "/state":
                    self._send(200, json.dumps(state))
                elif path == "/close":
                    app.call(app.close_player)
                    self._send(200, "{}")
                elif path in ("/next", "/prev"):
                    app.call(app.player_step, 1 if path == "/next" else -1)
                    self._send(200, "{}")
                elif path == "/time":
                    q = urllib.parse.parse_qs(self.path.partition("?")[2])
                    try:
                        state["t"], state["d"] = float(q.get("t", ["0"])[0]), float(q.get("d", ["0"])[0])
                        state["paused"] = q.get("p", ["1"])[0] == "1"
                    except ValueError:
                        pass
                    self._send(200, "{}")
                elif path == "/ended":
                    app.call(app._player_ended)
                    self._send(200, "{}")
                elif path == "/layout":
                    lay = urllib.parse.parse_qs(self.path.partition("?")[2]).get("l", [None])[0]
                    app.call(app.emb_layout, "player", lay)
                    self._send(200, "{}")
                elif path == "/full":
                    v = urllib.parse.parse_qs(self.path.partition("?")[2]).get("on", ["t"])[0]
                    app.call(app.player_fullscreen, None if v == "t" else v == "1")
                    self._send(200, "{}")
                elif path == "/media" and state.get("file"):
                    self._send_file(state["file"])
                elif path == "/cover" and state.get("file"):
                    fp = state["file"]
                    pic = folder_cover(os.path.dirname(fp))
                    if pic:
                        return self._send_file(pic)
                    emb = id3_cover(fp) if fp.lower().endswith(".mp3") else None
                    if emb:
                        self.send_response(200)
                        self.send_header("Content-Type", emb[1])
                        self.send_header("Content-Length", str(len(emb[0])))
                        self.send_header("Cache-Control", "max-age=600")
                        self.end_headers()
                        self.wfile.write(emb[0])
                    else:
                        self._send(404, "{}")
                elif path == "/jump":
                    n = urllib.parse.parse_qs(self.path.partition("?")[2]).get("n", ["-1"])[0]
                    app.call(app.music_jump, int(n) if n.lstrip("-").isdigit() else -1)
                    self._send(200, "{}")
                elif path == "/mode":
                    q = {k: v[0] for k, v in urllib.parse.parse_qs(self.path.partition("?")[2]).items()}
                    app.call(app.music_mode, q.get("shuffle"), q.get("repeat"))
                    self._send(200, "{}")
                else:
                    self._send(404, "{}")

            def _send_file(self, fp):
                import mimetypes
                try:
                    size = os.path.getsize(fp)
                    f = open(fp, "rb")
                except OSError:
                    return self._send(404, "{}")
                with f:
                    ctype = mimetypes.guess_type(fp)[0] or "application/octet-stream"
                    start, end = 0, size - 1
                    m = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
                    if m:
                        if m.group(1):
                            start = int(m.group(1))
                            end = int(m.group(2)) if m.group(2) else size - 1
                        elif m.group(2):
                            start = max(0, size - int(m.group(2)))
                        end = min(end, size - 1)
                        if start > end:
                            self.send_response(416)
                            self.send_header("Content-Range", f"bytes */{size}")
                            self.end_headers()
                            return
                        self.send_response(206)
                        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                    else:
                        self.send_response(200)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Accept-Ranges", "bytes")
                    self.send_header("Content-Length", str(end - start + 1))
                    self.end_headers()
                    f.seek(start)
                    left = end - start + 1
                    try:
                        while left > 0:
                            chunk = f.read(min(262144, left))
                            if not chunk:
                                break
                            self.wfile.write(chunk)
                            left -= len(chunk)
                    except (ConnectionError, OSError):
                        pass

        try:
            srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        except OSError as e:
            self.line(f"Couldn't start the player: {e}", "err")
            return
        srv.daemon_threads = True
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{srv.server_address[1]}/"
        title = f"ARCH player {token}"
        try:
            if backend == "webview":
                frozen = getattr(sys, "frozen", False)
                args = ([sys.executable] if frozen else [sys.executable, os.path.abspath(__file__)]) + \
                       ["--player", url, title, self.P["bg"]]
                proc = subprocess.Popen(args, cwd=BASE_DIR, creationflags=NO_WINDOW)
            else:
                prof = os.path.join(os.environ.get("TEMP", BASE_DIR), "arch_player_profile")
                proc = subprocess.Popen([edge_path(), f"--app={url}", f"--user-data-dir={prof}", "--no-first-run",
                                         "--autoplay-policy=no-user-gesture-required", "--renderer-process-limit=2",
                                         "--disable-background-networking", "--disable-component-update",
                                         "--disable-extensions", "--disable-sync", "--window-size=960,600"],
                                        creationflags=NO_WINDOW)
        except OSError as e:
            srv.shutdown()
            self.line(f"Couldn't open the player ({e}). Opening in the browser instead.", "err")
            self.open_url("https://www.youtube.com/watch?v=" + item["id"])
            return
        layout = self.cfg.get("player_layout", "fit")
        layout = layout if layout in self.EMB_LAYOUTS["player"] else "fit"
        self.player = {"proc": proc, "server": srv, "state": state, "title": title, "hwnd": None,
                       "backend": backend, "visible": True, "t0": time.time(), "layout": layout,
                       "full": layout == "full", "prev_layout": layout if layout != "full" else "fit"}
        state["full"] = layout == "full"
        self._refresh_status()
        self._place_player()

    def _player_rect(self):
        """Where the windowed player sits: centred over ARCH's main area."""
        b = self.body
        bx, by, bw, bh = b.winfo_rootx(), b.winfo_rooty(), max(b.winfo_width(), 400), max(b.winfo_height(), 300)
        chrome = 64                                   # player header + footer
        w = int(min(bw * 0.68, (bh * 0.82 - chrome) * 16 / 9))
        h = int(w * 9 / 16 + chrome)
        return bx + (bw - w) // 2, by + (bh - h) // 2, w, h

    def _place_player(self, tries=0):
        """Find the player's window by its title and pin it over ARCH, without stealing keyboard focus."""
        pl = self.player
        if not pl:
            return
        if pl["proc"].poll() is not None:
            self._player_gone()
            return
        try:
            hwnd = pl["hwnd"] or find_window(pl["title"])
        except Exception:
            hwnd = None
        if not hwnd:
            if tries < 60:
                self.root.after(150, self._place_player, tries + 1)
            else:
                self.line("The player window didn't appear. Opening in the browser instead.", "err")
                item = pl["state"]
                self.close_player()
                self.open_url("https://www.youtube.com/watch?v=" + item["id"])
            return
        pl["hwnd"] = hwnd
        self._position_player()
        self.root.after(80, self.focus_entry)
        if not pl.get("watching"):
            pl["watching"] = True
            self.root.after(1000, self._watch_player)

    def _position_player(self):
        self._emb_place("player")

    EMB_LAYOUTS = {"player": ("fit", "fill", "full", "window"), "browser": ("fit", "full", "window")}

    def _emb(self, which):
        return self.player if which == "player" else self.browser

    def emb_layout(self, which, layout=None):
        """How the video player or browser sits: fit (its spot in ARCH), fill (all of ARCH, player),
        full (the whole screen) or window (a normal window you can move, resize, maximize and snap)."""
        w = self._emb(which)
        if not w:
            self.line("Nothing is open." if which == "player" else "The browser isn't open.", "dim")
            return
        cur = w.get("layout", "fit")
        if layout is None:                                        # ⧉ toggles between window and the spot it came from
            layout = w.get("dock", "fit") if cur == "window" else "window"
        if layout == "window" and cur in ("fit", "fill"):
            w["dock"] = cur
        if layout not in self.EMB_LAYOUTS[which]:
            self.line(f"Sizes: {' · '.join(self.EMB_LAYOUTS[which])}", "err")
            return
        if layout == cur:
            return
        if cur == "window":
            self._emb_save_rect(which)
        if layout != "full":
            w["prev_layout"] = layout
        w["layout"], w["full"] = layout, layout == "full"
        if which == "player":
            w["state"]["full"] = w["full"]
        self._emb_place(which)
        self.ui_sound.play("show" if layout in ("full", "window", "fill") else "hide")
        self.root.after(60, self.focus_entry)
        if layout == "full" and which == "player":
            self.line("⛶ fullscreen · esc or F11 exits · space pause · ←/→ 10s · ↑/↓ volume", "dim")
        elif layout == "window":
            self.line("⧉ it's a normal window now: drag, resize, maximize or snap it (win+arrows). ⧉ again puts it back.", "dim")

    def _emb_default_rect(self, hwnd):
        try:
            mx, my, mw, mh = monitor_rect(hwnd) or (0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight())
        except Exception:
            mx, my, mw, mh = 0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        w, h = int(mw * 0.7), int(mh * 0.7)
        return mx + (mw - w) // 2, my + (mh - h) // 2, w, h

    def _emb_save_rect(self, which):
        w = self._emb(which)
        if not w or not w.get("hwnd") or w.get("layout") != "window":
            return
        try:
            r = get_window_rect(w["hwnd"])
        except Exception:
            r = None
        if r and r[2] > 100 and r[3] > 80 and list(r) != self.cfg.get(f"{which}_win_rect"):
            self.cfg[f"{which}_win_rect"] = list(r)
            self.save()

    def _emb_place(self, which):
        w = self._emb(which)
        if not w or not w.get("hwnd"):
            return
        import ctypes
        u, hwnd = ctypes.windll.user32, w["hwnd"]
        if not w.get("visible", True):
            u.ShowWindow(hwnd, 0)
            return
        if which == "browser" and self._own_active():
            self._own_place(w)
            return
        layout = w.get("layout", "fit")
        framed = layout == "window"
        if bool(w.get("framed")) != framed:
            try:
                set_window_frame(hwnd, framed)
                w["framed"] = framed
                if framed:
                    title = w["state"]["title"] if which == "player" else (w.get("page_title") or "Browser")
                    u.SetWindowTextW(hwnd, f"{title} · ARCH")
            except Exception:
                self._log_error()
        if layout == "full":
            try:
                rect = monitor_rect(hwnd)
            except Exception:
                rect = None
            rect = rect or (0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight())
        elif layout == "window":
            rect = tuple(self.cfg.get(f"{which}_win_rect") or self._emb_default_rect(hwnd))
        elif layout == "fill":
            b = self.body
            rect = (b.winfo_rootx(), b.winfo_rooty(), max(b.winfo_width(), 400), max(b.winfo_height(), 300))
        else:
            rect = self._player_rect() if which == "player" else self._browser_rect()
        x, y, wd, ht = rect
        HWND_TOPMOST, HWND_NOTOPMOST, SWP_NOACTIVATE, SWP_SHOWWINDOW = -1, -2, 0x0010, 0x0040
        if which == "player":
            z = HWND_NOTOPMOST if framed else HWND_TOPMOST
            flags = SWP_SHOWWINDOW | (0 if framed else SWP_NOACTIVATE)
        else:
            z, flags = 0, SWP_SHOWWINDOW
            if SHELL_MODE and not self._shell_front:
                flags |= SWP_NOACTIVATE | 0x0004          # SWP_NOZORDER: as the desktop, the page stays behind your apps
        u.SetWindowPos(hwnd, z, x, y, wd, ht, flags)
        if which == "browser":
            u.ShowWindow(hwnd, 5)

    def _emb_follow(self, ev=None):
        """ARCH moved or resized: windows that sit inside it follow along."""
        if ev is not None and ev.widget is not self.root:
            return
        if getattr(self, "_follow_pending", None):
            self.root.after_cancel(self._follow_pending)

        def go():
            self._follow_pending = None
            for which in ("player", "browser"):
                w = self._emb(which)
                if w and w.get("layout", "fit") in ("fit", "fill"):
                    self._emb_place(which)
        self._follow_pending = self.root.after(60, go)

    def player_fullscreen(self, on=None):
        """Video fills the whole monitor (or goes back to the size it had)."""
        pl = self.player
        if not pl:
            self.line("Nothing is playing in ARCH's player.", "dim")
            return
        full = (not pl.get("full")) if on is None else bool(on)
        if full == bool(pl.get("full")):
            return
        self.emb_layout("player", "full" if full else pl.get("prev_layout", "fit"))

    def _player_hotkeys(self, ev):
        """While the video is fullscreen, ARCH's keyboard drives it."""
        pl = self.player
        if not pl or not pl.get("full"):
            return None
        ks = ev.keysym
        if ks == "space":
            self.player_cmd("toggle")
        elif ks in ("Left", "Right"):
            self.player_cmd("skip", -10 if ks == "Left" else 10)
        elif ks in ("Up", "Down"):
            pl["vol"] = max(0, min(100, pl.get("vol", 100) + (10 if ks == "Up" else -10)))
            self.player_cmd("vol", pl["vol"])
        elif ks in ("f", "F11"):
            self.player_fullscreen(False)
        else:
            return None
        return "break"

    def _watch_player(self):
        pl = self.player
        if not pl:
            return
        if pl["proc"].poll() is not None:
            self._player_gone()
            return
        if pl.get("layout") == "window":
            self._emb_save_rect("player")
        self.root.after(1000, self._watch_player)

    def _player_gone(self):
        pl, self.player = self.player, None
        if pl:
            threading.Thread(target=pl["server"].shutdown, daemon=True).start()
        self._refresh_status()

    def player_set_visible(self, show):
        pl = self.player
        if not pl or not pl.get("hwnd") or pl["visible"] == show:
            return
        pl["visible"] = show
        try:
            import ctypes
            ctypes.windll.user32.ShowWindow(pl["hwnd"], 4 if show else 0)  # SW_SHOWNOACTIVATE / SW_HIDE
        except Exception:
            pass

    MEDIA_EXT = DESK_KINDS["video"] | DESK_KINDS["audio"]

    def play_media(self, path):
        """Plays a video or audio file inside ARCH's player window."""
        path = expand_path(path)
        if os.path.isdir(path):
            files = sorted(f for f in os.listdir(path) if os.path.splitext(f)[1].lower() in self.MEDIA_EXT)
            if not files:
                self.line("No video or audio files in that folder.", "err")
                return
            self.media_list = [os.path.join(path, f) for f in files]
            path = self.media_list[0]
        elif os.path.isfile(path):
            folder = os.path.dirname(path)
            try:
                self.media_list = [os.path.join(folder, f) for f in sorted(os.listdir(folder))
                                   if os.path.splitext(f)[1].lower() in self.MEDIA_EXT]
            except OSError:
                self.media_list = [path]
        else:
            self.line(f"No file at {path}", "err")
            return
        self.yt_results = []
        if getattr(self, "_music_folder", None) != os.path.dirname(path):
            self._music_folder, self._shuffle_q = os.path.dirname(path), []
        hist = self.__dict__.setdefault("_music_hist", [])
        if not hist or hist[-1] != path:
            hist.append(path)
            del hist[:-200]
        ext = os.path.splitext(path)[1].lower()
        item = {"kind_": "local", "id": hashlib.md5(path.encode("utf-8", "ignore")).hexdigest()[:12], "file": path,
                "title": os.path.basename(path), "channel": os.path.basename(os.path.dirname(path)) or path,
                "audio": ext in DESK_KINDS["audio"]}
        self.play_video(item)

    def open_file(self, path):
        """Opens a file the ARCH way: video and music play inside ARCH, everything else in its usual app."""
        if (os.path.splitext(path)[1].lower() in self.MEDIA_EXT and self.cfg.get("media_in_arch", True)
                and self.player_backend()):
            self.play_media(path)
            return
        if not self._remote_may_open(path):
            return
        self.ui_sound.play("launch")
        try:
            open_target(path)
        except OSError as e:
            self.line(f"Couldn't open it: {e}", "err")

    def player_cmd(self, op, arg=None):
        pl = self.player
        if not pl:
            self.line("Nothing is playing in ARCH's player.", "dim")
            return False
        pl["state"]["cmd"] = {"n": pl["state"]["cmd"]["n"] + 1, "op": op, "arg": arg}
        return True

    def _size_cmd(self, which, rest):
        lay = rest.strip().lower()
        opts = self.EMB_LAYOUTS[which]
        if lay:
            if lay not in opts:
                self.line(f"Sizes: {' · '.join(opts)}", "err")
                return
            self.cfg[f"{which}_layout"] = lay                  # also the size it opens at next time
            self.save()
            if self._emb(which):
                self.emb_layout(which, lay)
            else:
                self.line(f"{'Player' if which == 'player' else 'Browser'} will open as: {lay}", "good")
            return
        w = self._emb(which)
        self.kv("size", (w or {}).get("layout", self.cfg.get(f"{which}_layout", "fit")))
        self.line(f"choose: {' · '.join(opts)}   (window = drag, resize, maximize, snap)", "dim")

    def _player_control(self, sub, rest):
        """pause / play / seek <time> / vol <0-100> for whatever ARCH's player is showing."""
        if sub in ("pause", "play", "toggle"):
            if self.player_cmd(sub):
                self.line("⏸ paused" if sub == "pause" else "▶ playing" if sub == "play" else "⏯", "good")
            return True
        if sub == "seek":
            try:
                secs = parse_duration(rest) if ":" in rest or re.search(r"[hms]$", rest.strip()) else float(rest)
            except (ValueError, TypeError):
                self.line("Usage: seek 1:30 · seek 90 · seek 2m", "err")
                return True
            if self.player_cmd("seek", secs):
                self.line(f"⏩ {fmt_secs(secs)}", "good")
            return True
        if sub in ("vol", "volume"):
            if rest.strip().isdigit() and self.player_cmd("vol", max(0, min(100, int(rest)))):
                self.line(f"player volume {rest.strip()}%", "good")
            elif not rest.strip().isdigit():
                self.line("Usage: vol 0-100", "err")
            return True
        return False

    def _yt_queue_cmd(self, arg):
        if arg == "clear":
            self.yt_queue = []
            self.line("Queue cleared.", "good")
            return
        if arg:
            picks = [int(x) for x in re.split(r"[,\s]+", arg) if x.isdigit()]
            added = 0
            for n in picks:
                if 1 <= n <= len(self.yt_results):
                    self.yt_queue.append(self.yt_results[n - 1])
                    added += 1
            if not added:
                self.line("Usage: yt queue <n> [n …] (numbers from your last search)", "err")
                return
            self.line(f"Queued {added}. {len(self.yt_queue)} up next.", "good")
            if not self.player:
                self.play_video(self.yt_queue.pop(0))
            return
        if not self.yt_queue:
            self.line("The queue is empty. yt queue 2 4 5 adds results.", "dim")
        for i, it in enumerate(self.yt_queue, 1):
            self.w(f"  {i:>2}  ", "dim")
            self.w(f"{it['title'][:70]}\n", "info")

    def _player_ended(self):
        """A video or song finished: play the queue, then autoplay through results or the folder."""
        if self.yt_queue:
            self.play_video(self.yt_queue.pop(0))
            return
        pl = self.player
        if not pl:
            return
        if pl["state"].get("kind") == "local":
            if self.cfg.get("music_repeat") == "one" and pl["state"].get("audio"):
                self.player_cmd("seek", 0)
                self.player_cmd("play")
                return
            nxt = self._music_upnext(1)
            if nxt and self.cfg.get("yt_autoplay", True):
                self.play_media(nxt[0])
        elif self.cfg.get("yt_autoplay", True) and self.yt_results:
            self.player_step(1)

    # ── music: what plays next, shuffle, repeat, tags ──

    def _music_upnext(self, n=8, cur=None):
        """The next n files ARCH's player will play (shuffle and repeat included)."""
        pl = self.player
        lst = getattr(self, "media_list", [])
        cur = cur or (pl or {}).get("state", {}).get("file")
        if not lst:
            return []
        if self.cfg.get("music_shuffle"):
            q = [f for f in getattr(self, "_shuffle_q", []) if f in lst and f != cur]
            if len(q) < n:
                rest = [f for f in lst if f != cur and f not in q]
                random.shuffle(rest)
                q += rest
            self._shuffle_q = q
            return q[:n]
        i = lst.index(cur) if cur in lst else -1
        after = lst[i + 1:]
        if self.cfg.get("music_repeat") == "all":
            after += lst[:i + 1]
        return after[:n]

    def _music_info(self, item):
        """Song details for the player page: tags, whether there's art, what's up next."""
        if item.get("kind_") != "local" or not item.get("audio"):
            return {"tags": {}, "art": False, "upnext": [], "shuffle": False, "repeat": "off"}
        fp = item["file"]
        nice = lambda f: re.sub(r"^\d{1,3}[\s.\-_]+", "", os.path.splitext(os.path.basename(f))[0]) or os.path.basename(f)
        tags = id3_tags(fp) if fp.lower().endswith(".mp3") else {}
        tags.setdefault("title", nice(fp))
        art = bool(folder_cover(os.path.dirname(fp))) or (fp.lower().endswith(".mp3") and id3_cover(fp) is not None)
        if self.cfg.get("music_shuffle"):
            self._shuffle_q = [f for f in getattr(self, "_shuffle_q", []) if f != fp]
        nxt = []
        for f in self._music_upnext(8, cur=fp):
            t = id3_tags(f) if f.lower().endswith(".mp3") else {}
            nxt.append({"title": t.get("title") or nice(f), "artist": t.get("artist", "")})
        return {"tags": tags, "art": art, "upnext": nxt, "shuffle": bool(self.cfg.get("music_shuffle")),
                "repeat": self.cfg.get("music_repeat", "off")}

    def music_jump(self, n):
        nxt = self._music_upnext(8)
        if 0 <= n < len(nxt):
            self.play_media(nxt[n])

    def music_mode(self, shuffle=None, repeat=None):
        if shuffle is not None:
            self.cfg["music_shuffle"] = shuffle == "1"
            self._shuffle_q = []
        if repeat in ("off", "all", "one"):
            self.cfg["music_repeat"] = repeat
        self.save()
        pl = self.player
        if pl and pl["state"].get("kind") == "local":
            pl["state"].update(self._music_info({"kind_": "local", "audio": pl["state"].get("audio"), "file": pl["state"]["file"]}))

    def player_step(self, direction):
        pl = self.player
        if pl and pl["state"].get("kind") == "local":
            lst = getattr(self, "media_list", [])
            cur = pl["state"].get("file")
            if direction < 0 and pl["state"].get("t", 0) > 4:           # a few seconds in: back to the start
                self.player_cmd("seek", 0)
                return
            if direction < 0:
                hist = getattr(self, "_music_hist", [])
                if len(hist) >= 2 and hist[-2] in lst:
                    hist.pop()
                    self.play_media(hist.pop())
                    return
            elif self.cfg.get("music_shuffle") or self.cfg.get("music_repeat") == "all":
                nxt = self._music_upnext(1)
                if nxt:
                    self.play_media(nxt[0])
                    return
            if cur in lst and lst:
                self.play_media(lst[(lst.index(cur) + direction) % len(lst)])
            return
        if not self.yt_results:
            self.line("Search first: yt <words>", "dim")
            return
        n = len(self.yt_results)
        i = (self.player_index + direction) % n
        for _ in range(n):                       # skip videos that can't be embedded
            if self.yt_results[i].get("embed", True):
                break
            i = (i + direction) % n
        self.player_index = i
        self.play_video(self.yt_results[i])

    def close_player(self):
        pl, self.player = self.player, None
        if not pl:
            return
        pl["state"]["closed"] = True
        try:
            if pl.get("hwnd"):
                import ctypes
                ctypes.windll.user32.PostMessageW(pl["hwnd"], 0x0010, 0, 0)    # WM_CLOSE
        except Exception:
            pass
        proc = pl["proc"]

        def reap():
            try:
                proc.wait(timeout=1.5)
            except Exception:
                try:
                    proc.terminate()
                except Exception:
                    pass
            try:
                pl["server"].shutdown()
            except Exception:
                pass
        threading.Thread(target=reap, daemon=True).start()
        self.ui_sound.play("hide")
        self._refresh_status()
        self.focus_entry()
