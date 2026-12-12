"""ARCH · phone remote: part of the Arch class (see archlib/main.py)."""


class _RemoteMixin:
    # ══════════════════════════════════════════════════════════════════════════
    # Phone remote
    # ══════════════════════════════════════════════════════════════════════════

    REMOTE_BLOCKED = {"sh", "run", "scripts", "vault", "code", "apikey", "config", "kill", "cron", "macro", "update",
                      "remote", "discord", "exit", "alias", "shell", "quick"}

    def _remote_allowed(self, name, rest):
        if name in self.REMOTE_BLOCKED:
            return False
        if name == "lock" and rest.strip() not in ("", "now"):
            return False
        if name == "wifi" and rest.strip().startswith(("pass", "password", "key")):
            return False
        if name in ("steam", "yt", "ytm") and rest.strip().startswith("key"):
            return False
        if name in ("shutdown", "restart", "signout", "power", "desktop", "autostart"):
            return False
        return True

    def _remote_submit(self, text):
        text = text.strip()[:500]
        if not text:
            return
        if self.locked:
            self.line("ARCH is locked on the PC.", "err")
            return
        if self.prompt_mode:
            pm = self.prompt_mode
            if pm["secret"]:
                self.line("ARCH is waiting for a password. Answer it on the PC.", "err")
                return
            self._end_prompt()
            self.w(f"  {pm['label']}", "dim")
            self.w(f"{text}   · phone\n")
            self._remote_ctx = True
            try:
                pm["cb"](text)
            finally:
                self._remote_ctx = False
            return
        if self.overlay and self.overlay.get("kind") not in ("sticky", "boot"):
            self.close_overlay(_returning=False)
        self._remote_ctx = True
        try:
            self.execute(text, shown=f"{text}   · phone")
        finally:
            self._remote_ctx = False

    def start_remote(self, quiet=False):
        if self.remote:
            self._remote_status()
            return
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        app = self
        state = {"pin": f"{secrets.randbelow(10 ** 6):06d}", "sessions": set(), "fails": 0, "lock_until": 0.0}

        class Handler(BaseHTTPRequestHandler):
            server_version = "ARCH"

            def log_message(self, *a):
                pass

            def _send(self, code, body="{}", ctype="application/json", headers=()):
                data = body.encode() if isinstance(body, str) else body
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Frame-Options", "DENY")
                for k, v in headers:
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(data)

            def _authed(self):
                m = re.search(r"arch_s=([\w-]+)", self.headers.get("Cookie", ""))
                return bool(m) and any(hmac.compare_digest(m.group(1), s) for s in list(state["sessions"]))

            def do_GET(self):
                path, _, qs = self.path.partition("?")
                if path == "/":
                    page = REMOTE_PAGE
                    for k in ("bg", "fg", "dim", "err", "info", "bar"):
                        page = page.replace(f"%{k.upper()}%", app.P[k])
                    self._send(200, page, "text/html; charset=utf-8")
                elif path == "/log":
                    if not self._authed():
                        return self._send(401)
                    try:
                        since = int((urllib.parse.parse_qs(qs).get("since") or ["0"])[0])
                    except ValueError:
                        since = 0
                    log = list(app.remote_log)
                    lines = [l for l in log if l[0] > since] if since else log[-300:]
                    pm = app.prompt_mode
                    keys = list(app.cfg.get("favorites", []))[:6] + ["pomo", "timer 10m", "sys", "lock now", "hide", "clear"]
                    self._send(200, json.dumps({"lines": lines, "prompt": pm["label"] if pm else None,
                                                "ps": app.cfg.get("prompt_text"), "locked": app.locked, "keys": keys}))
                elif path in ("/files", "/file"):
                    if not self._authed():
                        return self._send(401)
                    shared = app._shared_files()
                    if path == "/files":
                        return self._send(200, json.dumps({"files": [{"id": k, "name": os.path.basename(p),
                                                                      "size": os.path.getsize(p)} for k, p in shared.items()]}))
                    fp = shared.get((urllib.parse.parse_qs(qs).get("id") or [""])[0])
                    if not fp:
                        return self._send(404)
                    app.call(app.event, f"phone downloaded {os.path.basename(fp)}", "remote")
                    self._download_name = os.path.basename(fp)
                    serve_file(self, fp)
                else:
                    self._send(404)

            def send_header(self, k, v):
                super().send_header(k, v)
                if k == "Accept-Ranges" and getattr(self, "_download_name", None):   # a real download, with its name
                    super().send_header("Content-Disposition",
                                        "attachment; filename*=UTF-8''" + urllib.parse.quote(self._download_name))
                    self._download_name = None

            def _upload(self):
                if not self._authed():
                    return self._send(401)
                try:
                    n = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    return self._send(411)
                limit = int(app.cfg.get("drop_limit_mb", 4096)) * 1024 * 1024
                if n <= 0 or n > limit:
                    return self._send(413)
                name = urllib.parse.unquote(self.headers.get("X-Filename") or "upload")
                name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", os.path.basename(name)).strip(" .")[:150] or "upload"
                folder = app.drop_dir()
                os.makedirs(folder, exist_ok=True)
                stem, ext = os.path.splitext(name)
                dest, k = os.path.join(folder, name), 2
                while os.path.exists(dest):
                    dest, k = os.path.join(folder, f"{stem} ({k}){ext}"), k + 1
                part, left = dest + ".part", n
                try:
                    with open(part, "wb") as f:
                        while left > 0:
                            chunk = self.rfile.read(min(262144, left))
                            if not chunk:
                                break
                            f.write(chunk)
                            left -= len(chunk)
                    if left:
                        raise OSError("the upload stopped part way")
                    os.replace(part, dest)
                except OSError:
                    try:
                        os.remove(part)
                    except OSError:
                        pass
                    return self._send(500)
                app.call(app._received_file, dest)
                return self._send(200)

            def do_POST(self):
                if self.path == "/upload":
                    return self._upload()
                try:
                    n = int(self.headers.get("Content-Length") or 0)
                    if n > 4096:
                        return self._send(413)
                    body = json.loads(self.rfile.read(n) or b"{}")
                except (ValueError, json.JSONDecodeError):
                    return self._send(400)
                if self.path == "/auth":
                    if time.time() < state["lock_until"]:
                        return self._send(429)
                    if hmac.compare_digest(str(body.get("pin", "")), state["pin"]):
                        tok = secrets.token_urlsafe(24)
                        state["sessions"].add(tok)
                        state["fails"] = 0
                        app.call(app.line, "Phone connected to the remote.", "dim")
                        app.call(app.event, "a phone connected to the remote", "remote")
                        return self._send(200, headers=[("Set-Cookie", f"arch_s={tok}; Path=/; HttpOnly; SameSite=Strict; Max-Age=2592000")])
                    state["fails"] += 1
                    if state["fails"] >= 5:
                        state["lock_until"], state["fails"] = time.time() + 60, 0
                    return self._send(403)
                if self.path == "/cmd":
                    if not self._authed():
                        return self._send(401)
                    app.call(app._remote_submit, str(body.get("text", "")))
                    return self._send(200)
                self._send(404)

        port = int(self.cfg.get("remote_port", 47654))
        try:
            srv = ThreadingHTTPServer(("0.0.0.0", port), Handler)
        except OSError:
            self.line(f"Port {port} is busy. Pick another: remote port <number>", "err")
            return
        srv.daemon_threads = True
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.remote = {"server": srv, "state": state, "port": port}
        self._remote_status(first=True)

    def _remote_status(self, first=False):
        r = self.remote
        if not r:
            self.kv("remote", "off", tag="dim")
            return
        self.w("  open on your phone  ", "dim")
        self.w(f"http://{lan_ip()}:{r['port']}\n", "bold")
        self.w("  pin                 ", "dim")
        self.w(f"{r['state']['pin']}\n", "bold")
        self.line(f"{len(r['state']['sessions'])} phone(s) connected. Your phone must be on the same Wi-Fi.", "dim")
        if first and IS_WIN:
            self.line("If Windows asks about the firewall, allow it on private networks only.", "dim")

    def stop_remote(self):
        r, self.remote = self.remote, None
        if r:
            threading.Thread(target=lambda: (r["server"].shutdown(), r["server"].server_close()), daemon=True).start()
        self.remote_log.clear()

    @command("remote", "control ARCH from your phone's browser", "remote on | off | pin | auto on|off | port <n>",
             group="Connect", complete=lambda a, h: ["on", "off", "pin", "auto", "port"])
    def c_remote(self, arg):
        sub, _, rest = arg.partition(" ")
        if sub == "on":
            self.start_remote()
        elif sub == "off":
            if self.remote:
                self.stop_remote()
                self.line("Remote off. Phones are disconnected.", "good")
            else:
                self.line("The remote isn't on.", "dim")
        elif sub == "pin":
            if not self.remote:
                self.line("Turn it on first: remote on", "err")
                return
            st = self.remote["state"]
            st["pin"], st["sessions"] = f"{secrets.randbelow(10 ** 6):06d}", set()
            self.line("New PIN. Every phone has to sign in again.", "good")
            self._remote_status()
        elif sub == "auto":
            on = rest.strip().lower() in ("on", "true", "1", "yes")
            self.cfg["remote_autostart"] = on
            self.save()
            self.line(f"Remote starts with ARCH: {'on' if on else 'off'}. (New PIN each launch.)", "good")
        elif sub == "port" and rest.strip().isdigit():
            self.cfg["remote_port"] = int(rest)
            self.save()
            self.line(f"Port {rest}. Takes effect next time you run remote on.", "good")
        else:
            self._remote_status()
            self.line("Phones can't run sh, run, scripts, kill, vault, config or other risky commands.", "dim")

    # ── phone ↔ PC files ──

    def drop_dir(self):
        return expand_path(self.cfg.get("drop_dir") or os.path.join(os.path.expanduser("~"), "Downloads", "ARCH drop"))

    def _shared_files(self):
        """Only files you shared with `share` can be downloaded by the phone: {id: path}."""
        out = {}
        for p in self.cfg.get("share_files", []):
            if os.path.isfile(p):
                out[hashlib.md5(p.encode("utf-8", "ignore")).hexdigest()[:12]] = p
        return out

    def _received_file(self, path):
        self.event(f"received {os.path.basename(path)} from your phone", "remote")
        self.toast("From your phone", os.path.basename(path), "⇣")
        self.ui_sound.play("done")
        self.last_results = [path]

    @command("share", "send files to your phone (phone remote → files)", "share <file> | snap | rm <n> | clear | inbox",
             group="Connect", complete=lambda a, h: ["snap", "rm", "clear", "inbox"])
    def c_share(self, arg):
        files = self.cfg.setdefault("share_files", [])
        sub, _, rest = arg.partition(" ")
        if sub == "inbox":
            os.makedirs(self.drop_dir(), exist_ok=True)
            open_target(self.drop_dir())
            return
        if sub == "clear":
            files.clear()
            self.save()
            self.line("Nothing shared now.", "good")
            return
        if sub == "rm" and rest.strip().isdigit() and 1 <= int(rest) <= len(files):
            files.pop(int(rest) - 1)
            self.save()
            self.line("Removed.", "good")
            return
        if sub == "snap":
            snaps = sorted(glob.glob(os.path.join(self.SNAP_DIR, "*.png")), key=os.path.getmtime)
            if not snaps:
                self.line("No snaps yet. snap takes one.", "dim")
                return
            arg = snaps[-1]
        if arg and sub not in ("rm",):
            p = expand_path(arg.strip().strip('"'))
            if not os.path.isfile(p):
                self.line(f"No file at {p}", "err")
                return
            if p not in files:
                files.append(p)
                del files[:-30]
            self.save()
            self.line(f"Shared {os.path.basename(p)}. On your phone: remote → files → FROM PC.", "good")
            if not self.remote:
                self.line("The phone remote is off. remote on starts it.", "dim")
            return
        if not files:
            self.line("Nothing shared. share <file> · share snap (latest screenshot)", "dim")
        for k, p in enumerate(files, 1):
            self.w(f"  {k:>2}  ", "dim")
            self.w(os.path.basename(p), "info" if os.path.isfile(p) else "dim")
            self.w(f"   {fmt_bytes(os.path.getsize(p)) if os.path.isfile(p) else 'missing'}\n", "dim")
        self.kv("from phone", self.drop_dir())
