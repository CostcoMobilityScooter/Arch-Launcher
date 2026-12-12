"""ARCH · screenshots (snap) and the clipboard manager window."""


def capture_screen():
    """Windows: the whole virtual screen as (x, y, w, h, RGBA bytes). Uses GDI, no extra packages."""
    import ctypes
    from ctypes import wintypes
    u, g = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")
    x, y = u.GetSystemMetrics(76), u.GetSystemMetrics(77)            # virtual screen (all monitors)
    w, h = u.GetSystemMetrics(78), u.GetSystemMetrics(79)

    class BMI(ctypes.Structure):
        _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
                    ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                    ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG), ("biYPelsPerMeter", wintypes.LONG),
                    ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD)]
    u.GetDC.argtypes, u.GetDC.restype = [wintypes.HWND], wintypes.HDC
    u.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
    g.CreateCompatibleDC.argtypes, g.CreateCompatibleDC.restype = [wintypes.HDC], wintypes.HDC
    g.CreateDIBSection.argtypes = [wintypes.HDC, ctypes.POINTER(BMI), wintypes.UINT, ctypes.POINTER(ctypes.c_void_p),
                                   wintypes.HANDLE, wintypes.DWORD]
    g.CreateDIBSection.restype = wintypes.HBITMAP
    g.SelectObject.argtypes, g.SelectObject.restype = [wintypes.HDC, wintypes.HGDIOBJ], wintypes.HGDIOBJ
    g.BitBlt.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.HDC,
                         ctypes.c_int, ctypes.c_int, wintypes.DWORD]
    g.DeleteObject.argtypes, g.DeleteDC.argtypes = [wintypes.HGDIOBJ], [wintypes.HDC]
    screen = u.GetDC(None)
    dc = g.CreateCompatibleDC(screen)
    bmi = BMI()
    bmi.biSize, bmi.biWidth, bmi.biHeight, bmi.biPlanes, bmi.biBitCount = ctypes.sizeof(BMI), w, -h, 1, 32
    bits = ctypes.c_void_p()
    bmp = g.CreateDIBSection(dc, ctypes.byref(bmi), 0, ctypes.byref(bits), None, 0)
    old = g.SelectObject(dc, bmp)
    g.BitBlt(dc, 0, 0, w, h, screen, x, y, 0x00CC0020 | 0x40000000)   # SRCCOPY | CAPTUREBLT
    bgra = bytearray(ctypes.string_at(bits, w * h * 4))
    g.SelectObject(dc, old)
    g.DeleteObject(bmp)
    g.DeleteDC(dc)
    u.ReleaseDC(None, screen)
    rgba = bytearray(bgra)
    rgba[0::4], rgba[2::4] = bgra[2::4], bgra[0::4]
    rgba[3::4] = b"\xff" * (w * h)
    return x, y, w, h, rgba


def crop_rgba(rgba, w, x0, y0, cw, ch):
    out = bytearray(cw * ch * 4)
    for r in range(ch):
        a = ((y0 + r) * w + x0) * 4
        out[r * cw * 4:(r + 1) * cw * 4] = rgba[a:a + cw * 4]
    return out


def draw_strokes(rgba, w, h, strokes):
    """Paints (hex colour, width, [x0, y0, x1, y1, …]) strokes into an RGBA buffer."""
    for col, wd, pts in strokes:
        px = bytes((int(col[1:3], 16), int(col[3:5], 16), int(col[5:7], 16), 255))
        r = max(1, int(wd) // 2)
        disk = [(dx, dy) for dy in range(-r, r + 1) for dx in range(-r, r + 1) if dx * dx + dy * dy <= r * r]
        for i in range(0, len(pts) - 2, 2):
            x0, y0, x1, y1 = pts[i], pts[i + 1], pts[i + 2], pts[i + 3]
            steps = max(1, int(max(abs(x1 - x0), abs(y1 - y0))))
            for k in range(steps + 1):
                cx, cy = int(x0 + (x1 - x0) * k / steps), int(y0 + (y1 - y0) * k / steps)
                for dx, dy in disk:
                    if 0 <= cx + dx < w and 0 <= cy + dy < h:
                        o = ((cy + dy) * w + cx + dx) * 4
                        rgba[o:o + 4] = px
    return rgba


def set_clipboard_image(w, h, rgba):
    """Windows: put an image on the clipboard (CF_DIB), so it pastes into Discord, Word, Paint…"""
    import ctypes
    import struct
    from ctypes import wintypes
    k, u = ctypes.WinDLL("kernel32"), ctypes.WinDLL("user32")
    k.GlobalAlloc.argtypes, k.GlobalAlloc.restype = [wintypes.UINT, ctypes.c_size_t], wintypes.HGLOBAL
    k.GlobalLock.argtypes, k.GlobalLock.restype = [wintypes.HGLOBAL], ctypes.c_void_p
    k.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    u.SetClipboardData.argtypes, u.SetClipboardData.restype = [wintypes.UINT, wintypes.HANDLE], wintypes.HANDLE
    u.OpenClipboard.argtypes = [wintypes.HWND]
    bgr = bytearray(rgba)                                                 # bottom-up BGRA rows
    bgr[0::4], bgr[2::4] = rgba[2::4], rgba[0::4]
    rows = [bytes(bgr[r * w * 4:(r + 1) * w * 4]) for r in range(h - 1, -1, -1)]
    header = struct.pack("<IiiHHIIiiII", 40, w, h, 1, 32, 0, w * h * 4, 2835, 2835, 0, 0)
    data = header + b"".join(rows)
    mem = k.GlobalAlloc(0x0002, len(data))                               # GMEM_MOVEABLE
    ctypes.memmove(k.GlobalLock(mem), data, len(data))
    k.GlobalUnlock(mem)
    for _ in range(10):
        if u.OpenClipboard(None):
            break
        time.sleep(0.05)
    else:
        raise OSError("the clipboard is busy")
    try:
        u.EmptyClipboard()
        if not u.SetClipboardData(8, mem):                               # CF_DIB
            raise OSError("couldn't put the image on the clipboard")
    finally:
        u.CloseClipboard()


class ClipApp(ArchApp):
    """Everything you've copied, searchable, with pinned snippets."""
    name, glyph, size, kind = "clipboard", "⎘", (420, 420), "doc"

    def build(self, body):
        P = self.P
        top = tk.Frame(body, bg=P["bar"])
        top.pack(fill="x")
        tk.Label(top, text=" ⌕ ", bg=P["bar"], fg=P["dim"], font=self.arch.f_small).pack(side="left")
        self.q = tk.Entry(top, bg=P["bar"], fg=P["fg"], insertbackground=P["fg"], relief="flat",
                          font=self.arch.f_small, highlightthickness=0)
        self.q.pack(side="left", fill="x", expand=True, ipady=5)
        self.q.bind("<KeyRelease>", lambda e: (setattr(self, "sel", 0), self.draw()) if e.keysym not in ("Up", "Down", "Return") else None)
        self.q.bind("<Down>", lambda e: self.move(1))
        self.q.bind("<Up>", lambda e: self.move(-1))
        self.q.bind("<Return>", lambda e: self.use())
        self.q.bind("<Escape>", lambda e: (self.arch.focus_entry(), "break")[1])
        self.c = self.canvas(body)
        self.c.bind("<Double-Button-1>", lambda e: self.use())
        self.c.bind("<Button-3>", self.pin_at)
        self.c.bind("<KeyPress>", self.key)
        self.sel, self.rows = 0, []
        self.win.every(1500, self.draw)

    def items(self):
        pins = self.arch.cfg.setdefault("clip_pins", [])
        hist = [h for h in reversed(self.arch.clip_history) if h not in pins]
        q = self.q.get().lower().strip()
        out = [(t, True) for t in pins] + [(t, False) for t in hist]
        return [x for x in out if not q or q in x[0].lower()]

    def move(self, d):
        self.sel = max(0, min(len(self.items()) - 1, self.sel + d))
        self.draw()
        return "break"

    def key(self, ev):
        if ev.keysym in ("Up", "Down"):
            return self.move(-1 if ev.keysym == "Up" else 1)
        if ev.keysym == "Return":
            return self.use()
        if ev.keysym in ("p", "P"):
            return self.toggle_pin(self.sel)
        if ev.keysym == "Delete":
            items = self.items()
            if items and not items[self.sel][1] and items[self.sel][0] in self.arch.clip_history:
                self.arch.clip_history.remove(items[self.sel][0])
                self.draw()
            return "break"
        if ev.keysym == "Escape":
            self.arch.focus_entry()
            return "break"

    def click(self, ev):
        for y0, y1, i in self.rows:
            if y0 <= ev.y <= y1:
                self.sel = i
                self.draw()
                return

    def pin_at(self, ev):
        for y0, y1, i in self.rows:
            if y0 <= ev.y <= y1:
                self.toggle_pin(i)
                return

    def toggle_pin(self, i):
        items = self.items()
        if not 0 <= i < len(items):
            return "break"
        text, pinned = items[i]
        pins = self.arch.cfg.setdefault("clip_pins", [])
        if pinned:
            pins.remove(text)
        else:
            pins.insert(0, text)
        self.arch.save()
        self.arch.ui_sound.play("tab")
        self.draw()
        return "break"

    def use(self):
        """Copies the chosen entry and hides ARCH, so ctrl+v pastes it where you were."""
        items = self.items()
        if not items:
            return "break"
        text = items[min(self.sel, len(items) - 1)][0]
        self.arch.copy_to_clipboard(text)
        self.arch.toast("Copied", text[:44].replace("\n", " "), "⎘")
        if self.arch.hotkey_handle is not None:
            self.arch.root.after(250, self.arch.hide_window)
        return "break"

    def draw(self):
        c, P = self.c, self.P
        c.delete("all")
        W, H = max(c.winfo_width(), 260), max(c.winfo_height(), 200)
        items = self.items()
        self.sel = max(0, min(self.sel, len(items) - 1))
        self.rows = []
        y, lh = 8, self.arch.f_small.metrics("linespace") * 2 + 12
        maxc = max(10, (W - 50) // max(self.arch.f_small.measure("0"), 1))
        if not items:
            c.create_text(W / 2, H / 2, text="copy something and it shows up here", font=self.arch.f_small, fill=P["dim"])
        for i, (text, pinned) in enumerate(items):
            if y + lh > H - 22:
                break
            on = i == self.sel
            if on:
                c.create_rectangle(4, y - 2, W - 4, y + lh - 6, fill=mix_color(P["bg"], P["fg"], 0.12), outline=P["dim"])
            flat = " ".join(text.split())
            c.create_text(14, y + 2, text="★" if pinned else "·", anchor="nw", font=self.arch.f_small,
                          fill=P["info"] if pinned else P["dim"])
            c.create_text(32, y + 2, text=flat[:maxc] + ("…" if len(flat) > maxc else ""), anchor="nw",
                          font=self.arch.f_small, fill=P["fg"])
            c.create_text(32, y + 2 + self.arch.f_small.metrics("linespace"), anchor="nw", font=self.arch.f_small,
                          fill=P["dim"], text=f"{len(text)} chars" + (f" · {text.count(chr(10)) + 1} lines" if "\n" in text else ""))
            self.rows.append((y - 2, y + lh - 6, i))
            y += lh
        c.create_text(W / 2, H - 10, font=self.arch.f_small, fill=P["dim"],
                      text="enter copy · p or right-click pin · del remove · type to search")


ARCH_APPS["clipboard"] = ClipApp


class _CaptureMixin:
    SNAP_DIR = os.path.join(os.path.expanduser("~"), "Pictures", "ARCH snaps")

    def snap(self, delay=0):
        """Freeze the screen, drag a box, then copy / save / draw."""
        if not IS_WIN:
            self.line("Screenshots work on Windows.", "dim")
            return
        was_shown = self.root.state() != "withdrawn"
        self.hide_window() if was_shown else None

        def grab():
            try:
                shot = capture_screen()
            except Exception as e:
                self._log_error()
                self.show_window()
                self.line(f"Couldn't take a screenshot: {e}", "err")
                return
            self._snap_select(shot, was_shown)
        self.root.after(int(delay * 1000) + 350, grab)

    def _snap_select(self, shot, reshow):
        import tempfile
        x0, y0, w, h, rgba = shot
        tmp = os.path.join(tempfile.gettempdir(), "arch_snap_full.png")
        write_png(tmp, w, h, rgba, level=1)
        top = tk.Toplevel(self.root)
        top.overrideredirect(True)
        top.attributes("-topmost", True)
        top.geometry(f"{w}x{h}+{x0}+{y0}")
        c = tk.Canvas(top, width=w, height=h, highlightthickness=0, cursor="crosshair", bg="black")
        c.pack(fill="both", expand=True)
        img = tk.PhotoImage(file=tmp)
        c.create_image(0, 0, image=img, anchor="nw")
        P = self.P
        st = {"a": None, "b": None, "mode": "select", "strokes": [], "cur": None, "img": img, "bar": []}

        def shade():
            c.delete("shade")
            if not st["a"] or not st["b"]:
                c.create_rectangle(0, 0, w, h, fill="black", stipple="gray50", outline="", tags="shade")
                c.create_text(w / 2, 40, text="drag a box · esc cancels", fill="white", font=self.f_main, tags="shade")
                return
            ax, ay = min(st["a"][0], st["b"][0]), min(st["a"][1], st["b"][1])
            bx, by = max(st["a"][0], st["b"][0]), max(st["a"][1], st["b"][1])
            for r in ((0, 0, w, ay), (0, by, w, h), (0, ay, ax, by), (bx, ay, w, by)):
                c.create_rectangle(*r, fill="black", stipple="gray50", outline="", tags="shade")
            c.create_rectangle(ax, ay, bx, by, outline=P["fg"], width=2, tags="shade")
            c.create_text(ax, ay - 8, anchor="sw", text=f"{bx - ax} × {by - ay}", fill="white", font=self.f_small, tags="shade")

        def toolbar():
            c.delete("bar")
            ax, ay = min(st["a"][0], st["b"][0]), min(st["a"][1], st["b"][1])
            bx, by = max(st["a"][0], st["b"][0]), max(st["a"][1], st["b"][1])
            st["bar"] = []
            tx, ty = bx, by + 10 if by + 50 < h else ay - 44
            acts = [("✕ cancel", "cancel"), ("✐ draw" if st["mode"] != "draw" else "✐ drawing", "draw"), ("💾 save", "save")]
            if self.cfg.get("discord_hooks"):
                acts.append(("↗ discord", "discord"))
            for label, act in acts + [("⎘ copy", "copy")]:
                tw = self.f_main.measure(label) + 20
                tx -= tw + 6
                on = act == "draw" and st["mode"] == "draw"
                c.create_rectangle(tx, ty, tx + tw, ty + 34, fill=P["fg"] if act == "copy" or on else P["bar"],
                                   outline=P["fg"], tags="bar")
                c.create_text(tx + tw / 2, ty + 17, text=label, font=self.f_main,
                              fill=P["bg"] if act == "copy" or on else P["fg"], tags="bar")
                st["bar"].append((tx, ty, tx + tw, ty + 34, act))

        def finish(act):
            ax, ay = int(min(st["a"][0], st["b"][0])), int(min(st["a"][1], st["b"][1]))
            bx, by = int(max(st["a"][0], st["b"][0])), int(max(st["a"][1], st["b"][1]))
            cw, ch = max(1, bx - ax), max(1, by - ay)
            top.destroy()
            if reshow:
                self.show_window(sound=False)
            if act == "cancel":
                return
            out = crop_rgba(rgba, w, ax, ay, cw, ch)
            strokes = [(col, wd, [v - (ax if i % 2 == 0 else ay) for i, v in enumerate(pts)]) for col, wd, pts in st["strokes"]]
            if strokes:
                draw_strokes(out, cw, ch, strokes)
            os.makedirs(self.SNAP_DIR, exist_ok=True)
            path = os.path.join(self.SNAP_DIR, f"snap {dt.datetime.now():%Y-%m-%d %H%M%S}.png")
            write_png(path, cw, ch, out)                  # every snap is kept, so `snaps` can find it later
            if act == "copy":
                try:
                    set_clipboard_image(cw, ch, out)
                    self.toast("Snap copied", f"{cw} × {ch} · paste it anywhere", "⎘")
                except Exception as e:
                    self.toast("Snap saved (copy failed)", str(e)[:40], "⎘")
            elif act == "discord":
                self.discord_post("", path)
            else:
                self.toast("Snap saved", os.path.basename(path), "💾")
            self.ui_sound.play("done")
            self.bump("snaps")

        def press(ev):
            for x_0, y_0, x_1, y_1, act in st["bar"]:
                if x_0 <= ev.x <= x_1 and y_0 <= ev.y <= y_1:
                    if act == "draw":
                        st["mode"] = "select" if st["mode"] == "draw" else "draw"
                        toolbar()
                    else:
                        finish(act)
                    return
            if st["mode"] == "draw":
                st["cur"] = ["#ff3b3b", 4, [ev.x, ev.y, ev.x + 0.1, ev.y]]
                st["strokes"].append(st["cur"])
                return
            st["a"], st["b"] = (ev.x, ev.y), (ev.x, ev.y)
            c.delete("bar")
            st["strokes"] = []
            c.delete("ink")
            shade()

        def motion(ev):
            if st["mode"] == "draw" and st["cur"]:
                st["cur"][2] += [ev.x, ev.y]
                c.create_line(*st["cur"][2][-4:], fill="#ff3b3b", width=4, capstyle="round", tags="ink")
                return
            if st["a"]:
                st["b"] = (ev.x, ev.y)
                shade()

        def release(ev):
            if st["mode"] == "draw":
                st["cur"] = None
                return
            if st["a"] and st["b"] and abs(st["a"][0] - st["b"][0]) > 4 and abs(st["a"][1] - st["b"][1]) > 4:
                toolbar()
            else:
                st["a"] = st["b"] = None
                shade()

        def key(ev):
            if ev.keysym == "Escape":
                finish("cancel") if st["a"] else (top.destroy(), reshow and self.show_window(sound=False))
            elif ev.keysym in ("Return", "KP_Enter") and st["a"]:
                finish("copy")
            elif ev.keysym in ("s", "S") and st["a"]:
                finish("save")
        c.bind("<ButtonPress-1>", press)
        c.bind("<B1-Motion>", motion)
        c.bind("<ButtonRelease-1>", release)
        top.bind("<KeyPress>", key)
        shade()
        top.focus_force()
        self.ui_sound.play("tab")

    @command("snap", "screenshot: drag a box, then copy, save or draw on it", "snap [seconds] | folder",
             group="Productivity", aliases=("screenshot",), complete=lambda a, h: ["folder"])
    def c_snap(self, arg):
        if arg.strip() == "folder":
            os.makedirs(self.SNAP_DIR, exist_ok=True)
            open_target(self.SNAP_DIR)
            return
        try:
            delay = float(arg) if arg.strip() else 0
        except ValueError:
            self.line("Usage: snap · snap 3 (waits 3 seconds) · snap folder", "err")
            return
        self.snap(delay)

    @command("snaps", "your recent screenshots", group="Productivity")
    def c_snaps(self, arg):
        try:
            files = sorted((os.path.join(self.SNAP_DIR, f) for f in os.listdir(self.SNAP_DIR) if f.endswith(".png")),
                           key=os.path.getmtime, reverse=True)[:15]
        except OSError:
            files = []
        if not files:
            self.line("No snaps yet. snap takes one.", "dim")
            return
        self.last_results = []
        for k, f in enumerate(files, 1):
            self.w(f"  {k:>2}  ", "dim")
            self.w(os.path.basename(f), "info")
            self.w(f"   {ago(os.path.getmtime(f))}\n", "dim")
            self.last_results.append(f)
        self.line("go <n> opens one · snap folder", "dim")

    @command("clipboard", "everything you've copied, searchable, with pins", group="Productivity", aliases=("clips",))
    def c_clipboard(self, arg):
        self.open_app("clipboard")

