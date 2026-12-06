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

import json
import logging
import os
import threading
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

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
# 이 카탈로그가 결제 검증의 유일한 기준입니다. 화면(브라우저)이 보낸 금액이나
# 상품 정보는 믿지 않고, Pi API 에서 다시 조회한 결제 내용과 이 표를 비교합니다.
PRODUCTS = {
    "deep": {"name": "심층 사주 리포트", "amount": 0.1},
    "compat": {"name": "궁합 심층 리포트", "amount": 0.1},
}

# 이용 권한(entitlement) 기록 -------------------------------------------------
# 같은 payment_id 로 완료 요청이 여러 번 와도 권한은 딱 한 번만 부여합니다.
# (프로세스가 재시작되어도 유지되도록 작은 JSON 파일에 남깁니다.)
ENTITLEMENTS_PATH = os.environ.get(
    "ENTITLEMENTS_PATH", os.path.join(BASE_DIR, "entitlements.json")
)
_entitlement_lock = threading.Lock()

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


def payment_status(payment: dict) -> dict:
    """결제 객체의 status 묶음을 안전하게 꺼냅니다."""
    status = payment.get("status")
    return status if isinstance(status, dict) else {}


def is_cancelled(payment: dict) -> bool:
    st = payment_status(payment)
    return bool(
        st.get("cancelled") or st.get("user_cancelled") or st.get("developer_cancelled")
    )


def validate_payment(payment: dict, payment_id: str):
    """Pi 에서 조회한 결제가 서버 카탈로그와 정확히 일치하는지 검증합니다.

    확인 항목
      - direction 이 user_to_app (사용자 → 앱) 인지
      - metadata.product 가 서버 카탈로그의 상품인지
      - amount 가 그 상품의 서버 가격과 같은지

    반환: (product_key, product_dict, error_response or None)
    error_response 가 None 이 아니면 그대로 화면에 돌려주면 됩니다.
    """
    direction = str(payment.get("direction", "")).strip()
    if direction != "user_to_app":
        log.warning(
            "결제 방향 불일치 payment=%s direction=%r", payment_id, direction
        )
        return None, None, (
            jsonify(
                ok=False,
                code="bad_direction",
                message="사용자→앱 결제가 아닙니다.",
            ),
            400,
        )

    meta = payment.get("metadata")
    if not isinstance(meta, dict):
        meta = {}
    product_key = str(meta.get("product", "")).strip()
    product = PRODUCTS.get(product_key)
    if product is None:
        log.warning("알 수 없는 상품 payment=%s product=%r", payment_id, product_key)
        return None, None, (
            jsonify(
                ok=False,
                code="unknown_product",
                message="알 수 없는 상품입니다. 앱을 새로고침한 뒤 다시 시도해 주세요.",
            ),
            400,
        )

    try:
        paid = Decimal(str(payment.get("amount")))
    except (InvalidOperation, TypeError, ValueError):
        paid = Decimal("-1")
    if paid != Decimal(str(product["amount"])):
        log.warning(
            "금액 불일치 payment=%s amount=%s expected=%s",
            payment_id,
            payment.get("amount"),
            product["amount"],
        )
        return None, None, (
            jsonify(
                ok=False,
                code="amount_mismatch",
                message="결제 금액이 상품 가격과 다릅니다.",
            ),
            400,
        )

    return product_key, product, None


def _load_entitlements() -> dict:
    try:
        with open(ENTITLEMENTS_PATH, "r", encoding="utf-8") as fp:
            data = json.load(fp)
            return data if isinstance(data, dict) else {}
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        log.warning("entitlement 기록을 읽지 못했습니다: %s", exc)
        return {}


def grant_entitlement(payment_id: str, product_key: str, uid: str):
    """결제 1건당 이용 권한을 딱 한 번만 부여합니다.

    같은 payment_id 로 다시 호출되면 기존 기록을 그대로 돌려주고
    newly_granted=False 를 반환합니다. (중복 완료 요청에도 권한은 1회)
    """
    with _entitlement_lock:
        store = _load_entitlements()
        existing = store.get(payment_id)
        if isinstance(existing, dict):
            return existing, False

        record = {
            "paymentId": payment_id,
            "product": product_key,
            "uid": uid,
            "grantedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        store[payment_id] = record
        try:
            folder = os.path.dirname(ENTITLEMENTS_PATH)
            if folder:
                os.makedirs(folder, exist_ok=True)
            tmp_path = f"{ENTITLEMENTS_PATH}.tmp"
            with open(tmp_path, "w", encoding="utf-8") as fp:
                json.dump(store, fp, ensure_ascii=False, indent=2)
            os.replace(tmp_path, ENTITLEMENTS_PATH)
        except OSError as exc:
            # 기록 저장에 실패해도 결제 응답 자체는 막지 않습니다.
            log.warning("entitlement 기록 저장 실패: %s", exc)
        return record, True


def payment_error(status: int, data: dict | None = None):
    """Pi API 오류를 화면에 보여 줄 한국어 메시지로 바꿔 줍니다."""
    if not isinstance(data, dict):
        data = {"raw": str(data)[:300]}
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


def bad_payment_body(status: int, data) -> tuple:
    """Pi 가 200 을 줬는데 본문이 결제 객체가 아닐 때의 방어 응답."""
    log.warning("Pi 결제 응답 형식 오류 status=%s body=%s", status, str(data)[:200])
    return (
        jsonify(
            ok=False,
            code="pi_api_error",
            message="결제 정보를 확인하지 못했습니다. 잠시 후 다시 시도해 주세요.",
        ),
        502,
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
        payment_api_version="catalog+pi-lookup+idempotent-v1",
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

    # (1) 결제 내용을 먼저 조회해서 금액·상품·방향 위조가 없는지 확인합니다.
    #     화면이 보낸 금액은 아예 믿지 않고 Pi 서버가 가진 결제 정보만 씁니다.
    status, payment = pi_request("GET", f"/payments/{payment_id}", key)
    if status != 200:
        return payment_error(status, payment)
    if not isinstance(payment, dict):
        return bad_payment_body(status, payment)

    if is_cancelled(payment):
        return jsonify(ok=False, code="cancelled", message="취소된 결제입니다."), 409

    product_key, _product, error = validate_payment(payment, payment_id)
    if error is not None:
        return error

    # (2) 이미 승인/완료된 결제면 중복 승인을 다시 요청하지 않고 성공으로 응답합니다.
    st = payment_status(payment)
    if st.get("developer_completed"):
        log.info("이미 완료된 결제의 승인 요청 payment=%s", payment_id)
        return jsonify(
            ok=True,
            already_approved=True,
            already_completed=True,
            paymentId=payment_id,
            product=product_key,
            payment=payment,
        )
    if st.get("developer_approved"):
        log.info("이미 승인된 결제의 승인 요청 payment=%s", payment_id)
        return jsonify(
            ok=True,
            already_approved=True,
            paymentId=payment_id,
            product=product_key,
            payment=payment,
        )

    # (3) 승인 요청
    status, data = pi_request("POST", f"/payments/{payment_id}/approve", key)
    if status == 409:
        # 두 요청이 동시에 들어와 뒤엣것이 409 를 받은 경우: 실제 상태를 다시 확인해
        # 이미 승인되어 있으면 같은 결제를 두 번 승인한 것이 아니므로 성공으로 응답합니다.
        re_status, re_payment = pi_request("GET", f"/payments/{payment_id}", key)
        if re_status == 200 and isinstance(re_payment, dict):
            re_st = payment_status(re_payment)
            if re_st.get("developer_approved") or re_st.get("developer_completed"):
                log.info("동시 승인 요청 → 이미 승인됨 payment=%s", payment_id)
                return jsonify(
                    ok=True,
                    already_approved=True,
                    paymentId=payment_id,
                    product=product_key,
                    payment=re_payment,
                )
        return payment_error(status, data)
    if status != 200:
        return payment_error(status, data)

    return jsonify(
        ok=True,
        already_approved=False,
        paymentId=payment_id,
        product=product_key,
        payment=data,
    )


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

    # (1) 완료 처리 전에 Pi 서버의 결제 내용을 먼저 조회해 검증합니다.
    status, payment = pi_request("GET", f"/payments/{payment_id}", key)
    if status != 200:
        return payment_error(status, payment)
    if not isinstance(payment, dict):
        return bad_payment_body(status, payment)

    if is_cancelled(payment):
        return jsonify(ok=False, code="cancelled", message="취소된 결제입니다."), 409

    product_key, _product, error = validate_payment(payment, payment_id)
    if error is not None:
        return error

    uid = str(payment.get("user_uid") or "")
    st = payment_status(payment)

    # (2) 이미 완료된 결제: 완료 API 를 다시 부르지 않고 멱등 응답합니다.
    #     권한 기록은 payment_id 기준이라 몇 번을 불러도 1회만 부여됩니다.
    if st.get("developer_completed"):
        record, newly_granted = grant_entitlement(payment_id, product_key, uid)
        log.info(
            "이미 완료된 결제의 완료 요청 payment=%s entitlement_new=%s",
            payment_id,
            newly_granted,
        )
        return jsonify(
            ok=True,
            already_completed=True,
            paymentId=payment_id,
            product=product_key,
            verified=bool(st.get("transaction_verified")),
            developer_completed=True,
            entitlement_granted=newly_granted,
            entitlement=record,
        )

    if not txid:
        # 화면이 txid 를 빠뜨린 경우에도, Pi 결제 객체에 기록된 txid 는 쓸 수 있습니다.
        tx = payment.get("transaction")
        if isinstance(tx, dict):
            txid = str(tx.get("txid") or "").strip()
    if not txid:
        return (
            jsonify(
                ok=False,
                code="bad_request",
                message="txid(블록체인 거래 번호)가 필요합니다.",
            ),
            400,
        )

    # (3) 완료 요청
    status, data = pi_request(
        "POST", f"/payments/{payment_id}/complete", key, {"txid": txid}
    )
    if status == 409:
        # 동시 완료 요청 등으로 409 가 오면 실제 상태를 확인해 이미 완료됐는지 봅니다.
        re_status, re_payment = pi_request("GET", f"/payments/{payment_id}", key)
        if re_status == 200 and isinstance(re_payment, dict):
            re_st = payment_status(re_payment)
            if re_st.get("developer_completed"):
                re_product, _p, re_error = validate_payment(re_payment, payment_id)
                if re_error is not None:
                    return re_error
                record, newly_granted = grant_entitlement(
                    payment_id, re_product, str(re_payment.get("user_uid") or "")
                )
                log.info("동시 완료 요청 → 이미 완료됨 payment=%s", payment_id)
                return jsonify(
                    ok=True,
                    already_completed=True,
                    paymentId=payment_id,
                    product=re_product,
                    verified=bool(re_st.get("transaction_verified")),
                    developer_completed=True,
                    entitlement_granted=newly_granted,
                    entitlement=record,
                )
        return payment_error(status, data)
    if status != 200:
        return payment_error(status, data)

    # (4) 완료 응답이 와도 '거래가 실제로 검증되었는지'는 따로 확인합니다.
    verify_status, verified = pi_request("GET", f"/payments/{payment_id}", key)
    vst = payment_status(verified) if verify_status == 200 and isinstance(verified, dict) else {}
    tx_verified = bool(vst.get("transaction_verified"))
    completed = bool(vst.get("developer_completed"))

    if verify_status != 200:
        log.warning("완료 후 상태 조회 실패 payment=%s status=%s", payment_id, verify_status)
    elif not (tx_verified and completed):
        log.warning(
            "완료 응답 후 상태 확인 필요 payment=%s verified=%s completed=%s",
            payment_id,
            tx_verified,
            completed,
        )

    # 완료 요청이 200 으로 수락됐으므로 Pi 쪽 결제는 성립한 것으로 보고,
    # 이용 권한은 payment_id 기준으로 1회만 기록합니다.
    record, newly_granted = grant_entitlement(payment_id, product_key, uid)

    return jsonify(
        ok=True,
        already_completed=False,
        paymentId=payment_id,
        product=product_key,
        verified=tx_verified,
        developer_completed=completed,
        entitlement_granted=newly_granted,
        entitlement=record,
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
