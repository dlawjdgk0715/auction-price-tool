"""국토교통부 실거래가 (공공데이터포털) - 매매·전월세.

사용 예:
  python realprice.py --lawd 41273 --type rh --months 12 --dong 본오동 [--name 우경] [--jibun 875-3]
  python realprice.py --lawd 41273 --type rh_rent --months 12 --dong 본오동
  --type rh: 연립다세대 매매 / apt: 아파트 매매 / rh_rent: 연립다세대 전월세 / apt_rent: 아파트 전월세
lawd(시군구 5자리)는 geo.py geocode 결과의 lawd_cd 를 쓴다. 금액은 원 단위로 변환해 출력한다.
"""
from __future__ import annotations

import argparse
import datetime as dt
import xml.etree.ElementTree as ET

import requests

from common import fail, out, require_key

ENDPOINTS = {
    "rh": "https://apis.data.go.kr/1613000/RTMSDataSvcRHTrade2/getRTMSDataSvcRHTrade2",
    "apt": "https://apis.data.go.kr/1613000/RTMSDataSvcAptTrade/getRTMSDataSvcAptTrade",
    "rh_rent": "https://apis.data.go.kr/1613000/RTMSDataSvcRHRent/getRTMSDataSvcRHRent",
    "apt_rent": "https://apis.data.go.kr/1613000/RTMSDataSvcAptRent/getRTMSDataSvcAptRent",
}

# 신규(영문) / 구(한글) 필드명 모두 대응
FIELDS = {
    "name": ["mhouseNm", "aptNm", "연립다세대", "아파트"],
    "dong": ["umdNm", "법정동"],
    "jibun": ["jibun", "지번"],
    "area": ["excluUseAr", "전용면적"],
    "price": ["dealAmount", "거래금액"],
    "deposit": ["deposit", "보증금액", "보증금"],
    "monthly": ["monthlyRent", "월세금액", "월세"],
    "year": ["dealYear", "년"],
    "month": ["dealMonth", "월"],
    "day": ["dealDay", "일"],
    "floor": ["floor", "층"],
    "build_year": ["buildYear", "건축년도"],
    "cancel": ["cdealType", "해제여부"],
}


def _pick(item: ET.Element, names: list[str]) -> str:
    for n in names:
        el = item.find(n)
        if el is not None and el.text:
            return el.text.strip()
    return ""


def _manwon(s: str) -> int:
    s = (s or "").replace(",", "").strip()
    return int(s) * 10000 if s.isdigit() else 0


def months_back(n: int) -> list[str]:
    today = dt.date.today().replace(day=1)
    res = []
    y, m = today.year, today.month
    for _ in range(n):
        res.append(f"{y}{m:02d}")
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    return res


def parse_item(it: ET.Element) -> dict:
    raw = {k: _pick(it, v) for k, v in FIELDS.items()}
    try:
        area = float(raw["area"] or 0)
    except ValueError:
        area = 0.0
    try:
        floor = int(raw["floor"])
    except ValueError:
        floor = None
    return {
        "name": raw["name"], "dong": raw["dong"], "jibun": raw["jibun"], "area_m2": area,
        "price": _manwon(raw["price"]), "deposit": _manwon(raw["deposit"]), "monthly": _manwon(raw["monthly"]),
        "date": f"{raw['year']}-{int(raw['month'] or 0):02d}-{int(raw['day'] or 0):02d}",
        "floor": floor, "build_year": int(raw["build_year"]) if raw["build_year"].isdigit() else None,
        "cancel": raw["cancel"],
    }


def _get(url: str, params: dict) -> requests.Response:
    """공공데이터포털 호출: 응답 없으면 2·4초 쉬고 최대 3번 재시도. 오류 문구에 키가 절대 안 나오게 한다."""
    import time
    for i in range(3):
        try:
            r = requests.get(url, params=params, timeout=20)
            if r.status_code == 200:
                return r
            err = f"HTTP {r.status_code}"
        except requests.RequestException as e:
            err = type(e).__name__  # 예외 문자열에는 키가 든 URL이 있어 이름만 쓴다
        time.sleep(2 * (i + 1))
    raise RuntimeError(f"공공데이터포털 서버가 응답하지 않아요({err}). 잠시 후 다시 시도해 주세요.")


def fetch(kind: str, lawd: str, ymd: str) -> list[dict]:
    key = require_key("DATA_GO_KR_KEY")
    rows, page = [], 1
    while True:
        r = _get(ENDPOINTS[kind], {
            "serviceKey": key, "LAWD_CD": lawd, "DEAL_YMD": ymd, "pageNo": page, "numOfRows": 1000})
        root = ET.fromstring(r.content)
        code = root.findtext(".//resultCode") or ""
        if code not in ("00", "000", ""):
            raise RuntimeError(f"실거래가 API 응답 오류 {code}: {root.findtext('.//resultMsg')}")
        items = root.findall(".//item")
        rows += [parse_item(it) for it in items]
        total = int(root.findtext(".//totalCount") or 0)
        if page * 1000 >= total or not items:
            break
        page += 1
    return rows


def query(kind: str, lawd: str, months: int, dong: str | None = None, name: str | None = None,
          jibun: str | None = None) -> list[dict]:
    from concurrent.futures import ThreadPoolExecutor
    rows = []
    with ThreadPoolExecutor(max_workers=3) as ex:  # 월별 호출을 동시에(너무 많으면 포털이 끊음)
        for part in ex.map(lambda ymd: fetch(kind, lawd, ymd), months_back(months)):
            rows += part
    if dong:
        rows = [r for r in rows if dong in r["dong"]]
    if name:
        rows = [r for r in rows if name.replace(" ", "") in r["name"].replace(" ", "")]
    if jibun:
        rows = [r for r in rows if r["jibun"] == jibun]
    rows = [r for r in rows if not r["cancel"].strip()]  # 해제 거래 제외
    rows.sort(key=lambda r: r["date"], reverse=True)
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lawd", required=True)
    ap.add_argument("--type", choices=list(ENDPOINTS), default="rh")
    ap.add_argument("--months", type=int, default=12)
    ap.add_argument("--dong")
    ap.add_argument("--name", help="단지/건물명 일부")
    ap.add_argument("--jibun")
    a = ap.parse_args()
    rows = query(a.type, a.lawd, a.months, a.dong, a.name, a.jibun)
    out({"count": len(rows), "items": rows})


if __name__ == "__main__":
    main()
