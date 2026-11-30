"""공통 유틸: 개인 API 키 로드, JSON 출력, 거리 계산.

키는 플러그인 폴더가 아니라 각 사용자 PC의 개인 폴더에서만 읽는다.
  Windows: C:\\Users\\<이름>\\.auction-comps\\keys.env
  macOS/Linux: ~/.auction-comps/keys.env
환경변수(KAKAO_REST_KEY 등)가 있으면 그것이 우선한다.
"""
from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

KEY_DIR = Path.home() / ".auction-comps"
KEY_FILE = KEY_DIR / "keys.env"
KEY_NAMES = ["KAKAO_REST_KEY", "KAKAO_JS_KEY", "DATA_GO_KR_KEY", "ODSAY_KEY"]

KEY_TEMPLATE = """# 경매 매각사례 조사(auction-comps) - 개인 API 키
# 각자 본인 명의로 발급받은 키를 넣으세요. 다른 사람과 공유하지 마세요.
# 발급 방법은 플러그인 README.md 참고.

# 카카오 developers (https://developers.kakao.com) > 내 애플리케이션 > 앱 키
#   플랫폼 > Web 사이트 도메인에 http://localhost:8765 등록
#   제품 설정 > 카카오맵 활성화
KAKAO_REST_KEY=
KAKAO_JS_KEY=

# 공공데이터포털 (https://www.data.go.kr) 일반 인증키 (Encoding/Decoding이 따로 보이면 Decoding)
#   활용신청 6개: 연립다세대·아파트 매매 실거래가, 연립다세대·아파트 전월세 실거래가, 차세대 온비드 2종 (README 참고)
DATA_GO_KR_KEY=

# ODsay LAB (https://lab.odsay.com) Server 키 (내 PC 공인 IP 등록 필요)
ODSAY_KEY=
"""


def ensure_key_file() -> bool:
    """키 파일이 없으면 빈 템플릿을 만든다. 새로 만들었으면 True."""
    if KEY_FILE.exists():
        return False
    KEY_DIR.mkdir(parents=True, exist_ok=True)
    KEY_FILE.write_text(KEY_TEMPLATE, encoding="utf-8")
    return True


def load_keys() -> dict[str, str]:
    keys: dict[str, str] = {}
    if KEY_FILE.exists():
        for line in KEY_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            keys[k.strip()] = v.strip().strip('"').strip("'")
    for name in KEY_NAMES:
        if os.environ.get(name):
            keys[name] = os.environ[name]
    return keys


def require_key(name: str) -> str:
    keys = load_keys()
    val = keys.get(name, "")
    if not val:
        created = ensure_key_file()
        fail(
            f"{name} 키가 없습니다. {KEY_FILE} 파일에 본인 키를 입력하세요."
            + (" (빈 키 파일을 방금 만들었습니다)" if created else ""),
            code=2,
        )
    return val


def out(data) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def fail(msg: str, code: int = 1) -> None:
    print(json.dumps({"error": msg}, ensure_ascii=False), file=sys.stderr)
    sys.exit(code)


def haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def walk_min(meters: float) -> int:
    """도보 분(분당 67m 가정, 직선거리 기준이라 실제보다 짧게 나올 수 있음)."""
    return max(1, round(meters / 67))
