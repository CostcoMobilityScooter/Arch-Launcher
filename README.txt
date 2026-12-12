ARCH 13.3.5
=========

INSTALLING
  Easiest: run ARCH-Setup-<version>.exe (no Python needed). It adds ARCH and
  "ARCH (safe mode)" to the Start menu, and shows up in Settings → Apps to remove.
  From this folder instead: run INSTALL.bat (needs Python 3.10+ from python.org).
  Making the installer yourself: BUILD_INSTALLER.bat (see PUBLISHING.txt).

  Your settings, vault, notes, plugins and logs live in %APPDATA%\ARCH, so new
  versions find them by themselves (type data to see where). A portable.txt file
  next to arch.py keeps everything in this folder instead.

FIRST RUN
  help or F1    find any command: topics, search, examples you can click
  ctrl+k        the command palette: search everything and run it
  doctor        checks every part of ARCH and tells you how to fix what's missing
  backup        save everything (automatic backups happen daily too) · restore brings one back
  tour          the welcome tour again · about · keys (every shortcut) · report (problem report)
  mem           memory use (mem trim)
  lock set      add a password (it also protects the vault)
  lock now      lock ARCH · lock after 10 locks it when you've been away 10 minutes
  vault         your logins, secure notes and 2FA codes, all encrypted (names too) · code github copies a 2FA code
                ctrl+n adds, ctrl+e edits right in the vault · a health score flags weak/reused passwords
                vault gen (strong password) · vault check (also leaked ones) · vault import <csv>
  apikey set    turn on the AI (free Gemini key from aistudio.google.com)
  fav add <app> build your favorites (they show in the Start menu)
  settings      every option in one place · just type to search them

GAMING
  games         every game from Steam, Epic, GOG, Riot, Xbox, Battle.net, EA, Ubisoft in one library
                screenshots, verify files and playtime on each game · s stats · d deals
  play last     jump back into your last game (play <name|n> starts any)
  stats         playtime from every launcher: this week, streaks, when you play, most played, your year
  deals         free games to keep (Epic, Steam, GOG…) · Steam sales · your wishlist on sale · deals refresh
                ARCH tells you when a new free game shows up (settings → Games)
  steam friends who's online · a pop-up when a friend starts a game you own (set up once: steam key)
  while a game runs, pop-ups wait and sounds stop; you get a recap when you close it

LOOK & MUSIC
  theme         the gallery: arrows try, enter keeps · w Windows accent · r random · e edit a copy
                theme auto day arctic · theme auto night synthwave · theme auto hours 7 19
  music         album art, a visualizer, shuffle (s), repeat (r), up next, artist and album from tags

GETTING AROUND
  start         the Start menu: search apps, games, files and commands (or the ◈ on the strip)
  app <name>    ARCH apps in windows: notes calc music console monitor clock paint
                minimized windows wait as tabs on the bottom strip
  files         keyboard file browser with preview
  win           your open windows (win disc switches to Discord, win close chrome)
  F11           fullscreen the playing video or browser, or ARCH itself
  ⧉ button      make the player or a page a normal window: drag, resize, maximize, snap
  yt size fit|fill|full|window · browse size fit|full|window   (also the size it opens at)

BROWSING
  browse <site or search>   a web browser inside ARCH (★ bookmarks, F11 fullscreen, esc hides it)
                tabs: ctrl+t new · ctrl+w close · ctrl+tab switch · or click the tab strip
  browse use mine   open websites in your everyday browser, inside ARCH, with your logins and bookmarks
  yt            YouTube with thumbnails (needs: yt key)     yt <search> for a quick list
  library       your own videos and music: previews, albums with cover art, favorites
  browse        the home screen: continue playing, recent games and clips, now playing
  video <file>  play a file or a whole folder inside ARCH
                in fullscreen video: space pause, arrows skip/volume, esc exits

EVERYDAY
  focus 25m     closes distracting apps and stops sites in ARCH while you work
                focus block (what's blocked) · focus pomo on (with pomodoro) · focus stop
  ws save homework · ws homework    save and switch whole setups (windows, tabs, commands)
  snap          drag a box on your screen, then copy, save or draw on it · snaps lists them
  clipboard     everything you've copied, searchable, with pins
  agenda        your calendar (calendar add <private iCal link>) with reminders before events
  share <file>  send a file to your phone · the phone remote's "files" button sends files to the PC

PC
  F2            quick settings: Wi-Fi, Bluetooth, volume, brightness, battery (or type quick)
  vol 40        volume · mute · pause · next · prev · np (now playing)
  power         lock / sleep / restart / shut down / sign out
  events        alarms, finished jobs and other notifications
  autostart on  start ARCH when you sign in
  background    apps running without a window, like Steam and Discord by the clock (background steam opens it)
  shell on      make ARCH your whole desktop instead of Windows Explorer, from the next sign-in
                shell off brings Explorer back. If ARCH ever fails to start twice, Explorer comes
                back by itself. Windows keys work as usual there: alt+tab, win (Start), win+arrows or
                drag to an edge to snap, win+d desktop, win+e folders, win+r command line, win+1-9 windows,
                win+s search, win+v clipboard, win+i settings, win+shift+s screenshot. Stuck? Ctrl+Alt+Del → Task Manager → Run new task → explorer.exe

GAMES AND EXTRAS
  games         your game library with cover art: Steam, Epic, GOG, Riot, Xbox, Battle.net, EA, Ubisoft
                favorites, hide, search ( / ), arrows + enter to play · games list for the text version
  play <name>   launch any of them
  steam         overview · steam news/price/watch <game> · steam friends (needs steam key)
  hack          terminal hacking game     hack daily · hack stats
  achievements  badges for things you do
  countdown     count down to dates       news   Hacker News headlines
  discord       the Discord app: your status (automatic or your own), presets, wording, sharing, posting
                discord post <message> · discord post snap · discord preset <name> · discord auto
  remote on     control ARCH from your phone
  sound · boot · icons · toasts     how ARCH sounds, starts and looks
  theme edit    make your own theme with a live preview · theme export/import to share
  access        large text, high contrast, read results aloud
  plugins       your own commands: .py files in the plugins folder (see the example)
  whatsnew      what changed in this version

AUTOMATIC TESTING (optional)
Upload this whole folder to your GitHub repo, including the tests and .github
folders. GitHub then runs ARCH's tests on a fresh Windows PC every time you
upload changes: open the Actions tab on your repo to see a green check (all
good) or a red cross (open it and send the log so it can be fixed).
You can also run them yourself:  python -m unittest discover -s tests -v

UPDATING
  ARCH checks for new versions by itself and installs them the next time it starts.
  update gets a new version right away. update auto off stops the automatic ones.
  Installing a newer setup over the old one also works. Your data is never touched.


FILES
  arch.py            starts ARCH (the code itself is in archlib)
  archlib\           ARCH's code, split by area; each file says what's inside
                     on its first line (commands.py has the command list)
  plugins\           your own commands (example_dice.py shows how)
  tests\             checks ARCH's logic and its Windows parts
  .github\           tells GitHub to run the tests on Windows automatically
  INSTALL.bat        sets everything up (run this)
  START_ARCH.bat     starts ARCH without needing a shortcut
  requirements.txt   Python packages it uses
  BUILD_INSTALLER.bat  makes ARCH-Setup.exe, a release zip and SHA256SUMS (needs Inno Setup)
  installer\          the installer's recipe     tools\  helpers for building
  PUBLISHING.txt     how to put ARCH on GitHub   LICENSE.txt  MIT
  BUILD_EXE.bat      older one-file exe build (python arch.py --combine makes a one-file copy)
  arch.ico           app icon (tools\make_logo.py draws it, and the Discord image)
  arch_discord.png   image for your Discord status
  discord_assets\    icons to upload to your Discord app (see: discord setup)
