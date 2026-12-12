"""ARCH · discord rich presence (talks to the discord app over its local ipc pipe)."""

# ── Discord Rich Presence (talks to the Discord app over its local IPC pipe) ──

class DiscordRPC:
    def __init__(self, client_id):
        self.client_id = str(client_id)
        self.sock = None
        self.pipe = None

    def connect(self):
        if IS_WIN:
            for i in range(10):
                try:
                    self.pipe = open(rf"\\?\pipe\discord-ipc-{i}", "r+b", buffering=0)
                    break
                except OSError:
                    continue
            if not self.pipe:
                raise ConnectionError("Discord isn't running")
        else:
            base = [os.environ.get(k) for k in ("XDG_RUNTIME_DIR", "TMPDIR", "TMP", "TEMP")] + ["/tmp"]
            dirs = []
            for b in filter(None, base):
                dirs += [b, os.path.join(b, "app/com.discordapp.Discord"), os.path.join(b, "snap.discord")]
            for d in dirs:
                for i in range(10):
                    p = os.path.join(d, f"discord-ipc-{i}")
                    if os.path.exists(p):
                        try:
                            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                            s.settimeout(5)
                            s.connect(p)
                            self.sock = s
                            break
                        except OSError:
                            continue
                if self.sock:
                    break
            if not self.sock:
                raise ConnectionError("Discord isn't running")
        self._send(0, {"v": 1, "client_id": self.client_id})
        op, data = self._recv()
        if data.get("evt") != "READY":
            self.close()
            raise ConnectionError(data.get("message") or "Discord refused the connection (check the client ID)")

    def _write(self, b):
        if self.pipe:
            self.pipe.write(b)
        else:
            self.sock.sendall(b)

    def _read(self, n):
        out = b""
        while len(out) < n:
            chunk = self.pipe.read(n - len(out)) if self.pipe else self.sock.recv(n - len(out))
            if not chunk:
                raise ConnectionError("Discord closed the connection")
            out += chunk
        return out

    def _send(self, op, payload):
        import struct
        data = json.dumps(payload).encode()
        self._write(struct.pack("<II", op, len(data)) + data)

    def _recv(self):
        import struct
        op, length = struct.unpack("<II", self._read(8))
        return op, json.loads(self._read(length).decode() or "{}")

    def set_activity(self, activity):
        self._send(1, {"cmd": "SET_ACTIVITY", "args": {"pid": os.getpid(), "activity": activity},
                       "nonce": secrets.token_hex(8)})
        op, data = self._recv()
        if data.get("evt") == "ERROR":
            raise RuntimeError(data.get("data", {}).get("message", "Discord rejected the status"))

    def clear(self):
        self._send(1, {"cmd": "SET_ACTIVITY", "args": {"pid": os.getpid()}, "nonce": secrets.token_hex(8)})

    def close(self):
        for h in (self.pipe, self.sock):
            try:
                if h:
                    h.close()
            except OSError:
                pass
        self.pipe = self.sock = None


# ── Phone remote page ─────────────────────────────────────────────────────────

REMOTE_PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="%BG%">
<title>ARCH remote</title>
<style>
:root{--bg:%BG%;--fg:%FG%;--dim:%DIM%;--err:%ERR%;--info:%INFO%;--bar:%BAR%}
*{box-sizing:border-box}
html,body{margin:0;height:100%;background:var(--bg);color:var(--fg);
  font:15px/1.45 ui-monospace,"Cascadia Mono",Menlo,Consolas,"DejaVu Sans Mono",monospace}
body{display:flex;flex-direction:column;padding:env(safe-area-inset-top) 0 env(safe-area-inset-bottom)}
header{display:flex;justify-content:space-between;align-items:center;padding:10px 16px;background:var(--bar);color:var(--dim);font-size:13px}
header b{color:var(--fg)}
#state.off{color:var(--err)}
#log{flex:1;overflow-y:auto;padding:12px 16px;white-space:pre-wrap;word-break:break-word;font-size:14px}
.dim,.prmt{color:var(--dim)} .err{color:var(--err)} .info{color:var(--info)}
.ai{color:var(--info);font-style:italic} .bold,.big{font-weight:700} .logo{font-size:8px;line-height:1.15}
#keys{display:flex;gap:8px;overflow-x:auto;padding:10px 16px 4px;scrollbar-width:none}
#keys::-webkit-scrollbar{display:none}
#keys button{flex:none;background:none;color:var(--fg);border:1px solid var(--dim);border-radius:2px;padding:8px 13px;font:inherit;font-size:13px}
#keys button:active{background:var(--dim);color:var(--bg)}
form{display:flex;gap:10px;align-items:center;padding:10px 16px 16px}
#ps{color:var(--dim);white-space:nowrap}
input{flex:1;min-width:0;background:none;border:0;border-bottom:1px solid var(--dim);color:var(--fg);font:inherit;font-size:16px;padding:6px 0;outline:none;caret-color:var(--fg)}
input:focus{border-bottom-color:var(--fg)}
#go{background:var(--fg);color:var(--bg);border:0;border-radius:2px;font:inherit;font-weight:700;padding:8px 14px}
#gate{position:fixed;inset:0;background:var(--bg);display:flex;flex-direction:column;align-items:center;justify-content:center;gap:18px;padding:24px}
#gate h1{margin:0;font-size:44px;letter-spacing:.3em;font-weight:700}
#gate p{margin:0;color:var(--dim);text-align:center;max-width:28ch}
#pin{width:9ch;text-align:center;font-size:30px;letter-spacing:.25em;border-bottom:2px solid var(--fg)}
#gerr{color:var(--err);min-height:1.4em}
.hide{display:none!important}
#fbtn{background:none;border:1px solid var(--dim);color:var(--fg);border-radius:2px;font:inherit;font-size:12px;padding:3px 9px;margin-left:10px}
#files{position:fixed;inset:0;background:var(--bg);display:flex;flex-direction:column;padding:calc(env(safe-area-inset-top) + 12px) 16px 16px;gap:14px;overflow-y:auto}
#files h2{margin:6px 0 0;font-size:13px;color:var(--dim);font-weight:400;letter-spacing:.1em}
#files .row{display:flex;justify-content:space-between;gap:10px;padding:10px 0;border-bottom:1px solid var(--bar)}
#files a{color:var(--info);word-break:break-all}
#pick{display:block;text-align:center;border:1px dashed var(--fg);padding:22px 10px;border-radius:2px;cursor:pointer}
#bar{height:6px;background:var(--bar)} #bar i{display:block;height:100%;width:0;background:var(--fg)}
#fclose{align-self:flex-end;background:none;border:1px solid var(--dim);color:var(--fg);font:inherit;padding:6px 12px;border-radius:2px}
button:focus-visible{outline:2px solid var(--info);outline-offset:2px}
</style></head><body>
<header><span><b>◈ ARCH</b> remote<button id="fbtn" type="button">files</button></span><span id="state">connecting…</span></header>
<div id="files" class="hide"><button id="fclose" type="button">done</button>
<h2>SEND TO PC</h2><label id="pick">tap to choose photos or files<input id="up" type="file" multiple class="hide"></label>
<div id="bar"><i></i></div><div id="upmsg" class="dim"></div>
<h2>FROM PC</h2><div id="down" class="dim">nothing shared yet · on the PC: share &lt;file&gt;</div></div>
<div id="log" aria-live="polite"></div>
<div id="keys"></div>
<form id="f" autocomplete="off"><span id="ps">arch~$</span>
<input id="cmd" placeholder="type a command" autocapitalize="off" autocorrect="off" spellcheck="false" enterkeyhint="send">
<button id="go">Run</button></form>
<div id="gate"><h1>ARCH</h1><p>Enter the PIN shown on your PC.</p>
<input id="pin" inputmode="numeric" maxlength="6" autocomplete="one-time-code">
<div id="gerr"></div></div>
<script>
const $=id=>document.getElementById(id);let seq=0,busy=false,keysDone=false;
function add(t,tag){const s=document.createElement('span');if(tag)s.className=tag;s.textContent=t;$('log').appendChild(s)}
async function poll(){if(busy)return;busy=true;try{
 const r=await fetch('/log?since='+seq,{cache:'no-store'});
 if(r.status===401){$('gate').classList.remove('hide');$('state').textContent='locked out';return}
 const d=await r.json();const L=$('log');const atEnd=L.scrollTop+L.clientHeight>=L.scrollHeight-40;
 for(const [s,t,tag] of d.lines){if(s>seq){seq=s;add(t,tag)}}
 while(L.childNodes.length>1500)L.removeChild(L.firstChild);
 if(atEnd)L.scrollTop=L.scrollHeight;
 $('ps').textContent=(d.prompt||d.ps||'arch~$').trim();
 $('state').textContent=d.locked?'PC is locked':'connected';$('state').className='';
 if(!keysDone){keysDone=true;for(const k of d.keys){const b=document.createElement('button');b.textContent=k;b.onclick=()=>send(k);$('keys').appendChild(b)}}
}catch(e){$('state').textContent='offline';$('state').className='off'}finally{busy=false}}
async function send(text){if(!text)return;await fetch('/cmd',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text})});setTimeout(poll,150)}
$('f').onsubmit=e=>{e.preventDefault();const v=$('cmd').value.trim();$('cmd').value='';send(v)};
$('pin').oninput=async()=>{const v=$('pin').value;if(v.length<6)return;
 const r=await fetch('/auth',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({pin:v})});
 $('pin').value='';if(r.ok){$('gate').classList.add('hide');$('gerr').textContent='';seq=0;$('log').textContent='';poll()}
 else $('gerr').textContent=r.status===429?'Too many tries. Wait a minute.':'Wrong PIN.'};
fetch('/log?since=0').then(r=>{if(r.ok){$('gate').classList.add('hide')}else $('pin').focus()});
setInterval(poll,700);
const fmt=b=>b>1e9?(b/1e9).toFixed(1)+' GB':b>1e6?(b/1e6).toFixed(1)+' MB':Math.max(1,b/1e3|0)+' KB';
async function loadFiles(){try{const d=await (await fetch('/files',{cache:'no-store'})).json();
 $('down').innerHTML=d.files.length?'':'nothing shared yet · on the PC: share &lt;file&gt;';
 for(const f of d.files){const r=document.createElement('div');r.className='row';
  const a=document.createElement('a');a.href='/file?id='+f.id;a.download=f.name;a.textContent=f.name;
  const s=document.createElement('span');s.className='dim';s.textContent=fmt(f.size);r.append(a,s);$('down').appendChild(r)}}catch(e){}}
$('fbtn').onclick=()=>{$('files').classList.remove('hide');loadFiles()};$('fclose').onclick=()=>$('files').classList.add('hide');
$('up').onchange=async()=>{const fs=[...$('up').files];let done=0;
 for(const f of fs){await new Promise(res=>{const x=new XMLHttpRequest();x.open('POST','/upload');
  x.setRequestHeader('X-Filename',encodeURIComponent(f.name));
  x.upload.onprogress=e=>{if(e.lengthComputable)$('bar').firstChild.style.width=(100*e.loaded/e.total)+'%'};
  x.onload=()=>{done+=x.status===200?1:0;$('upmsg').textContent=x.status===200?`sent ${done} of ${fs.length}`:`couldn't send ${f.name}`;res()};
  x.onerror=()=>{$('upmsg').textContent=`couldn't send ${f.name}`;res()};x.send(f)})}
 $('bar').firstChild.style.width='0';$('up').value=''};
</script></body></html>"""


def version_tuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v))[:4])


def lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return "127.0.0.1"


TIDY_GROUPS = {
    "Images": {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".svg", ".heic", ".ico", ".tif", ".tiff", ".avif"},
    "Videos": {".mp4", ".mkv", ".mov", ".avi", ".webm", ".wmv", ".m4v"},
    "Audio": {".mp3", ".wav", ".flac", ".m4a", ".ogg", ".aac", ".wma", ".opus"},
    "Documents": {".pdf", ".doc", ".docx", ".txt", ".md", ".rtf", ".odt", ".ppt", ".pptx", ".xls", ".xlsx",
                  ".csv", ".epub", ".pages", ".key", ".numbers"},
    "Archives": {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz", ".iso"},
    "Installers": {".exe", ".msi", ".msix", ".appx", ".appxbundle", ".dmg", ".pkg", ".deb", ".rpm", ".apk"},
    "Code": {".py", ".js", ".ts", ".html", ".css", ".json", ".java", ".c", ".cpp", ".cs", ".go", ".rs",
             ".sh", ".bat", ".ps1", ".ipynb", ".xml", ".yml", ".yaml", ".sql"},
    "Fonts": {".ttf", ".otf", ".woff", ".woff2"},
    "Torrents": {".torrent"},
}
TIDY_SKIP = {".crdownload", ".part", ".tmp", ".partial", ".download", ".opdownload", ".ini"}


def unique_path(path):
    if not os.path.exists(path):
        return path
    stem, ext = os.path.splitext(path)
    i = 1
    while os.path.exists(f"{stem} ({i}){ext}"):
        i += 1
    return f"{stem} ({i}){ext}"


def user_folders():
    home = os.path.expanduser("~")
    names = ["Desktop", "Documents", "Downloads", "Pictures", "Music", "Videos"]
    out = [os.path.join(home, n) for n in names]
    for od in glob.glob(os.path.join(home, "OneDrive*")):
        out += [od] + [os.path.join(od, n) for n in ("Desktop", "Documents", "Pictures")]
    seen, res = set(), []
    for p in out:
        rp = os.path.realpath(p)
        if os.path.isdir(p) and rp not in seen:
            seen.add(rp)
            res.append(p)
    return res


def downloads_dir():
    if IS_WIN:
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders") as k:
                return winreg.QueryValueEx(k, "{374DE290-123F-4565-9164-39C4925E467B}")[0]
        except OSError:
            pass
    return os.path.join(os.path.expanduser("~"), "Downloads")
