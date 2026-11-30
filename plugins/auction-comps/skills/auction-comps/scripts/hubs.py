"""일자리 거점 목록 관리 (사용자는 대화로 요청하고, Claude가 이 스크립트를 호출).

목록은 세 곳을 합쳐서 쓴다.
  1) 기본 목록   : reference/job_hubs.md (플러그인에 포함)
  2) 스터디 공용 : 구글 시트 (저장소 주인이 reference/shared_hubs_url.txt 에 주소를 넣었을 때만)
                  시트 칸 순서: 지역 | 거점 | 추가한 사람 | 메모
  3) 내 목록     : ~/.auction-comps/my_hubs.csv (나만 쓰는 거점)

사용 예:
  python hubs.py list [--address "경기도 안산시 상록구 본오동 ..."]
  python hubs.py add --region 안산시 --name 시화MTV
  python hubs.py remove --region 안산시 --name 시화MTV
  python hubs.py share-line --region 안산시 --name 시화MTV [--by 홍길동] [--memo 메모]
"""
from __future__ import annotations

import argparse
import csv
import io
import re
from pathlib import Path

import requests

from common import KEY_DIR, out

HERE = Path(__file__).resolve().parent.parent
BUILTIN = HERE / "reference" / "job_hubs.md"
SHARED_URL_FILE = HERE / "reference" / "shared_hubs_url.txt"
MINE = KEY_DIR / "my_hubs.csv"
COMMON = "(공통)"


def _builtin() -> list[dict]:
    rows = []
    for line in BUILTIN.read_text(encoding="utf-8").splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 2 or cells[0] in ("대상 지역", "") or set(cells[0]) <= {"-"}:
            continue
        for name in [n.strip() for n in cells[1].split(",") if n.strip()]:
            rows.append({"region": cells[0], "name": name, "source": "기본"})
    return rows


def shared_url() -> str:
    if not SHARED_URL_FILE.exists():
        return ""
    for line in SHARED_URL_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            return line
    return ""


def _csv_url(url: str) -> str:
    m = re.search(r"/spreadsheets/d/([\w-]+)", url)
    if not m:
        return url
    gid = re.search(r"[#&?]gid=(\d+)", url)
    return f"https://docs.google.com/spreadsheets/d/{m.group(1)}/export?format=csv" + (f"&gid={gid.group(1)}" if gid else "")


def _shared() -> tuple[list[dict], str | None]:
    url = shared_url()
    if not url:
        return [], None
    try:
        r = requests.get(_csv_url(url), timeout=15)
        r.raise_for_status()
        r.encoding = "utf-8"
    except requests.RequestException as e:
        return [], f"공용 시트를 읽지 못해 기본 목록만 사용: {type(e).__name__}"
    rows = []
    for i, cells in enumerate(csv.reader(io.StringIO(r.text))):
        if i == 0 or len(cells) < 2 or not cells[0].strip() or not cells[1].strip():
            continue
        region = cells[0].strip()
        if region in ("공통", "(공통)"):
            region = COMMON
        rows.append({"region": region, "name": cells[1].strip(), "source": "스터디 공용",
                     "by": cells[2].strip() if len(cells) > 2 else ""})
    return rows, None


def _mine() -> list[dict]:
    if not MINE.exists():
        return []
    with MINE.open(encoding="utf-8-sig", newline="") as f:
        return [{"region": r["지역"], "name": r["거점"], "source": "내 목록"} for r in csv.DictReader(f) if r.get("거점")]


def _save_mine(rows: list[dict]) -> None:
    MINE.parent.mkdir(parents=True, exist_ok=True)
    with MINE.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["지역", "거점"])
        for r in rows:
            w.writerow([r["region"], r["name"]])


def all_hubs() -> tuple[list[dict], str | None]:
    shared, warn = _shared()
    rows, seen = [], set()
    for r in _mine() + shared + _builtin():
        k = (r["region"].replace(" ", ""), r["name"].replace(" ", ""))
        if k not in seen:
            seen.add(k)
            rows.append(r)
    return rows, warn


def matches(region: str, address: str) -> bool:
    if region == COMMON:
        return True
    r, a = region.replace(" ", ""), address.replace(" ", "")
    return r in a or (len(r) > 2 and r.rstrip("시군구") in a)


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    ls = sub.add_parser("list"); ls.add_argument("--address")
    for n in ("add", "remove", "share-line"):
        p = sub.add_parser(n); p.add_argument("--region", required=True); p.add_argument("--name", required=True)
        if n == "share-line":
            p.add_argument("--by", default=""); p.add_argument("--memo", default="")
    a = ap.parse_args()

    if a.cmd == "list":
        rows, warn = all_hubs()
        region_found = True
        if a.address:
            rows = [r for r in rows if matches(r["region"], a.address)]
            region_found = any(r["region"] != COMMON for r in rows)
        out({"hubs": rows, "region_found": region_found, "shared_sheet": shared_url() or None, "warning": warn})
    elif a.cmd == "add":
        rows = _mine()
        if not any(r["region"] == a.region and r["name"] == a.name for r in rows):
            rows.append({"region": a.region, "name": a.name})
        _save_mine(rows)
        out({"added": {"region": a.region, "name": a.name}, "where": "내 목록", "shared_sheet": shared_url() or None})
    elif a.cmd == "remove":
        rows = _mine()
        kept = [r for r in rows if not (r["region"] == a.region and r["name"] == a.name)]
        _save_mine(kept)
        others = [r for r in all_hubs()[0] if r["region"] == a.region and r["name"] == a.name]
        out({"removed_from_mine": len(rows) - len(kept), "still_in": sorted({r["source"] for r in others})})
    else:
        url = shared_url()
        out({"paste_row": f"{a.region}\t{a.name}\t{a.by}\t{a.memo}", "shared_sheet": url or None,
             "how": ("시트 맨 아래 빈 줄의 A칸을 클릭하고 붙여넣기(Ctrl+V) 하면 네 칸에 나눠 들어갑니다."
                     if url else "아직 공용 시트가 연결되지 않았습니다. 저장소 주인에게 이 줄을 보내 주세요.")})


if __name__ == "__main__":
    main()
