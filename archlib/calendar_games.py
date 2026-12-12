"""ARCH · calendar (iCal links, agenda, reminders) and games from other launchers (Epic, GOG, Riot, Xbox, …)."""


# ── calendars ──

WIN_TZ = {"Eastern Standard Time": "America/New_York", "Central Standard Time": "America/Chicago",
          "Mountain Standard Time": "America/Denver", "Pacific Standard Time": "America/Los_Angeles",
          "Alaskan Standard Time": "America/Anchorage", "Hawaiian Standard Time": "Pacific/Honolulu",
          "GMT Standard Time": "Europe/London", "W. Europe Standard Time": "Europe/Berlin",
          "Romance Standard Time": "Europe/Paris", "Central Europe Standard Time": "Europe/Budapest",
          "E. Europe Standard Time": "Europe/Bucharest", "AUS Eastern Standard Time": "Australia/Sydney",
          "Tokyo Standard Time": "Asia/Tokyo", "India Standard Time": "Asia/Kolkata",
          "China Standard Time": "Asia/Shanghai", "UTC": "UTC", "Coordinated Universal Time": "UTC"}


def _ics_time(value, params):
    """iCal date/time → (naive local datetime, all_day)."""
    value = value.strip()
    if params.get("VALUE") == "DATE" or re.fullmatch(r"\d{8}", value):
        return dt.datetime.strptime(value[:8], "%Y%m%d"), True
    t = dt.datetime.strptime(value[:15], "%Y%m%dT%H%M%S")
    if value.endswith("Z"):
        return t.replace(tzinfo=dt.timezone.utc).astimezone().replace(tzinfo=None), False
    tzid = params.get("TZID", "").strip('"')
    if tzid:
        try:
            from zoneinfo import ZoneInfo
            zone = ZoneInfo(WIN_TZ.get(tzid, tzid))
            return t.replace(tzinfo=zone).astimezone().replace(tzinfo=None), False
        except Exception:
            pass
    return t, False                                       # "floating" time: already local


def parse_ics(text, start, end, cal_name=""):
    """Events (with repeats expanded) between start and end, as dicts sorted by start time."""
    text = re.sub(r"\r?\n[ \t]", "", text)                # unfold continuation lines
    events, overrides = [], set()
    for block in re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", text, re.S):
        props = {}
        for line in block.strip().splitlines():
            if ":" not in line:
                continue
            head, _, val = line.partition(":")
            name, *ps = head.split(";")
            params = dict(p.split("=", 1) for p in ps if "=" in p)
            props.setdefault(name.upper(), []).append((val, params))
        if "DTSTART" not in props:
            continue
        get = lambda k: props[k][0][0] if k in props else ""
        unesc = lambda s: s.replace("\\n", " ").replace("\\,", ",").replace("\\;", ";").replace("\\\\", "\\")
        try:
            t0, allday = _ics_time(*props["DTSTART"][0])
            if "DTEND" in props:
                t1, _ = _ics_time(*props["DTEND"][0])
            else:
                m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?", get("DURATION") or "")
                dur = dt.timedelta(days=int(m.group(1) or 0), hours=int(m.group(2) or 0), minutes=int(m.group(3) or 0)) if m \
                    else dt.timedelta(days=1 if allday else 0, hours=0 if allday else 1)
                t1 = t0 + dur
        except ValueError:
            continue
        ev = {"title": unesc(get("SUMMARY")) or "(no title)", "where": unesc(get("LOCATION")), "allday": allday,
              "uid": get("UID"), "cal": cal_name}
        if "RECURRENCE-ID" in props:                     # a moved/changed single repeat
            try:
                overrides.add((ev["uid"], _ics_time(*props["RECURRENCE-ID"][0])[0]))
            except ValueError:
                pass
        if get("STATUS").upper() == "CANCELLED":
            continue
        exdates = set()
        for val, params in props.get("EXDATE", []):
            for v in val.split(","):
                try:
                    exdates.add(_ics_time(v, params)[0])
                except ValueError:
                    pass
        length = t1 - t0
        rule = dict(p.split("=", 1) for p in get("RRULE").split(";") if "=" in p) if "RRULE" in props else None
        for occ in _expand(t0, rule, end):
            if occ in exdates or (ev["uid"], occ) in overrides and "RECURRENCE-ID" not in props:
                continue
            if occ + length >= start and occ <= end:
                events.append(dict(ev, start=occ, end=occ + length))
    events.sort(key=lambda e: (e["start"], not e["allday"]))
    return events


def _expand(t0, rule, until_window):
    if not rule:
        yield t0
        return
    freq, step = rule.get("FREQ", "DAILY"), max(1, int(rule.get("INTERVAL", "1") or 1))
    count = int(rule["COUNT"]) if rule.get("COUNT", "").isdigit() else None
    until = None
    if rule.get("UNTIL"):
        try:
            until = _ics_time(rule["UNTIL"], {})[0]
        except ValueError:
            pass
    stop = min(until_window, until) if until else until_window
    days = [d[-2:] for d in rule.get("BYDAY", "").split(",") if d]
    codes = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]
    n = 0
    for k in range(5000):
        if freq == "WEEKLY":
            week = t0 - dt.timedelta(days=t0.weekday()) + dt.timedelta(weeks=k * step)
            cands = [week + dt.timedelta(days=codes.index(d)) for d in days if d in codes] or [t0 + dt.timedelta(weeks=k * step)]
        elif freq == "DAILY":
            cands = [t0 + dt.timedelta(days=k * step)]
        elif freq == "MONTHLY":
            mo = t0.month - 1 + k * step
            try:
                cands = [t0.replace(year=t0.year + mo // 12, month=mo % 12 + 1)]
            except ValueError:
                cands = []
        elif freq == "YEARLY":
            try:
                cands = [t0.replace(year=t0.year + k * step)]
            except ValueError:
                cands = []
        else:
            cands = [t0] if k == 0 else []
        for c in sorted(cands):
            if c < t0:
                continue
            if c > stop or (count is not None and n >= count):
                return
            n += 1
            yield c
        if not cands and freq not in ("MONTHLY", "YEARLY"):
            return


# ── games from other launchers ──

def scan_other_games():
    """Installed games from Epic, GOG, Riot, Xbox, Battle.net, EA and Ubisoft (Windows)."""
    games = []
    if not IS_WIN:
        return games
    pd = os.environ.get("ProgramData", r"C:\ProgramData")
    # Epic
    for f in glob.glob(os.path.join(pd, "Epic", "EpicGamesLauncher", "Data", "Manifests", "*.item")):
        try:
            with open(f, encoding="utf-8") as fh:
                m = json.load(fh)
            if m.get("bIsIncompleteInstall") or "games" not in [c.lower() for c in m.get("AppCategories", ["games"])]:
                continue
            uri = (f"com.epicgames.launcher://apps/{m['CatalogNamespace']}%3A{m['CatalogItemId']}%3A{m['AppName']}"
                   "?action=launch&silent=true")
            games.append({"name": m["DisplayName"], "source": "epic", "launch": uri, "path": m.get("InstallLocation", "")})
        except (OSError, ValueError, KeyError):
            continue
    try:
        import winreg
    except ImportError:
        return games

    def subkeys(root, path):
        try:
            with winreg.OpenKey(root, path) as k:
                for i in range(winreg.QueryInfoKey(k)[0]):
                    name = winreg.EnumKey(k, i)
                    try:
                        with winreg.OpenKey(k, name) as sk:
                            vals = {}
                            for j in range(winreg.QueryInfoKey(sk)[1]):
                                n, v, _ = winreg.EnumValue(sk, j)
                                vals[n] = v
                            yield name, vals
                    except OSError:
                        continue
        except OSError:
            return
    # GOG
    for _, v in subkeys(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\GOG.com\Games"):
        exe = v.get("exe") or v.get("EXE")
        if v.get("gameName") and exe and os.path.exists(exe):
            games.append({"name": v["gameName"], "source": "gog", "launch": exe, "path": v.get("path", "")})
    # Riot
    try:
        with open(os.path.join(pd, "Riot Games", "RiotClientInstalls.json"), encoding="utf-8") as fh:
            rc = json.load(fh).get("rc_default") or ""
        nice = {"league_of_legends": "League of Legends", "valorant": "VALORANT", "bacon": "Legends of Runeterra",
                "lion": "2XKO"}
        for d in glob.glob(os.path.join(pd, "Riot Games", "Metadata", "*.live")):
            prod = os.path.basename(d).split(".")[0]
            if rc and os.path.exists(rc) and prod != "riot_client":
                games.append({"name": nice.get(prod, prod.replace("_", " ").title()), "source": "riot",
                              "launch": [rc, f"--launch-product={prod}", "--launch-patchline=live"], "path": ""})
    except (OSError, ValueError):
        pass
    # Battle.net / EA / Ubisoft from the installed-programs list
    pubs = {"blizzard": "battle.net", "electronic arts": "ea", "ubisoft": "ubisoft"}
    skip = ("battle.net", "ea app", "ubisoft connect", "origin", "ea desktop", "uninstall")
    for root, path in ((winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
                       (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
                       (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall")):
        for _, v in subkeys(root, path):
            pub, name = str(v.get("Publisher", "")).lower(), str(v.get("DisplayName", ""))
            src = next((s for p, s in pubs.items() if p in pub), None)
            if not src or not name or any(s in name.lower() for s in skip):
                continue
            icon = str(v.get("DisplayIcon", "")).split(",")[0].strip('"')
            if icon.lower().endswith(".exe") and os.path.exists(icon) and "uninst" not in icon.lower():
                games.append({"name": name, "source": src, "launch": icon, "path": v.get("InstallLocation", "")})
    # Xbox / Game Pass: folders in X:\XboxGames, matched to Start-menu app IDs
    xbox = [os.path.basename(d) for drv in "CDEFGH" for d in glob.glob(f"{drv}:\\XboxGames\\*") if os.path.isdir(d)]
    if xbox:
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-Command",
                                "Get-StartApps | Select-Object Name,AppID | ConvertTo-Json -Compress"],
                               capture_output=True, text=True, timeout=20, creationflags=NO_WINDOW)
            apps = json.loads(r.stdout or "[]")
            apps = apps if isinstance(apps, list) else [apps]
            for folder in xbox:
                key = re.sub(r"[^a-z0-9]", "", folder.lower())
                hit = next((a for a in apps if key and key in re.sub(r"[^a-z0-9]", "", str(a.get("Name", "")).lower())), None)
                if hit:
                    games.append({"name": hit["Name"], "source": "xbox", "launch": f"shell:AppsFolder\\{hit['AppID']}", "path": ""})
        except Exception:
            pass
    seen, out = set(), []
    for g in games:
        k = (g["name"].lower(), g["source"])
        if k not in seen:
            seen.add(k)
            out.append(g)
    return sorted(out, key=lambda g: g["name"].lower())


class _CalGamesMixin:
    # ── calendar ──

    def _cal_refresh(self, announce=False):
        cals = self.cfg.get("calendars", [])
        if not cals or self._cal_busy:
            return
        self._cal_busy = True

        def work():
            now = dt.datetime.now()
            start, end = now - dt.timedelta(days=1), now + dt.timedelta(days=31)
            events, errors = [], []
            for c in cals:
                try:
                    txt = self._http_get(c["url"].replace("webcal://", "https://", 1), timeout=20).decode("utf-8", "replace")
                    if "BEGIN:VCALENDAR" not in txt:
                        raise ValueError("that link didn't return a calendar")
                    events += parse_ics(txt, start, end, c.get("name", ""))
                except Exception as e:
                    errors.append(f"{c.get('name') or 'calendar'}: {e}")
            events.sort(key=lambda e: e["start"])
            self.call(self._cal_done, events, errors, announce)
        threading.Thread(target=work, daemon=True).start()

    def _cal_done(self, events, errors, announce):
        self._cal_busy = False
        self.cal_events, self._cal_at = events, time.time()
        if announce:
            if errors:
                for e in errors:
                    self.line(e, "err")
            self.line(f"{len(events)} event{'s' if len(events) != 1 else ''} in the next month.", "good")

    def _cal_tick(self):
        """Every minute: refresh every 30 min, and remind before events."""
        now = time.time()
        if self.cfg.get("calendars") and now - self._cal_at > 1800:
            self._cal_refresh()
        lead = dt.timedelta(minutes=int(self.cfg.get("remind_minutes", 10)))
        tnow = dt.datetime.now()
        for ev in self.cal_events:
            if ev["allday"]:
                continue
            key = (ev["title"], ev["start"])
            if key not in self._reminded and tnow <= ev["start"] <= tnow + lead:
                self._reminded.add(key)
                mins = max(0, int((ev["start"] - tnow).total_seconds() // 60))
                self.toast(ev["title"], f"in {mins} min · {ev['start']:%H:%M}" + (f" · {ev['where']}" if ev["where"] else ""), "⏰")
                self.event(f"{ev['title']} at {ev['start']:%H:%M}", "info")
                self.ui_sound.play("alarm")

    @command("agenda", "your upcoming calendar events", "agenda [days]", group="Productivity")
    def c_agenda(self, arg):
        if not self.cfg.get("calendars"):
            self.line("No calendars yet. Add one with its private iCal link: calendar add <link>", "dim")
            self.line("Google: Calendar settings → your calendar → Secret address in iCal format. "
                      "Outlook: Settings → Calendar → Shared calendars → Publish a calendar → ICS link.", "dim")
            return
        if not self.cal_events and self._cal_at == 0:
            self.line("Fetching your calendars… try again in a moment.", "dim")
            self._cal_refresh(announce=True)
            return
        days = int(arg) if arg.strip().isdigit() else 7
        today = dt.date.today()
        upto = today + dt.timedelta(days=days)
        shown = [e for e in self.cal_events if e["end"] >= dt.datetime.now() and e["start"].date() < upto]
        if not shown:
            self.line(f"Nothing in the next {days} days.", "dim")
            return
        day = None
        for e in shown:
            d = max(e["start"].date(), today)
            if d != day:
                day = d
                label = "today" if d == today else "tomorrow" if d == today + dt.timedelta(days=1) else d.strftime("%A %d %b").lower()
                self.w(f"\n  {label}\n", "bold")
            when = "all day" if e["allday"] else f"{e['start']:%H:%M}–{e['end']:%H:%M}"
            self.w(f"    {when:<13}", "info")
            self.w(e["title"])
            self.w((f"  · {e['where']}" if e["where"] else "") + "\n", "dim")

    @command("calendar", "connect calendars by their iCal link; reminders before events",
             "calendar | add <link> [name] | rm <n> | refresh | remind <minutes>", group="Productivity",
             complete=lambda a, h: ["add", "rm", "refresh", "remind"])
    def c_calendar(self, arg):
        cals = self.cfg.setdefault("calendars", [])
        sub, _, rest = arg.partition(" ")
        rest = rest.strip()
        if sub == "add" and rest:
            url, _, name = rest.partition(" ")
            if not re.match(r"^(https?|webcal)://", url):
                self.line("That should be a link starting with https:// or webcal://", "err")
                return
            cals.append({"url": url, "name": name.strip() or f"calendar {len(cals) + 1}"})
            self.save()
            self.line(f"Added. Fetching events… (keep this link private: anyone with it can see your calendar)", "good")
            self._cal_at = 0
            self._cal_refresh(announce=True)
            return
        if sub == "rm" and rest.isdigit() and 1 <= int(rest) <= len(cals):
            gone = cals.pop(int(rest) - 1)
            self.save()
            self.line(f"Removed {gone['name']}.", "good")
            self._cal_refresh()
            return
        if sub == "refresh":
            self._cal_refresh(announce=True)
            return
        if sub == "remind" and rest.isdigit():
            self.cfg["remind_minutes"] = int(rest)
            self.save()
            self.line(f"Reminders {rest} minutes before events.", "good")
            return
        if not cals:
            self.line("No calendars yet. calendar add <private iCal link> (see: agenda for where to find it)", "dim")
            return
        for k, c in enumerate(cals, 1):
            self.w(f"  {k}  ", "dim")
            self.w(f"{c['name']}\n", "info")
        self.kv("events", f"{len(self.cal_events)} in the next month" + (f" · synced {ago(self._cal_at)}" if self._cal_at else ""))
        self.kv("reminders", f"{self.cfg.get('remind_minutes', 10)} min before")

    # ── other launchers ──

    def other_games_data(self, cb, force=False):
        if self.other_games is not None and not force and time.time() - self._og_at < 600:
            cb(self.other_games)
            return
        self._og_waiters.append(cb)
        if len(self._og_waiters) > 1:
            return

        def work():
            try:
                games = scan_other_games()
            except Exception:
                self._log_error()
                games = []
            self.call(self._og_done, games)
        threading.Thread(target=work, daemon=True).start()

    def _og_done(self, games):
        self.other_games, self._og_at = games, time.time()
        waiters, self._og_waiters = self._og_waiters, []
        for cb in waiters:
            cb(games)

    def all_games(self, cb, force=False):
        """Steam and every other launcher, merged: dicts with name, source, minutes, last, size."""
        def with_steam(data):
            steam = [dict(g, source="steam") for g in (data or {}).get("games", [])]
            self.other_games_data(lambda others: cb(steam + [dict(g, minutes=0, last=0, size=0) for g in others]), force)
        self.steam_data(with_steam, force=force)

    def launch_any_game(self, g):
        self._game_session = {"game": g, "since": time.time()}    # Discord shows it while the game runs
        if g.get("source", "steam") == "steam":
            self.launch_steam_game(g)
            return
        try:
            target = g["launch"]
            if isinstance(target, list):
                subprocess.Popen(target, creationflags=NO_WINDOW, cwd=os.path.dirname(target[0]))
            elif target.startswith("shell:"):
                subprocess.Popen(["explorer.exe", target])
            else:
                open_target(target)
        except Exception as e:
            self.line(f"Couldn't start {g['name']}: {e}", "err")
            return
        self.ui_sound.play("launch")
        self.progress_line("launching", g["name"], dur=0.7)
        log = self.cfg.setdefault("launch_log", [])
        log.append({"app": f"{g['source']}:{g['name']}", "t": dt.datetime.now().isoformat(timespec="seconds")})
        del log[:-500]
        self.save()
        self.bump("steam_launches")
        if self.cfg.get("autoclose"):
            self.root.after(700, self.hide_window)

