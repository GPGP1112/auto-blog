"""Gemini API(google-genai, gemini-3.5-flash-lite)로 한국어 SEO 블로그 글을 생성하는 모듈입니다.

초보자 안내:
- Google AI Studio에서 발급받은 GEMINI_API_KEY 환경변수를 사용합니다.
- Gemini 응답을 JSON 구조(제목, 요약, 본문 HTML, 해시태그, 쿠팡 키워드)로 받아 안정적으로 처리합니다.
- 선택적으로 애드센스 수동 광고 슬롯과 쿠팡 파트너스 안내 블록(필수 대가성 고지 포함)을 결합합니다.
"""

from __future__ import annotations

import html
import json
import os
import time
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import quote_plus

from google import genai
from google.genai import errors as genai_errors
from google.genai import types

# 한국 표준시 (KST, UTC+9)
KST = timezone(timedelta(hours=9))
# 다시 시도할 일시적 오류 코드 (요청 과다, 서버 오류, 과부하, 시간 초과)
RETRYABLE_STATUS = {429, 500, 502, 503, 504}
# 사용할 Gemini 모델 (환경변수 GEMINI_MODEL로 바꿀 수 있습니다)
DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.5-flash-lite"

# 쿠팡 파트너스 필수 대가성 고지 문구 (삭제하지 마세요)
COUPANG_DISCLOSURE_TEXT = (
    "이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."
)


def _get_adsense_block() -> str:
    """환경변수에 애드센스 ID와 슬롯 ID가 모두 설정된 경우 반응형 광고 HTML을 반환합니다."""
    client_id = os.getenv("ADSENSE_CLIENT_ID", "").strip()
    slot_id = os.getenv("ADSENSE_SLOT_ID", "").strip()

    if not client_id or not slot_id:
        return ""

    safe_client = html.escape(client_id, quote=True)
    safe_slot = html.escape(slot_id, quote=True)

    return f"""
<div style="margin: 24px 0; text-align: center;" aria-label="광고 영역">
  <ins class="adsbygoogle"
       style="display:block"
       data-ad-client="{safe_client}"
       data-ad-slot="{safe_slot}"
       data-ad-format="auto"
       data-full-width-responsive="true"></ins>
  <script>
       (adsbygoogle = window.adsbygoogle || []).push({{}});
  </script>
</div>
""".strip()


def _get_coupang_block(keyword: str) -> str:
    """쿠팡 파트너스 추천 박스와 필수 고지 문구 HTML을 반환합니다.

    COUPANG_PARTNERS_LINK 환경변수가 있으면 해당 링크를 사용하고,
    비어 있으면 글 주제에 맞는 쿠팡 검색 결과 링크로 자동 연결합니다.
    """
    clean_keyword = (keyword or "생활 절약 아이템").strip()
    partners_link = os.getenv("COUPANG_PARTNERS_LINK", "").strip()

    if partners_link:
        target_url = partners_link
    else:
        target_url = f"https://www.coupang.com/np/search?q={quote_plus(clean_keyword)}"

    safe_url = html.escape(target_url, quote=True)
    safe_keyword = html.escape(clean_keyword)

    return f"""
<aside style="margin:28px 0;padding:18px 20px;background:#fffbeb;border:1px solid #fde68a;border-radius:10px;" aria-label="생활경제 추천 아이템">
  <p style="margin:0 0 6px;font-size:12px;font-weight:700;color:#92400e;">생활경제 추천</p>
  <h3 style="margin:0 0 8px;font-size:17px;color:#78350f;">알뜰 생활에 도움이 되는 '{safe_keyword}' 확인하기</h3>
  <p style="margin:0 0 12px;font-size:14px;color:#451a03;">오늘 정리해 드린 지원금·절약 정보와 함께 챙기면 좋은 관련 상품을 쿠팡에서 간편하게 비교해 보세요.</p>
  <a href="{safe_url}" target="_blank" rel="noopener noreferrer sponsored" style="display:inline-block;background:#d97706;color:#ffffff;font-weight:700;padding:10px 16px;border-radius:8px;text-decoration:none;font-size:14px;">
    쿠팡에서 '{safe_keyword}' 보러 가기 →
  </a>
  <p style="margin:12px 0 0;font-size:12px;color:#78716c;">{COUPANG_DISCLOSURE_TEXT}</p>
</aside>
""".strip()


def _build_prompt(article: dict[str, Any]) -> str:
    """Gemini 모델에 전달할 블로그 작성 프롬프트를 구성합니다."""
    return f"""
당신은 대한민국 정부지원금, 환급금, 연말정산, 카드혜택, 금리 등 생활경제 정보를
초보자도 3분 만에 이해할 수 있게 정리하는 전문 금융·정책 블로거입니다.

아래 최신 뉴스 정보를 참고해 독자에게 실질적으로 도움이 되는 한국어 SEO 블로그 글을 작성해 주세요.

[참고 뉴스 정보]
- 카테고리: {article.get("category", "정부지원금·생활경제")}
- 기사 제목: {article.get("title", "")}
- 기사 요약: {article.get("summary", "")}
- 언론사/출처: {article.get("source", "구글 뉴스")}
- 게시 시각: {article.get("published", "")}

[작성 규칙]
1. 원문 기사를 그대로 복사하지 말고, 핵심 사실만 바탕으로 완전히 새롭게 재구성하세요.
2. 독자가 가장 궁금해하는 내용(누가 대상인지, 얼마를 받거나 아낄 수 있는지, 신청/활용 방법, 주의사항)을 구조화해 주세요.
3. 기사에 명시되지 않은 구체적인 금액·날짜·기관 URL은 지어내지 말고, 변동 가능성이 있는 세부 기준은 "공식 기관(정부24, 복지로, 국세청, 해당 금융사 등)에서 최신 공고를 확인하세요"처럼 안전하게 안내하세요.
4. `body_html`에는 `<html>`, `<head>`, `<body>`, `<h1>` 태그를 넣지 말고, `<h2>`, `<h3>`, `<p>`, `<ul>`, `<li>`, `<strong>`, `<blockquote>` 태그만 사용해 깔끔한 시맨틱 HTML로 작성하세요. (분량: 한국어 공백 포함 약 1,500~2,500자)
5. `title`은 검색 노출(SEO)에 유리하면서도 과장되지 않은 30~50자 한국어 제목으로 작성하세요.
6. `summary`는 글 상단 요약 및 검색 설명에 표시될 100~150자 핵심 요약문으로 작성하세요.
7. `hashtags`는 `#` 기호 없이 핵심 검색어 5~7개를 문자열 배열로 작성하세요. (Google Blogger 라벨로 등록됩니다.)
8. `coupang_keyword`는 글의 생활경제·절약 맥락과 자연스럽게 이어지는 실용적인 한국어 상품 검색어 1개(예: "가계부 노트", "서류정리 파일", "절전 멀티탭", "카드지갑")를 제시하세요.
9. `image_prompt`는 글 주제를 상징하는 대표 일러스트 장면을 한국어 1~2문장으로 구체적으로 묘사하세요. (예: "따뜻한 거실 테이블에서 부부가 가계부와 영수증을 정리하며 미소 짓는 장면") 글자, 숫자, 로고, 실존 인물은 넣지 마세요.
""".strip()


def _build_response_schema() -> types.Schema:
    """Gemini Structured Output용 JSON 스키마를 정의합니다."""
    return types.Schema(
        type=types.Type.OBJECT,
        required=["title", "summary", "body_html", "hashtags", "coupang_keyword"],
        properties={
            "title": types.Schema(
                type=types.Type.STRING,
                description="SEO 최적화 한국어 블로그 글 제목",
            ),
            "summary": types.Schema(
                type=types.Type.STRING,
                description="글 상단 요약문 (100~150자)",
            ),
            "body_html": types.Schema(
                type=types.Type.STRING,
                description="h2, h3, p, ul, li 등 시맨틱 HTML 본문 (html/body/h1 제외)",
            ),
            "hashtags": types.Schema(
                type=types.Type.ARRAY,
                items=types.Schema(type=types.Type.STRING),
                description="# 기호 없는 핵심 해시태그 5~7개",
            ),
            "coupang_keyword": types.Schema(
                type=types.Type.STRING,
                description="글 내용과 어울리는 쿠팡 생활경제 상품 검색 키워드 1개",
            ),
            "image_prompt": types.Schema(
                type=types.Type.STRING,
                description="대표 이미지용 한국어 장면 묘사 1~2문장 (글자·로고·실존 인물 없이)",
            ),
        },
    )


def generate_post(article: dict[str, Any]) -> dict[str, Any]:
    """수집한 뉴스 기사를 바탕으로 Blogger 발행용 포스트 데이터를 생성합니다."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise ValueError(
            "GEMINI_API_KEY 환경변수가 설정되지 않았습니다. "
            ".env 파일 또는 GitHub Secrets에 API 키를 등록해 주세요."
        )

    # 응답이 오지 않고 멈추지 않도록 2분 타임아웃을 둡니다. (단위: 밀리초)
    client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=120_000))
    prompt = _build_prompt(article)

    print(f"[generator] Gemini({DEFAULT_MODEL})로 글 생성 중: {article.get('title', '')}")

    # 서버 과부하(503) 등 일시적 오류는 30초 → 60초 → 120초 간격으로 최대 4번까지 다시 시도합니다.
    retry_waits = [30, 60, 120]
    for attempt in range(len(retry_waits) + 1):
        try:
            response = client.models.generate_content(
                model=DEFAULT_MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.7,
                    response_mime_type="application/json",
                    response_schema=_build_response_schema(),
                ),
            )
            break
        except genai_errors.APIError as exc:
            code = getattr(exc, "code", None)
            if code not in RETRYABLE_STATUS or attempt == len(retry_waits):
                raise
            wait = retry_waits[attempt]
            print(f"[generator] 일시적 오류({code}), {wait}초 후 다시 시도합니다... ({attempt + 1}/{len(retry_waits)})")
            time.sleep(wait)

    raw_text = (response.text or "").strip()
    if not raw_text:
        raise RuntimeError("Gemini API로부터 빈 응답을 받았습니다.")

    parsed = json.loads(raw_text)

    raw_hashtags = parsed.get("hashtags", [])
    hashtags = [
        str(tag).lstrip("#").strip()
        for tag in raw_hashtags
        if str(tag).lstrip("#").strip()
    ][:8]

    coupang_keyword = str(parsed.get("coupang_keyword", "가계부")).strip() or "가계부"
    now_kst = datetime.now(KST)

    return {
        "title": str(parsed["title"]).strip(),
        "summary": str(parsed["summary"]).strip(),
        "body_html": str(parsed["body_html"]).strip(),
        "hashtags": hashtags,
        "coupang_keyword": coupang_keyword,
        "image_prompt": str(parsed.get("image_prompt", "")).strip(),
        "category": str(article.get("category", "정부지원금·생활경제")).strip(),
        "source_title": str(article.get("title", "")).strip(),
        "source_name": str(article.get("source", "구글 뉴스")).strip(),
        "source_url": str(article.get("link", "")).strip(),
        "adsense_html": _get_adsense_block(),
        "coupang_html": _get_coupang_block(coupang_keyword),
        "published_at": now_kst.isoformat(timespec="seconds"),
        "published_date": now_kst.strftime("%Y-%m-%d"),
        "published_display": now_kst.strftime("%Y년 %m월 %d일 %H:%M KST"),
    }
