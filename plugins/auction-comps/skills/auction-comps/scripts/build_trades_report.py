"""trades.json -> 필터 조작형 매매사례 지도 보고서(index.html)

  python build_trades_report.py <폴더>/trades.json
  보기: python -m http.server 8765 -d <폴더>  ->  http://localhost:8765
"""
from __future__ import annotations

import html
import json
import sys
from pathlib import Path

from common import load_keys


def render(data: dict, q: str = "") -> str:
    title = f"{' · '.join(data.get('dongs', []))} {'빌라' if data.get('type') == 'rh' else '아파트'} 매매사례"
    return (TEMPLATE.replace("__TITLE__", html.escape(title)).replace("__Q__", html.escape(q or title.replace(' 매매사례', '')))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
            .replace("__KEY__", html.escape(load_keys().get("KAKAO_JS_KEY", ""))).replace("__SEARCH_JS__", SEARCH_JS))


def render_message(q: str, msg: str) -> str:
    """데이터 없이 검색창 + 안내 문구만 있는 페이지."""
    head = TEMPLATE.split("<div class=\"wrap\">")[0].replace("__TITLE__", "매매사례 검색").replace("__Q__", html.escape(q))
    return head + f'<div class="wrap" style="display:block"><div class="card" style="padding:28px;font-size:15px;line-height:1.7">{msg}</div></div>{SEARCH_JS}</body></html>'


def build(path: Path) -> Path:
    out = path.parent / "index.html"
    out.write_text(render(json.loads(path.read_text(encoding="utf-8"))), encoding="utf-8")
    return out


SEARCH_JS = """<script>
document.getElementById('sf').onsubmit=e=>{if(location.protocol==='file:'){e.preventDefault();alert('검색은 로컬 서버(server.py)로 열었을 때만 됩니다');return}
document.getElementById('sb').disabled=true;document.getElementById('sb').textContent='조회 중… (처음 보는 동네는 1분 정도)'};
</script>"""


TEMPLATE = r"""<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>__TITLE__</title>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/static/pretendard.min.css">
<style>
:root{--bg:#f4f6fa;--card:#fff;--fg:#141a26;--sub:#4b5565;--mu:#8a93a3;--line:#e6e9ef;--soft:#f1f4f9;--ac:#2a78d6;--acs:#e6f0fc;--red:#e5454b;--hl:#fff7d6;
 --g:#14a06f;--gs:#e3f6ee;--a:#c98000;--as:#fdf2dc;--r:#d64550;--rs:#fde8ea}
@media (prefers-color-scheme:dark){:root{--bg:#0f131a;--card:#171c25;--fg:#e9edf4;--sub:#b5bdcb;--mu:#7d8697;--line:#262d3a;--soft:#1d2330;--acs:#1c2a4d;--hl:#3a3420;--gs:#123227;--as:#3a2c10;--rs:#3a1a1e}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.5 Pretendard,"Malgun Gothic",sans-serif}
.n{font-variant-numeric:tabular-nums}
header{max-width:1440px;margin:auto;padding:20px 24px 4px}header p{margin:6px 0 0;color:var(--mu);font-size:13px}
.srch{display:flex;gap:8px;max-width:720px}.srch input{flex:1;min-width:0;border:1.5px solid var(--line);border-radius:12px;padding:11px 14px;font:700 18px Pretendard,sans-serif;background:var(--card);color:var(--fg)}
.srch input:focus{outline:none;border-color:var(--ac);box-shadow:0 0 0 3px var(--acs)}.srch button{border:0;border-radius:12px;padding:0 20px;background:var(--ac);color:#fff;font:700 15px Pretendard,sans-serif;cursor:pointer;white-space:nowrap}.srch button:disabled{opacity:.7}
.wrap{max-width:1440px;margin:auto;padding:12px 24px 40px;display:grid;grid-template-columns:310px minmax(0,1fr);gap:18px;align-items:start}
@media(max-width:980px){.wrap{grid-template-columns:1fr;padding:12px 14px}aside{position:static!important;max-height:none!important}}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px}
aside{padding:16px;position:sticky;top:12px;max-height:calc(100vh - 24px);overflow:auto}
.sec{padding:12px 0;border-top:1px solid var(--line)}.sec:first-child{border:0;padding-top:0}
.h{display:flex;justify-content:space-between;margin-bottom:8px;font-size:13px;font-weight:700}.h span{color:var(--ac);font-weight:600;font-size:12.5px}
.chips{display:flex;flex-wrap:wrap;gap:6px}
.chips button{border:1px solid var(--line);background:var(--card);color:var(--sub);border-radius:999px;padding:5px 11px;font:600 12.5px Pretendard,sans-serif;cursor:pointer}
.chips button.on{background:var(--ac);border-color:var(--ac);color:#fff}
.dates{display:grid;grid-template-columns:1fr auto 1fr;gap:6px;align-items:center;margin-top:8px}
.dates input{width:100%;border:1px solid var(--line);border-radius:8px;padding:6px;font:13px Pretendard,sans-serif;background:var(--soft);color:var(--fg)}
.dr{position:relative;height:28px;margin-top:4px}.dr .t,.dr .f{position:absolute;top:12px;height:4px;border-radius:2px}.dr .t{left:0;right:0;background:var(--line)}.dr .f{background:var(--ac)}
.dr input{position:absolute;left:0;top:4px;width:100%;height:20px;margin:0;background:none;pointer-events:none;-webkit-appearance:none;appearance:none}
.dr input::-webkit-slider-thumb{-webkit-appearance:none;pointer-events:auto;width:18px;height:18px;border-radius:50%;background:#fff;border:2px solid var(--ac);cursor:grab}
.dr input::-moz-range-thumb{pointer-events:auto;width:14px;height:14px;border-radius:50%;background:#fff;border:2px solid var(--ac)}
.tog{display:flex;gap:12px;flex-wrap:wrap;font-size:12.5px;color:var(--sub)}.tog input{accent-color:var(--ac)}
.btn{border:1px solid var(--line);background:var(--soft);color:var(--sub);border-radius:9px;padding:8px 12px;font:600 12.5px Pretendard,sans-serif;cursor:pointer}
.hint{font-size:11.5px;color:var(--mu);margin-top:6px}
main{display:flex;flex-direction:column;gap:16px;min-width:0}
.kpis{display:grid;grid-template-columns:repeat(5,1fr);gap:12px}@media(max-width:1100px){.kpis{grid-template-columns:repeat(3,1fr)}}
.kpi{padding:13px 15px}.kpi b{display:block;font-size:20px;font-weight:800;margin-top:2px}.kpi small{color:var(--mu);font-size:12px}
.mapc{position:relative;overflow:hidden}#map{height:540px}#nomap{display:none;padding:28px;text-align:center;color:var(--mu)}
.lg{position:absolute;left:12px;bottom:12px;z-index:5;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:8px 10px;font-size:11.5px}
.lg .ramp{display:flex;margin-top:4px}.lg .ramp div{flex:1;height:8px}.lg .lb{display:flex;justify-content:space-between;color:var(--mu);gap:8px}
.th{display:flex;justify-content:space-between;align-items:center;padding:13px 16px;border-bottom:1px solid var(--line)}.th b{font-size:15px}.th small{color:var(--mu);margin-left:6px}
.sc{overflow-x:auto}table{width:100%;border-collapse:collapse;font-size:13px}
th{background:var(--soft);color:var(--mu);font-size:12px;font-weight:600;text-align:left;padding:9px 12px;white-space:nowrap;cursor:pointer;border-bottom:1px solid var(--line)}
th.s{color:var(--ac)}.r{text-align:right}td{padding:10px 12px;border-bottom:1px solid var(--line);white-space:nowrap}
tbody tr{cursor:pointer}tbody tr:hover td{background:var(--soft)}tbody tr.hl td{background:var(--hl)}
.t2{font-size:11.5px;color:var(--mu)}.pr{font-weight:800}.bd{font-size:11px;font-weight:700;padding:1px 7px;border-radius:999px;background:var(--acs);color:var(--ac);margin-left:6px}
.pl{display:inline-block;min-width:44px;text-align:center;font-weight:700;font-size:12px;padding:2px 8px;border-radius:999px}.pl.g{background:var(--gs);color:var(--g)}.pl.a{background:var(--as);color:var(--a)}.pl.r{background:var(--rs);color:var(--r)}
.pg{display:flex;justify-content:center;gap:4px;padding:12px}.pg button{min-width:32px;height:32px;border:1px solid var(--line);background:var(--card);color:var(--sub);border-radius:8px;cursor:pointer}.pg button.on{background:var(--ac);color:#fff;border-color:var(--ac)}
.pin{cursor:pointer;line-height:0;filter:drop-shadow(0 1px 2px rgba(0,0,0,.35))}.pin:hover{transform:scale(1.12);transform-origin:bottom center}
.tag{background:rgba(255,255,255,.95);border:1px solid #c9d4e3;color:#141a26;font:700 11px Pretendard,sans-serif;padding:1px 6px;border-radius:6px;white-space:nowrap}
.tl{background:#fff;border:1.5px solid var(--red);color:#141a26;border-radius:8px;padding:3px 8px;font:600 12px Pretendard,sans-serif;white-space:nowrap}.tl b{color:var(--red)}
.dc{background:#fff;color:#141a26;border-radius:12px;padding:12px 14px;min-width:250px;box-shadow:0 6px 20px rgba(0,0,0,.2);font:12.5px/1.6 Pretendard,sans-serif;position:relative}
.dc h4{margin:0 18px 4px 0;font-size:14px}.dc .x{position:absolute;right:10px;top:4px;cursor:pointer;color:#8a93a3;font-size:16px}
.dc div{display:flex;justify-content:space-between;gap:12px;border-top:1px dashed #e6e9ef}
</style></head><body>
<header><form id="sf" action="/" method="get" class="srch"><input name="q" value="__Q__" placeholder="동 이름 + 빌라/아파트 (예: 본오동 빌라, 안산 사동 아파트) 또는 사건번호 (예: 2026-50477)" autocomplete="off"><button id="sb">검색</button></form><p id="sub"></p></header>
<div class="wrap"><aside class="card">
 <div class="sec"><div class="h">기간<span id="vP"></span></div><div class="chips" id="cP"></div><div class="chips" id="cY" style="margin-top:6px"></div>
  <div class="dates"><input type="date" id="d0"><span>~</span><input type="date" id="d1"></div></div>
 <div class="sec"><div class="h">색 기준</div><div class="chips" id="cC"></div></div>
 <div class="sec"><div class="h">대상과의 거리</div><div class="chips" id="cD"></div></div>
 <div class="sec"><div class="h">층</div><div class="chips" id="cF"></div></div>
 <div class="sec"><div class="h">준공연도<span id="vY"></span></div><div class="chips" id="cB"></div><div class="dr" id="sY"></div></div>
 <div class="sec"><div class="h">전용면적<span id="vA"></span></div><div class="chips" id="cA"></div><div class="dr" id="sA"></div></div>
 <div class="sec"><div class="h">거래가<span id="vR"></span></div><div class="dr" id="sR"></div></div>
 <div class="sec"><div class="tog"><label><input type="checkbox" id="oL" checked> 가격표시</label><label><input type="checkbox" id="oG"> 같은 건물 묶기</label></div>
  <button class="btn" id="rst" style="width:100%;margin-top:10px">필터 초기화</button>
  <div class="hint">최근 한 달은 신고 지연(계약 후 30일)으로 덜 잡힐 수 있어요. 거리는 직선거리, 평당가는 전용 기준.</div></div>
</aside><main>
 <div class="kpis" id="kp"></div>
 <div class="card mapc"><div id="map"></div><div id="nomap">지도를 불러오지 못했어요(카카오 키·도메인 http://localhost:8765 확인). 필터와 표는 정상 작동합니다.</div><div class="lg" id="lg"></div></div>
 <div class="card"><div class="th"><div><b>거래 목록</b><small id="tm"></small></div><button class="btn" id="csv">CSV 내려받기</button></div>
  <div class="sc"><table><thead><tr id="hr"></tr></thead><tbody id="tb"></tbody></table></div><div class="pg" id="pg"></div></div>
</main></div>
<script>
const D=__DATA__,T=D.target,ALL=D.trades,$=i=>document.getElementById(i),NOW=new Date(),YR=NOW.getFullYear();
const iso=d=>d.toISOString().slice(0,10),won=v=>{if(v==null)return'-';const m=Math.round(v/1e4),e=m/1e4|0,r=m%1e4;return e?e+'억'+(r?' '+r.toLocaleString()+'만':''):r.toLocaleString()+'만'};
const pct=v=>v==null?'-':Math.round(v*100)+'%',km=m=>m>=1000?(m/1000).toFixed(1)+'km':m+'m',fl=f=>f==null?'-':f<=0?'반지하':f+'층';
const med=a=>{if(!a.length)return null;a=[...a].sort((x,y)=>x-y);const m=a.length>>1;return a.length%2?a[m]:(a[m-1]+a[m])/2};
const DMIN=ALL.reduce((m,x)=>x.date<m?x.date:m,iso(NOW));
const RAMP=['#86b6ef','#5598e7','#2a78d6','#1c5cab','#0d366b'];
const COLOR={ppp:['평당가',x=>x.ppp,won],price:['거래가',x=>x.price,won],year:['준공연도',x=>x.build_year,v=>v+'년']};
// ---------- 상태: 필터 값은 모두 여기 ----------
const S={d0:'',d1:'',years:new Set(),floors:new Set(),dist:Infinity,color:'ppp',sort:['date',-1],page:1,sel:null};
// ---------- 공통 UI 부품 ----------
function chips(el,opts,{multi=false,get,set}){ // opts: [[value,label]]
 const draw=()=>{$(el).innerHTML=opts.map(([v,l])=>`<button data-v="${v}" class="${(multi?get().has(String(v)):String(get())===String(v))?'on':''}">${l}</button>`).join('')};
 $(el).onclick=e=>{const v=e.target.dataset.v;if(v===undefined)return;set(v);S.page=1;update()};chips.all.push(draw);draw()}
chips.all=[];
function slider(el,lbl,min,max,step,fmt){const b=$(el);b.innerHTML='<div class="t"></div><div class="f"></div><input type="range"><input type="range">';
 const [a,c]=b.querySelectorAll('input'),f=b.querySelector('.f');[a,c].forEach(i=>Object.assign(i,{min,max,step}));
 const o={get lo(){return Math.min(+a.value,+c.value)},get hi(){return Math.max(+a.value,+c.value)},set(l,h){a.value=l;c.value=h;o.paint()},
  paint(){const w=max-min||1;f.style.left=(o.lo-min)/w*100+'%';f.style.right=100-(o.hi-min)/w*100+'%';$(lbl).textContent=o.lo<=min&&o.hi>=max?'전체':fmt(o.lo)+' ~ '+fmt(o.hi)},min,max};
 [a,c].forEach(i=>i.oninput=()=>{o.paint();S.page=1;update()});o.set(min,max);return o}
const ext=f=>{const v=ALL.map(f).filter(x=>x!=null);return[Math.min(...v),Math.max(...v)]};
const [y0,y1]=ext(x=>x.build_year),[a0,a1]=ext(x=>x.area_m2),[p0,p1]=ext(x=>x.price);
const SY=slider('sY','vY',y0,y1,1,v=>v+'년'),SA=slider('sA','vA',Math.floor(a0),Math.ceil(a1),1,v=>v+'㎡'),SR=slider('sR','vR',Math.floor(p0/1e7)*1e7,Math.ceil(p1/1e7)*1e7,1e6,won);
// ---------- 필터 정의 (각 줄 = 조건 하나) ----------
const FILTERS=[
 x=>x.date>=S.d0&&x.date<=S.d1,
 x=>!S.years.size||S.years.has(x.date.slice(0,4)),
 x=>x.dist_m<=S.dist,
 x=>!S.floors.size||S.floors.has(x.floor==null?'':x.floor<=0?'B':x.floor>=5?'5':String(x.floor)),
 x=>!x.build_year||(x.build_year>=SY.lo&&x.build_year<=SY.hi),
 x=>x.area_m2>=SA.lo&&x.area_m2<=SA.hi,
 x=>x.price>=SR.lo&&x.price<=SR.hi];
const filtered=()=>ALL.filter(x=>FILTERS.every(f=>f(x)));
// ---------- 컨트롤 연결 ----------
const setRange=m=>{S.years.clear();S.d1=iso(NOW);if(m==='all')S.d0=DMIN;else{const d=new Date(NOW);d.setMonth(d.getMonth()-m);S.d0=iso(d)<DMIN?DMIN:iso(d)}S.preset=m};
chips('cP',[[1,'1개월'],[3,'3개월'],[6,'6개월'],[12,'1년'],['all','전체']],{get:()=>S.preset,set:setRange});
const years=[...new Set(ALL.map(x=>x.date.slice(0,4)))].sort();
chips('cY',years.map(y=>[y,y+'년']),{multi:true,get:()=>S.years,set:v=>{S.years.has(v)?S.years.delete(v):S.years.add(v);S.preset=null;S.d0=DMIN;S.d1=iso(NOW)}});
chips('cC',Object.entries(COLOR).map(([k,v])=>[k,v[0]]),{get:()=>S.color,set:v=>S.color=v});
chips('cD',[[300,'300m'],[500,'500m'],[1000,'1km'],[2000,'2km'],['Infinity','전체']],{get:()=>S.dist,set:v=>S.dist=+v});
chips('cF',[['B','반지하'],['1','1층'],['2','2층'],['3','3층'],['4','4층'],['5','5층+']],{multi:true,get:()=>S.floors,set:v=>S.floors.has(v)?S.floors.delete(v):S.floors.add(v)});
chips('cB',[[5,'5년 이내'],[10,'10년 이내'],[20,'20년 이내']],{get:()=>S.bq,set:v=>{S.bq=+v;SY.set(Math.max(SY.min,YR-v),SY.max)}});
chips('cA',[['0,40','~40㎡'],['40,60','40~60'],['60,85','60~85'],['85,999','85㎡~']],{get:()=>S.aq,set:v=>{S.aq=v;const[l,h]=v.split(',').map(Number);SA.set(Math.max(SA.min,l),Math.min(SA.max,h))}});
[['d0','d0'],['d1','d1']].forEach(([id,k])=>$(id).onchange=e=>{S[k]=e.target.value;S.preset=null;S.years.clear();update()});
['oL','oG'].forEach(i=>$(i).onchange=update);
$('rst').onclick=()=>{Object.assign(S,{years:new Set(),floors:new Set(),dist:Infinity,color:'ppp',bq:null,aq:null,sel:null,page:1});[SY,SA,SR].forEach(s=>s.set(s.min,s.max));setRange(D.view_months||3);update()};
// ---------- 표 ----------
const COLS=[['date','거래일'],['name','건물'],['price','거래가','r'],['area_m2','전용','r'],['floor','층','r'],['build_year','준공','r'],['dist_m','거리','r'],['jeonse_ratio','전세가율','r']];
$('hr').onclick=e=>{const k=e.target.dataset.k;if(!k)return;S.sort=[k,S.sort[0]===k?-S.sort[1]:-1];update()};
const jp=v=>v==null?'-':`<span class="pl ${v<.6?'g':v<.8?'a':'r'}">${pct(v)}</span>`;
const rowHtml=(x,n)=>`<tr data-b="${x.bldg_key}" class="${S.sel===x.bldg_key?'hl':''}"><td class="n">${x.date.slice(2)}</td>
 <td><b>${x.name||'(건물명 없음)'}</b>${n>1?`<span class="bd">${n}건</span>`:''}<div class="t2">${x.dong} ${x.jibun}</div></td>
 <td class="r n"><div class="pr">${won(x.price)}</div><div class="t2">평당 ${won(x.ppp)}</div></td>
 <td class="r n">${x.pyeong??'-'}평<div class="t2">${x.area_m2}㎡</div></td><td class="r">${fl(x.floor)}</td>
 <td class="r n">${x.build_year||'-'}<div class="t2">${x.build_year?YR-x.build_year+'년차':''}</div></td><td class="r n">${km(x.dist_m)}</td>
 <td class="r" title="${x.jeonse_basis?x.jeonse_basis+' 전세 '+x.jeonse_n+'건':'전세 기록 없음'}">${jp(x.jeonse_ratio)}</td></tr>`;
function table(F){const [k,dir]=S.sort,v=x=>x[k]??-1e18,rows=[...F].sort((a,b)=>(v(a)>v(b)?1:v(a)<v(b)?-1:0)*dir);
 const cnt={};F.forEach(x=>cnt[x.bldg_key]=(cnt[x.bldg_key]||0)+1);
 $('hr').innerHTML=COLS.map(([c,l,r])=>`<th data-k="${c}" class="${r||''} ${k===c?'s':''}">${l} ${k===c?(dir>0?'▲':'▼'):''}</th>`).join('');
 let items=rows,per=25,html;
 if($('oG').checked){const g={};rows.forEach(x=>(g[x.bldg_key]=g[x.bldg_key]||[]).push(x));items=Object.values(g).sort((a,b)=>b.length-a.length);per=10}
 const pages=Math.max(1,Math.ceil(items.length/per));S.page=Math.min(S.page,pages);const pg=items.slice((S.page-1)*per,S.page*per);
 html=$('oG').checked?pg.map(l=>`<tr><td colspan="8" style="background:var(--soft);font-weight:700">${l[0].name||l[0].bldg_key} · ${l.length}건 · 중간 ${won(med(l.map(x=>x.price)))}</td></tr>`+l.map(x=>rowHtml(x,0)).join('')).join(''):pg.map(x=>rowHtml(x,cnt[x.bldg_key])).join('');
 $('tb').innerHTML=html||'<tr><td colspan="8" style="text-align:center;padding:36px;color:var(--mu)">조건에 맞는 거래가 없어요</td></tr>';
 $('tm').textContent=F.length.toLocaleString()+'건';
 $('pg').innerHTML=pages<2?'':Array.from({length:pages},(_,i)=>i+1).filter(i=>Math.abs(i-S.page)<4||i===1||i===pages).map(i=>`<button class="${i===S.page?'on':''}" data-p="${i}">${i}</button>`).join('')}
$('pg').onclick=e=>{if(e.target.dataset.p){S.page=+e.target.dataset.p;update()}};
$('tb').onclick=e=>{const b=e.target.closest('tr[data-b]');if(b){S.sel=b.dataset.b;update(true)}};
$('csv').onclick=()=>{const H=['거래일','건물명','동','지번','거래가(원)','전용㎡','층','준공','거리m','전세가율'],q=v=>v==null?'':/[",\n]/.test(v)?`"${String(v).replace(/"/g,'""')}"`:v;
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['﻿'+[H.join(',')].concat(LAST.map(x=>[x.date,x.name,x.dong,x.jibun,x.price,x.area_m2,x.floor,x.build_year,x.dist_m,x.jeonse_ratio].map(q).join(','))).join('\n')],{type:'text/csv'}));a.download=document.title+'.csv';a.click()};
// ---------- 지도 ----------
let map,layer=[],det,fit=false,LAST=[];
// 사례 핀: 본건(40x55)보다 작은 30x41, 흰 원 안에 거래 건수, 선택 시 주황 테두리
const pinSvg=(fill,n,on)=>`<svg width="30" height="41" viewBox="0 0 32 44"><path d="M16 43 L2.87 25.13 A16 16 0 1 1 29.13 25.13 Z" fill="${fill}" stroke="${on?'#ffb020':'#fff'}" stroke-width="${on?3:1.5}"/><circle cx="16" cy="16" r="8" fill="#fff"/>${n?`<text x="16" y="20" text-anchor="middle" font-size="11" font-weight="800" fill="${fill}">${n}</text>`:''}</svg>`;
function quint(vals){const s=[...vals].sort((a,b)=>a-b);return[.2,.4,.6,.8].map(p=>s[Math.floor(p*(s.length-1))])}
function drawMap(F,focus){if(!map)return;layer.forEach(o=>o.setMap(null));layer=[];
 const [lbl,get,fmt]=COLOR[S.color],th=quint(F.map(get).filter(v=>v!=null)),col=v=>v==null?'#9aa3b2':RAMP[th.filter(t=>v>t).length];
 $('lg').innerHTML=`<b>핀 색 = ${lbl}</b> · 숫자 = 거래 수<div class="ramp">${RAMP.map(c=>`<div style="background:${c}"></div>`).join('')}</div><div class="lb"><span>${th.length?fmt(th[0])+'↓':''}</span><span>${th.length?fmt(th[3])+'↑':''}</span></div>`;
 const g={};F.forEach(x=>(g[x.bldg_key]=g[x.bldg_key]||[]).push(x));
 const showTag=$('oL').checked&&map.getLevel()<=4,b=new kakao.maps.LatLngBounds(),tp=new kakao.maps.LatLng(T.lat,T.lng);b.extend(tp);
 Object.values(g).forEach(l=>{l.sort((a,c)=>a.date<c.date?1:-1);const x=l[0],pos=new kakao.maps.LatLng(x.lat,x.lng),on=S.sel===x.bldg_key;b.extend(pos);
  const el=document.createElement('div');el.className='pin';el.innerHTML=pinSvg(col(med(l.map(get).filter(v=>v!=null))),l.length>1?l.length:'',on);
  el.onclick=()=>{S.sel=x.bldg_key;update(true)};
  layer.push(new kakao.maps.CustomOverlay({position:pos,content:el,yAnchor:1,zIndex:on?9:2}));
  if(showTag){const t=document.createElement('div');t.className='tag';t.textContent=won(x.price);layer.push(new kakao.maps.CustomOverlay({position:pos,content:t,yAnchor:3.4,zIndex:3}))}
  if(focus&&S.sel===x.bldg_key)detail(l,pos)});
 layer.forEach(o=>o.setMap(map));
 if(!fit&&F.length&&$('map').offsetWidth){map.relayout();map.setBounds(b,40,40,40,40);fit=true}} // 지도가 보일 때만 위치 맞춤
function detail(l,pos){if(det)det.setMap(null);const el=document.createElement('div');el.className='dc';
 el.innerHTML='<span class="x">×</span><h4></h4>'+l.slice(0,6).map(()=>'<div><span></span><b></b></div>').join('');
 el.querySelector('h4').textContent=`${l[0].name||l[0].bldg_key} · ${km(l[0].dist_m)} · ${l[0].build_year||'?'}년`;
 el.querySelectorAll('div').forEach((d,i)=>{const x=l[i];d.firstChild.textContent=`${x.date.slice(2)} · ${x.pyeong??'?'}평 · ${fl(x.floor)}`;d.lastChild.textContent=won(x.price)});
 el.querySelector('.x').onclick=()=>det.setMap(null);det=new kakao.maps.CustomOverlay({position:pos,content:el,yAnchor:1.15,zIndex:30});det.setMap(map);
 if(map.getLevel()>4)map.setLevel(4);map.panTo(pos)}
function initMap(){if(!window.kakao?.maps){$('map').style.display='none';$('nomap').style.display='block';return update()}
 kakao.maps.load(()=>{map=new kakao.maps.Map($('map'),{center:new kakao.maps.LatLng(T.lat,T.lng),level:5});const c=new kakao.maps.LatLng(T.lat,T.lng);
  [100,300,500].forEach(r=>new kakao.maps.Circle({map,center:c,radius:r,strokeWeight:1.5,strokeColor:'#e5454b',strokeOpacity:.7,strokeStyle:'dash',fillOpacity:0}));
  const svg='<svg xmlns="http://www.w3.org/2000/svg" width="40" height="55" viewBox="0 0 32 44"><path d="M16 44 L2.87 25.13 A16 16 0 1 1 29.13 25.13 Z" fill="#e5454b"/><circle cx="16" cy="16" r="7.5" fill="#f1f3f5"/></svg>';
  new kakao.maps.Marker({map,position:c,zIndex:20,image:new kakao.maps.MarkerImage('data:image/svg+xml;charset=utf-8,'+encodeURIComponent(svg),new kakao.maps.Size(40,55),{offset:new kakao.maps.Point(20,55)})});
  const tl=document.createElement('div');tl.className='tl';tl.innerHTML='<b></b> 100·300·500m';tl.firstChild.textContent=T.label;new kakao.maps.CustomOverlay({map,position:c,content:tl,yAnchor:3.2,zIndex:21});
  kakao.maps.event.addListener(map,'zoom_changed',()=>drawMap(LAST));
  const fix=()=>{if(!$('map').offsetWidth)return;map.relayout();if(!fit)drawMap(LAST)}; // 숨은 탭에서 열려도 지도 회색 영역 없게
  new ResizeObserver(fix).observe($('map'));document.addEventListener('visibilitychange',fix);update()})}
// ---------- 갱신: 모든 변경은 여기 하나로 ----------
function update(focus){LAST=filtered();chips.all.forEach(f=>f());$('d0').value=S.d0;$('d1').value=S.d1;[$('d0'),$('d1')].forEach(i=>{i.min=DMIN;i.max=iso(NOW)});
 $('vP').textContent=S.years.size?[...S.years].sort().join('·')+'년':S.d0.slice(2)+' ~ '+S.d1.slice(2);
 const jr=LAST.map(x=>x.jeonse_ratio).filter(v=>v!=null);
 $('kp').innerHTML=[['거래',LAST.length+'건'],['중간 거래가',won(med(LAST.map(x=>x.price)))],['중간 평당가',won(med(LAST.map(x=>x.ppp).filter(Boolean)))],['평균 전세가율',jr.length?pct(jr.reduce((a,b)=>a+b,0)/jr.length):'-'],['500m 이내',LAST.filter(x=>x.dist_m<=500).length+'건']]
  .map(([l,v])=>`<div class="card kpi"><small>${l}</small><b class="n">${v}</b></div>`).join('');
 table(LAST);drawMap(LAST,focus)}
$('sub').textContent=`대상 ${T.address} · 자료 ${DMIN} ~ · 총 ${ALL.length.toLocaleString()}건 · 생성 ${D.generated}`;
setRange(D.view_months||3);
</script>__SEARCH_JS__
<script src="https://dapi.kakao.com/v2/maps/sdk.js?appkey=__KEY__&autoload=false" onload="initMap()" onerror="initMap()"></script>
</body></html>"""


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("사용법: python build_trades_report.py <폴더>/trades.json")
        sys.exit(1)
    print(build(Path(sys.argv[1])))
