"""ARCH on a real Windows desktop: starts the app, runs commands, and exercises the Windows-only parts.
Skipped elsewhere. Run:  python -m unittest discover -s tests -v"""
import os
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import arch as A  # noqa: E402

# every temp folder the tests make goes in one place that's deleted when the run ends
import atexit as _atexit  # noqa: E402
import shutil as _shutil  # noqa: E402
import tempfile as _tempfile  # noqa: E402
_TEST_TMP = _tempfile.mkdtemp(prefix="arch_tests_")
_tempfile.tempdir = _TEST_TMP
_atexit.register(_shutil.rmtree, _TEST_TMP, True)

ON_WINDOWS = sys.platform == "win32"


@unittest.skipUnless(ON_WINDOWS, "Windows only")
class WindowsParts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        A.CONFIG_PATH = os.path.join(cls.tmp, "arch_config.json")
        A.ERROR_LOG = os.path.join(cls.tmp, "arch_errors.log")
        cfg, warn = A.load_config(A.CONFIG_PATH)
        cfg.update(boot_screen=False, hum=False, ui_sounds=False, tray=False, hotkey="", update_check=False, start_screen="console")
        cls.app = A.Arch(cfg, warn, None)
        cls.pump(2.0)

    @classmethod
    def pump(cls, secs):
        end = time.time() + secs
        while time.time() < end:
            cls.app.root.update()
            time.sleep(0.02)

    @classmethod
    def tearDownClass(cls):
        try:
            cls.app.root.destroy()
        except Exception:
            pass

    def errors(self):
        if not os.path.exists(A.ERROR_LOG):
            return ""
        with open(A.ERROR_LOG, encoding="utf-8") as f:
            return f.read()

    def test_commands_run_cleanly(self):
        for cmd in ("help files", "calc 2+2", "unit 5 km to mi", "sys", "doctor", "win", "games", "theme amber",
                    "theme green", "app calc", "app notes", "settings", "start", "palette", "focus block", "ws",
                    "agenda", "share", "snaps", "achievements", "whatsnew", "backup list", "plugins", "access",
                    "shell", "shell startup", "shell bar on", "vol", "games list"):
            self.app.execute(cmd)
            self.pump(0.15)
            if self.app.overlay:
                self.app.close_overlay()
        self.pump(1.0)
        self.assertEqual(self.errors(), "", "ARCH logged errors")

    def test_quick_settings_panel(self):
        self.app.open_quick_settings()
        self.assertEqual(self.app.overlay["kind"], "quick")
        self.pump(8.0)                                   # the radios and brightness load on a thread
        canvas = self.app.overlay["widget"]
        canvas.event_generate("<KeyPress>", keysym="Down")
        canvas.event_generate("<KeyPress>", keysym="Up")
        self.pump(0.3)
        self.app.close_overlay()
        self.assertEqual(self.errors(), "", "ARCH logged errors")

    def test_monitor_and_window_frames(self):
        hwnd = self.app._own_hwnd()
        rect = A.monitor_rect(hwnd)
        self.assertTrue(rect and rect[2] > 0 and rect[3] > 0)
        import tkinter as tk
        top = tk.Toplevel(self.app.root)
        top.overrideredirect(True)
        top.geometry("300x200+50+50")
        self.pump(0.3)
        h = int(top.wm_frame(), 16)
        A.set_window_frame(h, True)
        self.pump(0.2)
        framed = A.get_window_rect(h)
        A.set_window_frame(h, False)
        self.pump(0.2)
        self.assertTrue(framed and framed[2] >= 300)
        top.destroy()

    def test_icon_extraction(self):
        rgba = A.extract_icon_rgba(os.path.join(os.environ["WINDIR"], "notepad.exe"), 32)
        self.assertIsNotNone(rgba)
        self.assertTrue(any(rgba[3::4]), "the icon has visible pixels")

    def test_screen_capture(self):
        x, y, w, h, rgba = A.capture_screen()
        self.assertEqual(len(rgba), w * h * 4)
        self.assertGreater(w, 100)

    def test_window_list_and_taskbar_state(self):
        self.assertIsInstance(A.list_windows(), list)
        self.assertIn(A.taskbar_autohide(), (True, False))

    def test_shortcut(self):
        lnk = os.path.join(self.tmp, "ARCH test.lnk")
        A.make_shortcut(lnk, sys.executable, "-V", self.tmp, "")
        self.assertTrue(os.path.exists(lnk))

    def test_player_backend(self):
        self.assertIn(self.app.player_backend(), ("webview", "edge", None))

    def test_speech_voice_starts(self):
        sp = A.Speaker()
        sp.say("test")
        time.sleep(1.5)
        ok = sp.proc is not None and sp.proc.poll() is None
        sp.stop()
        self.assertTrue(ok, "Windows speech didn't start")


if __name__ == "__main__":
    unittest.main()
