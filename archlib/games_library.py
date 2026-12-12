"""ARCH · the games library: every installed game from every launcher, with cover art, in ARCH's browser."""

# Steam keeps each game's art on your PC (appcache/librarycache), so covers, banners and logos show without
# downloading anything. Games missing there fall back to Steam's image servers, then to the game's own icon,
# then to a lettered tile.

STEAM_CDN = "https://cdn.cloudflare.steamstatic.com/steam/apps/{appid}/{name}"
GAME_ART = {"cover": ("library_600x900.jpg", "library_capsule.jpg", "library_600x900_2x.jpg"),
            "hero": ("library_hero.jpg",), "logo": ("logo.png",), "header": ("header.jpg", "library_header.jpg")}


def steam_art_path(root, appid, kind):
    """The local file Steam cached for a game's cover / hero / logo / header, or None."""
    if not root or not str(appid).isdigit() or kind not in GAME_ART:
        return None
    cache = os.path.join(root, "appcache", "librarycache")
    for name in GAME_ART[kind]:
        for p in (os.path.join(cache, str(appid), name), os.path.join(cache, f"{appid}_{name}")):
            if os.path.isfile(p):
                return p
        hits = glob.glob(os.path.join(cache, str(appid), "*", name))   # newer Steam: one folder deeper
        if hits:
            return hits[0]
    return None


def game_id(g):
    if g.get("source", "steam") == "steam" and g.get("appid"):
        return f"steam-{g['appid']}"
    return f"{g.get('source', 'x')}-" + hashlib.md5(g.get("name", "").lower().encode("utf-8", "ignore")).hexdigest()[:10]


def game_exe(g):
    """An exe to take the icon from, for games without Steam art."""
    t = g.get("launch")
    if isinstance(t, str) and t.lower().endswith(".exe") and os.path.isfile(t):
        return t
    return None


GAMES_PAGE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Games · ARCH</title><style>%CSS%
body{padding:0}
.hero{position:relative;height:min(46vh,460px);min-height:300px;overflow:hidden;background:var(--bar)}
.hero .bg{position:absolute;inset:0;background-size:cover;background-position:center 25%;transition:opacity .35s;opacity:0}
.hero .bg.on{opacity:1}
.hero:after{content:"";position:absolute;inset:0;background:linear-gradient(90deg,var(--bg) 0%,color-mix(in srgb,var(--bg) 70%,transparent) 38%,transparent 70%),linear-gradient(0deg,var(--bg) 0%,transparent 45%)}
.hero .in{position:absolute;left:34px;bottom:30px;right:34px;z-index:1;display:flex;flex-direction:column;gap:10px;max-width:640px}
.hero .kick{color:var(--dim);font-size:12px;letter-spacing:.18em;text-transform:uppercase}
.hero .logo{max-width:420px;max-height:130px;object-fit:contain;object-position:left bottom;display:none;filter:drop-shadow(0 4px 18px #000)}
.hero h1{font-size:40px;line-height:1.1;margin:0;text-shadow:0 3px 18px #000}
.hero .stats{color:var(--info);display:flex;gap:18px;flex-wrap:wrap}
.hero .stats span{color:var(--dim)}
.hero .acts{display:flex;gap:10px;margin-top:6px}
.play{background:var(--fg);color:var(--bg);border:0;font-weight:700;padding:11px 28px;font-size:16px;box-shadow:0 0 24px color-mix(in srgb,var(--fg) 45%,transparent)}
.play:hover{filter:brightness(1.15);background:var(--fg);color:var(--bg)}
.ghost{background:color-mix(in srgb,var(--bg) 60%,transparent);backdrop-filter:blur(6px)}
main{padding:22px 34px 60px}
.bar{position:sticky;top:0;z-index:5;background:var(--bg);padding:12px 0;margin:0 0 14px;border-bottom:1px solid color-mix(in srgb,var(--dim) 35%,transparent);
 display:flex;gap:8px;align-items:center;flex-wrap:wrap}.bar input{flex:0 1 320px}
.chips{display:flex;gap:6px;flex-wrap:wrap}
.chip{padding:5px 11px;font-size:13px}
.chip b{color:var(--dim);font-weight:400;margin-left:4px}
.chip.on b{color:var(--bg)}
h2{font-size:13px;letter-spacing:.16em;text-transform:uppercase;color:var(--dim);font-weight:400;margin:22px 0 12px}
.grid{grid-template-columns:repeat(auto-fill,minmax(var(--cw,150px),1fr));gap:16px}
.game{position:relative;aspect-ratio:2/3;background:var(--bar);overflow:hidden;cursor:pointer;border-radius:4px;outline:none;
 transition:transform .15s,box-shadow .15s;box-shadow:0 0 0 1px color-mix(in srgb,var(--dim) 30%,transparent)}
.game:hover,.game:focus-visible,.game.sel{transform:translateY(-3px) scale(1.03);box-shadow:0 0 0 2px var(--fg),0 8px 28px color-mix(in srgb,var(--fg) 30%,transparent)}
.game img{width:100%;height:100%;object-fit:cover;display:block}
.game .mono{position:absolute;inset:0;display:grid;place-items:center;text-align:center;padding:12px;font-size:15px;color:var(--fg);
 background:radial-gradient(circle at 30% 20%,color-mix(in srgb,var(--fg) 22%,var(--bar)),var(--bar) 70%)}
.game .mono i{display:block;font-style:normal;font-size:44px;font-weight:700;opacity:.85;margin-bottom:6px}
.game .icon{position:absolute;inset:0;display:grid;place-items:center;background:radial-gradient(circle,color-mix(in srgb,var(--fg) 16%,var(--bar)),var(--bar) 70%)}
.game .icon img{width:46%;height:auto;object-fit:contain;filter:drop-shadow(0 6px 14px #000)}
.game .info{position:absolute;left:0;right:0;bottom:0;padding:30px 9px 8px;background:linear-gradient(0deg,rgba(0,0,0,.92),transparent);
 font-size:12px;opacity:0;transition:opacity .15s}
.game:hover .info,.game:focus-visible .info,.game.sel .info,.game.noart .info{opacity:1}
.game .info .n{color:#fff;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.game .info .m{color:#bbb}
.badge{position:absolute;left:7px;top:7px;font-size:10px;padding:1px 6px;background:rgba(0,0,0,.75);color:#ddd;border-radius:2px;letter-spacing:.06em;text-transform:uppercase}
.star{position:absolute;right:6px;top:4px;font-size:18px;color:#fff;text-shadow:0 1px 6px #000;opacity:0;transition:opacity .15s;cursor:pointer}
.game:hover .star,.star.on{opacity:1}.star.on{color:var(--fg)}
.game.hid{opacity:.35}
.empty{color:var(--dim);padding:40px 0}
#toast{position:fixed;left:50%;bottom:26px;transform:translateX(-50%) translateY(20px);background:var(--fg);color:var(--bg);padding:8px 18px;
 font-weight:700;opacity:0;transition:all .2s;pointer-events:none;border-radius:2px}
#toast.on{opacity:1;transform:translateX(-50%) translateY(0)}
.keys{color:var(--dim);font-size:12px;margin-top:30px}
</style></head><body>
<section class="hero" id="hero"><div class="bg" id="bg1"></div><div class="bg" id="bg2"></div>
 <div class="in"><span class="kick" id="kick">continue playing</span><img class="logo" id="hlogo" alt=""><h1 id="htitle">Games</h1>
 <div class="stats" id="hstats"></div>
 <div class="acts"><button class="play" id="hplay">▶ Play</button><button class="ghost" id="hfav">☆ Favorite</button>
 <button class="ghost" id="hfolder">Folder</button><button class="ghost" id="hshots" style="display:none">Screenshots</button>
 <button class="ghost" id="hstore" style="display:none">Store page</button><button class="ghost" id="hverify" style="display:none" title="Steam checks the game's files and repairs broken ones">Verify files</button>
 <button class="ghost" id="htrack" title="Count this game's playtime in your stats">● tracking</button></div></div></section>
<main>
<div class="bar"><input type="search" id="q" placeholder="search your games  ( / )">
 <div class="chips" id="src"></div>
 <button class="chip tab" id="sort">recent</button><button class="chip tab" id="size">▦</button><button class="chip tab" id="hidden">hidden</button>
 <span style="flex:1"></span><button class="chip" id="stats">▮▮▮ stats</button><button class="chip" id="deals">★ free games & deals</button></div>
<div id="msg" class="note">finding your games…</div><div id="out"></div>
<p class="keys">←↑→↓ move · enter play · f favorite · h hide · / search · r refresh · s stats · d free games</p>
</main><div id="toast"></div>
<script>
const K='%TOKEN%';const $=id=>document.getElementById(id);
const esc=s=>String(s||'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const SORTS=['recent','most played','a to z','biggest'];
let games=[],sel=null,src='all',sort=0,showHidden=false,big=false,bgFlip=false,cdn=%CDN%;
const hrs=m=>m>=60?(m/60).toFixed(m>=600?0:1)+' h':m?m+' min':'';
const size=b=>b>1e9?(b/1e9).toFixed(1)+' GB':b>1e6?(b/1e6).toFixed(0)+' MB':'';
function ago(t){if(!t)return '';const d=(Date.now()/1000-t)/86400;
 return d<1?'today':d<2?'yesterday':d<30?Math.floor(d)+' days ago':d<365?Math.floor(d/30)+' months ago':Math.floor(d/365)+' years ago'}
const art=(g,kind)=>`/api/game_art?k=${K}&id=${encodeURIComponent(g.id)}&kind=${kind}`;
const cdnArt=(g,name)=>g.appid?cdn.replace('{appid}',g.appid).replace('{name}',name):'';
function toast(t){const e=$('toast');e.textContent=t;e.classList.add('on');clearTimeout(e._t);e._t=setTimeout(()=>e.classList.remove('on'),1800)}
async function load(refresh){
 const d=await (await fetch(`/api/games?k=${K}${refresh?'&refresh=1':''}`)).json();
 games=d.games;$('msg').textContent=games.length?'':'No games found. ARCH looks in Steam, Epic, GOG, Riot, Xbox, Battle.net, EA and Ubisoft.';
 const counts={};games.forEach(g=>counts[g.source]=(counts[g.source]||0)+1);
 $('src').innerHTML=[['all',games.length],...Object.entries(counts).sort((a,b)=>b[1]-a[1])].map(([s,n])=>
  `<button class="chip tab${s===src?' on':''}" data-s="${s}">${s}<b>${n}</b></button>`).join('');
 const start=new URLSearchParams(location.search).get('q');if(start&&!$('q').value)$('q').value=start;
 render();const want=new URLSearchParams(location.search).get('id');
 if(want&&!sel){const g=games.find(x=>x.id===want);if(g){hero(g);setTimeout(()=>{const c=document.querySelector(`.game[data-id="${CSS.escape(want)}"]`);if(c)c.focus()},50);return}}
 if(!sel||!games.find(g=>g.id===sel.id))hero(visible()[0]||games[0])}
function visible(){const f=$('q').value.toLowerCase().trim();
 let l=games.filter(g=>(showHidden||!g.hidden)&&(src==='all'||g.source===src)&&(!f||g.name.toLowerCase().includes(f)));
 const by=[(a,b)=>(b.last-a.last)||a.name.localeCompare(b.name),(a,b)=>(b.minutes-a.minutes)||a.name.localeCompare(b.name),
  (a,b)=>a.name.localeCompare(b.name),(a,b)=>(b.size-a.size)||a.name.localeCompare(b.name)][sort];
 return l.sort(by)}
function card(g){const fallback=g.appid?'cdn':g.icon?'icon':'mono';
 return `<div class="game${g.hidden?' hid':''}${sel&&sel.id===g.id?' sel':''}" tabindex="0" data-id="${esc(g.id)}">
  <img loading="lazy" src="${art(g,'cover')}" data-f="${fallback}" alt="">
  <span class="badge">${esc(g.source)}</span><span class="star${g.fav?' on':''}" data-star="1">${g.fav?'★':'☆'}</span>
  <div class="info"><div class="n">${esc(g.name)}</div><div class="m">${[hrs(g.minutes),ago(g.last)].filter(Boolean).join(' · ')}</div></div></div>`}
function render(){const l=visible();const favs=l.filter(g=>g.fav);
 document.documentElement.style.setProperty('--cw',big?'210px':'150px');
 $('out').innerHTML=(favs.length&&!$('q').value?`<h2>favorites</h2><div class="grid">${favs.map(card).join('')}</div>`:'')+
  `<h2>${$('q').value?'results':src==='all'?'all games':esc(src)} · ${l.length}</h2>`+
  (l.length?`<div class="grid">${l.map(card).join('')}</div>`:'<p class="empty">nothing matches</p>');
 $('out').querySelectorAll('img[data-f]').forEach(img=>img.onerror=()=>artFail(img))}
function artFail(img){const c=img.closest('.game');const g=games.find(x=>x.id===c.dataset.id);const f=img.dataset.f;
 if(f==='cdn'){img.dataset.f='header';img.src=cdnArt(g,'library_600x900.jpg');return}
 if(f==='header'){img.dataset.f=g.icon?'icon':'mono';img.src=art(g,'header');return}
 c.classList.add('noart');
 if(f==='icon'){img.outerHTML=`<div class="icon"><img src="/api/game_icon?k=${K}&id=${encodeURIComponent(g.id)}" alt=""></div>`;
  c.querySelector('.icon img').onerror=function(){this.parentNode.outerHTML=mono(g)};return}
 img.outerHTML=mono(g)}
function mono(g){const w=g.name.replace(/[^\w ]/g,'').split(/\s+/).filter(Boolean);
 return `<div class="mono"><span><i>${esc((w[0]||'?')[0]+(w[1]?w[1][0]:''))}</i>${esc(g.name)}</span></div>`}
function hero(g){if(!g)return;sel=g;
 document.querySelectorAll('.game').forEach(c=>c.classList.toggle('sel',c.dataset.id===g.id));
 const recent=games.filter(x=>x.last).sort((a,b)=>b.last-a.last)[0];
 $('kick').textContent=recent&&recent.id===g.id?'continue playing':g.source;
 $('htitle').textContent=g.name;
 $('hstats').innerHTML=[g.minutes?`${hrs(g.minutes)} <span>played</span>`:'',g.last?`<span>last played</span> ${ago(g.last)}`:'',
  g.week?`${hrs(g.week)} <span>this week</span>`:'',g.sessions?`${g.sessions} <span>session${g.sessions===1?'':'s'}</span>`:'',
  g.size?`${size(g.size)} <span>on disk</span>`:'',`<span>from</span> ${esc(g.source)}`].filter(Boolean).map(s=>`<div>${s}</div>`).join('');
 $('hfav').textContent=g.fav?'★ Favorite':'☆ Favorite';$('hstore').style.display=g.appid?'':'none';
 $('hfolder').style.display=g.folder?'':'none';$('hshots').style.display=g.shots?'':'none';
 $('hverify').style.display=g.appid&&g.source==='steam'?'':'none';
 $('htrack').textContent=g.track?'● tracking playtime':'○ not tracked';$('htrack').style.opacity=g.track?1:.6;
 const next=bgFlip?$('bg1'):$('bg2'),prev=bgFlip?$('bg2'):$('bg1');bgFlip=!bgFlip;
 const show=url=>{next.style.backgroundImage=`url("${url}")`;next.classList.add('on');prev.classList.remove('on')};
 const tries=[art(g,'hero'),cdnArt(g,'library_hero.jpg'),art(g,'cover'),cdnArt(g,'library_600x900.jpg')].filter(Boolean);
 (function next_(i){if(i>=tries.length){next.style.backgroundImage='';prev.classList.remove('on');return}
  const im=new Image();im.onload=()=>{if(sel===g)show(tries[i])};im.onerror=()=>next_(i+1);im.src=tries[i]})(0);
 const lg=$('hlogo');lg.style.display='none';$('htitle').style.display='';
 if(g.appid){const lt=[art(g,'logo'),cdnArt(g,'logo.png')];(function n(i){if(i>=lt.length)return;
  const im=new Image();im.onload=()=>{if(sel!==g)return;lg.src=lt[i];lg.style.display='block';$('htitle').style.display='none'};
  im.onerror=()=>n(i+1);im.src=lt[i]})(0)}}
async function act(a,g){if(!g)return;const r=await (await fetch(`/api/game_${a}?k=${K}&id=${encodeURIComponent(g.id)}`)).json();
 if(a==='play')toast('launching '+g.name+'…');
 if(a==='fav'){g.fav=r.fav;toast(g.fav?'added to favorites':'removed from favorites');render();hero(g)}
 if(a==='hide'){g.hidden=r.hidden;toast(g.hidden?'hidden (the hidden button shows it again)':'shown again');render()}
 if(a==='track'){g.track=r.track;toast(g.track?'playtime is tracked again':'playtime not tracked for this one');hero(g)}
 if(a==='verify')toast('Steam is checking the files…');if(a==='shots')toast('opening screenshots…')}
$('out').addEventListener('click',e=>{const c=e.target.closest('.game');if(!c)return;const g=games.find(x=>x.id===c.dataset.id);
 if(e.target.closest('[data-star]')){e.stopPropagation();act('fav',g);return}hero(g)});
$('out').addEventListener('dblclick',e=>{const c=e.target.closest('.game');if(c&&!e.target.closest('[data-star]'))act('play',games.find(x=>x.id===c.dataset.id))});
$('out').addEventListener('focusin',e=>{const c=e.target.closest('.game');if(c)hero(games.find(x=>x.id===c.dataset.id))});
$('hplay').onclick=()=>act('play',sel);$('hfav').onclick=()=>act('fav',sel);$('hfolder').onclick=()=>act('folder',sel);
$('hstore').onclick=()=>act('store',sel);$('hshots').onclick=()=>act('shots',sel);$('hverify').onclick=()=>act('verify',sel);
$('htrack').onclick=()=>act('track',sel);
$('stats').onclick=()=>location.href=`/stats?k=${K}`;$('deals').onclick=()=>location.href=`/deals?k=${K}`;
$('src').addEventListener('click',e=>{const b=e.target.closest('[data-s]');if(!b)return;src=b.dataset.s;
 document.querySelectorAll('#src .chip').forEach(x=>x.classList.toggle('on',x===b));render()});
$('sort').onclick=()=>{sort=(sort+1)%SORTS.length;$('sort').textContent=SORTS[sort];render()};
$('size').onclick=()=>{big=!big;$('size').classList.toggle('on',big);render()};
$('hidden').onclick=()=>{showHidden=!showHidden;$('hidden').classList.toggle('on',showHidden);render()};
$('q').oninput=render;
document.addEventListener('keydown',e=>{
 if(e.key==='/'&&document.activeElement!==$('q')){e.preventDefault();$('q').focus();$('q').select();return}
 if(document.activeElement===$('q')){if(e.key==='ArrowDown'||e.key==='Enter'){e.preventDefault();const f=document.querySelector('.game');if(f)f.focus()}
  if(e.key==='Escape')$('q').blur();return}
 const c=document.activeElement&&document.activeElement.closest&&document.activeElement.closest('.game');
 if(e.key==='r'){load(true);toast('looking for games…');return}
 if(e.key==='s'){location.href=`/stats?k=${K}`;return}if(e.key==='d'){location.href=`/deals?k=${K}`;return}
 if(!c){if(e.key.startsWith('Arrow')){const f=document.querySelector('.game');if(f){e.preventDefault();f.focus()}}return}
 const g=games.find(x=>x.id===c.dataset.id);
 if(e.key==='Enter'){act('play',g);return}if(e.key==='f'){act('fav',g);return}if(e.key==='h'){act('hide',g);return}
 if(!e.key.startsWith('Arrow'))return;e.preventDefault();
 const all=[...c.parentNode.children],i=all.indexOf(c);
 const per=getComputedStyle(c.parentNode).gridTemplateColumns.split(' ').length;
 let j=i+({ArrowLeft:-1,ArrowRight:1,ArrowUp:-per,ArrowDown:per}[e.key]);
 if(j>=0&&j<all.length){all[j].focus();all[j].scrollIntoView({block:'nearest'})}else if(e.key==='ArrowUp'&&j<0)$('q').focus()});
load(false);
</script></body></html>"""


class _GamesLibraryMixin:
    # ══════════════════════════════════════════════════════════════════════════
    # Games library
    # ══════════════════════════════════════════════════════════════════════════

    GAME_ICON_DIR = os.path.join(DATA_DIR, "game_icons")

    def _games_wait(self, force=False):
        """All games, for the library page's server thread (the scan itself runs on ARCH's own threads)."""
        ev, box = threading.Event(), {}

        def got(games):
            box["games"] = games
            ev.set()
        self.call(lambda: self.all_games(got, force=force))
        ev.wait(90)
        return box.get("games", [])

    def _games_payload(self, force=False):
        games = self._games_wait(force)
        favs, hidden = set(self.cfg.get("game_favs", [])), set(self.cfg.get("game_hidden", []))
        launched = {}                                       # when ARCH last launched each game, for launchers without that
        for e in self.cfg.get("launch_log", []):
            if isinstance(e, dict) and ":" in str(e.get("app", "")):
                try:
                    launched[e["app"].lower()] = max(launched.get(e["app"].lower(), 0),
                                                     dt.datetime.fromisoformat(e["t"]).timestamp())
                except (ValueError, KeyError):
                    pass
        root = ((self.steam_cache or {}).get("data") or {}).get("root")
        tracked, ignore = self._play_minutes(), self._play_ignored()
        week = {}
        cut = time.time() - 7 * 86400
        sessions = {}
        for gid_, _, start, secs in self.cfg.get("play_log", []):
            sessions[gid_] = sessions.get(gid_, 0) + 1
            if start >= cut:
                week[gid_] = week.get(gid_, 0) + secs / 60
        self._games_by_id, out = {}, []
        for g in games:
            gid = game_id(g)
            g = dict(g, root=root) if g.get("source", "steam") == "steam" else g
            self._games_by_id[gid] = g
            tm, tl = tracked.get(gid, (0, 0))
            last = max(int(g.get("last") or 0), int(launched.get(f"{g.get('source', 'steam')}:{g['name']}".lower(), 0)), int(tl))
            out.append({"id": gid, "name": g["name"], "source": g.get("source", "steam"), "appid": g.get("appid", ""),
                        "minutes": max(int(g.get("minutes") or 0), int(tm)), "last": last, "size": int(g.get("size") or 0),
                        "week": int(week.get(gid, 0)), "sessions": sessions.get(gid, 0), "track": gid not in ignore,
                        "shots": bool(self._game_shots(g)),
                        "fav": gid in favs, "hidden": gid in hidden, "icon": bool(game_exe(g)),
                        "folder": bool(self._game_folder(g))})
        return {"games": out}

    def _game_folder(self, g):
        if g.get("source", "steam") == "steam":
            d = os.path.join(g.get("lib", ""), "steamapps", "common", g.get("installdir", ""))
            return d if g.get("installdir") and os.path.isdir(d) else None
        p = g.get("path") or ""
        if not p and game_exe(g):
            p = os.path.dirname(game_exe(g))
        return p if p and os.path.isdir(p) else None

    def _game_shots(self, g):
        """The folder Steam saves this game's screenshots in (F12), if there are any."""
        if g.get("source", "steam") != "steam" or not g.get("appid"):
            return None
        data = (self.steam_cache or {}).get("data") or {}
        sid, root = data.get("steamid") or "", data.get("root")
        if not sid.isdigit() or not root:
            return None
        d = os.path.join(root, "userdata", str(int(sid) - 76561197960265728), "760", "remote", str(g["appid"]), "screenshots")
        return d if os.path.isdir(d) else None

    def _game_icon_png(self, g, gid):
        exe = game_exe(g)
        if not exe or not IS_WIN:
            return None
        out = os.path.join(self.GAME_ICON_DIR, re.sub(r"[^\w-]", "_", gid) + ".png")
        if not os.path.exists(out):
            rgba = extract_icon_rgba(exe, 128)
            if not rgba:
                return None
            os.makedirs(self.GAME_ICON_DIR, exist_ok=True)
            write_png(out, 128, 128, rgba)
        return out

    def _running_game(self):
        """The game you started from ARCH, while it's still running (checked against its install folder), or None."""
        s = getattr(self, "_game_session", None)
        if not s:
            return None
        now = time.time()
        if now - s["since"] < 90:                                 # still starting up
            return s
        if now - s.get("checked", 0) < 15:
            return s if s.get("alive") else None
        s["checked"] = now
        folder, alive = self._game_folder(s["game"]), False
        if folder and psutil:
            base = os.path.normcase(os.path.abspath(folder)) + os.sep
            try:
                for p in psutil.process_iter(["exe"]):
                    exe = p.info.get("exe")
                    if exe and os.path.normcase(exe).startswith(base):
                        alive = True
                        break
            except Exception:
                alive = False
        s["alive"] = alive
        if not alive:
            self._game_session = None
        return s if alive else None

    def _toggle_list(self, key, gid):
        items = self.cfg.setdefault(key, [])
        if gid in items:
            items.remove(gid)
        else:
            items.append(gid)
        self.save()
        return gid in items

    def _games_route(self, h, path, q):
        """Serves the library page and its actions (called by ARCH's local web server)."""
        if path == "/games":
            return h._send(200, h._page(GAMES_PAGE, CDN=json.dumps(STEAM_CDN)), "text/html; charset=utf-8")
        if path == "/api/games":
            return h._send(200, json.dumps(self._games_payload(force=q.get("refresh") == "1")))
        g = getattr(self, "_games_by_id", {}).get(q.get("id", ""))
        if not g:
            return h._send(404, "{}")
        gid = q["id"]
        if path == "/api/game_art":
            fp = steam_art_path(g.get("root"), g.get("appid"), q.get("kind", "cover"))
            return serve_file(h, fp) if fp else h._send(404, "{}")
        if path == "/api/game_icon":
            fp = self._game_icon_png(g, gid)
            return serve_file(h, fp) if fp else h._send(404, "{}")
        if path == "/api/game_play":
            self.call(self.launch_any_game, g)
            return h._send(200, "{}")
        if path == "/api/game_fav":
            return h._send(200, json.dumps({"fav": self._toggle_list("game_favs", gid)}))
        if path == "/api/game_hide":
            return h._send(200, json.dumps({"hidden": self._toggle_list("game_hidden", gid)}))
        if path == "/api/game_folder":
            folder = self._game_folder(g)
            if folder:
                self.call(open_target, folder)
            return h._send(200, "{}")
        if path == "/api/game_track":
            ignore = self.cfg.setdefault("play_ignore", list(PLAY_IGNORE_DEFAULT))
            if gid in ignore:
                ignore.remove(gid)
            else:
                ignore.append(gid)
            self._play_map = None
            self.save()
            return h._send(200, json.dumps({"track": gid not in ignore}))
        if path == "/api/game_shots":
            d = self._game_shots(g)
            if d:
                self.call(open_target, d)
            return h._send(200, "{}")
        if path == "/api/game_verify":
            if g.get("appid"):
                self.call(open_target, f"steam://validate/{g['appid']}")
            return h._send(200, "{}")
        if path == "/api/game_store":
            if g.get("appid"):
                self.call(open_target, f"steam://store/{g['appid']}")
            return h._send(200, "{}")
        return h._send(404, "{}")

    @command("games", "your game library: every installed game with cover art (Steam, Epic, GOG, Riot, Xbox…)",
             "games [search] | games list [filter] | games refresh", group="Games",
             complete=lambda a, h: ["list", "refresh"])
    def c_games(self, arg):
        sub, _, rest = arg.strip().partition(" ")
        if sub == "list" or not self.player_backend():
            return self._games_table(rest if sub == "list" else arg)
        if sub == "refresh":
            self.steam_cache, self.other_games = None, None
            self.line("Looking for games again…", "dim")
            arg = ""
        self.open_browser(self._hub_url("/games", **({"q": arg} if arg else {})))

    def _games_table(self, arg):
        def show(games):
            if arg and arg != "refresh":
                games = [g for g in games if fuzzy_score(arg, g["name"]) is not None]
            if not games:
                self.line("No games match that." if arg and arg != "refresh" else
                          "No games found (looked in Steam, Epic, GOG, Riot, Xbox, Battle.net, EA and Ubisoft).", "dim")
                return
            self.last_results = [{"kind": "game", "game": g} for g in games]
            name_w = min(36, max(len(g["name"]) for g in games) + 2)
            self.w(f"  {'#':>3}  {'game':<{name_w}}{'from':<11}{'played':>8}   {'last played':<15}\n", "dim")
            for i, g in enumerate(games, 1):
                hrs = f"{g['minutes'] / 60:.1f}h" if g.get("minutes") else "-"
                self.w(f"  {i:>3}  ", "dim")
                self.w(f"{g['name'][:name_w - 2]:<{name_w}}", "info")
                self.w(f"{g['source']:<11}", "dim")
                self.w(f"{hrs:>8}   {ago(g['last']) if g.get('last') else '-':<15}\n", "dim")
            srcs = sorted({g["source"] for g in games})
            self.line(f"{len(games)} game{'s' if len(games) != 1 else ''} from {', '.join(srcs)}.  play <n> or play <name>", "dim")
        self.all_games(show, force=arg == "refresh")
