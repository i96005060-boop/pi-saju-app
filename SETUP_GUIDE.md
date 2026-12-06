# 사주 한 스푼 · 처음부터 따라 하는 세팅 가이드

> **이 가이드는 코딩을 한 번도 해 보지 않은 분을 기준으로 썼어요.**
> 순서대로 따라 하면 ①내 컴퓨터에서 앱을 띄우고 ②파이 테스트넷(가짜 파이)으로 로그인·결제까지 확인할 수 있습니다.
> 마지막에는 휴대폰만으로 인터넷에 올리는 방법도 있어요.
>
> 기준 확인일: **2026년 12월 6일** (파이 공식 문서 `developers.minepi.com/agents.md`, Pi SDK 문서 `pi-apps.github.io/pi-sdk-docs` 기준)

---

## 0. 30초 요약

| 단계 | 하는 일 | 걸리는 시간 |
|---|---|---|
| 1 | 파이 개발자 콘솔에 Pi Browser로 로그인 | 5분 |
| 2 | 테스트넷(Staging) 앱 만들고 **API 키** 받기 | 10분 |
| 3 | 내 PC에서 앱 실행 (`python server.py`) | 15분 |
| 4 | 파이 샌드박스에서 **테스트 파이**로 로그인·결제 테스트 | 15분 |
| 5 | (선택) 무료 클라우드에 올려 휴대폰 파이 브라우저에서 열기 | 30분 |

> ⚠️ **가장 중요한 원칙 3가지**
> 1. **24개 단어 비밀구절(지갑 시드)** 은 절대 아무에게도 알려주지 마세요. 파이 팀도, 저도, 어떤 앱도 묻지 않습니다.
> 2. **API 키**는 오직 서버의 `.env` 파일에만 넣습니다. 화면(HTML) 코드나 깃허브, 채팅창에 붙여넣으면 안 돼요.
> 3. 지금은 **테스트넷**입니다. 실제 파이가 오가지 않고, 목록에도 올릴 수 없어요. 진짜 출시는 나중에 프로덕션 앱을 따로 만듭니다.

---

## 1. 이 폴더에 뭐가 들어 있나요?

```
pi-saju-app/
├─ index.html          ← 앱 화면 (사주·운세·타로·궁합 + Pi 로그인/결제 버튼)
├─ server.py           ← 결제 승인·완료를 처리하는 작은 서버
├─ requirements.txt    ← 서버가 쓰는 부품 목록 (flask, requests, python-dotenv)
├─ .env.example        ← API 키를 넣는 파일의 견본 (복사해서 .env로 사용)
├─ Procfile            ← 무료 클라우드(Render)에서 쓰는 실행 명령
├─ SETUP_GUIDE.md      ← 지금 읽고 있는 이 문서
├─ README.md           ← 짧은 요약
└─ lib/lunar.js        ← 사주(만세력) 계산 라이브러리 (MIT 라이선스, lunar-javascript v1.7.8)
```

**왜 서버가 필요한가요?**
파이 결제는 화면만으로 끝나지 않습니다. 화면이 결제창을 띄우면, 서버가 파이 서버(`api.minepi.com`)에 "이 결제 승인해 주세요" → "완료됐습니다"를 알려 줘야 결제가 성립합니다.
그때 쓰는 비밀 열쇠가 **API 키**이고, 이 열쇠는 절대 화면에 두면 안 되기 때문에 `server.py`가 대신 처리합니다.

---

## 2. 준비물 체크리스트

- [ ] 파이 계정 (마이닝 앱 가입 + 이메일 인증)
- [ ] 휴대폰의 **Pi Browser** 앱
- [ ] 파이 지갑 (테스트넷 지갑이면 충분)
- [ ] **컴퓨터** (윈도우/맥) — 3단계 실행용. 없으면 5단계(휴대폰만)로 가세요.
- [ ] 인터넷

> 💡 **PC가 없어도 됩니다.** 3~4단계는 PC에서 하는 게 가장 편하지만, 5단계의 "휴대폰만으로 배포" 방법으로도 테스트할 수 있어요. 다만 처음에는 PC가 있는 편이 문제를 찾기 쉽습니다.

---

## 3. 1단계 — 파이 개발자 콘솔에 로그인

1. 컴퓨터 브라우저에서 **https://developers.minepi.com** 에 접속합니다.
   (예전 안내에 나오는 `developers.minepi.com/devconsole` 주소로 들어가면 메인 화면으로 이동합니다. 메인 화면에서 로그인하면 됩니다.)
2. 화면에 **QR 코드**가 나옵니다.
3. 휴대폰에서 **Pi Browser**를 열고, 주소창 옆의 QR 스캔 기능으로 그 QR을 찍습니다.
4. Pi Browser 안에서 "로그인/승인" 버튼을 누르면 컴퓨터 화면이 로그인된 상태로 바뀝니다.
5. 처음이라면 **파이 개발자 약관(Pi Developer Terms)** 동의 화면이 나옵니다. 내용을 읽고 동의해 주세요.

> 📱 휴대폰만 있다면: Pi Browser 주소창에 **`develop.pinet.com`** 을 입력해도 같은 개발자 화면이 열립니다. (휴대폰 화면에서는 조금 불편할 수 있어요.)

✅ **확인**: 콘솔에 내 파이 사용자 이름이 보이고, 앱 목록(또는 "New App" 버튼)이 나오면 성공입니다.

---

## 4. 2단계 — 테스트넷(Staging) 앱 만들고 API 키 받기

### 4-1. 앱 만들기

1. **New App** (또는 "Register a New App") 버튼을 누릅니다.
2. 아래 값을 채웁니다.

| 항목 | 넣을 값 (예시) |
|---|---|
| App Name | `사주 한 스푼` (영문·숫자·공백 권장. 이 이름으로 주소가 만들어져요) |
| Description | `사주팔자·오늘의 운세·원카드 타로·궁합을 보는 한국어 앱. 심층 리포트는 소액 파이 결제.` |
| App Network | **Pi Testnet (Staging)** ← 반드시 테스트넷! |
| Development URL | `http://localhost:5000` (3단계에서 서버를 켤 주소) |
| Production URL | 비워 두거나, 5단계에서 배포한 주소를 나중에 넣습니다. |

> 🚨 **네트워크는 나중에 바꿀 수 없습니다.**
> 테스트넷으로 만든 앱은 프로덕션으로 전환할 수 없고, **목록(Ecosystem Listing)에도 올릴 수 없습니다.**
> 실제 출시할 때는 프로덕션 앱을 **새로** 만들어야 합니다. 지금은 테스트넷으로 만드세요.

3. 저장하면 앱 대시보드가 나옵니다. 이 화면의 주소를 기억해 두세요(나중에 설정을 바꿀 때 다시 들어옵니다).

### 4-2. API 키 발급

1. 앱 대시보드 아래쪽 **API Key** 섹션을 찾습니다.
2. **Generate new key** (또는 새 키 만들기)를 누릅니다.
3. 화면에 긴 문자열이 나옵니다. **이것이 서버 API 키**입니다.
4. 복사해서 메모장에 임시로 붙여 두세요. (화면을 닫으면 다시 못 볼 수 있어요.)
   - 새 키를 만들면 **이전 키는 즉시 무효**가 됩니다. 키를 잃어버리면 새로 만들면 됩니다.
5. 이 키를 **채팅이나 스크린샷으로 공유하지 마세요.** 나중에 `.env` 파일에만 넣습니다.

> 💡 콘솔 화면에 따라 이름이 `PI_API_KEY` 또는 `PI_NETWORK_API_KEY` 로 보입니다.
> 이 프로젝트는 **둘 다** 인식합니다. 어느 쪽이든 `.env`에 넣으면 됩니다.

### 4-3. 앱 지갑 만들기 (결제 테스트에 필요)

1. 앱 대시보드의 **체크리스트(App Checklist)** 를 엽니다.
2. **Wallet / 앱 지갑 만들기** 단계를 찾아 안내대로 진행합니다.
3. 지갑이 없으면 결제 테스트 때 파이가 "App Wallet Misconfigured" 같은 오류를 낼 수 있습니다.
4. 지갑을 만들면 나오는 **지갑 주소**는 앱이 파이를 받을 주소입니다.
   - **지갑의 비밀구절(시드)은 절대 서버 코드나 깃허브에 넣지 마세요.** (이 앱은 사용자→앱 결제만 쓰므로 서버에 시드가 필요 없습니다.)

✅ **확인**: 대시보드에 앱 이름, Testnet 표시, API Key, 지갑이 준비되어 있으면 2단계 완료.

---

## 5. 3단계 — 내 컴퓨터에서 앱 실행하기

### 5-1. 파이썬 설치 (처음 한 번만)

**윈도우**
1. https://www.python.org/downloads/ 에서 **Download Python** 버튼을 누릅니다.
2. 설치 파일을 실행하고, 첫 화면의 **"Add python.exe to PATH"** 체크박스를 **반드시 체크**한 뒤 Install.
3. 시작 메뉴에서 `cmd` 를 검색해 **명령 프롬프트**를 엽니다.
4. 아래를 입력해 버전이 나오면 성공:

```
python --version
```

**맥**
1. `python3 --version` 을 터미널에서 실행해 봅니다. 버전이 나오면 그대로 사용.
2. 안 나오면 https://www.python.org/downloads/ 에서 설치합니다.

### 5-2. 폴더 풀기와 이동

1. 받은 `pi-saju-app.zip` 을 풉니다. (예: 바탕화면)
2. 명령 프롬프트(윈도우) 또는 터미널(맥)에서 그 폴더로 이동합니다.

윈도우에서 쉬운 방법: 압축을 푼 `pi-saju-app` 폴더를 탐색기로 열고, 주소 표시줄에 `cmd` 를 입력하고 Enter.
→ 그 폴더에서 명령 프롬프트가 바로 열립니다.

```
cd 바탕화면\pi-saju-app     ← (맥: cd ~/Desktop/pi-saju-app)
```

### 5-3. 부품 설치 (처음 한 번만)

```
pip install -r requirements.txt
```

> 맥에서 `pip`가 없다고 하면 `pip3 install -r requirements.txt` 로 실행하세요.
> 설치 중 빨간 글씨가 잔뜩 나와도 마지막에 `Successfully installed ...` 가 나오면 정상입니다.
> 윈도우에서 `gunicorn` 관련 경고가 보여도 괜찮아요. 내 PC에서 실행할 때는 `python server.py` 를 쓰기 때문에 필요 없습니다.

### 5-4. API 키 넣기 (.env 파일 만들기)

1. 폴더 안의 **`.env.example`** 파일을 복사해 같은 폴더에 붙여넣습니다.
2. 이름을 **`.env`** 로 바꿉니다. (앞의 점 포함, 뒤에 `.txt` 붙이지 않기)
   - 윈도우에서 확장자가 안 보이면: 탐색기 상단 **보기 → 파일 이름 확장명** 체크 후 이름을 바꿉니다.
   - "확장자를 바꾸면 사용할 수 없게 될 수 있습니다" 경고가 나오면 **예**.
3. `.env` 를 메모장으로 열고, 발급받은 키를 넣습니다.

```
PI_API_KEY=여기에_발급받은_키를_붙여넣기
```

> 키 앞뒤에 공백이나 따옴표를 넣지 마세요. `PI_API_KEY=` 다음에 바로 붙여넣으면 됩니다.
> 콘솔에서 키 이름이 `PI_NETWORK_API_KEY` 로 보였다면 `PI_NETWORK_API_KEY=...` 로 넣어도 됩니다.

### 5-5. 서버 켜기

```
python server.py
```

이런 화면이 나오면 성공입니다.

```
==========================================================
  사주 한 스푼 · Pi 결제 서버
  주소           : http://localhost:5000
  PI_API_KEY     : 설정됨 ✅
  상태 확인      : http://localhost:5000/api/health
==========================================================
```

> ⚠️ **이 창을 닫으면 앱도 꺼집니다.** 테스트하는 동안에는 그대로 두세요.
> 끄고 싶을 때는 이 창에서 `Ctrl + C`.

### 5-6. 화면 확인

브라우저에서 **http://localhost:5000** 을 엽니다.

- 위쪽에 노란 배너로 **"미리보기 모드"** 가 보이는 게 정상입니다. (일반 브라우저에서는 파이 로그인이 안 되니까요.)
- 생년월일을 넣고 **사주 보기** → 사주 원국·오행·기질이 나오면 성공!
- 오늘의 운세 / 원카드 타로 / 궁합도 모두 눌러 보세요. (무료 기능은 여기서 다 됩니다.)

**설정이 제대로 됐는지 확인하는 주소**: http://localhost:5000/api/health

```json
{"ok":true,"api_key_configured":true, ... }
```

`api_key_configured` 가 `false` 면 `.env` 파일 이름이나 위치가 틀린 것입니다. (3단계 문제 해결 표 참고)

### 5-7. 3단계에서 자주 나는 문제

| 증상 | 원인 | 해결 |
|---|---|---|
| `python` 을 찾을 수 없다고 나옴 | 파이썬 PATH 미설정 | 파이썬을 다시 설치하며 "Add to PATH" 체크, 또는 `py server.py` 시도 |
| `pip` 를 찾을 수 없음 | 맥/리눅스 | `pip3 install -r requirements.txt` |
| `ModuleNotFoundError: No module named 'flask'` | 부품 설치 안 됨 | `pip install -r requirements.txt` 다시 |
| 서버는 켜지는데 화면이 안 열림 | 포트 충돌 | 다른 창이 5000을 쓰는지 확인. 또는 `PORT=5050 python server.py` (맥) / `set PORT=5050 && python server.py` (윈도우) |
| `/api/health` 에서 `api_key_configured: false` | `.env` 이름/위치/형식 오류 | 파일 이름이 정확히 `.env` 인지, `pi-saju-app` 폴더 안에 있는지, `PI_API_KEY=` 뒤에 키가 있는지 확인. 서버를 껐다 켜기 |
| 화면은 뜨는데 "Pi SDK를 불러오지 못했습니다" | 인터넷 차단/광고 차단 | 일반 브라우저 미리보기에서는 문제 없음. 파이 테스트는 샌드박스에서 |

---

## 6. 4단계 — 파이 샌드박스에서 테스트 파이로 로그인·결제

샌드박스는 **내 PC에서 켠 앱을 파이 브라우저처럼 띄워 주는 연습장**입니다.
여기서 결제하면 **진짜 돈이 아닌 테스트 파이(Test-Pi)** 가 오갑니다.

### 6-1. 샌드박스 열기

1. 서버가 켜져 있는지 확인 (`python server.py` 창이 살아 있어야 함).
2. 개발자 콘솔 앱 대시보드 → **App Checklist** → **"Run Development App in the Sandbox"** (또는 Sandbox URL) 를 엽니다.
   - Development URL 이 `http://localhost:5000` 으로 되어 있어야 합니다.
3. 샌드박스 페이지에 **승인 코드(Authorization code)** 가 보입니다.
4. 휴대폰 Pi Browser → **Pi Utilities** (파이 유틸리티) → 맨 아래 **Authorize Sandbox** → 코드를 입력합니다.
5. 잠시 후 샌드박스 안에 앱 화면이 뜹니다.

> 🚨 **`localhost` 주소를 휴대폰 Pi Browser에 직접 입력해도 열리지 않습니다.** `localhost`는 그 컴퓨터 안에서만 통하는 주소이기 때문입니다. 반드시 **샌드박스**를 통해서 여세요.

### 6-2. 로그인 테스트

1. 앱 오른쪽 위 **Pi 로그인** 버튼을 누릅니다.
2. 파이 승인 화면이 뜨면 허용합니다. (처음 한 번은 "이 앱에 내 정보를 공유할까요?" 같은 동의 창이 나옵니다.)
3. 버튼이 **@내아이디** 로 바뀌면 로그인 성공입니다.

### 6-3. 결제 테스트 (0.1 테스트 파이)

1. **심층 리포트** 탭(또는 사주 화면 아래)의 **리포트 열기** 버튼을 누릅니다.
2. 결제창에 `0.1 π` 와 메모가 보입니다. 승인하면 결제가 진행됩니다.
3. 화면에 단계가 순서대로 체크됩니다.
   - Pi 로그인 확인 → 결제창 열기 → **서버 승인** → 블록체인 기록 → **서버 완료 처리**
4. "결제 완료 🎉" 가 나오고 리포트가 열리면 **전체 흐름 성공**입니다.
5. 서버 창(명령 프롬프트)에도 이런 기록이 남습니다.

```
INFO Pi API GET /payments/... → 200
INFO Pi API POST /payments/.../approve → 200
INFO Pi API POST /payments/.../complete → 200
```

> 💡 **테스트 파이가 부족할 때**: Pi Browser에서 지갑을 열고 네트워크를 **Testnet**으로 바꾸면 테스트 파이가 보입니다. 지갑이 없다면 테스트넷 지갑을 먼저 만들고, 지갑 화면의 안내(테스트 파이 받기)를 따라 충전하세요.

### 6-4. 잘 안 될 때

| 증상 | 원인 | 해결 |
|---|---|---|
| 샌드박스에 앱이 안 뜸 / 흰 화면 | 서버 꺼짐, Development URL 불일치 | 서버 켜기, 콘솔의 Development URL을 `http://localhost:5000` 으로 수정 |
| "refused to frame" / iframe 차단 | 서버 헤더 문제 | 이 프로젝트의 `server.py` 는 샌드박스용 헤더(`frame-ancestors`, `X-Frame-Options` 제거)를 이미 넣었습니다. 다른 서버로 바꿨다면 그 서버에도 같은 설정이 필요합니다 |
| 로그인 버튼이 반응 없음 | 샌드박스 승인 코드 미입력 | 6-1의 3~4번 다시 |
| 결제창에서 "App Wallet Misconfigured" | 앱 지갑 미설정 | 개발자 콘솔 → 앱 지갑 만들기(4-3) |
| 결제 단계에서 "API 키가 올바르지 않습니다" | 키 오타/만료 | 콘솔에서 새 키 발급 → `.env` 수정 → 서버 재시작 |
| "서버에 PI_API_KEY 가 설정되지 않았습니다" | `.env` 미적용 | 파일 이름·위치 확인 후 서버 재시작 |
| 결제는 됐는데 화면이 안 열림 | 새로고침으로 상태 초기화 | 다시 열면 대개 열려 있습니다. 계속 안 되면 결제 ID를 확인해 서버 로그와 비교 |

---

## 7. 5단계 — (선택) 휴대폰만으로 인터넷에 올리기

PC 없이도 무료 클라우드에 올려 **공개 HTTPS 주소**를 만들 수 있습니다.
파이 브라우저는 HTTPS 공개 주소로 앱을 열기 때문에, 이 단계를 하면 샌드박스 없이도 휴대폰에서 테스트할 수 있어요.

### 7-1. 준비

- GitHub 계정 (무료)
- Render 계정 (무료, 카드 등록 없이 가능) — https://render.com

### 7-2. 파일 올리기 (GitHub)

1. GitHub에 로그인 → **New repository** → 이름 `pi-saju-app` → **Private** 선택 → Create.
2. 저장소 화면에서 **Add file → Upload files** 를 누르고, 압축을 푼 폴더 안의 파일들을 올립니다.
   - ⚠️ **`.env` 파일은 절대 올리지 마세요.** (`.gitignore` 에 이미 적혀 있지만, 업로드할 때 직접 선택하지 않으면 됩니다.)
   - `index.html`, `server.py`, `requirements.txt`, `Procfile`, `README.md`, `SETUP_GUIDE.md`, `lib` 폴더를 올리면 됩니다.
3. **Commit changes**.

> 휴대폰만 있다면 GitHub 앱/모바일 웹에서도 업로드할 수 있습니다. 파일 4~5개라 금방 끝납니다.

### 7-3. Render에 올리기

1. Render 대시보드 → **New +** → **Web Service** → GitHub 저장소 연결.
2. 설정:
   - **Language/Runtime**: Python 3
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `gunicorn server:app --bind 0.0.0.0:$PORT`
     (폴더의 `Procfile` 을 자동으로 읽기도 합니다. 안 되면 `python server.py` 로 바꿔도 됩니다.)
   - **Instance Type**: **Free**
3. **Environment Variables** 에 추가:
   - Key: `PI_API_KEY` / Value: 발급받은 API 키 (붙여넣기)
4. **Create Web Service** → 몇 분 기다리면 `https://내앱이름.onrender.com` 주소가 나옵니다.
5. 그 주소 뒤에 `/api/health` 를 붙여 열어 `"api_key_configured": true` 인지 확인합니다.

> ⏰ Render 무료 플랜은 **15분 동안 접속이 없으면 잠들고**, 다시 열 때 약 1분 걸립니다. 테스트할 때 첫 화면이 늦게 뜨는 건 정상입니다.
> (750시간/월 무료 한도가 있어요.)

### 7-4. 파이 콘솔에 주소 등록 + 도메인 확인

1. 개발자 콘솔 → 앱 대시보드 → **Production URL**(또는 Frontend URL) 에 `https://내앱이름.onrender.com` 을 넣고 저장합니다.
2. **도메인 소유 확인(Verify domain)** 을 누르면, 콘솔이 **확인용 문자열**을 보여 줍니다.
3. 그 문자열을 `validation-key.txt` 라는 파일로 만들어 앱 폴더(깃허브)에 올리면, 이 서버가 `https://내앱이름.onrender.com/validation-key.txt` 로 자동으로 내보내 줍니다.
   - 파일 내용은 **문자열만** (따옴표·설명 없이) 넣으세요.
4. Render가 다시 배포된 뒤 콘솔의 **Verify** 를 다시 누릅니다.
5. 성공하면 `pi_url`(예: `https://내앱이름.pinet.com`)이 나옵니다. 휴대폰 **Pi Browser** 주소창에 그 주소를 입력해 열어 보세요.

> 🚨 `validation-key.txt` 는 **한 번만 쓰는 확인용 비밀**입니다. 깃허브에 공개 저장소로 올리지 말고, 확인이 끝나면 지워도 됩니다.

### 7-5. 휴대폰에서 확인

- Pi Browser에서 `pi_url` 을 열면 상단에 **테스트넷 표시(검정·노랑 줄무늬)** 가 보입니다.
- **Pi 로그인** → 결제까지 그대로 테스트해 보세요.

---

## 8. 실제 출시(Production)로 가려면

지금 앱은 **테스트넷(Staging)** 입니다. 실제 파이오니어에게 공개하려면:

1. **프로덕션(Mainnet) 앱을 새로 만듭니다.** (테스트넷 앱은 전환 불가)
2. 새 앱의 **API 키**를 발급해 서버의 `PI_API_KEY` 를 교체합니다.
3. `index.html` 위쪽의 설정을 바꿉니다.

```js
const PI_SANDBOX = true;   →   const PI_SANDBOX = false;
```

4. 공개 HTTPS 주소를 등록하고 도메인 확인을 마칩니다.
5. **앱 목록(Ecosystem Listing)** 을 작성해 심사를 제출합니다.
   - 아이콘(로고), 부제목, 스크린샷, 카테고리, 언어가 필요합니다.
   - 심사에는 시간이 걸릴 수 있습니다.
6. 실제 파이 결제가 오가므로, 세금·환불·고객 응대 정책도 함께 준비하세요.

> 💡 파이 개발자 콘솔에는 **AI 코딩 에이전트용 MCP 서버**(`developers.minepi.com/mcp`)도 있습니다. Cursor·Claude Code 같은 도구에 연결하면 앱 등록·URL 설정·도메인 확인 같은 일을 대화로 처리할 수 있어요. 다만 결제·지갑·API 키 같은 민감한 값은 여전히 직접 관리해야 합니다.

---

## 9. 앱 손보는 법 (가격·문구 바꾸기)

| 바꾸고 싶은 것 | 파일 | 위치 |
|---|---|---|
| 상품 이름·가격 | `index.html` | 위쪽 `const PRODUCTS = { deep: {...}, compat: {...} }` |
| 상품 이름·가격(서버 검증) | `server.py` | `PRODUCTS = { "deep": {...}, "compat": {...} }` |
| 결제 메모 문구 | `index.html` | `memo: \`사주 한 스푼 · ${product.name}\`` |
| 앱 이름·제목 | `index.html` | `<title>`, `.brand h1` |
| 테스트넷/프로덕션 전환 | `index.html` | `const PI_SANDBOX = true/false` |
| 결제 로그 확인 | 터미널 | `python server.py` 창 |

> 🚨 **가격은 두 곳을 똑같이 바꿔야 합니다.** 화면 가격과 서버 가격이 다르면 서버가 결제를 거부합니다(일부러 그렇게 만든 안전장치예요).

새 상품을 추가하려면 `PRODUCTS` 에 항목을 하나 더 넣고, 화면에서 `purchase("새키", ...)` 를 호출하면 됩니다.

---

## 10. 보안 주의사항 (꼭 읽어 주세요)

- 🔐 **24개 단어 비밀구절 / 지갑 시드**: 누구에게도 알려주지 마세요. "지갑 복구해 드립니다", "KYC 대행" 은 전부 사기입니다.
- 🔑 **API 키**: 서버의 `.env`(또는 호스팅 환경변수)에만. 화면 코드, 깃허브, 채팅, 스크린샷에 노출되면 즉시 콘솔에서 **새 키 발급**으로 교체하세요.
- 🧾 **결제 금액은 서버가 검증**합니다. 이미 `server.py` 가 결제 내용을 조회해 상품·금액이 맞는지 확인한 뒤 승인합니다.
- 🖥️ **유료 콘텐츠 보호의 한계**: 지금은 결제 후 리포트가 브라우저에서 열리는 방식이라, 마음먹으면 개발자 도구로 열 수 있습니다. 실제 서비스에서는 ① 서버에 결제 내역을 저장하고 ② 리포트 내용을 서버에서 내려주는 방식으로 바꾸는 것이 좋습니다. (다음 단계 참고)
- 🧪 **테스트넷에서는 실제 돈이 오가지 않습니다.** 다만 습관을 들이는 게 좋아요.
- 📜 **운세 앱의 고지**: 재미·참고용이라는 문구를 앱 하단에 넣어 두었습니다. 투자·의료·법률 조언으로 오해되지 않게 유지하세요.

---

## 11. 이 앱의 사주 계산은 얼마나 정확한가요?

- 연·월·일·시의 **사주 8글자(간지)** 는 검증된 만세력 라이브러리(`lib/lunar.js`, lunar-javascript)로 계산합니다.
- **절기(입춘 등)** 기준으로 월주를 계산하고, **음력→양력 변환**도 지원합니다.
- **시주**는 한국 만세력 관례(자시 23:30~01:29)를 적용했습니다.
- 다만 다음은 참고해 주세요.
  - 음력 변환은 표준 만세력 데이터 기준이라, 아주 드물게 하루 차이가 날 수 있습니다(한국 천문연구원 음양력과 미세한 차이 가능).
  - 태어난 시간을 모르면 시주 없이 6글자로 봅니다.
  - 해석 문구는 재미를 위한 것으로, 전문 역술 상담을 대체하지 않습니다.

---

## 12. 다음에 해볼 만한 것

1. **유료 콘텐츠를 서버에서 내려주기** — 결제 기록을 서버에 저장하고, 리포트 내용도 서버에서만 제공하면 복제를 막을 수 있습니다.
2. **만세력 정확도 높이기** — 대운·세운·신살·십이운성 등 계산을 확장.
3. **리포트 저장/공유** — 결과를 이미지로 저장해 친구에게 보내기.
4. **파이 알림(Notification)** — 오늘의 운세를 아침에 알려 주기.
5. **목록 등록** — 프로덕션 앱으로 전환해 Pi Ecosystem 에 소개.
6. **다국어** — 영어·중국어 지원으로 파이오니어 전체를 대상으로.

---

## 13. 참고한 공식 문서

- 파이 개발자용 에이전트 안내: https://developers.minepi.com/agents.md
- 파이 개발자 콘솔: https://developers.minepi.com
- Pi SDK 문서(초기화·로그인·결제): https://pi-apps.github.io/pi-sdk-docs/platform/SdkReference
- 플랫폼 API(승인/완료): https://pi-apps.github.io/pi-sdk-docs/platform/PlatformAPI
- 샌드박스 사용법: https://pi-apps.github.io/pi-sdk-docs/getting-started/Sandbox
- 앱 등록 안내: https://pi-apps.github.io/pi-sdk-docs/getting-started/RegisterApp
- 만세력 라이브러리: https://github.com/6tail/lunar-javascript (MIT)
- 무료 호스팅: https://render.com/docs/free

---

## 부록 A. 결제 흐름 한눈에 보기

```
[사용자]  결제 버튼
   │
   ▼
[index.html] Pi.createPayment({amount, memo, metadata})
   │
   ├─ onReadyForServerApproval(paymentId)
   │      → POST /api/payments/approve  →  [server.py]
   │            → GET  api.minepi.com/v2/payments/{id}   (금액·상품 검증)
   │            → POST api.minepi.com/v2/payments/{id}/approve
   │
   ├─ (사용자가 지갑에서 서명 → 블록체인 기록)
   │
   ├─ onReadyForServerCompletion(paymentId, txid)
   │      → POST /api/payments/complete →  [server.py]
   │            → POST api.minepi.com/v2/payments/{id}/complete  {txid}
   │            → GET  api.minepi.com/v2/payments/{id}   (검증 상태 확인)
   ▼
[사용자]  리포트 열림
```

## 부록 B. 서버 API 목록

| 주소 | 하는 일 |
|---|---|
| `GET /` | 앱 화면 |
| `GET /lib/lunar.js` | 만세력 라이브러리 |
| `GET /api/health` | 서버·API 키 상태 확인 |
| `GET /api/me` | 로그인한 사용자 확인(선택) |
| `POST /api/payments/approve` | 결제 승인 (본문: `{"paymentId":"..."}`) |
| `POST /api/payments/complete` | 결제 완료 (본문: `{"paymentId":"...","txid":"..."}`) |
| `GET /validation-key.txt` | 도메인 소유 확인용 파일(있을 때만) |
