"""ARCH's logic tests: no window needed. Run:  python -m unittest discover -s tests -v"""
import datetime as dt
import os
import shutil
import sys
import tempfile
import time
import types
import unittest
import zlib

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import arch as A  # noqa: E402

# every temp folder the tests make goes in one place that's deleted when the run ends
_TEST_TMP = tempfile.mkdtemp(prefix="arch_tests_")
tempfile.tempdir = _TEST_TMP
import atexit  # noqa: E402
atexit.register(shutil.rmtree, _TEST_TMP, True)


class Calc(unittest.TestCase):
    def test_math(self):
        self.assertEqual(A.safe_calc("2^10 / sqrt(16)"), 256)
        self.assertEqual(A.safe_calc("(3 + 4) * 2"), 14)

    def test_rejects_code(self):
        for bad in ("__import__('os')", "open('x')", "().__class__"):
            with self.assertRaises(Exception):
                A.safe_calc(bad)

    def test_units(self):
        value, unit_from, unit_to = A.convert_units("5 km to mi")
        self.assertAlmostEqual(value, 3.1069, places=3)
        self.assertEqual((unit_from, unit_to), ("km", "mi"))

    def test_durations(self):
        self.assertEqual(A.parse_duration("1h30m"), 5400)
        self.assertEqual(A.parse_duration("10m"), 600)


class Text(unittest.TestCase):
    def test_fuzzy(self):
        self.assertEqual(A.fuzzy_match("chrm", ["chrome", "discord", "steam"], 1), ["chrome"])

    def test_addresses(self):
        self.assertEqual(A.to_address("github.com"), "https://github.com")
        self.assertEqual(A.to_address("127.0.0.1:5000"), "http://127.0.0.1:5000")
        self.assertTrue(A.to_address("how to bake bread").startswith("https://duckduckgo.com/?q=how+to+bake"))

    def test_blocked_sites(self):
        block = ["youtube.com", "discord"]
        self.assertEqual(A.site_blocked("https://www.youtube.com/watch?v=1", block), "youtube.com")
        self.assertIsNone(A.site_blocked("https://github.com", block))


class Help(unittest.TestCase):
    def test_every_command_has_a_topic(self):
        listed = {c for _, _, cmds in A.HELP_TOPICS for c in cmds}
        missing = sorted(n for n in A.COMMANDS if n not in listed and getattr(A.COMMANDS[n], "plugin", None) is None)
        self.assertEqual(missing, [])

    def test_examples_are_real_commands(self):
        for name, examples in A.HELP_EXAMPLES.items():
            self.assertIn(name, A.COMMANDS)
            for e in examples:
                self.assertIsNotNone(A.find_command(e.split()[0].lstrip("=") or "calc"), e)


class Images(unittest.TestCase):
    def test_png_roundtrip(self):
        w, h = 4, 3
        rgba = bytearray(bytes((10, 20, 30, 255)) * (w * h))
        path = os.path.join(tempfile.mkdtemp(), "x.png")
        A.write_png(path, w, h, rgba)
        with open(path, "rb") as f:
            data = f.read()
        self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"))
        idat = data[data.index(b"IDAT") + 4:data.index(b"IEND") - 8]
        raw = zlib.decompress(idat)
        self.assertEqual(len(raw), h * (1 + w * 4))
        self.assertEqual(raw[1:5], bytes((10, 20, 30, 255)))

    def test_crop_and_ink(self):
        w, h = 20, 10
        rgba = bytearray(w * h * 4)
        for y in range(h):
            for x in range(w):
                rgba[(y * w + x) * 4:(y * w + x) * 4 + 4] = bytes((x, y, 0, 255))
        out = A.crop_rgba(rgba, w, 5, 2, 6, 4)
        self.assertEqual(out[0:3], bytes((5, 2, 0)))
        A.draw_strokes(out, 6, 4, [("#ff0000", 2, [0, 0, 5, 3])])
        self.assertEqual(out[0:3], bytes((255, 0, 0)))

    def test_theme_from_accent(self):
        t = A.theme_from_accent("#00ff88")
        self.assertEqual(set(t), set(A.THEME_KEYS))
        self.assertNotEqual(A.theme_from_accent("#ff2233")["err"], A.theme_from_accent("#00ff88")["err"])


class Calendar(unittest.TestCase):
    def test_weekly_with_skip(self):
        mon = dt.datetime(2026, 1, 5, 9, 0)
        ics = ("BEGIN:VCALENDAR\nBEGIN:VEVENT\nUID:x\nSUMMARY:Class\nDTSTART:20260105T090000\nDTEND:20260105T100000\n"
               "RRULE:FREQ=WEEKLY;BYDAY=MO,WE;COUNT=6\nEXDATE:20260112T090000\nEND:VEVENT\nEND:VCALENDAR\n")
        evs = A.parse_ics(ics, mon - dt.timedelta(days=1), mon + dt.timedelta(days=60))
        self.assertEqual(len(evs), 5)
        self.assertEqual({e["start"].strftime("%a") for e in evs}, {"Mon", "Wed"})

    def test_all_day_and_cancelled(self):
        ics = ("BEGIN:VEVENT\nSUMMARY:Trip\nDTSTART;VALUE=DATE:20260301\nDTEND;VALUE=DATE:20260302\nEND:VEVENT\n"
               "BEGIN:VEVENT\nSUMMARY:Gone\nSTATUS:CANCELLED\nDTSTART:20260301T100000\nEND:VEVENT\n")
        evs = A.parse_ics(ics, dt.datetime(2026, 2, 28), dt.datetime(2026, 3, 5))
        self.assertEqual([(e["title"], e["allday"]) for e in evs], [("Trip", True)])


class Index(unittest.TestCase):
    def test_search(self):
        root = tempfile.mkdtemp()
        os.makedirs(os.path.join(root, "school"))
        for name in ("history essay.docx", "tax 2025.pdf", "notes.txt"):
            open(os.path.join(root, "school", name), "w").close()
        idx = A.FileIndex.build([root])
        hits = [os.path.basename(p) for p, _ in idx.search(["essay"], 5)]
        self.assertEqual(hits, ["history essay.docx"])
        shutil.rmtree(root)


class Vault(unittest.TestCase):
    def test_totp_rfc6238_vectors(self):
        import base64
        cases = [("SHA1", b"12345678901234567890", 59, "94287082"), ("SHA1", b"12345678901234567890", 1111111109, "07081804"),
                 ("SHA256", b"12345678901234567890123456789012", 59, "46119246"),
                 ("SHA512", b"1234567890123456789012345678901234567890123456789012345678901234", 59, "90693936")]
        for algo, key, t, want in cases:
            otp = {"secret": base64.b32encode(key).decode(), "digits": 8, "period": 30, "algo": algo}
            self.assertEqual(A.totp_code(otp, t)[0], want)

    def test_otpauth_link(self):
        otp = A.parse_otp("otpauth://totp/GitHub:me?secret=JBSWY3DPEHPK3PXP&issuer=GitHub")
        self.assertEqual((otp["secret"], otp["digits"], otp["period"]), ("JBSWY3DPEHPK3PXP", 6, 30))
        with self.assertRaises(ValueError):
            A.parse_otp("not a key!")

    @unittest.skipUnless(A.Fernet, "needs cryptography")
    def test_entries_old_and_new(self):
        key = A.Fernet.generate_key()
        old = A.vault_encrypt(key, "hunter22")
        self.assertEqual(A.entry_load(key, old), {"password": "hunter22"})
        new = A.entry_dump(key, {"username": "me@mail", "password": "pw", "url": "x.com"})
        self.assertEqual(A.entry_load(key, new)["username"], "me@mail")
        self.assertNotIn("me@mail", new)                  # "@" can't turn up in the encrypted text by chance

    def test_generator_and_strength(self):
        pw = A.gen_password(24)
        self.assertEqual(len(pw), 24)
        self.assertGreaterEqual(A.password_strength(pw)[0], 3)
        self.assertEqual(A.password_strength("password1")[0], 0)


class Discord(unittest.TestCase):
    def test_scramble_resolves(self):
        self.assertEqual(A.scramble("github", 1), "github")
        self.assertEqual(len(A.scramble("github", 0.5)), 6)
        self.assertTrue(A.scramble("github", 0.5).startswith("git"))


class Foundations(unittest.TestCase):
    def test_damaged_settings_restore_from_backup(self):
        import json
        d = tempfile.mkdtemp()
        old = (A.CONFIG_PATH, os.environ.get("USERPROFILE"), os.environ.get("HOME"))
        os.environ["HOME"] = os.environ["USERPROFILE"] = d
        try:
            os.makedirs(os.path.join(d, "Documents", "ARCH backups"))
            with open(os.path.join(d, "Documents", "ARCH backups", "arch-backup-2026-01-01-000000.json"), "w") as f:
                json.dump({"theme": "amber", "todos": [{"text": "x", "done": False}]}, f)
            A.CONFIG_PATH = os.path.join(d, "arch_config.json")
            with open(A.CONFIG_PATH, "w") as f:
                f.write('{"theme": "gre')
            cfg, warning = A.load_config()
            self.assertEqual(cfg["theme"], "amber")
            self.assertIn("restored", warning)
        finally:
            A.CONFIG_PATH = old[0]
            for k, v in (("USERPROFILE", old[1]), ("HOME", old[2])):
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    def test_code_cache_round_trip(self):
        d = tempfile.mkdtemp()
        part = os.path.join(d, "part.py")
        with open(part, "w") as f:
            f.write("X = 41 + 1\n")
        for _ in range(2):                                  # compile, then load from the cache
            g = {}
            exec(A._code_for(part, d), g)
            self.assertEqual(g["X"], 42)
        self.assertTrue(os.path.exists(os.path.join(d, "part.py.archc")))


class DiscordPhrases(unittest.TestCase):
    def test_missing_pieces_vanish(self):
        self.assertEqual(A.fill_phrase("Paused · by {channel}", {}), "Paused")
        self.assertEqual(A.fill_phrase("{title}", {"title": "lofi"}), "lofi")
        self.assertEqual(A.fill_phrase("In a meeting · {event}", {"event": "Math"}), "In a meeting · Math")

    def test_every_phrase_fills_from_its_sample(self):
        for key, ph in A.DISCORD_PHRASES.items():
            self.assertTrue(A.fill_phrase(ph["details"], ph.get("sample", {})), key)


class Security(unittest.TestCase):
    def test_password_hashing(self):
        h = A.hash_password("correct horse")
        self.assertTrue(A.verify_password("correct horse", h))
        self.assertFalse(A.verify_password("wrong", h))


if __name__ == "__main__":
    unittest.main()


class PhoneRemote(unittest.TestCase):
    """Typing a file's path on the phone must not open it (an uploaded .bat would run)."""

    def _stub(self, remote):
        class S:
            pass
        s = S()
        s._remote_ctx, s.apps, s.lines = remote, {"chrome": r"C:\apps\chrome.lnk"}, []
        s.line = lambda text, tag=None: s.lines.append(text)
        s._remote_may_open = lambda t: A.Arch._remote_may_open(s, t)
        return s

    def test_files_blocked_from_phone(self):
        opened, real = [], A.open_target
        A.open_target = opened.append
        try:
            s = self._stub(True)
            A.Arch.launch(s, "evil.bat", r"C:\Users\me\Downloads\ARCH drop\evil.bat")
            self.assertEqual(opened, [])
            self.assertTrue(s.lines)
        finally:
            A.open_target = real

    def test_found_apps_and_pc_still_allowed(self):
        self.assertTrue(A.Arch._remote_may_open(self._stub(True), r"C:\apps\chrome.lnk"))
        self.assertTrue(A.Arch._remote_may_open(self._stub(False), r"C:\anything\x.bat"))


class OwnBrowser(unittest.TestCase):
    """Your everyday browser as a tab in ARCH."""

    def app(self, **cfg):
        a = A.Arch.__new__(A.Arch)
        a.cfg, a.focus, a.player_backend = dict({"web_browser": "own"}, **cfg), None, lambda: "webview"
        a.browser = {"tabs": [{"id": "1", "hwnd": 1, "url": "x", "page_title": ""}, {"id": "own", "own": True, "hwnd": 2}], "active": "own"}
        return a

    def test_titles(self):
        self.assertEqual(A.page_title("New Tab - DuckDuckGo", "DuckDuckGo"), "New Tab")
        self.assertEqual(A.page_title("a - b - Google Chrome", "Chrome"), "a - b")
        self.assertEqual(A.page_title("", "DuckDuckGo"), "DuckDuckGo")

    @unittest.skipUnless(A.IS_WIN and A.psutil, "Windows only")
    def test_which_pages_go_there(self):
        a = self.app()
        self.assertTrue(a._own_takes("https://example.com"))
        self.assertFalse(a._own_takes("http://127.0.0.1:5000/home?k=1"))      # ARCH's own pages stay in ARCH
        self.assertFalse(a._own_takes("steam://run/1"))
        self.assertFalse(a._own_takes(None))
        self.assertFalse(self.app(web_browser="arch")._own_takes("https://example.com"))
        a.focus = {"end": 0}                                                  # focus mode can only block sites in ARCH's
        self.assertFalse(a._own_takes("https://example.com"))

    def test_commands_dont_reach_the_wrong_tab(self):
        a = self.app()
        a.browser.update(backend="webview", proc=type("P", (), {"poll": lambda s: None})())
        self.assertFalse(a._browser_send("reload"))

    def test_renamed_repo(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "c.json")
            for repo, want in (("CostcoMobilityScooter/arch", "CostcoMobilityScooter/Arch-Launcher"), ("me/mine", "me/mine")):
                with open(p, "w") as f:
                    A.json.dump({"update_repo": repo}, f)
                self.assertEqual(A.load_config(p)[0]["update_repo"], want)


class ShellWindows(unittest.TestCase):
    def test_arrows_go_where_windows_would(self):
        def walk(keys, zone=None):
            for k in keys.split():
                zone = A.next_zone(zone, k)
            return zone
        self.assertEqual(walk("left"), "left")
        self.assertEqual(walk("left up"), "top left")
        self.assertEqual(walk("left up right"), "top right")
        self.assertIsNone(walk("left right"))
        self.assertEqual(walk("up"), "max")
        self.assertIsNone(walk("up down"))
        self.assertEqual(walk("down"), "min")
        self.assertEqual(walk("right down up"), "right")

    def test_zones_fill_the_screen(self):
        area = (0, 0, 1921, 1051)
        for parts in (("left", "right"), ("top left", "top right", "bottom left", "bottom right"), ("max",)):
            self.assertEqual(sum(w * h for _, _, w, h in (A.zone_rect(z, area) for z in parts)), 1921 * 1051)
        self.assertEqual(A.zone_rect("right", (100, 0, 1000, 500)), (600, 0, 500, 500))

    def test_edges(self):
        scr = (0, 0, 1920, 1080)
        self.assertEqual(A.edge_zone(0, 500, scr), "left")
        self.assertEqual(A.edge_zone(1919, 10, scr), "top right")
        self.assertEqual(A.edge_zone(0, 1079, scr), "bottom left")
        self.assertEqual(A.edge_zone(900, 0, scr), "max")
        self.assertIsNone(A.edge_zone(900, 500, scr))

    def test_strip_keeps_its_order(self):
        a = A.Arch.__new__(A.Arch)

        def order(*hs):
            return [w["hwnd"] for w in a._strip_order([{"hwnd": h} for h in hs])]
        self.assertEqual(order(2, 1), [1, 2])
        self.assertEqual(order(1, 2), [1, 2])             # switching doesn't move them
        self.assertEqual(order(3, 2), [2, 3])


class ShellMode(unittest.TestCase):
    """ARCH as the Windows desktop: the safety net must hand the desktop back to Explorer."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.saved = A.SHELL_STRIKES, A.shell_fallback
        A.SHELL_STRIKES = os.path.join(self.tmp, ".shell_strikes")
        self.fallbacks = []
        A.shell_fallback = self.fallbacks.append

    def tearDown(self):
        A.SHELL_STRIKES, A.shell_fallback = self.saved
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_two_failed_starts_bring_explorer_back(self):
        self.assertTrue(A.shell_guard())           # 1st start
        self.assertTrue(A.shell_guard())           # 2nd start, the 1st never got stable
        self.assertFalse(A.shell_guard())          # 3rd: give up, Explorer takes over
        self.assertEqual(len(self.fallbacks), 1)
        self.assertTrue(A.shell_guard())           # and the count starts over

    def test_stable_run_clears_strikes(self):
        A.shell_guard()
        A._write_strikes(0)                        # what 60 s of running (or a clean quit) does
        A.shell_guard()
        self.assertTrue(A.shell_guard())
        self.assertEqual(self.fallbacks, [])

    def test_command_line_and_detection(self):
        self.assertTrue(A.shell_command_line().endswith("--shell"))
        self.assertTrue(A.is_arch_shell(A.shell_command_line()))
        self.assertFalse(A.is_arch_shell("explorer.exe"))
        self.assertFalse(A.is_arch_shell(None))

    def test_startup_items_skip_disabled_and_arch(self):
        items = [("Discord", "discord.exe", "you", True, "reg"),
                 ("Spotify", "spotify.exe", "you", False, "reg"),
                 ("ARCH", r"C:\x\Startup\ARCH.lnk", "you", True, "file")]
        self.assertEqual(A.startup_items_to_run(items), [("Discord", "discord.exe", "reg")])

    def test_background_apps(self):
        P = lambda pid, ppid, name, exe: {"pid": pid, "ppid": ppid, "name": name, "exe": exe}
        S, D = r"C:\Steam", r"C:\Discord"
        procs = [P(1, 0, "steam.exe", S + r"\steam.exe"), P(2, 1, "steamwebhelper.exe", S + r"\bin\cef\steamwebhelper.exe"),
                 P(3, 1, "game.exe", S + r"\steamapps\common\g\game.exe"), P(4, 0, "Discord.exe", D + r"\app-1\Discord.exe"),
                 P(5, 0, "iCUE.exe", r"C:\Corsair\iCUE.exe"), P(6, 0, "powershell.exe", None), P(9, 0, "services.exe", r"C:\Windows\System32\services.exe"), P(7, 0, "svchost.exe", None),
                 P(8, 0, "Root.exe", r"C:\Root\Root.exe")]
        startup = [("Steam", f'"{S}\\steam.exe" -silent', "reg"), ("Corsair", r'"C:\Corsair\iCUE Launcher.exe" --autorun', "reg"),
                   ("Root", r"C:\x\Root.lnk", "file")]
        apps = {"discord": "d.lnk", "services": "s.lnk", "powershell": "powershell.exe"}
        got = lambda wins: [n for n, _ in A.background_apps(procs, wins, startup, apps)]
        self.assertEqual(got(set()), ["Corsair", "discord", "Root", "Steam"])
        self.assertEqual(got({2, 4}), ["Corsair", "Root"])                 # Steam's window belongs to its helper
        self.assertEqual(got({3}), ["Corsair", "discord", "Root", "Steam"])      # a game's window isn't Steam's
        targets = dict(A.background_apps(procs, set(), startup, apps))
        self.assertEqual(targets["Steam"], "steam://open/main")
        self.assertEqual(targets["Corsair"], r"C:\Corsair\iCUE Launcher.exe")
        self.assertEqual(A.command_exe(r"C:\a b\x.exe /q"), r"C:\a b\x.exe")

    def test_wifi_name(self):
        text = ("    Name                   : Wi-Fi\n    State                  : connected\n"
                "    SSID                   : Home Net\n    BSSID                  : aa:bb:cc:dd:ee:ff\n")
        self.assertEqual(A.parse_wifi_name(text), "Home Net")
        self.assertIsNone(A.parse_wifi_name(text.replace(": connected", ": disconnected")))


class QuickSettings(unittest.TestCase):
    def test_status_parsing(self):
        text = "set=Allowed\nradio:WiFi=On\nradio:Bluetooth=Off\nradio:WiFi=Off\nradio:FM=On\nbrightness=59\n"
        self.assertEqual(A.parse_quick_status(text), {"set": "Allowed", "wifi": "On", "bluetooth": "Off", "brightness": 59})
        self.assertEqual(A.parse_quick_status(""), {})


class GamesLibrary(unittest.TestCase):
    def test_steam_art_in_every_layout(self):
        root = tempfile.mkdtemp()
        cache = os.path.join(root, "appcache", "librarycache")
        os.makedirs(os.path.join(cache, "10", "abc123"))
        os.makedirs(os.path.join(cache, "20"))
        for p in (os.path.join(cache, "10", "abc123", "library_capsule.jpg"),     # newest Steam: a folder deeper
                  os.path.join(cache, "20", "library_600x900.jpg"),               # newer: a folder per game
                  os.path.join(cache, "30_library_hero.jpg")):                    # older: flat names
            open(p, "wb").close()
        try:
            self.assertTrue(A.steam_art_path(root, "10", "cover").endswith("library_capsule.jpg"))
            self.assertTrue(A.steam_art_path(root, "20", "cover").endswith("library_600x900.jpg"))
            self.assertTrue(A.steam_art_path(root, "30", "hero").endswith("30_library_hero.jpg"))
            self.assertIsNone(A.steam_art_path(root, "40", "cover"))
            self.assertIsNone(A.steam_art_path(root, "../x", "cover"))
            self.assertIsNone(A.steam_art_path(root, "10", "secrets"))
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def test_game_ids_are_stable_and_distinct(self):
        a = A.game_id({"source": "steam", "appid": "230410", "name": "Warframe"})
        b = A.game_id({"source": "epic", "name": "Fortnite"})
        self.assertEqual(a, "steam-230410")
        self.assertEqual(b, A.game_id({"source": "epic", "name": "FORTNITE"}))
        self.assertNotEqual(b, A.game_id({"source": "gog", "name": "Fortnite"}))


class VaultRemake(unittest.TestCase):
    def test_health_flags_weak_and_reused(self):
        data = {"a": {"password": "hunter22"}, "b": {"password": "hunter22"}, "c": {"password": "Zq8!pL2#vR9xT4mW"},
                "note": {"kind": "note", "notes": "x"}}
        issues, score = A.vault_health(data)
        self.assertEqual(sorted(issues), ["a", "b"])
        self.assertTrue(any("same password as b" in p for p in issues["a"]))
        self.assertEqual(score, 33)
        self.assertEqual(A.vault_health({})[1], 100)

    def test_old_entries_get_their_names_hidden(self):
        class Fake:
            pass
        app = Fake()
        app.vault_master = A.Fernet.generate_key()
        app.cfg = {"vault": {"github": A.entry_dump(app.vault_master, {"password": "x"})}}
        app.save = lambda: True
        app._vault_touch = lambda: None
        data = A._VaultMixin._vault_entries(app)
        self.assertEqual(list(data), ["github"])
        self.assertTrue(all(k.startswith("e:") for k in app.cfg["vault"]))
        self.assertNotIn("github", str(app.cfg["vault"]))


class MediaCovers(unittest.TestCase):
    def test_id3_picture(self):
        jpg = b"\xff\xd8\xff\xe0fakejpeg"
        body = b"\x00image/jpeg\x00\x03cover\x00" + jpg
        frame = b"APIC" + len(body).to_bytes(4, "big") + b"\x00\x00" + body
        size = len(frame)
        ss = bytes([(size >> 21) & 127, (size >> 14) & 127, (size >> 7) & 127, size & 127])
        path = os.path.join(tempfile.mkdtemp(), "song.mp3")
        with open(path, "wb") as f:
            f.write(b"ID3\x03\x00\x00" + ss + frame + b"\xff\xfb audio")
        self.assertEqual(A.id3_cover(path), (jpg, "image/jpeg"))

    def test_folder_cover(self):
        d = tempfile.mkdtemp()
        for n in ("01 song.mp3", "Folder.jpg", "back.png"):
            open(os.path.join(d, n), "wb").close()
        self.assertTrue(A.folder_cover(d).endswith("Folder.jpg"))


class Gaming(unittest.TestCase):
    def test_stats(self):
        now = time.mktime((2026, 12, 10, 20, 0, 0, 0, 0, -1))
        day = 86400
        log = [["a", "A", int(now - 3600 * 3), 7200], ["a", "A", int(now - day), 3600], ["b", "B", int(now - 2 * day), 1800],
               ["b", "B", int(now - 9 * day), 3600], ["a", "A", int(now - 5 * day), 600]]
        st = A.play_stats(log, now=now, games={"a": 600, "b": 0})
        self.assertEqual(st["week"], 120 + 60 + 30 + 10)
        self.assertEqual(st["last_week"], 60)
        self.assertEqual(st["streak"], 3)
        self.assertEqual(st["top_month"][0]["id"], "a")
        self.assertEqual(st["year"]["top"][0]["name"], "A")
        self.assertEqual(st["alltime"], [{"id": "a", "minutes": 600}])
        self.assertEqual(len(st["days"]), 14)

    def test_store_parsers(self):
        gp = [{"id": 1, "title": "Cool Game (Epic Games) Giveaway", "platforms": "PC, Epic Games Store", "type": "Game",
               "worth": "$19.99", "end_date": "N/A", "open_giveaway_url": "u", "image": "i"},
              {"id": 2, "title": "Key thing", "platforms": "PC, DRM-Free", "type": "Game"}]
        out = A.parse_gamerpower(gp)
        self.assertEqual([(g["title"], g["store"], g["ends"]) for g in out], [("Cool Game", "Epic", "")])
        offer = lambda pct: [{"promotionalOffers": [{"startDate": "s", "endDate": "e", "discountSetting": {"discountPercentage": pct}}]}]
        epic = {"data": {"Catalog": {"searchStore": {"elements": [
            {"title": "Free One", "id": "x", "productSlug": "free-one/home", "keyImages": [{"type": "OfferImageWide", "url": "w"}],
             "promotions": {"promotionalOffers": offer(0), "upcomingPromotionalOffers": []}},
            {"title": "Half Off", "id": "y", "keyImages": [], "promotions": {"promotionalOffers": offer(50)}},
            {"title": "Next", "id": "z", "keyImages": [], "promotions": {"upcomingPromotionalOffers": offer(0)}}]}}}}
        now_l, next_l = A.parse_epic(epic)
        self.assertEqual([(g["title"], g["url"]) for g in now_l], [("Free One", "https://store.epicgames.com/p/free-one")])
        self.assertEqual([g["title"] for g in next_l], ["Next"])
        self.assertEqual(A.money(4899, "USD"), "$48.99")

    def test_tracker_sessions(self):
        class Fake:
            pass
        app = Fake()
        app.cfg, app.toasts_shown, app.saves = {}, [], 0
        app.save = lambda: True
        app.event = lambda *a: None
        app.bump = lambda *a: None
        app.toast = lambda *a: app.toasts_shown.append(a)
        for n in ("_play_update", "_play_end", "_play_started", "_quiet_gaming", "_fmt_play"):
            setattr(app, n, types.MethodType(getattr(A._GamingMixin, n), app) if n != "_fmt_play" else A._GamingMixin._fmt_play)
        g = {"name": "Warframe", "source": "steam", "appid": "230410"}
        t0 = 1_000_000
        app._play_update({"steam-230410": g}, t0)
        self.assertTrue(app._quiet_gaming())
        app._play_update({"steam-230410": g}, t0 + 1800)
        app._play_update({}, t0 + 1810)                       # a blip: not ended yet
        self.assertIn("steam-230410", app.cfg["play_active"])
        app._play_update({}, t0 + 1900)
        self.assertEqual(app.cfg["play_log"], [["steam-230410", "Warframe", t0, 1800]])
        self.assertFalse(app._quiet_gaming())
        self.assertTrue(app.toasts_shown and app.toasts_shown[0][0].startswith("Warframe"))


class Themes(unittest.TestCase):
    def test_day_night(self):
        auto = {"day": "arctic", "night": "synthwave", "from": 7, "to": 19}
        self.assertEqual(A.theme_for_hour(auto, 12), "arctic")
        self.assertEqual(A.theme_for_hour(auto, 23), "synthwave")
        self.assertEqual(A.theme_for_hour(auto, 3), "synthwave")
        self.assertEqual(A.theme_for_hour(dict(auto, **{"from": 20, "to": 6}), 23), "arctic")   # a night-owl "day"

    def test_new_themes_are_complete(self):
        for name, th in A.BUILTIN_THEMES.items():
            self.assertEqual(set(th), set(A.THEME_KEYS), name)
        self.assertTrue(A.HEX_RE.match(A.bright_accent("#202040")))


class AppScan(unittest.TestCase):
    def test_store_apps(self):
        got = A.store_apps_from([{"Name": "Claude", "AppID": "Claude_abc!Claude"}, {"Name": "Get Help", "AppID": "Help_x!App"},
                                 {"Name": "Plain", "AppID": r"C:\\x.exe"}, {"Name": None, "AppID": None}])
        self.assertEqual(got, {"claude": "shell:AppsFolder\\Claude_abc!Claude"})
        self.assertEqual(list(A.store_apps_from({"Name": "One", "AppID": "a!b"})), ["one"])

    def test_url_shortcuts(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            for url, want in (("steam://rungameid/10", True), ("https://example.com", False), ("file://server/x.exe", False)):
                p = os.path.join(d, "x.url")
                with open(p, "w") as f:
                    f.write("[InternetShortcut]\nURL=" + url + "\n")
                self.assertEqual(A.url_is_app(p), want, url)


class Friends(unittest.TestCase):
    def test_news(self):
        p = lambda sid, app=None: {"steamid": sid, "personaname": "F" + sid, **({"gameid": app, "gameextrainfo": "G" + app} if app else {})}
        owned, told = {"10": "Ten", "20": "Twenty"}, {}
        news, cur = A.friend_news(None, [p("1", "10"), p("2")], owned, told, 0)
        self.assertEqual((news, cur), ([], {"1": "10"}))                                        # first look: just take note
        news, cur = A.friend_news(cur, [p("1", "10"), p("2", "20"), p("3", "99")], owned, told, 90)
        self.assertEqual(news, [("F2", "G20", "20")])                                           # 99 isn't yours
        _, cur = A.friend_news(cur, [p("1", "10"), p("2")], owned, told, 180)
        news, cur = A.friend_news(cur, [p("1", "20"), p("2", "20")], owned, told, 270)
        self.assertEqual(news, [("F1", "G20", "20")])                                           # 2 only restarted it
        _, cur = A.friend_news(cur, [], owned, told, 360)
        self.assertEqual(len(A.friend_news(cur, [p("2", "20")], owned, told, 5000)[0]), 1)      # much later: news again


class Updates(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.base, self.wait = os.path.join(self.dir, "app"), os.path.join(self.dir, "updates")
        os.makedirs(os.path.join(self.base, "archlib"))
        for n, text in (("arch.py", "old = 1"), ("archlib/base.py", "old = 2"), ("arch_config.json", "mine")):
            with open(os.path.join(self.base, n), "w") as f:
                f.write(text)
        new = dict(BASE_DIR=self.base, UPDATE_DIR=self.wait, ERROR_LOG=os.path.join(self.dir, "err.log"),
                   save_config=lambda cfg, path=None: None)
        old = {k: getattr(A, k) for k in new}
        self.addCleanup(lambda: [setattr(A, k, v) for k, v in old.items()])
        for k, v in new.items():
            setattr(A, k, v)

    def zip(self, **files):
        import io
        import zipfile
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            for n, text in {"arch.py": "new = 1", "archlib/base.py": "new = 2", "arch_config.json": "theirs", **files}.items():
                z.writestr("ARCH-99.0/" + n, text)
        return b.getvalue()

    def read(self, n):
        with open(os.path.join(self.base, n)) as f:
            return f.read()

    def app(self, data, sums=None, **cfg):
        import hashlib
        sums = sums or hashlib.sha256(data).hexdigest() + "  ARCH-99.0.zip"
        app = types.SimpleNamespace(cfg=cfg, _http_get=lambda url, timeout=0: sums.encode() if url == "sums" else data)
        app._verify = types.MethodType(A._UpdaterMixin._verify, app)
        rel = {"kind": "release", "setup": None, "zip": {"url": "zip", "name": "ARCH-99.0.zip"}, "sums": {"url": "sums"}}
        return lambda: A._UpdaterMixin._stage_update(app, "99.0", rel)

    def test_downloads_then_installs_at_next_start(self):
        self.assertTrue(self.app(self.zip())())
        self.assertEqual(self.read("arch.py"), "old = 1")                  # nothing changes while ARCH runs
        cfg = {}
        self.assertEqual(A.install_staged_update(cfg), "restart")
        self.assertEqual([self.read(n) for n in ("arch.py", "archlib/base.py", "arch_config.json")], ["new = 1", "new = 2", "mine"])
        stamp = os.listdir(os.path.join(self.base, "update_backups"))[0]
        self.assertEqual(self.read(f"update_backups/{stamp}/archlib/base.py"), "old = 2")
        self.assertIsNone(A.install_staged_update(cfg))                    # and only once
        self.assertFalse(self.app(self.zip(), update_tried="99.0")())

    def test_says_no(self):
        self.assertFalse(self.app(self.zip(), update_auto=False)())
        self.assertFalse(self.app(self.zip(), sums="0" * 64 + "  other.zip")())     # no fingerprint to check against
        with self.assertRaises(RuntimeError):
            self.app(self.zip(), sums="0" * 64 + "  ARCH-99.0.zip")()
        self.assertIsNone(A.staged_update())

    def test_bad_updates_leave_arch_alone(self):
        for files in ({"archlib/base.py": "not python ("}, {"../outside.txt": "x"}):
            self.assertTrue(self.app(self.zip(**files))())
            self.assertIsNone(A.install_staged_update({}))
            self.assertEqual(self.read("archlib/base.py"), "old = 2")
        self.assertTrue(self.app(self.zip())())
        with open(os.path.join(self.wait, "ARCH-99.0.zip"), "ab") as f:
            f.write(b"changed")
        self.assertIsNone(A.install_staged_update({}))
        self.assertEqual(self.read("arch.py"), "old = 1")

    def test_failed_swap_puts_files_back(self):
        real, calls = os.replace, []

        def replace(a, b):
            calls.append(b)
            if len(calls) == 2:
                raise PermissionError("in use")
            real(a, b)
        A.os.replace = replace
        try:
            with self.assertRaises(PermissionError):
                A.swap_in_zip(self.zip(), self.base)
        finally:
            A.os.replace = real
        self.assertEqual([self.read("arch.py"), self.read("archlib/base.py")], ["old = 1", "old = 2"])
        self.assertEqual(os.listdir(os.path.join(self.base, "archlib")), ["base.py"])


class LockScreen(unittest.TestCase):
    def test_waits_grow(self):
        self.assertEqual([A.lock_wait(n) for n in (0, 4, 5, 6, 7, 8, 9, 50)], [0, 0, 30, 60, 120, 240, 300, 300])

    def test_note(self):
        self.assertIsNone(A.tries_note([]))
        self.assertTrue(A.tries_note([0]).startswith("1 wrong password was"))
        self.assertTrue(A.tries_note([0, 60]).startswith("2 wrong passwords were"))

    def test_locks_itself_only_when_away(self):
        app = types.SimpleNamespace(cfg={"lock_after": 10, "lock_hash": "x"}, locked=False, prompt_mode=None, player=None,
                                    last_activity=0, _something_fullscreen=lambda: False, n=0)
        app.show_lock = lambda: setattr(app, "n", app.n + 1)
        real, idle = A.system_idle, [0]
        A.system_idle = lambda: idle[0]
        self.addCleanup(setattr, A, "system_idle", real)
        tick = lambda: A._LockMixin._lock_idle_tick(app)
        tick()
        self.assertEqual(app.n, 0)
        idle[0] = 601
        tick()
        self.assertEqual(app.n, 1)
        for k, v in (("player", {}), ("locked", True), ("_something_fullscreen", lambda: True)):
            old = getattr(app, k)
            setattr(app, k, v or {"x": 1})
            tick()
            setattr(app, k, old)
        for k, v in (("play_active", {"g": 1}), ("lock_after", 0), ("lock_hash", "")):
            old = app.cfg.get(k)
            app.cfg[k] = v
            tick()
            app.cfg[k] = old
        self.assertEqual(app.n, 1)


class Sound(unittest.TestCase):
    def test_takes(self):
        a, b = A.Take(0.16, "key0"), A.Take(0.16, "key1")
        for k in (a, b):
            k.key(265)
        x, y = a.pcm(0.3), b.pcm(0.3)
        self.assertEqual(len(x), 2 * int(0.16 * A.SOUND_RATE))
        self.assertNotEqual(x, y)                                # no two clicks alike
        self.assertTrue(0.25 < max(map(abs, x)) / 32767 <= 0.3)
        self.assertEqual(x[-1], 0)

    def test_only_the_chosen_sounds(self):
        app = types.SimpleNamespace(cfg={"ui_sounds": False}, sound=types.SimpleNamespace(play=lambda *a: None))
        app.root = types.SimpleNamespace(focus_displayof=lambda: None)
        s = A.UISound(app)
        self.assertTrue(app.cfg["ui_sounds"])                    # remade, so on once...
        s.paths = {n: [b"a", b"b"] for n in A.SOUNDS}
        self.assertTrue(s.play("key1") and s.play("error") and s.play("start"))
        self.assertFalse(any(s.play(n) for n in ("show", "hide", "launch", "done", "tab", "hack_move1", "lock")))
        app.cfg["ui_sounds"] = False
        A.UISound(app)
        self.assertFalse(app.cfg["ui_sounds"] or s.play("key1"))  # ...and off stays off after that
