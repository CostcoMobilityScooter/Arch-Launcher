"""ARCH · the home screen (new tab) and the media library: pages in ARCH's browser, part of the Arch class."""

COVER_NAMES = ("cover", "folder", "front", "albumart", "album")


def folder_cover(d):
    """An album picture sitting next to the songs (cover.jpg, folder.jpg…), or None."""
    try:
        imgs = sorted(f for f in os.listdir(d) if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp")))
    except OSError:
        return None
    for stem in COVER_NAMES:
        for f in imgs:
            if os.path.splitext(f)[0].lower().startswith(stem):
                return os.path.join(d, f)
    return os.path.join(d, imgs[0]) if len(imgs) == 1 else None


def id3_tags(fp):
    """{"title", "artist", "album"} from an MP3's ID3v2.3/2.4 tag (only what's there)."""
    def syncsafe(b):
        return (b[0] << 21) | (b[1] << 14) | (b[2] << 7) | b[3]
    out = {}
    try:
        with open(fp, "rb") as f:
            h = f.read(10)
            if len(h) < 10 or h[:3] != b"ID3" or h[3] not in (3, 4):
                return out
            ver, size = h[3], syncsafe(h[6:10])
            pos, want = 0, {b"TIT2": "title", b"TPE1": "artist", b"TALB": "album"}
            while pos + 10 <= size and len(out) < 3:
                fh = f.read(10)
                if len(fh) < 10 or not fh[:4].strip(b"\0"):
                    break
                fs = syncsafe(fh[4:8]) if ver == 4 else int.from_bytes(fh[4:8], "big")
                if fs <= 0 or fs > size:
                    break
                if fh[:4] in want and fs < 4096:
                    body = f.read(fs)
                    enc, raw = body[0], body[1:]
                    codec = {0: "latin-1", 1: "utf-16", 2: "utf-16-be", 3: "utf-8"}.get(enc, "latin-1")
                    text = raw.decode(codec, "replace").replace("\0", " ").strip()
                    if text:
                        out[want[fh[:4]]] = text.split("  ")[0]
                else:
                    f.seek(fs, 1)
                pos += 10 + fs
    except (OSError, IndexError):
        pass
    return out


def id3_cover(fp):
    """The picture embedded in an MP3's ID3v2.3/2.4 tag as (bytes, mime), or None."""
    def syncsafe(b):
        return (b[0] << 21) | (b[1] << 14) | (b[2] << 7) | b[3]
    try:
        with open(fp, "rb") as f:
            h = f.read(10)
            if len(h) < 10 or h[:3] != b"ID3" or h[3] not in (3, 4):
                return None
            ver, flags, size = h[3], h[5], syncsafe(h[6:10])
            data = f.read(min(size, 30_000_000))
    except OSError:
        return None
    pos = 0
    if flags & 0x40 and len(data) >= 4:                       # extended header
        pos = syncsafe(data[:4]) if ver == 4 else int.from_bytes(data[:4], "big") + 4
    while pos + 10 <= len(data):
        fid = data[pos:pos + 4]
        if not fid.strip(b"\0"):
            break
        fs = syncsafe(data[pos + 4:pos + 8]) if ver == 4 else int.from_bytes(data[pos + 4:pos + 8], "big")
        if fs <= 0 or pos + 10 + fs > len(data):
            break
        if fid == b"APIC":
            body = data[pos + 10:pos + 10 + fs]
            try:
                enc, i = body[0], body.index(b"\0", 1)
                mime = body[1:i].decode("latin-1") or "image/jpeg"
                rest = body[i + 2:]                            # skip the picture-type byte
                if enc in (1, 2):                              # UTF-16 description ends with a double zero on an even spot
                    j = 0
                    while j + 1 < len(rest) and rest[j:j + 2] != b"\0\0":
                        j += 2
                    img = rest[j + 2:]
                else:
                    img = rest[rest.index(b"\0") + 1:]
            except (ValueError, IndexError):
                return None
            if mime.lower() in ("jpg", "jpeg"):
                mime = "image/jpeg"
            elif "/" not in mime:
                mime = "image/" + mime.lower()
            return (img, mime) if img else None
        pos += 10 + fs
    return None


HOME_PAGE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Home · ARCH</title><style>%CSS%
body{padding:0}
.wrap{max-width:1180px;margin:0 auto;padding:34px 34px 70px}
.top{display:flex;align-items:flex-end;justify-content:space-between;gap:20px;flex-wrap:wrap;margin-bottom:22px}
.clock{font-size:64px;font-weight:700;line-height:1;letter-spacing:.04em;text-shadow:0 0 28px color-mix(in srgb,var(--fg) 35%,transparent)}
.hello{color:var(--dim);margin-top:8px}
.hello b{color:var(--fg);font-weight:400}
.search{flex:1;max-width:520px;display:flex}
.search input{font-size:16px;padding:13px 16px}
h2{font-size:12px;letter-spacing:.18em;text-transform:uppercase;color:var(--dim);font-weight:400;margin:30px 0 12px;display:flex;justify-content:space-between}
h2 a{color:var(--dim);text-decoration:none;letter-spacing:.06em;text-transform:none;font-size:13px}h2 a:hover{color:var(--fg)}
.hero{position:relative;height:280px;border-radius:6px;overflow:hidden;background:var(--bar);cursor:pointer;
 box-shadow:0 0 0 1px color-mix(in srgb,var(--dim) 30%,transparent);display:none}
.hero .bg{position:absolute;inset:0;background-size:cover;background-position:center 25%;transition:transform 6s ease}
.hero:hover .bg{transform:scale(1.04)}
.hero:after{content:"";position:absolute;inset:0;background:linear-gradient(90deg,var(--bg) 0%,color-mix(in srgb,var(--bg) 55%,transparent) 45%,transparent 75%)}
.hero .in{position:absolute;left:28px;bottom:24px;z-index:1;display:flex;flex-direction:column;gap:8px}
.hero .kick{color:var(--dim);font-size:12px;letter-spacing:.18em;text-transform:uppercase}
.hero img.logo{max-width:340px;max-height:100px;object-fit:contain;object-position:left bottom;display:none;filter:drop-shadow(0 4px 16px #000)}
.hero h1{margin:0;font-size:34px;text-shadow:0 3px 16px #000}
.hero .m{color:var(--info)}
.play{background:var(--fg);color:var(--bg);border:0;font-weight:700;padding:10px 24px;align-self:flex-start;
 box-shadow:0 0 22px color-mix(in srgb,var(--fg) 45%,transparent)}
.play:hover{background:var(--fg);color:var(--bg);filter:brightness(1.15)}
.tiles{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}
@media (max-width:900px){.tiles{grid-template-columns:repeat(2,1fr)}}
.free{flex:0 0 260px;cursor:pointer;outline:none;position:relative}
.free .th{aspect-ratio:16/9;border-radius:4px;background:#000 center/cover no-repeat;box-shadow:0 0 0 1px color-mix(in srgb,var(--dim) 30%,transparent);transition:box-shadow .15s,transform .15s}
.free:hover .th,.free:focus-visible .th{box-shadow:0 0 0 2px var(--fg);transform:translateY(-2px)}
.free b{position:absolute;left:8px;top:8px;background:var(--fg);color:var(--bg);font-size:11px;padding:2px 7px;border-radius:2px}
.free .t{font-size:13px;margin-top:6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.free .m{color:var(--dim);font-size:12px}
*{scrollbar-color:color-mix(in srgb,var(--dim) 60%,transparent) transparent;scrollbar-width:thin}
.med .m{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.med .t{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tile{display:flex;align-items:center;gap:12px;padding:14px;background:var(--bar);border:1px solid transparent;border-radius:4px;
 color:var(--fg);text-decoration:none;cursor:pointer;transition:border-color .15s,transform .15s}
.tile:hover,.tile:focus-visible{border-color:var(--fg);transform:translateY(-2px);outline:none}
.tile i{font-style:normal;font-size:22px;width:30px;text-align:center}
.tile small{display:block;color:var(--dim);font-size:12px}
.row{display:flex;gap:14px;overflow-x:auto;padding:4px 2px 10px;scrollbar-width:thin}
.cov{flex:0 0 120px;aspect-ratio:2/3;border-radius:4px;overflow:hidden;background:var(--bar);cursor:pointer;position:relative;
 box-shadow:0 0 0 1px color-mix(in srgb,var(--dim) 30%,transparent);transition:transform .15s,box-shadow .15s;outline:none}
.cov:hover,.cov:focus-visible{transform:translateY(-3px);box-shadow:0 0 0 2px var(--fg)}
.cov img{width:100%;height:100%;object-fit:cover;display:block}
.cov span{position:absolute;inset:0;display:grid;place-items:center;text-align:center;padding:8px;font-size:13px}
.med{flex:0 0 230px;cursor:pointer;outline:none}
.med .th{aspect-ratio:16/9;background:#000;border-radius:4px;overflow:hidden;position:relative;box-shadow:0 0 0 1px color-mix(in srgb,var(--dim) 30%,transparent)}
.med:hover .th,.med:focus-visible .th{box-shadow:0 0 0 2px var(--fg)}
.med video,.med img{width:100%;height:100%;object-fit:cover;display:block}
.med .th b{position:absolute;inset:0;display:grid;place-items:center;font-size:40px;font-weight:400;
 background:radial-gradient(circle,color-mix(in srgb,var(--fg) 18%,var(--bar)),var(--bar) 70%)}
.med .t{font-size:13px;margin-top:6px}
.med .m{color:var(--dim);font-size:12px}
.np{display:none;align-items:center;gap:16px;padding:14px;background:var(--bar);border-radius:4px;margin-top:14px}
.np img{width:96px;aspect-ratio:16/9;object-fit:cover;border-radius:3px}
.np .t{flex:1;min-width:0}.np .t div{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.np .t small{color:var(--dim)}
.np button{padding:6px 12px}
.links{display:flex;gap:10px;flex-wrap:wrap}
.links a{padding:8px 14px;background:var(--bar);color:var(--fg);text-decoration:none;border:1px solid transparent;border-radius:3px}
.links a:hover{border-color:var(--fg)}
.links small{color:var(--dim);margin-left:6px}
</style></head><body><div class="wrap">
<div class="top"><div><div class="clock" id="clock">--:--</div><div class="hello" id="hello"></div></div>
 <form class="search" onsubmit="event.preventDefault();go($('q').value)"><input type="search" id="q" autofocus placeholder="search the web or type an address"></form></div>
<div class="hero" id="hero" tabindex="0"><div class="bg" id="hbg"></div><div class="in"><span class="kick">continue playing</span>
 <img class="logo" id="hlogo" alt=""><h1 id="htitle"></h1><span class="m" id="hm"></span><button class="play" id="hplay">▶ Play</button></div></div>
<div class="np" id="np"><img id="npimg" alt=""><div class="t"><small id="npk">now playing</small><div id="npt"></div><small id="npb"></small></div>
 <button data-m="prev">⏮</button><button data-m="pause">⏯</button><button data-m="next">⏭</button></div>
<h2>go to</h2><div class="tiles" id="tiles"></div>
<div id="gamesec" style="display:none"><h2>jump back in <a href="#" id="allgames">all games →</a></h2><div class="row" id="games"></div></div>
<div id="freesec" style="display:none"><h2>free to keep right now <a href="#" id="alldeals">all deals →</a></h2><div class="row" id="free"></div></div>
<div id="medsec" style="display:none"><h2>new in your library <a href="#" id="alllib">library →</a></h2><div class="row" id="media"></div></div>
<div id="linksec" style="display:none"><h2>bookmarks</h2><div class="links" id="links"></div></div>
</div>
<script>
const K='%TOKEN%';const $=id=>document.getElementById(id);
const esc=s=>String(s||'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const hrs=m=>m>=60?(m/60).toFixed(m>=600?0:1)+' h played':m?m+' min played':'';
const api=(p,extra='')=>`/api/${p}?k=${K}${extra}`;
function go(t){if(t.trim())fetch(api('go','&q='+encodeURIComponent(t)))}
function tick(){const d=new Date();$('clock').textContent=d.toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'});
 const h=d.getHours(),g=h<5?'up late':h<12?'good morning':h<18?'good afternoon':'good evening';
 $('hello').innerHTML=`${g}, <b>${esc(window.USER||'')}</b> · ${d.toLocaleDateString([], {weekday:'long',month:'long',day:'numeric'})}`}
setInterval(tick,1000);
const TILES=[['▦','games','your library','games'],['▮','stats','hours, streaks','stats'],['★','free games','& deals','deals'],
 ['▶','youtube','videos','yt'],['♪','library','videos & music','library'],['◈','discord','your status','discord'],
 ['⚙','settings','everything','settings'],['?','help','all commands','help']];
$('tiles').innerHTML=TILES.map(([i,t,s,w])=>`<a class="tile" tabindex="0" data-open="${w}"><i>${i}</i><span>${t}<small>${s}</small></span></a>`).join('');
$('tiles').addEventListener('click',e=>{const a=e.target.closest('[data-open]');if(a)openArch(a.dataset.open)});
$('tiles').addEventListener('keydown',e=>{const a=e.target.closest('[data-open]');if(a&&e.key==='Enter')openArch(a.dataset.open)});
function openArch(w){if(w==='games'||w==='stats'||w==='deals')location.href=`/${w}?k=${K}`;else if(w==='yt')location.href=`/yt?k=${K}`;
 else if(w==='library')location.href=`/library?k=${K}`;else fetch(api('open','&what='+w))}
$('allgames').onclick=e=>{e.preventDefault();openArch('games')};$('alldeals').onclick=e=>{e.preventDefault();openArch('deals')};
async function free(){try{const d=await (await fetch(api('deals','&lite=1'))).json();const l=d.free||[];if(!l.length)return;
 $('freesec').style.display='';$('free').innerHTML=l.map((x,i)=>`<div class="free" tabindex="0" data-i="${i}"><div class="th" style="background-image:url('${esc(x.image)}')"></div><b>FREE</b>
  <div class="t">${esc(x.title)}</div><div class="m">${esc(x.store)}${x.worth?' · was '+esc(x.worth):''}</div></div>`).join('');
 const open=i=>fetch(api('open_url','&url='+encodeURIComponent(l[i].url)));
 $('free').onclick=e=>{const c=e.target.closest('.free');if(c)open(+c.dataset.i)};
 $('free').onkeydown=e=>{const c=e.target.closest('.free');if(c&&e.key==='Enter')open(+c.dataset.i)}}catch(e){}}$('alllib').onclick=e=>{e.preventDefault();openArch('library')};
const art=(g,kind)=>api('game_art',`&id=${encodeURIComponent(g.id)}&kind=${kind}`);
const play=g=>fetch(api('game_play','&id='+encodeURIComponent(g.id)));
function first(urls,ok,fail){(function n(i){if(i>=urls.length)return fail&&fail();const im=new Image();im.onload=()=>ok(urls[i]);im.onerror=()=>n(i+1);im.src=urls[i]})(0)}
async function games(){
 const d=await (await fetch(api('games'))).json();
 const list=d.games.filter(g=>!g.hidden).sort((a,b)=>(b.last-a.last)||(b.minutes-a.minutes));if(!list.length)return;
 const g=list[0],cdn=g.appid?`https://cdn.cloudflare.steamstatic.com/steam/apps/${g.appid}/`:'';
 $('hero').style.display='block';$('htitle').textContent=g.name;$('hm').textContent=hrs(g.minutes);
 first([art(g,'hero'),cdn&&cdn+'library_hero.jpg',art(g,'cover')].filter(Boolean),u=>$('hbg').style.backgroundImage=`url("${u}")`);
 if(g.appid)first([art(g,'logo'),cdn+'logo.png'],u=>{$('hlogo').src=u;$('hlogo').style.display='block';$('htitle').style.display='none'});
 $('hero').onclick=e=>{play(g);e.stopPropagation()};$('hero').onkeydown=e=>{if(e.key==='Enter')play(g)};
 const rest=list.slice(1,9);if(!rest.length)return;$('gamesec').style.display='';
 $('games').innerHTML=rest.map((x,i)=>`<div class="cov" tabindex="0" data-i="${i}" title="${esc(x.name)}"><img loading="lazy" src="${art(x,'cover')}" alt=""></div>`).join('');
 $('games').querySelectorAll('img').forEach((im,i)=>im.onerror=()=>{const x=rest[i];
  if(x.appid&&!im.dataset.c){im.dataset.c=1;im.src=`https://cdn.cloudflare.steamstatic.com/steam/apps/${x.appid}/library_600x900.jpg`;return}
  im.outerHTML=`<span>${esc(x.name)}</span>`});
 $('games').onclick=e=>{const c=e.target.closest('.cov');if(c)play(rest[+c.dataset.i])};
 $('games').onkeydown=e=>{const c=e.target.closest('.cov');if(c&&e.key==='Enter')play(rest[+c.dataset.i])}}
async function home(){
 const d=await (await fetch(api('home'))).json();window.USER=d.user;tick();
 if(d.links.length){$('linksec').style.display='';$('links').innerHTML=d.links.map(l=>`<a href="${esc(l.url)}">${esc(l.title)}<small>${esc(l.sub)}</small></a>`).join('')}
 if(d.media.length){$('medsec').style.display='';
  $('media').innerHTML=d.media.map(m=>`<div class="med" tabindex="0" data-id="${m.id}"><div class="th">${m.kind==='video'?
   `<video muted preload="metadata" src="${api('file','&id='+m.id)}#t=8"></video>`:`<img src="${api('lib_cover','&id='+m.id)}" alt="" onerror="this.outerHTML='<b>♪</b>'">`}</div>
   <div class="t">${esc(m.name)}</div><div class="m">${esc(m.folder)}</div></div>`).join('');
  $('media').onclick=e=>{const c=e.target.closest('.med');if(c)fetch(api('playfile','&id='+c.dataset.id))};
  $('media').onkeydown=e=>{const c=e.target.closest('.med');if(c&&e.key==='Enter')fetch(api('playfile','&id='+c.dataset.id))}}
 nowPlaying(d.np)}
function nowPlaying(np){$('np').style.display=np?'flex':'none';if(!np)return;
 $('npt').textContent=np.title;$('npb').textContent=np.by||'';$('npk').textContent=np.paused?'paused':'now playing';
 $('npimg').style.display=np.thumb?'':'none';if(np.thumb)$('npimg').src=np.thumb}
$('np').addEventListener('click',e=>{const b=e.target.closest('[data-m]');if(b)fetch(api('media','&do='+b.dataset.m)).then(()=>setTimeout(refreshNp,600))});
async function refreshNp(){try{nowPlaying((await (await fetch(api('home','&np=1'))).json()).np)}catch(e){}}
setInterval(refreshNp,5000);
tick();home();games();free();
</script></body></html>"""


LIB_PAGE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Library · ARCH</title><style>%CSS%
body{padding:0}
.hero{position:relative;height:min(44vh,420px);min-height:280px;overflow:hidden;background:#000}
.hero video,.hero .cover{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;opacity:.75}
.hero .cover{background-size:cover;background-position:center;filter:blur(30px) brightness(.6);transform:scale(1.2)}
.hero:after{content:"";position:absolute;inset:0;background:linear-gradient(90deg,var(--bg) 0%,color-mix(in srgb,var(--bg) 60%,transparent) 40%,transparent 75%),linear-gradient(0deg,var(--bg) 0%,transparent 50%)}
.hero .in{position:absolute;left:34px;right:34px;bottom:28px;z-index:1;display:flex;gap:24px;align-items:flex-end}
.hero .art{width:190px;height:190px;border-radius:4px;object-fit:cover;box-shadow:0 10px 40px #000;display:none;background:var(--bar)}
.hero .txt{display:flex;flex-direction:column;gap:8px;min-width:0}
.hero .kick{color:var(--dim);font-size:12px;letter-spacing:.18em;text-transform:uppercase}
.hero h1{margin:0;font-size:28px;text-shadow:0 3px 16px #000;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:70vw}
.hero .m{color:var(--info)}
.hero .acts{display:flex;gap:10px;margin-top:4px;flex-wrap:wrap}
.play{background:var(--fg);color:var(--bg);border:0;font-weight:700;padding:10px 24px;box-shadow:0 0 22px color-mix(in srgb,var(--fg) 45%,transparent)}
.play:hover{background:var(--fg);color:var(--bg);filter:brightness(1.15)}
.ghost{background:color-mix(in srgb,var(--bg) 60%,transparent);backdrop-filter:blur(6px)}
main{padding:18px 34px 60px}
.bar{position:sticky;top:0;z-index:5;background:var(--bg);padding:12px 0;margin:0 0 6px;border-bottom:1px solid color-mix(in srgb,var(--dim) 35%,transparent)}
.chip{padding:5px 12px;font-size:13px}
h2{font-size:12px;letter-spacing:.16em;text-transform:uppercase;color:var(--dim);font-weight:400;margin:24px 0 12px;display:flex;gap:12px;align-items:center}
h2 button{padding:2px 9px;font-size:11px;letter-spacing:.04em;text-transform:none}
.row{display:flex;gap:16px;overflow-x:auto;padding:4px 2px 10px}
*{scrollbar-color:color-mix(in srgb,var(--dim) 60%,transparent) transparent;scrollbar-width:thin}
.card .t{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.row .card{flex:0 0 240px}
.grid{grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:18px}
.albums{grid-template-columns:repeat(auto-fill,minmax(170px,1fr))}
.card{background:none;border:0;outline:none;cursor:pointer}
.card .thumb{border-radius:4px;box-shadow:0 0 0 1px color-mix(in srgb,var(--dim) 30%,transparent);transition:box-shadow .15s,transform .15s}
.card:hover .thumb,.card:focus-visible .thumb,.card.sel .thumb{box-shadow:0 0 0 2px var(--fg),0 8px 26px color-mix(in srgb,var(--fg) 25%,transparent);transform:translateY(-2px)}
.albums .thumb{aspect-ratio:1}
.thumb .art{background:radial-gradient(circle at 30% 25%,color-mix(in srgb,var(--fg) 22%,var(--bar)),var(--bar) 70%);font-size:40px;font-weight:700}
.thumb .art small{display:block;font-size:12px;font-weight:400;color:var(--dim);text-align:center}
.meta{padding:8px 2px 0}
.star{position:absolute;right:6px;top:4px;font-size:18px;color:#fff;text-shadow:0 1px 6px #000;opacity:0;transition:opacity .15s}
.card:hover .star,.star.on{opacity:1}.star.on{color:var(--fg)}
.tracks{display:flex;flex-direction:column;max-width:900px}
.trk{display:grid;grid-template-columns:34px 1fr auto auto;gap:14px;align-items:center;padding:7px 10px;border-radius:3px;cursor:pointer;outline:none}
.trk:hover,.trk:focus-visible{background:var(--bar)}
.trk .n{color:var(--dim);text-align:right}.trk .m{color:var(--dim);font-size:13px}
.trk .s{opacity:.25}.trk .s.on{opacity:1;color:var(--fg)}.trk:hover .s{opacity:1}
.keys{color:var(--dim);font-size:12px;margin-top:30px}
#toast{position:fixed;left:50%;bottom:26px;transform:translateX(-50%) translateY(20px);background:var(--fg);color:var(--bg);padding:8px 18px;
 font-weight:700;opacity:0;transition:all .2s;pointer-events:none;border-radius:2px}
#toast.on{opacity:1;transform:translateX(-50%) translateY(0)}
</style></head><body>
<section class="hero" id="hero"><div class="cover" id="hcov"></div><video id="hvid" muted loop playsinline></video>
 <div class="in"><img class="art" id="hart" alt=""><div class="txt"><span class="kick" id="kick">library</span><h1 id="htitle">your videos and music</h1>
 <span class="m" id="hm"></span><div class="acts" id="hacts"></div></div></div></section>
<main>
<div class="bar"><button class="chip tab on" data-k="video">videos</button><button class="chip tab" data-k="audio">music</button>
 <input type="search" id="q" placeholder="search  ( / )"><button class="chip" id="fav">★ favorites</button>
 <button class="chip" id="sort">newest</button><button class="chip" id="rescan">rescan</button></div>
<div id="msg" class="note">looking through your folders…</div><div id="out"></div>
<p class="keys">←↑→↓ move · enter play · f favorite · / search · esc back</p>
</main><div id="toast"></div>
<script>
const K='%TOKEN%';const $=id=>document.getElementById(id);
const esc=s=>String(s||'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const size=b=>b>1e9?(b/1e9).toFixed(1)+' GB':b>1e6?(b/1e6).toFixed(0)+' MB':(b/1e3).toFixed(0)+' KB';
const day=t=>new Date(t*1000).toLocaleDateString([], {month:'short',day:'numeric',year:'numeric'});
const api=(p,extra='')=>`/api/${p}?k=${K}${extra}`;
const SORTS=['newest','a to z','biggest'];
let items=[],kind='video',sort=0,favOnly=false,album=null,start=null;
function toast(t){const e=$('toast');e.textContent=t;e.classList.add('on');clearTimeout(e._t);e._t=setTimeout(()=>e.classList.remove('on'),1600)}
const playId=(id,folder)=>{fetch(api('playfile',`&id=${id}${folder?'&folder=1':''}`));toast(folder?'playing the folder':'playing')};
async function load(rescan){$('msg').textContent='looking through your folders…';
 const d=await (await fetch(api('library',rescan?'&rescan=1':''))).json();items=d.items;
 $('msg').textContent=items.length?'':'No videos or music found in '+d.roots.join(', ')+'. Add a folder with  library add <folder>  in ARCH.';
 render()}
const io=new IntersectionObserver(es=>es.forEach(e=>{if(e.isIntersecting){const v=e.target;v.src=v.dataset.src;io.unobserve(v)}}),{rootMargin:'300px'});
function pick(){const f=$('q').value.toLowerCase().trim();
 let l=items.filter(x=>x.kind===kind&&(!favOnly||x.fav)&&(!f||x.name.toLowerCase().includes(f)||x.folder.toLowerCase().includes(f)));
 return l.sort([(a,b)=>b.mtime-a.mtime,(a,b)=>a.name.localeCompare(b.name),(a,b)=>b.size-a.size][sort])}
function vcard(x){return `<div class="card" tabindex="0" data-id="${x.id}"><div class="thumb">
 <video muted preload="metadata" data-src="${api('file','&id='+x.id)}#t=8"></video><span class="star${x.fav?' on':''}" data-star="${x.id}">${x.fav?'★':'☆'}</span></div>
 <div class="meta"><span class="t">${esc(x.name)}</span><span class="m">${size(x.size)} · ${day(x.mtime)}</span></div></div>`}
function albumsOf(l){const g={};l.forEach(x=>(g[x.folder]=g[x.folder]||[]).push(x));
 return Object.entries(g).map(([folder,t])=>({folder,tracks:t.sort((a,b)=>a.name.localeCompare(b.name,undefined,{numeric:true})),
  name:folder.split(/[\\/]/).pop()||folder,mtime:Math.max(...t.map(x=>x.mtime))}))}
function acard(a,i){const w=a.name.replace(/[^\w ]/g,'').split(/\s+/).filter(Boolean);
 return `<div class="card" tabindex="0" data-album="${i}"><div class="thumb"><img loading="lazy" src="${api('lib_cover','&id='+a.tracks[0].id)}" alt="">
 </div><div class="meta"><span class="t">${esc(a.name)}</span><span class="m">${a.tracks.length} song${a.tracks.length>1?'s':''}</span></div></div>`}
function trackRows(t,numbered){return `<div class="tracks">`+t.map((x,i)=>`<div class="trk" tabindex="0" data-id="${x.id}">
 <span class="n">${numbered?i+1:'♪'}</span><span>${esc(x.name)}${numbered?'':`<br><span class="m">${esc(x.folder)}</span>`}</span>
 <span class="m">${size(x.size)}</span><span class="s${x.fav?' on':''}" data-star="${x.id}">${x.fav?'★':'☆'}</span></div>`).join('')+'</div>'}
let ALB=[];
function render(){const l=pick(),q=$('q').value.trim();let h='';
 if(kind==='video'){
  if(!q&&!favOnly&&sort===0&&l.length>4)h+=`<h2>recently added</h2><div class="row">${l.slice(0,10).map(vcard).join('')}</div>`;
  const favs=l.filter(x=>x.fav);if(favs.length&&!favOnly&&!q)h+=`<h2>favorites</h2><div class="row">${favs.map(vcard).join('')}</div>`;
  const g={};l.forEach(x=>(g[x.folder]=g[x.folder]||[]).push(x));
  h+=Object.entries(g).map(([f,xs])=>`<h2>${esc(f)} · ${xs.length}<button data-folder="${xs[0].id}">▶ play all</button></h2><div class="grid">${xs.map(vcard).join('')}</div>`).join('');
  if(!album&&l.length)heroVideo(start&&l.find(x=>x.id===start)||l[0])}
 else{
  if(album){const a=album;h+=`<h2>${esc(a.name)} · ${a.tracks.length} songs<button id="back">← all albums</button></h2>`+trackRows(a.tracks,true)}
  else if(q||favOnly){h+=`<h2>${l.length} song${l.length===1?'':'s'}</h2>`+trackRows(l,false)}
  else{ALB=albumsOf(l);if(sort===0)ALB.sort((a,b)=>b.mtime-a.mtime);else if(sort===1)ALB.sort((a,b)=>a.name.localeCompare(b.name));
   else ALB.sort((a,b)=>b.tracks.length-a.tracks.length);
   h+=`<h2>${ALB.length} album${ALB.length===1?'':'s'} · ${l.length} songs</h2><div class="grid albums">${ALB.map(acard).join('')}</div>`;
   if(ALB.length)heroAlbum(ALB[0],false)}}
 if(!l.length&&items.length)h+='<p class="note">nothing here'+(favOnly?' yet: press f on anything to make it a favorite':'')+'</p>';
 $('out').innerHTML=h;
 $('out').querySelectorAll('video[data-src]').forEach(v=>io.observe(v));
 $('out').querySelectorAll('.albums img').forEach(im=>im.onerror=()=>{const a=ALB[+im.closest('[data-album]').dataset.album];
  const w=a.name.replace(/[^\w ]/g,'').split(/\s+/).filter(Boolean);
  im.outerHTML=`<div class="art"><span>${esc((w[0]||'♪')[0]+(w[1]?w[1][0]:''))}<small>♪</small></span></div>`});
 if($('back'))$('back').onclick=()=>{album=null;render()}}
function heroVideo(x){if(!x)return;$('hart').style.display='none';$('hcov').style.backgroundImage='';
 const v=$('hvid');v.style.display='';const src=api('file','&id='+x.id);
 if(v.dataset.id!==x.id){v.dataset.id=x.id;v.src=src+'#t=30';v.play().catch(()=>{})}
 $('kick').textContent=start===x.id?'selected':'newest';$('htitle').textContent=x.name;$('hm').textContent=`${x.folder} · ${size(x.size)} · ${day(x.mtime)}`;
 $('hacts').innerHTML=`<button class="play" data-play="${x.id}">▶ Play</button><button class="ghost" data-folder="${x.id}">Play folder</button>
  <button class="ghost" data-star="${x.id}">${x.fav?'★':'☆'} Favorite</button>`}
function heroAlbum(a,open){const v=$('hvid');v.pause();v.removeAttribute('src');v.dataset.id='';v.style.display='none';
 const cov=api('lib_cover','&id='+a.tracks[0].id);const im=$('hart');
 im.onload=()=>{im.style.display='block';$('hcov').style.backgroundImage=`url("${cov}")`};im.onerror=()=>{im.style.display='none';$('hcov').style.backgroundImage=''};im.src=cov;
 $('kick').textContent=open?'album':'newest album';$('htitle').textContent=a.name;$('hm').textContent=`${a.tracks.length} songs · ${a.folder}`;
 $('hacts').innerHTML=`<button class="play" data-folder="${a.tracks[0].id}">▶ Play album</button>`+(open?'':`<button class="ghost" data-openalbum="1">Songs</button>`);
 $('hacts').dataset.albumkey=JSON.stringify(a.folder)}
async function fav(id){const r=await (await fetch(api('lib_fav','&id='+id))).json();const x=items.find(i=>i.id===id);if(x)x.fav=r.fav;
 toast(r.fav?'added to favorites':'removed from favorites');render()}
document.body.addEventListener('click',e=>{const s=e.target.closest('[data-star]');if(s){e.stopPropagation();fav(s.dataset.star);return}
 const f=e.target.closest('[data-folder]');if(f){playId(f.dataset.folder,true);return}
 const p=e.target.closest('[data-play]');if(p){playId(p.dataset.play);return}
 if(e.target.closest('[data-openalbum]')){const fo=JSON.parse($('hacts').dataset.albumkey);album=albumsOf(pick()).find(a=>a.folder===fo);heroAlbum(album,true);render();return}
 const a=e.target.closest('[data-album]');if(a){album=ALB[+a.dataset.album];heroAlbum(album,true);render();scrollTo({top:0,behavior:'smooth'});return}
 const t=e.target.closest('.trk');if(t){playId(t.dataset.id);return}
 const c=e.target.closest('.card[data-id]');if(c){if(start===c.dataset.id)playId(c.dataset.id);else{start=c.dataset.id;heroVideo(items.find(x=>x.id===start));
  document.querySelectorAll('.card.sel').forEach(x=>x.classList.remove('sel'));c.classList.add('sel')}}});
document.body.addEventListener('dblclick',e=>{const c=e.target.closest('.card[data-id]');if(c)playId(c.dataset.id)});
$('out').addEventListener('mouseover',e=>{const c=e.target.closest('.card[data-id]');if(!c)return;const v=c.querySelector('video');
 if(v&&v.dataset.src){if(!v.src)v.src=v.dataset.src;v.play().catch(()=>{});c.onmouseleave=()=>v.pause()}});
document.querySelectorAll('.tab').forEach(t=>t.onclick=()=>{kind=t.dataset.k;album=null;start=null;
 document.querySelectorAll('.tab').forEach(x=>x.classList.toggle('on',x===t));render()});
$('q').oninput=()=>{album=null;render()};$('fav').onclick=()=>{favOnly=!favOnly;$('fav').classList.toggle('on',favOnly);album=null;render()};
$('sort').onclick=()=>{sort=(sort+1)%SORTS.length;$('sort').textContent=SORTS[sort];render()};$('rescan').onclick=()=>load(true);
document.addEventListener('keydown',e=>{const a=document.activeElement;
 if(e.key==='/'&&a!==$('q')){e.preventDefault();$('q').focus();return}
 if(a===$('q')){if(e.key==='Enter'||e.key==='ArrowDown'){e.preventDefault();const f=document.querySelector('.card,.trk');if(f)f.focus()}if(e.key==='Escape')$('q').blur();return}
 if(e.key==='Escape'&&album){album=null;render();return}
 const c=a&&a.closest&&a.closest('.card,.trk');if(!c){if(e.key.startsWith('Arrow')){const f=document.querySelector('.card,.trk');if(f){e.preventDefault();f.focus()}}return}
 if(e.key==='Enter'){c.click();if(c.dataset.id&&c.classList.contains('card'))playId(c.dataset.id);return}
 if(e.key==='f'&&c.dataset.id){fav(c.dataset.id);return}
 if(!e.key.startsWith('Arrow'))return;e.preventDefault();
 const sib=[...c.parentNode.children],i=sib.indexOf(c),grid=c.parentNode.classList.contains('grid');
 const per=grid?getComputedStyle(c.parentNode).gridTemplateColumns.split(' ').length:(c.parentNode.classList.contains('row')?99:1);
 let j=i+({ArrowLeft:-1,ArrowRight:1,ArrowUp:-per,ArrowDown:per}[e.key]);
 if(per===99&&(e.key==='ArrowUp'||e.key==='ArrowDown'))j=-1;
 if(j>=0&&j<sib.length){sib[j].focus();sib[j].scrollIntoView({block:'nearest',inline:'nearest'});return}
 const all=[...document.querySelectorAll('.card,.trk')],k=all.indexOf(c);
 const n=all[k+(e.key==='ArrowDown'||e.key==='ArrowRight'?1:-1)];if(n){n.focus();n.scrollIntoView({block:'nearest'})}});
const st=new URLSearchParams(location.search);if(st.get('music')){kind='audio';document.querySelectorAll('.tab').forEach(x=>x.classList.toggle('on',x.dataset.k==='audio'))}
load(false);
</script></body></html>"""


class _HomeMediaMixin:
    # ══════════════════════════════════════════════════════════════════════════
    # Home screen and media library pages
    # ══════════════════════════════════════════════════════════════════════════

    def _now_playing(self):
        pl = self.player
        if pl and pl.get("state"):
            ps = pl["state"]
            thumb = f"https://i.ytimg.com/vi/{ps['id']}/mqdefault.jpg" if ps.get("id") and ps.get("kind") != "local" else ""
            return {"title": ps.get("title") or "a video", "by": ps.get("channel") or "", "thumb": thumb, "paused": bool(ps.get("paused"))}
        if self.np_info:
            return {"title": self.np_info.get("title", ""), "by": self.np_info.get("artist", ""), "thumb": "", "paused": False}
        return None

    def _home_payload(self, np_only=False):
        if np_only:
            return {"np": self._now_playing()}
        lib = self._library()
        media = sorted(lib["items"], key=lambda x: -x["mtime"])[:10]
        links = [{"title": b.get("title") or b["url"], "url": b["url"],
                  "sub": re.sub(r"^https?://(www\.)?", "", b["url"]).split("/")[0]}
                 for b in self.cfg.get("browser_bookmarks", [])[:12]]
        return {"user": os.environ.get("USERNAME") or os.environ.get("USER") or "", "links": links, "media": media,
                "np": self._now_playing()}

    def _lib_cover(self, h, fp):
        if fp.lower().endswith(".mp3"):
            got = id3_cover(fp)
            if got:
                return h._send(200, got[0], got[1])
        img = folder_cover(os.path.dirname(fp))
        return serve_file(h, img) if img else h._send(404, "{}")

    def _home_media_route(self, h, path, q):
        """Serves the home and library pages and their actions (called by ARCH's local web server)."""
        if path == "/home":
            return h._send(200, h._page(HOME_PAGE), "text/html; charset=utf-8")
        if path == "/library":
            return h._send(200, h._page(LIB_PAGE), "text/html; charset=utf-8")
        if path == "/api/home":
            return h._send(200, json.dumps(self._home_payload(np_only=q.get("np") == "1")))
        if path == "/api/library":
            lib = self._library(rescan=q.get("rescan") == "1")
            favs = set(self.cfg.get("lib_favs", []))
            return h._send(200, json.dumps(dict(lib, items=[dict(x, fav=x["id"] in favs) for x in lib["items"]])))
        if path == "/api/lib_cover":
            fp = self.lib_index.get(q.get("id", ""))
            return self._lib_cover(h, fp) if fp else h._send(404, "{}")
        if path == "/api/lib_fav":
            fid = q.get("id", "")
            if fid not in self.lib_index:
                return h._send(404, "{}")
            return h._send(200, json.dumps({"fav": self._toggle_list("lib_favs", fid)}))
        if path == "/api/open":
            what = {"discord": self.open_discord_app, "settings": self.open_settings, "help": self.open_help,
                    "start": self.open_start}.get(q.get("what", ""))
            if what:
                self.call(what)
            return h._send(200, "{}")
        if path == "/api/media":
            fn = {"pause": "c_pause", "next": "c_next", "prev": "c_prev"}.get(q.get("do", ""))
            if fn and hasattr(self, fn):
                self.call(lambda: self._quietly(getattr(self, fn), ""))
            return h._send(200, "{}")
        return h._send(404, "{}")
