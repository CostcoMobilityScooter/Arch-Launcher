"""ARCH · doctor, backups, crash check, what's new: part of the Arch class (see archlib/main.py)."""


class _DoctorMixin:
    # ══════════════════════════════════════════════════════════════════════════
    # Doctor, backups, crash check, what's new
    # ══════════════════════════════════════════════════════════════════════════

    def _doctor_checks(self):
        """(section, label, status, detail, fix) for every part of ARCH. status: ok / warn / off / bad."""
        out = []

        def add(sec, label, status, detail="", fix=""):
            out.append((sec, label, status, detail, fix))

        def has(mod):
            import importlib.util
            try:
                return importlib.util.find_spec(mod) is not None
            except (ImportError, ValueError):
                return False
        pip = "python -m pip install "
        add("core", "python", "ok" if sys.version_info >= (3, 9) else "warn", sys.version.split()[0],
            "" if sys.version_info >= (3, 9) else "Python 3.9 or newer is recommended")
        add("core", "tk", "ok", f"Tk {getattr(tk, 'TkVersion', '?')}")
        try:
            test = os.path.join(DATA_DIR, ".arch_write_test")
            with open(test, "w") as f:
                f.write("x")
            os.remove(test)
            add("core", "settings file", "ok", CONFIG_PATH)
        except OSError as e:
            add("core", "settings file", "bad", str(e), "move the ARCH folder somewhere you can write to, like Documents")
        if os.path.exists(ERROR_LOG):
            n = sum(1 for ln in open(ERROR_LOG, encoding="utf-8", errors="replace") if ln.startswith("--- "))
            add("core", "error log", "warn" if n else "ok", f"{n} entr{'y' if n == 1 else 'ies'} in arch_errors.log" if n else "empty",
                "send arch_errors.log for a fix" if n else "")
        else:
            add("core", "error log", "ok", "no errors logged")
        add("features", "system stats (psutil)", "ok" if psutil else "bad", "" if psutil else "missing", "" if psutil else pip + "psutil")
        add("features", "global hotkey (keyboard)", "ok" if keyboard and self.hotkey_handle is not None else
            ("warn" if keyboard else "off"), (self.cfg.get("hotkey") or "off") if keyboard else "missing",
            "" if keyboard else pip + "keyboard")
        add("features", "vault (cryptography)", "ok" if Fernet else "off", "" if Fernet else "missing",
            "" if Fernet else pip + "cryptography")
        try:
            from zoneinfo import ZoneInfo
            ZoneInfo("Asia/Tokyo")
            add("features", "world clock (tzdata)", "ok", "")
        except Exception:
            add("features", "world clock (tzdata)", "warn", "time zones missing", pip + "tzdata")
        backend = self.player_backend() if IS_WIN else None
        add("features", "video player & browser", "ok" if backend == "webview" else ("warn" if backend == "edge" else "off"),
            {"webview": "built-in (pywebview)", "edge": "Edge app windows (fewer features)", None: "not available"}[backend],
            "" if backend == "webview" else (pip + "pywebview" if IS_WIN else "Windows only"))
        add("features", "now playing (winrt)", "ok" if self._np_available else ("warn" if has("winrt") or has("winsdk") else "off"),
            "" if self._np_available else "titles won't show", "" if self._np_available else
            pip + "winrt-runtime winrt-Windows.Media.Control winrt-Windows.Foundation")
        add("features", "tray icon (pystray)", "ok" if self.tray else ("off" if not self.cfg.get("tray", True) else "warn"),
            "running" if self.tray else ("turned off" if not self.cfg.get("tray", True) else "not running"),
            "" if self.tray or not self.cfg.get("tray", True) else pip + "pystray pillow")
        add("features", "sound effects", "ok" if self.ui_sound.paths else "warn", f"{len(self.ui_sound.paths)} of {len(SOUNDS)} ready"
            + (f" · {self.sound.failed} couldn't play" if self.sound.failed else ""))
        add("features", "file index (f)", "ok" if self.index_ready else "warn",
            f"{len(self.index):,} files" if self.index_ready else "still building")
        sr = steam_root()
        add("accounts", "Steam", "ok" if sr else "off", sr or "not found", "" if sr else "install Steam to use games/play")
        for label, key, fix in (("YouTube key", "youtube_api_key", "yt key"), ("Gemini key (AI)", "gemini_api_key", "apikey set"),
                                ("Steam Web API key", "steam_api_key", "steam key")):
            add("accounts", label, "ok" if self.cfg.get(key) else "off", "set" if self.cfg.get(key) else "not set",
                "" if self.cfg.get(key) else f"type: {fix}")
        add("accounts", "Discord status", "ok" if self.discord else "off",
            self.discord["status"] if self.discord else "off", "" if self.discord else "type: discord on")
        add("safety", "password lock", "ok" if self.cfg.get("lock_hash") else "off",
            "set" if self.cfg.get("lock_hash") else "no password", "" if self.cfg.get("lock_hash") else "type: lock set")
        last = self._last_backup_time()
        add("safety", "backups", "ok" if last and time.time() - last < 3 * 86400 else "warn",
            f"last {ago(last)}" if last else "none yet", "" if last and time.time() - last < 3 * 86400 else "type: backup")
        if self.plugin_errors:
            add("safety", "plugins", "warn", f"{len(self.plugin_errors)} failed to load", "type: plugins")
        return out

    @command("doctor", "check every part of ARCH and how to fix what's missing", group="Console", aliases=("checkup",))
    def c_doctor(self, arg):
        icons = {"ok": ("✓", "good"), "warn": ("!", "info"), "off": ("·", "dim"), "bad": ("✗", "err")}
        checks = self._doctor_checks()
        section = None
        for sec, label, status, detail, fix in checks:
            if sec != section:
                section = sec
                self.w(f"\n  {sec}\n", "bold")
            sym, tag = icons[status]
            self.w(f"    {sym} ", tag)
            self.w(f"{label:<26}", None if status != "off" else "dim")
            self.w(f"{detail}\n", "dim")
            if fix and status in ("warn", "bad", "off"):
                self.w(f"{'':32}→ {fix}\n", "info" if status != "off" else "dim")
        bad = sum(1 for c_ in checks if c_[2] == "bad")
        warn = sum(1 for c_ in checks if c_[2] == "warn")
        self.w("\n")
        self.line("all good." if not bad and not warn else
                  f"{bad} problem{'s' if bad != 1 else ''}, {warn} thing{'s' if warn != 1 else ''} worth a look. "
                  "· means optional and off.", "good" if not bad and not warn else "info")

    # ── backups ──

    def _backup_dir(self):
        d = os.path.join(os.path.expanduser("~"), "Documents", "ARCH backups")
        if not os.path.isdir(os.path.dirname(d)):
            d = os.path.join(DATA_DIR, "backups")
        return d

    def _backups(self):
        d = self._backup_dir()
        try:
            files = sorted((f for f in os.listdir(d) if f.startswith("arch-backup-") and f.endswith(".json")), reverse=True)
        except OSError:
            files = []
        return [os.path.join(d, f) for f in files]

    def _last_backup_time(self):
        b = self._backups()
        try:
            return os.path.getmtime(b[0]) if b else None
        except OSError:
            return None

    def make_backup(self, auto=False):
        """Copies the whole settings file (notes, todos, vault, stats, everything) with a timestamp."""
        self.save()
        d = self._backup_dir()
        os.makedirs(d, exist_ok=True)
        path = os.path.join(d, f"arch-backup-{dt.datetime.now():%Y-%m-%d-%H%M%S}{'-auto' if auto else ''}.json")
        data = dict(self.cfg)
        data["_backup"] = {"version": VERSION, "made": dt.datetime.now().isoformat(timespec="seconds"), "auto": auto}
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1, ensure_ascii=False)
        os.replace(tmp, path)
        autos = [b for b in self._backups() if b.endswith("-auto.json")]
        for old in autos[7:]:                          # keep the last 7 automatic ones
            try:
                os.remove(old)
            except OSError:
                pass
        return path

    def _auto_backup(self):
        last = self._last_backup_time()
        if last is None or time.time() - last > 86400:
            try:
                self.make_backup(auto=True)
            except Exception:
                self._log_error()

    @command("backup", "save everything (notes, todos, vault, settings) to a backup file", "backup | backup list",
             group="Console", complete=lambda a, h: ["list"])
    def c_backup(self, arg):
        if arg.strip() == "list":
            return self.c_restore("")
        try:
            path = self.make_backup()
        except OSError as e:
            self.line(f"Couldn't save a backup: {e}", "err")
            return
        self.line(f"Saved: {path}", "good")
        self.line("Automatic backups are made daily too (the last 7 are kept). restore brings one back.", "dim")

    @command("restore", "bring back a backup", "restore | restore <n>", group="Console")
    def c_restore(self, arg):
        backups = self._backups()
        if not arg.strip().isdigit():
            if not backups:
                self.line("No backups yet. Type backup to make one.", "dim")
                return
            for k, b in enumerate(backups[:15], 1):
                when = dt.datetime.fromtimestamp(os.path.getmtime(b)).strftime("%a %d %b %Y  %H:%M")
                self.w(f"  {k:>2}  ", "dim")
                self.w(f"{when}", "info")
                self.w(f"   {'automatic' if b.endswith('-auto.json') else 'manual'} · {fmt_bytes(os.path.getsize(b))}\n", "dim")
            self.line("restore <n> brings one back (ARCH restarts)", "dim")
            return
        i = int(arg) - 1
        if not 0 <= i < len(backups):
            self.line("No backup with that number. Type restore to see them.", "err")
            return
        path = backups[i]
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                raise ValueError("not an ARCH backup")
        except (OSError, ValueError) as e:
            self.line(f"That backup can't be read: {e}", "err")
            return

        def go():
            try:
                self.make_backup(auto=True)            # a safety copy of what you have now
            except Exception:
                pass
            data.pop("_backup", None)
            save_config(data)
            self.cfg.clear()
            self.cfg.update(data)
            self.line("Restored. Restarting ARCH…", "good")
            self.root.after(800, self.restart)
        when = dt.datetime.fromtimestamp(os.path.getmtime(path)).strftime("%d %b %Y %H:%M")
        self.confirm(f"Replace your current settings with the backup from {when}?", go)

    # ── crash check + what's new ──

    RUN_MARKER = os.path.join(DATA_DIR, ".arch_running")

    def _check_last_run(self):
        crashed = os.path.exists(self.RUN_MARKER)
        try:
            with open(self.RUN_MARKER, "w") as f:
                f.write(str(os.getpid()))
        except OSError:
            pass
        if crashed:
            self.event("ARCH didn't close properly last time", "info")
            self.line("ARCH didn't close properly last time. If something's off, type doctor.", "info")
        seen = self.cfg.get("seen_version")
        if seen and seen != VERSION:
            self.toast(f"Updated to ARCH {VERSION}", "type whatsnew to see what changed", "↑")
        self.cfg["seen_version"] = VERSION

    WHATS_NEW = [
        "shell mode has real window controls: alt+tab with live previews, win+arrows and dragging to an edge to snap, win for Start",
        "app icons in the strip at the bottom, and right-click a window there to snap, maximize or close it",
        "your own browser works inside ARCH, with your logins and bookmarks: browse use mine",
        "shell mode works like a real desktop: ARCH stays behind your apps, minimized windows hide, background apps have a list",
        "shell off brings Explorer back and makes ARCH a normal app right away · sound, display and startup settings open in shell mode",
        "a plain new lock screen: just a terminal asking for your password · lock after 10 locks ARCH when you're away",
        "ARCH opens on the home screen now · boot console starts it on the command line instead",
        "ARCH updates itself: new versions download quietly and install the next time ARCH starts · update auto off stops it",
        "a new old logo: a beige 80s computer",
        "ARCH is quiet now: a keyboard click when you type, an old computer chime at startup, a low error sound, and nothing else",
        "a pop-up when a Steam friend starts a game you own, even while ARCH is hidden · click it to play (needs: steam key)",
        "ARCH finds Microsoft Store style apps now (Claude and friends), and new installs show up by themselves",
        "playtime stats: ARCH tracks every game from every launcher · stats shows this week, streaks, when you play, your year",
        "free games & deals: free-to-keep games from Epic, Steam, GOG and more, Steam sales, your wishlist on sale · deals",
        "quiet while gaming: pop-ups wait and sounds stop until you close the game, then a recap of the session",
        "games library: screenshots, verify files, playtime per game · play last jumps back into your last game",
        "the music player is rebuilt: album art, a visualizer, shuffle, repeat, up next, artist and album from your files",
        "a theme gallery (type theme): live previews, 8 new themes, your Windows accent colour, day/night switching",
        "a new boot screen with your real CPU and GPU, a loading bar and a ready card · a game-first welcome tour",
        "shell on: ARCH can be your whole desktop instead of Windows Explorer, and starts your startup apps itself",
        "a safety net for shell mode: if ARCH can't start, Explorer comes back by itself",
        "quick settings (F2): Wi-Fi, Bluetooth, volume, mute, brightness and battery in one panel",
        "games is now a real game library: cover art, a big banner for what you played last, favorites and search",
        "a new home screen: clock, continue playing, your recent games and clips, now playing, bookmarks",
        "the library is rebuilt: video previews, albums with cover art, favorites, keyboard controls",
        "the vault is remade: login names are encrypted too, edit right in the vault, a health score, favorites, a generator",
        "Discord shows the game you started from ARCH with its cover art · the Discord app has 6 tidier sections",
        "the Start menu has a games row with real logos · settings has a search box · help lists the commands you use most",
        "vol 40 now sets the exact volume, and plain vol shows it",
        "a new logo, and a new mascot: meet Archie",
        "the phone remote can no longer open files on the PC, only apps",
        "discord is now its own app: a live preview card, plus Status, Custom, Presets, Phrases, Share, Buttons, Post and Setup",
        "write your own status (every field: type, both lines, pictures, timer, party size, buttons) and save presets",
        "reword everything the automatic status says, with {placeholders} like {title} and {channel}",
        "new activities: in a meeting (calendar), taking notes, drawing and more, and a minute of “Just unlocked” for achievements",
        "post to Discord channels: discord post <message> · post snap · post song, and a ↗ discord button on snaps",
        "setup is a guided wizard, and an app ID can be built into ARCH so others skip it",
    ]

    @command("whatsnew", "what changed in this version", group="Console", aliases=("changelog",))
    def c_whatsnew(self, arg):
        self.w(f"  ARCH {VERSION}\n", "bold")
        for item in self.WHATS_NEW:
            self.w("    ▸ ", "info")
            self.w(item + "\n")
