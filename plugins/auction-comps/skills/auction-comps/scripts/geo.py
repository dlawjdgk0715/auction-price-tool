"""카카오 API: 주소→좌표, 주변시설 거리, 장소 검색, 자동차 소요시간.

사용 예:
  python geo.py geocode "경기도 안산시 상록구 본오동 875-3"
  python geo.py poi --lat 37.30 --lng 126.86
  python geo.py place "가산디지털단지역" [--lat .. --lng ..]
  python geo.py drive --from 37.30,126.86 --to 37.48,126.88
"""
from __future__ import annotations

import argparse
import re

import requests

from common import fail, haversine_m, out, require_key, walk_min

LOCAL = "https://dapi.kakao.com/v2/local"
NAVI = "https://apis-navi.kakaomobility.com/v1/directions"


def _get(url: str, params: dict) -> dict:
    key = require_key("KAKAO_REST_KEY")
    r = requests.get(url, params=params, headers={"Authorization": f"KakaoAK {key}"}, timeout=15)
    if r.status_code != 200:
        fail(f"카카오 API 오류 {r.status_code}: {r.text[:300]}")
    return r.json()


def geocode(query: str) -> dict:
    d = _get(f"{LOCAL}/search/address.json", {"query": query})
    docs = d.get("documents", [])
    if not docs:
        k = _get(f"{LOCAL}/search/keyword.json", {"query": query})
        if not k.get("documents"):
            fail(f"주소를 찾지 못했습니다: {query}")
        p = k["documents"][0]
        # 키워드 결과는 법정동코드가 없으므로 좌표로 다시 조회
        rc = _get(f"{LOCAL}/geo/coord2regioncode.json", {"x": p["x"], "y": p["y"]})
        b = next((x for x in rc.get("documents", []) if x.get("region_type") == "B"), {})
        b_code = b.get("code", "")
        return {
            "query": query, "address": p.get("address_name"), "lat": float(p["y"]), "lng": float(p["x"]),
            "b_code": b_code, "lawd_cd": b_code[:5], "dong": b.get("region_3depth_name", ""),
        }
    doc = docs[0]
    addr = doc.get("address") or {}
    b_code = addr.get("b_code", "")
    return {
        "region": " ".join(x for x in [addr.get("region_1depth_name", ""), addr.get("region_2depth_name", "")] if x),
        "jibun_address": addr.get("address_name"),
        "query": query,
        "address": doc.get("address_name"),
        "road_address": (doc.get("road_address") or {}).get("address_name"),
        "lat": float(doc["y"]),
        "lng": float(doc["x"]),
        "b_code": b_code,
        "lawd_cd": b_code[:5],  # 실거래가 API용 시군구 코드
        "dong": addr.get("region_3depth_name", ""),
        "jibun": "-".join(x for x in [addr.get("main_address_no", ""), addr.get("sub_address_no", "")] if x and x != "0"),
    }


def _category(code: str, lat: float, lng: float, radius: int) -> list[dict]:
    d = _get(f"{LOCAL}/search/category.json",
             {"category_group_code": code, "x": lng, "y": lat, "radius": radius, "sort": "distance", "size": 15})
    return d.get("documents", [])


def _keyword(q: str, lat: float, lng: float, radius: int) -> list[dict]:
    d = _get(f"{LOCAL}/search/keyword.json",
             {"query": q, "x": lng, "y": lat, "radius": radius, "sort": "distance", "size": 15})
    return d.get("documents", [])


def _fmt(p: dict | None) -> dict | None:
    if not p:
        return None
    m = int(p.get("distance") or 0)
    return {"name": p["place_name"], "distance_m": m, "walk_min": walk_min(m),
            "lat": float(p["y"]), "lng": float(p["x"])}


def _first(docs: list[dict], pred) -> dict | None:
    return next((p for p in docs if pred(p)), None)


def poi(lat: float, lng: float) -> dict:
    res: dict = {}
    kinder = _category("PS3", lat, lng, 2000)
    res["어린이집"] = _fmt(_first(kinder, lambda p: "어린이집" in p["category_name"] or "어린이집" in p["place_name"]))
    schools = _category("SC4", lat, lng, 5000)
    for label in ["초등학교", "중학교", "고등학교"]:
        res[label] = _fmt(_first(schools, lambda p, l=label: p["place_name"].endswith(l) or l in p["category_name"].split(">")[-1]))
    sw = _category("SW8", lat, lng, 5000) or _category("SW8", lat, lng, 20000)
    res["지하철역"] = _fmt(sw[0] if sw else None)
    marts = _category("MT1", lat, lng, 5000)
    res["대형마트"] = _fmt(marts[0] if marts else None)
    ics = _keyword("IC", lat, lng, 20000) + _keyword("나들목", lat, lng, 20000)
    ics = [p for p in ics if re.search(r"(IC|나들목)$", p["place_name"]) and "JC" not in p["place_name"]]
    ics.sort(key=lambda p: int(p.get("distance") or 10**9))
    res["고속도로IC"] = _fmt(ics[0] if ics else None)
    return res


def place(q: str, lat: float | None, lng: float | None) -> dict:
    params = {"query": q}
    if lat is not None and lng is not None:
        params.update({"x": lng, "y": lat, "sort": "accuracy"})
    d = _get(f"{LOCAL}/search/keyword.json", params)
    if not d.get("documents"):
        fail(f"장소를 찾지 못했습니다: {q}")
    p = d["documents"][0]
    return {"name": p["place_name"], "address": p.get("address_name"), "lat": float(p["y"]), "lng": float(p["x"])}


def drive(frm: str, to: str) -> dict:
    (la1, ln1), (la2, ln2) = [tuple(map(float, s.split(","))) for s in (frm, to)]
    d = _get(NAVI, {"origin": f"{ln1},{la1}", "destination": f"{ln2},{la2}"})
    routes = d.get("routes") or []
    if not routes or routes[0].get("result_code") != 0:
        msg = routes[0].get("result_msg") if routes else "응답 없음"
        return {"error": msg, "straight_m": round(haversine_m(la1, ln1, la2, ln2))}
    s = routes[0]["summary"]
    return {"drive_min": round(s["duration"] / 60), "drive_km": round(s["distance"] / 1000, 1)}


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("geocode"); g.add_argument("query")
    p = sub.add_parser("poi"); p.add_argument("--lat", type=float, required=True); p.add_argument("--lng", type=float, required=True)
    pl = sub.add_parser("place"); pl.add_argument("query"); pl.add_argument("--lat", type=float); pl.add_argument("--lng", type=float)
    dr = sub.add_parser("drive"); dr.add_argument("--from", dest="frm", required=True); dr.add_argument("--to", required=True)
    a = ap.parse_args()
    if a.cmd == "geocode":
        out(geocode(a.query))
    elif a.cmd == "poi":
        out(poi(a.lat, a.lng))
    elif a.cmd == "place":
        out(place(a.query, a.lat, a.lng))
    else:
        out(drive(a.frm, a.to))


if __name__ == "__main__":
    main()
