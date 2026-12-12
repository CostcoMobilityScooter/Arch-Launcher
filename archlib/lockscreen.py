"""ARCH · the lock screen: a bare terminal that only takes your password, part of the Arch class (see archlib/main.py)."""

LOCK_FREE_TRIES = 5             # wrong passwords before ARCH makes you wait


def lock_wait(tries):
    """Seconds to wait after this many wrong passwords in a row: nothing at first, then 30, 60, 120, up to 300."""
    return 0 if tries < LOCK_FREE_TRIES else min(300, 30 * 2 ** (tries - LOCK_FREE_TRIES))


def tries_note(tries):
    """What to say after unlocking, for a list of times of wrong passwords (None when there were none)."""
    if not tries:
        return None
    n = len(tries)
    when = dt.datetime.fromtimestamp(tries[-1]).strftime("%H:%M on %a %d %b")
    return (f"1 wrong password was tried while ARCH was locked, at {when}." if n == 1 else
            f"{n} wrong passwords were tried while ARCH was locked, the last at {when}.")


def system_idle():
    """Seconds since the keyboard or mouse was last used in any app, or None if that can't be told."""
    if not IS_WIN:
        return None
    try:
        import ctypes

        class Info(ctypes.Structure):
            _fields_ = [("size", ctypes.c_uint), ("time", ctypes.c_uint)]
        i = Info(ctypes.sizeof(Info), 0)
        if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(i)):
            return None
        return ((ctypes.windll.kernel32.GetTickCount() - i.time) & 0xffffffff) / 1000
    except Exception:
        return None


def caps_lock_on():
    if not IS_WIN:
        return False
    try:
        import ctypes
        return bool(ctypes.windll.user32.GetKeyState(0x14) & 1)
    except Exception:
        return False


class _LockMixin:
    def show_lock(self):
        if self.locked:
            return
        page_open = bool(self.browser and self.overlay and self.overlay.get("kind") == "browser")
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
        f = tk.Frame(self.root, bg=P["bg"])
        f.place(in_=self.root, x=0, y=0, relwidth=1, relheight=1)
        tk.Misc.lift(f)
        pad = {"anchor": "w", "padx": 28}
        msg = tk.Label(f, bg=P["bg"], fg=P["fg"], font=self.f_main, justify="left", bd=0, padx=0, text="ARCH is locked. Type your password.")
        msg.pack(pady=(24, 0), **pad)
        row = tk.Frame(f, bg=P["bg"])
        row.pack(fill="x", pady=(4, 0), **pad)
        tk.Label(row, text=self.cfg.get("prompt_text", "arch~$ "), bg=P["bg"], fg=P["fg"], font=self.f_bold, bd=0, padx=0).pack(side="left")
        ent = tk.Entry(row, show="•", bg=P["bg"], fg=P["fg"], insertbackground=P["fg"], font=self.f_main, relief="flat", bd=0,
                       highlightthickness=0, insertwidth=self.f_main.measure("0"))
        ent.pack(side="left", fill="x", expand=True)
        note = tk.Label(f, bg=P["bg"], fg=P["err"], font=self.f_main, justify="left", bd=0, padx=0)
        note.pack(pady=(4, 0), **pad)
        self.lock_ui = {"frame": f, "entry": ent, "msg": msg, "note": note, "said": "", "busy": False, "result": None,
                        "page_open": page_open}
        self._lock_tries, self._lock_until = getattr(self, "_lock_tries", []), getattr(self, "_lock_until", 0)
        ent.bind("<Return>", self._try_unlock)
        ent.bind("<Tab>", lambda e: "break")              # don't let focus wander to the prompt underneath
        for w in (f, row, msg, note):
            w.bind("<Button-1>", lambda e: ent.focus_force())
        self.root.update_idletasks()
        self.root.attributes("-topmost", True)
        if self.cfg.get("strict_lock", True):
            self._block_keys()
        self._lock_guard()
        self._lock_anim()

    def _lock_text(self):
        """The line under the prompt: what went wrong, how long to wait, or that Caps Lock is on."""
        ui, wait = self.lock_ui, self._lock_until - time.time()
        text = ui["said"]
        if ui["busy"]:
            text = ""
        elif wait > 0:
            text = f"Too many wrong tries. Wait {fmt_secs(math.ceil(wait))}."
        elif caps_lock_on():
            text = (text + " " if text else "") + "Caps Lock is on."
        ui["note"].configure(text=text)

    def _lock_anim(self):
        ui = getattr(self, "lock_ui", None)
        if not self.locked or not ui or ui["result"] == "granted":
            return
        try:
            self._lock_text()
        except tk.TclError:
            return
        self.root.after(250, self._lock_anim)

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

    # ── unlocking ──

    def _try_unlock(self, _=None):
        ui = self.lock_ui
        if ui["busy"] or time.time() < self._lock_until:
            return "break"
        pw = ui["entry"].get()
        ui["entry"].delete(0, "end")
        if not pw:
            return "break"
        ui["busy"], ui["result"] = True, None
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
        self._lock_text()
        return "break"

    def _unlock_failed(self):
        ui = self.lock_ui
        ui["busy"], ui["result"] = False, "denied"
        self._lock_tries.append(time.time())
        self._lock_until = time.time() + lock_wait(len(self._lock_tries))
        ui["said"] = "Wrong password. If you forgot it, type your recovery key."
        self.ui_sound.play("denied")
        self._lock_text()

    def _close_lock(self, then=None):
        ui = getattr(self, "lock_ui", None)
        note, self._lock_tries, self._lock_until = tries_note(getattr(self, "_lock_tries", [])), [], 0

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
            if ui and ui.get("page_open") and self.browser:       # back to the page you were on
                self.open_browser(count=False)
            if then:
                then()
            if note:
                self.line(note, "info")
        if not ui:
            finish()
            return
        ui["result"] = "granted"
        self.ui_sound.play("granted")
        try:
            ui["msg"].configure(text="Unlocked.")
            ui["note"].configure(text="")
        except tk.TclError:
            pass
        self.root.after(200, finish)

    # ── locking by itself ──

    def _lock_idle_tick(self):
        """Locks when the PC hasn't been touched for a while, unless you're watching or playing something."""
        mins = int(self.cfg.get("lock_after", 0) or 0)
        if not mins or self.locked or not self.cfg.get("lock_hash"):
            return
        idle = system_idle()
        idle = time.time() - self.last_activity if idle is None else idle
        if idle < mins * 60 or self.player or self.cfg.get("play_active") or self._something_fullscreen():
            return
        self.show_lock()

    def _something_fullscreen(self):
        """A game, presentation or fullscreen video in front (ARCH's own fullscreen window doesn't count)."""
        if not IS_WIN:
            return False
        if screen_busy():
            return True
        try:
            import ctypes
            from ctypes import wintypes
            u32, h = ctypes.windll.user32, foreground_window()
            pid, r, name = wintypes.DWORD(0), wintypes.RECT(), ctypes.create_unicode_buffer(64)
            u32.GetWindowThreadProcessId(wintypes.HWND(h), ctypes.byref(pid))
            u32.GetClassNameW(wintypes.HWND(h), name, 64)
            if not h or pid.value == os.getpid() or name.value in ("Progman", "WorkerW") or u32.IsZoomed(wintypes.HWND(h)):
                return False                                      # ARCH, the desktop, or just a maximized window
            u32.GetWindowRect(wintypes.HWND(h), ctypes.byref(r))
            x, y, w, hh = monitor_rect(h)
            return r.left <= x and r.top <= y and r.right >= x + w and r.bottom >= y + hh
        except Exception:
            return False
