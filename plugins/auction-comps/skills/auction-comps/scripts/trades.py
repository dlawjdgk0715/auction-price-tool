"""동 단위 매매 실거래 수집 + 위치 + 평당가 + 전세가율 -> trades.json

사용 예:
  python trades.py --target "경기도 안산시 상록구 본오동 875-3" --out "./매매사례/본오동_20261129/trades.json"
  옵션: --dong 본오동,사동 (기본: 대상 주소의 동) --type rh|apt --fetch-months 24 --view-months 3

- 매매는 fetch-months(기본 24개월)만큼 받아 둔다. 웹페이지에서 기간 버튼 또는 달력(시작·종료일)으로 바꿔 볼 수 있다.
- 전세가율: 같은 건물(동+지번) 최근 12개월 전세 평균 ÷ 매매가.
  같은 건물 전세가 없으면 같은 동·연식 ±5년·면적 ±15% 전세 중간값으로 계산하고 basis를 '동 유사'로 표시.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import statistics
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from common import KEY_DIR, haversine_m, out
import geo
import realprice

PYEONG = 3.3058
CACHE = KEY_DIR / "geocache.json"


def load_cache() -> dict:
    try:
        return json.loads(CACHE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def safe_geocode(q: str, cache: dict) -> dict | None:
    if q in cache:
        return cache[q]
    try:
        g = geo.geocode(q)
        res = {"lat": g["lat"], "lng": g["lng"]}
    except SystemExit:
        res = None
    cache[q] = res
    return res


def region_prefix(address: str, dong: str) -> str:
    """'경기 안산시 상록구 본오동 875-3' -> '경기 안산시 상록구'"""
    toks = address.split()
    if dong in toks:
        return " ".join(toks[: toks.index(dong)])
    return " ".join(toks[:3])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", required=True, help="대상물건(빨간 핀) 주소")
    ap.add_argument("--target-label", default="대상물건")
    ap.add_argument("--dong", help="쉼표로 여러 동 가능. 기본: 대상 주소의 동")
    ap.add_argument("--type", choices=["rh", "apt"], default="rh")
    ap.add_argument("--fetch-months", type=int, default=24)
    ap.add_argument("--view-months", type=int, default=3)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    result = collect(a.target, a.target_label, a.dong, a.type, a.fetch_months, a.view_months)
    p = Path(a.out)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    tr = result["trades"]
    out({"out": str(p), "trades": len(tr), "approx_loc": sum(x["approx_loc"] for x in tr), "jeonse_rows": result["jeonse_count"]})


def collect(target: str, label: str = "대상물건", dong: str | None = None, kind: str = "rh",
            fetch_months: int = 24, view_months: int = 3) -> dict:
    """대상 주소 기준으로 동 매매사례를 모아 보고서용 dict를 돌려준다(검색 서버에서도 호출)."""
    a = argparse.Namespace(target=target, target_label=label, dong=dong, type=kind,
                           fetch_months=fetch_months, view_months=view_months)
    t = geo.geocode(a.target)
    dongs = [d.strip() for d in (a.dong or t["dong"]).split(",") if d.strip()]
    # 도로명으로 입력해도 '경기 광주시'처럼 시/구까지만 정확히 쓰도록 지번주소·행정구역에서 뽑는다
    prefix = t.get("region") or region_prefix(t.get("jibun_address") or t["address"], t["dong"])

    # 매매·전월세를 동시에 받는다(각각 월별 호출도 realprice 안에서 병렬). 구 전체를 한 번 받고 동으로 거른다.
    with ThreadPoolExecutor(max_workers=2) as ex:
        fs = ex.submit(realprice.query, a.type, t["lawd_cd"], a.fetch_months)
        fr = ex.submit(realprice.query, f"{a.type}_rent", t["lawd_cd"], 12)
        sales, rents = fs.result(), fr.result()
    sales = [r for r in sales if any(d in r["dong"] for d in dongs)]
    rents = [r for r in rents if any(d in r["dong"] for d in dongs)]
    jeonse = [r for r in rents if r["monthly"] == 0 and r["deposit"] > 0]

    cache = load_cache()
    # 처음 보는 주소만 10개씩 동시에 위치 검색 (한 번 찾은 주소는 geocache에 저장돼 다음엔 즉시)
    todo = sorted({f"{prefix} {s['dong']} {s['jibun']}" for s in sales if s["price"] and s["jibun"]} - set(cache))
    todo += [q for q in {f"{prefix} {s['dong']}" for s in sales} if q not in cache]
    if todo:
        with ThreadPoolExecutor(max_workers=10) as ex:
            for q, res in zip(todo, ex.map(lambda q: safe_geocode(q, {}), todo)):
                cache[q] = res
    dong_center: dict[str, dict | None] = {}
    trades = []
    for s in sales:
        if not s["price"]:
            continue
        loc = safe_geocode(f"{prefix} {s['dong']} {s['jibun']}", cache) if s["jibun"] else None
        approx = False
        if not loc:
            if s["dong"] not in dong_center:
                dong_center[s["dong"]] = safe_geocode(f"{prefix} {s['dong']}", cache)
            loc, approx = dong_center[s["dong"]], True
        if not loc:
            continue
        py = s["area_m2"] / PYEONG if s["area_m2"] else None
        key = f"{s['dong']} {s['jibun']}"
        # 전세가율
        same = [j["deposit"] for j in jeonse if f"{j['dong']} {j['jibun']}" == key
                and s["area_m2"] and abs(j["area_m2"] - s["area_m2"]) <= s["area_m2"] * 0.15]
        basis = "같은 건물" if same else None
        if not same and s["area_m2"] and s["build_year"]:
            same = [j["deposit"] for j in jeonse if j["dong"] == s["dong"] and j["build_year"]
                    and abs(j["build_year"] - s["build_year"]) <= 5
                    and abs(j["area_m2"] - s["area_m2"]) <= s["area_m2"] * 0.15]
            basis = "동 유사" if same else None
        jv = round(statistics.median(same)) if same else None
        trades.append({
            **{k: s[k] for k in ("name", "dong", "jibun", "area_m2", "price", "date", "floor", "build_year")},
            "lat": loc["lat"], "lng": loc["lng"], "approx_loc": approx,
            "dist_m": round(haversine_m(t["lat"], t["lng"], loc["lat"], loc["lng"])),
            "pyeong": round(py, 1) if py else None,
            "ppp": round(s["price"] / py) if py else None,  # 전용 평당가(원)
            "jeonse": jv, "jeonse_n": len(same), "jeonse_basis": basis,
            "jeonse_ratio": round(jv / s["price"], 3) if jv else None,
            "bldg_key": key,
        })
    counts: dict[str, int] = {}
    for tr in trades:
        counts[tr["bldg_key"]] = counts.get(tr["bldg_key"], 0) + 1
    for tr in trades:
        tr["bldg_count"] = counts[tr["bldg_key"]]
    try:
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass

    return {
        "target": {"label": a.target_label, "address": t["address"], "lat": t["lat"], "lng": t["lng"]},
        "dongs": dongs, "type": a.type, "fetch_months": a.fetch_months, "view_months": a.view_months,
        "generated": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "jeonse_count": len(jeonse), "trades": trades,
    }


if __name__ == "__main__":
    sys.exit(main())
