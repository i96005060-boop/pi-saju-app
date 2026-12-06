"""
사주 한 스푼 · Pi Network 결제 백엔드 (Flask)
================================================

이 파일이 하는 일
---------------
1. `index.html`(사주 앱 화면)을 브라우저에 보여 줍니다.
2. Pi 결제의 '서버 승인(approve)'과 '서버 완료(complete)'를 대신 처리합니다.

왜 서버가 필요한가요?
--------------------
Pi 결제는 화면(브라우저)만으로 끝나지 않습니다.
  - 화면: Pi.createPayment() 로 결제창을 띄웁니다.
  - 서버: Pi 서버(api.minepi.com)에 "이 결제를 승인합니다" / "완료했습니다"를 알려 줘야
          결제가 실제로 성립합니다.
이때 쓰는 열쇠가 개발자 콘솔에서 발급하는 **서버 API 키(PI_API_KEY)** 입니다.
API 키는 절대 브라우저(화면) 코드에 넣으면 안 되고, 이 서버의 `.env` 파일에만 둡니다.

실행 방법
--------
    pip install -r requirements.txt
    cp .env.example .env          # 그리고 .env 안에 API 키를 붙여넣기
    python server.py
    → 브라우저에서 http://localhost:5000 접속

자세한 순서는 SETUP_GUIDE.md 를 보세요.
"""

from __future__ import annotations

import logging
import os

import requests
from flask import Flask, jsonify, request, send_from_directory

# python-dotenv 는 .env 파일을 읽어 환경변수로 올려 주는 도구입니다.
# (설치가 안 되어 있어도 서버가 죽지 않도록 try/except 로 감쌌습니다.)
try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None


BASE_DIR = os.path.dirname(os.path.abspath(__file__))

if load_dotenv is not None:
    load_dotenv(os.path.join(BASE_DIR, ".env"))

PI_API_BASE = os.environ.get("PI_API_BASE", "https://api.minepi.com/v2")

# Pi App Studio(앱 스튜디오) 로그인 확인 주소 -------------------------------
# 브라우저가 Pi.authenticate 로 받은 accessToken 을 이 주소로 보내면,
# App Studio 가 검증한 사용자 정보(sessionToken, user)를 돌려 줍니다.
# (Pi 플랫폼의 구 API 인 /v2/me 대신 이 주소를 씁니다.)
APP_STUDIO_AUTH_URL = os.environ.get(
    "APP_STUDIO_AUTH_URL",
    "https://backend.appstudio-u7cm9zhmha0ruwv8.piappengine.com/pi/auth/v1/login",
)

PORT = int(os.environ.get("PORT", "5000"))

# 유료 상품 목록 -------------------------------------------------------------
# 금액은 파이(Pi) 단위입니다. 테스트넷(Staging)에서는 '테스트 파이'로 결제됩니다.
PRODUCTS = {
    "deep": {"name": "심층 사주 리포트", "amount": 0.1},
    "compat": {"name": "궁합 심층 리포트", "amount": 0.1},
}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
log = logging.getLogger("pi-saju")

app = Flask(__name__, static_folder=None)
app.json.ensure_ascii = False  # 한글이 \uXXXX 로 깨지지 않게


def api_key() -> str:
    """서버 API 키를 읽습니다.

    개발자 콘솔 화면에 따라 이름이 PI_API_KEY 또는 PI_NETWORK_API_KEY 로 표시됩니다.
    둘 중 무엇을 .env 에 넣어도 동작하도록 둘 다 확인합니다.
    """
    return (
        os.environ.get("PI_API_KEY", "").strip()
        or os.environ.get("PI_NETWORK_API_KEY", "").strip()
    )


def pi_request(method: str, path: str, key: str, payload: dict | None = None):
    """Pi 플랫폼 API(api.minepi.com)를 호출하는 공통 함수.

    Authorization 헤더는 반드시 `Key <서버 API 키>` 형식입니다.
    (사용자 토큰을 쓰는 /me 같은 주소는 `Bearer <토큰>` 형식을 따로 씁니다.)
    """
    url = f"{PI_API_BASE}{path}"
    try:
        resp = requests.request(
            method,
            url,
            headers={
                "Authorization": f"Key {key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=15,
        )
    except requests.RequestException as exc:
        log.warning("Pi API 통신 실패 %s %s: %s", method, path, exc)
        return 0, {"error": "network", "message": "Pi 서버와 통신하지 못했습니다."}

    try:
        data = resp.json()
    except ValueError:
        data = {"raw": resp.text[:300]}

    log.info("Pi API %s %s → %s", method, path, resp.status_code)
    return resp.status_code, data


def payment_error(status: int, data: dict | None = None):
    """Pi API 오류를 화면에 보여 줄 한국어 메시지로 바꿔 줍니다."""
    data = data or {}
    if status == 401:
        msg = "API 키가 올바르지 않습니다. 개발자 콘솔에서 키를 다시 확인해 주세요."
    elif status == 404:
        msg = "결제 정보를 찾을 수 없습니다. (결제 ID가 만료되었거나 잘못되었습니다.)"
    elif status == 409:
        msg = "이미 처리된 결제입니다."
    elif status == 0:
        msg = "Pi 서버와 통신하지 못했습니다. 잠시 후 다시 시도해 주세요."
    else:
        msg = (data.get("error") or data.get("message") or "Pi 서버가 요청을 거부했습니다.")

    return (
        jsonify(
            ok=False,
            code="pi_api_error",
            pi_status=status,
            message=msg,
            detail=data,
        ),
        status if status >= 400 else 502,
    )


# ---------------------------------------------------------------------------
# 화면(프론트엔드) 서빙
# ---------------------------------------------------------------------------
@app.get("/")
def index():
    return send_from_directory(BASE_DIR, "index.html")


@app.get("/lib/<path:filename>")
def lib_files(filename: str):
    """사주 계산 라이브러리(lib/lunar.js)만 따로 내보냅니다."""
    return send_from_directory(os.path.join(BASE_DIR, "lib"), filename)


@app.get("/pi-app-validation.txt")
def pi_app_validation():
    """Pi App Studio 앱 검증 파일.

    App Studio 가 앱 소유를 확인할 때 요청하는 파일입니다.
    파일 내용을 그대로 text/plain 으로 돌려줍니다.
    (이 경로를 따로 처리하므로 다른 라우트가 가로채지 않습니다.)
    """
    path = os.path.join(BASE_DIR, "pi-app-validation.txt")
    if not os.path.isfile(path):
        return ("pi-app-validation.txt 파일이 아직 없습니다.\n", 404, {"Content-Type": "text/plain"})
    with open(path, "r", encoding="utf-8") as fp:
        token = fp.read().strip()
    return (token, 200, {"Content-Type": "text/plain"})


@app.get("/validation-key.txt")
def validation_key():
    """도메인 소유 확인용 파일.

    Pi 개발자 콘솔에서 도메인 확인을 할 때, 콘솔이 알려 주는 문자열을
    이 이름의 파일로 저장해 두면 자동으로 내보내 줍니다.
    파일이 없으면 404 가 나는 것이 정상입니다.
    """
    path = os.path.join(BASE_DIR, "validation-key.txt")
    if not os.path.isfile(path):
        return ("validation-key.txt 파일이 아직 없습니다.\n", 404)
    with open(path, "r", encoding="utf-8") as fp:
        return (fp.read().strip(), 200, {"Content-Type": "text/plain; charset=utf-8"})


# ---------------------------------------------------------------------------
# 상태 확인 (설정이 제대로 됐는지 눈으로 확인하는 용도)
# ---------------------------------------------------------------------------
@app.get("/api/health")
def health():
    configured = bool(api_key())
    return jsonify(
        ok=True,
        service="saju-han-spoon",
        api_key_configured=configured,
        message=(
            "서버는 정상이고 API 키도 설정되어 있습니다."
            if configured
            else "서버는 정상이지만 PI_API_KEY 가 비어 있습니다. .env 파일을 확인해 주세요."
        ),
        products=PRODUCTS,
    )


# ---------------------------------------------------------------------------
# 로그인 확인: accessToken 을 App Studio 에서 교환 (Pi Auth)
# ---------------------------------------------------------------------------
@app.post("/api/auth/login")
def auth_login():
    """Pi.authenticate 로 받은 accessToken 만 받아 App Studio 에서 사용자 확인.

    - 브라우저가 함께 보낸 uid/username 은 읽지도, 믿지도 않습니다.
    - 서버가 App Studio 백엔드에 accessToken 을 보내고, 그 응답의 user 만 씁니다.
    """
    body = request.get_json(silent=True) or {}
    access_token = str(body.get("accessToken", "")).strip()
    if not access_token:
        return jsonify(ok=False, code="bad_request", message="accessToken 이 필요합니다."), 400

    try:
        resp = requests.post(
            APP_STUDIO_AUTH_URL,
            json={"accessToken": access_token},
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            timeout=15,
        )
    except requests.RequestException as exc:
        log.warning("App Studio 로그인 통신 실패: %s", exc)
        return (
            jsonify(ok=False, code="network", message="로그인 서버와 통신하지 못했습니다."),
            502,
        )

    try:
        data = resp.json()
    except ValueError:
        data = {}

    if resp.status_code != 200 or not isinstance(data, dict) or not data.get("user"):
        log.warning(
            "App Studio 로그인 거부 status=%s body=%s", resp.status_code, str(data)[:300]
        )
        return (
            jsonify(
                ok=False,
                code="invalid_token",
                message="로그인 정보를 확인하지 못했습니다.",
                pi_status=resp.status_code,
            ),
            401,
        )

    user = data.get("user") or {}
    log.info("App Studio 로그인 성공 uid=%s", str(user.get("uid"))[:12])
    return jsonify(
        ok=True,
        uid=user.get("uid"),
        username=user.get("username"),
        user={"uid": user.get("uid"), "username": user.get("username")},
        sessionToken=data.get("sessionToken"),
    )


# ---------------------------------------------------------------------------
# 1단계: 결제 승인 (Server-Side Approval)
# ---------------------------------------------------------------------------
@app.post("/api/payments/approve")
def approve_payment():
    key = api_key()
    if not key:
        return (
            jsonify(
                ok=False,
                code="no_api_key",
                message=(
                    "서버에 PI_API_KEY 가 설정되지 않았습니다. "
                    "pi-saju-app 폴더의 .env 파일에 개발자 콘솔에서 발급한 API 키를 넣고 "
                    "서버를 다시 실행해 주세요."
                ),
            ),
            503,
        )

    body = request.get_json(silent=True) or {}
    payment_id = str(body.get("paymentId", "")).strip()
    if not payment_id:
        return jsonify(ok=False, code="bad_request", message="paymentId 가 필요합니다."), 400

    # (1) 결제 내용을 먼저 조회해서 '금액 위조'가 없는지 확인합니다.
    status, payment = pi_request("GET", f"/payments/{payment_id}", key)
    if status != 200:
        return payment_error(status, payment)

    if str(payment.get("direction", "")).lower() not in ("", "user_to_app"):
        return jsonify(
            ok=False, code="bad_direction", message="사용자→앱 결제가 아닙니다."
        ), 400

    meta = payment.get("metadata") or {}
    product_key = str(meta.get("product", ""))
    product = PRODUCTS.get(product_key)
    if product is None:
        return jsonify(
            ok=False,
            code="unknown_product",
            message="알 수 없는 상품입니다. 앱을 새로고침한 뒤 다시 시도해 주세요.",
        ), 400

    try:
        paid = float(payment.get("amount", 0))
    except (TypeError, ValueError):
        paid = -1.0

    if abs(paid - float(product["amount"])) > 1e-9:
        log.warning("금액 불일치 payment=%s amount=%s expected=%s", payment_id, paid, product["amount"])
        return jsonify(
            ok=False,
            code="amount_mismatch",
            message="결제 금액이 상품 가격과 다릅니다.",
        ), 400

    pstatus = payment.get("status") or {}
    if pstatus.get("cancelled") or pstatus.get("user_cancelled"):
        return jsonify(ok=False, code="cancelled", message="취소된 결제입니다."), 409

    if pstatus.get("developer_approved"):
        # 네트워크 문제로 승인 요청이 두 번 온 경우: 이미 승인됨 → 성공으로 응답
        return jsonify(ok=True, already_approved=True, payment=payment)

    # (2) 승인 요청
    status, data = pi_request("POST", f"/payments/{payment_id}/approve", key)
    if status != 200:
        return payment_error(status, data)

    return jsonify(ok=True, payment=data)


# ---------------------------------------------------------------------------
# 2단계: 결제 완료 (Server-Side Completion)
# ---------------------------------------------------------------------------
@app.post("/api/payments/complete")
def complete_payment():
    key = api_key()
    if not key:
        return (
            jsonify(
                ok=False,
                code="no_api_key",
                message=(
                    "서버에 PI_API_KEY 가 설정되지 않았습니다. "
                    ".env 파일을 확인한 뒤 서버를 다시 실행해 주세요."
                ),
            ),
            503,
        )

    body = request.get_json(silent=True) or {}
    payment_id = str(body.get("paymentId", "")).strip()
    txid = str(body.get("txid", "")).strip()

    if not payment_id:
        return jsonify(ok=False, code="bad_request", message="paymentId 가 필요합니다."), 400
    if not txid:
        return jsonify(
            ok=False,
            code="bad_request",
            message="txid(블록체인 거래 번호)가 필요합니다.",
        ), 400

    status, data = pi_request(
        "POST", f"/payments/{payment_id}/complete", key, {"txid": txid}
    )
    if status != 200:
        return payment_error(status, data)

    # 완료 응답이 와도 '거래가 실제로 검증되었는지'는 따로 확인하는 것이 안전합니다.
    verify_status, verified = pi_request("GET", f"/payments/{payment_id}", key)
    vstatus = (verified.get("status") or {}) if verify_status == 200 else {}
    tx_verified = bool(vstatus.get("transaction_verified"))
    completed = bool(vstatus.get("developer_completed"))

    if verify_status == 200 and not (tx_verified and completed):
        log.warning(
            "완료 응답 후 상태 확인 필요 payment=%s verified=%s completed=%s",
            payment_id,
            tx_verified,
            completed,
        )

    return jsonify(
        ok=True,
        verified=tx_verified,
        developer_completed=completed,
        payment=data,
    )


# ---------------------------------------------------------------------------
# Pi 샌드박스(iframe)에서 화면이 뜨도록 하는 헤더
# ---------------------------------------------------------------------------
@app.after_request
def add_pi_headers(resp):
    # X-Frame-Options 를 보내면 샌드박스 iframe 안에서 앱이 차단됩니다.
    resp.headers.pop("X-Frame-Options", None)

    # Pi App Studio 미리보기는 *.piappengine.com 하위 호스트에서 앱을 iframe 으로 띄웁니다.
    resp.headers["Content-Security-Policy"] = (
        "frame-ancestors 'self' https://*.pinet.com https://*.minepi.com https://*.piappengine.com; "
        "connect-src 'self' https://socialchain.app https://api.minepi.com https://sdk.minepi.com; "
        "script-src 'self' 'unsafe-inline' https://sdk.minepi.com; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; "
        "base-uri 'self'"
    )

    if request.path.startswith("/api/") or request.path in ("/", "/pi-app-validation.txt"):
        resp.headers["Cache-Control"] = "no-store"
    return resp


if __name__ == "__main__":
    key_state = "설정됨 ✅" if api_key() else "비어 있음 ⚠️ (.env 확인 필요)"
    print("=" * 58)
    print("  사주 한 스푼 · Pi 결제 서버")
    print(f"  주소           : http://localhost:{PORT}")
    print(f"  PI_API_KEY     : {key_state}")
    print("  상태 확인      : http://localhost:%d/api/health" % PORT)
    print("=" * 58)
    # host="0.0.0.0" 으로 열면 같은 와이파이의 휴대폰에서도 접속할 수 있습니다.
    app.run(host="0.0.0.0", port=PORT, debug=False)
