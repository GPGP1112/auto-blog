"""정부지원금·생활경제 Google Blogger 자동화 블로그 메인 실행 파일입니다.

실행 순서:
1. collector: 구글 뉴스 RSS에서 아직 발행하지 않은 최신 기사 수집
2. generator: Gemini API(gemini-3.5-flash-lite)로 SEO 최적화 블로그 글 작성
3. publisher: Google Blogger API v3로 자동 발행 (또는 임시저장)
4. collector: 발행 성공한 기사 URL을 data/seen_urls.json에 기록 (최대 200개 유지)
"""

from __future__ import annotations

import sys

from dotenv import load_dotenv

from src.collector import collect_news, mark_title_as_seen, mark_url_as_seen
from src.generator import generate_post
from src.image_generator import generate_post_image
from src.publisher import publish_post
from src.editorial_gate import apply_gate, record_review_draft


def run() -> int:
    """전체 자동 발행 파이프라인을 1회 실행합니다."""
    # 로컬 실행 시 .env 파일에서 환경변수를 불러옵니다 (GitHub Actions에서는 Secrets 사용)
    load_dotenv()

    print("=== Google Blogger 자동화 블로그 발행 파이프라인 시작 ===")

    # 1단계: 신규 뉴스 기사 수집
    articles = collect_news(max_items=5)
    if not articles:
        print("[main] 새로 발행할 기사가 없습니다. 다음 스케줄까지 대기합니다.")
        return 0

    selected_article = articles[0]
    print(f"[main] 선택된 기사: {selected_article['title']}")

    # 2단계: Gemini API로 한국어 SEO 블로그 글 생성
    post_data = generate_post(selected_article)
    requires_draft, review_reason = apply_gate(selected_article, post_data)
    if requires_draft:
        print(f"[main] 검토 초안 강제: {review_reason}")
    print(f"[main] 생성된 블로그 제목: {post_data['title']}")

    # 2-1단계: 대표 이미지 생성 (실패해도 이미지 없이 계속 진행)
    image = generate_post_image(post_data)
    if image:
        post_data["image_url"] = image["url"]
        post_data["image_alt"] = image["alt"]

    # 3단계: Google Blogger API v3로 글 발행
    result = publish_post(post_data, force_draft=requires_draft)

    # 4단계: 발행 성공 후 중복 방지 목록에 URL 저장
    mark_url_as_seen(selected_article["link"])
    mark_title_as_seen(selected_article["title"])

    if requires_draft:
        record_review_draft(selected_article, result, review_reason)

    status = "초안 저장" if result.get("is_draft") else "공개 발행"
    print(f"=== {status} 완료: {result.get('url') or result.get('id')} ===")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(run())
    except ValueError as exc:
        print(f"[main] 설정 오류: {exc}", file=sys.stderr)
        sys.exit(1)
    except Exception as exc:
        print(f"[main] 실행 중 오류가 발생했습니다: {exc}", file=sys.stderr)
        sys.exit(1)
