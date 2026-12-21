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
import socket
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus

import feedparser

# 중복 기록 파일의 기본 경로 및 최대 보관 개수
DEFAULT_SEEN_URLS_PATH = Path("data/seen_urls.json")
MAX_SEEN_URLS = 200

# 비슷한 주제 중복 방지 설정
# - 최근 TOPIC_COOLDOWN_DAYS일 안에 다룬 기사 제목과 비슷하면(유사도 SIMILARITY_THRESHOLD 이상) 건너뜁니다.
# - 같은 사건을 언론사만 바꿔 여러 번 쓰는 것을 막기 위한 기능입니다.
DEFAULT_SEEN_TITLES_PATH = Path("data/seen_titles.json")
TOPIC_COOLDOWN_DAYS = 7
SIMILARITY_THRESHOLD = 0.35
MAX_SEEN_TITLES = 100
KST = timezone(timedelta(hours=9))

# RSS를 읽지 못했을 때 다시 시도하기 전 기다리는 시간(초). 처음 1회 + 재시도 3회입니다.
FEED_RETRY_WAITS = [30, 60, 120]
FEED_TIMEOUT_SECONDS = 30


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


def _normalize_title(title: str) -> str:
    """언론사 이름, [특징주]·(종합) 같은 꼬리표, 문장부호를 지워 비교용 제목을 만듭니다."""
    text = re.sub(r"\s+-\s+[^-]+$", "", title)
    text = re.sub(r"\[[^\]]*\]|\([^)]*\)|【[^】]*】", " ", text)
    text = re.sub(r"[^0-9A-Za-z가-힣]+", "", text)
    return text


def _bigrams(title: str) -> set[str]:
    text = _normalize_title(title)
    return {text[i : i + 2] for i in range(len(text) - 1)}


def title_similarity(a: str, b: str) -> float:
    """두 기사 제목이 얼마나 겹치는지 0~1 사이 점수로 계산합니다. (글자 2개 단위 비교)"""
    grams_a, grams_b = _bigrams(a), _bigrams(b)
    if not grams_a or not grams_b:
        return 0.0
    return len(grams_a & grams_b) / min(len(grams_a), len(grams_b))


def load_recent_titles(
    seen_titles_path: Path = DEFAULT_SEEN_TITLES_PATH,
    cooldown_days: int = TOPIC_COOLDOWN_DAYS,
) -> list[dict[str, str]]:
    """최근 cooldown_days일 안에 다룬 기사 제목 목록을 읽어옵니다."""
    if not seen_titles_path.exists():
        return []
    try:
        data = json.loads(seen_titles_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        print(f"[collector] seen_titles.json 읽기 오류(빈 목록으로 초기화): {exc}")
        return []
    if not isinstance(data, list):
        return []
    cutoff = (datetime.now(KST) - timedelta(days=cooldown_days)).strftime("%Y-%m-%d")
    return [
        {"title": str(item["title"]), "date": str(item["date"])}
        for item in data
        if isinstance(item, dict) and item.get("title") and str(item.get("date", "")) >= cutoff
    ]


def mark_title_as_seen(
    title: str,
    seen_titles_path: Path = DEFAULT_SEEN_TITLES_PATH,
) -> None:
    """발행한 기사 제목을 오늘 날짜와 함께 seen_titles.json에 기록합니다."""
    items = load_recent_titles(seen_titles_path)
    if title:
        items.append({"title": title, "date": datetime.now(KST).strftime("%Y-%m-%d")})
    seen_titles_path.parent.mkdir(parents=True, exist_ok=True)
    seen_titles_path.write_text(
        json.dumps(items[-MAX_SEEN_TITLES:], ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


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
    deduped = list(dict.fromkeys(urls))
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


def _fetch_feed(category: str, feed_url: str) -> Any | None:
    """RSS 피드를 읽습니다. 실패하면 기다렸다가 재시도하고, 끝까지 실패하면 None을 반환합니다."""
    attempts = len(FEED_RETRY_WAITS) + 1
    for attempt in range(1, attempts + 1):
        previous_timeout = socket.getdefaulttimeout()
        socket.setdefaulttimeout(FEED_TIMEOUT_SECONDS)
        try:
            parsed = feedparser.parse(feed_url)
            # 기사가 있거나, 기사가 0건이어도 정상적인 RSS 문서면 성공으로 봅니다.
            if parsed.entries or (parsed.get("version") and not parsed.get("bozo")):
                return parsed
            reason = (
                f"HTTP {parsed.get('status', '?')}, "
                f"{parsed.get('headers', {}).get('content-type', '형식 알 수 없음')}, "
                f"{parsed.get('bozo_exception', 'RSS 형식이 아님')}"
            )
        except Exception as exc:  # 네트워크 오류 종류와 관계없이 재시도
            reason = f"{type(exc).__name__}: {exc}"
        finally:
            socket.setdefaulttimeout(previous_timeout)

        print(f"[collector] 피드 읽기 실패 ({category}, {attempt}/{attempts}회): {reason}")
        if attempt < attempts:
            wait = FEED_RETRY_WAITS[attempt - 1]
            print(f"[collector] {wait}초 뒤 다시 시도합니다.")
            time.sleep(wait)
    return None


def collect_news(
    max_items: int = 5,
    seen_urls_path: Path = DEFAULT_SEEN_URLS_PATH,
) -> list[dict[str, Any]]:
    """RSS 피드에서 아직 발행하지 않은 최신 기사 목록을 수집합니다.

    Raises:
        RuntimeError: 읽지 못한 피드가 있고 새 기사를 하나도 찾지 못한 경우
    """
    seen_urls = set(load_seen_urls(seen_urls_path))
    recent_titles = [item["title"] for item in load_recent_titles()]
    collected: list[dict[str, Any]] = []
    skipped_similar = 0
    failed_feeds: list[str] = []
    batch_urls: set[str] = set()

    for feed_info in RSS_FEEDS:
        category = feed_info["category"]
        feed_url = feed_info["url"]
        print(f"[collector] RSS 수집 중: {category}")

        parsed = _fetch_feed(category, feed_url)
        if parsed is None:
            failed_feeds.append(category)
            continue

        for entry in parsed.entries:
            link = str(entry.get("link", "")).strip()
            title = _clean_html(str(entry.get("title", "")))

            if not link or not title:
                continue
            if link in seen_urls or link in batch_urls:
                continue

            # 최근에 다룬 주제와 비슷한 기사는 건너뜁니다.
            similar_to = next(
                (old for old in recent_titles if title_similarity(title, old) >= SIMILARITY_THRESHOLD),
                None,
            )
            if similar_to:
                skipped_similar += 1
                if skipped_similar <= 5:
                    print(f"[collector] 비슷한 주제라 건너뜀: {title[:40]} ≈ {similar_to[:40]}")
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
                print(f"[collector] 비슷한 주제로 건너뛴 기사: {skipped_similar}건")
                print(f"[collector] 신규 기사 {len(collected)}건 수집 완료")
                return collected

    print(f"[collector] 비슷한 주제로 건너뛴 기사: {skipped_similar}건")
    print(f"[collector] 신규 기사 {len(collected)}건 수집 완료")
    if failed_feeds and not collected:
        raise RuntimeError(f"뉴스 목록을 읽지 못했습니다: {', '.join(failed_feeds)}")
    return collected
