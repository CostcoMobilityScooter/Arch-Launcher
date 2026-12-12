"""ARCH · security."""

# ── Security ──────────────────────────────────────────────────────────────────
# Passwords: salted scrypt (old unsalted SHA-256 hashes still verify, then get upgraded).
# Vault: a random master key encrypts entries with Fernet (AES + HMAC). The master key
# is stored twice, wrapped by your password and by your recovery key, so either can open it.

def _b64e(b):
    return base64.b64encode(b).decode()


def _b64d(s):
    return base64.b64decode(s.encode())


def _scrypt(secret, salt):
    return hashlib.scrypt(secret.encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)


def hash_password(pw):
    salt = secrets.token_bytes(16)
    return f"scrypt${_b64e(salt)}${_b64e(_scrypt(pw, salt))}"


def is_legacy_hash(stored):
    return bool(stored) and not stored.startswith("scrypt$")


def verify_password(pw, stored):
    if not stored:
        return False
    if stored.startswith("scrypt$"):
        try:
            _, salt, digest = stored.split("$")
            return hmac.compare_digest(_scrypt(pw, _b64d(salt)), _b64d(digest))
        except Exception:
            return False
    # Legacy v4 hash. v4 lowercased passwords when setting them, so accept that form too.
    for cand in {pw, pw.lower()}:
        if hmac.compare_digest(hashlib.sha256(cand.encode()).hexdigest(), stored):
            return True
    return False


def new_recovery_key():
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    raw = "".join(secrets.choice(alphabet) for _ in range(20))
    return "-".join(raw[i:i + 5] for i in range(0, 20, 5))


def normalize_recovery(s):
    return re.sub(r"[^A-Z0-9]", "", s.upper())


def _fernet_for(secret, salt):
    return Fernet(base64.urlsafe_b64encode(_scrypt(secret, salt)))


def wrap_key(master, secret):
    salt = secrets.token_bytes(16)
    return {"salt": _b64e(salt), "token": _fernet_for(secret, salt).encrypt(master).decode()}


def unwrap_key(entry, secret):
    if not entry or Fernet is None:
        return None
    try:
        return _fernet_for(secret, _b64d(entry["salt"])).decrypt(entry["token"].encode())
    except Exception:
        return None


def vault_encrypt(master, text):
    return "v2:" + Fernet(master).encrypt(text.encode()).decode()


def vault_decrypt(master, value):
    if not value.startswith("v2:"):
        raise ValueError("this entry uses the old format; unlock with your password to upgrade it")
    return Fernet(master).decrypt(value[3:].encode()).decode()


def legacy_vault_decrypt(ciphertext, legacy_hash):
    """Reads v4 vault entries (XOR keyed by the stored hash) so they can be re-encrypted."""
    key = legacy_hash[:32].encode().ljust(32, b"0")
    data = base64.b64decode(ciphertext.encode())
    return bytes(b ^ key[i % 32] for i, b in enumerate(data)).decode()
