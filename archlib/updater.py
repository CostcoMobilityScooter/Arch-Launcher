"""ARCH · self-updater: part of the Arch class (see archlib/main.py)."""

UPDATE_EVERY = 6 * 3600                                           # seconds between checks
UPDATE_DIR = os.path.join(DATA_DIR, "updates")                    # a new version waits here for the next start


def swap_in_zip(data, base):
    """Puts a release zip's files over the ones in base. The old files are kept in update_backups, and put back if
    anything goes wrong halfway."""
    import io
    import zipfile
    z = zipfile.ZipFile(io.BytesIO(data))
    entry = next((n for n in z.namelist() if n.endswith("arch.py") and n.count("/") <= 1), None)
    if not entry:
        raise RuntimeError("that zip doesn't look like ARCH")
    prefix = entry[:-len("arch.py")]
    files = {n[len(prefix):]: z.read(n) for n in z.namelist() if n.startswith(prefix) and not n.endswith("/")}
    files = {n: b for n, b in files.items() if not n.startswith(("update_backups/", "browser_data/")) and
             os.path.basename(n) not in ("arch_config.json", "arch_errors.log", "portable.txt")}
    for n, b in files.items():
        if ".." in n.split("/") or ":" in n or "\\" in n or n.startswith("/"):
            raise RuntimeError("that zip has files that belong outside ARCH's folder")
        if n.endswith(".py"):
            compile(b.decode("utf-8"), n, "exec")                 # refuse anything that isn't valid Python
    backup = os.path.join(base, "update_backups", dt.datetime.now().strftime("%Y%m%d-%H%M%S"))
    for n in files:
        cur = os.path.join(base, n)
        if os.path.isfile(cur):
            os.makedirs(os.path.dirname(os.path.join(backup, n)), exist_ok=True)
            shutil.copy2(cur, os.path.join(backup, n))
    done = []
    try:
        for n, b in files.items():
            dest = os.path.join(base, n)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with open(dest + ".tmp", "wb") as f:
                f.write(b)
        for n in files:
            os.replace(os.path.join(base, n) + ".tmp", os.path.join(base, n))
            done.append(n)
    except OSError:
        for n in files:
            try:
                if n in done and os.path.exists(os.path.join(backup, n)):
                    shutil.copy2(os.path.join(backup, n), os.path.join(base, n))
                elif n not in done:
                    os.remove(os.path.join(base, n) + ".tmp")
            except OSError:
                pass
        raise


def staged_update():
    """What's waiting to be installed ({"version", "kind", "name", "sha256"}), or None."""
    try:
        with open(os.path.join(UPDATE_DIR, "ready.json"), encoding="utf-8") as f:
            up = json.load(f)
        return up if all(isinstance(up.get(k), str) for k in ("version", "kind", "name", "sha256")) else None
    except (OSError, ValueError, AttributeError):
        return None


def install_staged_update(cfg):
    """Runs as ARCH starts, before its window. Returns "restart" (files swapped, start again), "installer" (it's running and
    opens ARCH afterwards) or None (carry on starting). Each version is tried once, so a bad one can't keep ARCH from opening."""
    if not os.path.isdir(UPDATE_DIR) or SAFE_MODE or SHELL_MODE:
        return None
    up = staged_update()
    if not up or not cfg.get("update_auto", True) or version_tuple(up["version"]) <= version_tuple(VERSION) \
            or cfg.get("update_tried") == up["version"]:
        shutil.rmtree(UPDATE_DIR, ignore_errors=True)             # used already, or not wanted any more
        return None
    try:
        cfg["update_tried"] = up["version"]
        save_config(cfg)
        path = os.path.join(UPDATE_DIR, os.path.basename(up["name"]))
        with open(path, "rb") as f:
            data = f.read()
        os.remove(os.path.join(UPDATE_DIR, "ready.json"))
        if hashlib.sha256(data).hexdigest() != up["sha256"]:
            raise RuntimeError("the downloaded update changed on disk, so it wasn't installed")
        if up["kind"] == "setup":
            subprocess.Popen([path, "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS"], close_fds=True)
            return "installer"
        swap_in_zip(data, BASE_DIR)
        shutil.rmtree(UPDATE_DIR, ignore_errors=True)
        return "restart"
    except Exception:
        try:
            with open(ERROR_LOG, "a", encoding="utf-8") as f:
                f.write(f"--- {dt.datetime.now().isoformat()} (update)\n{traceback.format_exc()}\n")
        except OSError:
            pass
        return None


class _UpdaterMixin:
    # ══════════════════════════════════════════════════════════════════════════
    # Self-updater
    # ══════════════════════════════════════════════════════════════════════════

    def _http_get(self, url, timeout=20, accept=None):
        headers = {"User-Agent": f"ARCH/{VERSION}"}
        if accept:
            headers["Accept"] = accept
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=timeout) as r:
            return r.read()

    def _latest_release(self):
        """The newest GitHub release: (version, {"setup", "zip", "sums", "notes"}) or None if there are none."""
        repo = self.cfg.get("update_repo")
        try:
            rel = json.loads(self._http_get(f"https://api.github.com/repos/{repo}/releases/latest", timeout=15,
                                            accept="application/vnd.github+json"))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            raise
        assets = {a["name"]: {"url": a["browser_download_url"], "size": a.get("size", 0)} for a in rel.get("assets", [])}
        pick = lambda pat: next((dict(v, name=k) for k, v in assets.items() if re.fullmatch(pat, k, re.I)), None)
        ver = re.sub(r"^[vV]", "", rel.get("tag_name", "0"))
        return ver, {"kind": "release", "setup": pick(r"ARCH-Setup-.*\.exe"), "zip": pick(r"ARCH-[\d.]+\.zip"),
                     "sums": pick(r"SHA256SUMS(\.txt)?"), "notes": (rel.get("body") or "").strip()}

    def _remote_version(self):
        if not getattr(sys, "frozen", False):
            rel = self._latest_release()
            if rel:
                return rel
        """(version, payload) where payload is source text (script) or an exe URL (frozen)."""
        repo = self.cfg.get("update_repo", "")
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
            raise ValueError("set your repo first: update repo <owner>/<name>")
        if getattr(sys, "frozen", False):
            try:
                rel = json.loads(self._http_get(f"https://api.github.com/repos/{repo}/releases/latest",
                                                accept="application/vnd.github+json"))
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    raise RuntimeError("no GitHub release found. Publish one with ARCH.exe attached.") from None
                raise
            exe = next((a["browser_download_url"] for a in rel.get("assets", []) if a["name"].lower() == "arch.exe"), None)
            if not exe:
                raise RuntimeError("new versions come as an installer now. Get it from github.com/" + repo + "/releases")
            return rel.get("tag_name", "0"), exe
        branch = self.cfg.get("update_branch", "main")
        raw = f"https://raw.githubusercontent.com/{repo}/{branch}/"
        entry = self._http_get(raw + "arch.py").decode("utf-8")
        m = re.search(r"^PARTS\s*=\s*\(([^)]*)\)", entry, re.M)
        if not m:                                       # an old single-file ARCH
            v = re.search(r'^VERSION\s*=\s*"([^"]+)"', entry, re.M)
            return (v.group(1) if v else "0"), {"entry": entry, "parts": [], "raw": raw}
        parts = re.findall(r'"([\w.]+\.py)"', m.group(1))
        base = self._http_get(raw + "archlib/" + parts[0]).decode("utf-8")
        v = re.search(r'^VERSION\s*=\s*"([^"]+)"', base, re.M)
        return (v.group(1) if v else "0"), {"entry": entry, "parts": parts, "raw": raw, "first": base}

    @command("update", "get the newest ARCH (from your GitHub releases)", "update [check | auto on|off | repo <owner/name>]", group="Connect",
             complete=lambda a, h: ["on", "off"] if h == "auto" else ["check", "auto", "repo"])
    def c_update(self, arg):
        if arg.startswith("repo"):
            repo = arg[4:].strip()
            if repo:
                self.cfg["update_repo"] = repo
                self.save()
            self.kv("repo", self.cfg.get("update_repo"))
            return

        if arg.split()[:1] == ["auto"]:
            want = arg[4:].strip().lower()
            if want in ("on", "off"):
                self.cfg["update_auto"] = want == "on"
                if want == "on":
                    self.cfg["update_check"] = True
                self.save()
            on = self.cfg.get("update_auto", True) and self.cfg.get("update_check", True)
            self.kv("auto", "on: new versions download by themselves and install the next time ARCH starts" if on
                    else "off: type update when you want a new version")
            return

        if not self.cfg.get("update_repo"):
            self.line("Updates aren't set up yet. ARCH looks for new versions on GitHub; PUBLISHING.txt explains it.", "dim")
            return

        def work():
            try:
                ver, payload = self._remote_version()
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    self.plinel(f"No ARCH found at github.com/{self.cfg['update_repo']} yet. Publish a release there "
                                "(see PUBLISHING.txt) or set it: update repo <you>/<repo>", "dim")
                    return
                raise
            self.cfg["last_update_check"] = time.time()
            if version_tuple(ver) <= version_tuple(VERSION):
                self.plinel(f"You're up to date ({VERSION}).", "good")
                return
            if arg == "check":
                self.plinel(f"ARCH {ver} is available. Type update to install it.", "bold")
                if isinstance(payload, dict) and payload.get("notes"):
                    for ln in payload["notes"].splitlines()[:8]:
                        self.post(f"  {ln}\n", "dim")
                return
            self.call(self.confirm, f"Update ARCH {VERSION} → {ver} and restart?",
                      lambda: self.job("update", lambda: self._install_safely(ver, payload)))
        self.job("update", work)

    def _install_safely(self, ver, payload):
        """A refused or broken download is explained, not logged as a crash."""
        try:
            self._install_update(ver, payload)
        except (RuntimeError, SyntaxError, ValueError) as e:
            self.plinel(f"Update stopped: {e}. Your current ARCH is untouched.", "err")

    def _verify(self, data, name, sums):
        """Checks a download against the release's SHA256SUMS, when it has one."""
        if not sums:
            return "unchecked"
        listing = self._http_get(sums["url"], timeout=30).decode("utf-8", "replace")
        want = next((ln.split()[0].lower() for ln in listing.splitlines() if ln.strip().endswith(name)), None)
        if not want:
            return "unchecked"
        if hashlib.sha256(data).hexdigest() != want:
            raise RuntimeError(f"{name} doesn't match its published fingerprint, so it wasn't installed")
        return "verified"

    def _install_release(self, ver, rel):
        installed = os.path.exists(os.path.join(BASE_DIR, "unins000.exe"))
        if installed and rel.get("setup"):
            data = self._http_get(rel["setup"]["url"], timeout=600)
            if len(data) < 1_000_000:
                raise RuntimeError("the installer download looks incomplete")
            check = self._verify(data, rel["setup"]["name"], rel.get("sums"))
            path = os.path.join(tempfile.gettempdir(), rel["setup"]["name"])
            with open(path, "wb") as f:
                f.write(data)
            self.plinel(f"Downloaded ARCH {ver} ({check}). Closing to install; it reopens by itself.", "good")

            def go():
                subprocess.Popen([path, "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS"], close_fds=True)
                self.quit(animate=False)
            self.call(lambda: self.root.after(1200, go))
            return
        if not rel.get("zip"):
            raise RuntimeError("that release has no ARCH files attached")
        data = self._http_get(rel["zip"]["url"], timeout=600)
        check = self._verify(data, rel["zip"]["name"], rel.get("sums"))
        swap_in_zip(data, BASE_DIR)
        self.plinel(f"Updated to ARCH {ver} ({check}). Restarting…", "good")
        self.call(lambda: self.root.after(900, self.restart))

    def _install_update(self, ver, payload):
        if isinstance(payload, dict) and payload.get("kind") == "release":
            return self._install_release(ver, payload)
        if getattr(sys, "frozen", False):
            exe = sys.executable
            new, old = exe + ".new", exe + ".old"
            with open(new, "wb") as f:
                f.write(self._http_get(payload, timeout=120))
            if os.path.getsize(new) < 1_000_000:
                os.remove(new)
                raise RuntimeError("the download looks incomplete")
            try:
                os.remove(old)
            except OSError:
                pass
            os.replace(exe, old)  # Windows allows renaming a running exe, not deleting it
            os.replace(new, exe)
        else:
            # fetch every file first, check they're all valid Python, then swap them in together
            files = {"arch.py": payload["entry"]}
            for i, name in enumerate(payload["parts"]):
                files["archlib/" + name] = payload["first"] if i == 0 else \
                    self._http_get(payload["raw"] + "archlib/" + name).decode("utf-8")
            for name, src in files.items():
                compile(src, name, "exec")             # refuse anything that isn't valid Python
            if not any("class Arch" in src for src in files.values()):
                raise RuntimeError("that doesn't look like ARCH")
            home = os.path.dirname(os.path.abspath(__file__))
            stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
            backup = os.path.join(home, "update_backups", stamp)
            os.makedirs(os.path.join(backup, "archlib"), exist_ok=True)
            for name in files:
                cur = os.path.join(home, name)
                if os.path.exists(cur):
                    shutil.copy2(cur, os.path.join(backup, name))
            for name, src in files.items():
                dest = os.path.join(home, name)
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                with open(dest + ".tmp", "w", encoding="utf-8", newline="") as f:
                    f.write(src)
            for name in files:
                dest = os.path.join(home, name)
                os.replace(dest + ".tmp", dest)
        self.plinel(f"Installed {ver}. Restarting…", "good")
        self.call(lambda: self.root.after(800, self.restart))

    def restart(self):
        frozen = getattr(sys, "frozen", False)
        args = [sys.executable] if frozen else [sys.executable, os.path.abspath(__file__)]
        if SHELL_MODE:
            args.append("--shell")                        # still the desktop after restarting
        if self.listener:
            try:
                self.listener.close()  # free the single-instance port for the new copy
            except OSError:
                pass
        flags = 0x00000008 | 0x00000200 if IS_WIN else 0  # detached, own process group
        subprocess.Popen(args, cwd=BASE_DIR, close_fds=True, creationflags=flags)
        self.quit(animate=False)

    def _cleanup_old_exe(self):
        if getattr(sys, "frozen", False):
            try:
                os.remove(sys.executable + ".old")
            except OSError:
                pass

    def _background_update_check(self):
        if SAFE_MODE or not self.cfg.get("update_repo"):
            return

        def work():
            try:
                ver, rel = self._remote_version()
                if version_tuple(ver) <= version_tuple(VERSION) or getattr(self, "_update_told", None) == ver:
                    return
                ready = self._stage_update(ver, rel)
                self._update_told = ver
                if ready:
                    self.call(self.line, f"ARCH {ver} is ready and installs the next time ARCH starts. "
                                         "Type update to do it now.", "bold")
                    self.call(self.event, f"ARCH {ver} installs at next start", "update")
                else:
                    self.call(self.line, f"ARCH {ver} is out. Type update to install it.", "bold")
                    self.call(self.event, f"ARCH {ver} is available", "update")
            except Exception:
                pass                                              # offline or a bad download: the next check tries again
        self.cfg["last_update_check"] = time.time()
        self.save()
        threading.Thread(target=work, daemon=True).start()

    def _stage_update(self, ver, rel):
        """Downloads a new version for the next start. False when this copy can't or shouldn't install it by itself."""
        if (not self.cfg.get("update_auto", True) or SHELL_MODE or not isinstance(rel, dict) or rel.get("kind") != "release"
                or self.cfg.get("update_tried") == ver):
            return False
        kind = "setup" if os.path.exists(os.path.join(BASE_DIR, "unins000.exe")) else "zip"
        asset = rel.get(kind)
        if not asset or not rel.get("sums"):
            return False
        old = staged_update()
        if old and old["version"] == ver:
            return True
        data = self._http_get(asset["url"], timeout=600)
        if self._verify(data, asset["name"], rel["sums"]) != "verified":
            return False                                          # nobody is watching, so only a checked file will do
        shutil.rmtree(UPDATE_DIR, ignore_errors=True)
        os.makedirs(UPDATE_DIR, exist_ok=True)
        with open(os.path.join(UPDATE_DIR, asset["name"]), "wb") as f:
            f.write(data)
        tmp = os.path.join(UPDATE_DIR, "ready.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"version": ver, "kind": kind, "name": asset["name"], "sha256": hashlib.sha256(data).hexdigest()}, f)
        os.replace(tmp, os.path.join(UPDATE_DIR, "ready.json"))   # last, so a half-written download is never used
        return True
