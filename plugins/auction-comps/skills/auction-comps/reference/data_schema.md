# data.json 스키마

`build_report.py`가 읽는 조사 결과 파일. 금액은 모두 **원** 단위 정수, 날짜는 `YYYY-MM-DD`.
값을 모르면 `null`로 두고 `note`에 사유를 적는다.

```json
{
  "hub_names": ["가산디지털단지역", "구로디지털단지역", "강남역", "서울역"],
  "target": {
    "case_no": "2025-12345", "court": "안산지원", "address": "경기도 안산시 상록구 본오동 000-0",
    "lat": 37.30, "lng": 126.86,
    "sale_date": "2026-12-10", "appraisal": 200000000, "min_price": 140000000,
    "approval_date": "2012-05-30", "area_m2": 59.8, "floor": 3, "total_floors": 4,
    "rooms": 3, "baths": 2, "floorplan_source": "AI판독", "floorplan_img": "images/2025-12345.jpg",
    "elevator": false, "parking": "세대당 1대",
    "assumed_deposit": 0,
    "poi": { "<geo.py poi 결과 그대로>": {} },
    "hubs": { "가산디지털단지역": {"transit_min": 62, "drive_min": 41} },
    "realprice": { "count_1y": 2, "latest": {"date": "2026-08-14", "price": 185000000} },
    "note": ""
  },
  "comps": [
    {
      "case_no": "2025-54095", "source": "탱크옥션", "court": "안산지원", "address": "...",
      "lat": 0, "lng": 0, "sale_date": "2026-09-03",
      "appraisal": 150000000, "winning_bid": 208500000, "assumed_deposit": 0, "bidders": 12,
      "approval_date": "2012-..", "area_m2": 0, "floor": 4, "total_floors": 4,
      "rooms": 3, "baths": 2, "floorplan_source": "사용자확인", "floorplan_img": null,
      "elevator": false, "parking": "..",
      "poi": {}, "hubs": {}, "realprice": {},
      "court_check": "일치 | 불일치(법원 2억 500만) | 미확인",
      "note": "인수보증금 근거: 매각물건명세서 대항력 임차인 ..."
    }
  ],
  "pending": [
    {
      "case_no": "2025-60001", "source": "탱크옥션 | 법원경매정보 | 온비드", "court": "안산지원",
      "address": "...", "lat": 0, "lng": 0, "sale_date": "2026-12-11",
      "appraisal": 0, "min_price": 0, "fail_count": 1, "assumed_deposit": 0,
      "approval_date": "..", "rooms": 3, "baths": 1, "floorplan_source": "AI판독",
      "elevator": true, "floor": 2, "total_floors": 5, "parking": "..",
      "poi": {}, "hubs": {}, "realprice": {},
      "analysis": "같은 주 입찰 물건만: 본건과 비교한 장단점·권리 요약·예상 경쟁 정도",
      "note": ""
    }
  ],
  "notes": ["보고서 하단 메모에 표시할 문장들"],
  "area_trades_file": "trades.json",
  "area_trades_months": 6
}
```

- `floorplan_source`: `AI판독`(확신 높음) / `사용자확인`(사용자가 확인) / `확인필요`(사용자 확인 전)
- `assumed_deposit`: 낙찰자가 인수해야 하는 임차보증금. 추정매각가 = `winning_bid + assumed_deposit`
- 연식 유사(±5년), 입지 유사(거리 1km·같은 초교·같은 역·거점 소요시간 ±10분 중 몇 개 충족),
  같은 주 여부(본건 매각기일이 속한 월~금)는 `build_report.py`가 자동 계산한다.
