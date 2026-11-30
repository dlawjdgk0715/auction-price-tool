"""ODsay 대중교통 소요시간.

사용 예:
  python transit.py --from 37.30,126.86 --to 37.4815,126.8826
출력: 최단 경로 총 소요(분), 환승 횟수, 요금, 도보(분)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json

import requests

from common import KEY_DIR, fail, haversine_m, out, require_key

URL = "https://api.odsay.com/v1/api/searchPubTransPathT"


DAILY_LIMIT = 28  # ODsay 무료(Basic)는 하루 30회. 여유 2회 남김
CACHE = KEY_DIR / "transit_cache.json"


def _load() -> dict:
    try:
        return json.loads(CACHE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save(c: dict) -> None:
    try:
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps(c, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


def transit(frm: str, to: str) -> dict:
    (la1, ln1), (la2, ln2) = [tuple(map(float, s.split(","))) for s in (frm, to)]
    ck = f"{la1:.4f},{ln1:.4f}>{la2:.4f},{ln2:.4f}"
    cache = _load()
    if ck in cache.get("routes", {}):
        return {**cache["routes"][ck], "cached": True}
    today = dt.date.today().isoformat()
    used = cache.get("count", {}).get(today, 0)
    if used >= DAILY_LIMIT:
        return {"error": f"오늘 ODsay 무료 한도(하루 30회)를 거의 다 써서 호출하지 않았습니다(오늘 {used}회). 자차 시간만 사용하세요.",
                "limit_reached": True}
    res = _call(la1, ln1, la2, ln2)
    cache.setdefault("count", {})[today] = used + 1
    cache["count"] = {k: v for k, v in cache["count"].items() if k >= today}  # 오늘 것만 유지
    if "error" not in res:
        cache.setdefault("routes", {})[ck] = res
    _save(cache)
    res["calls_today"] = used + 1
    return res


def _call(la1: float, ln1: float, la2: float, ln2: float) -> dict:
    key = require_key("ODSAY_KEY")
    r = requests.get(URL, params={"SX": ln1, "SY": la1, "EX": ln2, "EY": la2, "apiKey": key}, timeout=20)
    if r.status_code != 200:
        fail(f"ODsay 오류 {r.status_code}: {r.text[:300]}")
    d = r.json()
    if "error" in d:
        err = d["error"]
        if isinstance(err, list):
            err = err[0] if err else {}
        msg = err.get("message") or err.get("msg") or str(err)
        code = str(err.get("code", ""))
        if code == "-98":  # 출발·도착이 너무 가까움(700m 이내)
            m = haversine_m(la1, ln1, la2, ln2)
            return {"transit_min": round(m / 67), "note": "도보권(700m 이내)"}
        return {"error": f"{code} {msg}".strip()}
    paths = (d.get("result") or {}).get("path") or []
    if not paths:
        return {"error": "경로 없음"}
    best = min(paths, key=lambda p: p["info"]["totalTime"])
    i = best["info"]
    return {
        "transit_min": i["totalTime"],
        "transfers": max(0, i.get("busTransitCount", 0) + i.get("subwayTransitCount", 0) - 1),
        "fare": i.get("payment"),
        "walk_min": round(i.get("totalWalk", 0) / 67),
        "first_station": i.get("firstStartStation"),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="frm", required=True)
    ap.add_argument("--to", required=True)
    a = ap.parse_args()
    out(transit(a.frm, a.to))


if __name__ == "__main__":
    main()
