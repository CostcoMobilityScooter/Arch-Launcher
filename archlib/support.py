"""ARCH · support: crash reports, the keyboard shortcut list, and the data folder."""


SHORTCUTS = [
    ("anywhere", [("ctrl+k", "command palette: search and run anything"), ("F1", "help"),
                  ("F2", "quick settings: Wi-Fi, Bluetooth, volume, brightness"),
                  ("F11", "fullscreen (the video or browser if one is open, otherwise ARCH)"),
                  ("esc", "back out one step: question → panel → fullscreen → video → typed text → hide"),
                  ("your hotkey", "show or hide ARCH from any app (hotkey to change it)")]),
    ("the prompt", [("tab", "complete a command, app or file"), ("↑ ↓", "earlier commands"),
                    ("enter", "run it"), ("!!", "run the last command again")]),
    ("browser", [("ctrl+t", "new tab"), ("ctrl+w", "close tab"), ("ctrl+tab", "next tab"),
                 ("ctrl+shift+tab", "previous tab")]),
    ("video player", [("space", "pause / play (fullscreen)"), ("← →", "skip 10 seconds (fullscreen)"),
                      ("↑ ↓", "volume (fullscreen)"), ("F11 · f", "fullscreen on / off")]),
    ("vault", [("enter", "copy the password"), ("space", "show / hide it"), ("ctrl+u", "copy the username"),
               ("ctrl+c", "copy the 2FA code"), ("ctrl+o", "open the website"), ("ctrl+n / ctrl+e", "new / edit"),
               ("ctrl+g", "password generator"), ("ctrl+f", "favorite"), ("tab", "all · favorites · 2FA · needs attention"),
               ("ctrl+s · esc", "save / cancel the form"), ("del", "delete")]),
    ("snap", [("drag", "pick an area"), ("enter", "copy"), ("s", "save"), ("esc", "cancel")]),
    ("app windows", [("drag the title", "move"), ("drag the corner", "resize"), ("double-click the title", "minimize")]),
]


class _SupportMixin:
    def build_report(self):
        """Everything useful for fixing a problem, with your name and folders blanked out."""
        import platform
        home, user = os.path.expanduser("~"), os.environ.get("USERNAME") or os.environ.get("USER") or "\0"
        lines = [f"ARCH {VERSION} · {platform.platform()} · Python {sys.version.split()[0]} · Tk {getattr(tk, 'TkVersion', '?')}",
                 f"mode: {'safe' if SAFE_MODE else 'normal'}{' · portable' if PORTABLE else ''} · plugins: {len(self.plugins)}",
                 "", "checks:"]
        try:
            for sec, label, status, detail, fix in self._doctor_checks():
                if status != "ok":
                    lines.append(f"  [{status}] {label}: {detail}")
        except Exception:
            lines.append("  (couldn't run the checks)")
        lines += ["", "recent errors:"]
        try:
            with open(ERROR_LOG, encoding="utf-8", errors="replace") as f:
                blocks = f.read().split("--- ")[1:]
            for b in blocks[-3:]:
                lines.append("--- " + b.strip()[-2500:])
            if not blocks:
                lines.append("  none")
        except OSError:
            lines.append("  none")
        text = "\n".join(lines).replace(home, "~")
        if len(user) > 2:
            text = text.replace(user, "<you>")
        return text

    @command("report", "see (and copy) a problem report to send", "report | report send", group="Console",
             aliases=("bug",), complete=lambda a, h: ["send"])
    def c_report(self, arg):
        text = self.build_report()
        path = os.path.join(DATA_DIR, "arch_report.txt")
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
        except OSError:
            path = None
        self.copy_to_clipboard(text)
        for ln in text.splitlines()[:14]:
            self.w(f"  {ln}\n", "dim")
        self.line("Copied to the clipboard" + (f" and saved as {path}" if path else "") +
                  ". Your name and folders are blanked out.", "good")
        repo = self.cfg.get("update_repo")
        if arg.strip() == "send" and repo:
            body = urllib.parse.quote(f"What happened:\n\nWhat I expected:\n\n```\n{text[:5500]}\n```")
            self.open_url(f"https://github.com/{repo}/issues/new?title={urllib.parse.quote('Bug: ')}&body={body}")
        elif arg.strip() == "send":
            self.line("Paste it wherever you're asking for help (the clipboard has it).", "dim")

    @command("keys", "every keyboard shortcut in one place", group="Console", aliases=("shortcuts",))
    def c_keys(self, arg):
        for area, keys in SHORTCUTS:
            self.w(f"\n  {area}\n", "bold")
            for k, what in keys:
                self.w(f"    {k:<18}", "info")
                self.w(f"{what}\n")

    @command("data", "where your settings, vault and logs are kept", "data | data open", group="Console",
             complete=lambda a, h: ["open"])
    def c_data(self, arg):
        if arg.strip() == "open":
            open_target(DATA_DIR)
            return
        self.kv("your data", DATA_DIR + (" (portable)" if PORTABLE else ""))
        self.kv("ARCH itself", BASE_DIR)
        self.kv("backups", backup_dirs()[0])
        self.line("data open shows the folder · settings, vault, plugins, logs and browser data all live there", "dim")
