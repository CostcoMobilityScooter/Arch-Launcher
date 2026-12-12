"""ARCH · browsing: web browser, youtube grid, media library: part of the Arch class (see archlib/main.py)."""


class _BrowsingMixin:
    # ══════════════════════════════════════════════════════════════════════════
    # Browsing: web browser, YouTube grid, media library
    # ══════════════════════════════════════════════════════════════════════════

    SEARCH_ENGINES = {"google": "https://www.google.com/search?q={q}", "ddg": "https://duckduckgo.com/?q={q}",
                      "bing": "https://www.bing.com/search?q={q}"}

    def _hub_url(self, path, **q):
        hub = self.start_webhub()
        q["k"] = hub["token"]
        return f"http://127.0.0.1:{hub['port']}{path}?" + urllib.parse.urlencode(q)

    def start_webhub(self):
        """Local server for ARCH's own pages (new tab, YouTube grid, library) and their actions."""
        if self.webhub:
            return self.webhub
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        app, token = self, secrets.token_urlsafe(16)

        def page(tpl, **extra):
            P = app.P
            css = WEB_CSS
            for k in ("bg", "fg", "dim", "info", "bar", "err"):
                css = css.replace(f"%{k.upper()}%", P[k])
            out = tpl.replace("%CSS%", css).replace("%TOKEN%", token)
            for k, v in extra.items():
                out = out.replace(f"%{k}%", v)
            return out

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _page(self, tpl, **extra):
                return page(tpl, **extra)

            def _send(self, code, body, ctype="application/json"):
                data = body.encode() if isinstance(body, str) else body
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                path, _, qs = self.path.partition("?")
                q = {k: v[0] for k, v in urllib.parse.parse_qs(qs).items()}
                if q.get("k") != token:
                    return self._send(403, '{"error":"forbidden"}')
                try:
                    if path in ("/home", "/library", "/api/home", "/api/library", "/api/open", "/api/media") or path.startswith("/api/lib_"):
                        return app._home_media_route(self, path, q)
                    if path == "/yt":
                        return self._send(200, page(YT_PAGE), "text/html; charset=utf-8")
                    if path in ("/stats", "/deals", "/api/stats", "/api/deals", "/api/open_url"):
                        return app._gaming_route(self, path, q)
                    if path == "/games" or path.startswith("/api/game"):
                        return app._games_route(self, path, q)
                    if path == "/api/go":
                        app.call(app.browser_go, q.get("q", ""))
                        return self._send(200, "{}")
                    if path == "/api/yt":
                        return self._send(200, json.dumps(app._yt_grid(q.get("q", ""), q.get("music") == "1",
                                                                       q.get("trending") == "1")))
                    if path in ("/api/yt_play", "/api/yt_queue"):
                        i = int(q.get("i", -1))
                        if 0 <= i < len(app.yt_results):
                            item = app.yt_results[i]
                            if path == "/api/yt_play":
                                app.call(app.play_video, item)
                            else:
                                app.call(lambda it=item: (app.yt_queue.append(it), app.toast("Queued", it["title"], "+"),
                                                          None if app.player else app.play_video(app.yt_queue.pop(0))))
                        return self._send(200, "{}")
                    if path == "/api/file":
                        fp = app.lib_index.get(q.get("id", ""))
                        return serve_file(self, fp) if fp else self._send(404, "{}")
                    if path == "/api/playfile":
                        fp = app.lib_index.get(q.get("id", ""))
                        if fp:
                            app.call(app.play_media, os.path.dirname(fp) if q.get("folder") else fp)
                        return self._send(200, "{}")
                except Exception as e:
                    app._log_error()
                    return self._send(500, json.dumps({"error": str(e)}))
                self._send(404, "{}")

        srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        srv.daemon_threads = True
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.webhub = {"server": srv, "port": srv.server_address[1], "token": token}
        return self.webhub

    def _yt_grid(self, q, music, trending):
        """Search or trending results for the YouTube page (also becomes yt_results for go/queue)."""
        if not self.cfg.get("youtube_api_key"):
            return {"error": "Add a free YouTube API key first: type  yt key  in ARCH."}
        try:
            extra = {"videoCategoryId": "10"} if music else {}
            if trending or not q:
                res = self._yt_api("videos", part="snippet,contentDetails,statistics,status", chart="mostPopular",
                                   regionCode=self.cfg.get("yt_region", "US"), maxResults=24, **extra)
                raw = res.get("items", [])
            else:
                found = self._yt_api("search", part="snippet", type="video", q=q, maxResults=24, safeSearch="moderate", **extra)
                ids = [it["id"]["videoId"] for it in found.get("items", []) if it.get("id", {}).get("videoId")]
                if not ids:
                    return {"items": []}
                det = self._yt_api("videos", part="snippet,contentDetails,statistics,status", id=",".join(ids))
                by = {it["id"]: it for it in det.get("items", [])}
                raw = [by[i] for i in ids if i in by]
        except Exception as e:
            return {"error": str(e)}
        items, results = [], []
        for it in raw:
            sn, cd, stt = it.get("snippet", {}), it.get("contentDetails", {}), it.get("statistics", {})
            thumbs = sn.get("thumbnails", {})
            thumb = (thumbs.get("medium") or thumbs.get("high") or thumbs.get("default") or {}).get("url", "")
            live = sn.get("liveBroadcastContent") == "live"
            age = ""
            try:
                age = ago(dt.datetime.fromisoformat(sn.get("publishedAt", "").replace("Z", "+00:00")).timestamp())
            except ValueError:
                pass
            embed = it.get("status", {}).get("embeddable", True)
            entry = {"kind": "yt", "id": it["id"], "title": html.unescape(sn.get("title", "")),
                     "channel": html.unescape(sn.get("channelTitle", "")), "music": music, "embed": embed}
            results.append(entry)
            items.append({"title": entry["title"], "channel": entry["channel"], "thumb": thumb, "embed": embed,
                          "dur": "LIVE" if live else iso_duration(cd.get("duration", "")),
                          "views": short_count(stt.get("viewCount")) if stt.get("viewCount") else "", "age": age})
        self.yt_results = results
        return {"items": items}

    def _library(self, rescan=False):
        """Videos and music under your media folders (cached; rescan to refresh)."""
        if self.lib_cache and not rescan:
            return self.lib_cache
        roots = [expand_path(r) for r in self.cfg.get("media_roots") or []]
        if not roots:
            home = os.path.expanduser("~")
            roots = [os.path.join(home, n) for n in ("Videos", "Music", "Downloads", "Desktop")]
        roots = [r for r in roots if os.path.isdir(r)]
        items, index, seen = [], {}, set()
        for root in roots:
            for d, dirs, files in os.walk(root):
                depth = d[len(root):].count(os.sep)
                if depth >= 4 or len(items) >= 4000:
                    dirs[:] = []
                dirs[:] = [x for x in dirs if not x.startswith(".") and x.lower() not in ("node_modules", "$recycle.bin")]
                for f in files:
                    ext = os.path.splitext(f)[1].lower()
                    if ext not in self.MEDIA_EXT:
                        continue
                    fp = os.path.join(d, f)
                    if fp in seen:
                        continue
                    seen.add(fp)
                    try:
                        stt = os.stat(fp)
                    except OSError:
                        continue
                    fid = hashlib.md5(fp.encode("utf-8", "ignore")).hexdigest()[:14]
                    index[fid] = fp
                    items.append({"id": fid, "name": os.path.splitext(f)[0], "folder": d.replace(os.path.expanduser("~"), "~", 1),
                                  "kind": "audio" if ext in DESK_KINDS["audio"] else "video",
                                  "size": stt.st_size, "mtime": int(stt.st_mtime)})
        self.lib_index = index
        self.lib_cache = {"items": items, "roots": [r.replace(os.path.expanduser("~"), "~", 1) for r in roots]}
        return self.lib_cache

    # ── the browser window ──

    def open_browser(self, target=None, count=True):
        backend = self.player_backend()
        url = to_address(target, self.SEARCH_ENGINES.get(self.cfg.get("search_engine", "google"), self.SEARCH_ENGINES["google"])) \
            if target else None
        if not backend:
            self.open_url(url or "https://www.google.com")
            self.line("ARCH's built-in browser needs Windows with Edge or pywebview; opened your usual browser.", "dim")
            return
        if self._own_takes(url):
            if self.own_open(url, count):
                return
            self.line("ARCH can't show your default browser, so this is ARCH's own.", "dim")
            self.set_web_browser(False)
        self._browser_overlay()
        br = self.browser
        if br and br["proc"].poll() is None:
            br["visible"] = True
            self._position_browser()
            if url:
                self.browser_go(url)
            return
        self._spawn_browser(url or self._hub_url("/home"), backend, count)

    def _spawn_browser(self, url, backend, count=True):
        token = secrets.token_hex(4)
        title = f"ARCH browser {token}"
        storage = os.path.join(DATA_DIR, "browser_data")
        try:
            if backend == "webview":
                frozen = getattr(sys, "frozen", False)
                args = ([sys.executable] if frozen else [sys.executable, os.path.abspath(__file__)]) + \
                       ["--browser", url, title, self.P["bg"], storage]
                proc = subprocess.Popen(args, cwd=BASE_DIR, creationflags=NO_WINDOW, stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", bufsize=1)
            else:
                proc = subprocess.Popen([edge_path(), f"--app={url}", f"--user-data-dir={storage}", "--no-first-run",
                                         "--disable-sync", "--window-size=1000,640"], creationflags=NO_WINDOW)
        except OSError as e:
            self.line(f"Couldn't start the browser ({e}).", "err")
            self.open_url(url)
            return
        layout = self.cfg.get("browser_layout", "fit")
        layout = layout if layout in self.EMB_LAYOUTS["browser"] else "fit"
        tab = {"id": "1", "url": url, "page_title": "", "hwnd": None, "framed": False}
        self.browser = {"proc": proc, "title": title, "hwnd": None, "url": url, "page_title": "", "backend": backend,
                        "visible": True, "full": layout == "full", "layout": layout,
                        "prev_layout": layout if layout != "full" else "fit",
                        "tabs": [tab], "active": "1", "next": 2, "auto": not count}
        if backend == "webview":
            def reader(p=proc):
                for line in p.stdout:
                    try:
                        self.call(self._browser_status, json.loads(line))
                    except ValueError:
                        pass
            threading.Thread(target=reader, daemon=True).start()
        self._find_browser_window(tid="1")
        if count:                                         # opening by itself at startup isn't you browsing
            self.bump("browsing")

    def _br_tab(self, tid=None):
        br = self.browser
        if not br:
            return None
        tid = tid or br["active"]
        return next((t for t in br["tabs"] if t["id"] == tid), None)

    def _br_sync(self):
        """The browser's top-level fields mirror the active tab (layouts and the toolbar use them)."""
        br, tab = self.browser, self._br_tab()
        if br and tab:
            br["hwnd"], br["url"], br["page_title"] = tab["hwnd"], tab["url"], tab["page_title"]

    def _find_browser_window(self, tries=0, tid="1"):
        br = self.browser
        if not br:
            return
        if br["proc"].poll() is not None:
            self.browser = None
            self._draw_browser_bar()
            return
        tab = self._br_tab(tid)
        if not tab:
            return
        try:
            hwnd = find_window(f"{br['title']}-{tid}") if br["backend"] == "webview" else windows_of_pid(br["proc"].pid)
        except Exception:
            hwnd = None
        if not hwnd:
            if tries < (300 if br["auto"] else 80):       # at sign-in the PC is busy, so give the home screen longer
                self.root.after(150, self._find_browser_window, tries + 1, tid)
            elif tid == "1" and br["auto"]:                # nobody asked for it, so just show the console
                self.close_browser()
                if self.overlay and self.overlay.get("kind") == "browser":
                    self.close_overlay()
            elif tid == "1":
                self.line("The browser window didn't appear; opening in your usual browser instead.", "err")
                url = tab["url"]
                self.close_browser()
                self.open_url(url)
            return
        tab["hwnd"] = hwnd
        try:
            import ctypes
            owner = self._own_hwnd()
            if owner:                                   # owned by ARCH: above ARCH, never above other apps
                u32 = ctypes.windll.user32
                setp = getattr(u32, "SetWindowLongPtrW", None) or getattr(u32, "SetWindowLongW")
                setp(hwnd, -8, owner)                   # GWLP_HWNDPARENT
        except Exception:
            pass
        if tid == br["active"]:
            self._br_sync()
            self._position_browser()
        else:
            self._hide_hwnd(hwnd)
        if tid == "1":
            self.root.after(1000, self._watch_browser)
        self._draw_browser_bar()

    def _hide_hwnd(self, hwnd):
        try:
            import ctypes
            ctypes.windll.user32.ShowWindow(hwnd, 0)
        except Exception:
            pass

    def _browser_send(self, cmd, arg="", tid=None):
        br = self.browser
        if not br or br["proc"].poll() is not None or br["backend"] != "webview" or (not tid and self._own_active()):
            return False
        try:
            br["proc"].stdin.write(f"{cmd} {tid or br['active']} {arg}".rstrip() + "\n")
            br["proc"].stdin.flush()
            return True
        except (OSError, ValueError):
            return False

    def browser_go(self, text):
        url = to_address(text, self.SEARCH_ENGINES.get(self.cfg.get("search_engine", "google"), self.SEARCH_ENGINES["google"]))
        if not url or not self.focus_allows_url(url):
            return
        if self._own_takes(url):
            self.open_browser(url)
            return
        self._arch_tab()
        br = self.browser
        if not br or br["proc"].poll() is not None:
            self.open_browser(url)
            return
        if not self._browser_send("go", url):            # Edge mode: reopen the app window at the new address
            old = self.browser
            self.browser = None
            try:
                old["proc"].terminate()
            except Exception:
                pass
            self._spawn_browser(url, "edge")
        tab = self._br_tab()
        if tab:
            tab["url"] = url
            self._br_sync()
        self._draw_browser_bar()

    # ── tabs ──

    def _browser_key(self, what):
        if not (self.browser and self.overlay and self.overlay.get("kind") == "browser"):
            return None
        {"new": self.browser_new_tab, "close": self.browser_close_tab,
         "next": lambda: self.browser_cycle(1), "prev": lambda: self.browser_cycle(-1)}[what]()
        return "break"

    def browser_new_tab(self, target=None):
        br = self.browser
        if not br or br["proc"].poll() is not None:
            self.open_browser(target)
            return
        url = to_address(target, self.SEARCH_ENGINES.get(self.cfg.get("search_engine", "google"))) if target else self._hub_url("/home")
        if self._own_takes(url):
            self.open_browser(url)
            return
        self._arch_tab() if br["backend"] != "webview" else None
        if br["backend"] != "webview":                   # Edge mode has a single window: a new tab replaces the page
            self.browser_go(url)
            return
        if len(br["tabs"]) >= 12:
            self.line("That's 12 tabs. Close some first (ctrl+w).", "dim")
            return
        tid = str(br["next"])
        br["next"] += 1
        br["tabs"].append({"id": tid, "url": url, "page_title": "", "hwnd": None, "framed": False})
        self._browser_send("new", url, tid)
        self.browser_switch(tid)
        self._find_browser_window(tid=tid)
        self.ui_sound.play("tab")

    def browser_switch(self, tid):
        br = self.browser
        if not br or tid == br["active"] or not self._br_tab(tid):
            self._draw_browser_bar()
            return
        old = self._br_tab()
        if old:
            old["framed"] = br.get("framed", False)
            if old.get("hwnd"):
                if old["framed"]:
                    self._emb_save_rect("browser")
                self._hide_hwnd(old["hwnd"])
        br["active"] = tid
        br["framed"] = self._br_tab(tid).get("framed", False)
        self._br_sync()
        self._position_browser()
        self._draw_browser_bar()

    def browser_close_tab(self, tid=None):
        br = self.browser
        if not br:
            return
        tid = tid or br["active"]
        tabs = br["tabs"]
        idx = next((i for i, t in enumerate(tabs) if t["id"] == tid), None)
        if idx is None:
            return
        if tabs[idx].get("own"):
            self._own_close(tabs[idx])
            return
        if self._own_tab() and len(tabs) == 2:            # ARCH's last page holds the browser together, so it goes home instead
            self._browser_send("go", self._hub_url("/home"), tid)
            self.browser_switch("own")
            return
        if len(tabs) == 1:
            self.close_browser()
            if self.overlay and self.overlay.get("kind") == "browser":
                self.close_overlay()
            return
        self._browser_send("close", "", tid)
        tab = tabs.pop(idx)
        if tab.get("hwnd"):
            self._hide_hwnd(tab["hwnd"])
        if tid == br["active"]:
            br["active"] = ""                             # force the switch below
            nxt = tabs[min(idx, len(tabs) - 1)]["id"]
            br["framed"] = False
            br["active"] = nxt
            br["framed"] = self._br_tab(nxt).get("framed", False)
            self._br_sync()
            self._position_browser()
        self._draw_browser_bar()
        self.ui_sound.play("hide")

    def browser_cycle(self, step):
        br = self.browser
        if not br or len(br["tabs"]) < 2:
            return
        ids = [t["id"] for t in br["tabs"]]
        self.browser_switch(ids[(ids.index(br["active"]) + step) % len(ids)])

    def _browser_status(self, st):
        br = self.browser
        if not br:
            return
        tid = st.get("tab", br["active"])
        tab = self._br_tab(tid)
        if not tab:
            return
        if st.get("closed"):                              # the person closed a framed tab window with its ✕
            if tab in br["tabs"]:
                if len(br["tabs"]) == 1:
                    self.browser = None
                    if self.overlay and self.overlay.get("kind") == "browser":
                        self.close_overlay()
                    return
                self.browser_close_tab(tid)
            return
        url, title = st.get("url") or tab["url"], st.get("title") or ""
        if self.focus and url != tab.get("logged") and not self.focus_allows_url(url):
            self._browser_send("back", "", tid)               # focus mode: step back off a blocked site
            return
        if url != tab.get("logged"):
            tab["logged"] = url
            hist = self.cfg.setdefault("browser_history", [])
            if not url.startswith("http://127.0.0.1"):
                hist.append({"url": url, "title": title, "t": dt.datetime.now().isoformat(timespec="seconds")})
                del hist[:-300]
        tab["url"], tab["page_title"] = url, title
        if tid == br["active"]:
            self._br_sync()
        self._draw_browser_bar()

    def close_browser(self):
        self._own_release()
        br, self.browser = self.browser, None
        if br:
            try:
                if br["backend"] == "webview":
                    br["proc"].stdin.write("quit\n")
                    br["proc"].stdin.flush()
            except (OSError, ValueError):
                pass

            def reap(p=br["proc"]):
                try:
                    p.wait(timeout=2)
                except Exception:
                    try:
                        p.terminate()
                    except Exception:
                        pass
            threading.Thread(target=reap, daemon=True).start()
        self.save()

    def _watch_browser(self):
        br = self.browser
        if not br:
            return
        if br["proc"].poll() is not None:
            self.browser = None
            if self.overlay and self.overlay.get("kind") == "browser":
                self.close_overlay()
            return
        if br.get("layout") == "window":
            self._emb_save_rect("browser")
        if br["backend"] == "edge" and br.get("hwnd") and not br.get("framed"):    # Edge: read the page title from the window
            try:
                import ctypes
                n = ctypes.windll.user32.GetWindowTextLengthW(br["hwnd"])
                buf = ctypes.create_unicode_buffer(n + 1)
                ctypes.windll.user32.GetWindowTextW(br["hwnd"], buf, n + 1)
                if buf.value != br["page_title"]:
                    br["page_title"] = buf.value
                    self._draw_browser_bar()
            except Exception:
                pass
        self.root.after(1000, self._watch_browser)

    TAB_H = 32
    BAR_H = 80

    def _browser_rect(self):
        b = self.body
        x, y, w, h = b.winfo_rootx(), b.winfo_rooty(), max(b.winfo_width(), 400), max(b.winfo_height(), 300)
        bar = self.TAB_H + 1 if self._own_active() else self.BAR_H       # your browser brings its own address bar
        return x, y + bar, w, h - bar

    def _position_browser(self):
        self._emb_place("browser")

    def browser_set_visible(self, show):
        br = self.browser
        if br and br["visible"] != show:
            br["visible"] = show
            try:
                self._position_browser()
            except Exception:
                pass

    def browser_fullscreen(self, on=None):
        br = self.browser
        if not br:
            return
        full = (not br.get("full")) if on is None else bool(on)
        if full != bool(br.get("full")):
            self.emb_layout("browser", "full" if full else br.get("prev_layout", "fit"))

    def _browser_overlay(self):
        """ARCH's own toolbar above the page: back, forward, reload, home, address, bookmark, fullscreen, close."""
        if self.overlay and self.overlay.get("kind") == "browser":
            self._draw_browser_bar()
            return
        P = self.P
        c = tk.Canvas(self.body, bg=P["bg"], highlightthickness=0)
        ov = self.open_overlay("browser", c)
        ent = tk.Entry(c, bg=P["bar"], fg=P["fg"], insertbackground=P["fg"], relief="flat", font=self.f_main,
                       highlightthickness=1, highlightcolor=P["fg"], highlightbackground=P["dim"])
        ov["entry"], ov["entry_id"], ov["hits"] = ent, None, []

        def submit(ev=None):
            self.ui_sound.play("enter")
            self.browser_go(ent.get())
            return "break"
        ent.bind("<Return>", submit)
        ent.bind("<Escape>", lambda e: (ent.delete(0, "end"), ent.insert(0, (self.browser or {}).get("url", "")),
                                        c.focus_set(), "break")[-1])
        ent.bind("<FocusIn>", lambda e: ent.select_range(0, "end"))

        def click(ev):
            for x0, y0, x1, y1, (act, arg) in ov["hits"]:
                if x0 <= ev.x <= x1 and y0 <= ev.y <= y1:
                    self.ui_sound.play("tab")
                    if act in ("tab", "closetab", "newtab"):
                        {"tab": lambda: self.browser_switch(arg), "closetab": lambda: self.browser_close_tab(arg),
                         "newtab": lambda: self.browser_new_tab()}[act]()
                        return
                    {"back": lambda: self._browser_send("back"), "forward": lambda: self._browser_send("forward"),
                     "reload": lambda: self._browser_send("reload") or self.browser_go((self.browser or {}).get("url", "")),
                     "home": lambda: self.browser_go(self._hub_url("/home")),
                     "star": self._toggle_bookmark, "full": self.browser_fullscreen,
                     "window": lambda: self.emb_layout("browser"),
                     "close": lambda: (self.close_browser(), self.close_overlay())}[act]()
                    self._draw_browser_bar()
                    return
        c.bind("<Button-1>", click)
        c.bind("<Configure>", lambda e: (self._draw_browser_bar(), self._position_browser()))

        def on_close():
            if self.browser and not self._quitting:
                self.browser_set_visible(False)        # keep the page alive; `browse` brings it back
        ov["on_close"] = on_close
        self._draw_browser_bar()

    def _draw_browser_bar(self):
        ov = self.overlay
        if not ov or ov.get("kind") != "browser":
            return
        c, P, br = ov["widget"], self.P, self.browser
        c.delete("all")
        W = max(c.winfo_width(), 600)
        own = self._own_active()
        TH, H = self.TAB_H, self.TAB_H if own else self.BAR_H
        c.create_rectangle(0, 0, W, H, fill=P["bar"], outline="")
        ov["hits"] = []
        # tab strip
        tabs = (br or {}).get("tabs", [])
        n = max(1, len(tabs))
        tw = max(90, min(220, (W - 70 - 80 * own) / n))
        x = 8
        for t in tabs:
            on = br and t["id"] == br["active"]
            title = t["page_title"] or re.sub(r"^https?://(www\.)?", "", t["url"]).split("/")[0] or "new tab"
            if t["url"].startswith("http://127.0.0.1"):
                title = {"/yt": "YouTube", "/library": "Library", "/home": "home", "/games": "Games"}.get(urllib.parse.urlparse(t["url"]).path, title)
            c.create_rectangle(x, 4, x + tw - 4, TH, fill=P["bg"] if on else mix_color(P["bar"], P["bg"], 0.5),
                               outline=P["fg"] if on else P["dim"])
            maxc = max(4, int((tw - 40) / max(self.f_small.measure("0"), 1)))
            c.create_text(x + 10, (4 + TH) / 2, anchor="w", font=self.f_small, fill=P["fg"] if on else P["dim"],
                          text=title[:maxc] + ("…" if len(title) > maxc else ""))
            c.create_text(x + tw - 16, (4 + TH) / 2, text="✕", font=self.f_small, fill=P["dim"])
            ov["hits"].append((x + tw - 28, 4, x + tw - 4, TH, ("closetab", t["id"])))
            ov["hits"].append((x, 4, x + tw - 28, TH, ("tab", t["id"])))
            x += tw
        c.create_rectangle(x + 2, 6, x + 30, TH - 2, outline=P["dim"], fill=P["bar"])
        c.create_text(x + 16, (4 + TH) / 2, text="+", font=self.f_main, fill=P["fg"])
        ov["hits"].append((x + 2, 6, x + 30, TH - 2, ("newtab", None)))
        c.create_line(0, TH, W, TH, fill=P["fg"])
        if own:
            ov["entry_id"] = None
            right = W - 12
            for act, glyph in (("full", "⛶"), ("window", "⧉")):
                c.create_text(right - 15, (4 + TH) / 2, text=glyph, font=self.f_main, fill=P["fg"])
                ov["hits"].append((right - 30, 4, right, TH, (act, None)))
                right -= 36
            if not br["hwnd"]:
                c.create_text(W / 2, H + 40, text=f"opening {br['page_title']}…", font=self.f_small, fill=P["dim"])
            return
        # navigation row
        y0, y1 = TH + 8, H - 8
        c.create_line(0, H - 1, W, H - 1, fill=P["dim"])
        x = 12
        can_nav = bool(br) and br["backend"] == "webview"
        for act, glyph in (("back", "◀"), ("forward", "▶"), ("reload", "↻"), ("home", "⌂")):
            on = can_nav or act in ("reload", "home")
            c.create_rectangle(x, y0, x + 30, y1, outline=P["dim"] if on else P["bar"], fill=P["bar"])
            c.create_text(x + 15, (y0 + y1) / 2, text=glyph, font=self.f_main, fill=P["fg"] if on else P["dim"])
            if on:
                ov["hits"].append((x, y0, x + 30, y1, (act, None)))
            x += 36
        right = W - 12
        for act, glyph in (("close", "✕"), ("full", "⛶"), ("window", "⧉"), ("star", "★" if self._is_bookmarked() else "☆")):
            c.create_rectangle(right - 30, y0, right, y1, outline=P["dim"], fill=P["bar"])
            c.create_text(right - 15, (y0 + y1) / 2, text=glyph, font=self.f_main, fill=P["fg"])
            ov["hits"].append((right - 30, y0, right, y1, (act, None)))
            right -= 36
        ent = ov["entry"]
        width = max(120, right - x - 10)
        if ov["entry_id"] is not None:
            c.delete(ov["entry_id"])
        ov["entry_id"] = c.create_window(x + 4, (y0 + y1) / 2, window=ent, anchor="w", width=width, height=y1 - y0)
        if br and self.root.focus_get() is not ent:
            shown = br["url"]
            if shown.startswith("http://127.0.0.1"):
                shown = "arch://" + urllib.parse.urlparse(shown).path.strip("/")
            ent.delete(0, "end")
            ent.insert(0, shown)
        c.create_text(W / 2, H + 40, text=(br["page_title"] if br and br.get("page_title") else "loading…"),
                      font=self.f_small, fill=P["dim"])

    def _is_bookmarked(self):
        br = self.browser
        return bool(br) and any(b["url"] == br["url"] for b in self.cfg.get("browser_bookmarks", []))

    def _toggle_bookmark(self):
        br = self.browser
        if not br or br["url"].startswith("http://127.0.0.1"):
            return
        bms = self.cfg.setdefault("browser_bookmarks", [])
        if self._is_bookmarked():
            self.cfg["browser_bookmarks"] = [b for b in bms if b["url"] != br["url"]]
            self.toast("Bookmark removed", br.get("page_title") or br["url"], "☆")
        else:
            bms.append({"url": br["url"], "title": br.get("page_title") or br["url"]})
            self.toast("Bookmarked", br.get("page_title") or br["url"], "★")
        self.save()

    @command("browse", "a web browser inside ARCH",
             "browse [address or search] | new [address] | tabs | tab <n> | closetab [n] | size fit|full|window | bookmarks | history | engine google|ddg|bing | use mine|arch | close",
             group="Web", aliases=("web", "www", "browser"),
             complete=lambda a, h: ["new", "tabs", "tab", "closetab", "size", "bookmarks", "history", "engine", "use", "close"])
    def c_browse(self, arg):
        sub, _, rest = arg.partition(" ")
        if sub == "close":
            self.close_browser()
            if self.overlay and self.overlay.get("kind") == "browser":
                self.close_overlay()
            return
        if sub in ("size", "layout"):
            self._size_cmd("browser", rest)
            return
        if sub == "new":
            self._browser_overlay() if self.browser else None
            self.browser_new_tab(rest or None)
            return
        if sub == "tabs":
            br = self.browser
            if not br:
                self.line("The browser isn't open.", "dim")
                return
            for k, t in enumerate(br["tabs"], 1):
                on = t["id"] == br["active"]
                self.w(f"  {'▸' if on else ' '} {k}  ", "info" if on else "dim")
                self.w(f"{(t['page_title'] or t['url'])[:60]}\n")
            self.line("browse tab <n> switches · ctrl+t new · ctrl+w close · ctrl+tab next", "dim")
            return
        if sub in ("tab", "closetab") and self.browser:
            tabs = self.browser["tabs"]
            if rest.isdigit() and 1 <= int(rest) <= len(tabs):
                tid = tabs[int(rest) - 1]["id"]
            elif sub == "closetab" and not rest:
                tid = None
            else:
                self.line("Usage: browse tab <n> (see browse tabs)", "err")
                return
            if sub == "tab":
                self._browser_overlay()
                self.browser_switch(tid)
            else:
                self.browser_close_tab(tid)
            return
        if sub == "use":
            want, info = rest.strip().lower(), default_browser()
            if want in ("mine", "own", "my browser") and not info:
                self.line("ARCH can't show your default browser inside it. These work: DuckDuckGo, Chrome, Edge, Firefox, Brave, Opera, Vivaldi.", "err")
                return
            if want in ("mine", "own", "my browser", "arch"):
                self.set_web_browser(want != "arch")
            own = self.cfg.get("web_browser") == "own" and info
            self.line(f"Websites open in {info['name']}, inside ARCH." if own else "Websites open in ARCH's own browser.", "good")
            self.line("Switch:  browse use arch" if own else "Use your everyday browser instead:  browse use mine", "dim")
            return
        if sub == "engine":
            if rest.strip() in self.SEARCH_ENGINES:
                self.cfg["search_engine"] = rest.strip()
                self.save()
            self.kv("search", self.cfg.get("search_engine", "google"))
            return
        if sub in ("bookmarks", "history"):
            items = self.cfg.get("browser_bookmarks", []) if sub == "bookmarks" else list(reversed(self.cfg.get("browser_history", [])))[:25]
            if not items:
                self.line("Nothing yet." if sub == "history" else "No bookmarks yet. Press ☆ in the browser.", "dim")
            self.last_results = []
            for k, b in enumerate(items, 1):
                self.w(f"  {k:>2}  ", "dim")
                self.w(f"{(b.get('title') or b['url'])[:60]}\n", "info")
                self.w(f"      {b['url'][:90]}\n", "dim")
                self.last_results.append({"kind": "url", "url": b["url"]})
            if items:
                self.line("go <n> opens one", "dim")
            return
        self.open_browser(arg) if arg else self.open_web()

    @command("library", "your videos and music, with thumbnails", "library [rescan | add <folder> | rm <folder>]",
             group="Web", aliases=("lib",), complete=lambda a, h: ["rescan", "add", "rm"])
    def c_library(self, arg):
        sub, _, rest = arg.partition(" ")
        roots = self.cfg.setdefault("media_roots", [])
        if sub in ("add", "rm") and rest.strip():
            p = expand_path(rest)
            if sub == "add":
                if not os.path.isdir(p):
                    self.line(f"No folder at {p}", "err")
                    return
                if not roots:
                    home = os.path.expanduser("~")
                    roots.extend(os.path.join(home, n) for n in ("Videos", "Music", "Downloads", "Desktop"))
                if p not in roots:
                    roots.append(p)
            else:
                self.cfg["media_roots"] = [r for r in roots if expand_path(r) != p]
            self.save()
            self.lib_cache = None
            self.line(f"{'Added' if sub == 'add' else 'Removed'} {p}.", "good")
            return
        if sub == "rescan":
            self.lib_cache = None
        if self.player_backend():
            self.open_browser(self._hub_url("/library"))
        else:
            lib = self._library(rescan=sub == "rescan")
            self.line(f"{len(lib['items'])} files in {', '.join(lib['roots'])}", "dim")

    def open_youtube_grid(self, q=""):
        if not self.player_backend():
            self.c_yt("status")
            return
        self.open_browser(self._hub_url("/yt", **({"q": q} if q else {})))
