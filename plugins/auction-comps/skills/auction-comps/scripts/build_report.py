"""data.json -> 카카오 지도 핀 + 비교표 보고서(index.html).

  python build_report.py <조사폴더>/data.json
  -> <조사폴더>/index.html 생성. 보기: python -m http.server 8765 -d <조사폴더>
     브라우저에서 http://localhost:8765 (카카오 앱에 이 주소가 등록되어 있어야 지도 표시)

data.json 스키마는 reference/data_schema.md 참고. 금액 단위는 모두 '원'.
"""
from __future__ import annotations

import datetime as dt
import html
import json
import sys
from pathlib import Path

from common import haversine_m, load_keys

YEAR_TOL = 5      # 연식 유사 판단(년)
NEAR_M = 1000     # 지리 유사: 대상과 거리
HUB_TOL = 10      # 지리 유사: 거점 대중교통 시간 차(분)


def won(v) -> str:
    if v in (None, ""):
        return "-"
    v = int(v)
    if v == 0:
        return "없음"
    eok, man = divmod(round(v / 10000), 10000)
    if eok and man:
        return f"{eok}억 {man:,}만"
    return f"{eok}억" if eok else f"{man:,}만"


def year_of(d: str | None) -> int | None:
    try:
        return int(str(d)[:4])
    except (TypeError, ValueError):
        return None


def esc(v) -> str:
    return html.escape("-" if v in (None, "") else str(v))


def ox(v) -> str:
    return "O" if v is True else ("X" if v is False else "?")


def week_range(d: str) -> tuple[dt.date, dt.date]:
    day = dt.date.fromisoformat(d)
    mon = day - dt.timedelta(days=day.weekday())
    return mon, mon + dt.timedelta(days=4)


def nearest_name(item: dict, key: str) -> str | None:
    p = (item.get("poi") or {}).get(key)
    return p.get("name") if p else None


def enrich(item: dict, target: dict, kind: str) -> dict:
    it = dict(item)
    it["kind"] = kind
    it["dist_m"] = round(haversine_m(target["lat"], target["lng"], it["lat"], it["lng"])) if kind != "target" else 0
    if kind == "comp":
        dep = int(it.get("assumed_deposit") or 0)
        bid = it.get("winning_bid")
        it["est_price"] = (int(bid) + dep) if bid else None
        ap = it.get("appraisal")
        it["bid_ratio"] = round(int(bid) / int(ap), 2) if bid and ap else None
        it["est_ratio"] = round(it["est_price"] / int(ap), 2) if it["est_price"] and ap else None
    # 연식
    ty, iy = year_of(target.get("approval_date")), year_of(it.get("approval_date"))
    if kind == "target":
        it["age_sim"] = "기준"
    elif ty and iy:
        diff = abs(ty - iy)
        it["age_sim"] = f"유사(±{diff}년)" if diff <= YEAR_TOL else f"상이({diff}년 차)"
    else:
        it["age_sim"] = "확인필요"
    # 지리
    if kind == "target":
        it["geo_sim"] = "기준"
    else:
        pts, why = 0, []
        if it["dist_m"] <= NEAR_M:
            pts += 1; why.append(f"{it['dist_m']}m")
        for key, label in (("초등학교", "같은 초교"), ("지하철역", "같은 역")):
            if nearest_name(it, key) and nearest_name(it, key) == nearest_name(target, key):
                pts += 1; why.append(label)
        th, ih = target.get("hubs") or {}, it.get("hubs") or {}
        diffs = [abs(th[h]["transit_min"] - ih[h]["transit_min"]) for h in th
                 if h in ih and th[h].get("transit_min") is not None and ih[h].get("transit_min") is not None]
        if diffs and max(diffs) <= HUB_TOL:
            pts += 1; why.append(f"거점 ±{max(diffs)}분")
        grade = "유사" if pts >= 3 else ("보통" if pts == 2 else "상이")
        it["geo_sim"] = f"{grade}({', '.join(why) or '공통점 없음'})"
    rp = it.get("realprice") or {}
    it["rp_text"] = (f"있음 {rp.get('count_1y', 0)}건 / 최근 {rp['latest']['date']} {won(rp['latest']['price'])}"
                     if rp.get("count_1y") and rp.get("latest") else "없음")
    return it


def label_lines(it: dict) -> tuple[str, str]:
    y = year_of(it.get("approval_date"))
    rooms = f"방{it.get('rooms', '?')}화{it.get('baths', '?')}"
    if it.get("floorplan_source") == "확인필요":
        rooms += "(?)"
    line2 = f"{y or '?'} 준공 / {rooms} / 엘베{ox(it.get('elevator'))} {it.get('floor', '?')}층"
    if it["kind"] == "target":
        return f"본건 {it.get('case_no', '')}", line2
    if it["kind"] == "comp":
        r = it.get("bid_ratio")
        return f"{it.get('case_no', '')}(낙{r:.2f})" if r else f"{it.get('case_no', '')}", line2
    tag = "★같은주 " if it.get("same_week") else ""
    return f"{tag}{it.get('case_no', '')}({it.get('sale_date', '')[5:]} 입찰)", line2


def hub_cells(it: dict, hubs: list[str]) -> str:
    cells = []
    for h in hubs:
        v = (it.get("hubs") or {}).get(h) or {}
        t, d = v.get("transit_min"), v.get("drive_min")
        cells.append(f"<td>{'-' if t is None else str(t) + '분'} / {'-' if d is None else str(d) + '분'}</td>")
    return "".join(cells)


def poi_cell(it: dict, key: str) -> str:
    p = (it.get("poi") or {}).get(key)
    return f"<td>{esc(p['name'])}<br><small>{p['distance_m']:,}m·도보{p['walk_min']}분</small></td>" if p else "<td>-</td>"


POI_KEYS = ["어린이집", "초등학교", "중학교", "고등학교", "지하철역", "고속도로IC", "대형마트"]


def common_cols(it: dict, hubs: list[str]) -> str:
    fp = it.get("floorplan_source") or "-"
    img = it.get("floorplan_img")
    fp_html = f"<a href='{esc(img)}' target='_blank'>{esc(fp)}</a>" if img else esc(fp)
    return (f"<td>{esc(it.get('approval_date'))}<br><small>{esc(it.get('age_sim'))}</small></td>"
            f"<td>방{esc(it.get('rooms'))} 화{esc(it.get('baths'))}<br><small>{fp_html}</small></td>"
            f"<td>{ox(it.get('elevator'))}</td><td>{esc(it.get('floor'))}/{esc(it.get('total_floors'))}</td>"
            f"<td>{esc(it.get('parking'))}</td><td>{esc(it.get('area_m2'))}</td>"
            f"<td>{it['dist_m']:,}m<br><small>{esc(it.get('geo_sim'))}</small></td>"
            + "".join(poi_cell(it, k) for k in POI_KEYS) + hub_cells(it, hubs)
            + f"<td>{esc(it.get('rp_text'))}</td>")


def head_common(hubs: list[str]) -> str:
    return ("<th>사용승인일<br>연식유사</th><th>구조</th><th>엘베</th><th>층</th><th>주차</th><th>전용㎡</th>"
            "<th>대상과 거리<br>입지유사</th>" + "".join(f"<th>{k}</th>" for k in POI_KEYS)
            + "".join(f"<th>{esc(h)}<br><small>대중교통/자차</small></th>" for h in hubs) + "<th>최근1년 실거래</th>")


def _median(xs: list[float]) -> float | None:
    xs = sorted(x for x in xs if x)
    if not xs:
        return None
    m = len(xs) // 2
    return xs[m] if len(xs) % 2 else (xs[m - 1] + xs[m]) / 2


def trades_block(data: dict, folder: Path, t: dict, comps: list[dict], markers: list[dict]) -> str:
    """trades.py 결과(area_trades_file)가 있으면 '인근 일반 매매사례' 섹션과 초록 핀을 만든다."""
    fn = data.get("area_trades_file")
    if not fn or not (folder / fn).exists():
        return ""
    td = json.loads((folder / fn).read_text(encoding="utf-8"))
    months = data.get("area_trades_months", 6)
    cut = (dt.date.today() - dt.timedelta(days=30 * months)).isoformat()
    trades = [x for x in td.get("trades", []) if x["date"] >= cut]
    ty = year_of(t.get("approval_date"))
    similar = [x for x in trades if x["dist_m"] <= 1000 and (not ty or not x.get("build_year") or abs(x["build_year"] - ty) <= YEAR_TOL)]
    ppp = _median([x["ppp"] for x in similar])
    tpy = (t.get("area_m2") or 0) / 3.3058
    est = round(ppp * tpy) if ppp and tpy else None
    jr = _median([x["jeonse_ratio"] for x in similar if x.get("jeonse_ratio")])
    comp_est = _median([c.get("est_price") for c in comps])
    facts = [f"최근 {months}개월 · 대상 1km 이내 · 연식 ±{YEAR_TOL}년 일반 매매 <b>{len(similar)}건</b>",
             f"전용 평당가 중간값 <b>{won(ppp)}</b>"]
    if est:
        facts.append(f"본건(전용 {tpy:.1f}평) 환산 시세 약 <b>{won(est)}</b>")
        if t.get("min_price"):
            facts.append(f"최저가는 시세의 <b>{round(t['min_price'] / est * 100)}%</b>")
        if comp_est:
            facts.append(f"인근 경매 추정매각가 중간값 {won(comp_est)} (시세의 {round(comp_est / est * 100)}%)")
    if jr:
        facts.append(f"전세가율 중간값 {round(jr * 100)}%")
    # 지도: 건물별 최신 1건, 1.5km 이내 최대 40곳
    latest: dict[str, dict] = {}
    for x in sorted(trades, key=lambda x: x["date"], reverse=True):
        latest.setdefault(x["bldg_key"], x)
    for x in sorted(latest.values(), key=lambda x: x["dist_m"])[:40]:
        if x["dist_m"] > 1500:
            break
        fl = "반지하" if (x.get("floor") is not None and x["floor"] <= 0) else f"{x.get('floor')}층"
        markers.append({"lat": x["lat"], "lng": x["lng"], "color": "#0ca678", "kind": "trade",
                        "l1": f"매매 {won(x['price'])} (평당 {won(x.get('ppp'))})",
                        "l2": f"{x.get('build_year') or '?'} 준공 · 전용 {x.get('pyeong') or '?'}평 · {fl} · {x['date'][2:]}"})
    rows = "".join(
        f"<tr><td>{esc(x['date'])}</td><td>{esc(x.get('name'))}</td><td>{esc(x['dong'])} {esc(x['jibun'])}</td>"
        f"<td><b>{won(x['price'])}</b></td><td>{esc(x['area_m2'])}㎡ <small>{esc(x.get('pyeong'))}평</small></td>"
        f"<td>{won(x.get('ppp'))}</td><td>{esc(x.get('floor'))}</td><td>{esc(x.get('build_year'))}</td>"
        f"<td>{x['dist_m']:,}m</td><td>{(str(round(x['jeonse_ratio'] * 100)) + '%') if x.get('jeonse_ratio') else '-'}</td></tr>"
        for x in sorted(trades, key=lambda x: x["dist_m"])[:30])
    return (f"<h2>인근 일반 매매사례 (최근 {months}개월, 가까운 30건)</h2>"
            f"<div class='card' style='border-left-color:#0ca678'>{' · '.join(facts)}</div>"
            "<p class='muted'>시세 환산은 참고용 추정치입니다. 필터로 자세히 보려면 '매매사례' 보고서를 따로 만드세요.</p>"
            "<div class='wrap'><table><tr><th>거래일</th><th>건물명</th><th>지번</th><th>거래가</th><th>전용</th>"
            "<th>전용 평당가</th><th>층</th><th>준공</th><th>대상과 거리</th><th>전세가율</th></tr>"
            f"{rows or '<tr><td colspan=10>없음</td></tr>'}</table></div>")


def build(data_path: Path) -> Path:
    data = json.loads(data_path.read_text(encoding="utf-8"))
    raw_t = data["target"]
    hubs = data.get("hub_names") or list((raw_t.get("hubs") or {}).keys())
    target = enrich(raw_t, raw_t, "target")
    comps = [enrich(c, raw_t, "comp") for c in data.get("comps", [])]
    pend = []
    wk = week_range(raw_t["sale_date"]) if raw_t.get("sale_date") else None
    for p in data.get("pending", []):
        e = enrich(p, raw_t, "pending")
        if wk and p.get("sale_date"):
            e["same_week"] = wk[0] <= dt.date.fromisoformat(p["sale_date"]) <= wk[1]
            e["same_day_court"] = (p.get("sale_date") == raw_t.get("sale_date") and p.get("court") == raw_t.get("court"))
        pend.append(e)

    markers = []
    for it in [target, *comps, *pend]:
        l1, l2 = label_lines(it)
        color = {"target": "#e5454b", "comp": "#1c5fd1"}.get(it["kind"], "#f59f00")
        if it.get("same_week"):
            color = "#9c36b5"
        markers.append({"lat": it["lat"], "lng": it["lng"], "l1": l1, "l2": l2, "color": color, "kind": it["kind"]})

    # 매각사례 표
    comp_rows = "".join(
        f"<tr><td>{esc(c.get('case_no'))}<br><small>{esc(c.get('source'))}</small></td><td>{esc(c.get('sale_date'))}</td>"
        f"<td>{won(c.get('appraisal'))}</td><td>{won(c.get('winning_bid'))}</td><td>{won(c.get('assumed_deposit') or 0)}</td>"
        f"<td><b>{won(c.get('est_price'))}</b></td><td>{esc(c.get('bid_ratio'))} / {esc(c.get('est_ratio'))}</td>"
        f"<td>{esc(c.get('bidders'))}</td>{common_cols(c, hubs)}<td>{esc(c.get('court_check'))}</td><td>{esc(c.get('note'))}</td></tr>"
        for c in sorted(comps, key=lambda x: x.get("sale_date") or "", reverse=True))
    pend_rows = "".join(
        f"<tr class='{'sw' if p.get('same_week') else ''}'><td>{'★ ' if p.get('same_week') else ''}{esc(p.get('case_no'))}"
        f"<br><small>{esc(p.get('source'))}</small></td><td>{esc(p.get('sale_date'))}<br><small>{esc(p.get('court'))}"
        f"{' · 본건과 같은 날·같은 법원' if p.get('same_day_court') else ''}</small></td>"
        f"<td>{won(p.get('appraisal'))}</td><td>{won(p.get('min_price'))}</td><td>{esc(p.get('fail_count'))}</td>"
        f"<td>{won(p.get('assumed_deposit') or 0)}</td>{common_cols(p, hubs)}<td>{esc(p.get('note'))}</td></tr>"
        for p in sorted(pend, key=lambda x: x.get("sale_date") or ""))
    sw = [p for p in pend if p.get("same_week")]
    sw_cards = "".join(
        f"<div class='card'><h3>★ {esc(p.get('case_no'))} <small>{esc(p.get('sale_date'))} · {esc(p.get('court'))}</small></h3>"
        f"<p>{esc(p.get('address'))}</p><p>감정가 {won(p.get('appraisal'))} · 최저가 {won(p.get('min_price'))} · "
        f"유찰 {esc(p.get('fail_count'))}회 · 인수보증금 {won(p.get('assumed_deposit') or 0)}</p>"
        f"<p>{esc(p.get('analysis'))}</p></div>" for p in sw) or "<p class='muted'>같은 주 입찰 예정 물건 없음</p>"

    trades_section = trades_block(data, data_path.parent, raw_t, comps, markers)

    t = target
    key = load_keys().get("KAKAO_JS_KEY", "")
    title = f"{t.get('case_no', '')} 매각사례 조사"
    page = TEMPLATE.format(
        title=esc(title), case=esc(t.get("case_no")), addr=esc(t.get("address")),
        tinfo=(f"감정가 {won(t.get('appraisal'))} · 최저가 {won(t.get('min_price'))} · 매각기일 {esc(t.get('sale_date'))} "
               f"({esc(t.get('court'))}) · 사용승인 {esc(t.get('approval_date'))} · 방{esc(t.get('rooms'))} 화{esc(t.get('baths'))} · "
               f"엘베 {ox(t.get('elevator'))} · 주차 {esc(t.get('parking'))} · 최근1년 실거래 {esc(t.get('rp_text'))}"),
        thead_common=head_common(hubs), target_row=common_cols(t, hubs), comp_rows=comp_rows or "<tr><td colspan=40>없음</td></tr>",
        pend_rows=pend_rows or "<tr><td colspan=40>없음</td></tr>", sw_cards=sw_cards,
        week=(f"{wk[0]}~{wk[1]}" if wk else "-"), generated=dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
        markers=json.dumps(markers, ensure_ascii=False), jskey=html.escape(key),
        notes="".join(f"<li>{esc(n)}</li>" for n in data.get("notes", [])),
        trades_section=trades_section,
    )
    out_path = data_path.parent / "index.html"
    out_path.write_text(page, encoding="utf-8")
    return out_path


TEMPLATE = """<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>
<style>
:root{{--bg:#fff;--fg:#1d2433;--muted:#6b7385;--line:#e3e6ec;--head:#f4f6f9;--sw:#f8f0fc}}
@media (prefers-color-scheme:dark){{:root{{--bg:#14171d;--fg:#e6e9ef;--muted:#9aa3b2;--line:#2c313a;--head:#1d2129;--sw:#2b2033}}}}
body{{margin:0;background:var(--bg);color:var(--fg);font:14px/1.5 "Pretendard","Malgun Gothic",sans-serif}}
header,section{{padding:16px 20px}} h1{{font-size:20px;margin:0 0 4px}} h2{{font-size:16px;margin:24px 0 8px}}
.muted,small{{color:var(--muted)}} #map{{width:100%;height:640px;border-bottom:1px solid var(--line)}}
#nomap{{display:none;padding:24px;background:var(--head);color:var(--muted)}}
.legend span{{display:inline-flex;align-items:center;gap:4px;margin-right:14px}} .dot{{width:10px;height:10px;border-radius:50%;display:inline-block}}
.wrap{{overflow-x:auto;border:1px solid var(--line);border-radius:8px}}
table{{border-collapse:collapse;font-size:12.5px;white-space:nowrap}} th,td{{border-bottom:1px solid var(--line);padding:6px 8px;text-align:left;vertical-align:top}}
th{{background:var(--head);position:sticky;top:0}} tr.sw td{{background:var(--sw)}}
.card{{border:1px solid var(--line);border-left:4px solid #9c36b5;border-radius:8px;padding:10px 14px;margin:8px 0}} .card h3{{margin:0 0 4px;font-size:15px}}
.lbl{{background:rgba(255,255,255,.92);border:1px solid #c9ced8;border-radius:6px;padding:3px 7px;font-size:12px;line-height:1.35;color:#1d2433;white-space:nowrap;box-shadow:0 1px 3px rgba(0,0,0,.15)}}
.lbl b{{display:block}}
</style></head><body>
<header><h1>{case} 매각사례 조사</h1><div>{addr}</div><div class="muted">{tinfo}</div>
<div class="legend" style="margin-top:8px"><span><i class="dot" style="background:#e5454b"></i>본건</span>
<span><i class="dot" style="background:#1c5fd1"></i>매각사례</span><span><i class="dot" style="background:#f59f00"></i>진행 예정</span>
<span><i class="dot" style="background:#9c36b5"></i>같은 주 입찰({week})</span>
<span><i class="dot" style="background:#0ca678"></i>일반 매매</span>
<label style="font-size:13px"><input type="checkbox" id="showTrades" checked> 일반 매매 핀 보기</label></div></header>
<div id="map"></div><div id="nomap">지도를 불러오지 못했습니다. 카카오 JavaScript 키와 Web 도메인(http://localhost:8765) 등록을 확인하세요. 아래 표는 정상입니다.</div>
<section>
<h2>본건</h2><div class="wrap"><table><tr>{thead_common}</tr><tr>{target_row}</tr></table></div>
<h2>인근 매각사례</h2>
<p class="muted">추정매각가 = 낙찰가 + 낙찰자 인수보증금. 낙찰가율은 '낙찰가/감정가 · 추정매각가/감정가'. 구조 아래 판독 출처(AI판독/사용자확인/확인필요).</p>
<div class="wrap"><table><tr><th>사건번호</th><th>매각일</th><th>감정가</th><th>낙찰가</th><th>인수보증금</th><th>추정매각가</th><th>낙찰가율</th><th>입찰자</th>{thead_common}<th>법원경매정보 대조</th><th>비고</th></tr>{comp_rows}</table></div>
<h2>인근 진행 예정 물건</h2>
<div class="wrap"><table><tr><th>사건번호</th><th>매각기일</th><th>감정가</th><th>최저가</th><th>유찰</th><th>인수보증금</th>{thead_common}<th>비고</th></tr>{pend_rows}</table></div>
<h2>같은 주 입찰 물건 분석 ({week})</h2>{sw_cards}
{trades_section}
<h2>메모</h2><ul>{notes}</ul>
<p class="muted">생성 {generated} · 도보 시간은 직선거리 기준 추정치</p>
</section>
<script>
const M={markers};
function fail(){{document.getElementById('map').style.display='none';document.getElementById('nomap').style.display='block';}}
function init(){{
  if(!window.kakao||!kakao.maps){{fail();return;}}
  kakao.maps.load(function(){{
    const map=new kakao.maps.Map(document.getElementById('map'),{{center:new kakao.maps.LatLng(M[0].lat,M[0].lng),level:5}});
    const b=new kakao.maps.LatLngBounds(), tradeObjs=[];
    let n=0;
    M.forEach(function(m){{
      const pos=new kakao.maps.LatLng(m.lat,m.lng), isTrade=m.kind==='trade';
      if(!isTrade){{b.extend(pos);n++;}}
      const big=m.kind==='target', w=big?40:(isTrade?24:32), h=big?55:(isTrade?33:44);
      const svg='<svg xmlns="http://www.w3.org/2000/svg" width="'+w+'" height="'+h+'" viewBox="0 0 32 44"><path d="M16 44 L2.87 25.13 A16 16 0 1 1 29.13 25.13 Z" fill="'+m.color+'"/><circle cx="16" cy="16" r="7.5" fill="#f1f3f5"/></svg>';
      const mk=new kakao.maps.Marker({{map:map,position:pos,zIndex:big?10:(isTrade?0:1),image:new kakao.maps.MarkerImage('data:image/svg+xml;charset=utf-8,'+encodeURIComponent(svg),new kakao.maps.Size(w,h),{{offset:new kakao.maps.Point(w/2,h)}})}});
      const el=document.createElement('div'); el.className='lbl'; el.style.borderColor=m.color;
      if(isTrade){{el.style.fontSize='11px';el.style.opacity='.92';}}
      const t=document.createElement('b'); t.textContent=m.l1; t.style.color=m.color; el.appendChild(t);
      el.appendChild(document.createTextNode(m.l2));
      const ov=new kakao.maps.CustomOverlay({{map:map,position:pos,content:el,xAnchor:-0.08,yAnchor:1.6,zIndex:m.kind==='target'?10:(isTrade?1:2)}});
      if(isTrade) tradeObjs.push(mk,ov);
    }});
    const cb=document.getElementById('showTrades');
    if(cb) cb.addEventListener('change',function(){{tradeObjs.forEach(function(o){{o.setMap(cb.checked?map:null);}});}});
    if(n>1) map.setBounds(b,60,60,60,60);
  }});
}}
</script>
<script src="https://dapi.kakao.com/v2/maps/sdk.js?appkey={jskey}&autoload=false" onload="init()" onerror="fail()"></script>
</body></html>"""


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("사용법: python build_report.py <조사폴더>/data.json")
        sys.exit(1)
    print(build(Path(sys.argv[1])))
