"""이미지 생성 진단 스크립트 (블로그에 글을 올리지 않음). 오류 메시지의 키는 가립니다."""
import base64, os, signal, time
from google import genai
from google.genai import types

KEY = os.environ["GEMINI_API_KEY"]
PROMPT = "A flat pastel vector illustration of a Korean family reviewing household budget papers at a kitchen table. No text."

class TO(Exception): pass
def _alarm(*_): raise TO("timeout")
signal.signal(signal.SIGALRM, _alarm)

def run(label, fn, limit=150):
    t = time.time(); signal.alarm(limit)
    try:
        info = fn(); print(f"[OK]   {label} ({time.time()-t:.0f}s): {info}", flush=True)
    except Exception as e:
        msg = str(e).replace(KEY, "***")[:400]
        print(f"[FAIL] {label} ({time.time()-t:.0f}s): {type(e).__name__}: {msg}", flush=True)
    finally:
        signal.alarm(0)

c = genai.Client(api_key=KEY, http_options=types.HttpOptions(timeout=140_000))

def list_models():
    return [m.name for m in c.models.list() if "image" in (m.name or "") or "banana" in (m.name or "")]

def gc(model):
    def f():
        r = c.models.generate_content(model=model, contents=PROMPT, config=types.GenerateContentConfig(
            response_modalities=["IMAGE"], image_config=types.ImageConfig(aspect_ratio="16:9")))
        for p in (r.candidates[0].content.parts or []):
            if p.inline_data and p.inline_data.data:
                return f"image {len(p.inline_data.data)//1024}KB {p.inline_data.mime_type}"
        return f"no image; finish={r.candidates[0].finish_reason}"
    return f

def ia(model):
    def f():
        i = c.interactions.create(model=model, input=PROMPT,
            response_format={"type": "image", "aspect_ratio": "16:9", "image_size": "1K", "mime_type": "image/jpeg"})
        img = getattr(i, "output_image", None)
        if img is not None and img.data:
            return f"image {len(base64.b64decode(img.data))//1024}KB status={getattr(i,'status',None)}"
        return f"no image; status={getattr(i,'status',None)}"
    return f

run("models.list (image models visible to this key)", list_models, 60)
run("generate_content gemini-3.1-flash-lite-image", gc("gemini-3.1-flash-lite-image"))
run("generate_content gemini-nano-banana-3", gc("gemini-nano-banana-3"))
run("interactions gemini-3.1-flash-lite-image", ia("gemini-3.1-flash-lite-image"))
