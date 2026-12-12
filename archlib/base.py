#!/usr/bin/env python3
"""
ARCH — a keyboard-driven fullscreen launcher and command console.

Windows-first (it's built around the Start Menu, os.startfile and PyInstaller),
but the core runs on macOS/Linux too.

Optional extras (everything degrades gracefully without them):
    psutil        system stats, ps/kill, dashboard
    keyboard      global show/hide hotkey, strict lock mode
    cryptography  encrypted vault
"""
from __future__ import annotations

import ast
import base64
import calendar
import datetime as dt
import difflib
import fnmatch
import glob
import hashlib
import tempfile
import hmac
import html
import json
import math
import operator
import os
import queue
import random
import re
import secrets
import shlex
import shutil
import socket
import subprocess
import sys
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from collections import deque
from concurrent.futures import ThreadPoolExecutor

try:
    import tkinter as tk
    import tkinter.font as tkfont
except ImportError:  # pragma: no cover - lets the pure helpers be imported for tests
    tk = None
    tkfont = None

try:
    import psutil
except ImportError:
    psutil = None

try:
    import keyboard  # global hotkeys (Windows: no admin needed)
except Exception:
    keyboard = None

try:
    from cryptography.fernet import Fernet, InvalidToken
except ImportError:
    Fernet = None
    InvalidToken = Exception

VERSION = "13.3"
IS_WIN = os.name == "nt"
IS_MAC = sys.platform == "darwin"
NO_WINDOW = 0x08000000 if IS_WIN else 0  # CREATE_NO_WINDOW: stops console windows flashing
SINGLE_INSTANCE_PORT = 47653
# ARCH's own Discord application, so `discord on` works for everyone without setup.
# Make it once (Discord app → Setup → "make it built-in"), then publish ARCH with the ID filled in here.
ARCH_DISCORD_APP_ID = ""
MAX_OUTPUT_LINES = 4000

if IS_WIN:
    try:  # crisp text on high-DPI screens
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

# ── Paths & config ────────────────────────────────────────────────────────────

if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(sys.executable)            # where ARCH's own files are
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SAFE_MODE = "--safe" in sys.argv
PORTABLE = os.path.exists(os.path.join(BASE_DIR, "portable.txt"))


def _data_dir():
    """Your data (settings, vault, logs, plugins) lives in %APPDATA%\\ARCH, apart from ARCH itself,
    so new versions find it automatically. A portable.txt next to arch.py keeps everything in this folder."""
    if PORTABLE:
        return BASE_DIR
    if IS_WIN:
        d = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "ARCH")
    else:
        d = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "arch")
    try:
        os.makedirs(d, exist_ok=True)
        return d
    except OSError:
        return BASE_DIR


DATA_DIR = _data_dir()
CONFIG_PATH = os.path.join(DATA_DIR, "arch_config.json")
ERROR_LOG = os.path.join(DATA_DIR, "arch_errors.log")
MOVED_FROM = None
_old = os.path.join(BASE_DIR, "arch_config.json")
if DATA_DIR != BASE_DIR and os.path.exists(_old) and not os.path.exists(CONFIG_PATH):
    try:                                                  # first run of a new version: bring your settings along
        shutil.copy2(_old, CONFIG_PATH)
        os.replace(_old, _old + ".moved-to-appdata")
        MOVED_FROM = _old
    except OSError:
        pass


def backup_dirs():
    return [os.path.join(os.path.expanduser("~"), "Documents", "ARCH backups"), os.path.join(DATA_DIR, "backups")]


def newest_backup():
    """(path, settings) of the newest readable backup, or (None, None)."""
    found = []
    for d in backup_dirs():
        try:
            found += [os.path.join(d, f) for f in os.listdir(d) if f.startswith("arch-backup-") and f.endswith(".json")]
        except OSError:
            continue
    for p in sorted(found, key=lambda p: os.path.getmtime(p), reverse=True):
        try:
            with open(p, encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict) and data:
                data.pop("_backup", None)
                return p, data
        except (OSError, ValueError):
            continue
    return None, None


def resource(name):
    """Bundled file path (works inside a PyInstaller exe)."""
    return os.path.join(getattr(sys, "_MEIPASS", BASE_DIR), name)


DEFAULT_CONFIG = {
    "theme": "green",
    "favorites": ["chrome", "vscode", "spotify", "discord", "terminal"],
    "aliases": {
        "gh": "https://github.com",
        "gpt": "https://chatgpt.com",
        "maps": "https://maps.google.com",
        "mail": "https://mail.google.com",
        "yts": "https://www.youtube.com/results?search_query={q}",
        "wiki": "https://en.wikipedia.org/w/index.php?search={q}",
    },
    "notes": [],
    "todos": [],
    "lock_hash": "",
    "recovery_hash": "",
    "vault": {},
    "vault_keys": {},
    "hotkey": "ctrl+space",
    "ai_history": [],
    "scripts_dir": "",
    "splash_quotes": [],
    "inactivity_screensaver": 300,
    "custom_themes": {},
    "prompt_text": "arch~$ ",
    "profiles": {},
    "active_profile": "",
    "autoclose": False,
    "font_size": 13,
    "font_family": "",
    "cursor": "block",
    "opacity": 100,
    "topmost": False,
    "motd": "",
    "cron_jobs": [],
    "launch_log": [],
    "templates": {},
    "macros": {},
    "mood": "",
    "bg_image": "",
    "gemini_api_key": "",
    "gemini_model": "gemini-2.5-flash",
    "strict_lock": True,
    "sticky": "",
    "cmd_history": [],
    "boot_screen": True,
    "boot_sound": True,
    "boot_style": "long",
    "start_screen": "home",
    "ui_sounds": True,
    "key_sounds": True,
    "sound_volume": 70,
    "exit_animation": True,
    "hack_assist": False,
    "steam_api_key": "",
    "friends_notify": True,
    "youtube_api_key": "",
    "yt_region": "US",
    "yt_autoplay": True,
    "media_in_arch": True,
    "tray": True,
    "window_mode": "fullscreen",
    "window_geometry": "",
    "search_engine": "google",
    "player_layout": "fit",
    "browser_layout": "fit",
    "player_win_rect": None,
    "browser_win_rect": None,
    "browser_bookmarks": [],
    "browser_history": [],
    "media_roots": [],
    "steam_watch": [],
    "steam_watch_at": 0,
    "countdowns": [],
    "taskbar": True,
    "desktop_mode": False,
    "taskbar_autohide_before": None,
    "autostart": False,
    "events": [],
    "wallpaper": "stars",
    "desk_pins": [],
    "desk_pos": {},
    "desk_mascot": True,
    "desk_widgets_on": True,
    "desk_default": True,
    "icons": "tint",
    "toasts": True,
    "toast_music": True,
    "app_windows": [],
    "note_windows": {},
    "world_clocks": [["UTC", "UTC"], ["New York", "America/New_York"], ["London", "Europe/London"], ["Tokyo", "Asia/Tokyo"]],
    "stats": {},
    "achievements": {},
    "index_roots": [],
    "remote_port": 47654,
    "remote_autostart": False,
    "update_repo": "CostcoMobilityScooter/arch",
    "update_branch": "main",
    "update_check": True,
    "update_auto": True,
    "last_update_check": 0,
    "discord_client_id": "",
    "discord_enabled": False,
    "discord_text": "",
    "tidy_last": [],
}


def _copy(v):
    return json.loads(json.dumps(v))


def load_config(path=None):
    """Returns (config, warning). A broken file is backed up, never silently overwritten."""
    path = path or CONFIG_PATH
    cfg, warning = {}, None
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                cfg = json.load(f)
            if not isinstance(cfg, dict):
                raise ValueError("top level is not an object")
        except Exception as e:
            backup = f"{path}.corrupt-{int(time.time())}"
            try:
                shutil.copy2(path, backup)
                where = f"A copy was saved as {os.path.basename(backup)}."
            except OSError:
                where = "Back it up before changing settings."
            bpath, bdata = newest_backup()
            if bdata:
                when = dt.datetime.fromtimestamp(os.path.getmtime(bpath)).strftime("%d %b %Y %H:%M")
                warning = f"Your settings file was damaged, so ARCH restored your backup from {when}. {where}"
                cfg = bdata
            else:
                warning = f"Config couldn't be read ({e}). Started with defaults. {where}"
                cfg = {}
    for k, v in DEFAULT_CONFIG.items():
        cfg.setdefault(k, _copy(v))
    return cfg, warning


def save_config(cfg, path=None):
    """Atomic write: a crash mid-save can't wipe the config (or the vault)."""
    path = path or CONFIG_PATH
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
