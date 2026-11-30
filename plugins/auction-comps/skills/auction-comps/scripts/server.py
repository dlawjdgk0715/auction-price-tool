"""매매사례 검색 서버 (보고서 페이지의 검색창을 처리).

  python server.py [--port 8765] [--root <작업폴더>]
  브라우저: http://localhost:8765/?q=본오동 빌라

검색어 규칙
  - "2026-50477" 처럼 사건번호  -> <root>/경매조사/<사건번호>/index.html 이 있으면 그 보고서, 없으면 안내
  - 그 외 "동 이름 + 빌라/아파트"  -> 실거래 수집 후 매매사례 보고서 (같은 날 같은 검색은 저장본 재사용)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_trades_report as rpt  # noqa: E402
import trades  # noqa: E402

CASE = re.compile(r"^\s*(\d{4})\s*-?\s*(?:타경)?\s*(\d{1,7})\s*$")
TYPE_WORDS = {"아파트": "apt", "빌라": "rh", "다세대": "rh", "연립": "rh"}
NOISE = re.compile(r"(매매사례|실거래가?|매매|시세|조회|검색)")


def safe(e: Exception) -> str:
    """오류 문구에서 인증키·URL 쿼리를 가린다."""
    s = re.sub(r"(serviceKey|apiKey|appkey|KakaoAK)[=\s][^&\s'\")]+", r"\1=***", str(e), flags=re.I)
    return "조회 중 오류가 났어요: " + re.sub(r"\?[^\s'\")]+", "?…", s)


def search(q: str, root: Path) -> str:
    m = CASE.match(q)
    if m:
        case = f"{m.group(1)}-{m.group(2)}"
        page = root / "경매조사" / case / "index.html"
        if page.exists():  # 경매 보고서 위에도 같은 검색창을 붙여서 다른 검색으로 이어갈 수 있게
            bar = ('<form action="/" style="display:flex;gap:8px;max-width:720px;margin:14px 20px 0">'
                   f'<input name="q" value="{case}" style="flex:1;padding:10px 12px;border:1.5px solid #e6e9ef;border-radius:10px;font:700 16px sans-serif">'
                   '<button style="border:0;border-radius:10px;padding:0 18px;background:#2a78d6;color:#fff;font:700 14px sans-serif">검색</button></form>')
            return page.read_text(encoding="utf-8").replace("<body>", "<body>" + bar, 1)
        return rpt.render_message(q, f"<b>{case}</b> 사건은 아직 조사한 적이 없어요.<br>"
                                     "사건 조사는 탱크옥션 로그인과 화면 조작이 필요해서 이 페이지에서 바로 할 수 없어요. "
                                     f"Claude에게 <b>\"{case} 매각사례 조사해줘\"</b>라고 요청하면 보고서를 만든 뒤 여기서도 검색됩니다.")
    kind = next((v for k, v in TYPE_WORDS.items() if k in q), "rh")
    place = NOISE.sub("", re.sub("|".join(TYPE_WORDS), "", q)).strip()
    if not place:
        return rpt.render_message(q, "동 이름을 넣어 주세요. 예: <b>본오동 빌라</b>, <b>안산 사동 아파트</b>")
    folder = root / "매매사례" / f"{re.sub(r'[^0-9A-Za-z가-힣]+', '_', place)}_{kind}"
    cache = folder / "trades.json"
    today = dt.date.today().isoformat()
    data = json.loads(cache.read_text(encoding="utf-8")) if cache.exists() else None
    if not data or not data.get("generated", "").startswith(today):
        try:
            data = trades.collect(place, label=place, kind=kind)
        except SystemExit:  # 주소를 못 찾은 경우(geo.fail)
            return rpt.render_message(q, f"<b>{place}</b> 위치를 찾지 못했어요. 시·구를 붙여 다시 검색해 보세요. 예: <b>안산 {place}</b>")
        except Exception as e:  # 포털 장애 등: 저장본이 있으면 그걸 보여준다
            if data:
                data["generated"] += " (최신 아님: 새로 조회 실패)"
                return rpt.render(data, q)
            return rpt.render_message(q, safe(e))
        if not data["trades"]:
            return rpt.render_message(q, f"<b>{place}</b>에서 최근 2년간 {'아파트' if kind == 'apt' else '빌라'} 매매 기록을 찾지 못했어요.")
        folder.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return rpt.render(data, q)


def make_handler(root: Path, default_q: str):
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            u = urlparse(self.path)
            if u.path not in ("/", "/index.html"):
                self.send_error(404)
                return
            q = (parse_qs(u.query).get("q") or [default_q])[0].strip()
            try:
                body = search(q, root) if q else rpt.render_message("", "검색어를 입력해 주세요.")
            except Exception as e:  # 페이지에 원인을 보여준다
                body = rpt.render_message(q, safe(e))
            data = body.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *a):
            pass
    return H


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)  # 카카오 지도 도메인이 localhost:8765로 등록돼 있음
    ap.add_argument("--root", default=".", help="경매조사/·매매사례/ 폴더가 있는 작업 폴더")
    ap.add_argument("--q", default="", help="검색어 없이 열었을 때 기본 검색어")
    a = ap.parse_args()
    root = Path(a.root).resolve()
    print(f"http://localhost:{a.port}  (root: {root})", flush=True)
    ThreadingHTTPServer(("127.0.0.1", a.port), make_handler(root, a.q)).serve_forever()


if __name__ == "__main__":
    main()
