"""ARCH · files & system: part of the Arch class (see archlib/main.py)."""


class _FilesSystemMixin:
    # ══════════════════════════════════════════════════════════════════════════
    # Files & system
    # ══════════════════════════════════════════════════════════════════════════

    def build_index(self, announce=False):
        if self.index_building:
            return
        self.index_building = True
        roots = [expand_path(r) for r in self.cfg.get("index_roots") or []] or user_folders()

        def work():
            t0 = time.time()
            try:
                idx = FileIndex.build(roots)
            except Exception:
                idx = FileIndex()
                self._log_error()
            self.call(self._index_done, idx, roots, time.time() - t0, announce)
        threading.Thread(target=work, daemon=True).start()

    def _index_done(self, idx, roots, secs, announce):
        self.index, self.index_ready, self.index_building, self.index_time = idx, True, False, time.time()
        self.index_roots_used = roots
        if announce:
            self.line(f"Indexed {len(idx):,} files and folders in {secs:.1f}s.", "good")
        self.trim_memory()

    def _set_results(self, paths):
        self.last_results = paths

    def _reveal(self, path):
        if IS_WIN:
            subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
        else:
            open_target(os.path.dirname(path))

    @command("f", "instant file search by name", "f <words>", group="Files")
    def c_f(self, arg):
        if not arg:
            self.line("Usage: f <words>   e.g. f tax 2025 pdf", "err")
            return
        if not self.index_ready:
            self.build_index()
            self.line("Still indexing your folders. Try again in a few seconds.", "dim")
            return
        top = self.index.search(arg.split(), 25)
        if not top:
            self.line(f"Nothing named like {arg} in your folders.", "dim")
            self.line(f"Search everywhere instead (slower): find {arg} in C:\\" if IS_WIN else f"find {arg} in /", "dim")
            return
        self.last_results = [p for p, _ in top]
        home = os.path.expanduser("~")
        for i, (p, isdir) in enumerate(top, 1):
            parent = os.path.dirname(p).replace(home, "~", 1)
            self.w(f"  {i:>2}  ", "dim")
            self.w(os.path.basename(p) + (os.sep if isdir else ""), "info")
            self.w(f"   {parent}\n", "dim")
        self.line("go <n> opens it, go <n> folder shows it in Explorer", "dim")

    @command("go", "open a numbered result (f, big, games, yt)", "go <n> [folder|browser]", group="Files")
    def c_go(self, arg):
        parts = arg.split()
        if not parts or not parts[0].isdigit():
            self.line("Usage: go <n>  (after f or big)", "err")
            return
        i = int(parts[0]) - 1
        if not 0 <= i < len(self.last_results):
            self.line("No result with that number. Run f <words> first.", "err")
            return
        path = self.last_results[i]
        if isinstance(path, dict):
            if path.get("kind") == "yt":
                if len(parts) > 1 and parts[1] in ("browser", "web"):
                    site = "https://music.youtube.com/watch?v=" if path.get("music") else "https://www.youtube.com/watch?v="
                    self.open_url(site + path["id"])
                else:
                    self.play_video(path)
            elif path.get("kind") in ("steam", "game"):
                self.launch_any_game(path.get("game") or path)
            elif path.get("kind") == "url":
                self.open_url(path["url"])
            elif path.get("kind") == "win":
                try:
                    focus_window(path["hwnd"])
                    self.ui_sound.play("show")
                except Exception:
                    self.line("That window is gone.", "err")
            return
        if not os.path.exists(path):
            self.line("That file isn't there anymore.", "err")
            return
        if len(parts) > 1 and parts[1] in ("folder", "dir", "show"):
            self._reveal(path)
            self.line(f"showing {os.path.basename(path)}", "good")
        elif os.path.splitext(path)[1].lower() in self.MEDIA_EXT and self.player_backend():
            self.open_file(path)
        else:
            self.launch(os.path.basename(path), path)

    @command("index", "the folders f searches", "index [rebuild | add <folder> | rm <folder>]", group="Files",
             complete=lambda a, h: ["rebuild", "add", "rm"])
    def c_index(self, arg):
        roots = self.cfg.setdefault("index_roots", [])
        sub, _, path = arg.partition(" ")
        if sub == "rebuild":
            self.build_index(announce=True)
            self.line("Rebuilding the index…", "dim")
        elif sub == "add" and path:
            p = expand_path(path)
            if not os.path.isdir(p):
                self.line(f"Not a folder: {p}", "err")
                return
            if not roots:
                roots.extend(user_folders())
            if p not in roots:
                roots.append(p)
            self.save()
            self.build_index(announce=True)
        elif sub == "rm" and path:
            p = expand_path(path)
            if not roots:
                roots.extend(user_folders())
            if p in roots:
                roots.remove(p)
                self.save()
                self.build_index(announce=True)
            else:
                self.line("That folder isn't in the index.", "err")
        else:
            state = f"{len(self.index):,} items" if self.index_ready else "building…"
            self.kv("index", state)
            for r in roots or user_folders():
                self.line(r, "dim")

    @command("big", "biggest things inside a folder", "big [path]", group="Files", aliases=("hogs",))
    def c_big(self, arg):
        root = expand_path(arg or "~")
        if not os.path.isdir(root):
            self.line(f"No folder at {root}", "err")
            return

        def work():
            self.plinel(f"measuring {root}  (Ctrl+C to stop)", "dim")
            sizes = []
            try:
                entries = list(os.scandir(root))
            except OSError as e:
                self.plinel(f"Can't read it: {e.strerror}", "err")
                return
            for e in entries:
                if self.cancel.is_set():
                    self.plinel("stopped, showing what was measured", "dim")
                    break
                try:
                    if e.is_dir(follow_symlinks=False):
                        total = 0
                        for d, _, files in os.walk(e.path):
                            if self.cancel.is_set():
                                break
                            for f in files:
                                try:
                                    total += os.lstat(os.path.join(d, f)).st_size
                                except OSError:
                                    pass
                        sizes.append((total, e.path, True))
                    else:
                        sizes.append((e.stat(follow_symlinks=False).st_size, e.path, False))
                except OSError:
                    continue
            sizes.sort(reverse=True)
            top = sizes[:20]
            peak = top[0][0] if top and top[0][0] else 1
            for i, (sz, p, isdir) in enumerate(top, 1):
                self.post(f"  {i:>2}  {fmt_bytes(sz):>9}  ", "dim")
                self.post("█" * max(1, int(sz / peak * 28)) + " " * (29 - max(1, int(sz / peak * 28))), "info")
                self.post(os.path.basename(p) + (os.sep if isdir else "") + "\n")
            self.plinel(f"total {fmt_bytes(sum(s for s, _, _ in sizes))}.  go <n> opens one, big <path> drills in", "dim")
            self.call(self._set_results, [p for _, p, _ in top])
        self.job("big", work)

    @command("tidy", "sort a messy folder into Images, Documents, Installers…", "tidy [folder] | tidy undo",
             group="Files", complete=lambda a, h: ["undo"])
    def c_tidy(self, arg):
        if arg == "undo":
            moves = self.cfg.get("tidy_last") or []
            if not moves:
                self.line("Nothing to undo.", "dim")
                return

            def undo():
                back = 0
                for dest, src in reversed(moves):
                    if os.path.exists(dest) and not os.path.exists(src):
                        try:
                            shutil.move(dest, src)
                            back += 1
                        except OSError:
                            pass
                for d in {os.path.dirname(dest) for dest, _ in moves}:
                    try:
                        os.rmdir(d)  # only removes folders tidy left empty
                    except OSError:
                        pass
                self.cfg["tidy_last"] = []
                self.save()
                self.line(f"Put {back} files back.", "good")
            self.confirm(f"Move {len(moves)} files back where they were?", undo)
            return
        folder = expand_path(arg) if arg else downloads_dir()
        if not os.path.isdir(folder):
            self.line(f"No folder at {folder}", "err")
            return
        plan, left, now = [], 0, time.time()
        for e in os.scandir(folder):
            try:
                if not e.is_file(follow_symlinks=False) or e.name.startswith(("~$", ".")):
                    continue
                ext = os.path.splitext(e.name)[1].lower()
                if ext in TIDY_SKIP or now - e.stat().st_mtime < 60:  # skip files still downloading
                    continue
            except OSError:
                continue
            group = next((g for g, exts in TIDY_GROUPS.items() if ext in exts), None)
            if group:
                plan.append((e.path, group))
            else:
                left += 1
        if not plan:
            self.line(f"{folder} is already tidy.", "good")
            return
        counts = {}
        for _, g in plan:
            counts[g] = counts.get(g, 0) + 1
        self.line(folder, "dim")
        for g, n in sorted(counts.items(), key=lambda x: -x[1]):
            self.w(f"  {n:>5} → ", "dim")
            self.w(f"{g}{os.sep}\n", "info")
        if left:
            self.line(f"{left} file{'s' if left != 1 else ''} with other types stay{'s' if left == 1 else ''} where {'they are' if left != 1 else 'it is'}.", "dim")
        self.confirm(f"Move {len(plan)} files?", lambda: self.job("tidy", lambda: self._do_tidy(folder, plan)))

    def _do_tidy(self, folder, plan):
        moved = []
        for src, group in plan:
            if self.cancel.is_set():
                self.plinel("stopped partway", "dim")
                break
            dest_dir = os.path.join(folder, group)
            try:
                os.makedirs(dest_dir, exist_ok=True)
                dest = unique_path(os.path.join(dest_dir, os.path.basename(src)))
                shutil.move(src, dest)
                moved.append([dest, src])
            except OSError as e:
                self.plinel(f"skipped {os.path.basename(src)}: {e.strerror}", "err")
        self.call(self._tidy_done, moved)

    def _tidy_done(self, moved):
        self.cfg["tidy_last"] = moved
        self.save()
        self.line(f"Moved {len(moved)} files. Changed your mind? tidy undo", "good")

    @command("startup", "apps that launch when your PC starts", "startup [settings]", group="System",
             complete=lambda a, h: ["settings"])
    def c_startup(self, arg):
        if arg in ("settings", "open"):
            open_target("ms-settings:startupapps" if IS_WIN else os.path.expanduser("~/.config/autostart"))
            return
        if not IS_WIN:
            files = glob.glob(os.path.expanduser("~/.config/autostart/*.desktop"))
            self._columns([os.path.basename(f)[:-8] for f in files]) if files else self.line("Nothing in ~/.config/autostart.", "dim")
            return
        items = [i[:4] for i in windows_startup_items()]  # (name, command, scope, enabled); see desktop_shell.py
        if not items:
            self.line("Nothing starts with Windows. Nice and lean.", "good")
            return
        items.sort(key=lambda x: (not x[3], x[0].lower()))
        for name, cmd, scope, on in items:
            self.w(f"  {'on ' if on else 'off'}  ", "info" if on else "dim")
            self.w(f"{name[:30]:<32}", None if on else "dim")
            self.w(f"{scope:<10} {cmd[:60]}\n", "dim")
        on_count = sum(1 for i in items if i[3])
        self.line(f"{on_count} of {len(items)} turned on. Change them in Windows: startup settings", "dim")

    @command("wifi", "Wi-Fi status, saved networks and saved passwords", "wifi [list | pass [network]]",
             group="Network", complete=lambda a, h: ["list", "pass"])
    def c_wifi(self, arg):
        if not IS_WIN:
            self.line("wifi is Windows-only for now.", "dim")
            return
        sub, _, name = arg.partition(" ")
        name = name.strip().replace('"', "")

        def netsh(args):
            r = subprocess.run(f"netsh wlan {args}", capture_output=True, text=True, encoding="oem",
                               errors="replace", creationflags=NO_WINDOW, timeout=15)
            return (r.stdout or "") + (r.stderr or "")

        def field(text, label):
            m = re.search(rf"^\s*{label}\s*:\s*(.+?)\s*$", text, re.M | re.I)
            return m.group(1) if m else ""

        def needs_location(text):
            if "location" in text.lower():
                self.plinel("Windows needs location access to show Wi-Fi details:", "err")
                self.plinel("Settings → Privacy & security → Location → let desktop apps access your location.", "dim")
                return True
            return False

        def work():
            if sub == "list":
                out = netsh("show profiles")
                names = re.findall(r":\s*(.+?)\s*$", "\n".join(l for l in out.splitlines() if "Profile" in l and ":" in l))
                if not names:
                    self.plinel("No saved networks.", "dim")
                for n in names:
                    self.plinel(n, "info")
                self.plinel("show a password: wifi pass <network>", "dim")
            elif sub in ("pass", "password", "key"):
                target = name
                if not target:
                    out = netsh("show interfaces")
                    if needs_location(out):
                        return
                    target = field(out, "SSID")
                    if not target:
                        self.plinel("Not connected. Use: wifi pass <network>   (see wifi list)", "err")
                        return
                out = netsh(f'show profile name="{target}" key=clear')
                key = field(out, "Key Content")
                if "is not found" in out:
                    self.plinel(f"No saved network called {target}. See: wifi list", "err")
                elif not key:
                    self.plinel(f"{target} has no saved password (open network or enterprise login).", "dim")
                else:
                    self.post("  network   ", "dim")
                    self.post(f"{target}\n", "info")
                    self.post("  password  ", "dim")
                    self.post(f"{key}\n", "bold")
            else:
                out = netsh("show interfaces")
                if needs_location(out):
                    return
                ssid = field(out, "SSID")
                if not ssid:
                    self.plinel("Not connected to Wi-Fi.", "dim")
                    return
                for label, key in (("network", "SSID"), ("signal", "Signal"), ("band", "Band"), ("channel", "Channel"),
                                   ("standard", "Radio type"), ("down", r"Receive rate \(Mbps\)"),
                                   ("up", r"Transmit rate \(Mbps\)")):
                    v = field(out, key)
                    if v:
                        self.post(f"  {label:<10}", "dim")
                        self.post(f"{v}{' Mbps' if 'rate' in key else ''}\n", "info")
        self.job("wifi", work)
