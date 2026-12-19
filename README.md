# 정부지원금·생활경제 Google Blogger 24/7 무료 자동화 패키지 (`auto-blog-blogger`)

매일 오전 9시(KST)에 최신 **정부지원금·환급금·연말정산·카드혜택·금리** 뉴스를 수집하고, **Gemini API(`gemini-3.5-flash-lite`)**로 한국어 SEO 블로그 글을 작성해 **Google Blogger(블로그스팟) API v3**로 자동 발행하는 무료 패키지입니다.

- **중복 발행 방지**: `data/seen_urls.json`(최신 200개 유지)을 GitHub 저장소에 자동 기록합니다.
- **초안 테스트 지원**: `BLOGGER_IS_DRAFT=true`로 설정하면 공개 전에 임시저장으로 먼저 확인할 수 있습니다.
- **수익화 블록 포함**: 선택형 애드센스 수동 광고 슬롯 및 쿠팡 파트너스 추천 박스(필수 대가성 고지 포함)를 자동 삽입합니다.

---

## 폴더 구조

```text
auto-blog-blogger/
├── .github/workflows/publish.yml   # 매일 09:00 KST 자동 실행 워크플로우
├── data/
│   └── seen_urls.json              # 발행 완료 기사 URL 기록 (최신 200개 유지)
├── src/
│   ├── __init__.py
│   ├── collector.py                # Google News 한국어 RSS 수집 및 중복 제거
│   ├── generator.py                # Gemini API 글 생성 + 애드센스/쿠팡 블록
│   └── publisher.py                # Google Blogger API v3 발행 모듈
├── .env.example                    # 로컬 실행용 환경변수 예시
├── .gitignore                      # .env, client_secret*.json 제외
├── get_blogger_token.py            # Refresh Token 및 Blog ID 1회 발급 도우미
├── main.py                         # 전체 파이프라인 실행 파일
├── requirements.txt
└── README.md
```

---

## 초보자 따라하기 (단계별 가이드)

### 1단계. 무료 Google Blogger 블로그 만들기
1. [Google Blogger](https://www.blogger.com/)에 구글 계정으로 로그인합니다.
2. **블로그 만들기**를 눌러 제목, 주소(`xxx.blogspot.com`), 표시 이름을 입력해 무료 블로그를 개설합니다.

### 2단계. Google AI Studio에서 `GEMINI_API_KEY` 발급
1. [Google AI Studio](https://aistudio.google.com/apikey)에 로그인합니다.
2. **Create API key**를 눌러 키를 발급받고 복사해 둡니다.

### 3단계. Google Cloud Console에서 Blogger API v3 활성화 및 OAuth 발급
1. [Google Cloud Console](https://console.cloud.google.com/)에 접속해 새 프로젝트(예: `auto-blogger`)를 만듭니다.
2. 왼쪽 메뉴 **API 및 서비스 → 라이브러리**에서 **Blogger API v3**를 검색해 **사용**을 클릭합니다.
3. 왼쪽 메뉴 **Google Auth Platform(또는 OAuth 동의 화면)**으로 이동해 다음을 설정합니다.
   - 앱 이름, 사용자 지원 이메일, 개발자 연락처 이메일 입력
   - 대상(Audience)에서 **외부(External)** 선택
   - **테스트 사용자(Test users)**에 **블로그를 만든 본인 Gmail 주소**를 반드시 추가합니다. (안 추가하면 로그인 시 액세스 차단 오류가 납니다!)
   - **중요: 대상(Audience) 화면에서 `앱 게시(Publish app)`를 눌러 게시 상태를 `프로덕션(In production)`으로 바꿉니다.** '테스트' 상태에서 받은 Refresh Token은 **7일 뒤 만료**되어 자동 발행이 `invalid_grant` 오류로 멈춥니다. 개인용이라 구글 앱 심사는 필요 없고, 로그인 때 "확인되지 않은 앱" 경고가 뜨면 `고급 → 이동`을 누르면 됩니다. 반드시 **게시 후에** 4단계 토큰 발급을 진행하세요.
4. **사용자 인증 정보(Credentials) → 사용자 인증 정보 만들기 → OAuth 클라이언트 ID**로 이동합니다.
   - 애플리케이션 유형: **데스크톱 앱(Desktop app)** 선택
   - 생성 후 표시되는 **클라이언트 ID(`GOOGLE_CLIENT_ID`)**와 **클라이언트 보안 비밀(`GOOGLE_CLIENT_SECRET`)**을 복사하거나 `client_secret.json`으로 내려받습니다.

### 4단계. `get_blogger_token.py`를 1회 실행해 토큰과 블로그 ID 얻기
내 PC 터미널에서 `auto-blog-blogger` 폴더로 이동한 뒤 아래 명령어를 실행합니다.

```bash
pip install -r requirements.txt
python get_blogger_token.py
```

1. `client_secret.json`이 폴더에 있으면 자동으로 읽고, 없으면 `GOOGLE_CLIENT_ID`와 `GOOGLE_CLIENT_SECRET`을 입력하라는 안내가 나옵니다.
2. 브라우저가 열리면 테스트 사용자로 등록한 **본인 Gmail**로 로그인하고 권한을 허용합니다. (경고 화면이 뜨면 `고급 → 안전하지 않은 페이지로 이동` 클릭)
3. 터미널에 출력된 아래 두 값을 복사해 둡니다.
   - `GOOGLE_REFRESH_TOKEN=...`
   - `BLOGGER_BLOG_ID=...`

### 5단계. GitHub Public 저장소 업로드 & Secrets 등록 & 첫 테스트
1. [GitHub](https://github.com/)에서 새 **Public** 저장소(예: `auto-blog-blogger`)를 만듭니다.
2. 압축을 푼 폴더 안의 모든 파일(`.github/workflows/publish.yml`, `.env.example`, `.gitignore` 등 숨김 파일 포함)을 업로드합니다.
   > 주의: `.env`와 `client_secret*.json`은 절대 GitHub에 올리지 마세요! (`.gitignore`에 이미 제외되어 있습니다.)
3. 저장소 **Settings → Secrets and variables → Actions → New repository secret**에서 아래 값을 등록합니다.

| Secret 이름 | 필수 여부 | 설명 |
| :--- | :---: | :--- |
| `GEMINI_API_KEY` | **필수** | Google AI Studio API 키 |
| `BLOGGER_BLOG_ID` | **필수** | 4단계에서 확인한 숫자형 블로그 ID |
| `GOOGLE_CLIENT_ID` | **필수** | 3단계에서 발급받은 OAuth 클라이언트 ID |
| `GOOGLE_CLIENT_SECRET` | **필수** | 3단계에서 발급받은 OAuth 클라이언트 보안 비밀 |
| `GOOGLE_REFRESH_TOKEN` | **필수** | 4단계에서 발급받은 Refresh Token |
| `BLOGGER_IS_DRAFT` | 선택 | 워크플로에 `'false'`(즉시 공개 발행)로 고정되어 있습니다. 초안으로 되돌리려면 `publish.yml`에서 `'true'`로 바꾸세요. 공개 발행 글에는 빨간 이미지 프롬프트 상자가 들어가지 않습니다. |
| `ADSENSE_CLIENT_ID` | 선택 | 수동 애드센스 사용 시 `ca-pub-...` 입력 |
| `ADSENSE_SLOT_ID` | 선택 | 수동 애드센스 광고 슬롯 ID |
| `COUPANG_PARTNERS_LINK` | 선택 | 쿠팡 파트너스 링크 (비워두면 글에 쿠팡 칸을 넣지 않음) |

4. 저장소 **Settings → Actions → General → Workflow permissions**에서 **Read and write permissions**를 선택하고 **Save**합니다. (그래야 `data/seen_urls.json`을 저장해 중복 발행을 막을 수 있습니다.)
5. **Actions** 탭 → **Daily Blogger Auto Publish** → **Run workflow**를 클릭해 첫 발행을 테스트합니다. 초록색 체크가 뜨면 Blogger 관리자 화면과 로그의 발행 URL에서 글을 확인하세요!

---

## 대표 이미지 (Gemini 앱에서 직접 만들기)

- (초안 모드일 때만) 매일 초안 맨 위에 **빨간 점선 상자**로 Gemini에 붙여넣을 한국어 이미지 프롬프트가 들어갑니다.
- 초안을 검토할 때: 프롬프트 복사 → [Gemini](https://gemini.google.com)에 붙여넣어 이미지 생성·다운로드 → **빨간 상자를 지우고** Blogger 편집기의 이미지 삽입 버튼으로 업로드 → 게시
- ⚠️ 빨간 상자는 작성자용 메모입니다. 지우지 않고 게시하면 독자에게 그대로 보이니 꼭 삭제하세요.
- (선택) API 자동 이미지 생성: 결제가 연결된 `GEMINI_API_KEY`가 있다면 워크플로의 `ENABLE_IMAGE`를 `'true'`로 바꾸면 Gemini 이미지 모델로 대표 이미지를 자동으로 넣습니다. (1K 기준 장당 약 $0.03, 이때는 빨간 상자가 생기지 않습니다.)

---

## AdSense & 쿠팡 파트너스 안내

- **Blogger 기본 애드센스 탭 vs 수동 광고 슬롯**:
  - 초보자는 Blogger 관리자 화면의 **수익(Earnings)** 탭에서 애드센스를 직접 연결하는 것이 가장 간편합니다. 이 경우 `ADSENSE_CLIENT_ID` / `ADSENSE_SLOT_ID`는 비워두세요.
  - 본문 상·하단에 수동 반응형 광고를 직접 넣고 싶을 때만 두 값을 GitHub Secrets에 입력하면 됩니다.
- **쿠팡 파트너스**:
  - [쿠팡 파트너스](https://partners.coupang.com/) 링크를 `COUPANG_PARTNERS_LINK`에 입력하면 모든 글 하단에 추천 박스가 들어갑니다. 비워두면 추천 박스와 고지 문구 모두 넣지 않습니다.
  - 공정거래위원회 필수 대가성 고지 문구(*"이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."*)는 코드에 기본 포함되어 있습니다.

---

## Claude Code에 붙여넣어 세팅 도움받기 (복사·붙여넣기용)

터미널에서 Claude Code를 사용할 때 아래 문장을 그대로 붙여넣으면 설정 과정을 단계별로 도와줍니다.

```text
현재 폴더의 auto-blog-blogger 프로젝트를 처음 세팅하려고 해.
1) requirements.txt 의존성을 설치하고 .env.example을 참고해 내가 채워야 할 환경변수를 체크리스트로 알려줘.
2) get_blogger_token.py를 실행하기 전에 Google Cloud Console에서 내가 해야 할 OAuth 설정을 쉽게 점검해 줘.
3) python get_blogger_token.py 실행 후 얻은 값으로 GitHub Secrets에 등록할 목록을 정리해 줘.
4) 보안상 .env와 client_secret*.json이 git에 올라가지 않는지 확인한 뒤, 테스트 실행 명령어까지 안내해 줘.
```
