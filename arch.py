#!/usr/bin/env python3
"""
ARCH — a keyboard-driven fullscreen launcher, desktop shell and command console.

The code lives in the archlib folder, split by area (sound, steam, browsing, settings, …).
This file loads the parts in order into one shared namespace, so each part can use
everything defined before it, and errors still point at the right file and line.
To find something: archlib/commands.py has the command list and help topics; each
archlib file starts with a one-line description of what's inside.
"""
import os
import sys

PARTS = (
    "base.py",
    "themes_text.py",
    "security.py",
    "appscan.py",
    "sound.py",
    "discord_remote.py",
    "hackgame.py",
    "steam_youtube.py",
    "winshell.py",
    "icons.py",
    "appwindows.py",
    "commands.py",
    "app_core.py",
    "cmds.py",
    "boot.py",
    "files_system.py",
    "remote.py",
    "updater.py",
    "discord_status.py",
    "shell.py",
    "startmenu_apps.py",
    "settings.py",
    "browsing.py",
    "own_browser.py",
    "shell_windows.py",
    "doctor_backup.py",
    "palette_plugins.py",
    "tray_steamnews_achievements.py",
    "focus_workspaces.py",
    "capture_clipboard.py",
    "calendar_games.py",
    "themes_access.py",
    "vault_plus.py",
    "support.py",
    "welcome.py",
    "discord_studio.py",
    "steam.py",
    "youtube.py",
    "hack.py",
    "desktop_shell.py",
    "quick_settings.py",
    "games_library.py",
    "home_media.py",
    "gaming.py", "friends.py",
    "lockscreen.py",
    "main.py",
)


def _cache_dir(lib):
    """Where compiled parts are kept: archlib/__pycache__, or a temp folder if ARCH's folder is read-only."""
    for d in (os.path.join(lib, "__pycache__"), os.path.join(os.environ.get("TEMP") or "/tmp", "arch_pycache")):
        try:
            os.makedirs(d, exist_ok=True)
            probe = os.path.join(d, ".w")
            with open(probe, "w") as f:
                f.write("1")
            os.remove(probe)
            return d
        except OSError:
            continue
    return None


def _code_for(path, cache):
    """A part's compiled code, from the cache when it's still current (saves most of the start-up time)."""
    import marshal
    from importlib.util import MAGIC_NUMBER
    st = os.stat(path)
    stamp = MAGIC_NUMBER + f"{st.st_mtime_ns}:{st.st_size}:{path}".encode("utf-8")
    cached = os.path.join(cache, os.path.basename(path) + ".archc") if cache else None
    if cached and os.path.exists(cached):
        try:
            with open(cached, "rb") as f:
                head = f.read(len(stamp) + 4)
                if head[:4] == len(stamp).to_bytes(4, "little") and head[4:] == stamp:
                    return marshal.loads(f.read())
        except Exception:
            pass                                          # a damaged cache just means compiling fresh
    with open(path, encoding="utf-8") as f:
        code = compile(f.read(), path, "exec")
    if cached:
        try:
            tmp = cached + ".tmp"
            with open(tmp, "wb") as f:
                f.write(len(stamp).to_bytes(4, "little") + stamp + marshal.dumps(code))
            os.replace(tmp, cached)
        except OSError:
            pass
    return code


def _load():
    here = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
    lib = os.path.join(here, "archlib")
    cache = None if "--no-cache" in sys.argv else _cache_dir(lib)
    for name in PARTS:
        exec(_code_for(os.path.join(lib, name), cache), globals())


def _combine(dest):
    """Writes all the parts into one ordinary .py file (used to build ARCH.exe; also handy for sharing)."""
    here = os.path.dirname(os.path.abspath(__file__))
    out = ['#!/usr/bin/env python3', '"""ARCH, combined from archlib into a single file by: python arch.py --combine"""']
    future, bodies = [], []
    for name in PARTS:
        with open(os.path.join(here, "archlib", name), encoding="utf-8") as f:
            text = f.read()
        keep = []
        for ln in text.split("\n"):                      # __future__ imports must come first in a file
            (future if ln.startswith("from __future__ import") else keep).append(ln)
        bodies.append(f"\n# {'═' * 30} archlib/{name} {'═' * 30}\n" + "\n".join(keep))
    out += sorted(set(future)) + bodies
    out.append('\nif __name__ == "__main__":\n    main()\n')
    os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
    with open(dest, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out))
    compile(open(dest, encoding="utf-8").read(), dest, "exec")
    print(f"wrote {dest}")


if len(sys.argv) > 2 and sys.argv[1] == "--combine":
    _combine(sys.argv[2])
    sys.exit(0)

try:
    _load()
except Exception:
    if "--shell" in sys.argv and os.name == "nt":   # ARCH is the desktop but can't load: give it back to Explorer
        import subprocess
        import winreg
        try:
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows NT\CurrentVersion\Winlogon") as k:
                winreg.DeleteValue(k, "Shell")
        except OSError:
            pass
        subprocess.Popen(["explorer.exe"], close_fds=True)
    raise

if __name__ == "__main__":
    main()
