"""ARCH · app scanner."""

# ── App scanner ───────────────────────────────────────────────────────────────

KNOWN_APPS = {
    "chrome": [r"%ProgramFiles%\Google\Chrome\Application\chrome.exe",
               r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe",
               r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"],
    "edge": [r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"],
    "firefox": [r"%ProgramFiles%\Mozilla Firefox\firefox.exe"],
    "brave": [r"%ProgramFiles%\BraveSoftware\Brave-Browser\Application\brave.exe"],
    "vscode": [r"%LOCALAPPDATA%\Programs\Microsoft VS Code\Code.exe", r"%ProgramFiles%\Microsoft VS Code\Code.exe"],
    "cursor": [r"%LOCALAPPDATA%\Programs\cursor\Cursor.exe"],
    "spotify": [r"%APPDATA%\Spotify\Spotify.exe"],
    "discord": [r"%LOCALAPPDATA%\Discord\app-*\Discord.exe"],
    "steam": [r"%ProgramFiles(x86)%\Steam\steam.exe", r"%ProgramFiles%\Steam\steam.exe"],
    "obs": [r"%ProgramFiles%\obs-studio\bin\64bit\obs64.exe"],
    "vlc": [r"%ProgramFiles%\VideoLAN\VLC\vlc.exe"],
    "slack": [r"%LOCALAPPDATA%\slack\slack.exe"],
    "zoom": [r"%APPDATA%\Zoom\bin\Zoom.exe"],
    "figma": [r"%LOCALAPPDATA%\Figma\Figma.exe"],
    "obsidian": [r"%LOCALAPPDATA%\Programs\Obsidian\Obsidian.exe"],
    "notion": [r"%LOCALAPPDATA%\Programs\Notion\Notion.exe"],
    "git": [r"%ProgramFiles%\Git\git-bash.exe"],
    "blender": [r"%ProgramFiles%\Blender Foundation\Blender*\blender.exe"],
    "postman": [r"%LOCALAPPDATA%\Postman\Postman.exe"],
}
WIN_BUILTINS = {
    "notepad": "notepad.exe", "explorer": "explorer.exe", "cmd": "cmd.exe", "powershell": "powershell.exe",
    "terminal": "wt.exe", "calc": "calc.exe", "taskmanager": "taskmgr.exe", "task": "taskmgr.exe",
    "paint": "mspaint.exe", "snip": "snippingtool.exe", "control": "control.exe", "settings": "ms-settings:",
    "docs": r"%USERPROFILE%\Documents", "downloads": r"%USERPROFILE%\Downloads",
    "desktop": r"%USERPROFILE%\Desktop", "pictures": r"%USERPROFILE%\Pictures",
}
SKIP_SHORTCUT = re.compile(r"uninstall|readme|release notes|help|website|documentation|license", re.I)


def _norm_name(s):
    return re.sub(r"[\s\-_.()]+", "", s.lower())


START_MENUS = (r"%ProgramData%\Microsoft\Windows\Start Menu\Programs", r"%APPDATA%\Microsoft\Windows\Start Menu\Programs")


def desktop_folders():
    return [d for d in (find_desktop_folder(), os.path.expandvars(r"%PUBLIC%\Desktop")) if d and os.path.isdir(d)]


def shortcut_files():
    """Every .lnk and .url in the Start menu folders, then on the Desktop."""
    out = []
    for ext in ("*.lnk", "*.url"):
        for sm in START_MENUS:
            out += glob.glob(os.path.join(os.path.expandvars(sm), "**", ext), recursive=True)
    for d in desktop_folders():
        for ext in ("*.lnk", "*.url"):
            out += glob.glob(os.path.join(glob.escape(d), ext))
    return out


def url_is_app(path):
    """True for a .url that starts something (steam://, com.epicgames.launcher://), not a web page or a file."""
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            m = re.search(r"^URL=([a-z][a-z0-9+.-]+):", f.read(8192), re.I | re.M)
    except OSError:
        return False
    return bool(m) and m.group(1).lower() not in ("http", "https", "file", "ftp", "mailto", "javascript")


def store_apps_from(items):
    """Get-StartApps output -> {name: launch target}, keeping only packaged (Store-style) apps, whose IDs contain a "!"."""
    apps = {}
    for a in items if isinstance(items, list) else [items]:
        name, appid = str(a.get("Name") or ""), str(a.get("AppID") or "")
        key = _norm_name(name)
        if key and "!" in appid and not SKIP_SHORTCUT.search(name):
            apps.setdefault(key, f"shell:AppsFolder\\{appid}")
    return apps


def scan_store_apps():
    """Apps installed as packages (Claude, Spotify, Xbox…). They have no shortcut file, so only Windows can list them."""
    if not IS_WIN:
        return {}
    r = subprocess.run(["powershell", "-NoProfile", "-Command",
                        "[Console]::OutputEncoding=[Text.Encoding]::UTF8; "
                        "Get-StartApps | Select-Object Name,AppID | ConvertTo-Json -Compress"],
                       capture_output=True, stdin=subprocess.DEVNULL, timeout=30, creationflags=NO_WINDOW)
    return store_apps_from(json.loads(r.stdout.decode("utf-8-sig", "replace").strip() or "[]"))


def apps_signature():
    """Changes when something is installed or removed. Cheap enough to check every minute."""
    if not IS_WIN:
        return None
    try:
        packages = os.listdir(os.path.expandvars(r"%LOCALAPPDATA%\Packages"))
    except OSError:
        packages = []
    return frozenset(shortcut_files()), frozenset(packages)


def scan_apps():
    apps = {}
    if IS_WIN:
        for name, target in WIN_BUILTINS.items():
            apps[name] = os.path.expandvars(target)
        for name, patterns in KNOWN_APPS.items():
            for pat in patterns:
                hits = sorted(glob.glob(os.path.expandvars(pat)), reverse=True)  # newest app-x.y first
                if hits:
                    apps[name] = hits[0]
                    break
        for lnk in shortcut_files():
            title = os.path.splitext(os.path.basename(lnk))[0]
            key = _norm_name(title)
            if not key or key in apps or SKIP_SHORTCUT.search(title):
                continue
            if lnk.lower().endswith(".url") and not url_is_app(lnk):
                continue
            apps[key] = lnk
    elif IS_MAC:
        for d in ("/Applications", "/System/Applications", os.path.expanduser("~/Applications")):
            for app in glob.glob(os.path.join(d, "*.app")):
                apps.setdefault(_norm_name(os.path.basename(app)[:-4]), app)
    else:
        for d in ("/usr/share/applications", os.path.expanduser("~/.local/share/applications")):
            for f in glob.glob(os.path.join(d, "*.desktop")):
                apps.setdefault(_norm_name(os.path.basename(f)[:-8].split(".")[-1]), f)
        apps.update({"home": os.path.expanduser("~"), "downloads": os.path.expanduser("~/Downloads")})
    return apps
