"""ARCH · steam library."""

# ── Steam library ─────────────────────────────────────────────────────────────

def parse_vdf(text):
    """Valve KeyValues text (libraryfolders.vdf, *.acf, localconfig.vdf) -> nested dicts."""
    root, stack, key = {}, [], None
    cur = root
    for quoted, brace in re.findall(r'"((?:\\.|[^"\\])*)"|([{}])', text):
        if brace == "{":
            new = {}
            cur[key if key is not None else ""] = new
            stack.append(cur)
            cur, key = new, None
        elif brace == "}":
            cur, key = (stack.pop() if stack else root), None
        else:
            s = quoted.replace('\\"', '"').replace("\\\\", "\\")
            if key is None:
                key = s
            else:
                cur[key] = s
                key = None
    return root


def vget(d, *path):
    """Case-insensitive nested lookup (Steam isn't consistent about key case)."""
    for p in path:
        if not isinstance(d, dict):
            return None
        lower = p.lower()
        d = next((v for k, v in d.items() if k.lower() == lower), None)
    return d


STEAM_SKIP_APPS = {"228980", "1070560", "1391110", "1628350", "1826330", "1493710", "2180100", "961940"}


def steam_root():
    cands = []
    if IS_WIN:
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
                cands.append(winreg.QueryValueEx(k, "SteamPath")[0])
        except (OSError, ImportError):
            pass
        cands += [os.path.expandvars(r"%ProgramFiles(x86)%\Steam"), os.path.expandvars(r"%ProgramFiles%\Steam")]
    elif IS_MAC:
        cands.append(os.path.expanduser("~/Library/Application Support/Steam"))
    else:
        cands += [os.path.expanduser("~/.steam/steam"), os.path.expanduser("~/.local/share/Steam")]
    for c in cands:
        if c and os.path.isdir(os.path.join(c, "steamapps")):
            return os.path.normpath(c)
    return None


def scan_steam():
    """Returns {"root", "games": [...], "steamid", "persona"} or None if Steam isn't installed."""
    root = steam_root()
    if not root:
        return None
    libs = [root]
    try:
        with open(os.path.join(root, "steamapps", "libraryfolders.vdf"), encoding="utf-8", errors="replace") as f:
            lf = vget(parse_vdf(f.read()), "libraryfolders") or {}
        for k, v in lf.items():
            path = v.get("path") if isinstance(v, dict) else (v if k.isdigit() else None)
            if path and os.path.isdir(path) and os.path.normpath(path) not in libs:
                libs.append(os.path.normpath(path))
    except OSError:
        pass
    games = {}
    for lib in libs:
        for acf in glob.glob(os.path.join(lib, "steamapps", "appmanifest_*.acf")):
            try:
                with open(acf, encoding="utf-8", errors="replace") as f:
                    st = vget(parse_vdf(f.read()), "AppState") or {}
            except OSError:
                continue
            appid, name = str(st.get("appid", "")), st.get("name", "")
            if not appid or not name or appid in STEAM_SKIP_APPS or re.search(r"redistributable|steamworks common|proton|steam linux runtime", name, re.I):
                continue
            games[appid] = {"appid": appid, "name": name, "size": int(st.get("SizeOnDisk", 0) or 0),
                            "last": 0, "minutes": 0, "lib": lib, "installdir": st.get("installdir", "")}
    # account, plus playtime/last played from that account's localconfig.vdf
    steamid, persona = None, None
    try:
        with open(os.path.join(root, "config", "loginusers.vdf"), encoding="utf-8", errors="replace") as f:
            users = vget(parse_vdf(f.read()), "users") or {}
        best = None
        for sid, u in users.items():
            if isinstance(u, dict) and (best is None or u.get("MostRecent") == "1" or u.get("mostrecent") == "1"):
                best = (sid, u)
        if best:
            steamid, persona = best[0], best[1].get("PersonaName")
    except OSError:
        pass
    if steamid and steamid.isdigit():
        acct = str(int(steamid) - 76561197960265728)
        lc = os.path.join(root, "userdata", acct, "config", "localconfig.vdf")
        try:
            with open(lc, encoding="utf-8", errors="replace") as f:
                apps = vget(parse_vdf(f.read()), "UserLocalConfigStore", "Software", "Valve", "Steam", "apps") or {}
            for appid, info in apps.items():
                if appid in games and isinstance(info, dict):
                    games[appid]["last"] = int(info.get("LastPlayed", 0) or 0)
                    games[appid]["minutes"] = int(info.get("Playtime", 0) or 0)
        except (OSError, ValueError):
            pass
    ordered = sorted(games.values(), key=lambda g: (-g["last"], g["name"].lower()))
    return {"root": root, "games": ordered, "steamid": steamid, "persona": persona}


def ago(ts):
    if not ts:
        return "never"
    secs = time.time() - ts
    if secs < 3600:
        return "just now"
    days = secs / 86400
    if days < 1:
        return "today"
    if days < 2:
        return "yesterday"
    if days < 30:
        return f"{int(days)} days ago"
    if days < 365:
        return f"{int(days / 30)} month{'s' if days >= 60 else ''} ago"
    return f"{int(days / 365)} year{'s' if days >= 730 else ''} ago"


# ── YouTube ───────────────────────────────────────────────────────────────────

def iso_duration(s):
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", s or "")
    if not m:
        return ""
    d, h, mi, se = (int(x or 0) for x in m.groups())
    total = d * 86400 + h * 3600 + mi * 60 + se
    return fmt_secs(total) if total else ""


def short_count(n):
    try:
        n = int(n)
    except (TypeError, ValueError):
        return ""
    for div, suf in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if n >= div:
            v = n / div
            return f"{v:.1f}{suf}".replace(".0", "") if v < 10 else f"{int(v)}{suf}"
    return str(n)


PLAYER_PAGE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>%TITLE%</title>
<style>
:root{--bg:%BG%;--fg:%FG%;--dim:%DIM%;--bar:%BAR%}
html,body{margin:0;height:100%;background:var(--bg);color:var(--fg);overflow:hidden;
  font:14px/1.4 "Cascadia Mono",Consolas,"DejaVu Sans Mono",monospace}
body{display:flex;flex-direction:column;border:1px solid var(--dim);box-sizing:border-box}
header{display:flex;gap:10px;align-items:center;padding:7px 10px;background:var(--bar);user-select:none}
#t{flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#c{color:var(--dim);white-space:nowrap;max-width:30%;overflow:hidden;text-overflow:ellipsis}
button{background:none;border:1px solid var(--dim);color:var(--fg);font:inherit;padding:1px 9px;cursor:pointer;border-radius:2px}
button:hover,button:focus-visible{background:var(--fg);color:var(--bg);outline:none}
main{flex:1;position:relative;background:#000}
main>*{position:absolute;inset:0;width:100%;height:100%;border:0}
video,audio{background:#000;outline:none}
.aud{background:var(--bg);overflow:hidden}
.aud .bgart{position:absolute;inset:-40px;background:center/cover no-repeat;filter:blur(40px) brightness(.45) saturate(1.3);opacity:0;transition:opacity .6s}
.aud .bgart.on{opacity:1}
.aud .ain{position:absolute;inset:0;display:flex;gap:4vw;align-items:center;padding:4vh 5vw;box-sizing:border-box}
.aud .cover{flex:0 0 auto;width:min(38vw,62vh);aspect-ratio:1;border-radius:6px;overflow:hidden;background:var(--bar);position:relative;
 box-shadow:0 18px 60px rgba(0,0,0,.6),0 0 0 1px color-mix(in srgb,var(--dim) 40%,transparent);display:grid;place-items:center}
.aud .cover img{width:100%;height:100%;object-fit:cover;display:none}.aud .cover span{font-size:min(14vw,22vh);color:var(--fg);opacity:.8}
.aud .cover.spin span{animation:pulse 1.6s ease-in-out infinite}@keyframes pulse{50%{transform:scale(1.08);opacity:1}}
.aud .side{flex:1;min-width:0;display:flex;flex-direction:column;gap:1.4vh}
.aud .k{color:var(--dim);font-size:11px;letter-spacing:.2em;text-transform:uppercase}
.aud h1{margin:0;font-size:clamp(20px,3.4vw,40px);line-height:1.15;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.aud .by{color:var(--dim);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.aud canvas{position:static;width:100%;height:clamp(40px,11vh,110px)}
.aud .seek{display:flex;align-items:center;gap:10px;font-size:12px;color:var(--dim);font-variant-numeric:tabular-nums}
.aud .sb{flex:1;height:6px;background:color-mix(in srgb,var(--dim) 35%,transparent);border-radius:3px;cursor:pointer;position:relative}
.aud .sb i{position:absolute;left:0;top:0;bottom:0;background:var(--fg);border-radius:3px;box-shadow:0 0 10px var(--fg)}
.aud .ctl{display:flex;align-items:center;gap:10px}
.aud .ctl button{border:0;font-size:20px;padding:4px 10px;color:var(--fg);background:none;opacity:.85}
.aud .ctl button:hover{background:none;color:var(--fg);opacity:1;transform:scale(1.1)}
.aud .ctl button.on{color:var(--fg);opacity:1;text-shadow:0 0 10px var(--fg)}.aud .ctl button.off{opacity:.35}
.aud .ctl .big{width:54px;height:54px;border-radius:50%;background:var(--fg);color:var(--bg);font-size:22px;opacity:1}
.aud .ctl .big:hover{background:var(--fg);color:var(--bg)}
.aud .ctl input{width:110px;margin-left:auto;accent-color:var(--fg)}
.aud .up{margin-top:.6vh;min-height:0;overflow:hidden}.aud .up ol{list-style:none;margin:6px 0 0;padding:0}
.aud .up li{padding:4px 8px;border-radius:3px;cursor:pointer;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-size:13px}
.aud .up li:hover{background:color-mix(in srgb,var(--fg) 15%,transparent)}.aud .up li small{color:var(--dim);margin-left:8px}
.aud .up li b{color:var(--dim);font-weight:400;margin-right:8px}
@media(max-height:420px){.aud .up{display:none}}@media(max-width:620px){.aud .cover{display:none}}
footer{display:flex;justify-content:space-between;padding:4px 10px;color:var(--dim);font-size:12px;background:var(--bar)}
body.full{border:0} body.full header, body.full footer{display:none}
#xfs{position:fixed;top:14px;right:14px;z-index:9;display:none;background:rgba(0,0,0,.65);color:#fff;border:1px solid #888;
 font:inherit;font-size:13px;padding:6px 12px;cursor:pointer;border-radius:3px}
body.full.mouse #xfs{display:block}
</style></head><body>
<header><span>▶</span><span id="t">loading…</span><span id="c"></span>
<button id="p" title="previous">◀</button><button id="n" title="next">▶▶</button><button id="wn" title="window / back to its spot">⧉</button><button id="fs" title="fullscreen (F11)">⛶</button><button id="x" title="close">✕</button></header>
<button id="xfs">✕ exit fullscreen</button>
<main id="m"></main>
<footer><span id="pos"></span><span>⛶ or F11 fullscreen · esc closes · yt pause / yt seek 1:30 in ARCH</span></footer>
<script>
const $=id=>document.getElementById(id);let cur=null,yt=null,media=null,apiReady=false,lastCmd=0,ended=false,full=false,mt=0;
function setFull(on){fetch('/full?on='+(on===undefined?'t':(on?1:0))).catch(()=>0)}
document.addEventListener('fullscreenchange',()=>{          // the video's own fullscreen button: take the whole screen too
 if(document.fullscreenElement&&!full)setFull(1);
 else if(!document.fullscreenElement&&full)setFull(0)});
document.addEventListener('mousemove',()=>{document.body.classList.add('mouse');clearTimeout(mt);
 mt=setTimeout(()=>document.body.classList.remove('mouse'),2000)});
window.onYouTubeIframeAPIReady=()=>{apiReady=true;if(cur&&cur.kind==='yt'&&!yt)load(cur)};
(()=>{const s=document.createElement('script');s.src='https://www.youtube.com/iframe_api';document.head.appendChild(s)})();
function done(){if(!ended){ended=true;fetch('/ended').catch(()=>0)}}
function load(d){
 ended=false;yt=null;media=null;const m=$('m');m.innerHTML='';
 if(d.kind==='local'){
  if(d.audio){m.innerHTML=AUD;media=$('a');audioView(d)}
  else{m.innerHTML='<video id="a" controls autoplay></video>';media=$('a')}
  media.src='/media?v='+encodeURIComponent(d.id);media.onended=done;media.play().catch(()=>0);
 }else if(apiReady){
  m.innerHTML='<div id="y"></div>';
  yt=new YT.Player('y',{host:'https://www.youtube-nocookie.com',videoId:d.id,
   playerVars:{autoplay:1,rel:0,modestbranding:1,playsinline:1},
   events:{onStateChange:e=>{if(e.data===0)done()}}});
 }else{
  m.innerHTML='<iframe allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen referrerpolicy="strict-origin-when-cross-origin" src="https://www.youtube-nocookie.com/embed/'+encodeURIComponent(d.id)+'?autoplay=1&rel=0&modestbranding=1&playsinline=1"></iframe>';
 }
}
const AUD=`<div class="aud"><div class="bgart" id="bgart"></div><div class="ain"><div class="cover" id="cov"><img id="covimg" alt=""><span>♪</span></div>
<div class="side"><span class="k" id="ak">now playing</span><h1 id="at"></h1><div class="by" id="aa"></div><canvas id="viz"></canvas>
<div class="seek"><span id="tc">0:00</span><div class="sb" id="sb"><i id="sf"></i></div><span id="td">0:00</span></div>
<div class="ctl"><button id="shf" title="shuffle (s)">⤮</button><button id="bp" title="previous (p)">⏮</button><button id="bpp" class="big" title="play / pause (space)">⏸</button>
<button id="bn" title="next (n)">⏭</button><button id="rep" title="repeat (r)">↻</button><input type="range" id="vol" min="0" max="100" value="100" title="volume (↑↓)"></div>
<div class="up" id="upw"><span class="k">up next</span><ol id="up"></ol></div></div></div><audio id="a" autoplay></audio></div>`;
let actx=null,an=null,vizOn=false,mode={};
const fmt=s=>{s=Math.max(0,Math.floor(s||0));return Math.floor(s/60)+':'+String(s%60).padStart(2,'0')};
function audioView(d){const t=d.tags||{};$('at').textContent=t.title||d.title.replace(/\.[^.]+$/,'');
 $('aa').textContent=[t.artist||'',t.album||d.channel].filter(Boolean).join(' · ');
 const img=$('covimg'),bg=$('bgart');img.style.display='none';bg.classList.remove('on');$('cov').classList.add('spin');
 if(d.art){img.onload=()=>{img.style.display='block';$('cov').classList.remove('spin');bg.style.backgroundImage=`url("/cover?${d.id}")`;bg.classList.add('on')};
  img.src='/cover?'+d.id}
 const a=media;a.ontimeupdate=()=>{$('tc').textContent=fmt(a.currentTime);$('td').textContent=fmt(a.duration);
  $('sf').style.width=(a.duration?a.currentTime/a.duration*100:0)+'%'};
 a.onplay=a.onpause=()=>{$('bpp').textContent=a.paused?'▶':'⏸';$('cov').classList.toggle('spin',!a.paused&&$('covimg').style.display==='none')};
 $('sb').onclick=e=>{const r=$('sb').getBoundingClientRect();if(a.duration)a.currentTime=(e.clientX-r.left)/r.width*a.duration};
 $('bpp').onclick=()=>{wake();a.paused?a.play():a.pause()};$('bp').onclick=()=>fetch('/prev');$('bn').onclick=()=>fetch('/next');
 $('shf').onclick=()=>fetch('/mode?shuffle='+(mode.shuffle?0:1));
 $('rep').onclick=()=>fetch('/mode?repeat='+({off:'all',all:'one',one:'off'})[mode.repeat||'off']);
 $('vol').value=Math.round(a.volume*100);$('vol').oninput=e=>a.volume=e.target.value/100;
 $('up').onclick=e=>{const li=e.target.closest('li');if(li)fetch('/jump?n='+li.dataset.n)};
 meta(d);wake();requestAnimationFrame(draw)}
function meta(d){if(!$('shf'))return;mode={shuffle:d.shuffle,repeat:d.repeat};
 $('shf').className=d.shuffle?'on':'off';$('rep').className=d.repeat==='off'?'off':'on';$('rep').textContent=d.repeat==='one'?'↻¹':'↻';
 const up=d.upnext||[];$('upw').style.display=up.length?'':'none';
 const h=up.slice(0,5).map((x,i)=>`<li data-n="${i}"><b>${i+1}</b>${esc(x.title)}${x.artist?`<small>${esc(x.artist)}</small>`:''}</li>`).join('');
 if($('up').innerHTML!==h)$('up').innerHTML=h}
const esc=s=>String(s||'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
async function wake(){if(!media||media.tagName!=='AUDIO'||media._src)return;   // a real visualizer, only once audio is allowed
 try{actx=actx||new AudioContext();if(actx.state!=='running')await actx.resume();if(actx.state!=='running')return;
  const src=actx.createMediaElementSource(media);an=actx.createAnalyser();an.fftSize=128;src.connect(an);an.connect(actx.destination);media._src=1;vizOn=true}
 catch(e){vizOn=false}}
document.addEventListener('click',()=>wake());
function draw(){const c=$('viz');if(!c||!media)return;const w=c.clientWidth,h=c.clientHeight;if(c.width!==w)c.width=w;if(c.height!==h)c.height=h;
 const g=c.getContext('2d');g.clearRect(0,0,w,h);const n=Math.max(16,Math.min(64,Math.floor(w/9))),bw=w/n;
 const fg=getComputedStyle(document.documentElement).getPropertyValue('--fg').trim();g.fillStyle=fg;g.shadowColor=fg;g.shadowBlur=8;
 let data=null;if(vizOn&&an&&media._src){data=new Uint8Array(an.frequencyBinCount);an.getByteFrequencyData(data)}
 const t=performance.now()/1000;
 for(let i=0;i<n;i++){let v;if(data)v=data[Math.floor(i/n*data.length*.8)]/255;
  else v=media.paused?.04:(.25+.35*Math.abs(Math.sin(t*2.1+i*.55))*Math.abs(Math.cos(t*1.3+i*.21)));
  const bh=Math.max(2,v*h);g.globalAlpha=.55+v*.45;g.fillRect(i*bw+1,h-bh,bw-3,bh)}
 g.globalAlpha=1;requestAnimationFrame(draw)}
document.addEventListener('keydown',e=>{if(!media||media.tagName!=='AUDIO'||e.target.tagName==='INPUT')return;
 if(e.key===' '){e.preventDefault();wake();media.paused?media.play():media.pause()}
 else if(e.key==='ArrowRight')media.currentTime+=5;else if(e.key==='ArrowLeft')media.currentTime-=5;
 else if(e.key==='ArrowUp'){e.preventDefault();media.volume=Math.min(1,media.volume+.1);$('vol').value=media.volume*100}
 else if(e.key==='ArrowDown'){e.preventDefault();media.volume=Math.max(0,media.volume-.1);$('vol').value=media.volume*100}
 else if(e.key==='n')fetch('/next');else if(e.key==='p')fetch('/prev');else if(e.key==='s')$('shf').click();else if(e.key==='r')$('rep').click()});
function act(c){
 const p=yt&&yt.getPlayerState?yt:null;
 if(c.op==='pause'){p?p.pauseVideo():media&&media.pause()}
 else if(c.op==='play'){p?p.playVideo():media&&media.play()}
 else if(c.op==='toggle'){if(p){p.getPlayerState()===1?p.pauseVideo():p.playVideo()}else if(media){media.paused?media.play():media.pause()}}
 else if(c.op==='seek'){p?p.seekTo(c.arg,true):media&&(media.currentTime=c.arg)}
 else if(c.op==='vol'){p?p.setVolume(c.arg):media&&(media.volume=c.arg/100)}
 else if(c.op==='skip'){if(p){p.seekTo(Math.max(0,(p.getCurrentTime()||0)+c.arg),true)}else if(media){media.currentTime=Math.max(0,media.currentTime+c.arg)}}
}
function report(){let t=0,d=0,pz=1;
 if(yt&&yt.getCurrentTime){t=yt.getCurrentTime()||0;d=yt.getDuration()||0;pz=yt.getPlayerState()===1?0:1}
 else if(media){t=media.currentTime||0;d=media.duration||0;pz=media.paused?1:0}
 fetch('/time?t='+t.toFixed(1)+'&d='+(isFinite(d)?d.toFixed(1):0)+'&p='+pz).catch(()=>0)}
async function poll(){try{const d=await (await fetch('/state',{cache:'no-store'})).json();
 if(d.closed){bye();return}
 if(!cur||d.id!==cur.id){cur=d;load(d);$('t').textContent=(d.tags&&d.tags.title)||d.title;$('c').textContent=(d.tags&&d.tags.artist)||d.channel}
 else if(d.audio)meta(d);
 $('pos').textContent=d.pos||'';
 if(!!d.full!==full){full=!!d.full;document.body.classList.toggle('full',full);
  if(!full&&document.fullscreenElement)document.exitFullscreen().catch(()=>0)}
 if(d.cmd&&d.cmd.n>lastCmd){lastCmd=d.cmd.n;act(d.cmd)}}catch(e){}}
function bye(){fetch('/close').catch(()=>0).finally(()=>{if(window.pywebview&&window.pywebview.api){window.pywebview.api.close()}else{window.close()}})}
$('x').onclick=bye;$('n').onclick=()=>fetch('/next').then(poll);$('p').onclick=()=>fetch('/prev').then(poll);
document.addEventListener('keydown',e=>{
 if(e.key==='Escape'){full?setFull(0):bye()}
 else if(e.key==='F11'||e.key==='f'){e.preventDefault();setFull()}
 else if(e.key===' '&&media&&media.tagName!=='AUDIO'){e.preventDefault();act({op:'toggle'})}});
$('fs').onclick=()=>setFull();$('wn').onclick=()=>fetch('/layout').catch(()=>0);$('xfs').onclick=()=>setFull(0);
document.addEventListener('dblclick',e=>{if(e.target===media)return;setFull()});
poll();setInterval(poll,500);setInterval(report,1000);
</script></body></html>"""


def run_player_window(argv):
    """Child process: a frameless pywebview window showing ARCH's player page. ARCH positions it."""
    url, title, bg = argv[0], argv[1], argv[2]
    os.environ.setdefault("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", "--autoplay-policy=no-user-gesture-required --renderer-process-limit=2 --disable-background-networking --disable-component-update --disable-extensions --disable-sync")
    import webview
    holder = {}

    class Api:
        def close(self):
            holder["win"].destroy()
    holder["win"] = webview.create_window(title, url, width=960, height=600, frameless=True, on_top=True,
                                          background_color=bg, js_api=Api())
    webview.start(private_mode=True)


def run_browser_window(argv):
    """Child process: ARCH's browser. Each tab is its own frameless window in this one process.
    ARCH sends `new <tab> <url>`, `go <tab> <url>`, `back <tab>`, `forward <tab>`, `reload <tab>`,
    `close <tab>` and `quit` on stdin, and reads {"tab", "url", "title"} or {"tab", "closed"} from stdout."""
    url, title, bg, storage = argv[0], argv[1], argv[2], argv[3]
    os.environ.setdefault("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS",
                          "--autoplay-policy=no-user-gesture-required --disable-component-update --disable-sync")
    import webview
    wins = {}
    lock = threading.Lock()

    def say(obj):
        try:
            sys.stdout.write(json.dumps(obj) + "\n")
            sys.stdout.flush()
        except Exception:
            pass

    def make(tid, u):
        w = webview.create_window(f"{title}-{tid}", u, width=1000, height=640, frameless=True, background_color=bg)
        with lock:
            wins[tid] = w
        try:
            w.events.closed += lambda *a, t=tid: (wins.pop(t, None), say({"tab": t, "closed": True}))
        except Exception:
            pass
        return w
    make("1", url)

    def io():
        def watch():
            last = {}
            while True:
                with lock:
                    items = list(wins.items())
                for tid, w in items:
                    try:
                        u = w.get_current_url()
                        t = w.evaluate_js("document.title")
                    except Exception:
                        continue
                    if u and last.get(tid) != (u, t):
                        last[tid] = (u, t)
                        say({"tab": tid, "url": u, "title": t or ""})
                time.sleep(0.5)
        threading.Thread(target=watch, daemon=True).start()
        for line in sys.stdin:
            parts = line.strip().split(" ", 2)
            cmd, tid, arg = (parts + ["", ""])[:3]
            if cmd == "quit":
                break
            try:
                if cmd == "new":
                    make(tid, arg)
                    continue
                w = wins.get(tid)
                if not w:
                    continue
                if cmd == "go":
                    w.load_url(arg)
                elif cmd == "back":
                    w.evaluate_js("history.back()")
                elif cmd == "forward":
                    w.evaluate_js("history.forward()")
                elif cmd == "reload":
                    w.evaluate_js("location.reload()")
                elif cmd == "close":
                    wins.pop(tid, None)
                    w.destroy()
            except Exception:
                pass
        for w in list(wins.values()):                  # stdin closed or quit: ARCH is done with us
            try:
                w.destroy()
            except Exception:
                pass
    webview.start(io, private_mode=False, storage_path=storage)


def to_address(text, engine="https://duckduckgo.com/?q={q}"):
    """What the address bar should load: a URL, a domain, or a web search."""
    t = text.strip()
    if not t:
        return None
    if re.match(r"^(https?|file)://", t, re.I) or t.startswith("http://127.0.0.1"):
        return t
    if re.fullmatch(r"(localhost|\d{1,3}(\.\d{1,3}){3})(:\d+)?(/\S*)?", t):
        return "http://" + t
    if looks_like_url(t):
        return "https://" + t
    return engine.replace("{q}", urllib.parse.quote_plus(t))


WEB_CSS = """
:root{--bg:%BG%;--fg:%FG%;--dim:%DIM%;--info:%INFO%;--bar:%BAR%;--err:%ERR%}
*{box-sizing:border-box}
html,body{margin:0;min-height:100%;background:var(--bg);color:var(--fg);
 font:15px/1.5 "Cascadia Mono",Consolas,"DejaVu Sans Mono",monospace}
body{padding:28px 34px 60px}
a{color:var(--info)}
h1{font-size:30px;margin:0 0 4px;font-weight:600;letter-spacing:.02em}
.sub{color:var(--dim);margin:0 0 22px}
.bar{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin:0 0 22px}
input[type=search]{flex:1;min-width:220px;background:var(--bar);color:var(--fg);border:1px solid var(--dim);
 padding:10px 12px;font:inherit;outline:none;border-radius:2px}
input[type=search]:focus{border-color:var(--fg)}
button,.tab{background:none;color:var(--fg);border:1px solid var(--dim);padding:8px 14px;font:inherit;cursor:pointer;border-radius:2px}
button:hover,.tab.on,button:focus-visible{background:var(--fg);color:var(--bg);outline:none}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:20px}
.card{background:var(--bar);border:1px solid transparent;cursor:pointer;display:flex;flex-direction:column;border-radius:2px}
.card:hover,.card:focus-visible{border-color:var(--fg);outline:none}
.thumb{position:relative;aspect-ratio:16/9;background:#000;overflow:hidden}
.thumb img,.thumb video{width:100%;height:100%;object-fit:cover;display:block}
.thumb .art{position:absolute;inset:0;display:grid;place-items:center;font-size:52px;color:var(--fg)}
.dur{position:absolute;right:6px;bottom:6px;background:rgba(0,0,0,.8);color:#fff;font-size:12px;padding:1px 5px}
.meta{padding:10px 12px 12px;display:flex;flex-direction:column;gap:4px}
.t{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.m{color:var(--dim);font-size:13px}
.acts{display:flex;gap:8px;margin-top:6px}
.acts button{padding:3px 9px;font-size:12px}
.note{color:var(--dim);max-width:70ch}
.err{color:var(--err)}
.folder{margin:26px 0 10px;color:var(--dim);font-size:13px;display:flex;gap:12px;align-items:center}
.folder button{padding:2px 9px;font-size:12px}
"""


YT_PAGE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>YouTube · ARCH</title><style>%CSS%</style></head><body>
<h1>YouTube</h1><p class="sub" id="sub">trending right now</p>
<form class="bar" id="f"><input type="search" id="q" placeholder="search YouTube" autofocus>
<button type="button" id="music">music</button><button type="button" id="trend">trending</button></form>
<div id="msg" class="note"></div><div class="grid" id="g"></div>
<script>
const K='%TOKEN%';const $=id=>document.getElementById(id);let music=false;
const esc=s=>String(s||'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
async function load(q,trending){
 $('g').innerHTML='';$('msg').textContent='loading…';
 $('sub').textContent=trending?(music?'trending music':'trending right now'):(music?'music: ':'results: ')+q;
 try{const r=await fetch(`/api/yt?k=${K}&q=${encodeURIComponent(q||'')}&music=${music?1:0}&trending=${trending?1:0}`);
  const d=await r.json();
  if(d.error){$('msg').innerHTML=`<span class="err">${esc(d.error)}</span>`;return}
  $('msg').textContent='';
  $('g').innerHTML=d.items.map((v,i)=>`<div class="card" tabindex="0" data-i="${i}">
   <div class="thumb"><img loading="lazy" src="${esc(v.thumb)}" alt=""><span class="dur">${esc(v.dur)}</span></div>
   <div class="meta"><span class="t">${esc(v.title)}</span><span class="m">${esc(v.channel)}${v.views?' · '+esc(v.views)+' views':''}${v.age?' · '+esc(v.age):''}</span>
   <div class="acts"><button data-a="play" data-i="${i}">▶ play</button><button data-a="queue" data-i="${i}">+ queue</button>
   ${v.embed?'':'<span class="m">opens in browser</span>'}</div></div></div>`).join('')||'<p class="note">nothing found</p>';
 }catch(e){$('msg').innerHTML='<span class="err">ARCH isn\'t answering.</span>'}}
function act(a,i){fetch(`/api/yt_${a}?k=${K}&i=${i}`)}
$('g').addEventListener('click',e=>{const b=e.target.closest('button');const c=e.target.closest('.card');
 if(b){e.stopPropagation();act(b.dataset.a,b.dataset.i)}else if(c)act('play',c.dataset.i)});
$('g').addEventListener('keydown',e=>{const c=e.target.closest('.card');if(c&&e.key==='Enter')act('play',c.dataset.i)});
$('f').addEventListener('submit',e=>{e.preventDefault();if($('q').value.trim())load($('q').value.trim(),false)});
$('music').onclick=()=>{music=!music;$('music').classList.toggle('tab',true);$('music').classList.toggle('on',music);
 $('q').value.trim()?load($('q').value.trim(),false):load('',true)};
$('trend').onclick=()=>{$('q').value='';load('',true)};
const start=new URLSearchParams(location.search).get('q');start?($('q').value=start,load(start,false)):load('',true);
</script></body></html>"""



def serve_file(h, fp):
    """Streams a file over HTTP with byte ranges (so videos can seek)."""
    import mimetypes
    try:
        size = os.path.getsize(fp)
        f = open(fp, "rb")
    except OSError:
        h.send_response(404)
        h.end_headers()
        return
    with f:
        start, end = 0, size - 1
        m = re.match(r"bytes=(\d*)-(\d*)", h.headers.get("Range", ""))
        if m:
            if m.group(1):
                start = int(m.group(1))
                end = int(m.group(2)) if m.group(2) else size - 1
            elif m.group(2):
                start = max(0, size - int(m.group(2)))
            end = min(end, size - 1)
            if start > end:
                h.send_response(416)
                h.send_header("Content-Range", f"bytes */{size}")
                h.end_headers()
                return
            h.send_response(206)
            h.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        else:
            h.send_response(200)
        h.send_header("Content-Type", mimetypes.guess_type(fp)[0] or "application/octet-stream")
        h.send_header("Accept-Ranges", "bytes")
        h.send_header("Content-Length", str(end - start + 1))
        h.end_headers()
        f.seek(start)
        left = end - start + 1
        try:
            while left > 0:
                chunk = f.read(min(262144, left))
                if not chunk:
                    break
                h.wfile.write(chunk)
                left -= len(chunk)
        except (ConnectionError, OSError):
            pass


def windows_of_pid(pid):
    """Windows only: the first visible titled top-level window belonging to a process."""
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    found = []

    def cb(h, _):
        p = wintypes.DWORD()
        u.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value == pid and u.IsWindowVisible(h) and u.GetWindowTextLengthW(h):
            found.append(h)
            return False
        return True
    u.EnumWindows(ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(cb), 0)
    return found[0] if found else None


def find_window(prefix):
    """Windows only: first top-level window whose title starts with prefix."""
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    found = []
    proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(hwnd, _):
        n = user32.GetWindowTextLengthW(hwnd)
        if n:
            buf = ctypes.create_unicode_buffer(n + 1)
            user32.GetWindowTextW(hwnd, buf, n + 1)
            if buf.value.startswith(prefix):
                found.append(hwnd)
                return False
        return True
    user32.EnumWindows(proc(cb), 0)
    return found[0] if found else None


def edge_path():
    for p in (shutil.which("msedge"), r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe",
              r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"):
        if p:
            p = os.path.expandvars(p)
            if os.path.exists(p):
                return p
    return None


class FileIndex:
    """Compact file-name index. All names live in one UTF-8 bytes block separated by newlines, with small
    typed arrays for where each name starts and which folder it's in. About a fifth of the memory of
    keeping a Python string and tuple per file."""

    def __init__(self):
        from array import array
        self.dirs = []
        self.names = b""
        self.starts = array("I")
        self.dir_of = array("I")
        self.isdir = bytearray()

    def __len__(self):
        return len(self.starts)

    @classmethod
    def build(cls, roots, limit=400_000):
        import io
        from array import array
        skip = {"node_modules", ".git", "__pycache__", "$recycle.bin", "appdata", ".venv", "venv",
                "site-packages", ".cache", ".gradle", ".m2", "bower_components"}
        idx = cls()
        buf, starts, dir_of, isdir = io.BytesIO(), array("I"), array("I"), bytearray()
        pos, seen = 0, set()
        for root in roots:
            for d, subdirs, files in os.walk(root):
                rd = os.path.realpath(d)
                if rd in seen or len(starts) >= limit:
                    subdirs[:] = []
                    continue
                seen.add(rd)
                subdirs[:] = [x for x in subdirs if not x.startswith(".") and x.lower() not in skip]
                di = len(idx.dirs)
                idx.dirs.append(d)
                for flag, group in ((1, subdirs), (0, files)):
                    for name in group:
                        b = name.encode("utf-8", "surrogateescape")
                        if b"\n" in b:
                            continue
                        starts.append(pos)
                        buf.write(b)
                        buf.write(b"\n")
                        pos += len(b) + 1
                        dir_of.append(di)
                        isdir.append(flag)
        idx.names, idx.starts, idx.dir_of, idx.isdir = buf.getvalue(), starts, dir_of, isdir
        return idx

    def path(self, i):
        s = self.starts[i]
        e = self.names.index(b"\n", s)
        return os.path.join(self.dirs[self.dir_of[i]], self.names[s:e].decode("utf-8", "surrogateescape"))

    def search(self, words, limit=25):
        """Entries whose name contains every word (case-insensitive). Prefix matches and short names first."""
        import bisect
        import heapq
        toks = [w.lower().encode("utf-8") for w in words if w]
        if not toks or not self.names:
            return []
        low = self.names.lower()                       # bytes.lower keeps offsets identical
        first, rest = toks[0], toks[1:]

        def matches():
            p = low.find(first)
            while p != -1:
                s = low.rfind(b"\n", 0, p) + 1
                e = low.find(b"\n", p)
                line = low[s:e]
                if all(t in line for t in rest):
                    yield (0 if line.startswith(first) else 1, len(line), bisect.bisect_right(self.starts, s) - 1)
                p = low.find(first, e + 1)                 # one hit per line is enough
        ranked = heapq.nsmallest(limit, matches())
        return [(self.path(i), bool(self.isdir[i])) for _, _, i in ranked]
