"""첫 실행 점검: 파이썬 패키지 설치, 개인 키 파일 생성, 키 입력 여부·작동 확인.

  python setup_check.py          # 패키지·키 파일 점검
  python setup_check.py --ping   # 각 API에 실제로 1회 호출해 작동 확인
키 값 자체는 절대 출력하지 않는다.
"""
from __future__ import annotations

import importlib
import json
import subprocess
import sys

PKGS = {"requests": "requests", "dotenv": "python-dotenv", "PIL": "pillow"}


def ensure_packages() -> list[str]:
    missing = []
    for mod, pip_name in PKGS.items():
        try:
            importlib.import_module(mod)
        except ImportError:
            missing.append(pip_name)
    if missing:
        subprocess.run([sys.executable, "-m", "pip", "install", "--user", "-q", *missing], check=False)
    return missing


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    report: dict = {"python": sys.version.split()[0]}
    report["installed_now"] = ensure_packages()

    from common import KEY_FILE, KEY_NAMES, ensure_key_file, load_keys

    report["key_file"] = str(KEY_FILE)
    report["key_file_created_now"] = ensure_key_file()
    keys = load_keys()
    report["keys_filled"] = {k: bool(keys.get(k)) for k in KEY_NAMES}

    if "--ping" in sys.argv:
        import requests
        ping: dict = {}
        if keys.get("KAKAO_REST_KEY"):
            r = requests.get("https://dapi.kakao.com/v2/local/search/keyword.json", params={"query": "서울역"},
                             headers={"Authorization": f"KakaoAK {keys['KAKAO_REST_KEY']}"}, timeout=10)
            ping["kakao_local"] = "OK" if r.ok else f"실패 {r.status_code} {r.text[:120]}"
            r = requests.get("https://apis-navi.kakaomobility.com/v1/directions",
                             params={"origin": "126.9707,37.5547", "destination": "127.0276,37.4979"},
                             headers={"Authorization": f"KakaoAK {keys['KAKAO_REST_KEY']}"}, timeout=10)
            ping["kakao_navi"] = "OK" if r.ok else f"실패 {r.status_code} {r.text[:120]}"
        if keys.get("ODSAY_KEY"):
            r = requests.get("https://api.odsay.com/v1/api/searchPubTransPathT",
                             params={"SX": 126.9707, "SY": 37.5547, "EX": 127.0276, "EY": 37.4979,
                                     "apiKey": keys["ODSAY_KEY"]}, timeout=15)
            ping["odsay"] = "실패 " + json.dumps(r.json().get("error"), ensure_ascii=False)[:160] \
                if r.ok and "error" in r.json() else ("OK" if r.ok else f"실패 {r.status_code}")
        if keys.get("DATA_GO_KR_KEY"):
            r = requests.get("https://apis.data.go.kr/1613000/RTMSDataSvcRHTrade2/getRTMSDataSvcRHTrade2",
                             params={"serviceKey": keys["DATA_GO_KR_KEY"], "LAWD_CD": "11110",
                                     "DEAL_YMD": "202501", "numOfRows": 1}, timeout=20)
            ok = r.ok and ("<resultCode>00" in r.text or "<resultCode>000" in r.text)
            ping["molit_rh"] = "OK" if ok else f"실패 {r.status_code} {r.text[:160]}"
        report["ping"] = ping

    todo = [k for k, v in report["keys_filled"].items() if not v]
    report["next"] = (f"{KEY_FILE} 에 다음 키를 입력하세요: {', '.join(todo)}" if todo else "모든 키 입력됨")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    sys.path.insert(0, __import__("os").path.dirname(__file__))
    main()
