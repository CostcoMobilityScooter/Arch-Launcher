"""ARCH · themes."""

# ── Themes ────────────────────────────────────────────────────────────────────

THEME_KEYS = ["bg", "fg", "dim", "err", "info", "bar", "graph"]
BUILTIN_THEMES = {
    "green":  {"bg": "#0d0d0d", "fg": "#00ff88", "dim": "#1f7a52", "err": "#ff4444", "info": "#44aaff", "bar": "#111111", "graph": "#00ff88"},
    "amber":  {"bg": "#0d0900", "fg": "#ffb000", "dim": "#7a5a10", "err": "#ff4444", "info": "#ffdd88", "bar": "#1a1200", "graph": "#ffb000"},
    "blue":   {"bg": "#00050d", "fg": "#00aaff", "dim": "#1d5a85", "err": "#ff4444", "info": "#88ddff", "bar": "#001122", "graph": "#00aaff"},
    "white":  {"bg": "#0d0d0d", "fg": "#ffffff", "dim": "#777777", "err": "#ff4444", "info": "#aaaaff", "bar": "#1a1a1a", "graph": "#ffffff"},
    "matrix": {"bg": "#000000", "fg": "#00ff00", "dim": "#1a6b1a", "err": "#ff0000", "info": "#00ff88", "bar": "#001100", "graph": "#00ff00"},
    "red":    {"bg": "#0d0000", "fg": "#ff4455", "dim": "#7a2030", "err": "#ff8800", "info": "#ffaaaa", "bar": "#1a0000", "graph": "#ff4455"},
    "cyan":   {"bg": "#000d0d", "fg": "#00ffee", "dim": "#1a6b66", "err": "#ff4444", "info": "#88ffee", "bar": "#001111", "graph": "#00ffee"},
    "purple": {"bg": "#05000d", "fg": "#cc88ff", "dim": "#5a3a85", "err": "#ff4444", "info": "#ff88dd", "bar": "#0d0022", "graph": "#cc88ff"},
    "synthwave": {"bg": "#0f0617", "fg": "#ff4fd8", "dim": "#7a3a85", "err": "#ffb347", "info": "#3ff0ff", "bar": "#1a0b26", "graph": "#ff4fd8"},
    "toxic":  {"bg": "#050a00", "fg": "#b6ff00", "dim": "#55771a", "err": "#ff3355", "info": "#ffe600", "bar": "#0b1400", "graph": "#b6ff00"},
    "ember":  {"bg": "#0f0602", "fg": "#ff7a1a", "dim": "#84431a", "err": "#ff3b3b", "info": "#ffd166", "bar": "#1a0c04", "graph": "#ff7a1a"},
    "arctic": {"bg": "#050b14", "fg": "#9fe6ff", "dim": "#4a7290", "err": "#ff6b6b", "info": "#ffffff", "bar": "#0a1624", "graph": "#9fe6ff"},
    "bloodmoon": {"bg": "#0a0000", "fg": "#ff1a3c", "dim": "#7a1424", "err": "#ffae00", "info": "#ff8fa0", "bar": "#160003", "graph": "#ff1a3c"},
    "gold":   {"bg": "#0b0900", "fg": "#ffd700", "dim": "#86701c", "err": "#ff5544", "info": "#fff1a8", "bar": "#171300", "graph": "#ffd700"},
    "vapor":  {"bg": "#120a1f", "fg": "#7afcff", "dim": "#6a4c93", "err": "#ff6ad5", "info": "#ff9de2", "bar": "#1d1030", "graph": "#c774e8"},
    "stealth": {"bg": "#0a0a0a", "fg": "#c8c8c8", "dim": "#555555", "err": "#ff5555", "info": "#8ab4ff", "bar": "#141414", "graph": "#9a9a9a"},
}
HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def all_themes(cfg):
    t = dict(BUILTIN_THEMES)
    for name, th in cfg.get("custom_themes", {}).items():
        if isinstance(th, dict) and all(HEX_RE.match(str(th.get(k, ""))) for k in THEME_KEYS):
            t[name] = th
    return t


# ── Text helpers ──────────────────────────────────────────────────────────────

LOGO = [
    " █████╗ ██████╗  ██████╗██╗  ██╗",
    "██╔══██╗██╔══██╗██╔════╝██║  ██║",
    "███████║██████╔╝██║     ███████║",
    "██╔══██║██╔══██╗██║     ██╔══██║",
    "██║  ██║██║  ██║╚██████╗██║  ██║",
    "╚═╝  ╚═╝╚═╝  ╚═╝ ╚═════╝╚═╝  ╚═╝",
]

GLYPHS = {
    "A": "111 101 111 101 101", "B": "110 101 110 101 110", "C": "111 100 100 100 111",
    "D": "110 101 101 101 110", "E": "111 100 110 100 111", "F": "111 100 110 100 100",
    "G": "111 100 101 101 111", "H": "101 101 111 101 101", "I": "111 010 010 010 111",
    "J": "001 001 001 101 111", "K": "101 101 110 101 101", "L": "100 100 100 100 111",
    "M": "10001 11011 10101 10001 10001", "N": "1001 1101 1011 1001 1001",
    "O": "111 101 101 101 111", "P": "111 101 111 100 100", "Q": "111 101 101 111 001",
    "R": "111 101 110 101 101", "S": "111 100 111 001 111", "T": "111 010 010 010 010",
    "U": "101 101 101 101 111", "V": "101 101 101 101 010", "W": "10001 10001 10101 11011 10001",
    "X": "101 101 010 101 101", "Y": "101 101 010 010 010", "Z": "111 001 010 100 111",
    "0": "111 101 101 101 111", "1": "010 110 010 010 111", "2": "111 001 111 100 111",
    "3": "111 001 111 001 111", "4": "101 101 111 001 001", "5": "111 100 111 001 111",
    "6": "111 100 111 101 111", "7": "111 001 001 001 001", "8": "111 101 111 101 111",
    "9": "111 101 111 001 111", " ": "00 00 00 00 00", "!": "1 1 1 0 1",
    "?": "111 001 011 000 010", ".": "0 0 0 0 1", "-": "000 000 111 000 000",
    ":": "0 1 0 1 0",
}


def make_banner(text):
    rows = [""] * 5
    for ch in text.upper()[:20]:
        g = GLYPHS.get(ch, GLYPHS["?"]).split()
        for i in range(5):
            rows[i] += g[i].replace("1", "██").replace("0", "  ") + "  "
    return rows


def mix_color(a, b, t):
    """Blend two #rrggbb colours; t=0 gives a, t=1 gives b."""
    t = max(0.0, min(1.0, t))
    a, b = a.lstrip("#"), b.lstrip("#")
    return "#" + "".join(f"{int(int(a[i:i + 2], 16) * (1 - t) + int(b[i:i + 2], 16) * t):02x}" for i in (0, 2, 4))


def meter(frac, width=24):
    k = int(round(max(0.0, min(1.0, frac)) * width))
    return "▓" * k + "░" * (width - k)


SPINNER = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"


def fuzzy_score(query, cand):
    q, c = query.lower(), cand.lower()
    if not q:
        return None
    if c == q:
        return 1000
    if c.startswith(q):
        return 600 - len(c)
    if q in c:
        return 400 - c.index(q) - len(c)
    pos, gaps = -1, 0
    for ch in q:
        n = c.find(ch, pos + 1)
        if n == -1:
            return None
        gaps += n - pos - 1
        pos = n
    return 200 - gaps * 3 - len(c)


def fuzzy_match(query, candidates, limit=None):
    scored = []
    for c in candidates:
        s = fuzzy_score(query, c)
        if s is not None:
            scored.append((s, c))
    scored.sort(key=lambda x: (-x[0], x[1]))
    out = [c for _, c in scored]
    return out[:limit] if limit else out


def fmt_bytes(n):
    n = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(n) < 1024 or unit == "TB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024


def fmt_secs(s):
    s = max(0, int(round(s)))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"


def parse_duration(text):
    """'90' (minutes), '45s', '5m', '1h30m', '25:00', '1:02:03' -> seconds."""
    s = text.strip().lower().replace(" ", "")
    if not s:
        raise ValueError("missing duration")
    if re.fullmatch(r"\d+(:\d{1,2}){1,2}", s):
        parts = [int(p) for p in s.split(":")]
        total = 0
        for p in parts:
            total = total * 60 + p
        return total
    if re.fullmatch(r"\d+(\.\d+)?", s):
        return float(s) * 60
    if not re.fullmatch(r"(\d+(\.\d+)?(h|hr|hrs|m|min|mins|s|sec|secs))+", s):
        raise ValueError(f"can't read duration '{text}' (try 5m, 90s, 1h30m or 25:00)")
    mult = {"h": 3600, "m": 60, "s": 1}
    return sum(float(n) * mult[u[0]] for n, _, u in re.findall(r"(\d+(\.\d+)?)(h|hr|hrs|min|mins|m|secs|sec|s)", s))


# Safe calculator: walks the AST instead of eval(), so nothing can escape it.
_BINOPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNOPS = {ast.UAdd: operator.pos, ast.USub: operator.neg}
_CALC_NAMES = {k: getattr(math, k) for k in dir(math) if not k.startswith("_")}
_CALC_NAMES.update(abs=abs, round=round, min=min, max=max)


def safe_calc(expr):
    # Swap ^ for ** as text so it gets power precedence (2^8+1 = 257, not 2^9).
    expr = expr.replace("×", "*").replace("÷", "/").replace(",", "").replace("^", "**")
    tree = ast.parse(expr.strip(), mode="eval")

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and type(n.value) in (int, float):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in _BINOPS:
            a, b = ev(n.left), ev(n.right)
            if type(n.op) is ast.Pow and abs(b) > 10000:
                raise ValueError("exponent too large")
            return _BINOPS[type(n.op)](a, b)
        if isinstance(n, ast.UnaryOp) and type(n.op) in _UNOPS:
            return _UNOPS[type(n.op)](ev(n.operand))
        if isinstance(n, ast.Name) and n.id in _CALC_NAMES and not callable(_CALC_NAMES[n.id]):
            return _CALC_NAMES[n.id]
        if (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and not n.keywords
                and callable(_CALC_NAMES.get(n.func.id))):
            args = [ev(a) for a in n.args]
            if n.func.id == "factorial" and args and args[0] > 5000:
                raise ValueError("number too large")
            return _CALC_NAMES[n.func.id](*args)
        raise ValueError("only numbers, + - * / // % ** ^ and math functions are allowed")

    return ev(tree)


def fmt_number(x):
    if isinstance(x, float):
        if x.is_integer() and abs(x) < 1e15:
            return f"{int(x):,}"
        return f"{x:,.10g}" if abs(x) < 1e15 else f"{x:.6e}"
    if isinstance(x, int):
        return f"{x:,}"
    return str(x)


UNITS = {
    "length": {"mm": 0.001, "cm": 0.01, "m": 1, "km": 1000, "in": 0.0254, "ft": 0.3048,
               "yd": 0.9144, "mi": 1609.344, "nmi": 1852},
    "mass": {"mg": 1e-6, "g": 0.001, "kg": 1, "t": 1000, "oz": 0.028349523125, "lb": 0.45359237,
             "lbs": 0.45359237, "st": 6.35029318},
    "volume": {"ml": 0.001, "l": 1, "tsp": 0.00492892, "tbsp": 0.0147868, "floz": 0.0295735,
               "cup": 0.236588, "pt": 0.473176, "qt": 0.946353, "gal": 3.78541},
    "time": {"ms": 0.001, "s": 1, "sec": 1, "min": 60, "h": 3600, "hr": 3600, "d": 86400,
             "day": 86400, "wk": 604800, "week": 604800, "yr": 31557600},
    "data": {"b": 1, "kb": 1e3, "mb": 1e6, "gb": 1e9, "tb": 1e12, "kib": 1024,
             "mib": 1024 ** 2, "gib": 1024 ** 3, "tib": 1024 ** 4},
    "speed": {"m/s": 1, "kmh": 1 / 3.6, "km/h": 1 / 3.6, "kph": 1 / 3.6, "mph": 0.44704,
              "kn": 0.514444, "knots": 0.514444},
}


def convert_units(text):
    m = re.fullmatch(r"\s*(-?[\d.]+)\s*([a-z°/]+)\s+(?:to|in|->)\s+([a-z°/]+)\s*", text.lower())
    if not m:
        raise ValueError("usage: unit <number> <from> to <to>   e.g. unit 5 km to mi")
    val, a, b = float(m.group(1)), m.group(2).strip("°"), m.group(3).strip("°")
    temps = {"c": "c", "celsius": "c", "f": "f", "fahrenheit": "f", "k": "k", "kelvin": "k"}
    if a in temps and b in temps:
        a, b = temps[a], temps[b]
        k = val + 273.15 if a == "c" else (val - 32) * 5 / 9 + 273.15 if a == "f" else val
        out = k - 273.15 if b == "c" else (k - 273.15) * 9 / 5 + 32 if b == "f" else k
        return out, a.upper(), b.upper()
    for table in UNITS.values():
        if a in table and b in table:
            return val * table[a] / table[b], a, b
    raise ValueError(f"can't convert {a} to {b}")


def split_args(text):
    """Shell-like split that keeps Windows backslashes intact."""
    try:
        parts = shlex.split(text, posix=not IS_WIN)
    except ValueError:
        parts = text.split()
    return [p[1:-1] if len(p) >= 2 and p[0] == p[-1] and p[0] in "\"'" else p for p in parts]


def expand_path(p):
    return os.path.abspath(os.path.expandvars(os.path.expanduser(p.strip().strip('"'))))


def looks_like_url(s):
    return bool(re.match(r"^(https?://|www\.)", s, re.I) or
                re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)*\.[a-z]{2,}(/\S*)?", s, re.I))


def valid_host(h):
    return bool(h) and not h.startswith("-") and re.fullmatch(r"[A-Za-z0-9.\-:\[\]_]+", h) is not None


# Windows Settings doesn't open without Explorer (often without even an error), so shell mode uses the older windows.
OLD_SETTINGS = {"startupapps": ("taskmgr.exe", "/0 /startup"), "sound": ("control.exe", "mmsys.cpl"),
                "bluetooth": ("DevicePairingWizard.exe", ""), "display": ("rundll32.exe", "display.dll,ShowAdapterSettings 0")}


def open_old_settings(uri):
    exe, args = OLD_SETTINGS.get(uri.partition(":")[2], (None, None))
    if not exe:
        raise RuntimeError("Windows Settings needs Explorer. Type  shell off  to bring Explorer back")
    os.startfile(exe, "open", args)


def open_target(target):
    """Open a file, folder, URL or app the way double-clicking it would."""
    if IS_WIN:
        if SHELL_MODE and str(target).startswith("ms-settings:"):
            open_old_settings(target)
        elif SHELL_MODE and str(target).startswith("shell:AppsFolder\\"):
            activate_store_app(target.partition("\\")[2])
        else:
            os.startfile(target)
    elif IS_MAC:
        subprocess.Popen(["open", target])
    elif target.endswith(".desktop") and shutil.which("gtk-launch"):
        subprocess.Popen(["gtk-launch", os.path.basename(target)])
    else:
        subprocess.Popen(["xdg-open", target])
