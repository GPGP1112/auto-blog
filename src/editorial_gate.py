"""Conservative editorial gate. No model-created citation can approve publication."""
from __future__ import annotations

import html
import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

KST = timezone(timedelta(hours=9))
NOTICES = Path("data/verified_notices.json")
DRAFTS = Path("data/review_drafts.json")
SENSITIVE = re.compile(r"지원금|회복지원|재난지원|보조금|장려금|바우처|소비쿠폰|환급|지원사업|신청|접수|수급|지급대상|지급기간|사용기한|신청기한|마감|혜택대상|이벤트기간|금리우대|세액공제|소득공제")


def _plain(text):
    return re.sub(r"[\s\u200b]+", "", re.sub(r"<[^>]*>", "", html.unescape(str(text))))


def needs_review(article, post):
    fields = [article.get("title", ""), article.get("summary", "")]
    fields += [post.get(k, "") for k in ("title", "summary", "body_html", "hashtags")]
    # Ordinary discussion of insurance surrender reserves is not a benefit claim.
    return bool(SENSITIVE.search(_plain(" ".join(map(str, fields))).replace("해약환급금", "")))


def _verified_notice(article, today, path=NOTICES):
    """Only a maintainer's same-day primary-source review record may clear the gate."""
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))
        for row in rows:
            if row.get("news_url") != article.get("link") or row.get("news_title") != article.get("title"):
                continue
            url = urlparse(row["official_url"])
            if url.scheme != "https" or not (url.hostname or "").endswith(".go.kr") or url.username or url.password:
                continue
            checked = date.fromisoformat(row["checked_on"])
            start = date.fromisoformat(row["application_start"])
            end = date.fromisoformat(row["application_end"])
            use_end = date.fromisoformat(row["use_end"]) if row.get("use_end") else None
            if checked != today or start > end or (use_end and use_end < end):
                continue
            status = "신청 예정" if today < start else ("신청 종료" if today > end else "신청 가능")
            # No guessed eligibility, program round, or amount. All fields reviewed from the notice.
            required = ("program", "jurisdiction", "eligibility", "amount")
            if row.get("status") != status or any(not isinstance(row.get(k), str) or not row[k].strip() for k in required):
                continue
            return row, start, end, use_end, status
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        pass
    return None


def apply_gate(article, post, today=None, notices_path=NOTICES):
    """Unknown or expired evidence => draft; verified evidence => factual fixed template."""
    if not needs_review(article, post):
        return False, ""
    today = today or datetime.now(KST).date()
    verified = _verified_notice(article, today, notices_path)
    if verified is None:
        return True, "공식 공고·신청 기간·현재 상태를 확인하지 못함"
    row, start, end, use_end, status = verified
    name = f"{row['jurisdiction']} {row['program']}"
    deadline = f"신청 기간: {start.isoformat()} ~ {end.isoformat()} (한국시간)."
    if status == "신청 종료":
        action = "공식 신청 기간은 종료되었습니다. 신규 신청 가능 안내가 아닙니다."
    elif status == "신청 예정":
        action = "아직 신청 시작 전입니다. 접수 안내는 공식 공고를 확인하세요."
    else:
        action = "공식 신청 기간 중입니다. 세부 접수 시간과 신청 방법은 공식 공고를 확인하세요."
    use = f"기수령 지원금 사용기한: {use_end.isoformat()}." if use_end else "별도 사용기한은 확인된 정보가 없습니다."
    post["title"] = f"{name}: {status}"
    post["summary"] = " ".join((action, deadline, use))
    post["body_html"] = (
        f"<h2>{html.escape(name)} ({html.escape(status)})</h2>"
        f"<p>{html.escape(action)}</p><p>{html.escape(deadline)}</p>"
        f"<p>지원 대상: {html.escape(row['eligibility'])}</p><p>지원 금액: {html.escape(row['amount'])}</p>"
        f"<p>{html.escape(use)}</p>"
        f'<p><a href="{html.escape(row["official_url"], quote=True)}">공식 공고</a> ({today.isoformat()} 확인)</p>'
    )
    post["hashtags"] = [row["jurisdiction"], row["program"], status]
    # The previous generated text, image prompt and affiliate recommendation may imply a new round.
    post.pop("image_prompt", None)
    post.pop("image_url", None)
    post.pop("image_alt", None)
    post.pop("coupang_html", None)
    return False, ""


def record_review_draft(article, result, reason, path=DRAFTS):
    """Persist Blogger ID for review; do not reinsert the same article on publish."""
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    post_id = str(result.get("id") or "")
    if not post_id:
        raise RuntimeError("검토 초안의 Blogger 포스트 ID를 받지 못했습니다.")
    rows = [r for r in rows if r.get("post_id") != post_id]
    rows.append({
        "post_id": post_id, "title": result.get("title", ""),
        "source_url": article["link"], "source_title": article["title"],
        "created_at": datetime.now(KST).isoformat(timespec="seconds"),
        "review_state": "pending", "reason": reason,
    })
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
