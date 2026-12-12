<img src="discord_assets/arch.png" alt="ARCH logo: an old beige computer with a green arch on its screen" width="160">

# ARCH

**A keyboard-first terminal for Windows that's also your game launcher, media player, vault and more.**
It looks and sounds like an old computer, but it's fast: type what you want, or press **Ctrl+K** and search everything.

![The vault](docs/screenshots/vault.png)

## Get it

- **Easiest:** download `ARCH-Setup-<version>.exe` from [Releases](../../releases) and run it.
  No Python needed; it installs for just you (no admin prompt) and adds itself to the Start menu.
- **From a folder:** download `ARCH-<version>.zip`, unzip it, and run `INSTALL.bat` (needs [Python](https://python.org) 3.10+).

Windows may say *"Windows protected your PC"* the first time, because ARCH isn't signed by a paid certificate yet.
Click **More info → Run anyway**.

## What's inside

| | |
|---|---|
| **Launch anything** | apps, games from Steam, Epic, GOG, Riot, Xbox and more, files, websites |
| **Game library** | every game from every launcher with cover art, playtime stats, and a pop-up when a Steam friend starts a game you own |
| **Free games & deals** | games that are free to keep right now, Steam sales, and your wishlist |
| **Ctrl+K palette** | one box that searches commands, apps, games, files, settings and bookmarks |
| **Vault** | encrypted logins, 2FA codes, a password generator and a health check |
| **Browser & media** | a built-in browser with tabs, YouTube with thumbnails, your own videos and music |
| **Your whole desktop** | `shell on` makes ARCH replace the Windows taskbar and Start menu, with a safety net that brings Explorer back if anything goes wrong |
| **Quick settings** | press **F2** for Wi-Fi, Bluetooth, volume, brightness and battery |
| **Focus mode** | closes distracting apps and stops distracting sites while you work |
| **Workspaces** | save a whole setup (windows, tabs, commands) and switch with one word |
| **Snaps & clipboard** | screenshots you can draw on, and a searchable clipboard history |
| **Phone remote** | control ARCH from your phone, and send files both ways |
| **Calendar** | your Google or Outlook calendar, with reminders |
| **Discord** | a status that shows what you're doing (or exactly what you write), and posting snaps and songs to channels |
| **Make it yours** | a theme gallery and editor, plugins in plain Python, and accessibility options |

![Help](docs/screenshots/help.png)
![Theme editor](docs/screenshots/theme-editor.png)

## First steps

ARCH opens with a short tour. After that:

- `help` or **F1** — every command, with examples you can click
- **Ctrl+K** — search and run anything
- `games` — your library · `stats` — your playtime · `deals` — free games
- `focus 25m` — shut out distractions for a while
- `vault` — your logins and 2FA codes
- `keys` — every keyboard shortcut

## Your data

Settings, the vault, notes, plugins and logs live in `%APPDATA%\ARCH`, separate from the app, so updates never touch them.
ARCH also makes a daily backup in `Documents\ARCH backups`. Put a file named `portable.txt` next to `arch.py`
to keep everything in ARCH's own folder instead (handy on a USB stick).

## If something goes wrong

- Start **ARCH (safe mode)** from the Start menu: plugins and extras stay off.
- In ARCH, `doctor` checks every part and tells you how to fix what's missing.
- `report` copies a problem report (your name and folders are blanked out) to paste into a new
  [issue](../../issues/new/choose).

## FAQ

**Is my vault safe?** Logins are encrypted with a key that only your password unlocks (scrypt + Fernet).
The vault locks itself after 15 minutes unused and can't be opened from the phone remote.

**Does ARCH send anything anywhere?** Only what you ask for: web searches, weather, YouTube, Steam, and so on.
Checking passwords against known breaches is optional and sends only a 5-character fragment of a fingerprint.

**Can I add my own commands?** Yes: put a `.py` file in the plugins folder (`data open` shows where). The example
`example_dice.py` shows how.

## License

MIT. See [LICENSE.txt](LICENSE.txt).
