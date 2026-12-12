"""ARCH · icons."""

# ── Icons ─────────────────────────────────────────────────────────────────────

DESK_KINDS = {
    "image": {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".svg", ".heic", ".ico"},
    "audio": {".mp3", ".wav", ".flac", ".m4a", ".ogg", ".aac", ".opus"},
    "video": {".mp4", ".mkv", ".mov", ".avi", ".webm", ".wmv"},
    "archive": {".zip", ".rar", ".7z", ".tar", ".gz", ".iso"},
    "code": {".py", ".js", ".ts", ".html", ".css", ".json", ".c", ".cpp", ".cs", ".java", ".go", ".rs", ".sh", ".ps1", ".bat"},
    "app": {".exe", ".msi", ".lnk", ".appref-ms"},
    "web": {".url", ".htm"},
}


def desk_kind(path, isdir):
    if isdir:
        return "folder"
    ext = os.path.splitext(path)[1].lower()
    if ext == ".url":
        try:
            with open(path, encoding="utf-8", errors="ignore") as f:
                if "steam://" in f.read(2000):
                    return "game"
        except OSError:
            pass
        return "web"
    for kind, exts in DESK_KINDS.items():
        if ext in exts:
            return kind
    return "doc"


def wrap_label(label, width):
    """Icon label in at most two lines, breaking at spaces or before the extension like Windows does."""
    if len(label) <= width:
        return [label]
    cut = max(label.rfind(" ", 0, width + 1), label.rfind(".", 1, width + 1), label.rfind("-", 0, width + 1),
              label.rfind("_", 0, width + 1))
    if cut <= 0:
        cut = width
    first = label[:cut].rstrip()
    rest = label[cut:].lstrip(" ")
    if len(rest) > width:
        rest = rest[:width - 1] + "…"
    return [first, rest]


def draw_desk_icon(c, kind, cx, cy, s, col, dim, bg, tags):
    """Phosphor-style line icons, drawn with plain canvas shapes. (cx, cy) is the centre; s is the half-size."""
    lw = max(2, int(s / 9))
    L, R, T, B = cx - s, cx + s, cy - s, cy + s
    fill_soft = mix_color(bg, col, 0.12)

    def page(fold=True):
        pts = [L + s * 0.25, T, R - s * 0.35, T, R - s * 0.25, T + s * 0.35, R - s * 0.25, B, L + s * 0.25, B]
        c.create_polygon(*pts, fill=fill_soft, outline=col, width=lw, tags=tags)
        if fold:
            c.create_line(R - s * 0.35, T, R - s * 0.35, T + s * 0.35, R - s * 0.25, T + s * 0.35, fill=col, width=lw, tags=tags)

    if kind == "folder":
        c.create_polygon(L, T + s * 0.25, L + s * 0.7, T + s * 0.25, L + s * 0.9, T + s * 0.45, R, T + s * 0.45, R, B - s * 0.15,
                         L, B - s * 0.15, fill=fill_soft, outline=col, width=lw, tags=tags)
        c.create_line(L, T + s * 0.62, R, T + s * 0.62, fill=col, width=lw, tags=tags)
    elif kind in ("doc", "code"):
        page()
        if kind == "doc":
            for k in range(4):
                y = T + s * (0.75 + k * 0.32)
                c.create_line(L + s * 0.5, y, R - s * (0.5 if k < 3 else 0.9), y, fill=dim, width=max(1, lw - 1), tags=tags)
        else:
            c.create_text(cx, cy + s * 0.2, text="</>", fill=col, font=("Consolas", -int(s * 0.7), "bold"), tags=tags)
    elif kind == "image":
        page(fold=False)
        c.create_polygon(L + s * 0.4, B - s * 0.3, cx - s * 0.1, cy, cx + s * 0.15, cy + s * 0.35, cx + s * 0.35, cy + s * 0.1,
                         R - s * 0.4, B - s * 0.3, fill=col, outline="", tags=tags)
        c.create_oval(cx + s * 0.05, T + s * 0.35, cx + s * 0.4, T + s * 0.7, fill=col, outline="", tags=tags)
    elif kind == "audio":
        c.create_oval(L + s * 0.15, cy + s * 0.25, cx - s * 0.05, B - s * 0.05, fill=col, outline="", tags=tags)
        c.create_line(cx - s * 0.1, cy + s * 0.55, cx - s * 0.1, T + s * 0.1, R - s * 0.15, T + s * 0.3, R - s * 0.15,
                      cy + s * 0.35, fill=col, width=lw, tags=tags)
        c.create_oval(cx + s * 0.25, cy + s * 0.1, R - s * 0.1, cy + s * 0.55, fill=col, outline="", tags=tags)
    elif kind == "video":
        c.create_rectangle(L, T + s * 0.2, R, B - s * 0.2, fill=fill_soft, outline=col, width=lw, tags=tags)
        c.create_polygon(cx - s * 0.3, cy - s * 0.4, cx + s * 0.45, cy, cx - s * 0.3, cy + s * 0.4, fill=col, outline="", tags=tags)
    elif kind == "archive":
        c.create_rectangle(L + s * 0.1, T + s * 0.3, R - s * 0.1, B, fill=fill_soft, outline=col, width=lw, tags=tags)
        c.create_rectangle(L, T + s * 0.05, R, T + s * 0.45, fill=fill_soft, outline=col, width=lw, tags=tags)
        for k in range(4):
            y = T + s * (0.55 + k * 0.32)
            c.create_line(cx - s * 0.12, y, cx + s * 0.12, y, fill=col, width=lw, tags=tags)
    elif kind == "app":
        c.create_rectangle(L, T + s * 0.1, R, B - s * 0.1, fill=fill_soft, outline=col, width=lw, tags=tags)
        c.create_rectangle(L, T + s * 0.1, R, T + s * 0.45, fill=col, outline=col, width=lw, tags=tags)
        for k in range(3):
            x = R - s * (0.3 + k * 0.3)
            c.create_oval(x - s * 0.08, T + s * 0.2, x + s * 0.08, T + s * 0.36, fill=bg, outline="", tags=tags)
    elif kind == "web":
        c.create_oval(L + s * 0.1, T + s * 0.1, R - s * 0.1, B - s * 0.1, fill=fill_soft, outline=col, width=lw, tags=tags)
        c.create_oval(cx - s * 0.35, T + s * 0.1, cx + s * 0.35, B - s * 0.1, outline=col, width=max(1, lw - 1), tags=tags)
        c.create_line(L + s * 0.1, cy, R - s * 0.1, cy, fill=col, width=max(1, lw - 1), tags=tags)
        c.create_line(cx, T + s * 0.1, cx, B - s * 0.1, fill=col, width=max(1, lw - 1), tags=tags)
    elif kind == "game":
        c.create_polygon(L, cy - s * 0.35, R, cy - s * 0.35, R, cy + s * 0.15, R - s * 0.25, B - s * 0.25, cx + s * 0.25, cy + s * 0.3,
                         cx - s * 0.25, cy + s * 0.3, L + s * 0.25, B - s * 0.25, L, cy + s * 0.15, smooth=True,
                         fill=fill_soft, outline=col, width=lw, tags=tags)
        c.create_line(L + s * 0.45, cy - s * 0.05, L + s * 0.85, cy - s * 0.05, fill=col, width=lw, tags=tags)
        c.create_line(L + s * 0.65, cy - s * 0.25, L + s * 0.65, cy + s * 0.15, fill=col, width=lw, tags=tags)
        for dx, dy in ((0.55, -0.2), (0.75, 0.05)):
            c.create_oval(cx + s * dx - s * 0.1, cy + s * dy - s * 0.1, cx + s * dx + s * 0.1, cy + s * dy + s * 0.1,
                          fill=col, outline="", tags=tags)
    elif kind == "console":
        c.create_rectangle(L, T + s * 0.05, R, B - s * 0.3, fill=mix_color(bg, "#000000", 0.4), outline=col, width=lw, tags=tags)
        c.create_text(L + s * 0.25, cy - s * 0.15, text=">_", anchor="w", fill=col, font=("Consolas", -int(s * 0.75), "bold"), tags=tags)
        c.create_line(cx - s * 0.4, B - s * 0.05, cx + s * 0.4, B - s * 0.05, fill=col, width=lw, tags=tags)
    elif kind == "files":
        c.create_rectangle(L + s * 0.1, T, R - s * 0.1, B, fill=fill_soft, outline=col, width=lw, tags=tags)
        for k in range(3):
            y0 = T + s * (0.1 + k * 0.62)
            c.create_rectangle(L + s * 0.25, y0, R - s * 0.25, y0 + s * 0.48, outline=col, width=max(1, lw - 1), tags=tags)
            c.create_line(cx - s * 0.18, y0 + s * 0.24, cx + s * 0.18, y0 + s * 0.24, fill=col, width=lw, tags=tags)
    elif kind == "calc":
        c.create_rectangle(L + s * 0.15, T, R - s * 0.15, B, fill=fill_soft, outline=col, width=lw, tags=tags)
        c.create_rectangle(L + s * 0.35, T + s * 0.2, R - s * 0.35, T + s * 0.6, outline=col, width=max(1, lw - 1), tags=tags)
        for r in range(3):
            for k in range(3):
                x = L + s * (0.5 + k * 0.5)
                y = T + s * (0.95 + r * 0.38)
                c.create_rectangle(x - s * 0.12, y - s * 0.1, x + s * 0.12, y + s * 0.1, fill=col, outline="", tags=tags)
    elif kind == "monitor":
        c.create_rectangle(L, T + s * 0.1, R, B - s * 0.1, fill=fill_soft, outline=col, width=lw, tags=tags)
        c.create_line(L + s * 0.2, cy + s * 0.2, L + s * 0.6, cy + s * 0.2, cx - s * 0.2, cy - s * 0.5, cx + s * 0.15,
                      cy + s * 0.5, cx + s * 0.45, cy - s * 0.1, R - s * 0.2, cy - s * 0.1, fill=col, width=lw, tags=tags)
    elif kind == "clock":
        c.create_oval(L + s * 0.05, T + s * 0.05, R - s * 0.05, B - s * 0.05, fill=fill_soft, outline=col, width=lw, tags=tags)
        c.create_line(cx, cy, cx, T + s * 0.35, fill=col, width=lw, tags=tags)
        c.create_line(cx, cy, cx + s * 0.45, cy + s * 0.2, fill=col, width=lw, tags=tags)
    elif kind == "paint":
        c.create_oval(L, T + s * 0.15, R - s * 0.1, B - s * 0.1, fill=fill_soft, outline=col, width=lw, tags=tags)
        for dx, dy in ((-0.45, -0.25), (0.0, -0.45), (0.4, -0.2), (-0.45, 0.25)):
            c.create_oval(cx + s * dx - s * 0.13, cy + s * dy - s * 0.13, cx + s * dx + s * 0.13, cy + s * dy + s * 0.13,
                          fill=col, outline="", tags=tags)
        c.create_oval(cx + s * 0.2, cy + s * 0.2, cx + s * 0.5, cy + s * 0.5, fill=bg, outline=col, width=max(1, lw - 1), tags=tags)
    elif kind == "settings":
        for k in range(8):
            a = k * math.pi / 4
            c.create_line(cx + math.cos(a) * s * 0.55, cy + math.sin(a) * s * 0.55, cx + math.cos(a) * s * 0.95,
                          cy + math.sin(a) * s * 0.95, fill=col, width=lw + 2, tags=tags)
        c.create_oval(cx - s * 0.65, cy - s * 0.65, cx + s * 0.65, cy + s * 0.65, fill=fill_soft, outline=col, width=lw, tags=tags)
        c.create_oval(cx - s * 0.25, cy - s * 0.25, cx + s * 0.25, cy + s * 0.25, fill=bg, outline=col, width=lw, tags=tags)
    else:
        page()


# ── Real Windows icons ────────────────────────────────────────────────────────

def write_png(path, w, h, rgba, level=9):
    """Minimal RGBA PNG encoder (tkinter 8.6 reads PNG with alpha natively)."""
    import struct
    import zlib
    raw = b"".join(b"\x00" + bytes(rgba[y * w * 4:(y + 1) * w * 4]) for y in range(h))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, level)) + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def unblend(black, white, n):
    """Recover RGBA from the same icon drawn over black and over white (BGRA rows from GDI)."""
    out = bytearray(n * 4)
    for i in range(n):
        k = i * 4
        b0, g0, r0 = black[k], black[k + 1], black[k + 2]
        b1, g1, r1 = white[k], white[k + 1], white[k + 2]
        a = 255 - max(0, min(255, ((r1 - r0) + (g1 - g0) + (b1 - b0)) // 3))
        if a:
            out[k:k + 4] = bytes((min(255, r0 * 255 // a), min(255, g0 * 255 // a), min(255, b0 * 255 // a), a))
    return out


def tint_rgba(rgba, n, bg, fg):
    """Recolour an icon in the theme's phosphor colour: brightness picks a shade between bg and fg."""
    br, bgg, bb = (int(bg[i:i + 2], 16) for i in (1, 3, 5))
    fr, fgg, fb = (int(fg[i:i + 2], 16) for i in (1, 3, 5))
    out = bytearray(rgba)
    for i in range(n):
        k = i * 4
        if not out[k + 3]:
            continue
        lum = (0.3 * out[k] + 0.59 * out[k + 1] + 0.11 * out[k + 2]) / 255
        t = 0.35 + 0.65 * lum
        out[k], out[k + 1], out[k + 2] = (int(br + (fr - br) * t), int(bgg + (fgg - bgg) * t), int(bb + (fb - bb) * t))
    return out


def extract_icon_rgba(path, size):
    """Windows only: the shell's icon for any file, shortcut or exe as RGBA bytes (size x size)."""
    import ctypes
    from ctypes import wintypes
    shell32, user32, gdi32 = ctypes.WinDLL("shell32"), ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")

    class SHFILEINFOW(ctypes.Structure):
        _fields_ = [("hIcon", wintypes.HICON), ("iIcon", ctypes.c_int), ("dwAttributes", wintypes.DWORD),
                    ("szDisplayName", wintypes.WCHAR * 260), ("szTypeName", wintypes.WCHAR * 80)]

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
                    ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                    ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                    ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD)]
    # 64-bit handles: declare every signature so nothing gets truncated
    shell32.SHGetFileInfoW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(SHFILEINFOW), wintypes.UINT, wintypes.UINT]
    shell32.SHGetFileInfoW.restype = ctypes.c_size_t
    user32.GetDC.argtypes, user32.GetDC.restype = [wintypes.HWND], wintypes.HDC
    user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
    user32.FillRect.argtypes = [wintypes.HDC, ctypes.POINTER(wintypes.RECT), wintypes.HBRUSH]
    user32.DrawIconEx.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.HICON, ctypes.c_int, ctypes.c_int,
                                  wintypes.UINT, wintypes.HBRUSH, wintypes.UINT]
    user32.DestroyIcon.argtypes = [wintypes.HICON]
    gdi32.CreateCompatibleDC.argtypes, gdi32.CreateCompatibleDC.restype = [wintypes.HDC], wintypes.HDC
    gdi32.CreateDIBSection.argtypes = [wintypes.HDC, ctypes.POINTER(BITMAPINFOHEADER), wintypes.UINT,
                                       ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE, wintypes.DWORD]
    gdi32.CreateDIBSection.restype = wintypes.HBITMAP
    gdi32.SelectObject.argtypes, gdi32.SelectObject.restype = [wintypes.HDC, wintypes.HGDIOBJ], wintypes.HGDIOBJ
    gdi32.CreateSolidBrush.argtypes, gdi32.CreateSolidBrush.restype = [wintypes.COLORREF], wintypes.HBRUSH
    gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
    gdi32.DeleteDC.argtypes = [wintypes.HDC]

    info = SHFILEINFOW()
    if path.lower().startswith("shell:"):             # a Store app: not a file, so ask by shell item
        ole32 = ctypes.WinDLL("ole32")
        ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]
        shell32.SHParseDisplayName.argtypes = [wintypes.LPCWSTR, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p),
                                               wintypes.DWORD, ctypes.c_void_p]
        by_item = ctypes.WINFUNCTYPE(ctypes.c_size_t, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(SHFILEINFOW),
                                     wintypes.UINT, wintypes.UINT)(("SHGetFileInfoW", shell32))
        started = ole32.CoInitialize(None) >= 0
        item = ctypes.c_void_p()
        try:
            ok = (shell32.SHParseDisplayName(path, None, ctypes.byref(item), 0, None) == 0
                  and by_item(item, 0, ctypes.byref(info), ctypes.sizeof(info), 0x108))       # SHGFI_ICON | SHGFI_PIDL
        finally:
            if item:
                ole32.CoTaskMemFree(item)
            if started:
                ole32.CoUninitialize()
        if not ok:
            return None
    elif not shell32.SHGetFileInfoW(path, 0, ctypes.byref(info), ctypes.sizeof(info), 0x100):   # SHGFI_ICON (large)
        return None
    hicon = info.hIcon
    if not hicon:
        return None

    def render(colour):
        screen = user32.GetDC(None)
        dc = gdi32.CreateCompatibleDC(screen)
        bmi = BITMAPINFOHEADER()
        bmi.biSize, bmi.biWidth, bmi.biHeight, bmi.biPlanes, bmi.biBitCount = ctypes.sizeof(bmi), size, -size, 1, 32
        bits = ctypes.c_void_p()
        bmp = gdi32.CreateDIBSection(dc, ctypes.byref(bmi), 0, ctypes.byref(bits), None, 0)
        old = gdi32.SelectObject(dc, bmp)
        brush = gdi32.CreateSolidBrush(colour)
        user32.FillRect(dc, ctypes.byref(wintypes.RECT(0, 0, size, size)), brush)
        gdi32.DeleteObject(brush)
        user32.DrawIconEx(dc, 0, 0, hicon, size, size, 0, None, 3)                           # DI_NORMAL
        data = ctypes.string_at(bits, size * size * 4)
        gdi32.SelectObject(dc, old)
        gdi32.DeleteObject(bmp)
        gdi32.DeleteDC(dc)
        user32.ReleaseDC(None, screen)
        return data
    try:
        return unblend(render(0x000000), render(0xFFFFFF), size * size)
    finally:
        user32.DestroyIcon(hicon)


class IconCache:
    """Real app/file icons as Tk images, extracted in the background and cached on disk as PNGs."""
    REV = 1

    def __init__(self, app):
        import tempfile
        self.app = app
        self.dir = os.path.join(tempfile.gettempdir(), "arch_icons")
        self.images = {}            # (path, mode) -> PhotoImage (references must be kept alive)
        self.pending = set()
        self.failed = set()
        self.size = 32
        self.supported = IS_WIN

    def mode(self):
        return self.app.cfg.get("icons", "tint")

    def get(self, path):
        """PhotoImage for path, or None for now (it'll be extracted and the Start menu redrawn)."""
        mode = self.mode()
        if not self.supported or mode == "off" or not path:
            return None
        key = (path, mode, self.app.P["fg"])
        if key in self.images:
            return self.images[key]
        if key in self.failed:
            return None
        png = self._png_path(path, mode)
        if os.path.exists(png):
            try:
                self.images[key] = tk.PhotoImage(file=png)
                return self.images[key]
            except Exception:
                self.failed.add(key)
                return None
        if key not in self.pending:
            self.pending.add(key)
            threading.Thread(target=self._extract, args=(path, mode, key, png), daemon=True).start()
        return None

    def _png_path(self, path, mode):
        tag = hashlib.md5(f"{path}|{mode}|{self.app.P['fg']}|{self.app.P['bg']}|{self.size}|{self.REV}".encode()).hexdigest()[:16]
        return os.path.join(self.dir, f"{tag}.png")

    def _extract(self, path, mode, key, png):
        ok = False
        try:
            import ctypes
            ctypes.windll.ole32.CoInitialize(None)        # shortcuts need COM on this thread
            os.makedirs(self.dir, exist_ok=True)
            if self.size == 32:
                try:
                    self.size = max(32, min(64, ctypes.windll.user32.GetSystemMetrics(11)))   # SM_CXICON (DPI aware)
                except Exception:
                    pass
                png = self._png_path(path, mode)
            rgba = extract_icon_rgba(path, self.size)
            if rgba and any(rgba[3::4]):
                if mode == "tint":
                    rgba = tint_rgba(rgba, self.size * self.size, self.app.P["bg"], self.app.P["fg"])
                write_png(png, self.size, self.size, rgba)
                ok = True
        except Exception:
            pass
        self.app.call(self._done, key, png, ok)

    def _done(self, key, png, ok):
        self.pending.discard(key)
        if not ok:
            self.failed.add(key)
            return
        try:
            self.images[key] = tk.PhotoImage(file=png)
        except Exception:
            self.failed.add(key)
            return
        if not self.pending:                               # one redraw once a batch finishes
            self.app._icons_ready()
