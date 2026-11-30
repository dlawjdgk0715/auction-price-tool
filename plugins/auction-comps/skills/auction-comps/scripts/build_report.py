"""data.json -> 경매 매각사례 보고서(index.html). 매매사례 보고서와 같은 디자인.

  python build_report.py <조사폴더>/data.json
  보기: 검색 서버(server.py)에서 사건번호로 검색, 또는 python -m http.server 8765 -d <조사폴더>

data.json 스키마는 reference/data_schema.md 참고. 금액 단위는 모두 '원'.
"""
from __future__ import annotations

import datetime as dt
import html
import json
import statistics
import sys
from pathlib import Path

from common import haversine_m, load_keys

YEAR_TOL = 5   # 연식 유사(년)
NEAR_M = 1000  # 입지 유사: 대상과 거리(m)
PYEONG = 3.3058


def _year(d) -> int | None:
    try:
        return int(str(d)[:4])
    except (TypeError, ValueError):
        return None


def _med(xs):
    xs = [x for x in xs if x]
    return statistics.median(xs) if xs else None


def prepare(data: dict, folder: Path) -> dict:
    """화면에 필요한 값만 계산해서 넘긴다(계산은 여기, 그리기는 JS)."""
    t = data["target"]
    ty = _year(t.get("approval_date"))
    comps = []
    for c in data.get("comps", []):
        bid, ap, dep = c.get("winning_bid"), c.get("appraisal"), int(c.get("assumed_deposit") or 0)
        cy = _year(c.get("approval_date"))
        dist = round(haversine_m(t["lat"], t["lng"], c["lat"], c["lng"]))
        comps.append({
            "case_no": c.get("case_no"), "source": c.get("source"), "address": c.get("address"), "lat": c["lat"], "lng": c["lng"],
            "date": c.get("sale_date"), "appraisal": ap, "bid": bid, "deposit": dep, "est": (bid + dep) if bid else None,
            "ratio": round((bid + dep) / ap, 3) if bid and ap else None, "bidders": c.get("bidders"),
            "pyeong": round(c["area_m2"] / PYEONG, 1) if c.get("area_m2") else None, "year": cy,
            "age": None if not (ty and cy) else abs(ty - cy), "dist": dist, "floor": c.get("floor"),
            "check": c.get("court_check"), "note": (c.get("note") or "").strip(" ·"),
        })
    pend = [{**p, "dist": round(haversine_m(t["lat"], t["lng"], p["lat"], p["lng"]))} for p in data.get("pending", [])]
    if t.get("sale_date"):
        d = dt.date.fromisoformat(t["sale_date"]); mon = d - dt.timedelta(days=d.weekday())
        for p in pend:
            p["same_week"] = bool(p.get("sale_date")) and mon.isoformat() <= p["sale_date"] <= (mon + dt.timedelta(days=4)).isoformat()
    trades, market = [], None
    fn = data.get("area_trades_file")
    if fn and (folder / fn).exists():
        months = data.get("area_trades_months", 6)
        cut = (dt.date.today() - dt.timedelta(days=30 * months)).isoformat()
        trades = [x for x in json.loads((folder / fn).read_text(encoding="utf-8"))["trades"] if x["date"] >= cut]
        sim = [x for x in trades if x["dist_m"] <= NEAR_M and (not ty or not x.get("build_year") or abs(x["build_year"] - ty) <= YEAR_TOL)]
        ppp = _med([x["ppp"] for x in sim]); tpy = (t.get("area_m2") or 0) / PYEONG
        market = {"months": months, "n": len(sim), "ppp": ppp, "est": round(ppp * tpy) if ppp and tpy else None,
                  "jr": _med([x.get("jeonse_ratio") for x in sim]), "dong": (json.loads((folder / fn).read_text(encoding="utf-8")).get("dongs") or [""])[0]}
    ratios = [c["ratio"] for c in comps if c["ratio"]]
    return {"target": t, "hub_names": data.get("hub_names") or list((t.get("hubs") or {})), "comps": comps, "pending": pend,
            "trades": trades, "market": market, "notes": data.get("notes", []),
            "stats": {"n": len(ratios), "med": _med(ratios), "min": min(ratios) if ratios else None, "max": max(ratios) if ratios else None},
            "generated": dt.datetime.now().strftime("%Y-%m-%d %H:%M")}


def render(data: dict, folder: Path) -> str:
    d = prepare(data, folder)
    return (TEMPLATE.replace("__TITLE__", html.escape(f"{d['target'].get('case_no', '')} 매각사례 조사"))
            .replace("__Q__", html.escape(d["target"].get("case_no", "")))
            .replace("__DATA__", json.dumps(d, ensure_ascii=False).replace("</", "<\\/"))
            .replace("__KEY__", html.escape(load_keys().get("KAKAO_JS_KEY", ""))))


def build(path: Path) -> Path:
    out = path.parent / "index.html"
    out.write_text(render(json.loads(path.read_text(encoding="utf-8")), path.parent), encoding="utf-8")
    return out


TEMPLATE = r"""<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>__TITLE__</title>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/static/pretendard.min.css">
<style>
:root{--bg:#f4f6fa;--card:#fff;--fg:#141a26;--sub:#4b5565;--mu:#8a93a3;--line:#e6e9ef;--soft:#f1f4f9;--ac:#2a78d6;--acs:#e6f0fc;--red:#e5454b;--grn:#14a06f;--hl:#fff7d6;
 --g:#14a06f;--gs:#e3f6ee;--a:#c98000;--as:#fdf2dc;--r:#d64550;--rs:#fde8ea}
@media (prefers-color-scheme:dark){:root{--bg:#0f131a;--card:#171c25;--fg:#e9edf4;--sub:#b5bdcb;--mu:#7d8697;--line:#262d3a;--soft:#1d2330;--acs:#1c2a4d;--hl:#3a3420;--gs:#123227;--as:#3a2c10;--rs:#3a1a1e}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.5 Pretendard,"Malgun Gothic",sans-serif}.n{font-variant-numeric:tabular-nums}
header,.wrap{max-width:1440px;margin:auto;padding:0 24px}header{padding-top:20px}
.srch{display:flex;gap:8px;max-width:720px}.srch input{flex:1;min-width:0;border:1.5px solid var(--line);border-radius:12px;padding:11px 14px;font:700 18px Pretendard,sans-serif;background:var(--card);color:var(--fg)}
.srch input:focus{outline:none;border-color:var(--ac);box-shadow:0 0 0 3px var(--acs)}.srch button{border:0;border-radius:12px;padding:0 20px;background:var(--ac);color:#fff;font:700 15px Pretendard,sans-serif;cursor:pointer}
h1{font-size:21px;font-weight:800;margin:18px 0 2px}.sub{color:var(--mu);font-size:13px}
.wrap{display:flex;flex-direction:column;gap:16px;padding-top:14px;padding-bottom:40px}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px}
.kpis{display:grid;grid-template-columns:repeat(5,1fr);gap:12px}@media(max-width:1100px){.kpis{grid-template-columns:repeat(2,1fr)}}
.kpi{padding:13px 15px}.kpi small{color:var(--mu);font-size:12px}.kpi b{display:block;font-size:20px;font-weight:800;margin-top:2px}.kpi i{font-style:normal;color:var(--mu);font-size:12px}
.two{display:grid;grid-template-columns:340px minmax(0,1fr);gap:16px;align-items:start}@media(max-width:980px){.two{grid-template-columns:1fr}}
.info{padding:16px}.info h3,.th b{font-size:15px;margin:0}.info .sec{border-top:1px solid var(--line);padding-top:12px;margin-top:12px}.info .sec:first-of-type{border:0;margin-top:8px;padding-top:0}
.kv{display:grid;grid-template-columns:86px 1fr;gap:4px 10px;font-size:13px}.kv span{color:var(--mu)}
.note{background:var(--soft);border-radius:10px;padding:8px 10px;font-size:12.5px;color:var(--sub);margin-top:8px}
.mapc{position:relative;overflow:hidden}#map{height:560px}#nomap{display:none;padding:28px;text-align:center;color:var(--mu)}
.lg{position:absolute;left:12px;bottom:12px;z-index:5;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:7px 10px;font-size:12px;display:flex;gap:12px;align-items:center}
.lg i{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:4px;vertical-align:-1px}.lg label{color:var(--sub)}
.th{display:flex;justify-content:space-between;align-items:center;padding:13px 16px;border-bottom:1px solid var(--line);gap:10px;flex-wrap:wrap}.th small{color:var(--mu);margin-left:6px}
.sc{overflow-x:auto}table{width:100%;border-collapse:collapse;font-size:13px}
th{background:var(--soft);color:var(--mu);font-size:12px;font-weight:600;text-align:left;padding:9px 12px;white-space:nowrap}.r{text-align:right}
td{padding:10px 12px;border-bottom:1px solid var(--line);white-space:nowrap;vertical-align:middle}tbody tr{cursor:pointer}tbody tr:hover td{background:var(--soft)}tbody tr.hl td{background:var(--hl)}
.t2{font-size:11.5px;color:var(--mu)}.pr{font-weight:800}
.pl{display:inline-block;min-width:48px;text-align:center;font-weight:700;font-size:12px;padding:2px 8px;border-radius:999px}.pl.g{background:var(--gs);color:var(--g)}.pl.a{background:var(--as);color:var(--a)}.pl.r{background:var(--rs);color:var(--r)}
.bd{display:inline-block;font-size:11px;font-weight:700;padding:1px 7px;border-radius:999px;background:var(--soft);color:var(--sub);margin-left:4px}.bd.ok{background:var(--gs);color:var(--g)}
.btn{border:1px solid var(--line);background:var(--soft);color:var(--sub);border-radius:9px;padding:6px 11px;font:600 12.5px Pretendard,sans-serif;text-decoration:none}
.notes{padding:14px 18px;color:var(--sub);font-size:12.5px}.notes li{margin:3px 0}
.pin{cursor:pointer;line-height:0;filter:drop-shadow(0 1px 2px rgba(0,0,0,.35))}
.chip{background:#fff;border:1.5px solid var(--ac);color:var(--ac);font:800 11px Pretendard,sans-serif;padding:1px 6px;border-radius:999px;white-space:nowrap}
.tl{background:#fff;border:1.5px solid var(--red);color:#141a26;border-radius:8px;padding:3px 8px;font:600 12px Pretendard,sans-serif;white-space:nowrap}.tl b{color:var(--red)}
.dc{background:#fff;color:#141a26;border-radius:12px;padding:12px 14px;min-width:240px;box-shadow:0 6px 20px rgba(0,0,0,.2);font:12.5px/1.6 Pretendard,sans-serif;position:relative}
.dc h4{margin:0 18px 4px 0;font-size:14px}.dc .x{position:absolute;right:10px;top:4px;cursor:pointer;color:#8a93a3;font-size:16px}.dc div{display:flex;justify-content:space-between;gap:12px;border-top:1px dashed #e6e9ef}
</style></head><body>
<header><form class="srch" action="/" method="get"><input name="q" value="__Q__" placeholder="사건번호(예: 2025-62771) 또는 동 이름 + 빌라/아파트" autocomplete="off"><button>검색</button></form>
<h1 id="h1"></h1><div class="sub" id="sub"></div></header>
<div class="wrap">
 <div class="kpis" id="kp"></div>
 <div class="two"><div class="card info" id="info"></div>
  <div class="card mapc"><div id="map"></div><div id="nomap">지도를 불러오지 못했어요(카카오 키·도메인 http://localhost:8765 확인).</div>
   <div class="lg"><span><i style="background:var(--red)"></i>본건</span><span><i style="background:var(--ac)"></i>매각사례 (숫자=매각가율)</span><label><input type="checkbox" id="oT" checked> <i style="background:var(--grn)"></i>일반 매매</label></div></div></div>
 <div class="card"><div class="th"><div><b>인근 매각사례</b><small id="cm"></small></div><span class="t2">매각가율 = (낙찰가 + 낙찰자 인수보증금) ÷ 감정가</span></div>
  <div class="sc"><table><thead><tr><th>매각일</th><th>사건번호</th><th class="r">감정가</th><th class="r">낙찰가</th><th class="r">매각가율</th><th class="r">전용</th><th class="r">준공</th><th class="r">거리</th><th>비고</th></tr></thead><tbody id="ct"></tbody></table></div></div>
 <div class="card" id="pendCard" style="display:none"><div class="th"><b>인근 진행 예정 물건</b></div><div class="sc"><table><thead><tr><th>매각기일</th><th>사건번호</th><th class="r">감정가</th><th class="r">최저가</th><th class="r">거리</th><th>비고</th></tr></thead><tbody id="pt"></tbody></table></div></div>
 <div class="card" id="mkCard" style="display:none"><div class="th"><div><b>인근 일반 매매사례</b><small id="mm"></small></div><a class="btn" id="mkLink">이 동네 매매사례 자세히 보기 →</a></div>
  <div class="sc"><table><thead><tr><th>거래일</th><th>건물</th><th class="r">거래가</th><th class="r">전용</th><th class="r">층</th><th class="r">준공</th><th class="r">거리</th></tr></thead><tbody id="mt"></tbody></table></div></div>
 <div class="card notes"><b>메모</b><ul id="nt"></ul></div>
</div>
<script>
const D=__DATA__,T=D.target,$=i=>document.getElementById(i),YR=new Date().getFullYear();
const won=v=>{if(v==null)return'-';if(v===0)return'없음';const m=Math.round(v/1e4),e=m/1e4|0,r=m%1e4;return e?e+'억'+(r?' '+r.toLocaleString()+'만':''):r.toLocaleString()+'만'};
const pct=v=>v==null?'-':Math.round(v*100)+'%',km=m=>m>=1000?(m/1000).toFixed(1)+'km':m+'m',esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const pl=v=>v==null?'-':`<span class="pl ${v<.5?'g':v<.7?'a':'r'}">${pct(v)}</span>`;
const dday=s=>{if(!s)return'';const n=Math.ceil((new Date(s)-new Date(new Date().toDateString()))/864e5);return n>0?'D-'+n:n===0?'D-day':'종료'};
// ---------- 머리말·요약 ----------
$('h1').textContent=`${T.case_no} · ${T.address}`;
$('sub').textContent=`${T.court||''} · 매각기일 ${T.sale_date||'-'} (${dday(T.sale_date)}) · 생성 ${D.generated}`;
const M=D.market,S=D.stats,ty=+(T.approval_date||'').slice(0,4)||null;
$('kp').innerHTML=[['감정가',won(T.appraisal),''],['최저가',won(T.min_price),T.appraisal?`감정가의 ${pct(T.min_price/T.appraisal)}`:''],
 ['인근 매각가율(중간)',pct(S.med),S.n?`${S.n}건 · ${pct(S.min)}~${pct(S.max)}`:''],
 ['환산 시세',M&&M.est?won(M.est):'-',M&&M.est&&T.min_price?`최저가 = 시세의 ${pct(T.min_price/M.est)}`:'일반 매매 기준'],
 ['인수보증금',won(T.assumed_deposit??null),'낙찰자가 떠안는 금액(추정)']].map(([l,v,s])=>`<div class="card kpi"><small>${l}</small><b class="n">${v}</b><i>${s}</i></div>`).join('');
// ---------- 본건 정보 ----------
const P=T.poi||{},H=T.hubs||{};
$('info').innerHTML=`<h3>본건 정보</h3><div class="sec kv">
 <span>준공</span><b>${T.approval_date||'-'}${ty?` <span class="t2">(${YR-ty}년차)</span>`:''}</b>
 <span>층</span><b>${T.floor??'-'}층 / ${T.total_floors??'-'}층</b><span>전용</span><b>${T.area_m2?`${(T.area_m2/3.3058).toFixed(1)}평 <span class="t2">${T.area_m2}㎡</span>`:'-'}</b>
 <span>엘리베이터</span><b>${T.elevator===true?'있음':T.elevator===false?'없음':'미확인'}</b><span>주차</span><b>${esc(T.parking||'미확인')}</b>
 <span>방·화장실</span><b>${T.rooms!=null?`방${T.rooms} 화${T.baths}`:'미확인'}</b></div>
 ${T.note?`<div class="note">${esc(T.note)}</div>`:''}
 <div class="sec"><h3>주변</h3><div class="kv" style="margin-top:8px">${Object.entries(P).filter(([,v])=>v).map(([k,v])=>`<span>${k}</span><b>${esc(v.name)} <span class="t2">${km(v.distance_m)}</span></b>`).join('')}</div></div>
 ${Object.keys(H).length?`<div class="sec"><h3>출퇴근 <span class="t2">대중교통 / 자차</span></h3><div class="kv" style="margin-top:8px">${D.hub_names.map(h=>`<span>${esc(h)}</span><b>${H[h]?.transit_min??'-'}분 / ${H[h]?.drive_min??'-'}분</b>`).join('')}</div></div>`:''}`;
// ---------- 표 ----------
let sel=null;
const crow=c=>`<tr data-k="${c.case_no}" class="${sel===c.case_no?'hl':''}"><td class="n">${(c.date||'').slice(2)}</td><td><b>${esc(c.case_no)}</b><div class="t2">${esc(c.address)}</div></td>
 <td class="r n">${won(c.appraisal)}</td><td class="r n"><span class="pr">${won(c.bid)}</span>${c.deposit?`<div class="t2">+인수 ${won(c.deposit)}</div>`:''}</td><td class="r">${pl(c.ratio)}</td>
 <td class="r n">${c.pyeong??'-'}평</td><td class="r n">${c.year??'-'}${c.age!=null?`<span class="bd ${c.age<=5?'ok':''}">${c.age<=5?'연식 유사':c.age+'년 차'}</span>`:''}</td><td class="r n">${km(c.dist)}</td><td class="t2">${esc(c.note)}</td></tr>`;
function tables(){const cs=[...D.comps].sort((a,b)=>(b.date||'')>(a.date||'')?1:-1);$('ct').innerHTML=cs.map(crow).join('')||'<tr><td colspan="9" class="t2">없음</td></tr>';}
$('cm').textContent=`${D.comps.length}건 · 행을 누르면 지도에서 보여줘요`;
$('ct').onclick=e=>{const r=e.target.closest('tr[data-k]');if(!r)return;sel=r.dataset.k;tables();focus(D.comps.find(c=>c.case_no===sel));};
if(D.pending.length){$('pendCard').style.display='';$('pt').innerHTML=D.pending.map(p=>`<tr><td>${p.same_week?'★ ':''}${p.sale_date||'-'}</td><td><b>${esc(p.case_no)}</b><div class="t2">${esc(p.address)}</div></td><td class="r">${won(p.appraisal)}</td><td class="r">${won(p.min_price)}</td><td class="r">${km(p.dist)}</td><td class="t2">${esc(p.analysis||p.note||'')}</td></tr>`).join('')}
if(M){$('mkCard').style.display='';$('mm').textContent=`최근 ${M.months}개월 · 1km·연식±5년 ${M.n}건 · 전용 평당 ${won(M.ppp)}${M.jr?` · 전세가율 ${pct(M.jr)}`:''}`;
 $('mkLink').href='/?q='+encodeURIComponent((M.dong||'')+' 빌라');
 $('mt').innerHTML=[...D.trades].sort((a,b)=>a.dist_m-b.dist_m).slice(0,15).map(x=>`<tr><td class="n">${x.date.slice(2)}</td><td><b>${esc(x.name||'(건물명 없음)')}</b><div class="t2">${x.dong} ${x.jibun}</div></td><td class="r n"><span class="pr">${won(x.price)}</span><div class="t2">평당 ${won(x.ppp)}</div></td><td class="r n">${x.pyeong??'-'}평</td><td class="r">${x.floor==null?'-':x.floor<=0?'반지하':x.floor+'층'}</td><td class="r n">${x.build_year||'-'}</td><td class="r n">${km(x.dist_m)}</td></tr>`).join('');}
$('nt').innerHTML=D.notes.map(n=>`<li>${esc(n)}</li>`).join('')||'<li>없음</li>';
tables();
// ---------- 지도 ----------
const pinSvg=(fill,w,h,txt)=>`<svg width="${w}" height="${h}" viewBox="0 0 32 44"><path d="M16 43 L2.87 25.13 A16 16 0 1 1 29.13 25.13 Z" fill="${fill}" stroke="#fff" stroke-width="1.5"/><circle cx="16" cy="16" r="8" fill="#fff"/>${txt?`<text x="16" y="19.5" text-anchor="middle" font-size="8.5" font-weight="800" fill="${fill}">${txt}</text>`:''}</svg>`;
let map,det,fit=false,tradeObjs=[];const B=[];
function ov(pos,el,ya,z){const o=new kakao.maps.CustomOverlay({position:pos,content:el,yAnchor:ya,zIndex:z});o.setMap(map);return o}
function div(cls,html,txt){const e=document.createElement('div');e.className=cls;if(html!=null)e.innerHTML=html;if(txt!=null)e.textContent=txt;return e}
function focus(c){if(!map||!c)return;const p=new kakao.maps.LatLng(c.lat,c.lng);if(det)det.setMap(null);
 const el=div('dc','<span class="x">×</span><h4></h4><div><span>매각일</span><b></b></div><div><span>감정가 → 낙찰가</span><b></b></div><div><span>매각가율</span><b></b></div><div><span>전용 · 준공 · 거리</span><b></b></div>');
 el.querySelector('h4').textContent=c.case_no;const b=el.querySelectorAll('b');b[0].textContent=c.date||'-';b[1].textContent=`${won(c.appraisal)} → ${won(c.bid)}`;b[2].textContent=pct(c.ratio);b[3].textContent=`${c.pyeong??'?'}평 · ${c.year??'?'}년 · ${km(c.dist)}`;
 el.querySelector('.x').onclick=()=>det.setMap(null);det=ov(p,el,1.2,30);if(map.getLevel()>4)map.setLevel(4);map.panTo(p);}
function fitNow(){if(!map||!$('map').offsetWidth)return;map.relayout();if(!fit&&B.length){const b=new kakao.maps.LatLngBounds();B.forEach(p=>b.extend(p));map.setBounds(b,50,50,50,50);fit=true}}
function initMap(){if(!window.kakao?.maps){$('map').style.display='none';$('nomap').style.display='block';return}
 kakao.maps.load(()=>{const c=new kakao.maps.LatLng(T.lat,T.lng);map=new kakao.maps.Map($('map'),{center:c,level:5});B.push(c);
  [500,1000].forEach(r=>new kakao.maps.Circle({map,center:c,radius:r,strokeWeight:1.5,strokeColor:'#e5454b',strokeOpacity:.6,strokeStyle:'dash',fillOpacity:0}));
  D.trades.forEach(x=>{const p=new kakao.maps.LatLng(x.lat,x.lng);tradeObjs.push(ov(p,div('pin',pinSvg('#14a06f',20,28)),1,1))});
  D.comps.forEach(cc=>{const p=new kakao.maps.LatLng(cc.lat,cc.lng);B.push(p);const e=div('pin',pinSvg('#2a78d6',32,44,cc.ratio?Math.round(cc.ratio*100):''));e.onclick=()=>{sel=cc.case_no;tables();focus(cc)};ov(p,e,1,3)});
  ov(c,div('pin',pinSvg('#e5454b',42,58)),1,10);const tl=div('tl');tl.innerHTML='<b></b> 500m·1km';tl.firstChild.textContent='본건';ov(c,tl,3.4,11);
  $('oT').onchange=e=>tradeObjs.forEach(o=>o.setMap(e.target.checked?map:null));
  new ResizeObserver(fitNow).observe($('map'));document.addEventListener('visibilitychange',fitNow);fitNow();})}
</script>
<script src="https://dapi.kakao.com/v2/maps/sdk.js?appkey=__KEY__&autoload=false" onload="initMap()" onerror="initMap()"></script>
</body></html>"""


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("사용법: python build_report.py <조사폴더>/data.json")
        sys.exit(1)
    print(build(Path(sys.argv[1])))
