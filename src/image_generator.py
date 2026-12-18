"""Gemini 이미지 모델로 글 대표 이미지를 만들고 GitHub 저장소에 올리는 모듈입니다.

초보자 안내:
- Gemini 이미지 모델은 무료 등급이 없어 결제가 연결된 API 키가 필요합니다.
- 이미지 생성이나 업로드가 실패해도 글 발행은 멈추지 않습니다. (이미지 없이 진행)
- 이미지는 images/ 폴더에 저장하고, GitHub Actions에서는 먼저 커밋·푸시한 뒤
  그 커밋에 고정된 raw.githubusercontent.com 주소를 글에 넣습니다.
- 모델은 환경변수 GEMINI_IMAGE_MODEL로 바꿀 수 있고, ENABLE_IMAGE=false면 이미지를 만들지 않습니다.
"""

from __future__ import annotations

import base64
import hashlib
import os
import signal
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from google import genai

KST = timezone(timedelta(hours=9))
DEFAULT_IMAGE_MODEL = os.getenv("GEMINI_IMAGE_MODEL", "").strip() or "gemini-nano-banana-3"
IMAGES_DIR = Path("images")
IMAGE_TIMEOUT_SECONDS = 180


class _ImageTimeout(Exception):
    """이미지 생성이 제한 시간을 넘겼을 때 발생합니다."""


def _on_timeout(signum, frame):  # noqa: ARG001
    raise _ImageTimeout(f"{IMAGE_TIMEOUT_SECONDS}초 안에 이미지가 생성되지 않았습니다.")


def _build_image_prompt(post_data: dict[str, Any]) -> str:
    """글 제목과 Gemini가 제안한 장면 설명으로 이미지 프롬프트를 만듭니다."""
    scene = str(post_data.get("image_prompt", "")).strip()
    title = str(post_data.get("title", "")).strip()
    return (
        "Create a clean, friendly flat editorial illustration for a Korean personal-finance blog post. "
        f"Topic: {title}. "
        f"Scene: {scene or 'everyday household budgeting and government support in Korea'}. "
        "Style: modern flat vector illustration, soft pastel colors, simple shapes, warm and trustworthy mood. "
        "Strict rules: absolutely no text, letters, numbers, words, captions, logos, brand names, "
        "currency symbols with amounts, charts with labels, or watermarks. "
        "No photorealistic faces and no real public figures."
    )


def _request_image(client: genai.Client, post_data: dict[str, Any]) -> Any:
    """Interactions API로 16:9, 1K JPEG 이미지 1장을 요청합니다."""
    return client.interactions.create(
        model=DEFAULT_IMAGE_MODEL,
        input=_build_image_prompt(post_data),
        response_format={
            "type": "image",
            "aspect_ratio": "16:9",
            "image_size": "1K",
            "mime_type": "image/jpeg",
        },
    )


def _git(*args: str) -> str:
    result = subprocess.run(["git", *args], check=True, capture_output=True, text=True)
    return result.stdout.strip()


def _publish_to_github(path: Path) -> str | None:
    """GitHub Actions에서 이미지 파일을 커밋·푸시하고 커밋 고정 URL을 돌려줍니다."""
    repo = os.getenv("GITHUB_REPOSITORY", "").strip()
    if os.getenv("GITHUB_ACTIONS") != "true" or not repo:
        print("[image] 로컬 실행이라 이미지 업로드를 건너뜁니다. (파일만 저장)")
        return None
    _git("config", "user.name", "github-actions[bot]")
    _git("config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com")
    _git("add", str(path))
    _git("commit", "-m", f"chore: add post image {path.name}")
    _git("push")
    sha = _git("rev-parse", "HEAD")
    return f"https://raw.githubusercontent.com/{repo}/{sha}/{path.as_posix()}"


def generate_post_image(post_data: dict[str, Any]) -> dict[str, str] | None:
    """대표 이미지를 만들어 {'url', 'alt'}를 반환합니다. 실패하면 None을 반환합니다."""
    if os.getenv("ENABLE_IMAGE", "true").strip().lower() in {"0", "false", "no", "off"}:
        print("[image] ENABLE_IMAGE=false 설정으로 이미지 생성을 건너뜁니다.")
        return None

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    try:
        print(f"[image] Gemini({DEFAULT_IMAGE_MODEL})로 대표 이미지 생성 중...")
        client = genai.Client(api_key=api_key)
        # 이미지 응답이 오지 않고 멈추는 경우를 막기 위한 하드 타임아웃 (Linux/macOS)
        previous = signal.signal(signal.SIGALRM, _on_timeout)
        signal.alarm(IMAGE_TIMEOUT_SECONDS)
        try:
            interaction = _request_image(client, post_data)
        finally:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, previous)
        image = getattr(interaction, "output_image", None)
        data = getattr(image, "data", None) if image is not None else None
        if not data:
            print("[image] 응답에 이미지가 없어 이미지 없이 진행합니다.")
            return None
        raw = base64.b64decode(data)

        mime = str(getattr(image, "mime_type", "") or "image/jpeg")
        ext = ".png" if "png" in mime else ".jpg"
        now = datetime.now(KST)
        digest = hashlib.sha256(raw).hexdigest()[:8]
        IMAGES_DIR.mkdir(parents=True, exist_ok=True)
        path = IMAGES_DIR / f"{now:%Y-%m-%d}-{digest}{ext}"
        path.write_bytes(raw)
        print(f"[image] 이미지 저장 완료: {path} ({len(raw) // 1024}KB)")

        url = _publish_to_github(path)
        if not url:
            return None
        print(f"[image] 이미지 주소: {url}")
        return {"url": url, "alt": str(post_data.get("title", "")).strip()}
    except Exception as exc:  # 이미지 실패가 글 발행을 막지 않도록 모든 오류를 흡수합니다.
        message = str(exc).replace(api_key, "***")[:300]
        print(f"[image] 이미지 생성 실패, 이미지 없이 진행합니다: {type(exc).__name__}: {message}")
        return None
