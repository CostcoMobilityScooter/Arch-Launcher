"""ARCH · gaming: playtime tracking for every launcher, play stats, free games and deals, quiet while you play."""

# Playtime: every 15 seconds ARCH looks at running programs and matches them to installed game folders, so games from
# Epic, GOG, EA and the rest get tracked as well as Steam ones. Sessions are kept in the settings file as
# [game id, name, start time, seconds]; a session in progress is saved too, so a crash doesn't lose it.
# Deals: free games from GamerPower and Epic, Steam's front-page sales, and (if you allow it) sales on your Steam
# wishlist. Fetched in the background every 6 hours and cached in deals.json.

PLAY_IGNORE_DEFAULT = ["steam-431960", "steam-365670"]      # Wallpaper Engine and Blender run for hours but aren't play
PLAY_EXES = {"valorant": ("valorant-win64-shipping.exe",), "league of legends": ("league of legends.exe",),
             "legends of runeterra": ("lor.exe",), "2xko": ("2xko.exe",)}   # launchers that don't say where games live
DEALS_TTL = 6 * 3600
FREE_STORES = ("Epic Games Store", "Steam", "GOG")
CURRENCY = {"USD": "$", "EUR": "€", "GBP": "£", "CAD": "CA$", "AUD": "A$", "JPY": "¥", "BRL": "R$", "PLN": "zł"}


def money(cents, cur="USD"):
    sym = CURRENCY.get(cur or "USD")
    v = f"{cents / 100:,.2f}" if cur != "JPY" else f"{cents / 100:,.0f}"
    return f"{sym}{v}" if sym else f"{v} {cur}"


def play_stats(log, now=None, games=None):
    """Numbers for the stats page from sessions [gid, name, start, secs]. games: {gid: lifetime minutes} from Steam."""
    now = now or time.time()
    today = dt.date.fromtimestamp(now)
    by_day, per, hours, wdays = {}, {}, [0] * 24, [0] * 7
    year = today.year
    yr = {"minutes": 0, "days": set(), "games": {}, "longest": None}
    for gid, name, start, secs in log:
        d = dt.date.fromtimestamp(start)
        m = secs / 60
        by_day[d] = by_day.get(d, 0) + m
        p = per.setdefault(gid, {"id": gid, "name": name, "minutes": 0, "sessions": 0, "longest": 0, "last": 0,
                                 "week": 0, "month": 0})
        p["name"] = name
        p["minutes"] += m
        p["sessions"] += 1
        p["longest"] = max(p["longest"], m)
        p["last"] = max(p["last"], start + secs)
        if (today - d).days < 7:
            p["week"] += m
        if (today - d).days < 30:
            p["month"] += m
        hours[dt.datetime.fromtimestamp(start).hour] += m
        wdays[d.weekday()] += m
        if d.year == year:
            yr["minutes"] += m
            yr["days"].add(d)
            yr["games"][gid] = yr["games"].get(gid, 0) + m
            if not yr["longest"] or m > yr["longest"]["minutes"]:
                yr["longest"] = {"id": gid, "name": name, "minutes": round(m), "date": d.isoformat()}
    days = [{"date": (today - dt.timedelta(days=i)).isoformat(), "minutes": round(by_day.get(today - dt.timedelta(days=i), 0))}
            for i in range(13, -1, -1)]
    week = sum(v for d, v in by_day.items() if (today - d).days < 7)
    last_week = sum(v for d, v in by_day.items() if 7 <= (today - d).days < 14)
    streak, d = 0, today if by_day.get(today) else today - dt.timedelta(days=1)
    while by_day.get(d):
        streak += 1
        d -= dt.timedelta(days=1)
    best, run, prev = 0, 0, None
    for d in sorted(by_day):
        run = run + 1 if prev and (d - prev).days == 1 else 1
        best, prev = max(best, run), d
    for p in per.values():
        for k in ("minutes", "longest", "week", "month"):
            p[k] = round(p[k])
    top_month = sorted((p for p in per.values() if p["month"]), key=lambda p: -p["month"])[:8]
    names = {gid: p["name"] for gid, p in per.items()}
    top_year = [{"id": g, "name": names.get(g, g), "minutes": round(m)} for g, m in sorted(yr["games"].items(), key=lambda x: -x[1])[:5]]
    wd = max(range(7), key=lambda i: wdays[i]) if any(wdays) else None
    hr = max(range(24), key=lambda i: hours[i]) if any(hours) else None
    alltime = sorted(({"id": g, "minutes": int(m)} for g, m in (games or {}).items() if m), key=lambda x: -x["minutes"])[:10]
    return {"week": round(week), "last_week": round(last_week), "streak": streak, "best_streak": best,
            "sessions_week": sum(1 for _, _, s, _ in log if (today - dt.date.fromtimestamp(s)).days < 7),
            "total": round(sum(by_day.values())), "days": days, "hours": [round(h) for h in hours],
            "weekdays": [round(w) for w in wdays], "top_month": top_month, "per": per, "alltime": alltime,
            "year": {"year": year, "minutes": round(yr["minutes"]), "days": len(yr["days"]), "top": top_year,
                     "longest": yr["longest"], "weekday": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday",
                                                           "Sunday"][wd] if wd is not None else "",
                     "hour": hr}}


def parse_gamerpower(items):
    """Free-to-keep PC games on real stores, from GamerPower's giveaway list."""
    out = []
    for it in items if isinstance(items, list) else []:
        plats = str(it.get("platforms", ""))
        store = next((s for s in FREE_STORES if s in plats), None)
        if not store or str(it.get("type", "")).lower() != "game":
            continue
        title = re.sub(r"\s*\((Epic Games|Steam|GOG)\)\s*|\s*Giveaway\s*$", " ", str(it.get("title", ""))).strip()
        out.append({"title": title, "store": {"Epic Games Store": "Epic", "Steam": "Steam", "GOG": "GOG"}[store],
                    "worth": it.get("worth") if it.get("worth") not in ("N/A", None) else "",
                    "ends": it.get("end_date") if it.get("end_date") not in ("N/A", None) else "",
                    "image": it.get("image", ""), "url": it.get("open_giveaway_url") or it.get("gamerpower_url", ""),
                    "id": f"gp-{it.get('id', title)}"})
    return out


def parse_epic(data):
    """(free now, free next) from Epic's free-games feed."""
    now_l, next_l = [], []
    try:
        els = data["data"]["Catalog"]["searchStore"]["elements"]
    except (KeyError, TypeError):
        return now_l, next_l
    for x in els:
        promos = x.get("promotions") or {}
        img = next((i["url"] for t in ("OfferImageWide", "DieselStoreFrontWide", "Thumbnail") for i in x.get("keyImages", [])
                    if i.get("type") == t), "")
        slug = x.get("productSlug") or next((m.get("pageSlug") for m in ((x.get("catalogNs") or {}).get("mappings") or [])
                                              if m.get("pageType") == "productHome"), "") or ""
        slug = slug.split("/")[0]
        url = f"https://store.epicgames.com/p/{slug}" if slug else "https://store.epicgames.com/free-games"
        worth = ((x.get("price") or {}).get("totalPrice") or {}).get("fmtPrice", {}).get("originalPrice", "")
        for key, dest in (("promotionalOffers", now_l), ("upcomingPromotionalOffers", next_l)):
            for po in promos.get(key) or []:
                for o in po.get("promotionalOffers") or []:
                    if (o.get("discountSetting") or {}).get("discountPercentage") == 0:
                        dest.append({"title": x.get("title", ""), "store": "Epic", "worth": worth if worth != "0" else "",
                                     "starts": o.get("startDate", ""), "ends": o.get("endDate", ""), "image": img, "url": url,
                                     "id": f"epic-{x.get('id', '')}"})
    return now_l, next_l


DEALS_PAGE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Free games & deals · ARCH</title><style>%CSS%
body{padding:0}main{max-width:1280px;margin:0 auto;padding:30px 34px 60px}
.top{display:flex;align-items:flex-end;gap:16px;flex-wrap:wrap}.top h1{margin:0;font-size:34px}.top .sub{color:var(--dim)}
.top .r{margin-left:auto;display:flex;gap:8px}
h2{font-size:13px;letter-spacing:.16em;text-transform:uppercase;color:var(--dim);font-weight:400;margin:30px 0 12px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:16px}
.d{background:var(--bar);border-radius:5px;overflow:hidden;cursor:pointer;outline:none;position:relative;
 box-shadow:0 0 0 1px color-mix(in srgb,var(--dim) 30%,transparent);transition:transform .15s,box-shadow .15s}
.d:hover,.d:focus-visible{transform:translateY(-3px);box-shadow:0 0 0 2px var(--fg),0 10px 30px color-mix(in srgb,var(--fg) 25%,transparent)}
.d .im{aspect-ratio:16/9;background:#000 center/cover no-repeat}
.d .b{padding:10px 12px 12px}.d .t{font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.d .m{color:var(--dim);font-size:12px;margin-top:3px;display:flex;gap:8px;flex-wrap:wrap}
.tag{position:absolute;left:8px;top:8px;background:var(--fg);color:var(--bg);font-weight:700;font-size:12px;padding:2px 8px;border-radius:2px}
.tag.soon{background:var(--info)}.store{position:absolute;right:8px;top:8px;background:rgba(0,0,0,.75);color:#ddd;font-size:11px;padding:2px 7px;border-radius:2px}
s{color:var(--dim)}.pr{color:var(--fg);font-weight:700}
.empty{color:var(--dim)}
</style></head><body><main>
<div class="top"><div><h1>free games & deals</h1><div class="sub" id="sub">checking the stores…</div></div>
 <div class="r"><button id="games">← games</button><button id="refresh">refresh</button></div></div>
<div id="out"></div></main>
<script>
const K='%TOKEN%';const $=id=>document.getElementById(id);
const esc=s=>String(s||'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
function left(t){if(!t)return '';const ms=new Date(t.replace(' ','T'))-Date.now();if(isNaN(ms))return '';if(ms<0)return 'ended';
 const d=Math.floor(ms/864e5),h=Math.floor(ms/36e5)%24;return d?`${d}d ${h}h left`:`${h}h left`}
function until(t){const ms=new Date(t)-Date.now();if(isNaN(ms)||ms<0)return '';const d=Math.floor(ms/864e5);return d?`free in ${d}d`:'free soon'}
function card(x,kind){const tag=kind==='free'?'<span class="tag">FREE</span>':kind==='next'?'<span class="tag soon">NEXT</span>':
 `<span class="tag">-${x.discount}%</span>`;
 const meta=kind==='free'?[x.worth?`<s>${esc(x.worth)}</s>`:'',left(x.ends)]:kind==='next'?[until(x.starts)]:
  [`<s>${esc(x.was)}</s>`,`<span class="pr">${esc(x.now)}</span>`,x.ends?left(new Date(x.ends*1000).toISOString()):''];
 return `<div class="d" tabindex="0" data-url="${esc(x.url)}"><div class="im" style="background-image:url('${esc(x.image)}')"></div>${tag}
  <span class="store">${esc(x.store||'Steam')}</span><div class="b"><div class="t">${esc(x.title)}</div><div class="m">${meta.filter(Boolean).join(' · ')}</div></div></div>`}
function sec(title,list,kind,none){return `<h2>${title}${list.length?' · '+list.length:''}</h2>`+(list.length?`<div class="grid">${list.map(x=>card(x,kind)).join('')}</div>`:`<p class="empty">${none}</p>`)}
async function load(force){$('sub').textContent='checking the stores…';
 const d=await (await fetch(`/api/deals?k=${K}${force?'&refresh=1':''}`)).json();
 if(d.off){$('sub').textContent='Free games & deals are off. Turn them on in settings (Games).';$('out').innerHTML='';return}
 $('sub').textContent=d.at?`updated ${new Date(d.at*1000).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'})}`+(d.error?` · some stores didn't answer`:''):'couldn\'t reach the stores';
 let h=sec('free to keep right now',d.free||[],'free','nothing free right now');
 if((d.next||[]).length)h+=sec('free next on Epic',d.next,'next','');
 if(d.wishlist)h+=sec('your wishlist on sale',d.wishlist,'sale','nothing on your wishlist is on sale');
 h+=sec('top Steam sales',d.specials||[],'sale','no sales found');$('out').innerHTML=h}
$('out').addEventListener('click',e=>{const c=e.target.closest('[data-url]');if(c)fetch(`/api/open_url?k=${K}&url=${encodeURIComponent(c.dataset.url)}`)});
$('out').addEventListener('keydown',e=>{const c=e.target.closest('[data-url]');if(c&&e.key==='Enter')c.click()});
$('games').onclick=()=>location.href=`/games?k=${K}`;$('refresh').onclick=()=>load(true);
load(false);
</script></body></html>"""


STATS_PAGE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Play stats · ARCH</title><style>%CSS%
body{padding:0}main{max-width:1280px;margin:0 auto;padding:30px 34px 60px}
.top{display:flex;align-items:flex-end;gap:16px;flex-wrap:wrap}.top h1{margin:0;font-size:34px}.top .sub{color:var(--dim)}
.top .r{margin-left:auto;display:flex;gap:8px}
h2{font-size:13px;letter-spacing:.16em;text-transform:uppercase;color:var(--dim);font-weight:400;margin:30px 0 12px}
.cards{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-top:22px}
@media(max-width:900px){.cards{grid-template-columns:repeat(2,1fr)}}
.card{background:var(--bar);border-radius:5px;padding:16px 18px}
.card .v{font-size:34px;font-weight:700;line-height:1.1}.card .k{color:var(--dim);font-size:12px;letter-spacing:.1em;text-transform:uppercase}
.card .s{color:var(--dim);font-size:12px;margin-top:4px}.up{color:var(--fg)}.down{color:var(--err)}
.chart{display:flex;align-items:flex-end;gap:6px;height:170px;background:var(--bar);border-radius:5px;padding:16px 16px 30px;position:relative}
.chart .c{flex:1;display:flex;flex-direction:column;justify-content:flex-end;align-items:center;height:100%;position:relative}
.chart .bar{width:100%;background:var(--fg);border-radius:2px 2px 0 0;min-height:2px;opacity:.85;transition:height .5s}
.chart .c:hover .bar{opacity:1;box-shadow:0 0 14px var(--fg)}
.chart .l{position:absolute;bottom:-20px;font-size:10px;color:var(--dim)}
.chart .tip{position:absolute;bottom:calc(100% + 4px);font-size:11px;color:var(--fg);white-space:nowrap;display:none}
.chart .c:hover .tip{display:block}
.cols{display:grid;grid-template-columns:1.3fr 1fr;gap:22px}@media(max-width:900px){.cols{grid-template-columns:1fr}}
.g{display:flex;align-items:center;gap:12px;padding:8px 0;cursor:pointer}
.g img,.g .ph{width:46px;height:62px;object-fit:cover;border-radius:3px;background:var(--bar);flex:0 0 auto;display:grid;place-items:center;color:var(--dim)}
.g .n{flex:1;min-width:0}.g .n div{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.g .n small{color:var(--dim)}
.g .meter{height:5px;background:color-mix(in srgb,var(--dim) 30%,transparent);border-radius:3px;margin-top:6px;overflow:hidden}
.g .meter i{display:block;height:100%;background:var(--fg)}
.g .h{color:var(--info);font-variant-numeric:tabular-nums}
.wrap{position:relative;border-radius:6px;overflow:hidden;background:var(--bar);margin-top:8px;min-height:260px}
.wrap .bg{position:absolute;inset:0;background:center 25%/cover no-repeat;opacity:.45;filter:saturate(1.2)}
.wrap:after{content:"";position:absolute;inset:0;background:linear-gradient(90deg,var(--bg) 10%,transparent 85%)}
.wrap .in{position:relative;z-index:1;padding:26px 30px;display:grid;grid-template-columns:repeat(3,auto);gap:18px 40px;justify-content:start}
.wrap .in .k{color:var(--dim);font-size:12px;letter-spacing:.1em;text-transform:uppercase}.wrap .in .v{font-size:26px;font-weight:700}
.wrap h3{position:relative;z-index:1;margin:0;padding:24px 30px 0;font-size:22px}
.empty{color:var(--dim);background:var(--bar);padding:18px;border-radius:5px}
</style></head><body><main>
<div class="top"><div><h1>play stats</h1><div class="sub" id="sub">counting…</div></div>
 <div class="r"><button id="games">← games</button><button id="deals">free games & deals</button></div></div>
<div class="cards" id="cards"></div>
<h2>last 14 days</h2><div class="chart" id="days"></div>
<div class="cols"><div><h2>most played this month</h2><div id="month"></div></div>
 <div><h2>when you play</h2><div class="chart" id="hours" style="height:130px"></div>
 <h2>all-time on Steam</h2><div id="alltime"></div></div></div>
<h2 id="yrh">your year</h2><div id="year"></div>
</main>
<script>
const K='%TOKEN%';const $=id=>document.getElementById(id);
const esc=s=>String(s||'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const H=m=>m>=60?(m/60).toFixed(m>=600?0:1)+' h':Math.round(m)+' min';
const art=(id,k)=>`/api/game_art?k=${K}&id=${encodeURIComponent(id)}&kind=${k}`;
const DAY=['Sun','Mon','Tue','Wed','Thu','Fri','Sat'];
function chart(el,vals,labels,tips){const mx=Math.max(1,...vals);
 el.innerHTML=vals.map((v,i)=>`<div class="c"><span class="tip">${tips[i]}</span><div class="bar" style="height:${v/mx*100}%"></div><span class="l">${labels[i]}</span></div>`).join('')}
function cover(img){const id=img.closest('[data-id]').dataset.id,m=/^steam-(\d+)$/.exec(id);
 if(m&&!img.dataset.c){img.dataset.c=1;img.src=`https://cdn.cloudflare.steamstatic.com/steam/apps/${m[1]}/library_600x900.jpg`;return}
 img.outerHTML='<span class=ph>▦</span>'}
function row(p,val,max,sub){return `<div class="g" data-id="${esc(p.id)}"><img src="${art(p.id,'cover')}" alt="" onerror="cover(this)">
 <div class="n"><div>${esc(p.name)}</div><small>${sub}</small><div class="meter"><i style="width:${val/max*100}%"></i></div></div><span class="h">${H(val)}</span></div>`}
async function load(){const d=await (await fetch(`/api/stats?k=${K}`)).json();
 const ch=d.last_week?Math.round((d.week-d.last_week)/d.last_week*100):null;
 $('sub').textContent=d.total?`${H(d.total)} tracked by ARCH${d.tracking?'':' · tracking is off (settings → Games)'}`:
  (d.tracking?'ARCH tracks every game you play from now on, from any launcher. Play something and come back.':'Tracking is off. Turn it on in settings → Games.');
 $('cards').innerHTML=[[H(d.week),'this week',ch===null?'':`<span class="${ch>=0?'up':'down'}">${ch>=0?'▲':'▼'} ${Math.abs(ch)}%</span> vs last week`],
  [d.streak+' day'+(d.streak===1?'':'s'),'streak',`best ${d.best_streak}`],[d.sessions_week,'sessions this week',''],
  [d.playing?esc(d.playing):'—','playing now',d.playing?'tracking this session':'']].map(([v,k,s])=>
  `<div class="card"><div class="k">${k}</div><div class="v">${v}</div><div class="s">${s}</div></div>`).join('');
 chart($('days'),d.days.map(x=>x.minutes),d.days.map(x=>{const t=new Date(x.date+'T12:00');return DAY[t.getDay()][0]+t.getDate()}),
  d.days.map(x=>H(x.minutes)));
 chart($('hours'),d.hours,d.hours.map((_,i)=>i%6===0?i+':00':''),d.hours.map((m,i)=>`${i}:00 · ${H(m)}`));
 const tm=d.top_month,mx=tm.length?tm[0].month:1;
 $('month').innerHTML=tm.length?tm.map(p=>row(p,p.month,mx,`${p.sessions} session${p.sessions===1?'':'s'} · longest ${H(p.longest)}`)).join(''):'<p class="empty">nothing yet this month</p>';
 const at=d.alltime,amx=at.length?at[0].minutes:1;
 $('alltime').innerHTML=at.length?at.slice(0,6).map(p=>row(p,p.minutes,amx,'lifetime')).join(''):'<p class="empty">no Steam playtime found</p>';
 const y=d.year;$('yrh').textContent=`your ${y.year}`;
 if(!y.minutes){$('year').innerHTML='<p class="empty">your year in games fills in as you play</p>'}else{const t=y.top[0];
  $('year').innerHTML=`<div class="wrap"><div class="bg" style="background-image:url('${art(t.id,'hero')}')${/^steam-\d+$/.test(t.id)?`,url('https://cdn.cloudflare.steamstatic.com/steam/apps/${t.id.slice(6)}/library_hero.jpg')`:''}"></div><h3>#1 · ${esc(t.name)} · ${H(t.minutes)}</h3><div class="in">
  <div><div class="k">played</div><div class="v">${H(y.minutes)}</div></div><div><div class="k">days you played</div><div class="v">${y.days}</div></div>
  <div><div class="k">longest session</div><div class="v">${y.longest?H(y.longest.minutes):'—'}</div></div>
  <div><div class="k">favorite day</div><div class="v">${y.weekday||'—'}</div></div><div><div class="k">peak hour</div><div class="v">${y.hour===null?'—':y.hour+':00'}</div></div>
  <div><div class="k">top 5</div><div style="color:var(--dim)">${y.top.map((g,i)=>`${i+1}. ${esc(g.name)} <span style="color:var(--info)">${H(g.minutes)}</span>`).join('<br>')}</div></div></div></div>`}
 document.querySelectorAll('.g').forEach(e=>e.onclick=()=>location.href=`/games?k=${K}&id=${encodeURIComponent(e.dataset.id)}`)}
$('games').onclick=()=>location.href=`/games?k=${K}`;$('deals').onclick=()=>location.href=`/deals?k=${K}`;
load();setInterval(load,60000);
</script></body></html>"""


class _GamingMixin:
    # ══════════════════════════════════════════════════════════════════════════
    # Playtime tracking
    # ══════════════════════════════════════════════════════════════════════════

    def _play_ignored(self):
        return set(self.cfg.get("play_ignore", PLAY_IGNORE_DEFAULT))

    def _play_targets(self):
        """[(folder prefix or None, exe names, gid, game)], rebuilt every 10 minutes from the scanned library."""
        now = time.time()
        if getattr(self, "_play_map", None) and now - self._play_map_at < 600:
            return self._play_map
        if self.steam_cache is None or self.other_games is None:
            if now - getattr(self, "_play_scan_asked", 0) > 300:
                self._play_scan_asked = now
                self.all_games(lambda games: None)
            return getattr(self, "_play_map", None) or []
        root = ((self.steam_cache or {}).get("data") or {}).get("root")
        steam = [dict(g, source="steam", root=root) for g in ((self.steam_cache or {}).get("data") or {}).get("games", [])]
        out, ignore = [], self._play_ignored()
        for g in steam + list(self.other_games or []):
            gid = game_id(g)
            if gid in ignore:
                continue
            folder = self._game_folder(g)
            if folder and len(os.path.abspath(folder)) > 4:          # never a whole drive
                out.append((os.path.normcase(os.path.abspath(folder)) + os.sep, (), gid, g))
            elif g["name"].lower() in PLAY_EXES:
                out.append((None, PLAY_EXES[g["name"].lower()], gid, g))
        self._play_map, self._play_map_at = out, now
        return out

    def _play_tick(self, now):
        """Every 15 s: which games are running? (the process scan runs off the UI thread)"""
        if not psutil or not self.cfg.get("play_track", True) or getattr(self, "_play_busy", False):
            return
        if not getattr(self, "_play_restored", False):
            self._play_restored = True
            self._play_close_stale(now)
        targets = self._play_targets()
        if not targets:
            return
        self._play_busy = True

        def work():
            running = {}
            try:
                for p in psutil.process_iter(["exe", "name"]):
                    exe = p.info.get("exe") or ""
                    if not exe:
                        continue
                    ne, nm = os.path.normcase(exe), (p.info.get("name") or "").lower()
                    for folder, exes, gid, g in targets:
                        if (folder and ne.startswith(folder)) or (exes and nm in exes):
                            running[gid] = g
                            break
            except Exception:
                pass
            self.call(self._play_update, running, time.time())
        threading.Thread(target=work, daemon=True).start()

    def _play_update(self, running, now):
        self._play_busy = False
        active = self.cfg.setdefault("play_active", {})
        changed = False
        for gid, g in running.items():
            if gid not in active:
                active[gid] = [g["name"], int(now), int(now)]
                changed = True
                self._play_started(gid, g)
            else:
                active[gid][2] = int(now)
            s = getattr(self, "_game_session", None)
            if not s or not s.get("alive", True) or s["game"].get("name") != g["name"] and not running.get(game_id(s["game"])):
                self._game_session = {"game": g, "since": now - 100, "alive": True, "checked": now, "auto": True}
        for gid in [k for k in active if k not in running]:
            if now - active[gid][2] > 45:
                self._play_end(gid, active.pop(gid))
                changed = True
        if changed or now - getattr(self, "_play_saved", 0) > 120:
            self._play_saved = now
            self.save()

    def _play_close_stale(self, now):
        """Sessions still open from last time ARCH ran (it closed, or crashed): file them up to when they were last seen."""
        active = self.cfg.get("play_active") or {}
        for gid in list(active):
            if now - active[gid][2] > 180:
                self._play_end(gid, active.pop(gid), quiet=True)
        self.save()

    def _quiet_gaming(self):
        return bool(self.cfg.get("play_active")) and self.cfg.get("game_quiet", True)

    def _play_started(self, gid, g):
        self.event(f"playing {g['name']}", "info")

    def _play_end(self, gid, rec, quiet=False):
        name, start, seen = rec
        secs = max(0, seen - start)
        if secs >= 120:
            log = self.cfg.setdefault("play_log", [])
            log.append([gid, name, int(start), int(secs)])
            del log[:-20000]
            self.bump("play_sessions")
        if quiet:
            return
        self.event(f"played {name} for {self._fmt_play(secs / 60)}", "info")
        if self.cfg.get("play_active"):
            return                                                  # still playing something else
        if secs >= 600 and self.cfg.get("play_recap", True):
            st = play_stats(self.cfg.get("play_log", []))
            body = f"this week {self._fmt_play(st['week'])}" + (f" · {st['streak']}-day streak" if st["streak"] > 1 else "")
            self.toast(f"{name} · {self._fmt_play(secs / 60)}", body, "▶")
        held = getattr(self, "_held_toasts", [])
        if held:
            self._held_toasts = []
            if len(held) == 1:
                self.toast(*held[0])
            else:
                self.toast(f"{len(held)} notifications while you played", "click to see them", "◈")

    @staticmethod
    def _fmt_play(m):
        m = int(round(m))
        return f"{m // 60} h {m % 60:02d} min" if m >= 60 else f"{m} min"

    def _play_minutes(self):
        """{gid: (tracked minutes, last end time)} for the games library."""
        out = {}
        for gid, _, start, secs in self.cfg.get("play_log", []):
            m, last = out.get(gid, (0, 0))
            out[gid] = (m + secs / 60, max(last, start + secs))
        for gid, (name, start, seen) in (self.cfg.get("play_active") or {}).items():
            m, last = out.get(gid, (0, 0))
            out[gid] = (m + (seen - start) / 60, max(last, seen))
        return out

    def _stats_payload(self):
        self._games_payload()                                        # also lets the page show each game's cover
        games = list(getattr(self, "_games_by_id", {}).values())
        steam = {game_id(g): g.get("minutes", 0) for g in games if g.get("source", "steam") == "steam"}
        ignore = self._play_ignored()
        log = [e for e in self.cfg.get("play_log", []) if e[0] not in ignore]
        log += [[gid, n, s, seen - s] for gid, (n, s, seen) in (self.cfg.get("play_active") or {}).items() if seen - s >= 60]
        st = play_stats(log, games={k: v for k, v in steam.items() if k not in ignore})
        names = {game_id(g): g["name"] for g in games}
        for a in st["alltime"]:
            a["name"] = names.get(a["id"], a["id"])
        st.pop("per", None)
        active = self.cfg.get("play_active") or {}
        st["playing"] = ", ".join(v[0] for v in active.values())
        st["tracking"] = bool(self.cfg.get("play_track", True)) and bool(psutil)
        return st

    # ══════════════════════════════════════════════════════════════════════════
    # Free games and deals
    # ══════════════════════════════════════════════════════════════════════════

    DEALS_FILE = os.path.join(DATA_DIR, "deals.json")

    def _deals_cached(self):
        if getattr(self, "_deals_mem", None) is None:
            try:
                with open(self.DEALS_FILE, encoding="utf-8") as f:
                    self._deals_mem = json.load(f)
            except (OSError, ValueError):
                self._deals_mem = {}
        return self._deals_mem

    def _get_json(self, url, timeout=15):
        return json.loads(self._http_get(url, timeout=timeout).decode("utf-8", "replace"))

    def _deals_fetch(self):
        """Asks the stores (runs on a background thread). Returns the new deals dict."""
        out, errors = {"at": int(time.time()), "free": [], "next": [], "specials": []}, []
        free = []
        try:
            free += parse_gamerpower(self._get_json("https://www.gamerpower.com/api/giveaways?platform=pc&type=game&sort-by=date"))
        except Exception as e:
            errors.append(f"gamerpower: {e}")
        try:
            now_l, next_l = parse_epic(self._get_json(
                "https://store-site-backend-static.ak.epicgames.com/freeGamesPromotions?locale=en-US"))
            key = lambda t: re.sub(r"\W", "", t.lower())
            epic = {key(x["title"]) for x in now_l}                  # Epic's own listing wins over GamerPower's copy
            free = now_l + [f for f in free if key(f["title"]) not in epic]
            out["next"] = next_l
        except Exception as e:
            errors.append(f"epic: {e}")
        out["free"] = free[:24]
        try:
            items = self._get_json("https://store.steampowered.com/api/featuredcategories?l=english")["specials"]["items"]
            out["specials"] = [{"title": x["name"], "discount": x.get("discount_percent", 0), "store": "Steam",
                                "was": money(x.get("original_price") or 0, x.get("currency")),
                                "now": money(x.get("final_price") or 0, x.get("currency")),
                                "ends": x.get("discount_expiration") or 0, "image": x.get("large_capsule_image") or x.get("header_image", ""),
                                "url": f"https://store.steampowered.com/app/{x['id']}", "appid": x["id"]}
                               for x in items if x.get("discount_percent")]
        except Exception as e:
            errors.append(f"steam: {e}")
        sid = (((self.steam_cache or {}).get("data") or {}).get("steamid") or "")
        if self.cfg.get("deals_wishlist", True) and sid.isdigit():
            try:
                w = self._get_json(f"https://api.steampowered.com/IWishlistService/GetWishlist/v1/?steamid={sid}")
                ids = [i["appid"] for i in sorted((w.get("response") or {}).get("items", []), key=lambda i: i.get("priority", 0))][:150]
                sale = []
                for k in range(0, len(ids), 50):
                    inp = {"ids": [{"appid": a} for a in ids[k:k + 50]], "context": {"language": "english"},
                           "data_request": {"include_assets": True}}
                    r = self._get_json("https://api.steampowered.com/IStoreBrowseService/GetItems/v1/?input_json=" +
                                       urllib.parse.quote(json.dumps(inp)))
                    for it in (r.get("response") or {}).get("store_items", []):
                        bp = it.get("best_purchase_option") or {}
                        if bp.get("discount_pct"):
                            a = it.get("appid")
                            sale.append({"title": it.get("name", ""), "discount": bp["discount_pct"], "store": "Steam",
                                         "was": bp.get("formatted_original_price", ""), "now": bp.get("formatted_final_price", ""),
                                         "ends": int(bp.get("active_discounts", [{}])[0].get("discount_end_date", 0) or 0)
                                         if bp.get("active_discounts") else 0,
                                         "image": f"https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/{a}/header.jpg",
                                         "url": f"https://store.steampowered.com/app/{a}", "appid": a})
                out["wishlist"] = sorted(sale, key=lambda s: -s["discount"])
            except Exception as e:
                errors.append(f"wishlist: {e}")
        if errors:
            out["error"] = "; ".join(errors)
        if not out["free"] and not out["specials"] and errors:
            old = self._deals_cached()
            if old.get("at"):                                       # offline: keep what we had
                return dict(old, error=out["error"])
        try:
            os.makedirs(DATA_DIR, exist_ok=True)
            with open(self.DEALS_FILE + ".tmp", "w", encoding="utf-8") as f:
                json.dump(out, f)
            os.replace(self.DEALS_FILE + ".tmp", self.DEALS_FILE)
        except OSError:
            pass
        self._deals_mem = out
        return out

    def _deals(self, force=False):
        if not self.cfg.get("deals", True):
            return {"off": True}
        d = self._deals_cached()
        if force or not d.get("at") or time.time() - d["at"] > DEALS_TTL:
            d = self._deals_fetch()
            self.call(self._deals_announce, d)
        return d

    def _deals_tick(self, now):
        if not self.cfg.get("deals", True) or getattr(self, "_deals_busy", False) or now - self.launch_time < 60:
            return
        d = self._deals_cached()
        if d.get("at") and now - d["at"] < DEALS_TTL:
            return
        if now - getattr(self, "_deals_tried", 0) < 1800:
            return
        self._deals_busy, self._deals_tried = True, now

        def work():
            try:
                d = self._deals_fetch()
                self.call(self._deals_announce, d)
            except Exception:
                self._log_error()
            finally:
                self._deals_busy = False
        threading.Thread(target=work, daemon=True).start()

    def _deals_announce(self, d):
        """A toast for free games you haven't been told about (not on the very first check)."""
        seen = self.cfg.get("deals_seen")
        ids = [f["id"] for f in d.get("free", [])]
        if seen is None:
            self.cfg["deals_seen"] = ids
            self.save()
            return
        new = [f for f in d.get("free", []) if f["id"] not in seen]
        if not new:
            return
        self.cfg["deals_seen"] = (seen + [f["id"] for f in new])[-300:]
        self.save()
        if self.cfg.get("deals_notify", True):
            f = new[0]
            self.toast(f"Free on {f['store']}: {f['title']}" if len(new) == 1 else f"{len(new)} new free games",
                       f"keep it forever · type deals" if len(new) == 1 else ", ".join(x["title"] for x in new[:3]), "★")

    # ══════════════════════════════════════════════════════════════════════════
    # Pages and commands
    # ══════════════════════════════════════════════════════════════════════════

    def _gaming_route(self, h, path, q):
        if path == "/stats":
            return h._send(200, h._page(STATS_PAGE), "text/html; charset=utf-8")
        if path == "/deals":
            return h._send(200, h._page(DEALS_PAGE), "text/html; charset=utf-8")
        if path == "/api/stats":
            return h._send(200, json.dumps(self._stats_payload()))
        if path == "/api/deals":
            if q.get("lite") == "1":                                # home screen: never wait for the network
                d = self._deals_cached() if self.cfg.get("deals", True) else {"off": True}
                if not d.get("at") and not d.get("off"):
                    self.call(self._deals_tick, time.time() + 10 ** 6)
                return h._send(200, json.dumps({"free": d.get("free", [])[:6], "off": d.get("off", False)}))
            return h._send(200, json.dumps(self._deals(force=q.get("refresh") == "1")))
        if path == "/api/open_url":
            url = q.get("url", "")
            if re.match(r"^https://([\w-]+\.)*(epicgames\.com|steampowered\.com|gamerpower\.com|gog\.com)/", url):
                self.call(open_target, url)
            return h._send(200, "{}")
        return h._send(404, "{}")

    @command("stats", "your play stats: hours this week, streaks, most played, your year in games",
             "stats | stats list", group="Games", aliases=("playtime",), complete=lambda a, h: ["list"])
    def c_stats(self, arg):
        if arg.strip() != "list" and self.player_backend():
            self.open_browser(self._hub_url("/stats"))
            return
        log = [e for e in self.cfg.get("play_log", []) if e[0] not in self._play_ignored()]
        st = play_stats(log)
        if not log:
            self.line("No sessions yet. ARCH tracks every game you play from now on, from any launcher.", "dim")
            return
        ch = f" ({'+' if st['week'] >= st['last_week'] else '-'}{abs(st['week'] - st['last_week']) / 60:.1f} h vs last week)" \
            if st["last_week"] else ""
        self.kv("this week", self._fmt_play(st["week"]) + ch)
        self.kv("streak", f"{st['streak']} day{'s' if st['streak'] != 1 else ''} (best {st['best_streak']})")
        self.kv("tracked", self._fmt_play(st["total"]))
        if st["top_month"]:
            self.line("most played this month", "dim")
            top = st["top_month"][0]["month"] or 1
            for p in st["top_month"][:6]:
                self.w(f"  {p['name'][:28]:<30}", "info")
                self.w(f"{'█' * max(1, round(p['month'] / top * 20)):<22}", None)
                self.w(f"{self._fmt_play(p['month'])}\n", "dim")

    @command("deals", "free games to keep and sales: Epic, Steam, GOG and your Steam wishlist",
             "deals | deals list | deals refresh", group="Games", aliases=("free",), complete=lambda a, h: ["list", "refresh"])
    def c_deals(self, arg):
        sub = arg.strip()
        if sub not in ("list", "refresh") and self.player_backend():
            self.open_browser(self._hub_url("/deals"))
            return
        if not self.cfg.get("deals", True):
            self.line("Free games & deals are off. Turn them on in settings (Games).", "dim")
            return
        self.line("Checking the stores…", "dim")

        def work():
            d = self._deals(force=sub == "refresh")

            def show():
                for f in d.get("free", []):
                    self.w("  FREE ", "good")
                    self.w(f"{f['title'][:40]:<42}", "info")
                    self.w(f"{f['store']}" + (f" · was {f['worth']}" if f.get("worth") else "") + "\n", "dim")
                for s in (d.get("wishlist") or [])[:10]:
                    self.w(f"  -{s['discount']:>2}% ", "good")
                    self.w(f"{s['title'][:40]:<42}", "info")
                    self.w(f"{s['now']} (wishlist)\n", "dim")
                if not d.get("free") and not d.get("wishlist"):
                    self.line("Nothing free right now." if d.get("at") else "Couldn't reach the stores.", "dim")
            self.call(show)
        threading.Thread(target=work, daemon=True).start()
