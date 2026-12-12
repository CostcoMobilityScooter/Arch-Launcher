"""ARCH · core: part of the Arch class (see archlib/main.py)."""


class _CoreMixin:
    def __init__(self, cfg, cfg_warning=None, listener=None):
        self.cfg = cfg
        self.q = queue.Queue()               # worker threads -> UI thread
        self.apps, self.apps_ready = {}, False
        self.history = [h for h in cfg.get("cmd_history", []) if isinstance(h, str)][-300:]
        self.hidx = None
        self.cancel = threading.Event()
        self.jobs = []                        # labels of running background jobs
        self.prompt_mode = None               # {"label", "secret", "cb"} while asking for input
        self.overlay = None                   # dashboard / matrix / sticky panels
        self.locked = False
        self.booted = False
        self.vault_master = None
        self.timers = []                      # {"label", "end"}
        self.pomo = None
        self.stopwatch = None
        self.macro_rec = None                 # (name, [lines]) while recording
        self.clip_history, self._last_clip, self._skip_clip = [], None, None
        self.cpu_hist, self.ram_hist = deque([0] * 90, maxlen=90), deque([0] * 90, maxlen=90)
        self.net_prev = None
        self.last_activity = time.time()
        self.cron_state = {}
        self.hotkey_handle = None
        self.blocked_keys = []
        self._tab_state = None
        self._alias_depth = 0
        self._echoed_once = False
        self._boot_done = False
        self._scan_msg = None
        self.ai_turns = [t for t in cfg.get("ai_history", [])
                         if isinstance(t, dict) and t.get("role") in ("user", "model")][-40:]

        self.listener = listener
        self.launch_time = time.time()
        self.sound = Mixer()
        self.index, self.index_ready, self.index_building, self.index_time = FileIndex(), False, False, 0.0
        self.last_results = []
        self.remote = None
        self.remote_log = deque(maxlen=1500)
        self.remote_seq = 0
        self._remote_ctx = False
        self.discord = None
        self.ui_sound = UISound(self)
        self.ui_sound.prepare()
        self.banner = None
        self._quitting = False
        self._spin = 0
        self._spinning = False
        self._last_err_fx = 0.0
        self._out_gen = 0
        self._fade_gen = 0
        self.job_started = {}
        self.steam_cache = None
        self.yt_results = []
        self.yt_queue = []
        self.media_list = []
        self.player = None
        self.player_index = 0
        self._has_webview = None
        self._strip_wins, self._strip_hits, self._strip_hover, self._strip_fg = [], [], None, None
        self.np_info, self._np_available, self._np_busy = None, None, False
        self.unread_events = 0
        self.news_items, self._news_at = [], 0.0
        self.tray = None
        self.webhub = None
        self.plugin_errors, self.plugins = {}, {}
        self.browser = None
        self.lib_cache, self.lib_index = None, {}
        self.icons = IconCache(self)
        self.toasts = []
        self.app_windows = [w for w in cfg.get("app_windows", []) if isinstance(w, dict) and w.get("app") in ARCH_APPS]
        self.app_wins = {}
        self.focus = None
        self.speaker, self._speak_buf = None, None
        self.cal_events, self._cal_at, self._cal_busy, self._reminded = [], 0.0, False, set()
        self.other_games, self._og_at, self._og_waiters = None, 0.0, []
        self._capture = None
        self._tl = threading.local()
        self._np_last_title = None

        self.root = tk.Tk()
        self.root.withdraw()
        self.root.report_callback_exception = lambda *exc: self._log_error()
        self.root.title("ARCH")
        try:
            self.root.iconbitmap(resource("arch.ico"))
        except Exception:
            pass
        self._make_fonts()
        self.P = all_themes(cfg).get(cfg["theme"], BUILTIN_THEMES["green"])
        self._themed = []
        self._build_ui()
        self._apply_cursor()
        self._go_fullscreen()
        self._apply_opacity(cfg.get("opacity", 100))
        if cfg.get("topmost"):
            self.root.attributes("-topmost", True)

        self.root.protocol("WM_DELETE_WINDOW", self._on_wm_close)
        self.root.bind_all("<Key>", self._activity, add="+")
        self.root.bind_all("<Motion>", self._activity, add="+")
        self.root.after(30, self._pump)
        self.root.after(200, self._tick)
        self.root.after(1500, self._poll_clipboard)
        self._register_hotkey()
        if listener:
            threading.Thread(target=self._instance_listener, args=(listener,), daemon=True).start()
        if cfg_warning:
            self.w(f"  {cfg_warning}\n\n", "err")

        self._cleanup_old_exe()
        self.load_plugins()
        self._apply_strip()
        if cfg.get("desktop_mode") or cfg.get("taskbar_autohide_before") is not None:
            cfg["desktop_mode"] = False
            self.root.after(500, self._restore_taskbar)
        if cfg.get("lock_hash"):
            self.show_lock()
        else:
            self.boot()
        if SAFE_MODE:
            self.root.after(800, lambda: self.line("Safe mode: plugins, tray, Discord and the phone remote are off "
                                                   "this time. Restart ARCH normally to turn them back on.", "info"))
        if MOVED_FROM:
            self.root.after(900, lambda: self.line(f"Your settings moved to {DATA_DIR} so new versions find them "
                                                   "automatically. (type data to open it)", "good"))
        if cfg.get("remote_autostart") and not SAFE_MODE:
            self.root.after(1500, self.start_remote)
        self.root.after(2000, lambda: None if SAFE_MODE else self.start_tray())
        self._fresh_install = not cfg.get("seen_version") and not cfg.get("history") and not MOVED_FROM
        self.root.after(1200, self._check_last_run)
        self.root.after(1300, self._shell_boot)
        self.root.after(15000, self._auto_backup)
        if cfg.get("discord_enabled") and cfg.get("discord_client_id") and not SAFE_MODE:
            self.start_discord()

    # ── Window & look ─────────────────────────────────────────────────────────

    def is_fullscreen(self):
        """Fullscreen unless the person chose a window (locking always goes fullscreen)."""
        return self.cfg.get("window_mode", "fullscreen") != "windowed" or self.locked

    def _go_fullscreen(self):
        self.apply_window_mode(first=True)

    def apply_window_mode(self, first=False):
        r = self.root
        full = self.is_fullscreen()
        if not first and getattr(self, "_mode_applied", None) == full:
            return
        if not first and self._mode_applied is False:
            self.cfg["window_geometry"] = r.geometry()             # remember the window's size and place
        self._mode_applied = full
        if IS_WIN:
            rect = None
            try:
                h = self._own_hwnd() if not first else None
                rect = monitor_rect(h) if h else None
            except Exception:
                rect = None
            r.withdraw()                                            # Windows applies a style change on re-show
            r.overrideredirect(full)
            if full:
                x, y, w, h = rect or (0, 0, r.winfo_screenwidth(), r.winfo_screenheight())
                r.geometry(f"{w}x{h}+{x}+{y}")
            else:
                r.geometry(self.cfg.get("window_geometry") or self._default_window_geometry())
            r.deiconify()
        else:
            r.deiconify()
            r.attributes("-fullscreen", full)
            if not full:
                r.geometry(self.cfg.get("window_geometry") or self._default_window_geometry())
        if not first:
            self._apply_opacity(self.cfg.get("opacity", 100))
            r.attributes("-topmost", bool(self.cfg.get("topmost")) or self.locked)
            self._relayout()
        r.after(80, self.focus_entry)

    def _default_window_geometry(self):
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        w, h = min(1280, int(sw * .8)), min(800, int(sh * .8))
        return f"{w}x{h}+{(sw - w) // 2}+{(sh - h) // 2}"

    def _relayout(self):
        """Reposition the player and browser for the new window size."""
        self.root.update_idletasks()
        if self.player:
            self.root.after(120, self._place_player)
        if self.browser:
            self.root.after(140, self._position_browser)

    def toggle_fullscreen(self, _=None):
        if self.locked:
            return "break"
        if self.player and not getattr(self, "_fs_arch_only", False):
            self.player_fullscreen()
            return "break"
        if self.browser and self.overlay and self.overlay.get("kind") == "browser" and not getattr(self, "_fs_arch_only", False):
            self.browser_fullscreen()
            return "break"
        self.cfg["window_mode"] = "windowed" if self.is_fullscreen() else "fullscreen"
        self.save()
        self.ui_sound.play("show")
        self.apply_window_mode()
        return "break"

    def _make_fonts(self):
        fams = set(tkfont.families(self.root))
        family = "TkFixedFont"
        for f in [self.cfg.get("font_family"), "Cascadia Mono", "Cascadia Code", "JetBrains Mono",
                  "Consolas", "DejaVu Sans Mono", "Menlo", "Courier New"]:
            if f and f in fams:
                family = f
                break
        size = max(8, min(32, int(self.cfg.get("font_size", 13))))
        self.family = family
        self.f_main = tkfont.Font(self.root, family=family, size=size)
        self.f_bold = tkfont.Font(self.root, family=family, size=size, weight="bold")
        self.f_ital = tkfont.Font(self.root, family=family, size=size, slant="italic")
        self.f_small = tkfont.Font(self.root, family=family, size=max(8, size - 3))
        self.f_logo = tkfont.Font(self.root, family=family, size=max(8, size - 2), weight="bold")
        self.f_big = tkfont.Font(self.root, family=family, size=size + 9, weight="bold")

    def _set_font(self, family=None, size=None):
        if family:
            self.family = family
        base = size or int(self.f_main.cget("size"))
        for f, delta in ((self.f_main, 0), (self.f_bold, 0), (self.f_ital, 0), (self.f_small, -3),
                         (self.f_logo, -2), (self.f_big, 9)):
            f.configure(family=self.family, size=max(8, base + delta))
        self._apply_cursor()

    def _apply_cursor(self):
        if self.cfg.get("cursor") == "ibeam":
            self.entry.configure(insertwidth=2)
        else:
            self.entry.configure(insertwidth=max(4, self.f_main.measure("0")))

    def _apply_opacity(self, pct):
        try:
            self.root.attributes("-alpha", max(20, min(100, int(pct))) / 100)
        except tk.TclError:
            pass

    def _reg(self, widget, **roles):
        """Remember which palette colour each option of a widget uses, for live re-theming."""
        self._themed.append((widget, roles))
        widget.configure(**{opt: self.P[r] for opt, r in roles.items()})
        return widget

    def apply_theme(self, name):
        self.P = all_themes(self.cfg)[name]
        for w, roles in list(self._themed):
            try:
                w.configure(**{opt: self.P[r] for opt, r in roles.items()})
            except tk.TclError:
                self._themed.remove((w, roles))
        self._retag()

    def _build_ui(self):
        r = self.root
        self._reg(r, bg="bg")
        r.grid_rowconfigure(1, weight=1)
        r.grid_columnconfigure(0, weight=1)

        bar = self._reg(tk.Frame(r, height=30), bg="bar")
        bar.grid(row=0, column=0, sticky="ew")
        bar.grid_columnconfigure(2, weight=1)
        self.bar = bar
        self._reg(tk.Label(bar, text=f" ◈ ARCH {VERSION}", font=self.f_small), bg="bar", fg="fg").grid(
            row=0, column=0, padx=(6, 14), pady=4)
        self.status_lbl = self._reg(tk.Label(bar, text="", font=self.f_small), bg="bar", fg="info")
        self.status_lbl.grid(row=0, column=1, sticky="w")
        self.mood_lbl = self._reg(tk.Label(bar, text=self.cfg.get("mood", ""), font=self.f_small), bg="bar", fg="info")
        self.mood_lbl.grid(row=0, column=3, padx=8)
        self.clock_lbl = self._reg(tk.Label(bar, text="", font=self.f_small), bg="bar", fg="dim")
        self.clock_lbl.grid(row=0, column=5, padx=8)
        self.esc_lbl = self._reg(tk.Label(bar, text="", font=self.f_small), bg="bar", fg="dim")
        self.esc_lbl.grid(row=0, column=6, padx=(4, 10))

        self.body = self._reg(tk.Frame(r), bg="bg")
        self.body.grid(row=1, column=0, sticky="nsew")
        self.out = tk.Text(self.body, font=self.f_main, relief="flat", wrap="word", padx=26, pady=14,
                           borderwidth=0, highlightthickness=0, state="disabled", cursor="arrow",
                           spacing1=1, spacing3=1)
        self._reg(self.out, bg="bg", fg="fg", selectbackground="dim", insertbackground="fg")
        self.out.pack(fill="both", expand=True)
        self._retag()
        # Clicking the output focuses the prompt again, unless you were selecting text to copy.
        self.out.bind("<ButtonRelease-1>",
                      lambda e: None if self.out.tag_ranges("sel") else self.focus_entry())

        irow = self._reg(tk.Frame(r), bg="bg")
        irow.grid(row=2, column=0, sticky="ew", padx=26, pady=(4, 14))
        self.prompt_lbl = self._reg(tk.Label(irow, text=self.cfg.get("prompt_text", "arch~$ "), font=self.f_main),
                                    bg="bg", fg="fg")
        self.prompt_lbl.pack(side="left")
        self.entry = tk.Entry(irow, font=self.f_main, relief="flat", borderwidth=0, highlightthickness=0)
        self._reg(self.entry, bg="bg", fg="fg", insertbackground="fg", selectbackground="dim")
        self.entry.pack(side="left", fill="x", expand=True)
        self.hint_lbl = self._reg(tk.Label(irow, text="", font=self.f_small), bg="bg", fg="dim")
        self.hint_lbl.pack(side="right")

        self.strip = self._reg(tk.Canvas(r, height=28, highlightthickness=0, cursor="hand2"), bg="bar")
        self.strip.bind("<Button-1>", lambda ev: self._strip_click(ev))
        self.strip.bind("<Button-2>", lambda ev: self._strip_click(ev, "close"))
        self.strip.bind("<Motion>", self._strip_motion)
        self.strip.bind("<Leave>", lambda ev: (setattr(self, "_strip_hover", None), self._draw_strip()))

        e = self.entry
        e.bind("<Return>", self._submit)
        e.bind("<KeyPress>", self._player_hotkeys)
        e.bind("<KeyPress>", self._key_fx, add="+")
        e.bind("<Up>", lambda ev: self._player_hotkeys(ev) or self._hist(-1))
        e.bind("<Down>", lambda ev: self._player_hotkeys(ev) or self._hist(1))
        e.bind("<Tab>", self._tab)
        e.bind("<KeyRelease>", self._update_hint)
        e.bind("<Control-l>", lambda ev: (self.c_clear(""), "break")[1])
        e.bind("<Control-c>", self._ctrl_c)
        e.bind("<Prior>", lambda ev: self.out.yview_scroll(-1, "pages"))
        e.bind("<Next>", lambda ev: self.out.yview_scroll(1, "pages"))
        r.bind("<Escape>", self._escape)
        r.bind_all("<F11>", self.toggle_fullscreen)
        r.bind_all("<F1>", lambda e: (self.open_help() if not self.locked else None, "break")[1])
        r.bind_all("<F2>", self.open_quick_settings)
        r.bind_all("<Control-k>", self.open_palette)
        r.bind_all("<Control-t>", lambda e: self._browser_key("new"))
        r.bind_all("<Control-w>", lambda e: self._browser_key("close"))
        r.bind_all("<Control-Tab>", lambda e: self._browser_key("next"))
        r.bind_all("<Control-Shift-Tab>", lambda e: self._browser_key("prev"))
        r.bind_all("<Control-K>", self.open_palette)
        r.bind("<Configure>", self._emb_follow, add="+")

    def _key_fx(self, ev):
        if (ev.char and ev.char.isprintable()) or ev.keysym in ("BackSpace", "Delete"):
            self.ui_sound.play("space" if ev.keysym == "space" else "key1")

    def _retag(self):
        P, o = self.P, self.out
        o.tag_config("dim", foreground=P["dim"])
        o.tag_config("err", foreground=P["err"])
        o.tag_config("info", foreground=P["info"])
        o.tag_config("bold", foreground=P["fg"], font=self.f_bold)
        o.tag_config("prmt", foreground=P["dim"])
        o.tag_config("cmd", foreground=P["fg"])
        o.tag_config("logo", foreground=P["fg"], font=self.f_logo)
        o.tag_config("good", foreground=P["fg"])
        o.tag_config("ai", foreground=P["info"], font=self.f_ital, lmargin1=26, lmargin2=26)
        o.tag_config("big", foreground=P["fg"], font=self.f_big)

    def focus_entry(self):
        if self.locked or not self.root.winfo_exists():
            return
        try:
            self.entry.focus_force()
        except tk.TclError:
            pass

    def _target_alpha(self):
        return max(20, min(100, int(self.cfg.get("opacity", 100)))) / 100

    def _fade(self, a0, a1, dur, then=None):
        self._fade_gen += 1
        gen, steps = self._fade_gen, 8

        def step(i=1):
            if gen != self._fade_gen:
                return
            try:
                self.root.attributes("-alpha", a0 + (a1 - a0) * i / steps)
            except tk.TclError:
                pass
            if i < steps:
                self.root.after(int(dur * 1000 / steps), step, i + 1)
            elif then:
                then()
        step()

    def show_window(self, sound=True):
        hidden = self.root.state() == "withdrawn"
        if hidden:
            try:
                self.root.attributes("-alpha", 0.0)
            except tk.TclError:
                pass
        self.root.deiconify()
        if IS_WIN and self.is_fullscreen():
            self.root.overrideredirect(True)
        self.root.lift()
        if hidden:
            if not self.locked:
                self.player_set_visible(True)
                if self.overlay and self.overlay.get("kind") == "browser":
                    self.browser_set_visible(True)
            if sound:
                self.ui_sound.play("show")
            self._fade(0.0, self._target_alpha(), 0.14)
        self.root.after(50, self.focus_entry)

    def hide_window(self):
        if self.locked or self._quitting or self.root.state() == "withdrawn":
            return
        self.ui_sound.play("hide")

        def gone():
            self.player_set_visible(False)
            self.browser_set_visible(False)
            self.root.after(500, self.trim_memory)
            self.root.withdraw()
            self._apply_opacity(self.cfg.get("opacity", 100))
        self._fade(self._target_alpha(), 0.0, 0.12, then=gone)

    def _hotkey_pressed(self):
        self.toggle_window()

    def toggle_window(self):
        if self.root.state() == "withdrawn":
            self.show_window()
        else:
            self.hide_window()

    # ── Output ────────────────────────────────────────────────────────────────

    def w(self, text, tag=None):
        if self._speak_buf is not None and tag not in ("prmt", "logo"):
            self._speak_buf.append(text)
        cap = self._capture
        if cap is not None:
            try:
                cap.write(text, tag)
                if tag == "err":
                    self._error_fx()
                return
            except tk.TclError:
                self._capture = None
        o = self.out
        o.configure(state="normal")
        o.insert("end", text, (tag,) if tag else ())
        lines = int(o.index("end-1c").split(".")[0])
        if lines > MAX_OUTPUT_LINES:
            o.delete("1.0", f"{lines - MAX_OUTPUT_LINES}.0")
        o.see("end")
        o.configure(state="disabled")
        if tag == "err":
            self._error_fx()
        if self.remote:
            self.remote_seq += 1
            self.remote_log.append((self.remote_seq, text, tag or ""))

    def _error_fx(self):
        now = time.time()
        if now - self._last_err_fx < 0.3:
            return
        self._last_err_fx = now
        self.ui_sound.play("error")
        try:
            self.prompt_lbl.configure(fg=self.P["err"])
            self.root.after(350, lambda: self.prompt_lbl.configure(fg=self.P["fg"]))
        except tk.TclError:
            pass

    def line(self, text="", tag=None):
        self.w(f"  {text}\n", tag)

    def kv(self, key, value, width=10, tag="info"):
        self.w(f"  {key:<{width}}", "dim")
        self.w(f"{value}\n", tag)

    def post(self, text, tag=None):
        """Thread-safe write (goes to the console window that started the job, if any)."""
        target = getattr(self._tl, "capture", None)
        if target is not None:
            self.q.put(("wc", target, text, tag))
        else:
            self.q.put(("w", text, tag))

    def plinel(self, text="", tag=None):
        self.post(f"  {text}\n", tag)

    def call(self, fn, *args):
        """Run fn on the UI thread."""
        self.q.put(("call", fn, args))

    def _pump(self):
        try:
            for _ in range(400):
                item = self.q.get_nowait()
                if item[0] == "w":
                    self.w(item[1], item[2])
                elif item[0] == "wc":
                    try:
                        item[1].write(item[2], item[3])
                    except tk.TclError:
                        self.w(item[2], item[3])
                else:
                    item[1](*item[2])
        except queue.Empty:
            pass
        except Exception:
            self._log_error()
        if self.root.winfo_exists():
            self.root.after(30, self._pump)

    def trim_memory(self):
        """Collect garbage, then let Windows reclaim pages ARCH isn't using (they come back on demand)."""
        import gc
        gc.collect()
        if IS_WIN:
            try:
                import ctypes
                k32 = ctypes.windll.kernel32
                k32.K32EmptyWorkingSet(k32.GetCurrentProcess())
            except Exception:
                pass

    def _log_error(self):
        try:
            if os.path.exists(ERROR_LOG) and os.path.getsize(ERROR_LOG) > 512_000:
                os.replace(ERROR_LOG, ERROR_LOG + ".old")
            with open(ERROR_LOG, "a", encoding="utf-8") as f:
                f.write(f"--- {dt.datetime.now().isoformat()}\n{traceback.format_exc()}\n")
        except OSError:
            pass
        if time.time() - getattr(self, "_err_toast_at", 0) > 600 and getattr(self, "booted", False):
            self._err_toast_at = time.time()
            try:
                self.toast("Something went wrong", "ARCH kept going · type report to see or send details", "!")
            except Exception:
                pass

    def save(self):
        try:
            save_config(self.cfg)
            return True
        except OSError as e:
            self.line(f"Couldn't save settings: {e}", "err")
            return False

    def job(self, label, fn):
        """Run fn in the background. It should check self.cancel and use post()/plinel()."""
        self.cancel.clear()
        self.jobs.append(label)
        self.job_started[label] = time.time()
        self._refresh_status()
        self._spin_loop()
        target = self._capture

        def run():
            self._tl.capture = target
            try:
                fn()
            except (urllib.error.URLError, ConnectionError, TimeoutError, socket.timeout, OSError) as e:
                if isinstance(e, urllib.error.HTTPError):
                    self.plinel(f"{label}: the site answered with an error ({e.code}). Try again later.", "err")
                elif isinstance(e, (urllib.error.URLError, ConnectionError, TimeoutError, socket.timeout)):
                    self.plinel(f"{label}: couldn't reach the internet. Check your connection and try again.", "err")
                else:
                    self.plinel(f"{label} failed: {e}", "err")
                    self._log_error()                    # file problems and the like are worth a look
            except Exception as e:
                self.plinel(f"{label} failed: {e}", "err")
                self._log_error()
            finally:
                self.call(self._job_done, label)
        threading.Thread(target=run, daemon=True).start()

    def _job_done(self, label):
        if label in self.jobs:
            self.jobs.remove(label)
        started = self.job_started.pop(label, time.time())
        if label != "scan" and time.time() - started > 1.5:
            self.ui_sound.play("done")
            if time.time() - started > 8:
                self.event(f"finished {label} ({fmt_secs(time.time() - started)})", "job")
        self._refresh_status()

    def _spin_loop(self):
        if self._spinning:
            return
        self._spinning = True

        def step():
            if not [j for j in self.jobs if j != "scan"] or not self.root.winfo_exists():
                self._spinning = False
                self._refresh_status()
                return
            self._spin += 1
            self._refresh_status()
            self.root.after(90, step)
        self.root.after(90, step)

    # ── Input ─────────────────────────────────────────────────────────────────

    def ask(self, label, cb, secret=False):
        """Borrow the prompt to ask a question. Secrets are masked and never echoed or kept in history."""
        self.prompt_mode = {"label": label, "secret": secret, "cb": cb}
        self.prompt_lbl.configure(text=label)
        self.entry.configure(show="•" if secret else "")
        self.entry.delete(0, "end")
        self.hint_lbl.configure(text="esc cancels")
        self.focus_entry()

    def confirm(self, question, on_yes):
        def answer(v):
            if v.strip().lower() in ("y", "yes"):
                on_yes()
            else:
                self.line("Cancelled.", "dim")
        self.ask(f"{question} [y/N] ", answer)

    def _end_prompt(self):
        self.prompt_mode = None
        self.entry.configure(show="")
        self.prompt_lbl.configure(text=self.cfg.get("prompt_text", "arch~$ "))
        self.hint_lbl.configure(text="")

    def _submit(self, _=None):
        text = self.entry.get()
        self.entry.delete(0, "end")
        self.hint_lbl.configure(text="")
        self._tab_state = None
        if self.prompt_mode:
            pm = self.prompt_mode
            self._end_prompt()
            if not pm["secret"]:
                self.w(f"  {pm['label']}", "dim")
                self.w(f"{text}\n")
            try:
                pm["cb"](text)
            except Exception as e:
                self.line(f"Error: {e}", "err")
                self._log_error()
            return "break"
        text = text.strip()
        if not text or self.locked or self._quitting:
            return "break"
        self.ui_sound.play("enter")
        shown, secret = text, False
        for prefix in ("lock set ", "apikey set ", "steam key ", "yt key ", "ytm key "):
            if text.lower().startswith(prefix) and text[len(prefix):].strip():
                shown, secret = prefix + "••••", True
        if self.overlay and self.overlay.get("kind") != "sticky":
            self.close_overlay(_returning=False)          # commands show their output in the console
        if text == "!!":
            if not self.history:
                return "break"
            text = self.history[-1]
        self.hidx = None
        if not secret:
            if not self.history or self.history[-1] != text:
                self.history.append(text)
                self.history = self.history[-300:]
                self.cfg["cmd_history"] = self.history[-200:]
        if self.macro_rec and not secret and not text.lower().startswith("macro"):
            self.macro_rec[1].append(text)
        self.execute(text, shown=shown)
        self.bump("commands")
        return "break"

    def echo(self, text):
        if self._echoed_once:
            self.w("\n")
        self._echoed_once = True
        self.w(self.cfg.get("prompt_text", "arch~$ "), "prmt")
        self.w(f"{text}\n", "cmd")

    def execute(self, text, echo=True, shown=None):
        if not self.cfg.get("speak") or self._speak_buf is not None:
            return self._execute(text, echo, shown)
        self._speak_buf = []
        try:
            return self._execute(text, echo, shown)
        finally:
            said, self._speak_buf = "".join(self._speak_buf), None
            typed = text.strip()
            said = "\n".join(l for l in said.splitlines() if l.strip() and not l.strip().endswith(typed))
            if said.strip():                              # the result, not the command you typed
                self.speak(said)

    def _execute(self, text, echo=True, shown=None):
        text = text.strip()
        if not text:
            return
        if echo:
            self.echo(shown or text)
        if " && " in text:
            for part in text.split(" && "):
                self.execute(part, echo=False)
            return
        if text[0] in "=?" and len(text) > 1 and text[1] != " ":
            text = f"{text[0]} {text[1:]}"
        word, _, rest = text.partition(" ")
        cmd = find_command(word)
        try:
            if cmd:
                if self._remote_ctx and not self._remote_allowed(cmd.name, rest):
                    self.line(f"{cmd.name} can't be run from the phone remote.", "err")
                    return
                cmd.fn(self, rest.strip())
            else:
                self.fallback(text)
        except Exception as e:
            self.line(f"{word}: {e}", "err")
            self._log_error()

    def _hist(self, step):
        if not self.history or self.prompt_mode:
            return "break"
        if self.hidx is None:
            self.hidx = len(self.history)
        self.hidx = max(0, min(len(self.history), self.hidx + step))
        self.entry.delete(0, "end")
        if self.hidx < len(self.history):
            self.entry.insert(0, self.history[self.hidx])
        return "break"

    def _ctrl_c(self, _=None):
        if self.entry.selection_present():
            return None
        if self.jobs:
            self.cancel.set()
            self.line("Stopping…", "dim")
            return "break"
        return None

    def _escape(self, _=None):
        """Esc peels back one layer at a time: prompt → panels → fullscreen video → video → typed text."""
        if self.locked:
            return "break"
        if self.prompt_mode:
            self._end_prompt()
            self.entry.delete(0, "end")
            self.line("Cancelled.", "dim")
        elif self.player and self.player.get("full"):
            self.player_fullscreen(False)
        elif self.browser and self.browser.get("full"):
            self.browser_fullscreen(False)
        elif self.overlay:
            self.close_overlay()
        elif self.player:
            self.close_player()
        elif self.entry.get():
            self.entry.delete(0, "end")
            self.hint_lbl.configure(text="")
        elif self.hotkey_handle is not None:
            self.hide_window()
        elif not SHELL_MODE:                              # as the desktop, Esc must never leave an empty screen
            self.quit()
        return "break"

    def _on_wm_close(self):
        if not self.locked and not SHELL_MODE:            # Alt+F4 likewise; use exit / signout instead
            self.quit()

    def quit(self, animate=True):
        if self._quitting:
            return
        self._quitting = True
        if animate and self.cfg.get("exit_animation", True) and self.root.state() != "withdrawn":
            try:
                self.ui_sound.play("shutdown")
                self._power_off(self._final_quit)
                return
            except Exception:
                self._log_error()
        self._final_quit()

    def _power_off(self, then):
        P = self.P
        self.dismiss_banner()
        c = tk.Canvas(self.root, bg="#000000", highlightthickness=0, cursor="arrow")
        c.place(in_=self.root, x=0, y=0, relwidth=1, relheight=1)
        tk.Misc.lift(c)
        self.root.update_idletasks()
        W, H = max(self.root.winfo_width(), 200), max(self.root.winfo_height(), 200)
        cx, cy = W / 2, H / 2
        glow = mix_color(P["fg"], "#ffffff", 0.55)
        start = time.time()

        def frame():
            t = time.time() - start
            c.delete("all")
            if t < 0.28:                                    # picture squeezes into a line
                h = max(1.5, (H / 2) * (1 - t / 0.28) ** 2)
                c.create_rectangle(0, cy - h, W, cy + h, fill=mix_color(P["bg"], glow, t / 0.28), outline="")
            elif t < 0.5:                                   # line shrinks to a dot
                w = max(3, (W / 2) * (1 - (t - 0.28) / 0.22) ** 2)
                c.create_rectangle(cx - w, cy - 1.5, cx + w, cy + 1.5, fill=glow, outline="")
            elif t < 0.95:                                  # dot fades out
                r = 3 + 2 * (1 - (t - 0.5) / 0.45)
                c.create_oval(cx - r, cy - r, cx + r, cy + r, fill=mix_color(glow, "#000000", (t - 0.5) / 0.45),
                              outline="")
            else:
                then()
                return
            self.root.after(16, frame)
        frame()

    def _final_quit(self):
        try:
            os.remove(self.RUN_MARKER)
        except OSError:
            pass
        self._shell_clean_exit()
        self.close_browser()
        self._restore_taskbar()
        if getattr(self, "_mode_applied", None) is False:
            try:
                self.cfg["window_geometry"] = self.root.geometry()
            except tk.TclError:
                pass
        self.stop_tray()
        self.close_player()
        self.sound.stop()
        self.stop_remote()
        self.stop_discord()
        self._unblock_keys()
        if keyboard and self.hotkey_handle is not None:
            try:
                keyboard.remove_hotkey(self.hotkey_handle)
            except Exception:
                pass
        try:
            save_config(self.cfg)
        except OSError:
            pass
        self.root.destroy()

    def _activity(self, ev=None):
        self.last_activity = time.time()
        kind = self.overlay.get("kind") if self.overlay else None
        is_key = str(getattr(ev, "type", "")) in ("2", "KeyPress")
        if self.banner and is_key and time.time() - self.banner["start"] > 0.4:
            self.dismiss_banner()
        if kind == "screensaver":
            self.close_overlay()
        elif kind == "boot" and str(getattr(ev, "type", "")) in ("2", "KeyPress"):
            self.close_overlay()

    # ── Autocomplete ──────────────────────────────────────────────────────────

    def _candidates(self, text):
        """Full-line completions for what's typed so far."""
        if " " not in text:
            words = set(COMMANDS) | set(CMD_ALIASES) | set(self.cfg["aliases"]) | set(self.apps)
            return fuzzy_match(text, words, 30) if text else []
        word, _, rest = text.partition(" ")
        cmd = find_command(word)
        if not cmd or not cmd.complete:
            return []
        head, _, last = rest.rpartition(" ")
        prefix = f"{word} {head} ".replace("  ", " ") if head else f"{word} "
        try:
            options = cmd.complete(self, head)
        except Exception:
            return []
        return [prefix + o for o in fuzzy_match(last, options, 30)] if last else [prefix + o for o in sorted(options)[:30]]

    def _tab(self, _=None):
        if self.prompt_mode:
            return "break"
        text = self.entry.get()
        st = self._tab_state
        if st and text == st["shown"]:
            st["i"] = (st["i"] + 1) % len(st["opts"])
        else:
            opts = self._candidates(text)
            if not opts:
                return "break"
            st = self._tab_state = {"opts": opts, "i": 0}
        st["shown"] = st["opts"][st["i"]]
        self.ui_sound.play("tab")
        self.entry.delete(0, "end")
        self.entry.insert(0, st["shown"])
        more = len(st["opts"]) - 1
        self.hint_lbl.configure(text=f"tab: {more} more" if more else "")
        return "break"

    def _update_hint(self, ev=None):
        if self.prompt_mode or (ev and ev.keysym in ("Tab", "Return", "Up", "Down", "Escape")):
            return
        text = self.entry.get()
        self._tab_state = None
        if not text or text.endswith(" "):
            self.hint_lbl.configure(text="")
            return
        opts = self._candidates(text)
        hint = ""
        if opts and opts[0] != text:
            hint = f"tab → {opts[0]}"
        elif " " not in text and find_command(text):
            hint = find_command(text).usage
        self.hint_lbl.configure(text=hint[:70])

    # ── Overlays (dashboard, matrix, sticky) ──────────────────────────────────

    def open_overlay(self, kind, widget, cover_all=False):
        self.close_overlay(_returning=False)
        if cover_all:
            widget.place(in_=self.root, x=0, y=0, relwidth=1, relheight=1)
        else:
            widget.place(in_=self.body, x=0, y=0, relwidth=1, relheight=1)
        tk.Misc.lift(widget)  # Canvas.lift() means something else (raising canvas items)
        self.overlay = {"kind": kind, "widget": widget, "after": None}
        return self.overlay

    def close_overlay(self, _returning=True):
        ov, self.overlay = self.overlay, None
        if not ov:
            return
        if ov.get("after"):
            try:
                self.root.after_cancel(ov["after"])
            except tk.TclError:
                pass
        if ov.get("on_close"):
            ov["on_close"]()
        try:
            ov["widget"].destroy()
        except tk.TclError:
            pass
        self.focus_entry()

    # ── Boot ──────────────────────────────────────────────────────────────────

    def boot(self, then=None):
        self.booted = True
        self.root.after(3000, lambda: self.bump("boots"))
        if not self.apps_ready:
            self.job("scan", self._scan_job)
        if self.cfg.get("boot_screen", True):
            try:
                self.boot_screen(after=lambda: self._console_boot(then, animate=False))
                return
            except Exception:  # never let the intro stop ARCH from starting
                self._log_error()
                if self.overlay:
                    try:
                        self.overlay["widget"].destroy()
                    except Exception:
                        pass
                self.overlay = None
                self.sound.stop()
        self._console_boot(then, animate=True)

    def _console_boot(self, then=None, animate=True):
        self.root.after(60, self.focus_entry)
        self.root.after(4000, self.trim_memory)
        self._echoed_once = False
        self.w("\n")

        def reveal(i=0):
            if i < len(LOGO):
                self.w(f"  {LOGO[i]}\n", "logo")
                if animate:
                    self.root.after(35, reveal, i + 1)
                else:
                    reveal(i + 1)
            else:
                self._boot_text()
                if then:
                    then()
                self.root.after(300, self._restore_app_windows)
                if self._fresh_install and not self.cfg.get("tour_done") and not self.locked:
                    self.root.after(900, self.open_tour)
                else:
                    self.root.after(400, self._open_start_screen)
        reveal()

    def _open_start_screen(self):
        """The home screen, unless you chose the console or have already started doing something."""
        if (self.cfg.get("start_screen", "home") != "home" or SAFE_MODE or self.locked or self._quitting or self.overlay
                or self.prompt_mode or self.player or self.entry.get() or self.root.state() == "withdrawn"
                or not self.player_backend()):
            return
        try:
            self.open_browser(count=False)
        except Exception:                                 # the console is right there, so never stop on this
            self._log_error()

    def _boot_text(self):
        self.w("\n")
        if self.cfg.get("motd"):
            self.line(self.cfg["motd"], "ai")
        quotes = self.cfg.get("splash_quotes") or []
        if quotes:
            self.line(random.choice(quotes), "info")
        favs = self.cfg.get("favorites", [])
        self.w("  favorites  ", "dim")
        if favs:
            for i, f in enumerate(favs, 1):
                self.w(f"{i}", "dim")
                self.w(f" {f}   ", "info")
            self.w("\n")
        else:
            self.w("none yet — fav add <app>\n", "dim")
        self._boot_done = True
        if self._scan_msg:
            self.line(self._scan_msg, "dim")
        open_todos = [t for t in self.cfg.get("todos", []) if not (isinstance(t, dict) and t.get("done"))]
        if open_todos:
            self.line(f"{len(open_todos)} open todo{'s' if len(open_todos) != 1 else ''} — type todo to see them", "dim")
        if not self.cfg.get("gemini_api_key"):
            self.line("AI is off until you add a Gemini key: apikey set", "dim")
        self.w("  type ", "dim")
        self.w("help", "info")
        self.w(" (or F1) to find anything, or just type an app name. Tab completes.\n", "dim")
        self._refresh_esc_label()

    def _scan_job(self):
        t0 = time.time()
        self._apps_sig = apps_signature()
        apps = scan_apps()
        if not self.apps_ready:                       # usable right away; Store apps take a second or two more
            self.call(self._scan_first, dict(apps))
        self.call(self._scan_done, self._with_store_apps(apps), time.time() - t0)

    def _with_store_apps(self, apps):
        try:
            store = scan_store_apps()
            self._store_apps = store
        except Exception:
            self._log_error()
            store = getattr(self, "_store_apps", {})  # keep the last good list rather than losing them
        for name, target in store.items():
            apps.setdefault(name, target)
        return apps

    def _scan_first(self, apps):
        if not self.apps_ready:
            self.apps, self.apps_ready = apps, True

    def _apps_tick(self):
        """Every minute: notice apps being installed or removed and update the list."""
        if not self.apps_ready or getattr(self, "_apps_busy", False) or getattr(self, "_apps_sig", None) is None:
            return
        self._apps_busy = True

        def work():
            try:
                sig = apps_signature()
                if sig != self._apps_sig:
                    apps = self._with_store_apps(scan_apps())
                    self._apps_sig = sig
                    self.call(self._apps_changed, apps)
            except Exception:
                self._log_error()
            finally:
                self._apps_busy = False
        threading.Thread(target=work, daemon=True).start()

    def _apps_changed(self, apps):
        new = sorted(set(apps) - set(self.apps))
        self.apps = apps
        if new:
            self.toast("New app" if len(new) == 1 else f"{len(new)} new apps", ", ".join(new[:4]) + ("…" if len(new) > 4 else ""))

    def _scan_done(self, apps, secs):
        self.apps, self.apps_ready = apps, True
        msg = f"found {len(apps)} apps in {secs:.1f}s"
        if self._boot_done:
            self.line(msg, "dim")
        else:
            self._scan_msg = msg

    # ── Lock screen ───────────────────────────────────────────────────────────

    def show_lock(self):
        if self.locked:
            return
        self.close_overlay(_returning=False)
        self.dismiss_banner()
        if self.prompt_mode:
            self._end_prompt()
        self.locked = True
        self.vault_master = None
        self.player_set_visible(False)
        self.browser_set_visible(False)
        self.show_window(sound=False)
        self.apply_window_mode()
        if self.booted:
            self.ui_sound.play("lock")
        P = self.P
        c = tk.Canvas(self.root, bg=P["bg"], highlightthickness=0)
        c.place(in_=self.root, x=0, y=0, relwidth=1, relheight=1)
        tk.Misc.lift(c)
        self.root.update_idletasks()
        W, H = max(self.root.winfo_width(), 500), max(self.root.winfo_height(), 400)
        cx = W // 2
        f_clock = tkfont.Font(self.root, family=self.family, size=max(30, int(self.f_main.cget("size")) * 4), weight="bold")
        llh = self.f_logo.metrics("linespace")
        for i, ln in enumerate(LOGO):
            c.create_text(cx, H * 0.12 + i * llh, text=ln, font=self.f_logo, fill=P["dim"], tags="logo")
        clock_y = H * 0.12 + len(LOGO) * llh + f_clock.metrics("linespace") * 0.9
        clock = c.create_text(cx, clock_y, text="", font=f_clock, fill=P["fg"])
        date = c.create_text(cx, clock_y + f_clock.metrics("linespace") * 0.65, text="", font=self.f_main, fill=P["dim"])
        field_y = clock_y + f_clock.metrics("linespace") * 0.65 + 90
        c.create_text(cx, field_y - 34, text="LOCKED  ·  ENTER PASSWORD", font=self.f_small, fill=P["dim"])
        ent = tk.Entry(c, show="•", bg=P["bar"], fg=P["fg"], insertbackground=P["fg"], font=self.f_main,
                       relief="flat", width=26, justify="center", highlightthickness=1,
                       highlightcolor=P["fg"], highlightbackground=P["dim"])
        ent_id = c.create_window(cx, field_y, window=ent, height=self.f_main.metrics("linespace") + 16)
        msg = c.create_text(cx, field_y + 46, text="", font=self.f_bold, fill=P["err"])
        sub = c.create_text(cx, field_y + 72, text="", font=self.f_small, fill=P["dim"])
        c.create_text(cx, H - 36, text="password or recovery key  ·  enter to unlock", font=self.f_small, fill=P["dim"])
        for y in range(0, H, 3):
            c.create_line(0, y, W, y, fill=mix_color(P["bg"], "#000000", 0.55), tags="scan")
        sweep = c.create_rectangle(0, -6, W, -3, fill=mix_color(P["bg"], P["fg"], 0.1), outline="")
        self.lock_ui = {"frame": c, "canvas": c, "entry": ent, "ent_id": ent_id, "msg": msg, "sub": sub,
                        "clock": clock, "date": date, "sweep": sweep, "busy": False, "font": f_clock,
                        "cx": cx, "field_y": field_y, "W": W, "H": H, "t0": time.time(), "anim": None}
        ent.bind("<Return>", self._try_unlock)
        ent.bind("<Tab>", lambda e: "break")  # don't let focus wander to the prompt underneath
        c.bind("<Button-1>", lambda e: ent.focus_force())
        self.root.attributes("-topmost", True)
        if self.cfg.get("strict_lock", True):
            self._block_keys()
        self._lock_guard()
        self._lock_anim()

    def _lock_anim(self):
        ui = getattr(self, "lock_ui", None)
        if not self.locked or not ui:
            return
        c = ui["canvas"]
        try:
            now = dt.datetime.now()
            c.itemconfigure(ui["clock"], text=now.strftime("%H:%M:%S"))
            c.itemconfigure(ui["date"], text=now.strftime("%A %d %B %Y").lower())
            t = time.time() - ui["t0"]
            y = (t * 140) % (ui["H"] + 300) - 150
            c.coords(ui["sweep"], 0, y, ui["W"], y + 3)
            if ui["busy"] and not ui.get("result"):
                c.itemconfigure(ui["msg"], text="VERIFYING" + "." * (1 + int(t * 4) % 3), fill=self.P["dim"])
        except tk.TclError:
            return
        ui["anim"] = self.root.after(50, self._lock_anim)

    def _lock_guard(self):
        if not self.locked:
            return
        try:
            if self.root.state() == "withdrawn":
                self.show_window(sound=False)
            self.root.lift()
            if self.root.focus_get() is not self.lock_ui["entry"]:
                self.lock_ui["entry"].focus_force()
        except (tk.TclError, KeyError):
            pass
        self.root.after(400, self._lock_guard)

    def _try_unlock(self, _=None):
        ui = self.lock_ui
        if ui["busy"]:
            return "break"
        pw = ui["entry"].get()
        ui["entry"].delete(0, "end")
        if not pw:
            return "break"
        ui["busy"], ui["result"] = True, None
        ui["canvas"].itemconfigure(ui["sub"], text="")
        stored, rec = self.cfg.get("lock_hash", ""), self.cfg.get("recovery_hash", "")

        def check():  # scrypt takes ~50ms; keep it off the UI thread
            if verify_password(pw, stored):
                self.call(self._unlocked_by_password, pw, stored)
            elif rec and (verify_password(normalize_recovery(pw), rec) or verify_password(pw, rec)):
                self.call(self._unlocked_by_recovery, pw)
            else:
                time.sleep(0.6)  # slows down guessing
                self.call(self._unlock_failed)
        threading.Thread(target=check, daemon=True).start()
        return "break"

    def _unlock_failed(self):
        ui = self.lock_ui
        ui["busy"], ui["result"] = False, "denied"
        c, P = ui["canvas"], self.P
        self.ui_sound.play("denied")
        c.itemconfigure(ui["msg"], text="ACCESS DENIED", fill=P["err"])
        c.itemconfigure(ui["sub"], text="that's not the password or recovery key")
        offsets = [-18, 16, -12, 10, -6, 4, 0]

        def shake(i=0):
            try:
                c.coords(ui["ent_id"], ui["cx"] + offsets[i], ui["field_y"])
                c.itemconfigure(ui["msg"], fill=P["err"] if i % 2 == 0 else P["bg"])
            except tk.TclError:
                return
            if i + 1 < len(offsets):
                self.root.after(40, shake, i + 1)
            else:
                c.itemconfigure(ui["msg"], fill=P["err"])
        shake()

    def _close_lock(self, then=None):
        ui = getattr(self, "lock_ui", None)

        def finish():
            self.locked = False
            self.apply_window_mode()
            self._unblock_keys()
            self.root.attributes("-topmost", bool(self.cfg.get("topmost")))
            try:
                ui["frame"].destroy()
            except (tk.TclError, KeyError, TypeError):
                pass
            self.focus_entry()
            self.player_set_visible(True)
            if then:
                then()
        if not ui or "canvas" not in ui:
            finish()
            return
        ui["result"] = "granted"
        c, P = ui["canvas"], self.P
        self.ui_sound.play("granted")
        try:
            c.itemconfigure(ui["msg"], text="ACCESS GRANTED", fill=P["fg"])
            c.itemconfigure(ui["sub"], text="")
            bar = c.create_text(ui["cx"], ui["field_y"] + 74, text=meter(0, 28), font=self.f_main, fill=P["fg"])
        except tk.TclError:
            finish()
            return
        start = time.time()

        def fill():
            k = min(1.0, (time.time() - start) / 0.6)
            try:
                c.itemconfigure(bar, text=meter(k, 28))
            except tk.TclError:
                finish()
                return
            if k < 1.0:
                self.root.after(30, fill)
            else:
                self.root.after(180, finish)
        fill()

    def _after_unlock(self, fn):
        if self.booted:
            fn()
        else:
            self.boot(then=fn)

    def _unlocked_by_password(self, pw, stored):
        if Fernet:
            self.vault_master = unwrap_key(self.cfg.get("vault_keys", {}).get("pw"), pw)
        legacy = is_legacy_hash(stored)

        def done():
            if legacy:
                self.line("Your lock was upgraded to salted scrypt hashing.", "good")
                self._migrate_legacy_vault(stored)
                self.set_password(pw, fresh_recovery=True)
        self._close_lock(then=lambda: self._after_unlock(done))

    def _unlocked_by_recovery(self, key):
        stored = self.cfg.get("lock_hash", "")
        if Fernet:
            self.vault_master = unwrap_key(self.cfg.get("vault_keys", {}).get("recovery"), normalize_recovery(key))

        def done():
            self.line("Recovery key accepted. Choose a new password (Esc keeps the old one).", "good")
            if is_legacy_hash(stored):
                self._migrate_legacy_vault(stored)
            self._ask_new_password(fresh_recovery=True)
        self._close_lock(then=lambda: self._after_unlock(done))

    def _block_keys(self):
        """Strict lock: swallow the Windows key and Alt+Tab while locked (needs `keyboard`)."""
        if not keyboard or self.blocked_keys:
            return
        for key in ("left windows", "right windows"):
            try:
                keyboard.block_key(key)
                self.blocked_keys.append(("key", key))
            except Exception:
                pass
        for combo in ("alt+tab", "alt+f4", "alt+esc"):
            try:
                self.blocked_keys.append(("hk", keyboard.add_hotkey(combo, lambda: None, suppress=True)))
            except Exception:
                pass

    def _unblock_keys(self):
        # Only removes what the lock added, so the show/hide hotkey keeps working.
        for kind, h in self.blocked_keys:
            try:
                keyboard.unblock_key(h) if kind == "key" else keyboard.remove_hotkey(h)
            except Exception:
                pass
        self.blocked_keys = []

    # ── Passwords & vault plumbing ────────────────────────────────────────────

    def _ask_new_password(self, fresh_recovery=False):
        def first(pw):
            if len(pw) < 4:
                self.line("Use at least 4 characters. Nothing changed.", "err")
                return

            def second(pw2):
                if pw2 != pw:
                    self.line("Those didn't match. Nothing changed.", "err")
                    return
                self.set_password(pw, fresh_recovery)
            self.ask("repeat password: ", second, secret=True)
        self.ask("new password: ", first, secret=True)

    def set_password(self, pw, fresh_recovery=False):
        cfg = self.cfg
        cfg["lock_hash"] = hash_password(pw)
        keys = cfg.setdefault("vault_keys", {})
        if Fernet:
            if self.vault_master is None and not cfg.get("vault"):
                self.vault_master = Fernet.generate_key()
            if self.vault_master is not None:
                keys["pw"] = wrap_key(self.vault_master, pw)
        need_recovery = fresh_recovery or not cfg.get("recovery_hash") or is_legacy_hash(cfg["recovery_hash"])
        if Fernet and self.vault_master is not None and not keys.get("recovery"):
            need_recovery = True
        if need_recovery:
            rk = new_recovery_key()
            cfg["recovery_hash"] = hash_password(normalize_recovery(rk))
            if Fernet and self.vault_master is not None:
                keys["recovery"] = wrap_key(self.vault_master, normalize_recovery(rk))
        if self.save():
            self.line("Password saved. Lock with: lock now", "good")
            if need_recovery:
                self.w("  recovery key  ", "dim")
                self.w(f"{rk}\n", "bold")
                self.line("Write this down somewhere safe. It's shown only once and unlocks ARCH and the vault.", "dim")

    def _migrate_legacy_vault(self, legacy_hash):
        old = {k: v for k, v in self.cfg.get("vault", {}).items() if isinstance(v, str) and not v.startswith("v2:")}
        if not old:
            return
        if not Fernet:
            self.line(f"{len(old)} vault entries use the old weak format. Install `cryptography` to upgrade them.", "err")
            return
        if self.vault_master is None:
            self.vault_master = Fernet.generate_key()
        moved = 0
        for name, value in old.items():
            try:
                self.cfg["vault"][name] = vault_encrypt(self.vault_master, legacy_vault_decrypt(value, legacy_hash))
                moved += 1
            except Exception:
                pass
        if moved:
            self.line(f"Re-encrypted {moved} vault entr{'y' if moved == 1 else 'ies'} with real encryption.", "good")
        if moved < len(old):
            self.line(f"{len(old) - moved} entries couldn't be read and were left as they were.", "err")

    def with_vault(self, fn):
        """Run fn once the vault key is available, asking for the password if needed."""
        if not Fernet:
            self.line("The vault needs the cryptography package: pip install cryptography", "err")
            return
        if not self.cfg.get("lock_hash"):
            self.line("Set a password first; it protects the vault: lock set", "err")
            return
        if self.vault_master is not None:
            fn()
            return

        def got(pw):
            if not verify_password(pw, self.cfg["lock_hash"]):
                self.line("Wrong password.", "err")
                return
            keys = self.cfg.setdefault("vault_keys", {})
            self.vault_master = unwrap_key(keys.get("pw"), pw)
            if self.vault_master is None:
                if any(isinstance(v, str) and v.startswith("v2:") for v in self.cfg.get("vault", {}).values()):
                    self.line("The vault key couldn't be opened with this password.", "err")
                    return
                self.vault_master = Fernet.generate_key()
                self.set_password(pw)
            fn()
        self.ask("password: ", got, secret=True)

    # ── Background ticks ──────────────────────────────────────────────────────

    def _tick(self):
        now = time.time()
        self.clock_lbl.configure(text=dt.datetime.now().strftime("%a %d %b  %H:%M:%S"))
        if int(now) % 2 == 0:
            self._sample_stats()
        self._check_timers(now)
        self._check_cron()
        self._focus_tick()
        self._vault_autolock()
        if int(now) % 60 == 0 and self.booted:
            self._cal_tick()
            self._deals_tick(now)
            self._theme_auto_tick()
            self._apps_tick()
        if int(now) % 15 == 3 and self.booted:
            self._friends_tick(now)
        if int(now) % 15 == 7 and self.booted:
            self._play_tick(now)
        if (self.booted and not self.index_building and now - self.launch_time > 8 and self.root.state() != "withdrawn"
                and (not self.index_ready or now - self.index_time > 7200)):
            self.build_index()
        if self.booted and int(now) % 900 == 0:
            self.trim_memory()
        if self.booted and self.cfg.get("steam_watch") and now - float(self.cfg.get("steam_watch_at") or 0) > 6 * 3600 \
                and now - self.launch_time > 30:
            self._steam_watch_check()
        if IS_WIN and self.booted and self.root.state() != "withdrawn":
            if int(now) % 2 == 0:
                self._refresh_strip()
            if int(now) % 5 == 0:
                self._poll_np()
        if (self.booted and self.cfg.get("update_check", True) and now - self.launch_time > 20
                and now - float(self.cfg.get("last_update_check") or 0) > UPDATE_EVERY and not self.cfg.get("play_active")):
            self._background_update_check()
        idle = self.cfg.get("inactivity_screensaver", 0) or 0
        if (idle and not self.locked and not self.overlay and not self.prompt_mode
                and self.root.state() != "withdrawn" and now - self.last_activity > idle):
            self.matrix(screensaver=True)
        self._refresh_status()
        self.root.after(1000 - int((time.time() % 1) * 1000) + 5, self._tick)

    def _stats_wanted(self):
        """CPU/RAM are only measured while something shows them (monitor window, dashboard)."""
        if self.overlay and self.overlay.get("kind") == "dash":
            return True
        return any(w.alive and w.spec["app"] == "monitor" for w in self.app_wins.values())

    def _sample_stats(self, force=False):
        if not psutil or not (force or self._stats_wanted()):
            return
        try:
            self.cpu_hist.append(psutil.cpu_percent(None))
            self.ram_hist.append(psutil.virtual_memory().percent)
        except Exception:
            pass

    def _refresh_status(self):
        parts = []
        now = time.time()
        busy = [j for j in self.jobs if j != "scan"]
        if busy:
            parts.append(f"{SPINNER[self._spin % len(SPINNER)]} {', '.join(busy)}")
        for t in self.timers:
            parts.append(f"⏲ {t['label'] or 'timer'} {fmt_secs(t['end'] - now)}")
        if self.focus:
            f = self.focus
            parts.append(f"◎ focus {fmt_secs(f['end'] - now)}" + (f" · {f['label']}" if f["label"] and f["label"] != "pomodoro" else ""))
        if self.pomo:
            p = self.pomo
            span = p.get("span") or p["work"] * 60
            done = 1 - max(0.0, p["end"] - now) / span
            parts.append(f"◷ {p['phase']} {meter(done, 10)} {fmt_secs(p['end'] - now)}  #{p['count'] + 1}")
        if self.stopwatch:
            parts.append(f"⏱ {fmt_secs(self._sw_elapsed())}")
        if self.macro_rec:
            parts.append(f"● rec {self.macro_rec[0]}")
        if self.player:
            parts.append(f"▶ {self.player['state']['title'][:34]}")
        elif self.np_info:
            np_ = self.np_info
            parts.append(f"♪ {np_['title'][:30]}" + (f" – {np_['artist'][:20]}" if np_.get("artist") else ""))
        if self.unread_events:
            parts.append(f"✉ {self.unread_events}")
        self.status_lbl.configure(text="   ".join(parts))

    def _refresh_esc_label(self):
        self.esc_lbl.configure(text="esc hides" if self.hotkey_handle is not None else "esc quits")

    def _sw_elapsed(self):
        sw = self.stopwatch
        return sw["acc"] + (time.time() - sw["start"] if sw["start"] else 0)

    def notify(self, text):
        """Surface something even if ARCH is hidden: show the window, a flashing banner and a melody."""
        self.show_window(sound=False)
        self.line(text, "bold")
        self.event(text.lstrip("⏲◷ "), "alarm")
        self.ui_sound.play("alarm")
        self.show_banner(text)

    def show_banner(self, text, seconds=10):
        self.dismiss_banner()
        P = self.P
        b = tk.Canvas(self.body, height=70, bg=P["fg"], highlightthickness=0, cursor="hand2")
        b.place(in_=self.body, x=0, y=0, relwidth=1)
        tk.Misc.lift(b)
        msg = b.create_text(32, 30, text=text.upper(), anchor="w", fill=P["bg"], font=self.f_big)
        hint = b.create_text(0, 30, text="any key to dismiss", anchor="e", fill=P["bg"], font=self.f_small)
        bar = b.create_rectangle(0, 64, 0, 70, fill=P["bg"], outline="")
        b.bind("<Button-1>", lambda e: self.dismiss_banner())
        start = time.time()
        self.banner = {"w": b, "after": None, "start": start}

        def step():
            if not self.banner or self.banner["w"] is not b:
                return
            t = time.time() - start
            W = max(b.winfo_width(), 200)
            b.coords(hint, W - 28, 30)
            on = t > 3.2 or int(t / 0.32) % 2 == 0
            b.configure(bg=P["fg"] if on else P["info"])
            b.coords(bar, 0, 64, W * max(0.0, 1 - t / seconds), 70)
            if t >= seconds:
                self.dismiss_banner()
                return
            self.banner["after"] = self.root.after(50, step)
        step()

    def dismiss_banner(self):
        bn, self.banner = self.banner, None
        if bn:
            if bn.get("after"):
                try:
                    self.root.after_cancel(bn["after"])
                except tk.TclError:
                    pass
            try:
                bn["w"].destroy()
            except tk.TclError:
                pass

    def _check_timers(self, now):
        for t in [t for t in self.timers if t["end"] <= now]:
            self.timers.remove(t)
            self.notify(f"⏲ time's up{': ' + t['label'] if t['label'] else ''}")
        p = self.pomo
        if p and p["end"] <= now:
            if p["phase"] == "focus":
                p["count"] += 1
                self.bump("pomodoros")
                long_break = p["count"] % 4 == 0
                mins = p["long"] if long_break else p["short"]
                p.update(phase="long break" if long_break else "break", end=now + mins * 60, span=mins * 60)
                self.notify(f"◷ focus session {p['count']} done. {mins:g} minute break.")
                if self.focus and self.focus.get("pomo"):
                    self.end_focus(quiet=True)
            else:
                p.update(phase="focus", end=now + p["work"] * 60, span=p["work"] * 60)
                self.notify("◷ break's over. Back to focus.")
                if self.cfg.get("focus_with_pomo"):
                    self.start_focus(int(p["work"]), "pomodoro", from_pomo=True)

    def _check_cron(self):
        now = dt.datetime.now()
        for i, job in enumerate(self.cfg.get("cron_jobs", [])):
            if not isinstance(job, dict) or not job.get("cmd"):
                continue
            key = f"{i}:{job['cmd']}"
            st = self.cron_state.setdefault(key, {"last": time.time(), "day": None})
            if job.get("every"):
                if time.time() - st["last"] >= float(job["every"]) * 60:
                    st["last"] = time.time()
                    self._run_cron(job)
            elif job.get("at") and now.strftime("%H:%M") == job["at"] and st["day"] != now.date():
                st["day"] = now.date()
                self._run_cron(job)

    def _run_cron(self, job):
        if self.locked:
            return
        self.w("\n")
        self.w("cron ▸ ", "dim")
        self.event(f"ran {job['cmd']}", "cron")
        self.execute(job["cmd"])

    def _clip_changed(self):
        if not IS_WIN:
            return True
        try:
            import ctypes
            seq = ctypes.windll.user32.GetClipboardSequenceNumber()
        except Exception:
            return True
        if seq == getattr(self, "_clip_seq", None):
            return False
        self._clip_seq = seq
        return True

    def _poll_clipboard(self):
        if not self._clip_changed():
            self.root.after(1500, self._poll_clipboard)
            return
        try:
            val = self.root.clipboard_get()
            if val and val != self._last_clip:
                self._last_clip = val
                if val != self._skip_clip and len(val) < 20000:
                    if val in self.clip_history:
                        self.clip_history.remove(val)
                    self.clip_history.append(val)
                    del self.clip_history[:-20]
        except tk.TclError:
            pass
        if self.root.winfo_exists():
            self.root.after(1500, self._poll_clipboard)

    def copy_to_clipboard(self, text, secret=False):
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.root.update_idletasks()
        if secret:
            self._skip_clip = text
            self._last_clip = text

            def wipe():
                try:
                    if self.root.clipboard_get() == text:
                        self.root.clipboard_clear()
                        self.root.clipboard_append("")
                except tk.TclError:
                    pass
            self.root.after(30000, wipe)

    # ── Hotkey & single instance ──────────────────────────────────────────────

    def _register_hotkey(self):
        if keyboard and self.hotkey_handle is not None:
            try:
                keyboard.remove_hotkey(self.hotkey_handle)
            except Exception:
                pass
        self.hotkey_handle = None
        combo = self.cfg.get("hotkey")
        if keyboard and combo:
            try:
                self.hotkey_handle = keyboard.add_hotkey(combo, lambda: self.call(self._hotkey_pressed))
            except Exception:
                self.hotkey_handle = None
        self._refresh_esc_label()

    def _instance_listener(self, sock):
        while True:
            try:
                conn, _ = sock.accept()
                with conn:
                    if conn.recv(16).startswith(b"show"):
                        self.call(self.show_window)
            except OSError:
                return

    # ── Matrix rain / screensaver ─────────────────────────────────────────────

    def matrix(self, screensaver=False):
        P = self.P
        c = tk.Canvas(self.root, bg="#000000", highlightthickness=0)
        try:
            c.configure(cursor="none")
        except tk.TclError:
            pass
        ov = self.open_overlay("screensaver" if screensaver else "matrix", c, cover_all=True)
        c.bind("<Button-1>", lambda e: self.close_overlay())
        self.root.update_idletasks()
        W, H = max(self.root.winfo_width(), 200), max(self.root.winfo_height(), 200)
        cw = int(max(self.f_main.measure("0"), 8) * 1.5)
        ch = self.f_main.metrics("linespace")
        cols = W // cw
        rows = H // ch + 1
        chars = "ｱｲｳｴｵｶｷｸｹｺｻｼｽｾｿﾀﾁﾂﾃﾄ0123456789ABCDEF<>/\\|=+*"
        drops = [random.randint(-rows, 0) for _ in range(cols)]
        trails = [deque() for _ in range(cols)]
        trail_len = max(8, rows // 3)
        if not screensaver:
            c.create_text(W // 2, H - 24, text="esc or click to exit", fill=P["dim"], font=self.f_small)

        def step():
            if self.overlay is not ov:
                return
            for i in range(cols):
                if drops[i] >= 0:
                    if trails[i]:
                        c.itemconfigure(trails[i][-1], fill=P["fg"] if P["fg"] != "#ffffff" else "#88ff88")
                    if len(trails[i]) > 3:
                        c.itemconfigure(trails[i][-4], fill=P["dim"])
                    tid = c.create_text(i * cw + cw // 2, drops[i] * ch, text=random.choice(chars),
                                        fill="#e8ffe8", font=self.f_main)
                    trails[i].append(tid)
                    if len(trails[i]) > trail_len:
                        c.delete(trails[i].popleft())
                drops[i] += 1
                if drops[i] > rows + trail_len and random.random() > 0.9:
                    for tid in trails[i]:
                        c.delete(tid)
                    trails[i].clear()
                    drops[i] = random.randint(-rows // 2, 0)
            ov["after"] = self.root.after(55, step)
        step()

    # ── Dashboard ─────────────────────────────────────────────────────────────

    def dashboard(self):
        if not psutil:
            self.line("The dashboard needs psutil: pip install psutil", "err")
            return
        P = self.P
        c = tk.Canvas(self.body, bg=P["bg"], highlightthickness=0)
        ov = self.open_overlay("dash", c)
        state = {"procs": [], "net": None, "busy": False}

        def gather():
            try:
                procs = []
                for p in psutil.process_iter(["name", "cpu_percent", "memory_info"]):
                    info = p.info
                    if info.get("memory_info"):
                        procs.append((info.get("cpu_percent") or 0, info["memory_info"].rss, info.get("name") or "?"))
                procs.sort(reverse=True)
                state["procs"] = procs[:8]
            finally:
                state["busy"] = False

        def spark(x, y, w, h, data, label, value):
            c.create_text(x, y - 8, text=label, anchor="sw", fill=P["dim"], font=self.f_small)
            c.create_text(x + w, y - 8, text=value, anchor="se", fill=P["fg"], font=self.f_bold)
            c.create_rectangle(x, y, x + w, y + h, outline=P["dim"])
            grid = mix_color(P["bg"], P["dim"], 0.35)
            for k in range(1, 6):
                c.create_line(x + w * k / 6, y + 1, x + w * k / 6, y + h - 1, fill=grid)
            for k in (0.25, 0.5, 0.75):
                c.create_line(x + 1, y + h * k, x + w - 1, y + h * k, fill=grid)
            pts = []
            data = list(data)
            for i, v in enumerate(data):
                pts += [x + i * w / (len(data) - 1), y + h - (v / 100) * h]
            c.create_line(*pts, fill=P["graph"], width=2, smooth=True)

        def bar(x, y, w, pct, label, right):
            c.create_text(x, y, text=label, anchor="w", fill=P["dim"], font=self.f_small)
            c.create_text(x + w, y, text=right, anchor="e", fill=P["info"], font=self.f_small)
            c.create_rectangle(x, y + 10, x + w, y + 18, outline=P["dim"])
            c.create_rectangle(x, y + 10, x + w * pct / 100, y + 18, outline="", fill=P["graph"])

        def draw():
            if self.overlay is not ov:
                return
            if not state["busy"]:
                state["busy"] = True
                threading.Thread(target=gather, daemon=True).start()
            for item in c.find_all():                  # clear everything except the scanlines
                if "scan" not in c.gettags(item):
                    c.delete(item)
            W = max(c.winfo_width(), 600)
            pad, colw = 40, (W - 120) // 2
            c.create_text(pad, 30, text="dashboard", anchor="w", fill=P["fg"], font=self.f_big)
            c.create_text(W - pad, 30, text="esc to close", anchor="e", fill=P["dim"], font=self.f_small)
            spark(pad, 110, colw, 110, self.cpu_hist, "cpu", f"{self.cpu_hist[-1]:.0f}%")
            vm = psutil.virtual_memory()
            spark(pad + colw + 40, 110, colw, 110, self.ram_hist, "memory",
                  f"{fmt_bytes(vm.used)} / {fmt_bytes(vm.total)}")
            y = 270
            for part in psutil.disk_partitions(all=False)[:4]:
                try:
                    du = psutil.disk_usage(part.mountpoint)
                except Exception:
                    continue
                bar(pad, y, colw, du.percent, f"disk {part.mountpoint}", f"{fmt_bytes(du.free)} free")
                y += 40
            net = psutil.net_io_counters()
            now = time.time()
            if state["net"]:
                t0, s0, r0 = state["net"]
                dtm = max(now - t0, 0.1)
                up, down = (net.bytes_sent - s0) / dtm, (net.bytes_recv - r0) / dtm
                c.create_text(pad, y + 10, text=f"network   ↑ {fmt_bytes(up)}/s   ↓ {fmt_bytes(down)}/s",
                              anchor="w", fill=P["info"], font=self.f_main)
            state["net"] = (now, net.bytes_sent, net.bytes_recv)
            y += 40
            boot = dt.datetime.fromtimestamp(psutil.boot_time())
            up_for = dt.datetime.now() - boot
            c.create_text(pad, y + 10, text=f"uptime    {up_for.days}d {up_for.seconds // 3600}h {up_for.seconds % 3600 // 60}m",
                          anchor="w", fill=P["info"], font=self.f_main)
            try:
                b = psutil.sensors_battery()
            except Exception:
                b = None
            if b:
                bar(pad, y + 40, colw, b.percent, "battery", f"{b.percent:.0f}% {'charging' if b.power_plugged else ''}")
            x2 = pad + colw + 40
            c.create_text(x2, 270, text="top processes", anchor="w", fill=P["dim"], font=self.f_small)
            for i, (cpu, rss, name) in enumerate(state["procs"]):
                yy = 296 + i * (self.f_main.metrics("linespace") + 4)
                c.create_text(x2, yy, text=name[:28], anchor="w", fill=P["fg"], font=self.f_main)
                c.create_text(x2 + colw - 110, yy, text=f"{cpu:5.1f}%", anchor="e", fill=P["info"], font=self.f_main)
                c.create_text(x2 + colw, yy, text=fmt_bytes(rss), anchor="e", fill=P["dim"], font=self.f_main)
            if not state.get("scan"):
                state["scan"] = True
                scan = mix_color(P["bg"], "#000000", 0.5)
                for yy in range(0, max(c.winfo_height(), 600), 3):
                    c.create_line(0, yy, W, yy, fill=scan, tags="scan")
            c.tag_raise("scan")
            ov["after"] = self.root.after(1000, draw)
        self.root.after(30, draw)

    # ── Sticky note ───────────────────────────────────────────────────────────

    def sticky(self):
        if self.overlay and self.overlay["kind"] == "sticky":
            self.close_overlay()
            return
        P = self.P
        frame = tk.Frame(self.body, bg=P["bar"], highlightthickness=1, highlightbackground=P["dim"])
        self.close_overlay()
        frame.place(in_=self.body, relx=1.0, x=-30, y=20, anchor="ne", width=380, height=320)
        self.overlay = {"kind": "sticky", "widget": frame, "after": None}
        tk.Label(frame, text="sticky   (sticky again to close)", bg=P["bar"], fg=P["dim"],
                 font=self.f_small, anchor="w").pack(fill="x", padx=10, pady=(8, 0))
        txt = tk.Text(frame, bg=P["bar"], fg=P["fg"], insertbackground=P["fg"], font=self.f_main,
                      relief="flat", wrap="word", padx=10, pady=8, highlightthickness=0)
        txt.pack(fill="both", expand=True)
        txt.insert("1.0", self.cfg.get("sticky", ""))
        pending = {"id": None}

        def persist():
            self.cfg["sticky"] = txt.get("1.0", "end-1c")
            self.save()

        def changed(_=None):
            if pending["id"]:
                self.root.after_cancel(pending["id"])
            pending["id"] = self.root.after(800, persist)
        txt.bind("<KeyRelease>", changed)
        txt.bind("<Escape>", lambda e: (self.close_overlay(), "break")[1])
        self.overlay["on_close"] = persist
        txt.focus_force()

    # ── Launching ─────────────────────────────────────────────────────────────

    def _remote_may_open(self, target):
        """From the phone remote, only apps ARCH found itself may be opened, never an arbitrary file:
        otherwise a file uploaded from the phone could be run by typing its path."""
        if not self._remote_ctx:
            return True
        on_desktop = any(os.path.normcase(str(target)).startswith(os.path.normcase(d) + os.sep) for d in desktop_folders())
        if target in getattr(self, "apps", {}).values() and not on_desktop:    # anyone can drop a file on the Desktop
            return True
        self.line("Files can't be opened from the phone remote. Open it on the PC.", "err")
        return False

    def launch(self, name, target):
        if not self._remote_may_open(target):
            return
        try:
            open_target(target)
        except Exception as e:
            self.line(f"Couldn't open {name}: {e}", "err")
            return
        self.ui_sound.play("launch")
        self.progress_line("launching", name)
        log = self.cfg.setdefault("launch_log", [])
        log.append({"app": name, "t": dt.datetime.now().isoformat(timespec="seconds")})
        del log[:-500]
        self.save()
        self.bump("launches")
        if self.cfg.get("autoclose"):
            self.root.after(300, self.hide_window)

    def progress_line(self, verb, name, dur=0.45, width=16):
        """Writes '▸ launching chrome ░░░░' and sweeps the bar full in place."""
        o = self.out
        self.w("  ▸ ", "dim")
        self.w(f"{verb} ", "dim")
        self.w(f"{name}  ", "info")
        mark = f"prog{time.time_ns()}"
        o.mark_set(mark, "end-1c")
        o.mark_gravity(mark, "left")
        self.w("░" * width + "\n", "dim")
        gen = self._out_gen

        def step(k=1):
            if gen != self._out_gen:
                return
            try:
                o.configure(state="normal")
                o.delete(mark, f"{mark}+{width}c")
                o.insert(mark, "▓" * k + "░" * (width - k), "info" if k < width else "good")
                o.configure(state="disabled")
            except tk.TclError:
                return
            if k < width:
                self.root.after(int(dur * 1000 / width), step, k + 1)
            else:
                try:
                    o.mark_unset(mark)
                except tk.TclError:
                    pass
        self.root.after(int(dur * 1000 / width), step)

    def open_url(self, url):
        if not re.match(r"^[a-z][a-z0-9+.-]*:", url, re.I):
            url = "https://" + url
        self.ui_sound.play("launch")
        self.progress_line("opening", url if len(url) < 70 else url[:67] + "…", dur=0.35)
        try:
            open_target(url)
        except Exception as e:
            self.line(f"Couldn't open it: {e}", "err")

    def resolve_app(self, name):
        name = name.strip().lower()
        if name in self.apps:
            return name
        n = _norm_name(name)
        if n in self.apps:
            return n
        matches = fuzzy_match(n, self.apps, 5)
        if matches and fuzzy_score(n, matches[0]) >= 400:
            return matches[0]
        return None

    def fallback(self, text):
        word, _, rest = text.partition(" ")
        key = word.lower()
        aliases = self.cfg.get("aliases", {})
        if key in aliases:
            target = aliases[key]
            if "{q}" in target:
                if not rest:
                    self.line(f"{key} needs something to search for: {key} <words>", "err")
                    return
                self.open_url(target.replace("{q}", urllib.parse.quote_plus(rest)))
            elif looks_like_url(target) or re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I):
                self.open_url(target)
            else:
                if self._alias_depth > 5:
                    self.line("Alias loop detected.", "err")
                    return
                self._alias_depth += 1
                try:
                    self.execute(f"{target} {rest}".strip(), echo=False)
                finally:
                    self._alias_depth -= 1
            return
        if not rest and key.isdigit():
            favs = self.cfg.get("favorites", [])
            if 1 <= int(key) <= len(favs):
                self.execute(favs[int(key) - 1], echo=False)
                return
        if not self.apps_ready:
            self.line("Still scanning apps, try again in a second.", "dim")
            return
        app = self.resolve_app(text)
        if app:
            self.launch(app, self.apps[app])
            return
        if looks_like_url(text) and " " not in text:
            self.open_url(text)
            return
        p = expand_path(text)
        if (os.sep in text or "/" in text) and os.path.exists(p):
            self.launch(os.path.basename(p) or p, p)
            return
        self.w("  no command or app called ", "err")
        self.w(f"{word}", "bold")
        sugg = difflib.get_close_matches(key, list(COMMANDS) + list(CMD_ALIASES), 2, 0.6)
        sugg += [a for a in fuzzy_match(_norm_name(text), self.apps, 3) if a not in sugg]
        if sugg:
            self.w("   did you mean ", "dim")
            self.w(", ".join(sugg[:4]), "info")
        self.w("\n")
        self.line("search the web instead: search " + text, "dim")
