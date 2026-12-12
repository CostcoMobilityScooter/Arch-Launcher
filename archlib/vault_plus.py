"""ARCH · the vault: full logins (username, password, site, notes, 2FA), a vault screen, 2FA codes,
a password generator, a health check, import/export, and auto-lock."""

import hmac as _hmac
import struct as _struct


# ── 2FA (TOTP, RFC 6238) ──

def parse_otp(text):
    """A 2FA setup key or otpauth:// link → {"secret", "digits", "period", "algo", "issuer"}."""
    text = text.strip()
    info = {"digits": 6, "period": 30, "algo": "SHA1", "issuer": ""}
    if text.lower().startswith("otpauth://"):
        u = urllib.parse.urlparse(text)
        if u.netloc.lower() != "totp":
            raise ValueError("only time-based (TOTP) codes are supported")
        q = {k.lower(): v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
        text = q.get("secret", "")
        info.update(digits=int(q.get("digits", 6)), period=int(q.get("period", 30)),
                    algo=q.get("algorithm", "SHA1").upper(), issuer=q.get("issuer", ""))
    secret = re.sub(r"[\s-]", "", text).upper().rstrip("=")
    if not secret or not re.fullmatch(r"[A-Z2-7]+", secret):
        raise ValueError("that doesn't look like a 2FA setup key (letters A–Z and digits 2–7)")
    if info["algo"] not in ("SHA1", "SHA256", "SHA512") or info["digits"] not in (6, 7, 8) or not 10 <= info["period"] <= 120:
        raise ValueError("unsupported 2FA settings")
    totp_code(dict(info, secret=secret))                    # proves the key decodes
    return dict(info, secret=secret)


def totp_code(otp, at=None):
    """(code, seconds left) for a 2FA entry."""
    at = time.time() if at is None else at
    key = base64.b32decode(otp["secret"] + "=" * (-len(otp["secret"]) % 8))
    counter = int(at // otp["period"])
    digest = _hmac.new(key, _struct.pack(">Q", counter), otp["algo"].lower()).digest()
    o = digest[-1] & 0x0F
    n = (_struct.unpack(">I", digest[o:o + 4])[0] & 0x7FFFFFFF) % (10 ** otp["digits"])
    return str(n).zfill(otp["digits"]), int(otp["period"] - at % otp["period"])


# ── passwords ──

def gen_password(length=20, symbols=True):
    """A random password with upper, lower, digits (and symbols), from the OS's secure random source."""
    length = max(8, min(128, int(length)))
    pools = ["abcdefghijkmnopqrstuvwxyz", "ABCDEFGHJKLMNPQRSTUVWXYZ", "23456789"] + (["!@#$%^&*-_=+?"] if symbols else [])
    while True:
        pw = [secrets.choice(pools[i % len(pools)]) for i in range(len(pools))]
        allc = "".join(pools)
        pw += [secrets.choice(allc) for _ in range(length - len(pw))]
        for i in range(len(pw) - 1, 0, -1):                 # shuffle with a secure source
            j = secrets.randbelow(i + 1)
            pw[i], pw[j] = pw[j], pw[i]
        return "".join(pw)


def gen_easy():
    """Easier to read and type: three made-up pronounceable words and two digits (about 80 bits)."""
    cons, vows = "bdfghjklmnprstvwz", "aeiou"
    def word():
        return "".join(secrets.choice(cons) + secrets.choice(vows) for _ in range(3)).capitalize()
    return f"{word()}-{word()}-{word()}-{secrets.randbelow(90) + 10}"


COMMON_PASSWORDS = {"password", "123456", "123456789", "12345678", "qwerty", "abc123", "111111", "letmein", "iloveyou",
                    "admin", "welcome", "monkey", "dragon", "football", "baseball", "sunshine", "princess", "password1",
                    "qwerty123", "1q2w3e4r", "000000", "trustno1", "superman", "starwars", "minecraft", "pokemon"}


def password_strength(pw):
    """(score 0–4, label, why) — a rough estimate, good enough to flag weak ones."""
    if not pw:
        return 0, "empty", "no password"
    low = pw.lower()
    if low in COMMON_PASSWORDS or re.sub(r"\d+$", "", low) in COMMON_PASSWORDS:
        return 0, "very weak", "a very common password"
    pool = sum(n for pat, n in ((r"[a-z]", 26), (r"[A-Z]", 26), (r"\d", 10), (r"[^a-zA-Z\d]", 32)) if re.search(pat, pw))
    bits = len(pw) * math.log2(max(pool, 2))
    if len(set(pw)) <= 3 or re.fullmatch(r"(.)\1+", pw):
        bits = min(bits, 20)
    if re.search(r"(0123|1234|2345|3456|4567|5678|6789|abcd|qwer|asdf)", low):
        bits -= 12
    if bits < 40:
        return 1, "weak", "too short or too simple"
    if bits < 60:
        return 2, "okay", "could be longer"
    if bits < 80:
        return 3, "strong", ""
    return 4, "very strong", ""


# ── entries ──

def entry_load(master, value):
    """Decrypts an entry. Old single-secret entries come back as {"password": …}."""
    text = vault_decrypt(master, value)
    if text.startswith('{"v": 3'):
        try:
            d = json.loads(text)
            d.pop("v", None)
            return d
        except ValueError:
            pass
    return {"password": text}


def entry_dump(master, entry):
    d = {"v": 3}
    d.update({k: v for k, v in entry.items() if v not in (None, "")})
    return vault_encrypt(master, json.dumps(d, ensure_ascii=False))


def read_password_csv(path):
    """Logins from a Chrome / Edge / Firefox / Bitwarden password export."""
    import csv
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    pick = lambda r, *keys: next((r[k] for k in r if k and k.strip().lower() in keys and r[k]), "")
    out = []
    for r in rows:
        url = pick(r, "url", "login_uri", "website")
        name = pick(r, "name", "title") or re.sub(r"^https?://(www\.)?", "", url).split("/")[0]
        pw = pick(r, "password", "login_password")
        if not (name and pw):
            continue
        out.append((name, {"username": pick(r, "username", "login_username", "user", "email"), "password": pw,
                           "url": url, "notes": pick(r, "note", "notes", "extra"), "totp_raw": pick(r, "totp", "login_totp")}))
    return out


GLYPHS = "▓▒░#%&@$*+=<>/\\|01"


def scramble(text, progress):
    """text partly decrypted: the first `progress` share is real, the rest random glyphs (spaces stay spaces)."""
    if progress >= 1:
        return text
    keep = int(len(text) * max(0.0, progress))
    return text[:keep] + "".join(ch if ch == " " else secrets.choice(GLYPHS) for ch in text[keep:])


def vault_health(data):
    """{name: [problems]} and a 0–100 score for a {name: entry} vault."""
    by_pw, issues = {}, {}
    for n, e in data.items():
        if e.get("password") and e.get("kind", "login") == "login":
            by_pw.setdefault(e["password"], []).append(n)
    today = dt.date.today()
    for n, e in data.items():
        if e.get("kind", "login") != "login":
            continue
        out, pw = [], e.get("password", "")
        if not pw:
            out.append("no password")
        else:
            score, label, _ = password_strength(pw)
            if score <= 1:
                out.append(f"{label} password")
            others = [m for m in by_pw.get(pw, []) if m != n]
            if others:
                out.append("same password as " + ", ".join(others[:3]) + (" …" if len(others) > 3 else ""))
        try:
            if e.get("updated") and (today - dt.date.fromisoformat(e["updated"])).days > 365:
                out.append("not changed in over a year")
        except ValueError:
            pass
        if out:
            issues[n] = out
    logins = sum(1 for e in data.values() if e.get("kind", "login") == "login")
    bad = sum(1 for p in issues.values() if any(not x.startswith("not changed") for x in p))
    stale = sum(1 for p in issues.values() if all(x.startswith("not changed") for x in p))
    score = 100 if not logins else max(0, round(100 * (1 - (bad + stale * 0.4) / logins)))
    return issues, score


def badge_color(name, fg, bg):
    """A steady colour per login name, tinted towards the theme so it never clashes."""
    h = int(hashlib.md5(name.lower().encode("utf-8", "ignore")).hexdigest()[:6], 16)
    r, g, b = (h >> 16) & 255, (h >> 8) & 255, h & 255
    return mix_color(f"#{r:02x}{g:02x}{b:02x}", fg, 0.45)


class _VaultMixin:
    def _vault_touch(self):
        self._vault_used = time.time()

    def _vault_autolock(self):
        """Called every second: forget the vault key after a while unused."""
        mins = int(self.cfg.get("vault_timeout", 15) or 0)
        if self.vault_master is not None and mins and time.time() - getattr(self, "_vault_used", time.time()) > mins * 60:
            ov = self.overlay if self.overlay and self.overlay.get("kind") == "vault" else None
            self.vault_master = None
            self._vault_ids = {}
            self.event("vault locked after being idle", "info")
            if ov and ov.get("seal"):
                ov["seal"]()

    # ── storage: every entry sits under a random id, with its name encrypted inside it ──

    def _vault_entries(self):
        """{name: entry} for everything (decrypted; only while the vault is open). Entries saved by older ARCH,
        filed under their plain name, are moved under a random id on the way."""
        out, ids, moved = {}, {}, False
        vault = self.cfg.get("vault", {})
        for key, value in list(vault.items()):
            try:
                e = entry_load(self.vault_master, value)
            except Exception:
                e = {"password": "", "_error": True}
            name = e.pop("name", None) or key
            while name in out:
                name += " (2)"
            if not e.get("_error") and not key.startswith("e:"):     # old layout, filed under its name: hide the name
                nid = "e:" + secrets.token_hex(8)
                vault[nid] = entry_dump(self.vault_master, dict(e, name=name))
                del vault[key]
                key, moved = nid, True
            out[name], ids[name] = e, key
        self._vault_ids = ids
        if moved:
            self.save()
        return out

    def _vault_names(self):
        """Login names, only while unlocked (they're encrypted otherwise)."""
        if self.vault_master is None:
            return []
        if not getattr(self, "_vault_ids", None) and self.cfg.get("vault"):
            self._vault_entries()
        return sorted(getattr(self, "_vault_ids", {}), key=str.lower)

    def _vault_find(self, name):
        names = self._vault_names()
        return name if name in names else next((n for n in names if n.lower() == name.lower()), None) or \
            next(iter(fuzzy_match(name, names, 1)), None)

    def _vault_save(self, name, entry, old_name=None):
        entry = {k: v for k, v in entry.items() if not k.startswith("_")}
        entry.update(name=name, updated=entry.get("updated") if entry.get("_keep_date") else dt.date.today().isoformat())
        ids = self.__dict__.setdefault("_vault_ids", {})
        key = ids.pop(old_name, None) if old_name else ids.get(name)
        key = key or "e:" + secrets.token_hex(8)
        self.cfg.setdefault("vault", {})[key] = entry_dump(self.vault_master, entry)
        ids[name] = key
        self._vault_touch()
        return self.save()

    def _vault_delete(self, name):
        key = getattr(self, "_vault_ids", {}).pop(name, None)
        if key:
            self.cfg.get("vault", {}).pop(key, None)
            self.save()

    def _vault_edit(self, name, then=None):
        """Edit (or add) a login in the vault screen's form."""
        self.open_vault_screen(edit=name)

    # ── the vault screen ──

    def open_vault_screen(self, edit=None, new=False):
        def go():
            ov = self.overlay if self.overlay and self.overlay.get("kind") == "vault" else None
            if ov and ov.get("edit"):
                ov["edit"](edit, new)
            else:
                self._vault_screen(edit=edit, new=new)
        self.with_vault(go)

    def _vault_screen(self, edit=None, new=False):
        self._vault_touch()
        P = self.P
        c = tk.Canvas(self.body, bg=P["bg"], highlightthickness=0)
        ov = self.open_overlay("vault", c)
        quick = edit is not None or new                      # straight to the form: skip the long intro
        st = {"q": "", "sel": 0, "reveal": False, "hits": [], "rows": [], "data": self._vault_entries(), "msg": "",
              "t0": time.time() if self.cfg.get("vault_anim", True) and not quick else 0, "detail_t0": 0.0, "reveal_t0": 0.0,
              "seal": None, "played": set(), "anim_on": False, "filter": 0, "mode": "list", "form": None,
              "gen": {"len": 20, "symbols": True, "easy": False, "pw": ""},
              "hex": [" ".join(secrets.token_hex(2) for _ in range(6)) for _ in range(64)]}
        st["issues"], st["score"] = vault_health(st["data"])
        FILTERS = ("all", "★ favorites", "2FA", "needs attention")
        long_anim = self.cfg.get("vault_anim_style", "long") != "short"
        LOG_T = 2.6 if long_anim else 0.75                  # unlock log, then decrypt
        DEC, STAG = (0.55, 0.09) if long_anim else (0.32, 0.035)     # per-row decrypt time, and the stagger
        GRANT = (LOG_T + 0.9, LOG_T + 2.1) if long_anim else (LOG_T + 0.25, LOG_T + 0.95)
        SEAL_FADE, SEAL_END = (0.55, 2.0) if long_anim else (0.3, 0.95)
        TYPE = 0.022 if long_anim else 0.012                 # seconds per character as the log types

        def scram(text, start, dur, row=0):
            if not text or not st["t0"]:
                return text
            return scramble(text, (time.time() - start - row * STAG) / dur)

        def busy():
            now = time.time()
            return bool(st["seal"]) or (st["t0"] and now - st["t0"] < GRANT[1] + 0.2) or now - st["detail_t0"] < 0.3 \
                or now - st["reveal_t0"] < 0.45

        def animate():
            if self.overlay is not ov:
                return
            draw()
            if busy():
                self.root.after(33, animate)
            else:
                st["anim_on"] = False

        def kick():
            if not st["anim_on"]:
                st["anim_on"] = True
                animate()

        def once(key, sound):
            if key not in st["played"]:
                st["played"].add(key)
                self.ui_sound.play(sound)

        def draw_log(now, sealing=False):
            """The terminal session: an unlock (or seal) log beside streaming ciphertext."""
            c.delete("all")
            W, H = max(c.winfo_width(), 760), max(c.winfo_height(), 460)
            t = now - (st["seal"] if sealing else st["t0"])
            lh = self.f_main.metrics("linespace") + 8
            n = len(st["data"])
            size = sum(len(v) for v in self.cfg.get("vault", {}).values())
            if sealing and long_anim:
                lines = [(f"> re-encrypting {n} entr{'y' if n == 1 else 'ies'} ······ ok", 0.0, "fg"),
                         (f"> writing vault.enc · {size / 1024:.1f} KB ··· ok", 0.35, "fg"),
                         ("> wiping key from memory ··· ok", 0.7, "info"), ("> vault sealed", 1.05, "dim")]
            elif sealing:
                lines = [("> re-encrypting " + f"{n} entr{'y' if n == 1 else 'ies'}", 0.0, "fg"), ("> sealing vault ··· ok", 0.25, "fg"),
                         ("> key wiped from memory", 0.45, "info")]
            elif long_anim:
                bar_k = min(1.0, max(0.0, (t - 1.15) / 0.7))
                fp = st.setdefault("fp", secrets.token_hex(8))
                key_k = min(1.0, max(0.0, (t - 2.0) / 0.35))
                lines = [("VAULT://arch.secure", 0.0, "dim"), ("> handshake ················ ok", 0.25, "fg"),
                         (f"> reading vault.enc · {n} entr{'y' if n == 1 else 'ies'} · {size / 1024:.1f} KB", 0.55, "fg"),
                         (f"> deriving key · scrypt N=16384 r=8 p=1  [{'▓' * int(bar_k * 14)}{'░' * (14 - int(bar_k * 14))}]", 0.9, "fg"),
                         ("> unwrapping master key ····· ok", 1.85, "fg"),
                         ("> verifying HMAC-SHA256 ····· ok", 2.05, "fg"),
                         (f"> key {scramble(fp, key_k)}", 2.0, "dim"),
                         (f"> decrypting {n} entr{'y' if n == 1 else 'ies'}", 2.3, "info")]
                lines.sort(key=lambda x: x[1])
            else:
                bar_k = min(1.0, max(0.0, (t - 0.18) / 0.3))
                lines = [("VAULT://arch.secure", 0.0, "dim"), ("> opening vault ··········· ok", 0.08, "fg"),
                         (f"> deriving key · scrypt N=16384  [{'▓' * int(bar_k * 12)}{'░' * (12 - int(bar_k * 12))}]", 0.16, "fg"),
                         ("> checking seal ··········· ok", 0.48, "fg"),
                         (f"> decrypting {n} entr{'y' if n == 1 else 'ies'}", 0.6, "info")]
            x, y = 60, max(80, H / 2 - lh * 3)
            for k, (text, at, role) in enumerate(lines):
                if t < at:
                    break
                once(("log", sealing, k), "hack_print")
                shown = text[:max(1, int((t - at) / min(TYPE, 0.3 / max(len(text), 1))))]   # types itself out
                c.create_text(x, y, anchor="w", text=shown, font=self.f_main, fill=P[role])
                y += lh
            if int(now * 3) % 2 == 0:
                c.create_text(x, y, anchor="w", text="█", font=self.f_main, fill=P["fg"])
            hx = max(x + 560, W * 0.55)
            off = int(now * 40) % len(st["hex"])
            for r in range(int((H - 60) / (lh - 2))):
                c.create_text(hx, 30 + r * (lh - 2), anchor="w", font=self.f_small, fill=P["dim"],
                              text=st["hex"][(off + r) % len(st["hex"])])

        def seal(then=None):
            """Scramble everything back into noise, print the seal log, then close."""
            close_form()
            if not self.cfg.get("vault_anim", True) or self.overlay is not ov:
                if self.overlay is ov:
                    self.close_overlay()
                if then:
                    then()
                return
            st["seal"] = time.time()
            st["seal_then"] = then
            self.ui_sound.play("hack_scramble")
            kick()
        ov["seal"] = seal

        def names():
            q, f = st["q"].lower(), FILTERS[st["filter"]]
            out = []
            for n, e in st["data"].items():
                if q and not (q in n.lower() or q in e.get("username", "").lower() or q in e.get("url", "").lower()):
                    continue
                if (f == "★ favorites" and not e.get("fav")) or (f == "2FA" and not e.get("totp")) or \
                        (f == "needs attention" and n not in st["issues"]):
                    continue
                out.append(n)
            return sorted(out, key=lambda n: (not st["data"][n].get("fav"), n.lower()))

        def counts():
            d = st["data"]
            return (len(d), sum(1 for e in d.values() if e.get("fav")), sum(1 for e in d.values() if e.get("totp")),
                    len(st["issues"]))

        def current():
            ns = names()
            return (ns[st["sel"]], st["data"][ns[st["sel"]]]) if ns else (None, None)

        def button(x, y, label, act, primary=False, small=False):
            f = self.f_small if small else self.f_main
            tw = f.measure(label) + 20
            h = 24 if small else 32
            c.create_rectangle(x, y, x + tw, y + h, outline=P["fg"] if primary else P["dim"], fill=P["fg"] if primary else P["bar"])
            c.create_text(x + tw / 2, y + h / 2, text=label, font=f, fill=P["bg"] if primary else P["fg"])
            st["hits"].append((x, y, x + tw, y + h, act))
            return tw

        def draw_header(W, sc):
            c.create_text(36, 32, text="vault", anchor="w", font=self.f_big, fill=P["fg"])
            sx = 36 + self.f_big.measure("vault") + 30
            cur_ch = "█" if int(time.time() * 2) % 2 == 0 else " "
            c.create_rectangle(sx, 16, sx + 340, 48, fill=P["bar"], outline=P["fg"] if st["q"] else P["dim"])
            c.create_text(sx + 12, 32, anchor="w", font=self.f_main, fill=P["fg"] if st["q"] else P["dim"],
                          text=("⌕ " + st["q"] + cur_ch) if st["q"] else "⌕ type to search")
            # health: a little meter with the score
            score = st["score"]
            col = P["fg"] if score >= 80 else P["info"] if score >= 50 else P["err"]
            hx = W - 36
            label = f"health {score}" if st["data"] else "empty"
            c.create_text(hx, 26, anchor="e", text=sc(label), font=self.f_bold, fill=col)
            bw = 120
            c.create_rectangle(hx - bw, 40, hx, 44, outline=P["dim"])
            if st["data"]:
                c.create_rectangle(hx - bw, 40, hx - bw + bw * score / 100, 44, fill=col, outline="")
            st["hits"].append((hx - bw - 10, 14, hx, 48, ("filter", 3)))
            # filters
            fx = 36
            for i, (name, n) in enumerate(zip(FILTERS, counts())):
                on = i == st["filter"]
                t = f"{name} {n}"
                tw = self.f_small.measure(t) + 18
                c.create_rectangle(fx, 60, fx + tw, 82, fill=P["fg"] if on else P["bg"],
                                   outline=P["fg"] if on else (P["err"] if i == 3 and n else P["dim"]))
                c.create_text(fx + tw / 2, 71, text=t, font=self.f_small, fill=P["bg"] if on else P["fg"])
                st["hits"].append((fx, 60, fx + tw, 82, ("filter", i)))
                fx += tw + 8

        def draw_list(H, sc, lw):
            ns = names()
            st["sel"] = max(0, min(st["sel"], len(ns) - 1))
            lh = self.f_main.metrics("linespace") + self.f_small.metrics("linespace") + 14
            y, rows = 98, max(3, (H - 150) // lh)
            top = max(0, st["sel"] - rows + 1)
            for i in range(top, min(len(ns), top + rows)):
                n, e = ns[i], st["data"][ns[i]]
                on = i == st["sel"]
                if on:
                    c.create_rectangle(26, y - 4, 26 + lw, y + lh - 8, fill=mix_color(P["bg"], P["fg"], 0.12), outline=P["dim"])
                bc = badge_color(n, P["fg"], P["bg"])
                c.create_rectangle(36, y + 2, 36 + 30, y + 32, fill=mix_color(P["bg"], bc, 0.35), outline=bc)
                c.create_text(51, y + 17, text=("▤" if e.get("kind") == "note" else n[:1].upper()), font=self.f_bold, fill=bc)
                c.create_text(78, y + 2, anchor="nw", text=sc(("★ " if e.get("fav") else "") + n[:24], i - top), font=self.f_main,
                              fill=P["fg"])
                sub = "secure note" if e.get("kind") == "note" else (e.get("username") or re.sub(r"^https?://(www\.)?", "", e.get("url", "")))
                c.create_text(78, y + 4 + self.f_main.metrics("linespace"), anchor="nw", text=sc(sub[:30], i - top),
                              font=self.f_small, fill=P["dim"])
                tags = []
                if n in st["issues"]:
                    tags.append(("!", P["err"]))
                if e.get("totp"):
                    tags.append(("2FA", P["info"]))
                tx = 26 + lw - 10
                for t, col in tags:
                    c.create_text(tx, y + 6, anchor="ne", text=t, font=self.f_small, fill=col)
                    tx -= self.f_small.measure(t) + 8
                st["rows"].append((26, y - 4, 26 + lw, y + lh - 8, i))
                y += lh
            if not ns:
                msg = ("your vault is empty · ctrl+n adds a login" if not st["data"] else
                       "nothing needs attention ✓" if st["filter"] == 3 else "nothing matches")
                c.create_text(40, 110, anchor="nw", font=self.f_main, fill=P["dim"], text=msg)
            if len(ns) > rows:
                c.create_text(26 + lw, H - 70, anchor="e", font=self.f_small, fill=P["dim"],
                              text=f"{top + 1}–{min(len(ns), top + rows)} of {len(ns)}")

        def draw_detail(W, H, dx, dsc, now):
            name, e = current()
            if e is None:
                tips = ["ctrl+n  add a login", "ctrl+g  make a strong password", "vault import <csv>  bring logins from your browser"]
                y = 110
                for t in tips:
                    c.create_text(dx, y, anchor="nw", text=t, font=self.f_main, fill=P["dim"])
                    y += 32
                return
            lh = self.f_main.metrics("linespace") + 12
            dy = 96
            bc = badge_color(name, P["fg"], P["bg"])
            c.create_rectangle(dx, dy, dx + 56, dy + 56, fill=mix_color(P["bg"], bc, 0.35), outline=bc, width=2)
            c.create_text(dx + 28, dy + 28, text=("▤" if e.get("kind") == "note" else name[:1].upper()), font=self.f_big, fill=bc)
            c.create_text(dx + 72, dy + 6, anchor="nw", text=dsc(name), font=self.f_big, fill=P["fg"])
            fav_t = "★ favorite" if e.get("fav") else "☆ favorite"
            c.create_text(dx + 74, dy + 10 + self.f_big.metrics("linespace"), anchor="nw", font=self.f_small,
                          fill=P["fg"] if e.get("fav") else P["dim"], text=fav_t + "  (ctrl+f)")
            st["hits"].append((dx + 72, dy + 6 + self.f_big.metrics("linespace"), dx + 74 + self.f_small.measure(fav_t) + 60,
                               dy + 26 + self.f_big.metrics("linespace"), "fav"))
            dy += 76
            frow = [0]

            def field(label, value, shown=None, color=None, actions=()):
                nonlocal dy
                frow[0] += 1
                c.create_text(dx, dy, anchor="nw", text=label.upper(), font=self.f_small, fill=P["dim"])
                c.create_text(dx + 120, dy - 2, anchor="nw", text=dsc((shown if shown is not None else value) or "—", frow[0]),
                              font=self.f_main, fill=color or (P["fg"] if value else P["dim"]), width=W - dx - 330)
                bx = W - 40
                for glyph, act in reversed(actions):
                    tw = self.f_small.measure(glyph) + 16
                    c.create_rectangle(bx - tw, dy - 4, bx, dy + 20, outline=P["dim"], fill=P["bar"])
                    c.create_text(bx - tw / 2, dy + 8, text=glyph, font=self.f_small, fill=P["fg"])
                    st["hits"].append((bx - tw, dy - 4, bx, dy + 20, act))
                    bx -= tw + 6
                dy += lh + 6
            if e.get("_error"):
                field("problem", "couldn't decrypt this entry", color=P["err"])
            if e.get("kind") == "note":
                field("note", e.get("notes", ""), shown=e.get("notes", "") if st["reveal"] else "•" * 12,
                      actions=(("space · show" if not st["reveal"] else "space · hide", "reveal"), ("enter · copy", "copy")))
            else:
                field("username", e.get("username", ""), actions=(("ctrl+u · copy", "user"),) if e.get("username") else ())
                pw = e.get("password", "")
                score, label, why = password_strength(pw)
                field("password", pw, shown=scramble(pw, (now - st["reveal_t0"]) / 0.35) if st["reveal"] else ("•" * min(len(pw), 18) if pw else ""),
                      actions=(("space · show" if not st["reveal"] else "space · hide", "reveal"), ("enter · copy", "copy")))
                if pw:
                    c.create_text(dx + 120, dy - 14, anchor="nw", font=self.f_small,
                                  fill=[P["err"], P["err"], P["info"], P["fg"], P["fg"]][score],
                                  text=f"{'▮' * (score + 1)}{'▯' * (4 - score)} {label}" + (f" · {why}" if why else ""))
                    dy += 10
                field("website", e.get("url", ""), actions=(("ctrl+o · open", "open"),) if e.get("url") else ())
                if e.get("totp"):
                    try:
                        code, left = totp_code(e["totp"])
                        c.create_text(dx, dy, anchor="nw", text="2FA CODE", font=self.f_small, fill=P["dim"])
                        c.create_text(dx + 120, dy - 6, anchor="nw", text=f"{code[:len(code) // 2]} {code[len(code) // 2:]}",
                                      font=self.f_big, fill=P["fg"] if left > 5 else P["err"])
                        bw = 160
                        by = dy + self.f_big.metrics("linespace") + 2
                        c.create_rectangle(dx + 120, by, dx + 120 + bw, by + 4, outline=P["dim"])
                        c.create_rectangle(dx + 120, by, dx + 120 + bw * left / e["totp"]["period"], by + 4, fill=P["fg"], outline="")
                        c.create_text(dx + 128 + bw, by - 4, anchor="nw", text=f"{left}s", font=self.f_small, fill=P["dim"])
                        tw = self.f_small.measure("ctrl+c · copy") + 16
                        c.create_rectangle(W - 40 - tw, dy - 4, W - 40, dy + 20, outline=P["dim"], fill=P["bar"])
                        c.create_text(W - 40 - tw / 2, dy + 8, text="ctrl+c · copy", font=self.f_small, fill=P["fg"])
                        st["hits"].append((W - 40 - tw, dy - 4, W - 40, dy + 20, "code"))
                        dy += self.f_big.metrics("linespace") + 24
                    except Exception:
                        field("2FA code", "couldn't make a code from this key", color=P["err"])
                if e.get("notes"):
                    field("notes", e["notes"][:120])
            if e.get("updated"):
                field("changed", e["updated"], color=P["dim"])
            for problem in st["issues"].get(name, []):
                c.create_text(dx, dy, anchor="nw", text="! " + problem, font=self.f_small, fill=P["err"])
                dy += 22
            if name in st["issues"]:
                button(dx, dy + 4, "make a new password (ctrl+e, then ctrl+g)", "edit", small=True)

        def draw_generator(W, H, dx):
            g = st["gen"]
            if not g["pw"]:
                regen()
            c.create_text(dx, 100, anchor="nw", text="password generator", font=self.f_big, fill=P["fg"])
            c.create_rectangle(dx, 150, W - 40, 210, fill=P["bar"], outline=P["fg"])
            c.create_text(dx + 18, 180, anchor="w", text=g["pw"], font=self.f_bold, fill=P["fg"], width=W - dx - 80)
            score, label, _ = password_strength(g["pw"])
            c.create_text(dx, 224, anchor="nw", font=self.f_small, fill=[P["err"], P["err"], P["info"], P["fg"], P["fg"]][score],
                          text=f"{'▮' * (score + 1)}{'▯' * (4 - score)} {label} · {len(g['pw'])} characters")
            y = 270
            opts = [("style", "readable words" if g["easy"] else "random characters", "w"),
                    ("length", "—" if g["easy"] else f"◀ {g['len']} ▶", "←→"),
                    ("symbols", "—" if g["easy"] else ("on" if g["symbols"] else "off"), "s")]
            for label, val, k in opts:
                c.create_text(dx, y, anchor="w", text=label.upper(), font=self.f_small, fill=P["dim"])
                c.create_text(dx + 120, y, anchor="w", text=val, font=self.f_main, fill=P["info"])
                c.create_text(dx + 420, y, anchor="w", text=k, font=self.f_small, fill=P["dim"])
                st["hits"].append((dx, y - 14, dx + 400, y + 14, ("gen_opt", k)))
                y += 36
            bx = dx
            bx += button(bx, y + 10, "enter · copy", "gen_copy", primary=True) + 10
            bx += button(bx, y + 10, "space · another", "gen_new") + 10
            if st["form"]:
                button(bx, y + 10, "use it", "gen_use")
            else:
                button(bx, y + 10, "esc · back", "back")

        def draw_form(W, H, dx):
            fm = st["form"]
            c.create_text(dx, 96, anchor="nw", font=self.f_big, fill=P["fg"],
                          text=("new secure note" if fm["kind"] == "note" else "new login") if fm["old"] is None else f"edit {fm['old']}")
            if fm["old"] is None:
                t = "a login instead (ctrl+t)" if fm["kind"] == "note" else "a secure note instead (ctrl+t)"
                c.create_text(W - 40, 104, anchor="ne", text=t, font=self.f_small, fill=P["dim"])
                st["hits"].append((W - 40 - self.f_small.measure(t), 96, W - 40, 116, "form_kind"))
            y = 150
            eh = self.f_main.metrics("linespace") + 12
            for key, label, ent in fm["ents"]:
                c.create_text(dx, y + eh / 2, anchor="w", text=label.upper(), font=self.f_small,
                              fill=P["fg"] if self.root.focus_get() is ent else P["dim"])
                c.create_window(dx + 130, y, window=ent, anchor="nw", width=min(520, W - dx - 420), height=eh)
                if key == "password":
                    bx = dx + 140 + min(520, W - dx - 420)
                    bx += button(bx, y + 2, "ctrl+g · generate", "form_gen", small=True) + 6
                    button(bx, y + 2, "show" if ent.cget("show") else "hide", "form_show", small=True)
                    score, lbl, why = password_strength(ent.get())
                    if ent.get():
                        c.create_text(dx + 130, y + eh + 4, anchor="nw", font=self.f_small,
                                      fill=[P["err"], P["err"], P["info"], P["fg"], P["fg"]][score],
                                      text=f"{'▮' * (score + 1)}{'▯' * (4 - score)} {lbl}" + (f" · {why}" if why else ""))
                    y += 18
                if key == "totp" and ent.get().strip():
                    try:
                        code, left = totp_code(parse_otp(ent.get()))
                        c.create_text(dx + 130, y + eh + 4, anchor="nw", font=self.f_small, fill=P["fg"],
                                      text=f"✓ works · current code {code[:3]} {code[3:]}")
                    except ValueError as err:
                        c.create_text(dx + 130, y + eh + 4, anchor="nw", font=self.f_small, fill=P["err"], text=str(err))
                    y += 18
                y += eh + 16
            bx = dx + 130
            bx += button(bx, y + 6, "ctrl+s · save", "form_save", primary=True) + 10
            button(bx, y + 6, "esc · cancel", "form_cancel")
            if fm.get("err"):
                c.create_text(dx + 130, y + 54, anchor="nw", text=fm["err"], font=self.f_small, fill=P["err"])
            c.create_text(dx + 130, y + 76, anchor="nw", font=self.f_small, fill=P["dim"],
                          text="tab / shift+tab move between fields · enter goes to the next one")

        def draw():
            if self.overlay is not ov:
                return
            now = time.time()
            if st["seal"]:
                ts = now - st["seal"]
                if ts > SEAL_END:
                    then = st.get("seal_then")
                    self.close_overlay()
                    self.ui_sound.play("lock")
                    if then:
                        then()
                    return
                if ts > SEAL_FADE:
                    draw_log(now, sealing=True)
                    return
            elif st["t0"] and now - st["t0"] < LOG_T:
                draw_log(now)
                return
            if st["t0"] and now - st["t0"] >= LOG_T:
                once("decrypt", "hack_scramble")
            c.delete("all")
            st["rows"], st["hits"] = [], []
            W, H = max(c.winfo_width(), 760), max(c.winfo_height(), 460)
            dec_t0 = st["t0"] + LOG_T if st["t0"] else 0
            if st["seal"]:                                    # sealing: text dissolves back into glyphs
                fade = 1 - (now - st["seal"]) / SEAL_FADE
                sc = lambda text, row=0: scramble(text, fade - row * 0.02)
            else:
                sc = lambda text, row=0: scram(text, dec_t0, DEC, row)
            dsc = lambda text, row=0: sc(scram(text, st["detail_t0"], 0.22, row) if st["detail_t0"] else text, row)
            draw_header(W, sc)
            lw = 360
            draw_list(H, sc, lw)
            c.create_line(26 + lw + 24, 92, 26 + lw + 24, H - 50, fill=P["dim"])
            dx = 26 + lw + 50
            if st["mode"] == "form" and st["form"]:
                draw_form(W, H, dx)
            elif st["mode"] == "gen":
                draw_generator(W, H, dx)
            else:
                draw_detail(W, H, dx, dsc, now)
                name, e = current()
                bx = dx
                for label, a in (("ctrl+n · new", "new"), ("ctrl+e · edit", "edit"), ("ctrl+g · generator", "gen"),
                                 ("del · delete", "delete")):
                    if a in ("edit", "delete") and e is None:
                        continue
                    bx += button(bx, H - 92, label, a, primary=a == "new") + 10
            if st["msg"]:
                c.create_text(dx, H - 40, anchor="w", text=st["msg"], font=self.f_small, fill=P["info"])
            c.create_text(W / 2, H - 14, font=self.f_small, fill=P["dim"],
                          text="type to search · ↑↓ choose · tab filters · enter copy · space show · ctrl+u user · ctrl+c 2FA · ctrl+o site · esc close"
                          if st["mode"] == "list" else "esc goes back")
            if st["t0"] and not st["seal"] and GRANT[0] <= now - st["t0"] < GRANT[1]:   # ACCESS GRANTED
                once("granted", "granted")
                gw = self.f_bold.measure("ACCESS GRANTED") + 60
                c.create_rectangle(W / 2 - gw / 2, 54, W / 2 + gw / 2, 86, fill=P["fg"], outline=P["fg"])
                c.create_text(W / 2, 70, text="ACCESS GRANTED", font=self.f_bold, fill=P["bg"])

        def flash(msg):
            st["msg"] = msg
            draw()
            self.root.after(2500, lambda: (st.__setitem__("msg", ""), draw()) if st["msg"] == msg else None)

        def regen():
            g = st["gen"]
            g["pw"] = gen_easy() if g["easy"] else gen_password(g["len"], g["symbols"])

        # ── the add / edit form ──

        def open_form(name=None, kind=None):
            close_form()
            prefill = ""
            if name and name not in st["data"]:                   # "vault add github": a new one with that name
                name, prefill = None, name
            e = st["data"].get(name, {}) if name else {}
            kind = kind or e.get("kind", "login")
            fields = [("name", "name"), ("notes", "note")] if kind == "note" else \
                [("name", "name"), ("username", "username"), ("password", "password"), ("url", "website"),
                 ("totp", "2FA key"), ("notes", "notes")]
            ents = []
            for key, label in fields:
                ent = tk.Entry(c, bg=P["bar"], fg=P["fg"], insertbackground=P["fg"], font=self.f_main, relief="flat",
                               highlightthickness=1, highlightcolor=P["fg"], highlightbackground=P["dim"],
                               show="•" if key == "password" else "")
                val = (name or prefill) if key == "name" else e.get(key, "")
                if key == "totp" and isinstance(val, dict):
                    t = val
                    val = f"otpauth://totp/x?secret={t['secret']}&digits={t['digits']}&period={t['period']}&algorithm={t['algo']}"
                ent.insert(0, val or "")
                ent.bind("<KeyRelease>", lambda ev: draw())
                ent.bind("<Tab>", lambda ev: move(1))
                ent.bind("<Shift-Tab>", lambda ev: move(-1))
                ent.bind("<ISO_Left_Tab>", lambda ev: move(-1))
                ent.bind("<Return>", lambda ev: move(1, save_at_end=True))
                ent.bind("<Escape>", lambda ev: (cancel_form(), "break")[1])
                ent.bind("<Control-s>", lambda ev: (save_form(), "break")[1])
                ent.bind("<Control-g>", lambda ev: (form_generate(), "break")[1])
                ent.bind("<Control-t>", lambda ev: (switch_kind(), "break")[1])
                ent.bind("<FocusIn>", lambda ev: draw())
                ents.append((key, label, ent))
            st["form"] = {"old": name, "kind": kind, "ents": ents, "base": e, "err": ""}
            st["mode"] = "form"
            draw()
            focus = next((ent for key, _, ent in ents if key == "password"), None) if name and kind == "login" else \
                ents[1][2] if prefill else ents[0][2]
            focus.focus_set()
            focus.select_range(0, "end")

        def move(d, save_at_end=False):
            ents = [x[2] for x in st["form"]["ents"]]
            cur = self.root.focus_get()
            i = ents.index(cur) if cur in ents else 0
            if save_at_end and i == len(ents) - 1:
                save_form()
                return "break"
            ents[(i + d) % len(ents)].focus_set()
            draw()
            return "break"

        def form_generate():
            for key, _, ent in st["form"]["ents"]:
                if key == "password":
                    pw = gen_password(st["gen"]["len"], st["gen"]["symbols"])
                    ent.delete(0, "end")
                    ent.insert(0, pw)
                    ent.configure(show="")
                    self.ui_sound.play("hack_print")
                    draw()

        def switch_kind():
            fm = st["form"]
            if fm and fm["old"] is None:
                first = fm["ents"][0][2].get()
                open_form(None, "login" if fm["kind"] == "note" else "note")
                st["form"]["ents"][0][2].insert(0, first)

        def close_form():
            fm = st.get("form")
            if fm:
                for _, _, ent in fm["ents"]:
                    ent.delete(0, "end")                      # don't leave secrets in widgets
                    ent.destroy()
            st["form"] = None

        def cancel_form():
            close_form()
            st["mode"] = "list"
            draw()
            c.focus_set()

        def save_form():
            fm = st["form"]
            vals = {key: ent.get() for key, _, ent in fm["ents"]}
            name = vals.pop("name").strip()
            if not name:
                fm["err"] = "give it a name (like github)"
                draw()
                return
            if name != fm["old"] and name in st["data"]:
                fm["err"] = f"{name} already exists; pick another name"
                draw()
                return
            e = {k: v for k, v in fm["base"].items() if k in ("fav",)}
            e["kind"] = fm["kind"]
            for k, v in vals.items():
                v = v if k == "password" else v.strip()
                if k == "totp":
                    if v:
                        try:
                            e["totp"] = parse_otp(v)
                        except ValueError as err:
                            fm["err"] = f"2FA key: {err}"
                            draw()
                            return
                elif v:
                    e[k] = v
            if fm["kind"] == "login" and not e.get("password"):
                e["password"] = gen_password()
            if fm["base"].get("password") == e.get("password") and fm["base"].get("updated"):
                e["updated"], e["_keep_date"] = fm["base"]["updated"], True
            old = fm["old"]
            if self._vault_save(name, e, old_name=old):
                self.ui_sound.play("done")
                close_form()
                st["mode"] = "list"
                refresh(select=name)
                flash(f"{'saved' if old else 'added'} {name}")
                c.focus_set()

        def act(a):
            self._vault_touch()
            name, e = current()
            if isinstance(a, tuple):
                if a[0] == "filter":
                    st["filter"], st["sel"] = a[1], 0
                    self.ui_sound.play("hack_move2")
                    draw()
                elif a[0] == "gen_opt":
                    gen_key(a[1] if a[1] != "←→" else "Right")
                return
            if a == "new":
                open_form(None, "login")
            elif a == "gen":
                st["mode"], st["gen"]["pw"] = "gen", ""
                draw()
            elif a == "back":
                st["mode"] = "list"
                draw()
            elif a == "gen_copy":
                self.copy_to_clipboard(st["gen"]["pw"], secret=True)
                self.ui_sound.play("done")
                flash("copied · the clipboard clears in 30s")
            elif a == "gen_new":
                regen()
                self.ui_sound.play("hack_print")
                draw()
            elif a.startswith("form_"):
                if a == "form_save":
                    save_form()
                elif a == "form_cancel":
                    cancel_form()
                elif a == "form_gen":
                    form_generate()
                elif a == "form_kind":
                    switch_kind()
                elif a == "form_show":
                    for key, _, ent in st["form"]["ents"]:
                        if key == "password":
                            ent.configure(show="" if ent.cget("show") else "•")
                    draw()
            elif e is None:
                return
            elif a == "copy":
                secret = e.get("notes") if e.get("kind") == "note" else e.get("password")
                if secret:
                    self.copy_to_clipboard(secret, secret=True)
                    self.ui_sound.play("done")
                    flash(f"{name} {'note' if e.get('kind') == 'note' else 'password'} copied · clears in 30s")
            elif a == "user" and e.get("username"):
                self.copy_to_clipboard(e["username"])
                flash(f"{name} username copied")
            elif a == "code" and e.get("totp"):
                code, left = totp_code(e["totp"])
                self.copy_to_clipboard(code, secret=True)
                self.ui_sound.play("done")
                flash(f"{name} 2FA code copied · good for {left}s")
            elif a == "fav":
                self._vault_save(name, dict(e, fav=not e.get("fav"), _keep_date=True, updated=e.get("updated")))
                refresh(select=name)
                flash("favorite" if not e.get("fav") else "not a favorite any more")
            elif a == "reveal":
                st["reveal"] = not st["reveal"]
                if st["reveal"] and st["t0"]:
                    st["reveal_t0"] = time.time()
                    self.ui_sound.play("hack_print")
                    kick()
                draw()
            elif a == "open" and e.get("url"):
                self.open_url(e["url"] if "://" in e["url"] else "https://" + e["url"])
            elif a == "edit":
                open_form(name)
            elif a == "delete":
                def rm():
                    self._vault_delete(name)
                    refresh()
                    flash(f"deleted {name}")
                self.confirm(f"Delete {name} from the vault?", rm)

        def gen_key(k):
            g = st["gen"]
            if k == "w":
                g["easy"] = not g["easy"]
            elif k == "s" and not g["easy"]:
                g["symbols"] = not g["symbols"]
            elif k in ("Left", "Right") and not g["easy"]:
                g["len"] = max(8, min(64, g["len"] + (-2 if k == "Left" else 2)))
            regen()
            self.ui_sound.play("hack_move1")
            draw()

        def refresh(select=None):
            if self.vault_master is None:
                return
            st["data"] = self._vault_entries()
            st["issues"], st["score"] = vault_health(st["data"])
            if select:
                ns = names()
                if select not in ns:
                    st["q"], st["filter"] = "", 0
                    ns = names()
                st["sel"] = ns.index(select) if select in ns else 0
            if self.overlay is ov:
                draw()

        def key(ev):
            ks, ch = ev.keysym, ev.char
            if st["seal"]:
                return "break"
            if st["t0"] and time.time() - st["t0"] < GRANT[0]:          # any key skips the intro
                st["t0"] = time.time() - GRANT[0]
                st["played"].update({"decrypt"} | {("log", False, k) for k in range(10)})
                draw()
                return "break"
            ctrl = getattr(ev, "state", 0) & 4
            if st["mode"] == "gen":
                if ks == "Escape":
                    st["mode"] = "list"
                elif ks in ("Return", "KP_Enter"):
                    act("gen_copy")
                    return "break"
                elif ks in ("space", "r"):
                    act("gen_new")
                    return "break"
                elif ks in ("Left", "Right", "s", "w"):
                    gen_key(ks)
                    return "break"
                draw()
                return "break"
            if ks == "Escape":
                if st["q"]:
                    st["q"], st["sel"] = "", 0
                    draw()
                    return "break"
                return None
            if ks in ("Up", "Down"):
                st["sel"] += -1 if ks == "Up" else 1
                st["reveal"] = False
                st["detail_t0"] = time.time() if st["t0"] else 0
                self.ui_sound.play("hack_move1")
                kick()
            elif ks in ("Tab", "ISO_Left_Tab"):
                d = -1 if ks == "ISO_Left_Tab" or getattr(ev, "state", 0) & 1 else 1
                st["filter"], st["sel"] = (st["filter"] + d) % len(FILTERS), 0
                self.ui_sound.play("hack_move2")
            elif ks in ("Return", "KP_Enter"):
                act("copy")
                return "break"
            elif ks == "space" and not st["q"]:
                act("reveal")
                return "break"
            elif ks == "Delete":
                act("delete")
                return "break"
            elif ks == "BackSpace":
                st["q"] = st["q"][:-1]
                st["sel"] = 0
            elif ctrl and ks.lower() in ("u", "c", "o", "e", "n", "g", "f"):   # ctrl+letter: actions
                act({"u": "user", "c": "code", "o": "open", "e": "edit", "n": "new", "g": "gen", "f": "fav"}[ks.lower()])
                return "break"
            elif ch and ch.isprintable() and not ctrl:        # typing always searches
                st["q"] += ch
                st["sel"] = 0
            draw()
            return "break"

        def click(ev):
            if st["mode"] != "form":
                c.focus_set()
            for x0, y0, x1, y1, a in st["hits"]:
                if x0 <= ev.x <= x1 and y0 <= ev.y <= y1:
                    act(a)
                    return
            if st["mode"] == "form":
                return
            for x0, y0, x1, y1, i in st["rows"]:
                if x0 <= ev.x <= x1 and y0 <= ev.y <= y1:
                    st["sel"], st["reveal"], st["mode"] = i, False, "list"
                    st["detail_t0"] = time.time() if st["t0"] else 0
                    kick()
                    return

        def tick():
            if self.overlay is not ov:
                return
            draw()
            ov["after"] = self.root.after(1000, tick)

        def forget():
            close_form()
            st["data"] = {}                               # decrypted logins don't outlive the screen
        ov["on_close"] = forget
        ov["edit"] = lambda name, new_: open_form(None if new_ else name, "login")
        c.bind("<KeyPress>", key)
        c.bind("<Button-1>", click)
        c.bind("<Configure>", lambda e_: draw())
        c.focus_set()
        tick()
        if st["t0"]:
            kick()
        if new or edit is not None:
            self.root.after(50, lambda: open_form(None if new else edit, "login"))

    # ── commands ──

    @command("vault", "your passwords, logins, secure notes and 2FA codes, encrypted",
             "vault | list | add [name] | edit <name> | get <name> | user <name> | show <name> | rm <name> | "
             "gen [length|easy] | check | import <csv> | export | lock | timeout <min> | anim long|short|off",
             group="Security", complete=lambda a, h: ["list", "add", "edit", "get", "user", "show", "rm", "gen", "check",
                                                      "import", "export", "lock", "timeout", "anim"] if not h else a._vault_names())
    def c_vault(self, arg):
        sub, _, name = arg.partition(" ")
        name = name.strip()
        if sub == "":
            if self._capture is not None or self._remote_ctx:
                sub = "list"
            else:
                self.open_vault_screen()
                return
        if sub == "gen":
            pw = gen_easy() if name == "easy" else gen_password(int(name) if name.isdigit() else 20)
            self.copy_to_clipboard(pw, secret=True)
            score, label, _ = password_strength(pw)
            self.w("  ")
            self.w(pw, "bold")
            self.w(f"   {label} · copied, clears in 30s\n", "dim")
            return
        if sub == "lock":
            self.vault_master, self._vault_ids = None, {}
            ov = self.overlay if self.overlay and self.overlay.get("kind") == "vault" else None
            if ov and ov.get("seal"):
                ov["seal"]()
            self.line("Vault locked. It asks for your password next time.", "good")
            return
        if sub == "anim":
            if name in ("on", "off"):
                self.cfg["vault_anim"] = name == "on"
            elif name in ("long", "short"):
                self.cfg["vault_anim"], self.cfg["vault_anim_style"] = True, name
            self.save()
            self.kv("animation", self.cfg.get("vault_anim_style", "long") if self.cfg.get("vault_anim", True) else "off")
            return
        if sub == "timeout":
            if name.isdigit():
                self.cfg["vault_timeout"] = int(name)
                self.save()
            self.kv("auto-lock", f"after {self.cfg.get('vault_timeout', 15)} min unused" if self.cfg.get("vault_timeout", 15) else "off")
            return
        if sub not in ("list", "add", "set", "new", "edit", "get", "user", "show", "rm", "check", "import", "export"):
            self.line(COMMANDS["vault"].usage, "err")
            return
        if sub in ("get", "user", "show", "rm", "edit") and not name:
            self.line(f"Usage: vault {sub} <name>", "err")
            return

        def go():
            self._vault_touch()
            data = self._vault_entries()
            if sub == "list":
                if not data:
                    self.line("The vault is empty. vault add github (or just: vault)", "dim")
                issues, score = vault_health(data)
                for n in sorted(data, key=lambda n: (not data[n].get("fav"), n.lower())):
                    e = data[n]
                    self.w(f"  {'★' if e.get('fav') else ' '} ", "info")
                    self.w(f"{n:<28}", "info")
                    self.w(("secure note" if e.get("kind") == "note" else e.get("username", "")) +
                           ("  · 2FA" if e.get("totp") else "") + ("  · !" if n in issues else "") + "\n", "dim")
                if data:
                    self.line(f"health {score}/100 · vault check for details", "dim")
                return
            if sub in ("add", "set", "new", "edit"):
                if self._capture is not None or self._remote_ctx:
                    self.line("Open the vault on the PC to add or edit logins.", "dim")
                    return
                match = self._vault_find(name) if name and sub == "edit" else None
                if sub == "edit" and not match:
                    self.line(f"Nothing called {name} in the vault.", "err")
                    return
                self.open_vault_screen(edit=match or name or None, new=not (match or name))
                return
            if sub == "check":
                self._vault_check()
                return
            if sub == "import":
                self._vault_import(name)
                return
            if sub == "export":
                self._vault_export()
                return
            match = self._vault_find(name)
            if not match:
                self.line(f"Nothing called {name} in the vault.", "err")
                return
            e = data[match]
            if sub == "rm":
                def rm():
                    self._vault_delete(match)
                    self.line(f"Deleted {match}.", "good")
                self.confirm(f"Delete {match} from the vault?", rm)
                return
            if sub == "show":
                for k in ("username", "password", "url", "notes"):
                    if e.get(k):
                        self.w(f"  {k:<10}", "dim")
                        self.w(f"{e[k]}\n", "bold" if k == "password" else None)
                if e.get("totp"):
                    code, left = totp_code(e["totp"])
                    self.w("  2fa       ", "dim")
                    self.w(f"{code}  ({left}s)\n", "info")
                return
            field = ("notes" if e.get("kind") == "note" else "password") if sub == "get" else "username"
            if not e.get(field):
                self.line(f"{match} has no {field}.", "dim")
                return
            self.copy_to_clipboard(e[field], secret=field != "username")
            self.line(f"{match} {'note' if field == 'notes' else field} copied." +
                      (" The clipboard clears in 30 seconds." if field != "username" else ""), "good")
        self.with_vault(go)

    @command("code", "copy a 2FA code from the vault", "code <name>", group="Security", aliases=("2fa", "otp"),
             complete=lambda a, h: [n for n in a._vault_names()])
    def c_code(self, arg):
        name = arg.strip()
        if not name:
            self.line("Usage: code github  (add a 2FA key with: vault edit github)", "err")
            return

        def go():
            self._vault_touch()
            data = self._vault_entries()
            match = self._vault_find(name)
            if not match:
                self.line(f"Nothing called {name} in the vault.", "err")
                return
            e = data[match]
            if not e.get("totp"):
                self.line(f"{match} has no 2FA key yet. Add it with: vault edit {match}", "dim")
                return
            code, left = totp_code(e["totp"])
            self.copy_to_clipboard(code, secret=True)
            self.w(f"  {match}  ", "dim")
            self.w(f"{code[:len(code) // 2]} {code[len(code) // 2:]}", "bold")
            self.w(f"   copied · good for {left}s\n", "dim")
        self.with_vault(go)

    def _vault_check(self):
        data = self._vault_entries()
        if not data:
            self.line("The vault is empty.", "dim")
            return
        by_pw = {}
        for n, e in data.items():
            if e.get("password"):
                by_pw.setdefault(e["password"], []).append(n)
        weak = [(n, password_strength(e.get("password", ""))) for n, e in data.items()]
        weak = [(n, s) for n, s in weak if s[0] <= 1 and data[n].get("password")]
        reused = [ns for ns in by_pw.values() if len(ns) > 1]
        old = [n for n, e in data.items() if e.get("updated") and
               (dt.date.today() - dt.date.fromisoformat(e["updated"])).days > 365]
        no2fa = [n for n, e in data.items() if not e.get("totp")]
        self.w(f"  {len(data)} logins checked\n", "bold")
        self.w(f"  {'✓' if not weak else '!'} weak       ", "good" if not weak else "err")
        self.w((", ".join(f"{n} ({s[1]})" for n, s in weak) or "none") + "\n")
        self.w(f"  {'✓' if not reused else '!'} reused     ", "good" if not reused else "err")
        self.w((" · ".join(" = ".join(ns) for ns in reused) or "none") + "\n")
        self.w(f"  {'✓' if not old else '·'} over a year old  ", "good" if not old else "info")
        self.w((", ".join(old) or "none") + "\n")
        self.w(f"  · no 2FA     ", "dim")
        self.w((", ".join(no2fa[:8]) + (" …" if len(no2fa) > 8 else "") or "none") + "\n", "dim")
        if weak or reused:
            self.line("fix one: vault edit <name>, then type gen at the password step", "dim")

        def breach_check():
            def work():
                found = []
                for pw, ns in by_pw.items():
                    h = hashlib.sha1(pw.encode("utf-8")).hexdigest().upper()
                    try:
                        body = self._http_get(f"https://api.pwnedpasswords.com/range/{h[:5]}", timeout=10).decode()
                    except Exception as e:
                        self.plinel(f"Couldn't reach the breach database: {e}", "err")
                        return
                    for line in body.splitlines():
                        suf, _, n = line.partition(":")
                        if suf.strip() == h[5:]:
                            found.append((ns, int(n or 0)))
                if found:
                    for ns, n in found:
                        self.plinel(f"! {', '.join(ns)}: this password appeared in {n:,} known breaches. Change it.", "err")
                else:
                    self.plinel("✓ none of your passwords appear in known breaches.", "good")
            self.job("breach check", work)
        if self.cfg.get("vault_breach_ok"):
            breach_check()
        else:
            def yes():
                self.cfg["vault_breach_ok"] = True
                self.save()
                breach_check()
            self.confirm("Also check for passwords leaked in known breaches? (only the first 5 characters of a scrambled"
                         " fingerprint of each password are sent to haveibeenpwned.com, never the password)", yes)

    def _vault_import(self, path):
        path = expand_path(path.strip().strip('"')) if path else ""
        if not path or not os.path.isfile(path):
            self.line("Usage: vault import <file.csv> · export one from Chrome/Edge (Settings → Passwords → Export), "
                      "Firefox or Bitwarden. Delete the CSV afterwards: it isn't encrypted.", "err")
            return
        try:
            rows = read_password_csv(path)
        except Exception as e:
            self.line(f"Couldn't read that file: {e}", "err")
            return
        data = self._vault_entries()
        added = skipped = 0
        for name, e in rows:
            base, k = name, 2
            while name in data:
                if data[name].get("password") == e["password"]:
                    break
                name, k = f"{base} ({k})", k + 1
            if name in data:
                skipped += 1
                continue
            raw = e.pop("totp_raw", "")
            if raw:
                try:
                    e["totp"] = parse_otp(raw)
                except ValueError:
                    pass
            e = {k_: v for k_, v in e.items() if v}
            self._vault_save(name, dict(e, kind="login"))
            data[name] = e
            added += 1
        self.line(f"Imported {added} login{'s' if added != 1 else ''}" + (f", skipped {skipped} already here" if skipped else "") + ".", "good")
        self.line(f"Now delete {os.path.basename(path)}: it holds your passwords unencrypted.", "info")

    def _vault_export(self):
        def go():
            import csv
            d = os.path.join(os.path.expanduser("~"), "Documents")
            path = os.path.join(d if os.path.isdir(d) else DATA_DIR, f"ARCH vault export {dt.date.today()}.csv")
            with open(path, "w", encoding="utf-8", newline="") as f:
                wr = csv.writer(f)
                wr.writerow(["name", "url", "username", "password", "note", "totp"])
                for n, e in sorted(self._vault_entries().items()):
                    t = e.get("totp")
                    wr.writerow([n, e.get("url", ""), e.get("username", ""), e.get("password", ""), e.get("notes", ""),
                                 f"otpauth://totp/{urllib.parse.quote(n)}?secret={t['secret']}&digits={t['digits']}&period={t['period']}&algorithm={t['algo']}" if t else ""])
            self.line(f"Exported to {path}", "good")
            self.line("That file is NOT encrypted. Import it where you need it, then delete it.", "err")
        self.confirm("Export every password to an unencrypted file?", go)

