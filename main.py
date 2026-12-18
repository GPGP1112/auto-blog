"""정부지원금·생활경제 자동화 블로그 메인 실행 파일입니다.

실행 순서:
1. collector: 구글 뉴스 RSS에서 아직 발행하지 않은 최신 기사 수집
2. generator: Gemini API(gemini-2.5-flash)로 SEO 최적화 블로그 글 작성
3. publisher: docs/posts/ HTML, docs/index.html, docs/sitemap.xml, data/posts.json 갱신
4. collector: 발행 완료된 기사 URL을 data/seen_urls.json에 기록 (최대 200개 유지)
"""

from __future__ import annotations

import sys

from dotenv import load_dotenv

from src.collector import collect_news, mark_url_as_seen
from src.generator import generate_post
from src.publisher import publish_post


def run() -> int:
    """전체 자동 발행 파이프라인을 1회 실행합니다."""
    # 로컬 실행 시 .env 파일에서 환경변수를 불러옵니다 (GitHub Actions에서는 Secrets 사용)
    load_dotenv()

    print("=== 자동화 블로그 발행 파이프라인 시작 ===")

    # 1단계: 신규 뉴스 기사 수집
    articles = collect_news(max_items=5)
    if not articles:
        print("[main] 새로 발행할 기사가 없습니다. 다음 스케줄까지 대기합니다.")
        return 0

    selected_article = articles[0]
    print(f"[main] 선택된 기사: {selected_article['title']}")

    # 2단계: Gemini API로 한국어 SEO 블로그 글 생성
    post_data = generate_post(selected_article)
    print(f"[main] 생성된 블로그 제목: {post_data['title']}")

    # 3단계: 정적 HTML 발행 및 목록/사이트맵 업데이트
    result = publish_post(post_data)

    # 4단계: 발행 성공 후 중복 방지 목록에 URL 저장
    mark_url_as_seen(selected_article["link"])

    print(
        f"=== 발행 완료: {result['filename']} (누적 보관 글: {result['total_posts']}건) ==="
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(run())
    except Exception as exc:
        print(f"[main] 오류 발생: {exc}", file=sys.stderr)
        sys.exit(1)
