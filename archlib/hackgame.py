"""ARCH · terminal hacking game."""

# ── Terminal hacking game ─────────────────────────────────────────────────────

HACK_WORDS = """
ACID ATOM BOLT BONE CODE CORE DATA DUST ECHO FIRE GATE GRID HACK IRON JUNK KEYS LAMP LINK LOCK LOOP MASK MESH
MINE NODE PIPE PORT RACK RUST SAFE SCAN SEAL SHOT SIGN SLOT TANK TAPE TONE UNIT VAST VOID WALL WARP WIRE ZONE
BYTE CELL CHIP DOOR FUSE GLOW HEAT BEAM BURN CAGE DISK DOME FILE GEAR HOOK HULL KILN LENS MAZE
ALARM ARRAY BLADE BOARD CABLE CACHE CHAIN CLOCK CRANE CRASH DRONE ERROR FIELD FLAME FORCE GHOST GUARD HATCH
INDEX LASER LAYER LEVER LIGHT LOGIC METAL MODEM NERVE NOISE ORBIT PANEL PIXEL PLANT POWER PROBE RADAR RELAY
RIFLE ROBOT SCRAP SHELL SPARK STEEL STORM SWORD TOKEN TOWER TRACE VAULT VIRUS WATER BLAST CRYPT FAULT GRAPH
ACCESS ANSWER BINARY BREACH BRIDGE BUNKER CIRCLE CIPHER COBALT DANGER DECODE DEVICE ENERGY ENGINE FILTER
FUSION GALAXY HAMMER HUNTER KERNEL LEGACY MATRIX MEMORY MIRROR MODULE MOTION NEURAL OUTPUT PLASMA PORTAL
RADIUS RECORD REMOTE ROCKET SAFETY SCREEN SECTOR SECRET SENSOR SIGNAL SILVER SOCKET SPIRAL STATIC SYSTEM
TARGET THREAD TUNNEL VECTOR WINTER SWITCH BATTLE BUFFER CARBON
ANTENNA BALANCE BATTERY CAPSULE CHANNEL CIRCUIT COMMAND CONTROL CURRENT DECRYPT DEFENSE DESTINY DIGITAL
DYNAMIC ELEMENT EMITTER EXPLORE FORTUNE GENERAL GRAVITY HISTORY KEYCARD MACHINE MONITOR NETWORK NUCLEAR
OPERATE OVERRUN PATTERN PRIMARY PROGRAM PROTECT QUANTUM REACTOR RECEIVE RESERVE SCANNER SHELTER SILENCE
SOLDIER STATION STORAGE SURFACE SURVIVE THUNDER TRANSIT VOLTAGE WARNING WEATHER CRYSTAL
ABSOLUTE ACTIVATE BACKDOOR CHEMICAL CIRCUITS COMPILER COMPUTER CONSTANT CONTRACT CRYSTALS DATABASE DEFENDER
DETECTOR DIAGNOSE ELECTRIC ENGINEER EVACUATE FIREWALL FRONTIER GENERATE HARDWARE HOSTILES INTERNAL ISOLATED
LOCKDOWN MAGNETIC MAINLINE MATERIAL MEMORIAL MILITARY MONOLITH OBSERVER OPERATOR OVERRIDE PASSWORD PLATFORM
POSITION PRESSURE PROTOCOL QUARTERS RECOVERY RESEARCH SCAVENGE SECURITY SENTINEL SEQUENCE SHIELDED SOFTWARE
STRATEGY SURVIVAL TERMINAL TRANSMIT UNLOCKED WIRELESS
ALGORITHM AUTOMATIC BARRICADE BLUEPRINT CALIBRATE COMMANDER COMPONENT CONDUCTOR CONTAINER CORRUPTED DANGEROUS
DESTROYER DETECTION DIRECTORY DISCOVERY ELECTRODE EMERGENCY ENCRYPTED EQUIPMENT EXPLOSION GENERATOR GUARDIANS
INTRUSION KEYSTROKE MAINFRAME MECHANISM MICROCHIP NAVIGATOR OPERATION OVERWATCH PARAMETER PERIMETER PROCESSOR
PROTECTED RADIATION REPLICATE RESISTANT SATELLITE SCHEMATIC SIMULATOR SUBSYSTEM SURVIVORS TELEMETRY TRANSPORT
WAVEFRONT
ACCELERATE ADMINISTER ATMOSPHERE AUTHORIZED CALCULATOR CHECKPOINT CONNECTION CONTAINERS CONTROLLER DEFLECTION
DEMOLITION DEPLOYMENT ENCRYPTION ENGINEERED EXPEDITION EXPERIMENT GENERATORS INITIALIZE INSPECTION LABORATORY
MECHANICAL MONITORING NAVIGATION OPERATIONS PROCESSING PROTECTION REGULATORS RESISTANCE SYNTHESIZE TECHNOLOGY
TELESCOPES TRANSISTOR TRANSITION UNDERWORLD WASTELANDS
ACCELERATOR AUTHORIZING BATTLEFIELD CALIBRATION COMPUTATION CONDITIONAL CONFIGURING CONSTRUCTOR CONTAINMENT
DEACTIVATED DETERMINING DEVELOPMENT DIAGNOSTICS ELECTRICITY ENGINEERING EXPERIMENTS FABRICATION GENERATIONS
INFORMATION INSTRUCTION INTERCEPTOR MAINTENANCE OBSERVATORY OPERATIONAL PERFORMANCE PROGRAMMING RADIOACTIVE
RECONSTRUCT REGENERATOR TRANSMITTER UNDERGROUND
ACCELERATION ARCHITECTURE AUTHENTICATE COMMUNICATOR CONTAMINATED DECOMMISSION DISINTEGRATE EXPERIMENTAL
INTERFERENCE INTERMEDIATE MANUFACTURED REGENERATION SURVEILLANCE TRANSMISSION TRANSFORMERS
UNAUTHORIZED
""".split()

HACK_LEVELS = {"novice": (4, 5), "advanced": (6, 7), "expert": (8, 9), "master": (10, 12)}
HACK_WORD_COUNT = {4: 16, 5: 15, 6: 14, 7: 13, 8: 12, 9: 11, 10: 10, 11: 9, 12: 8}
HACK_JUNK = "!\"#$%&'*+,-./:;=?@\\^_|~`"
HACK_OPEN, HACK_CLOSE = "([{<", ")]}>"
HACK_ROWS, HACK_COLS = 17, 12
HACK_SIZE = HACK_ROWS * HACK_COLS * 2  # two columns of memory


HACK_XP = {"novice": 10, "advanced": 20, "expert": 35, "master": 50}
HACK_RANKS = [(0, "Script Kiddie"), (100, "Packet Sniffer"), (300, "Code Breaker"), (700, "Netrunner"),
              (1500, "Root Access"), (3000, "Ghost in the Machine")]
HACK_DAILY_LEVELS = ["novice", "advanced", "advanced", "expert", "expert", "master", "master"]  # Mon..Sun


def hack_rank(xp):
    """(rank name, xp needed for the next rank or None at max)."""
    name, nxt = HACK_RANKS[0][1], None
    for k, (floor, title) in enumerate(HACK_RANKS):
        if xp >= floor:
            name = title
            nxt = HACK_RANKS[k + 1][0] if k + 1 < len(HACK_RANKS) else None
    return name, nxt


def rank_floor(xp):
    return max(f for f, _ in HACK_RANKS if xp >= f)


def likeness(a, b):
    return sum(x == y for x, y in zip(a, b))


def make_hack_puzzle(level, rnd=None):
    """Returns (dump, words, answer, word_positions). The dump is one 408-char string read
    column 1 top to bottom, then column 2. Words can wrap across line ends."""
    rnd = rnd or random.Random()
    lo, hi = HACK_LEVELS[level]
    length = rnd.randint(lo, hi)
    pool = [w for w in set(HACK_WORDS) if len(w) == length]
    count = min(HACK_WORD_COUNT[length], len(pool))
    answer = rnd.choice(pool)
    others = [w for w in pool if w != answer]
    rnd.shuffle(others)
    others.sort(key=lambda w: -likeness(w, answer))       # half look-alikes, half random, like a real dump
    close = others[: (count - 1) // 2]
    rest = others[(count - 1) // 2:]
    words = close + rnd.sample(rest, count - 1 - len(close)) + [answer]
    rnd.shuffle(words)

    dump = [rnd.choice(HACK_JUNK + HACK_OPEN + HACK_CLOSE) for _ in range(HACK_SIZE)]
    seg = HACK_SIZE // count
    positions = {}
    for k, w in enumerate(words):
        start = k * seg + rnd.randint(1, seg - len(w) - 1)
        for j, ch in enumerate(w):
            dump[start + j] = ch
        positions[w] = list(range(start, start + len(w)))
    # sprinkle guaranteed bracket pairs (open and close on the same line, only junk between)
    taken = {i for ps in positions.values() for i in ps}
    for _ in range(rnd.randint(5, 8)):
        for _attempt in range(30):
            row = rnd.randrange(HACK_ROWS * 2)
            span = rnd.randint(2, 6)
            x = rnd.randint(0, HACK_COLS - span)
            idx = [row * HACK_COLS + x + k for k in range(span)]
            if not taken.intersection(idx):
                kind = rnd.randrange(4)
                dump[idx[0]], dump[idx[-1]] = HACK_OPEN[kind], HACK_CLOSE[kind]
                for i in idx[1:-1]:
                    if dump[i] == HACK_CLOSE[kind]:
                        dump[i] = rnd.choice(HACK_JUNK)
                taken.update(idx)
                break
    return "".join(dump), words, answer, positions


def hack_bracket_span(dump, i):
    """If dump[i] opens a bracket closed later on the same line with no letters between, return its span."""
    if dump[i] not in HACK_OPEN:
        return None
    closer = HACK_CLOSE[HACK_OPEN.index(dump[i])]
    row_end = (i // HACK_COLS + 1) * HACK_COLS
    for j in range(i + 1, row_end):
        if dump[j].isalpha():
            return None
        if dump[j] == closer:
            return list(range(i, j + 1))
    return None
