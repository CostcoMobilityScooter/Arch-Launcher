"""ARCH · the Arch class assembled from its parts, and the entry point."""


class Arch(_CoreMixin, _CommandsMixin, _BootMixin, _FilesSystemMixin, _RemoteMixin, _UpdaterMixin, _DiscordMixin, _ShellMixin, _StartAppsMixin, _SettingsMixin, _BrowsingMixin, _OwnBrowserMixin, _ShellWindowsMixin, _DoctorMixin, _PaletteMixin, _TrayExtrasMixin, _SteamMixin, _YouTubeMixin, _HackMixin, _FocusMixin, _CaptureMixin, _CalGamesMixin, _ThemeAccessMixin, _VaultMixin, _SupportMixin, _WelcomeMixin, _DiscordStudioMixin, _DesktopShellMixin, _QuickSettingsMixin, _GamesLibraryMixin, _HomeMediaMixin, _GamingMixin, _FriendsMixin, _LockMixin):
    """The app: one object, its methods spread across the archlib parts by area."""


# ── Entry point ───────────────────────────────────────────────────────────────

def claim_single_instance():
    """Returns a listening socket, or None if ARCH is already running (in which case it's told to show itself)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if IS_WIN:
        s.setsockopt(socket.SOL_SOCKET, getattr(socket, "SO_EXCLUSIVEADDRUSE", socket.SO_REUSEADDR), 1)
    try:
        s.bind(("127.0.0.1", SINGLE_INSTANCE_PORT))
        s.listen(4)
        return s
    except OSError:
        s.close()
        try:
            with socket.create_connection(("127.0.0.1", SINGLE_INSTANCE_PORT), timeout=1) as c:
                c.sendall(b"show")
        except OSError:
            return "unknown"  # port busy for another reason: just run without single-instance support
        return None


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--install-shortcuts":
        sys.exit(install_shortcuts())
    if len(sys.argv) > 1 and sys.argv[1] == "--browser":
        run_browser_window(sys.argv[2:])
        return
    if len(sys.argv) > 1 and sys.argv[1] == "--player":
        run_player_window(sys.argv[2:])
        return
    if SHELL_MODE and IS_WIN and not shell_guard():
        return                                            # failed to start twice: Explorer has the desktop
    if tk is None:
        if SHELL_MODE and IS_WIN:
            shell_fallback("ARCH couldn't find tkinter, so shell mode was turned off.")
        print("ARCH needs tkinter (it ships with the python.org installer).")
        return
    listener = claim_single_instance()
    if listener is None:
        return
    cfg, warning = load_config()
    updated = install_staged_update(cfg)
    if updated:
        if listener != "unknown":
            listener.close()                              # the new copy needs the single-instance port
        if updated == "restart":
            subprocess.Popen([sys.executable, os.path.abspath(__file__)] + sys.argv[1:], cwd=BASE_DIR, close_fds=True)
        return
    try:
        app = Arch(cfg, warning, listener if listener != "unknown" else None)
    except Exception:
        with open(ERROR_LOG, "a", encoding="utf-8") as f:
            f.write(f"--- {dt.datetime.now().isoformat()} (startup)\n{traceback.format_exc()}\n")
        if SHELL_MODE and IS_WIN:                         # never leave an empty desktop
            shell_fallback(f"ARCH crashed while starting as your desktop, so shell mode was turned off. "
                           f"Details: {ERROR_LOG}")
            return
        try:
            from tkinter import messagebox
            r = tk.Tk()
            r.withdraw()
            if SAFE_MODE:
                messagebox.showerror("ARCH couldn't start", "ARCH couldn't start, even in safe mode.\n\n"
                                     f"Details were saved to:\n{ERROR_LOG}\n\nSend that file so it can be fixed.")
            elif messagebox.askyesno("ARCH couldn't start", "Something went wrong while starting.\n\n"
                                     f"Details were saved to:\n{ERROR_LOG}\n\n"
                                     "Try again in safe mode (plugins and extras off)?"):
                subprocess.Popen([sys.executable] + ([] if getattr(sys, "frozen", False) else [os.path.abspath(__file__)])
                                 + ["--safe"], close_fds=True)
        except Exception:
            pass
        return
    app.root.mainloop()
