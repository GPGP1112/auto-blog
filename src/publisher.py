"""생성된 블로그 글을 정적 HTML로 발행하고 인덱스·사이트맵·JSON 목록을 갱신하는 모듈입니다.

초보자 안내:
- GitHub Pages는 docs/ 폴더의 HTML 파일을 무료 웹사이트로 자동 공개해 줍니다.
- 새 글이 발행될 때마다 아래 4가지가 자동으로 업데이트됩니다.
  1. docs/posts/<파일명>.html (개별 SEO 최적화 글 페이지)
  2. data/posts.json (최신 100개 글 목록 메타데이터)
  3. docs/index.html (블로그 메인 목록 페이지)
  4. docs/sitemap.xml (구글 검색엔진 등록용 사이트맵)
"""

from __future__ import annotations

import hashlib
import html
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as xml_escape

KST = timezone(timedelta(hours=9))
DEFAULT_DOCS_DIR = Path("docs")
DEFAULT_DATA_DIR = Path("data")
MAX_POSTS = 100

SITE_TITLE = "오늘의 정부지원금·생활경제"
SITE_DESCRIPTION = (
    "매일 오전 9시, 놓치기 쉬운 정부지원금·환급금·연말정산·카드혜택·금리 정보를 "
    "알기 쉽게 정리해 드립니다."
)

# 블로그 공통 CSS (외부 CDN 없이도 모바일·PC 모두 깔끔하게 표시됩니다)
COMMON_CSS = """
:root {
  --bg: #f6f8fb;
  --surface: #ffffff;
  --text: #1b2430;
  --muted: #5b6778;
  --primary: #0f4c81;
  --primary-dark: #0a355c;
  --accent: #0f766e;
  --border: #e2e8f0;
  --soft: #eef4fa;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  font-family: -apple-system, BlinkMacSystemFont, "Apple SD Gothic Neo",
    "Malgun Gothic", "Noto Sans KR", sans-serif;
  background: var(--bg);
  color: var(--text);
  line-height: 1.75;
  word-break: keep-all;
}
a { color: var(--primary); text-decoration: none; }
a:hover { text-decoration: underline; }
.site-header {
  background: linear-gradient(135deg, var(--primary) 0%, #145da0 100%);
  color: #ffffff;
  padding: 28px 20px;
}
.site-header-inner {
  max-width: 820px;
  margin: 0 auto;
}
.site-brand {
  color: #ffffff;
  font-size: 1.45rem;
  font-weight: 800;
  letter-spacing: -0.02em;
}
.site-brand:hover { text-decoration: none; opacity: 0.92; }
.site-tagline {
  margin: 8px 0 0;
  color: rgba(255, 255, 255, 0.88);
  font-size: 0.95rem;
}
.container {
  max-width: 820px;
  margin: 28px auto 48px;
  padding: 0 18px;
}
.card, .article-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 14px;
  padding: 26px 28px;
  box-shadow: 0 2px 10px rgba(15, 23, 42, 0.04);
}
.post-list {
  display: grid;
  gap: 16px;
}
.post-item {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 14px;
  padding: 22px 24px;
  transition: transform 0.15s ease, box-shadow 0.15s ease;
}
.post-item:hover {
  transform: translateY(-2px);
  box-shadow: 0 6px 18px rgba(15, 76, 129, 0.08);
}
.post-meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  font-size: 0.85rem;
  color: var(--muted);
  margin-bottom: 10px;
}
.category-badge {
  display: inline-block;
  background: var(--soft);
  color: var(--primary);
  font-weight: 700;
  font-size: 0.78rem;
  padding: 3px 10px;
  border-radius: 999px;
}
.post-item h2 {
  margin: 0 0 8px;
  font-size: 1.24rem;
  line-height: 1.4;
}
.post-item h2 a { color: var(--text); }
.post-item h2 a:hover { color: var(--primary); text-decoration: none; }
.post-summary {
  margin: 0 0 12px;
  color: var(--muted);
  font-size: 0.96rem;
}
.tags {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
  margin-top: 12px;
}
.tag {
  font-size: 0.8rem;
  color: var(--accent);
  background: #ecfdf5;
  border: 1px solid #d1fae5;
  padding: 2px 9px;
  border-radius: 999px;
}
.article-title {
  margin: 6px 0 14px;
  font-size: 1.75rem;
  line-height: 1.35;
  letter-spacing: -0.02em;
}
.article-summary-box {
  background: var(--soft);
  border-left: 4px solid var(--primary);
  padding: 14px 16px;
  border-radius: 8px;
  margin: 18px 0 24px;
  font-size: 0.98rem;
  color: #243447;
}
.article-body h2 {
  margin: 30px 0 12px;
  font-size: 1.32rem;
  color: var(--primary-dark);
  padding-bottom: 6px;
  border-bottom: 2px solid var(--soft);
}
.article-body h3 {
  margin: 22px 0 8px;
  font-size: 1.1rem;
  color: var(--text);
}
.article-body p { margin: 0 0 14px; }
.article-body ul, .article-body ol {
  margin: 0 0 16px;
  padding-left: 22px;
}
.article-body li { margin-bottom: 6px; }
.article-body blockquote {
  margin: 18px 0;
  padding: 12px 16px;
  background: #f8fafc;
  border-left: 4px solid var(--accent);
  color: #334155;
  border-radius: 6px;
}
.ad-container {
  margin: 24px 0;
  text-align: center;
  min-height: 60px;
}
.coupang-box {
  margin: 28px 0;
  padding: 20px 22px;
  background: #fffbeb;
  border: 1px solid #fde68a;
  border-radius: 12px;
}
.coupang-badge {
  display: inline-block;
  font-size: 0.75rem;
  font-weight: 700;
  color: #92400e;
  background: #fef3c7;
  padding: 2px 9px;
  border-radius: 999px;
  margin-bottom: 8px;
}
.coupang-box h3 {
  margin: 0 0 8px;
  font-size: 1.08rem;
  color: #78350f;
}
.coupang-box p {
  margin: 0 0 12px;
  font-size: 0.94rem;
  color: #451a03;
}
.coupang-btn {
  display: inline-block;
  background: #d97706;
  color: #ffffff !important;
  font-weight: 700;
  padding: 10px 18px;
  border-radius: 8px;
  font-size: 0.94rem;
}
.coupang-btn:hover {
  background: #b45309;
  text-decoration: none;
}
.coupang-disclosure {
  margin: 12px 0 0 !important;
  font-size: 0.78rem !important;
  color: #78716c !important;
}
.source-box {
  margin-top: 24px;
  padding-top: 16px;
  border-top: 1px solid var(--border);
  font-size: 0.88rem;
  color: var(--muted);
}
.back-link {
  display: inline-block;
  margin-top: 20px;
  font-weight: 700;
  font-size: 0.94rem;
}
.site-footer {
  max-width: 820px;
  margin: 0 auto 40px;
  padding: 0 18px;
  font-size: 0.82rem;
  color: var(--muted);
  text-align: center;
}
@media (max-width: 600px) {
  .card, .article-card { padding: 20px 18px; }
  .article-title { font-size: 1.45rem; }
}
""".strip()


def _get_adsense_head_script(client_id: str) -> str:
    """애드센스 클라이언트 ID가 있으면 <head>용 스크립트 태그를 반환합니다."""
    clean_id = client_id.strip()
    if not clean_id:
        return ""
    safe_id = html.escape(clean_id, quote=True)
    return (
        f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js'
        f'?client={safe_id}" crossorigin="anonymous"></script>'
    )


def _generate_post_filename(post_data: dict[str, Any]) -> str:
    """날짜와 고유 해시를 조합해 URL 친화적인 정적 HTML 파일명을 만듭니다."""
    date_part = str(post_data.get("published_date") or datetime.now(KST).strftime("%Y-%m-%d"))
    seed = f"{post_data.get('title', '')}|{post_data.get('source_url', '')}|{post_data.get('published_at', '')}"
    short_hash = hashlib.sha256(seed.encode("utf-8")).hexdigest()[:8]
    return f"{date_part}-{short_hash}.html"


def _load_posts_index(posts_json_path: Path) -> list[dict[str, Any]]:
    """data/posts.json에서 기존 발행 글 목록을 불러옵니다."""
    if not posts_json_path.exists():
        return []
    try:
        data = json.loads(posts_json_path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return [item for item in data if isinstance(item, dict)]
    except (json.JSONDecodeError, OSError) as exc:
        print(f"[publisher] posts.json 읽기 오류(빈 목록으로 초기화): {exc}")
    return []


def _save_posts_index(
    posts: list[dict[str, Any]],
    posts_json_path: Path,
    max_posts: int = MAX_POSTS,
) -> list[dict[str, Any]]:
    """최신 100개 글 목록만 유지하여 data/posts.json에 저장합니다."""
    trimmed = posts[:max_posts]
    posts_json_path.parent.mkdir(parents=True, exist_ok=True)
    posts_json_path.write_text(
        json.dumps(trimmed, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return trimmed


def _render_post_html(post_data: dict[str, Any], filename: str, site_url: str) -> str:
    """개별 블로그 글의 SEO 최적화 HTML 문서를 렌더링합니다."""
    title = str(post_data.get("title", "제목 없음"))
    summary = str(post_data.get("summary", ""))
    body_html = str(post_data.get("body_html", ""))
    category = str(post_data.get("category", "정부지원금·생활경제"))
    hashtags = post_data.get("hashtags", []) or []
    published_at = str(post_data.get("published_at", datetime.now(KST).isoformat(timespec="seconds")))
    published_display = str(post_data.get("published_display", published_at))
    source_name = str(post_data.get("source_name", "구글 뉴스"))
    source_title = str(post_data.get("source_title", ""))
    source_url = str(post_data.get("source_url", ""))
    adsense_html = str(post_data.get("adsense_html", ""))
    coupang_html = str(post_data.get("coupang_html", ""))
    adsense_client_id = str(
        post_data.get("adsense_client_id") or os.getenv("ADSENSE_CLIENT_ID", "")
    ).strip()

    safe_title = html.escape(title)
    safe_summary = html.escape(summary)
    safe_category = html.escape(category)
    safe_keywords = html.escape(", ".join(str(tag) for tag in hashtags))
    safe_published_display = html.escape(published_display)

    canonical_url = f"{site_url}/posts/{filename}" if site_url else ""
    canonical_tag = (
        f'<link rel="canonical" href="{html.escape(canonical_url, quote=True)}" />'
        if canonical_url
        else ""
    )
    og_url_tag = (
        f'<meta property="og:url" content="{html.escape(canonical_url, quote=True)}" />'
        if canonical_url
        else ""
    )

    json_ld = {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": title,
        "description": summary,
        "datePublished": published_at,
        "dateModified": published_at,
        "inLanguage": "ko-KR",
        "author": {"@type": "Organization", "name": SITE_TITLE},
        "publisher": {"@type": "Organization", "name": SITE_TITLE},
    }
    if canonical_url:
        json_ld["mainEntityOfPage"] = canonical_url

    tags_html = "".join(
        f'<span class="tag">#{html.escape(str(tag))}</span>' for tag in hashtags
    )

    source_section = ""
    if source_url:
        safe_src_url = html.escape(source_url, quote=True)
        safe_src_label = html.escape(source_title or source_name)
        source_section = f"""
        <div class="source-box">
          참고 뉴스({html.escape(source_name)}):
          <a href="{safe_src_url}" target="_blank" rel="noopener noreferrer">{safe_src_label}</a>
        </div>
        """.strip()

    adsense_head = _get_adsense_head_script(adsense_client_id)

    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{safe_title} | {SITE_TITLE}</title>
  <meta name="description" content="{safe_summary}" />
  <meta name="keywords" content="{safe_keywords}" />
  <meta property="og:type" content="article" />
  <meta property="og:title" content="{safe_title}" />
  <meta property="og:description" content="{safe_summary}" />
  {og_url_tag}
  {canonical_tag}
  {adsense_head}
  <script type="application/ld+json">{json.dumps(json_ld, ensure_ascii=False)}</script>
  <style>{COMMON_CSS}</style>
</head>
<body>
  <header class="site-header">
    <div class="site-header-inner">
      <a class="site-brand" href="../index.html">{SITE_TITLE}</a>
      <p class="site-tagline">{SITE_DESCRIPTION}</p>
    </div>
  </header>

  <main class="container">
    <article class="article-card">
      <div class="post-meta">
        <span class="category-badge">{safe_category}</span>
        <time datetime="{html.escape(published_at, quote=True)}">{safe_published_display}</time>
      </div>
      <h1 class="article-title">{safe_title}</h1>
      <div class="article-summary-box">{safe_summary}</div>

      {adsense_html}

      <div class="article-body">
        {body_html}
      </div>

      {adsense_html}
      {coupang_html}

      <div class="tags">{tags_html}</div>
      {source_section}

      <a class="back-link" href="../index.html">← 전체 글 목록으로 돌아가기</a>
    </article>
  </main>

  <footer class="site-footer">
    <p>안내: 정부지원금, 세제, 금융 상품 조건은 수시로 변경될 수 있으므로 신청 전 반드시 공식 기관 공고를 최종 확인하세요.</p>
    <p>&copy; {datetime.now(KST).year} {SITE_TITLE}</p>
  </footer>
</body>
</html>
"""


def _render_index_html(
    posts: list[dict[str, Any]],
    site_url: str,
    adsense_client_id: str = "",
) -> str:
    """블로그 메인 페이지(docs/index.html)를 렌더링합니다."""
    canonical_tag = (
        f'<link rel="canonical" href="{html.escape(site_url + "/", quote=True)}" />'
        if site_url
        else ""
    )
    adsense_head = _get_adsense_head_script(adsense_client_id)

    if posts:
        items_html = []
        for post in posts:
            safe_title = html.escape(str(post.get("title", "")))
            safe_summary = html.escape(str(post.get("summary", "")))
            safe_category = html.escape(str(post.get("category", "정부지원금·생활경제")))
            safe_date = html.escape(str(post.get("published_display") or post.get("published_date", "")))
            safe_href = html.escape(f"posts/{post['filename']}", quote=True)
            tags_html = "".join(
                f'<span class="tag">#{html.escape(str(tag))}</span>'
                for tag in (post.get("hashtags") or [])[:5]
            )
            items_html.append(
                f"""
      <article class="post-item">
        <div class="post-meta">
          <span class="category-badge">{safe_category}</span>
          <span>{safe_date}</span>
        </div>
        <h2><a href="{safe_href}">{safe_title}</a></h2>
        <p class="post-summary">{safe_summary}</p>
        <div class="tags">{tags_html}</div>
      </article>
                """.strip()
            )
        list_section = f'<section class="post-list">\n{"".join(items_html)}\n</section>'
    else:
        list_section = """
    <section class="card">
      <h2>자동화 블로그가 준비되었습니다</h2>
      <p>첫 번째 자동 발행이 실행되면 이곳에 정부지원금·환급금·생활경제 최신 글 목록이 자동으로 표시됩니다.</p>
      <p>GitHub 저장소의 <strong>Actions → Daily Auto Blog Publish → Run workflow</strong>를 눌러 지금 바로 첫 글을 발행해 볼 수 있습니다.</p>
    </section>
        """.strip()

    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{SITE_TITLE}</title>
  <meta name="description" content="{SITE_DESCRIPTION}" />
  <meta property="og:type" content="website" />
  <meta property="og:title" content="{SITE_TITLE}" />
  <meta property="og:description" content="{SITE_DESCRIPTION}" />
  {canonical_tag}
  {adsense_head}
  <style>{COMMON_CSS}</style>
</head>
<body>
  <header class="site-header">
    <div class="site-header-inner">
      <a class="site-brand" href="index.html">{SITE_TITLE}</a>
      <p class="site-tagline">{SITE_DESCRIPTION}</p>
    </div>
  </header>

  <main class="container">
    {list_section}
  </main>

  <footer class="site-footer">
    <p>매일 오전 9시(KST) 자동 업데이트 · 정부지원금 및 금융 정보는 신청 전 공식 기관 안내를 최종 확인하세요.</p>
    <p>&copy; {datetime.now(KST).year} {SITE_TITLE}</p>
  </footer>
</body>
</html>
"""


def _render_sitemap_xml(posts: list[dict[str, Any]], site_url: str) -> str:
    """Google Search Console 제출용 docs/sitemap.xml을 생성합니다."""
    base_url = (site_url or "https://example.github.io/auto-blog").rstrip("/")
    today_kst = datetime.now(KST).strftime("%Y-%m-%d")

    url_entries = [
        f"""  <url>
    <loc>{xml_escape(base_url + "/")}</loc>
    <lastmod>{today_kst}</lastmod>
    <changefreq>daily</changefreq>
    <priority>1.0</priority>
  </url>"""
    ]

    for post in posts:
        filename = post.get("filename", "")
        if not filename:
            continue
        lastmod = str(post.get("published_date") or today_kst)
        loc = f"{base_url}/posts/{filename}"
        url_entries.append(
            f"""  <url>
    <loc>{xml_escape(loc)}</loc>
    <lastmod>{xml_escape(lastmod)}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.8</priority>
  </url>"""
        )

    joined_entries = "\n".join(url_entries)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{joined_entries}\n"
        "</urlset>\n"
    )


def publish_post(
    post_data: dict[str, Any],
    docs_dir: Path = DEFAULT_DOCS_DIR,
    data_dir: Path = DEFAULT_DATA_DIR,
    site_url: str | None = None,
) -> dict[str, Any]:
    """블로그 글을 HTML로 저장하고 index.html, sitemap.xml, posts.json을 갱신합니다.

    Returns:
        발행 결과 정보 딕셔너리 (filename, post_path, index_path, sitemap_path, posts_json_path)
    """
    resolved_site_url = (
        site_url if site_url is not None else os.getenv("SITE_URL", "")
    ).strip().rstrip("/")
    if not resolved_site_url:
        print(
            "[publisher] 안내: SITE_URL 환경변수가 비어 있어 sitemap.xml에 기본 예시 URL이 사용됩니다. "
            "GitHub Secrets에 SITE_URL을 등록해 주세요."
        )

    posts_dir = docs_dir / "posts"
    posts_dir.mkdir(parents=True, exist_ok=True)
    data_dir.mkdir(parents=True, exist_ok=True)

    filename = _generate_post_filename(post_data)
    post_path = posts_dir / filename

    # 1. 개별 글 HTML 저장
    post_html = _render_post_html(post_data, filename=filename, site_url=resolved_site_url)
    post_path.write_text(post_html, encoding="utf-8")

    # 2. data/posts.json 갱신 (최신 100개 유지)
    posts_json_path = data_dir / "posts.json"
    existing_posts = _load_posts_index(posts_json_path)
    new_entry = {
        "filename": filename,
        "title": post_data.get("title", ""),
        "summary": post_data.get("summary", ""),
        "category": post_data.get("category", "정부지원금·생활경제"),
        "hashtags": post_data.get("hashtags", []),
        "published_at": post_data.get("published_at", ""),
        "published_date": post_data.get("published_date", ""),
        "published_display": post_data.get("published_display", ""),
        "source_url": post_data.get("source_url", ""),
    }
    filtered_posts = [p for p in existing_posts if p.get("filename") != filename]
    updated_posts = _save_posts_index(
        [new_entry] + filtered_posts,
        posts_json_path=posts_json_path,
        max_posts=MAX_POSTS,
    )

    # 3. docs/index.html 갱신
    adsense_client_id = str(
        post_data.get("adsense_client_id") or os.getenv("ADSENSE_CLIENT_ID", "")
    ).strip()
    index_path = docs_dir / "index.html"
    index_path.write_text(
        _render_index_html(
            updated_posts,
            site_url=resolved_site_url,
            adsense_client_id=adsense_client_id,
        ),
        encoding="utf-8",
    )

    # 4. docs/sitemap.xml 갱신
    sitemap_path = docs_dir / "sitemap.xml"
    sitemap_path.write_text(
        _render_sitemap_xml(updated_posts, site_url=resolved_site_url),
        encoding="utf-8",
    )

    print(f"[publisher] 발행 완료: {post_path}")
    return {
        "filename": filename,
        "post_path": str(post_path),
        "index_path": str(index_path),
        "sitemap_path": str(sitemap_path),
        "posts_json_path": str(posts_json_path),
        "total_posts": len(updated_posts),
    }
