"""Google Blogger API v3로 생성된 글을 자동 발행하는 모듈입니다.

초보자 안내:
- 필요한 환경변수(로컬 .env 또는 GitHub Secrets):
  - BLOGGER_BLOG_ID: 내 Blogger 블로그 숫자 ID
  - GOOGLE_CLIENT_ID: Google Cloud OAuth 클라이언트 ID
  - GOOGLE_CLIENT_SECRET: Google Cloud OAuth 클라이언트 보안 비밀
  - GOOGLE_REFRESH_TOKEN: get_blogger_token.py로 1회 발급받은 리프레시 토큰
- 선택 환경변수:
  - BLOGGER_IS_DRAFT: "true"로 설정하면 임시저장(초안)으로 올라갑니다. (기본값: "false")
"""

from __future__ import annotations

import html
import os
from typing import Any

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

TOKEN_URI = "https://oauth2.googleapis.com/token"
BLOGGER_SCOPES = ["https://www.googleapis.com/auth/blogger"]


def _parse_bool(value: str, default: bool = False) -> bool:
    """문자열 환경변수를 불리언(True/False)으로 안전하게 변환합니다."""
    cleaned = (value or "").strip().lower()
    if not cleaned:
        return default
    return cleaned in {"1", "true", "yes", "y", "on"}


def _get_required_env(name: str) -> str:
    """필수 환경변수를 읽고, 비어 있으면 친절한 한국어 오류를 발생시킵니다."""
    value = os.getenv(name, "").strip()
    if not value:
        raise ValueError(
            f"필수 환경변수 '{name}'이(가) 설정되지 않았습니다. "
            ".env 파일 또는 GitHub Secrets에 값을 등록해 주세요."
        )
    return value


def _build_blogger_service():
    """OAuth 리프레시 토큰으로 Blogger API v3 클라이언트를 생성합니다."""
    client_id = _get_required_env("GOOGLE_CLIENT_ID")
    client_secret = _get_required_env("GOOGLE_CLIENT_SECRET")
    refresh_token = _get_required_env("GOOGLE_REFRESH_TOKEN")

    credentials = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri=TOKEN_URI,
        client_id=client_id,
        client_secret=client_secret,
        scopes=BLOGGER_SCOPES,
    )
    # 액세스 토큰을 최신 상태로 갱신합니다.
    credentials.refresh(Request())

    return build("blogger", "v3", credentials=credentials, cache_discovery=False)


def _build_image_prompt_box(post_data: dict[str, Any]) -> str:
    """작성자용 'Gemini 이미지 프롬프트' 안내 상자를 만듭니다. (공개 전 삭제용)"""
    scene = str(post_data.get("image_prompt", "")).strip()
    title = str(post_data.get("title", "")).strip()
    prompt = (
        f"생활경제 블로그 글 「{title}」의 대표 이미지를 만들어 줘. "
        f"장면: {scene} "
        "스타일: 부드러운 파스텔 톤의 깔끔한 플랫 일러스트, 따뜻하고 신뢰감 있는 분위기. "
        "가로 16:9 비율. 이미지 안에 글자, 숫자, 로고, 워터마크, 실존 인물은 넣지 마."
    )
    return (
        '<div style="border:3px dashed #dc2626;background:#fef2f2;padding:16px 18px;'
        'border-radius:10px;margin:0 0 24px;line-height:1.6;color:#1f2937;">'
        '<p style="margin:0 0 8px;font-weight:700;color:#b91c1c;">'
        "✋ [작성자 메모] 공개 전에 이 빨간 상자를 지우고, 그 자리에 대표 이미지를 넣으세요.</p>"
        '<p style="margin:0 0 8px;font-size:14px;">'
        "① 아래 프롬프트를 복사해 Gemini(gemini.google.com)에 붙여넣기 → "
        "② 이미지 다운로드 → ③ 이 상자를 지우고 편집기의 <strong>이미지 삽입</strong> 버튼으로 업로드</p>"
        '<p style="margin:0;padding:10px 12px;background:#ffffff;border:1px solid #fecaca;'
        f'border-radius:6px;font-size:15px;">{html.escape(prompt)}</p>'
        "</div>"
    )


def _compose_post_html(post_data: dict[str, Any], include_prompt_box: bool = True) -> str:
    """요약 박스, 애드센스 슬롯, 본문 HTML, 쿠팡 파트너스 블록, 출처 안내를 하나로 조립합니다."""
    summary = html.escape(str(post_data.get("summary", "")).strip())
    body_html = str(post_data.get("body_html", "")).strip()
    adsense_html = str(post_data.get("adsense_html", "")).strip()
    coupang_html = str(post_data.get("coupang_html", "")).strip()
    source_name = html.escape(str(post_data.get("source_name", "구글 뉴스")).strip())
    source_title = html.escape(str(post_data.get("source_title", "")).strip())
    source_url = str(post_data.get("source_url", "")).strip()
    published_display = html.escape(str(post_data.get("published_display", "")).strip())

    parts: list[str] = []

    image_url = str(post_data.get("image_url", "")).strip()
    if image_url:
        safe_img = html.escape(image_url, quote=True)
        safe_alt = html.escape(str(post_data.get("image_alt", "")).strip(), quote=True)
        parts.append(
            f'<div style="margin:0 0 20px;text-align:center;">'
            f'<img src="{safe_img}" alt="{safe_alt}" '
            f'style="width:100%;max-width:960px;height:auto;border-radius:10px;" />'
            f'<p style="margin:6px 0 0;font-size:12px;color:#94a3b8;">AI로 생성한 이미지입니다.</p>'
            f"</div>"
        )

    image_prompt = str(post_data.get("image_prompt", "")).strip()
    # 작성자 메모(빨간 상자)는 초안일 때만 넣습니다. 공개 발행 글에는 넣지 않습니다.
    if image_prompt and not image_url and include_prompt_box:
        parts.append(_build_image_prompt_box(post_data))

    if summary:
        parts.append(
            f'<div style="background:#eef4fa;border-left:4px solid #0f4c81;'
            f'padding:14px 16px;border-radius:8px;margin:0 0 20px;line-height:1.65;color:#1e293b;">'
            f"<strong>핵심 요약</strong><br />{summary}"
            f"</div>"
        )

    if adsense_html:
        parts.append(adsense_html)

    parts.append(f'<div style="line-height:1.8;font-size:16px;color:#1f2937;">{body_html}</div>')

    if adsense_html:
        parts.append(adsense_html)

    if coupang_html:
        parts.append(coupang_html)

    if source_url:
        safe_src_url = html.escape(source_url, quote=True)
        link_label = source_title or source_name
        parts.append(
            f'<p style="margin-top:24px;padding-top:14px;border-top:1px solid #e2e8f0;'
            f'font-size:13px;color:#64748b;">'
            f"참고 뉴스 ({source_name}): "
            f'<a href="{safe_src_url}" target="_blank" rel="noopener noreferrer">{link_label}</a>'
            f"</p>"
        )

    footer_meta = (
        f"발행 시각: {published_display} · "
        "정부지원금, 세제, 금융 상품 조건은 수시로 변경될 수 있으므로 신청 전 공식 기관 공고를 최종 확인하세요."
    )
    parts.append(
        f'<p style="margin-top:10px;font-size:12px;color:#94a3b8;">{footer_meta}</p>'
    )

    return "\n\n".join(parts)


def publish_post(post_data: dict[str, Any], *, force_draft: bool = False) -> dict[str, Any]:
    """생성된 포스트 데이터를 Google Blogger API v3로 발행합니다.

    Returns:
        API가 반환한 포스트 정보 (id, title, url, is_draft)
    """
    blog_id = _get_required_env("BLOGGER_BLOG_ID")
    is_draft = force_draft or _parse_bool(os.getenv("BLOGGER_IS_DRAFT", "false"), default=False)

    title = str(post_data.get("title", "제목 없음")).strip()
    content_html = _compose_post_html(post_data, include_prompt_box=is_draft)

    # 해시태그를 Blogger 라벨로 매핑 (빈 값 및 중복 제거)
    raw_tags = post_data.get("hashtags", []) or []
    labels = list(
        dict.fromkeys(
            str(tag).lstrip("#").strip()
            for tag in raw_tags
            if str(tag).lstrip("#").strip()
        )
    )

    mode_label = "임시저장(초안)" if is_draft else "공개 발행"
    print(f"[publisher] Blogger({blog_id})에 {mode_label} 요청 중: {title}")

    service = _build_blogger_service()
    body: dict[str, Any] = {
        "kind": "blogger#post",
        "title": title,
        "content": content_html,
    }
    if labels:
        body["labels"] = labels

    created = (
        service.posts()
        .insert(blogId=blog_id, body=body, isDraft=is_draft)
        .execute()
    )

    post_id = str(created.get("id", ""))
    post_url = str(created.get("url", ""))
    print(f"[publisher] {mode_label} 완료!")
    if post_url:
        print(f"[publisher] 발행된 글 주소: {post_url}")
    if post_id:
        print(f"[publisher] 포스트 ID: {post_id}")

    return {
        "id": post_id,
        "title": str(created.get("title", title)),
        "url": post_url,
        "is_draft": is_draft,
    }
