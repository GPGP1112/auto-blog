"""Google Blogger API v3용 GOOGLE_REFRESH_TOKEN과 BLOGGER_BLOG_ID를 1회 발급받는 도우미 스크립트입니다.

실행 방법:
    python get_blogger_token.py

지원하는 인증 정보 입력 방식 (우선순위 순):
1. 현재 폴더에 client_secret.json 파일이 있으면 자동 사용
2. .env 파일(또는 환경변수)에 GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET이 있으면 자동 사용
3. 둘 다 없으면 터미널에서 직접 입력받기
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES = ["https://www.googleapis.com/auth/blogger"]


def _build_flow() -> InstalledAppFlow:
    """사용 가능한 OAuth 클라이언트 정보로 InstalledAppFlow 객체를 생성합니다."""
    client_secret_file = Path("client_secret.json")
    if client_secret_file.exists():
        print("[안내] 현재 폴더의 client_secret.json 파일을 사용합니다.")
        return InstalledAppFlow.from_client_secrets_file(
            str(client_secret_file),
            scopes=SCOPES,
        )

    client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    client_secret = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()

    if not client_id:
        client_id = input("GOOGLE_CLIENT_ID를 입력하세요: ").strip()
    if not client_secret:
        client_secret = input("GOOGLE_CLIENT_SECRET을 입력하세요: ").strip()

    if not client_id or not client_secret:
        raise ValueError("GOOGLE_CLIENT_ID와 GOOGLE_CLIENT_SECRET은 필수입니다.")

    client_config = {
        "installed": {
            "client_id": client_id,
            "client_secret": client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": ["http://localhost"],
        }
    }
    return InstalledAppFlow.from_client_config(client_config, scopes=SCOPES)


def main() -> None:
    load_dotenv()
    print("=== Google Blogger API v3 토큰 및 블로그 ID 발급 도우미 ===")

    flow = _build_flow()
    print("\n브라우저 창이 열리면 블로그를 만든 구글 계정으로 로그인하고 권한을 허용해 주세요...")
    credentials = flow.run_local_server(
        port=0,
        access_type="offline",
        prompt="consent",
    )

    refresh_token = credentials.refresh_token or ""
    if not refresh_token:
        print(
            "\n[주의] refresh_token을 받지 못했습니다. "
            "구글 계정 보안 설정에서 기존 앱 권한을 삭제한 뒤 다시 실행해 주세요."
        )
        return

    print("\n============================================================")
    print("아래 값을 복사해 .env 또는 GitHub Secrets에 등록하세요!")
    print("============================================================")
    print(f"GOOGLE_REFRESH_TOKEN={refresh_token}")

    # 연결된 블로그 목록 조회
    service = build("blogger", "v3", credentials=credentials, cache_discovery=False)
    response = service.blogs().listByUser(userId="self").execute()
    blogs = response.get("items", [])

    if not blogs:
        print(
            "\n[안내] 이 계정에 생성된 Blogger 블로그가 없습니다. "
            "https://www.blogger.com 에서 먼저 블로그를 만든 뒤 다시 실행하세요."
        )
        return

    print("\n[내 계정의 Blogger 블로그 목록]")
    for idx, blog in enumerate(blogs, start=1):
        name = blog.get("name", "(이름 없음)")
        url = blog.get("url", "")
        blog_id = blog.get("id", "")
        print(f"  {idx}. {name}")
        print(f"     - URL: {url}")
        print(f"     - BLOGGER_BLOG_ID={blog_id}")
    print("============================================================\n")


if __name__ == "__main__":
    main()
