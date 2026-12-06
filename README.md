# 🥄 사주 한 스푼 (Saju Han Spoon)

파이오니어를 위한 한국어 사주 앱 — 사주팔자 · 오늘의 운세 · 원카드 타로 · 궁합 + Pi 결제.

- **무료**: 기본 사주, 오늘의 운세, 원카드 타로, 간단 궁합
- **유료(0.1 Test-Pi)**: 심층 사주 리포트, 궁합 심층 리포트

## 빠른 실행

```bash
pip install -r requirements.txt
cp .env.example .env        # .env 안에 PI_API_KEY 입력
python server.py            # http://localhost:5000
```

설정이 끝났는지 확인: `http://localhost:5000/api/health`

## 자세한 설명

처음이시면 **[SETUP_GUIDE.md](SETUP_GUIDE.md)** 를 순서대로 따라 해 주세요.
개발자 콘솔 로그인 → 테스트넷 앱 만들기 → API 키 → 실행 → 샌드박스 결제 테스트 → 무료 배포까지 모두 들어 있습니다.

## 구성

| 파일 | 역할 |
|---|---|
| `index.html` | 앱 화면 전체 (UI + 사주 계산 + Pi SDK 연동) |
| `server.py` | Flask 서버: 화면 제공 + 결제 승인/완료 |
| `lib/lunar.js` | 만세력 계산 라이브러리 (MIT, lunar-javascript v1.7.8) |
| `requirements.txt` | flask, requests, python-dotenv, gunicorn |
| `Procfile` | 무료 클라우드(Render 등) 실행 명령 |

## 주의

- `PI_API_KEY` 는 서버의 `.env` 에만 두세요. 절대 화면 코드·깃허브·채팅에 노출하지 마세요.
- 지갑 비밀구절(24단어)은 누구에게도 알려주지 마세요.
- 지금은 **테스트넷(Staging)** 설정입니다(`index.html` 의 `PI_SANDBOX = true`). 실제 출시는 프로덕션 앱을 새로 만들어야 합니다.
