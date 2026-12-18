"""구글 뉴스 한국어 RSS에서 정부지원금·생활경제 최신 기사를 수집하는 모듈입니다.

초보자 안내:
- 별도 API 키나 유료 크롤러 없이 Google News RSS를 무료로 읽습니다.
- 이미 다룬 기사 URL은 data/seen_urls.json에 기록해 중복 발행을 방지합니다.
- 기록 파일이 너무 커지지 않도록 최근 200개 URL만 유지합니다.
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus

import feedparser

# 중복 기록 파일의 기본 경로 및 최대 보관 개수
DEFAULT_SEEN_URLS_PATH = Path("data/seen_urls.json")
MAX_SEEN_URLS = 200


def _build_google_news_rss_url(query: str) -> str:
    """검색 키워드로 구글 뉴스(한국어/대한민국) RSS URL을 생성합니다."""
    encoded_query = quote_plus(query)
    return (
        f"https://news.google.com/rss/search?"
        f"q={encoded_query}&hl=ko&gl=KR&ceid=KR:ko"
    )


# 수집 대상 RSS 피드 목록 (필요하면 키워드를 자유롭게 수정하세요)
RSS_FEEDS: list[dict[str, str]] = [
    {
        "category": "정부지원금·생활경제",
        "url": _build_google_news_rss_url(
            "정부지원금 OR 환급금 OR 민생지원금 OR 생활경제"
        ),
    },
    {
        "category": "연말정산·카드혜택·금리",
        "url": _build_google_news_rss_url(
            "연말정산 OR 카드혜택 OR 예금금리 OR 적금금리 OR 세금환급"
        ),
    },
]


def _clean_html(raw_text: str) -> str:
    """RSS 요약문에 섞여 있는 HTML 태그와 특수문자를 깔끔한 일반 텍스트로 정리합니다."""
    if not raw_text:
        return ""
    unescaped = html.unescape(raw_text)
    without_tags = re.sub(r"<[^>]+>", " ", unescaped)
    normalized = re.sub(r"\s+", " ", without_tags).strip()
    return normalized


def load_seen_urls(seen_urls_path: Path = DEFAULT_SEEN_URLS_PATH) -> list[str]:
    """이미 발행한 기사 URL 목록을 JSON 파일에서 읽어옵니다."""
    if not seen_urls_path.exists():
        return []

    try:
        data = json.loads(seen_urls_path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return [str(item) for item in data if isinstance(item, str)]
    except (json.JSONDecodeError, OSError) as exc:
        print(f"[collector] seen_urls.json 읽기 오류(빈 목록으로 초기화): {exc}")

    return []


def save_seen_urls(
    urls: list[str],
    seen_urls_path: Path = DEFAULT_SEEN_URLS_PATH,
    max_items: int = MAX_SEEN_URLS,
) -> list[str]:
    """중복 방지 URL 목록을 저장합니다. 최신 순서를 유지하며 최대 200개까지만 보관합니다."""
    # 순서를 유지하면서 중복 제거
    deduped = list(dict.fromkeys(urls))
    # 최대 개수를 넘으면 오래된 앞쪽 항목을 버리고 최근 항목만 유지
    trimmed = deduped[-max_items:]

    seen_urls_path.parent.mkdir(parents=True, exist_ok=True)
    seen_urls_path.write_text(
        json.dumps(trimmed, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return trimmed


def mark_url_as_seen(
    url: str,
    seen_urls_path: Path = DEFAULT_SEEN_URLS_PATH,
    max_items: int = MAX_SEEN_URLS,
) -> list[str]:
    """발행이 완료된 기사 URL 1건을 seen_urls.json에 추가 저장합니다."""
    seen_urls = load_seen_urls(seen_urls_path)
    if url:
        seen_urls.append(url)
    return save_seen_urls(seen_urls, seen_urls_path=seen_urls_path, max_items=max_items)


def collect_news(
    max_items: int = 5,
    seen_urls_path: Path = DEFAULT_SEEN_URLS_PATH,
) -> list[dict[str, Any]]:
    """RSS 피드에서 아직 발행하지 않은 최신 기사 목록을 수집합니다.

    Args:
        max_items: 반환할 최대 신규 기사 개수 (기본 5건)
        seen_urls_path: 중복 체크용 JSON 파일 경로

    Returns:
        기사 정보 딕셔너리 리스트 (title, link, summary, published, source, category)
    """
    seen_urls = set(load_seen_urls(seen_urls_path))
    collected: list[dict[str, Any]] = []
    batch_urls: set[str] = set()

    for feed_info in RSS_FEEDS:
        category = feed_info["category"]
        feed_url = feed_info["url"]
        print(f"[collector] RSS 수집 중: {category}")

        parsed = feedparser.parse(feed_url)
        if getattr(parsed, "bozo", False) and not parsed.entries:
            print(f"[collector] 피드 파싱 경고 ({category}): {parsed.bozo_exception}")
            continue

        for entry in parsed.entries:
            link = str(entry.get("link", "")).strip()
            title = _clean_html(str(entry.get("title", "")))

            # 필수 정보가 없거나 이미 다룬 URL이면 건너뜁니다.
            if not link or not title:
                continue
            if link in seen_urls or link in batch_urls:
                continue

            summary = _clean_html(
                str(entry.get("summary", "") or entry.get("description", ""))
            )
            published = str(entry.get("published", "")).strip()

            source_obj = entry.get("source")
            if isinstance(source_obj, dict):
                source_name = str(source_obj.get("title", "")).strip()
            else:
                source_name = str(getattr(source_obj, "title", "") or "").strip()

            collected.append(
                {
                    "title": title,
                    "link": link,
                    "summary": summary or title,
                    "published": published,
                    "source": source_name or "구글 뉴스",
                    "category": category,
                }
            )
            batch_urls.add(link)

            if len(collected) >= max_items:
                print(f"[collector] 신규 기사 {len(collected)}건 수집 완료")
                return collected

    print(f"[collector] 신규 기사 {len(collected)}건 수집 완료")
    return collected
