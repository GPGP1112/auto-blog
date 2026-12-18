# 정부지원금·생활경제 24/7 무료 자동화 블로그 (`auto-blog`)

서버 비용 **0원**으로 매일 오전 9시(KST)에 최신 **정부지원금·환급금·연말정산·카드혜택·금리** 뉴스를 수집하고, **Gemini API(`gemini-2.5-flash`)**로 SEO 최적화 한국어 블로그 글을 작성해 **GitHub Pages**에 자동 발행하는 완성형 패키지입니다.

---

## 주요 기능

- **무료 24/7 자동화**: GitHub Actions(`cron: '0 0 * * *'`, 매일 오전 9시 KST) + GitHub Pages(`/docs`) 사용
- **중복 없는 뉴스 수집**: Google News 한국어 RSS 2개 카테고리 수집 + `data/seen_urls.json` 중복 방지(최신 200건 유지)
- **구조화된 AI 글쓰기**: `google-genai` SDK(`gemini-2.5-flash`) JSON 스키마 출력으로 제목·요약·시맨틱 HTML 본문·해시태그·추천 키워드 생성
- **자동 SEO & 수익화 슬롯**:
  - `docs/posts/` 개별 SEO HTML(Open Graph, Canonical, JSON-LD `BlogPosting`)
  - `docs/index.html`, `docs/sitemap.xml`, `data/posts.json`(최신 100건 유지) 자동 갱신
  - Google AdSense 반응형 광고 슬롯(`ADSENSE_CLIENT_ID`, `ADSENSE_SLOT_ID`)
  - 쿠팡 파트너스 추천 블록 및 법정 필수 대가성 고지 문구 자동 삽입

---

## 폴더 구조

```text
auto-blog/
├── .github/workflows/publish.yml   # 매일 09:00 KST 자동 실행 워크플로우
├── data/
│   ├── posts.json                  # 발행 글 메타데이터 (최신 100개 유지)
│   └── seen_urls.json              # 수집 완료 URL 목록 (최신 200개 유지)
├── docs/                           # GitHub Pages 공개 폴더
│   ├── .nojekyll                   # Jekyll 빌드 비활성화 (정적 HTML 직접 서빙)
│   └── index.html                  # 초기 안내 페이지 (첫 발행 시 자동 갱신)
├── src/
│   ├── __init__.py
│   ├── collector.py                # Google News RSS 수집 및 중복 제거
│   ├── generator.py                # Gemini API 글 생성 + 애드센스/쿠팡 블록
│   └── publisher.py                # HTML, index.html, sitemap.xml 생성
├── .env.example                    # 로컬 테스트용 환경변수 예시
├── .gitignore
├── main.py                         # 전체 파이프라인 실행 진입점
├── requirements.txt
└── README.md
```

---

## 초보자 따라하기 (총 10분 완성)

### 1단계. Google AI Studio에서 Gemini API 키 발급받기
1. [Google AI Studio](https://aistudio.google.com/apikey)에 구글 계정으로 로그인합니다.
2. **Create API key** 버튼을 눌러 새 API 키를 발급받고 안전한 곳에 복사해 둡니다.
3. 이 키는 나중에 GitHub Secrets의 `GEMINI_API_KEY`에 등록합니다. (절대 코드나 공개 저장소에 직접 적지 마세요.)

### 2단계. GitHub에 Public 저장소(Repository) 만들기
1. [GitHub](https://github.com/)에 로그인 후 오른쪽 상단 **+** → **New repository**를 클릭합니다.
2. **Repository name**에 원하는 이름(예: `auto-blog`)을 입력합니다.
3. **Public**을 선택합니다. (무료 계정에서 GitHub Pages와 무제한에 가까운 Actions 무료 시간을 사용하려면 Public이 유리합니다.)
4. **Create repository**를 클릭합니다.

### 3단계. 프로젝트 파일 업로드하기
압축을 푼 `auto-blog/` 폴더 안의 **모든 파일과 숨김 파일**을 방금 만든 저장소에 올립니다.

> **중요 (숨김 파일 누락 주의!)**
> `.github/workflows/publish.yml`, `.gitignore`, `.env.example`, `docs/.nojekyll`처럼 점(`.`)으로 시작하는 파일은 운영체제에서 숨겨져 보일 수 있습니다.
> - **권장 방법 (Git CLI 사용)**: 터미널에서 `auto-blog` 폴더로 이동한 뒤 아래 명령어를 실행하면 숨김 파일까지 한 번에 안전하게 올라갑니다.
>   ```bash
>   git init
>   git add .
>   git commit -m "init: auto blog setup"
>   git branch -M main
>   git remote add origin https://github.com/<내_깃허브_아이디>/<저장소_이름>.git
>   git push -u origin main
>   ```
> - **웹 브라우저로 직접 올릴 때**: GitHub 저장소 화면에서 **uploading an existing file**을 누른 뒤, 폴더의 숨김 파일 표시(Mac: `Cmd + Shift + .`, Windows: 탐색기 → 보기 → 숨긴 항목)를 켜고 `.github` 폴더와 `docs/.nojekyll`까지 빠짐없이 드래그해 커밋하세요.

### 4단계. GitHub Secrets(비밀 환경변수) 등록하기
1. GitHub 저장소 상단 메뉴에서 **Settings** → 왼쪽 메뉴 **Secrets and variables** → **Actions**로 이동합니다.
2. **New repository secret** 버튼을 눌러 아래 항목을 등록합니다.

| Secret 이름 | 필수 여부 | 입력 예시 및 설명 |
| :--- | :---: | :--- |
| `GEMINI_API_KEY` | **필수** | 1단계에서 발급받은 Gemini API 키 |
| `SITE_URL` | **권장** | 본인 블로그 주소 (마지막 `/` 제외)<br>예: `https://내아이디.github.io/auto-blog` |
| `ADSENSE_CLIENT_ID` | 선택 | 애드센스 승인 후 입력 (예: `ca-pub-1234567890123456`) |
| `ADSENSE_SLOT_ID` | 선택 | 애드센스 광고 단위 슬롯 ID (예: `1234567890`) |
| `COUPANG_PARTNERS_LINK` | 선택 | 쿠팡 파트너스 다이나믹/추천 링크 (비워두면 글 주제별 쿠팡 검색 링크 자동 연결) |

### 5단계. GitHub Actions 쓰기 권한 켜기
자동화 봇이 새 글을 `docs/`와 `data/`에 커밋·푸시할 수 있도록 권한을 허용합니다.
1. 저장소 **Settings** → 왼쪽 메뉴 **Actions** → **General**로 이동합니다.
2. 아래로 내려 **Workflow permissions** 항목에서 **Read and write permissions**를 선택합니다.
3. **Save** 버튼을 클릭합니다.

### 6단계. GitHub Pages 활성화하기
1. 저장소 **Settings** → 왼쪽 메뉴 **Pages**로 이동합니다.
2. **Build and deployment** → **Source**를 `Deploy from a branch`로 유지합니다.
3. **Branch**에서 `main` 브랜치와 **`/docs`** 폴더를 선택한 뒤 **Save**를 누릅니다.
4. 1~2분 뒤 상단에 표시되는 `https://<내아이디>.github.io/<저장소이름>/` 주소로 접속해 초기 안내 페이지가 뜨는지 확인합니다.

### 7단계. 첫 발행 수동 테스트 (`Run workflow`)
매일 오전 9시까지 기다리지 않고 지금 바로 테스트할 수 있습니다.
1. 저장소 상단 **Actions** 탭을 클릭합니다.
2. 왼쪽 목록에서 **Daily Auto Blog Publish**를 선택합니다.
3. 오른쪽 **Run workflow** → 초록색 **Run workflow** 버튼을 클릭합니다.
4. 약 30초~1분 뒤 초록색 체크 표시(✔)가 뜨면 블로그 주소로 접속해 첫 글이 정상 발행되었는지 확인합니다!

---

## 추후 수익화 및 검색 노출 확장 가이드

### 1. Google Search Console(구글 검색 등록)
1. [Google Search Console](https://search.google.com/search-console/)에서 **URL 접두어** 방식으로 본인 블로그 주소(`https://<내아이디>.github.io/<저장소이름>/`)를 등록합니다.
2. HTML 태그 또는 HTML 파일 업로드 방식으로 소유권을 인증합니다.
3. 왼쪽 메뉴 **Sitemaps**에서 `sitemap.xml`을 입력하고 제출합니다. 새 글이 발행될 때마다 `docs/sitemap.xml`이 자동 갱신됩니다.

### 2. Google AdSense 연동
1. 블로그에 양질의 글이 15~30개 이상 쌓인 뒤 [Google AdSense](https://www.google.com/adsense/)에 사이트를 등록합니다.
2. 승인 후 발급받은 `ca-pub-...` ID와 광고 슬롯 ID를 GitHub Secrets의 `ADSENSE_CLIENT_ID`, `ADSENSE_SLOT_ID`에 입력하면 다음 발행부터 자동으로 광고 영역이 활성화됩니다.

### 3. 쿠팡 파트너스 연동
1. [쿠팡 파트너스](https://partners.coupang.com/) 가입 후 본인 링크를 발급받습니다.
2. GitHub Secrets의 `COUPANG_PARTNERS_LINK`에 등록하면 모든 글 하단의 추천 버튼이 해당 링크로 연결됩니다.
3. 공정거래위원회 규정에 따른 필수 대가성 고지 문구(*"이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."*)는 코드에 기본 포함되어 있습니다.

---

## 로컬 PC에서 테스트하고 싶을 때

```bash
cd auto-blog
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # .env 파일에 GEMINI_API_KEY 입력
python main.py
```

발행된 결과는 `docs/index.html`을 브라우저로 열어 바로 확인할 수 있습니다.
