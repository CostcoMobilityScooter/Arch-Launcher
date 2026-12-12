"""ARCH · command registry."""

# ── Command registry ──────────────────────────────────────────────────────────
# Every command is registered once, with its help text. Help, autocomplete and
# "did you mean" all come from this table, so they can't drift out of sync.

class Cmd:
    def __init__(self, name, fn, summary, usage, group, aliases, complete):
        self.name, self.fn, self.summary = name, fn, summary
        self.usage, self.group, self.aliases, self.complete = usage or name, group, aliases, complete


COMMANDS: dict = {}
CMD_ALIASES: dict = {}
GROUP_ORDER = ["Launch", "Web", "Productivity", "AI", "Games", "System", "Files", "Network", "Connect",
               "Security", "Look & feel", "Console"]


def command(name, summary, usage="", group="Console", aliases=(), complete=None):
    def deco(fn):
        COMMANDS[name] = Cmd(name, fn, summary, usage, group, aliases, complete)
        for a in aliases:
            CMD_ALIASES[a] = name
        return fn
    return deco


# ── Help: topics and examples ────────────────────────────────────────────────

HELP_TOPICS = [
    ("start here", "the handful you'll use most",
     ["help", "tour", "palette", "start", "settings", "app", "browse", "files", "f", "fav", "yt", "doctor", "backup", "exit"]),
    ("apps & launching", "open programs, ARCH apps and shortcuts",
     ["start", "ws", "app", "apps", "fav", "recent", "top", "open", "alias", "run", "sh", "scripts", "term", "rescan"]),
    ("web & media", "browse, watch and listen",
     ["browse", "yt", "ytm", "library", "video", "search", "news", "weather"]),
    ("notes & time", "notes, todos, timers and quick tools",
     ["focus", "agenda", "calendar", "snap", "snaps", "clipboard", "note", "todo", "timer", "stopwatch", "pomodoro", "clock", "cal", "countdown", "calc", "unit", "clip", "tpl",
      "sticky", "paint"]),
    ("files", "find, browse and tidy your files",
     ["files", "f", "go", "find", "ls", "cd", "pwd", "tree", "size", "big", "dupes", "tidy", "preview", "diff", "zip",
      "unzip", "index"]),
    ("your pc", "windows, sound, power and system info",
     ["win", "background", "vol", "mute", "pause", "next", "prev", "np", "music", "power", "lockpc", "sleep", "restart", "shutdown",
      "signout", "sys", "mem", "monitor", "dash", "ps", "kill", "battery", "startup", "shell", "quick"]),
    ("network", "wi-fi and connection tools",
     ["wifi", "ip", "ping", "dns", "whois", "tracert", "ports", "speedtest", "headers"]),
    ("games", "your games, play stats, free games and deals, Steam and achievements",
     ["games", "play", "stats", "deals", "steam", "achievements", "hack", "matrix", "banner"]),
    ("ai & connections", "the AI, Discord, your phone and updates",
     ["ai", "apikey", "discord", "remote", "share", "update"]),
    ("security", "password lock, the encrypted vault and 2FA codes", ["lock", "vault", "code"]),
    ("customize", "how ARCH looks, sounds and starts",
     ["settings", "theme", "access", "say", "font", "fullscreen", "sound", "boot", "icons", "toasts", "taskbar", "tray", "cursor",
      "opacity", "prompt", "mood", "motd", "quote", "profile", "screensaver", "autoclose", "autostart", "hotkey",
      "topmost"]),
    ("console", "the console itself, history and automation",
     ["about", "palette", "keys", "doctor", "report", "data", "backup", "restore", "whatsnew", "plugins", "clear", "history", "stop", "hide", "events",
      "cron", "macro", "config", "exit"]),
]

HELP_EXAMPLES = {
    "help": ["help files", "help browse", "help timer"],
    "start": ["start"],
    "settings": ["settings"],
    "app": ["app notes", "app calc", "app console", "app paint"],
    "browse": ["browse github.com", "browse new youtube.com", "browse tabs", "browse how to bake bread", "browse size window",
               "browse bookmarks"],
    "files": ["files", "files ~/Downloads"],
    "f": ["f essay", "f tax 2025 pdf"],
    "go": ["go 2", "go 2 folder"],
    "fav": ["fav add chrome", "fav", "fav 1"],
    "yt": ["yt", "yt lofi beats", "yt queue 2 4", "yt pause", "yt seek 1:30", "yt size window"],
    "ytm": ["ytm daft punk", "ytm trending"],
    "library": ["library", "library add D:\\Movies", "library rescan"],
    "video": ["video ~/Videos/clip.mp4", "video ~/Music", "video size full"],
    "search": ["search python tkinter"],
    "weather": ["weather", "weather Tokyo"],
    "news": ["news"],
    "lock": ["lock set", "lock now", "lock after 10", "lock strict on"],
    "vault": ["vault", "vault add github", "vault get github", "vault gen", "vault gen easy", "vault check",
              "vault import ~/Downloads/passwords.csv", "vault lock", "vault anim short"],
    "code": ["code github"],
    "exit": ["exit"],
    "apps": ["apps", "apps chrome"],
    "alias": ["alias add gh https://github.com", "alias add r https://reddit.com/search?q={q}"],
    "open": ["open ~/Documents", "open https://github.com"],
    "run": ["run notepad"],
    "sh": ["sh ipconfig", "sh git status"],
    "note": ["note buy milk", "note", "note rm 1"],
    "todo": ["todo finish essay", "todo", "todo done 1", "todo clear"],
    "timer": ["timer 10m tea", "timer 1h30m", "timer"],
    "stopwatch": ["sw start", "sw lap", "sw stop"],
    "pomodoro": ["pomo", "pomo start 50 10", "pomo stop"],
    "cal": ["cal", "cal 12 2026"],
    "countdown": ["countdown add 2026-12-19 winter break", "countdown"],
    "calc": ["calc", "calc 2^10 / sqrt(16)", "= (3 + 4) * 2"],
    "unit": ["unit 5 km to mi", "unit 100 f to c", "unit 2 gb to mb"],
    "clip": ["clip", "clip 3"],
    "tpl": ["tpl save sig Thanks,\\nAlex", "tpl sig"],
    "find": ["find *.pdf in ~/Documents"],
    "big": ["big", "big C:\\"],
    "tidy": ["tidy", "tidy undo"],
    "dupes": ["dupes ~/Downloads"],
    "win": ["win", "win disc", "win close chrome"],
    "vol": ["vol 40", "vol up", "vol down 5"],
    "power": ["power"],
    "sys": ["sys"],
    "mem": ["mem", "mem trim"],
    "kill": ["kill notepad"],
    "wifi": ["wifi", "wifi scan", "wifi connect HomeNet", "wifi pass"],
    "ping": ["ping google.com"],
    "hack": ["hack", "hack master", "hack daily", "hack stats"],
    "games": ["games", "games valorant", "games list", "games refresh"],
    "play": ["play portal", "play 2", "play league", "play last"],
    "stats": ["stats", "stats list"],
    "deals": ["deals", "deals list", "deals refresh"],
    "agenda": ["agenda", "agenda 14"],
    "calendar": ["calendar add https://calendar.google.com/calendar/ical/…/basic.ics school", "calendar", "calendar remind 15"],
    "steam": ["steam", "steam news hades", "steam price hades", "steam watch hades", "steam friends", "steam friends off"],
    "ai": ["ai what's a good name for a cat?", "ai clear"],
    "apikey": ["apikey set"],
    "discord": ["discord", "discord on", "discord custom", "discord preset studying", "discord auto", "discord private on",
                "discord post hello everyone", "discord post snap", "discord post song", "discord setup"],
    "remote": ["remote on", "remote pin"],
    "share": ["share ~/Documents/essay.pdf", "share snap", "share", "share inbox"],
    "update": ["update check", "update"],
    "theme": ["theme", "theme amber", "theme edit", "theme export", "theme import ~/Downloads/ocean.archtheme", "theme random"],
    "access": ["access", "access large on", "access contrast on", "access speak on"],
    "say": ["say hello there"],
    "font": ["font 15", "font family Cascadia Mono"],
    "fullscreen": ["fullscreen", "fullscreen arch"],
    "sound": ["sound test", "sound keys off", "sound volume 40"],
    "boot": ["boot", "boot short", "boot off"],
    "cron": ["cron add at 09:00 weather", "cron add every 30 sh git pull", "cron"],
    "macro": ["macro rec morning", "macro stop", "macro run morning"],
    "history": ["history"],
    "snap": ["snap", "snap 3", "snap folder"],
    "clipboard": ["clipboard"],
    "focus": ["focus 25m essay", "focus 1h", "focus show", "focus block add roblox", "focus pomo on", "focus stop"],
    "ws": ["ws save homework", "ws add homework timer 45m", "ws close homework discord", "ws homework", "ws"],
    "palette": ["palette"],
    "keys": ["keys"],
    "tour": ["tour"],
    "about": ["about"],
    "report": ["report", "report send"],
    "data": ["data", "data open"],
    "doctor": ["doctor"],
    "backup": ["backup", "backup list"],
    "restore": ["restore", "restore 1"],
    "plugins": ["plugins", "plugins reload", "plugins folder"],
    "events": ["events"],
}


def help_topic_of(name):
    """The first topic (after 'start here') a command belongs to."""
    for topic, _, cmds in HELP_TOPICS[1:]:
        if name in cmds:
            return topic
    return "console"


def help_search(text):
    """Commands matching words in their name, other names or description, best first."""
    words = [w for w in text.lower().split() if w]
    if not words:
        return []
    scored = []
    for name, c in COMMANDS.items():
        hay = " ".join([name, " ".join(c.aliases), c.summary.lower(), c.usage.lower()])
        if all(w in hay for w in words):
            score = (0 if name.startswith(words[0]) else 1 if words[0] in name else 2, len(name))
            scored.append((score, name))
    return [n for _, n in sorted(scored)]


def find_command(word):
    word = word.lower()
    return COMMANDS.get(word) or COMMANDS.get(CMD_ALIASES.get(word, ""))
