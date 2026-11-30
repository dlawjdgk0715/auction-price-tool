"""온비드(캠코) 공매 - 공공데이터포털 '차세대 온비드' API.

  results : 부동산 입찰결과목록 (과거 낙찰/유찰 사례)  -> OnbidCltrBidRsltListSrvc2
  listings: 부동산 물건목록 (진행 예정 공매)           -> OnbidRlstListSrvc2

사용 예:
  python onbid.py results --sido 경기도 --sgg "안산시 상록구" --emd 본오동 --months 12
  python onbid.py listings --sido 경기도 --sgg "안산시 상록구" [--emd 본오동] [--days 60]

같은 DATA_GO_KR_KEY를 쓰되, 공공데이터포털에서 아래 두 API를 각각 활용신청해야 한다.
  - 한국자산관리공사_차세대 온비드 물건 입찰결과목록 조회서비스
  - 한국자산관리공사_차세대 온비드 부동산 물건목록 조회서비스
응답 필드명은 API 버전에 따라 바뀔 수 있어 원본 item을 그대로 함께 반환한다.
"""
from __future__ import annotations

import argparse
import datetime as dt

import requests

from common import fail, out, require_key

BASE = "https://apis.data.go.kr/B010003"
RESULTS = f"{BASE}/OnbidCltrBidRsltListSrvc2/getCltrBidRsltList2"
LISTINGS = f"{BASE}/OnbidRlstListSrvc2/getRlstCltrList2"
# 압류재산, 국유재산, 기타일반재산, 불용품 등 (README 참고). 필요시 --prpt 로 변경
DEFAULT_PRPT = "0007,0010,0005,0004"


def _items(d: dict) -> list[dict]:
    body = d.get("response", d).get("body", d.get("body", {})) if isinstance(d, dict) else {}
    items = body.get("items") or []
    if isinstance(items, dict):
        items = items.get("item") or []
    if isinstance(items, dict):
        items = [items]
    return items


def call(url: str, params: dict) -> list[dict]:
    key = require_key("DATA_GO_KR_KEY")
    base = {"serviceKey": key, "pageNo": 1, "numOfRows": 100, "resultType": "json"}
    base.update({k: v for k, v in params.items() if v not in (None, "")})
    rows: list[dict] = []
    for page in range(1, 11):
        base["pageNo"] = page
        r = requests.get(url, params=base, timeout=30)
        if r.status_code != 200:
            fail(f"온비드 API 오류 {r.status_code}: {r.text[:300]} (활용신청 여부 확인)")
        try:
            d = r.json()
        except ValueError:
            fail(f"온비드 API가 JSON이 아닌 응답을 반환: {r.text[:300]}")
        items = _items(d)
        rows += items
        if len(items) < base["numOfRows"]:
            break
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("results", "listings"):
        p = sub.add_parser(name)
        p.add_argument("--sido", required=True, help="예: 경기도")
        p.add_argument("--sgg", help="예: 안산시 상록구")
        p.add_argument("--emd", help="예: 본오동")
        p.add_argument("--usage", help="용도중분류명 예: 주거용건물")
        p.add_argument("--prpt", default=DEFAULT_PRPT)
        if name == "results":
            p.add_argument("--months", type=int, default=12)
        else:
            p.add_argument("--days", type=int, default=60)
    a = ap.parse_args()
    today = dt.date.today()
    common = {"prptDivCd": a.prpt, "lctnSdnm": a.sido, "lctnSggnm": a.sgg, "lctnEmdNm": a.emd,
              "cltrUsgMclsCtgrNm": a.usage}
    if a.cmd == "results":
        start = today - dt.timedelta(days=30 * a.months)
        rows = call(RESULTS, {**common, "cltrTypeCd": "0001",
                              "opbdDtStart": start.strftime("%Y%m%d"), "opbdDtEnd": today.strftime("%Y%m%d")})
    else:
        end = today + dt.timedelta(days=a.days)
        rows = call(LISTINGS, {**common, "pvctTrgtYn": "N",
                               "bidPrdYmdStart": today.strftime("%Y%m%d"), "bidPrdYmdEnd": end.strftime("%Y%m%d")})
    out({"count": len(rows), "items": rows})


if __name__ == "__main__":
    main()
