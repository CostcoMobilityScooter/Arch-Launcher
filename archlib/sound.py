"""ARCH · sound: a click when you type, an old computer chime when ARCH starts, a low "uh-uh" for errors, and the alarm."""

# No audio files: every sound is worked out from how the real thing vibrates (a keyboard switch, an early synth chip), then
# cached. Each has several takes with slightly different timing and force, so it never plays exactly the same twice.

SOUND_RATE = 32000
SOUND_REV = 3                   # bump to switch sounds back on for everyone (only after a full remake)
SOUND_FILES = 5                 # bump when any sound changes, so the saved copies are made again


class Take:
    """One performance of a sound, in stereo."""

    def __init__(self, dur, seed):
        from array import array
        self.r = random.Random(seed)
        self.n = int(dur * SOUND_RATE)
        self.L, self.R = array("d", bytes(8 * self.n)), array("d", bytes(8 * self.n))

    def ring(self, t, freq, vol, decay, pan=0.0, attack=0.0005):
        """Something that vibrates at freq and dies away."""
        s, w, k = int(t * SOUND_RATE), 2 * math.pi * freq / SOUND_RATE, math.exp(-decay / SOUND_RATE)
        a, ph = max(1, int(attack * SOUND_RATE)), self.r.random() * 0.6
        gl, gr = math.cos((pan + 1) * math.pi / 4), math.sin((pan + 1) * math.pi / 4)
        L, R, sin = self.L, self.R, math.sin
        for i in range(max(0, min(self.n - s, int(7 / decay * SOUND_RATE)))):
            x = vol * sin(w * i + ph) * (i / a if i < a else 1.0)
            vol *= k
            L[s + i] += x * gl
            R[s + i] += x * gr

    def puff(self, t, vol, decay, low, high, pan=0.0):
        """A short burst of noise between two frequencies: the sound of two things touching."""
        s, h, g = int(t * SOUND_RATE), 0.0, 0.0
        a, b = (1 - math.exp(-2 * math.pi * f / SOUND_RATE) for f in (high, low))
        for i in range(max(0, min(self.n - s, int(7 / decay * SOUND_RATE)))):
            h += a * (self.r.random() * 2 - 1 - h)
            g += b * (h - g)
            x = vol * (h - g) * math.exp(-i / SOUND_RATE * decay)
            self.L[s + i] += x * (1 - pan * 0.5)
            self.R[s + i] += x * (1 + pan * 0.5)

    def key(self, body, vol=1.0):
        """A keyboard switch: the tick of the switch, the key landing, and a faint tick as it comes back up."""
        u = self.r.uniform
        pan, b, at = u(-0.2, 0.2), body * u(0.93, 1.07), 0.001
        self.puff(at, vol * 0.5, u(900, 1300), 1800, 6000, pan)
        land = at + u(0.004, 0.007)
        self.puff(land, vol * u(0.75, 1.0), u(330, 450), 500, 3600, pan)
        for m, v, d in ((1, 0.62, 105), (2.7, 0.30, 170), (6.1, 0.13, 320), (11.3, 0.05, 520)):
            self.ring(land, b * m * u(0.97, 1.03), vol * v * u(0.85, 1.1), d * u(0.9, 1.15), pan)
        up = land + u(0.055, 0.08)
        self.puff(up, vol * 0.11, 900, 1500, 5000, pan)
        self.ring(up, b * 3.4, vol * 0.04, 300, pan)

    def chime(self, t, freq, vol, damp=1.0):
        """A note from an early digital synth: one sine wave bending another, bright at first and then hollow."""
        u, sin, tau = self.r.uniform, math.sin, 2 * math.pi
        t, vol = max(0.0, t + self.r.gauss(0, 0.004)), vol * u(0.92, 1.06)
        s, decay = int(t * SOUND_RATE), (1.15 + freq / 700) * damp
        m = max(0, min(self.n - s, int(6 / decay * SOUND_RATE)))
        for cents, side in ((-3.5, self.L), (3.5, self.R)):      # two copies slightly apart: the cheap chorus of the time
            w = tau * freq * 2 ** (cents / 1200) / SOUND_RATE
            e, bend, tine = vol, 1.5, 0.22
            ke, kb, kt = (math.exp(-d / SOUND_RATE) for d in (decay, 3.2 * damp, 16))
            for i in range(m):
                p = w * i
                side[s + i] += e * (i / 130 if i < 130 else 1.0) * (sin(p + bend * sin(p)) + 0.3 * sin(2 * p + 0.5 * bend * sin(4 * p))
                                                                   + tine * sin(7 * p))
                e *= ke
                bend = 0.12 + (bend - 0.12) * kb
                tine *= kt

    def age(self):
        """Puts it through an old machine: a wobbly tape, a coarse low-rate chip, and a small tired speaker."""
        from array import array
        n, sr, r = self.n, SOUND_RATE, self.r
        top = max(max(self.L), -min(self.L), max(self.R), -min(self.R), 1e-9)
        lo, hi = 1 - math.exp(-2 * math.pi * 170 / sr), 1 - math.exp(-2 * math.pi * 3300 / sr)
        slow, quick, start = 2 * math.pi * 0.7 / sr, 2 * math.pi * 6.1 / sr, r.random() * 6
        for name, other in (("L", self.R), ("R", self.L)):
            src, out = getattr(self, name), array("d", bytes(8 * n))
            held = a = b = bass = 0.0
            for i in range(n):
                if i % 3 == 0:                                   # about 10,700 samples a second
                    at = i - 60 - 42 * math.sin(slow * i + start) - 3.2 * math.sin(quick * i)
                    k = int(at)
                    if 0 <= k < n - 1:
                        f = at - k
                        x = ((src[k] * (1 - f) + src[k + 1] * f) * 0.75 + other[k] * 0.25) / top
                        held = math.tanh(1.5 * x)
                    else:
                        held = 0.0
                a += hi * (held - a)
                b += hi * (a - b)
                bass += lo * (b - bass)
                out[i] = b - bass
            setattr(self, "_" + name, out)
        self.L, self.R = self._L, self._R

    def room(self, wet):
        """The room around it: a handful of echoes smearing into a short tail."""
        from array import array
        n = self.n
        src = [(a + b) * 0.5 for a, b in zip(self.L, self.R)]
        for ch, off in ((self.L, 0), (self.R, 29)):
            out = array("d", bytes(8 * n))
            for d, g in ((1285 + off, 0.72), (1469 + off, 0.70), (1637 + off, 0.68), (1841 + off, 0.66)):
                line, p, lp = [0.0] * d, 0, 0.0
                for i in range(n):
                    y = line[p]
                    lp = y * 0.65 + lp * 0.35
                    line[p] = src[i] + lp * g
                    out[i] += y
                    p = p + 1 if p + 1 < d else 0
            d = 347 + off
            line, p = [0.0] * d, 0
            for i in range(n):
                y = line[p]
                x = out[i] * 0.25 + y * 0.5
                line[p] = x
                ch[i] += wet * (y - 0.5 * x)
                p = p + 1 if p + 1 < d else 0

    def pcm(self, peak):
        from array import array
        g = peak * 32767 / max(max(self.L), -min(self.L), max(self.R), -min(self.R), 1e-9)
        out, fade = array("h", bytes(4 * self.n)), int(0.04 * SOUND_RATE)
        for i in range(self.n):
            k = g * min(1.0, (self.n - i) / fade)
            out[2 * i], out[2 * i + 1] = int(self.L[i] * k), int(self.R[i] * k)
        return out


def _note(name):
    return {"D2": 73.42, "A2": 110.0, "C#3": 138.59, "D3": 146.83, "A3": 220.0, "D4": 293.66, "E4": 329.63,
            "F#4": 369.99, "A4": 440.0, "D5": 587.33}[name]


def _play_notes(k, notes, wet=0.14, damp=1.0):
    for t, name, vol in notes:
        k.chime(t, _note(name), vol, damp)
    k.room(wet)
    k.age()


# name: (seconds, loudest point, takes, how it's played)
SOUNDS = {
    "key": (0.16, 0.30, 12, lambda k: k.key(265, k.r.uniform(0.8, 1.0))),
    "space": (0.18, 0.32, 4, lambda k: k.key(185, k.r.uniform(0.85, 1.0))),
    "enter": (0.18, 0.36, 4, lambda k: k.key(165)),
    "tick": (0.12, 0.17, 12, lambda k: k.key(300, k.r.uniform(0.7, 1.0))),       # startup text: the same click, further away
    "error": (0.9, 0.42, 3, lambda k: _play_notes(k, [(0, "D3", 0.6), (0.15, "C#3", 0.5)], damp=4.5)),
    "start": (5.0, 0.42, 1, lambda k: _play_notes(k, [(0.05, "D2", 0.5), (0.35, "A2", 0.4), (0.70, "D3", 0.42), (1.05, "A3", 0.45),
                                                      (1.45, "E4", 0.5)], 0.2)),
    "ready": (5.0, 0.50, 1, lambda k: _play_notes(k, [(0, "D3", 0.5), (0.03, "A3", 0.45), (0.065, "D4", 0.5), (0.10, "F#4", 0.6),
                                                      (0.62, "A4", 0.45), (0.95, "D5", 0.38)], 0.2)),
    "alarm": (4.2, 0.75, 1, lambda k: _play_notes(k, [(b + t, n, v) for b in (0, 1.25, 2.5) for t, n, v in
                                                      ((0, "A4", 0.8), (0.16, "F#4", 0.7), (0.32, "A4", 0.8), (0.48, "D5", 0.95))])),
}
# what ARCH's code asks for -> which sound that is. Names that aren't here are silent on purpose.
SOUND_FOR = {"key1": "key", "key2": "key", "key3": "key", "space": "space", "enter": "enter", "error": "error", "denied": "error",
             "alarm": "alarm", "start": "start", "ready": "ready", "tick": "tick"}


class Mixer:
    """Plays sounds on top of each other, off the UI thread. Lets go of the speakers after a quiet spell."""
    VOICES = 8

    def __init__(self):
        self.q, self.thread, self.voices = queue.Queue(), None, []
        self.played = self.failed = 0

    def play(self, pcm, fresh=0.0):
        """pcm: 16-bit stereo bytes. fresh: skip it if it couldn't start within this many seconds (a late click is worse than none)."""
        if not IS_WIN:
            return
        if not self.thread:
            self.thread = threading.Thread(target=self._run, daemon=True)
            self.thread.start()
        self.q.put((pcm, time.time() + fresh if fresh else 0))

    def stop(self):
        if self.thread:
            self.q.put(None)

    def _run(self):
        import ctypes
        from ctypes import wintypes
        mm, P = ctypes.WinDLL("winmm"), ctypes.c_void_p

        class Format(ctypes.Structure):
            _fields_ = [("tag", wintypes.WORD), ("channels", wintypes.WORD), ("rate", wintypes.DWORD), ("bytes", wintypes.DWORD),
                        ("align", wintypes.WORD), ("bits", wintypes.WORD), ("extra", wintypes.WORD)]

        class Header(ctypes.Structure):
            _fields_ = [("data", ctypes.c_char_p), ("length", wintypes.DWORD), ("recorded", wintypes.DWORD), ("user", P),
                        ("flags", wintypes.DWORD), ("loops", wintypes.DWORD), ("next", P), ("reserved", P)]
        mm.waveOutOpen.argtypes = [ctypes.POINTER(P), wintypes.UINT, ctypes.POINTER(Format), P, P, wintypes.DWORD]
        for name in ("waveOutPrepareHeader", "waveOutWrite", "waveOutUnprepareHeader"):
            getattr(mm, name).argtypes = [P, ctypes.POINTER(Header), wintypes.UINT]
        mm.waveOutReset.argtypes = mm.waveOutClose.argtypes = [P]
        fmt = Format(1, 2, SOUND_RATE, SOUND_RATE * 4, 4, 16, 0)
        size = ctypes.sizeof(Header)

        def release(v):
            if v["hdr"] is not None:
                mm.waveOutReset(v["h"])
                mm.waveOutUnprepareHeader(v["h"], ctypes.byref(v["hdr"]), size)
                v["hdr"] = None

        def close(v):
            release(v)
            mm.waveOutClose(v["h"])
            self.voices.remove(v)

        def start(pcm):
            v = next((x for x in self.voices if x["hdr"] is None or x["hdr"].flags & 1), None)       # 1 = finished
            if v is None and len(self.voices) < self.VOICES:
                h = P()
                if mm.waveOutOpen(ctypes.byref(h), 0xFFFFFFFF, ctypes.byref(fmt), None, None, 0):
                    return False
                v = {"h": h, "hdr": None, "end": 0}
                self.voices.append(v)
            v = v or min(self.voices, key=lambda x: x["end"])
            release(v)
            v["hdr"] = hdr = Header(data=pcm, length=len(pcm))
            v["end"] = time.time() + len(pcm) / (SOUND_RATE * 4)
            if mm.waveOutPrepareHeader(v["h"], ctypes.byref(hdr), size) or mm.waveOutWrite(v["h"], ctypes.byref(hdr), size):
                close(v)                                         # the speakers changed or were unplugged
                return False
            return True
        while True:
            try:
                item = self.q.get(timeout=20 if self.voices else None)
            except queue.Empty:
                for v in list(self.voices):
                    if v["end"] < time.time():
                        close(v)
                continue
            try:
                if item is None:
                    for v in list(self.voices):
                        release(v)
                    continue
                pcm, by = item
                if by and time.time() > by:
                    continue
                if start(pcm) or start(pcm):
                    self.played += 1
                else:
                    self.failed += 1
            except Exception:
                self.failed += 1


class UISound:
    """ARCH's few sounds: worked out once in the background, kept in the data folder, then played from memory."""

    def __init__(self, app):
        self.app, self.paths, self.last = app, {}, {}
        self.dir = os.path.join(DATA_DIR, "sounds")
        if app.cfg.get("sound_rev") != SOUND_REV:                # the sounds were remade: start with them on
            app.cfg.update(sound_rev=SOUND_REV, ui_sounds=True, key_sounds=True)

    def volume(self):
        return (max(0, min(100, int(self.app.cfg.get("sound_volume", 70)))) / 100) ** 1.5

    def prepare(self):
        if not IS_WIN:
            return
        gain = self.volume()

        def work():
            from array import array
            try:
                os.makedirs(self.dir, exist_ok=True)
            except OSError:
                pass
            for name, (dur, peak, takes, perform) in SOUNDS.items():
                ready = []
                for i in range(takes):
                    path = os.path.join(self.dir, f"{name}{i}_r{SOUND_FILES}.pcm")
                    try:
                        with open(path, "rb") as f:
                            pcm = array("h", f.read())
                        if len(pcm) != 2 * int(dur * SOUND_RATE):
                            raise ValueError("incomplete")
                    except (OSError, ValueError):
                        k = Take(dur, f"{name}{i}")
                        perform(k)
                        pcm = k.pcm(peak * k.r.uniform(0.85, 1.0))
                        try:
                            with open(path + ".tmp", "wb") as f:
                                f.write(pcm.tobytes())
                            os.replace(path + ".tmp", path)
                        except OSError:
                            pass
                    ready.append(array("h", (int(x * gain) for x in pcm)).tobytes())
                self.paths[name] = ready
            self._tidy()
        threading.Thread(target=work, daemon=True).start()

    def _tidy(self):
        """Removes the sound files older versions of ARCH left behind."""
        import tempfile
        for f in glob.glob(os.path.join(glob.escape(self.dir), "*_r*.pcm")):
            if not f.endswith(f"_r{SOUND_FILES}.pcm"):
                try:
                    os.remove(f)
                except OSError:
                    pass
        for pat in ("arch_ui_*.wav", "arch_hum_r*.wav", "arch_boot*_*.wav"):
            for f in glob.glob(os.path.join(glob.escape(tempfile.gettempdir()), pat)):
                try:
                    os.remove(f)
                except OSError:
                    pass

    def play(self, name):
        cfg, sound = self.app.cfg, SOUND_FOR.get(name)
        if not sound or int(cfg.get("sound_volume", 70)) <= 0:
            return False
        if sound in ("start", "ready", "tick"):
            if not cfg.get("boot_sound", True):
                return False
        elif not cfg.get("ui_sounds", True):
            return False
        typing = sound in ("key", "space", "enter")
        if typing and not cfg.get("key_sounds", True):
            return False
        if sound != "alarm" and getattr(self.app, "_quiet_gaming", lambda: False)() \
                and self.app.root.focus_displayof() is None:     # a game is running and ARCH isn't in front
            return False
        takes = self.paths.get(sound)
        if not takes:
            return False
        i = random.randrange(len(takes))
        if len(takes) > 1 and i == self.last.get(sound):         # never the same take twice in a row
            i = (i + 1) % len(takes)
        self.last[sound] = i
        self.app.sound.play(takes[i], 0.12 if typing or sound == "tick" else 0)
        return True
