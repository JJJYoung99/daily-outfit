#!/usr/bin/env python3
"""코디 일러스트 생성: 기준 캐릭터 그림 + 그날 옷 사진 콜라주를 Gemini 이미지 모델(나노바나나)에 보내
'내 캐릭터가 이 옷을 입고 걷는' 전신 일러스트를 받아 docs/img/char/에 저장한다.

- GEMINI_API_KEY, CHARACTER_REF_B64(기준 캐릭터 이미지 base64) 환경변수가 없으면 아무것도 하지 않는다.
- 오늘 이후 날짜의 코디만, 하루 MAX_PER_DAY장까지(비용 제한). 이미 그린 구성은 다시 그리지 않는다.
- 실패해도 페이지 빌드는 계속된다(그 코디는 SVG 캐릭터로 나온다).
"""
import base64, datetime as dt, hashlib, io, json, os, pathlib, sys, time, urllib.error, urllib.request
from zoneinfo import ZoneInfo
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
OUT = DOCS / "img" / "char"
CLOSET = {c["id"]: c for c in json.loads((ROOT / "closet" / "closet.json").read_text(encoding="utf-8"))}
MAX_PER_DAY = int(os.environ.get("CHAR_MAX_PER_DAY", "3"))
MODELS = ["gemini-nano-banana-2.1", "gemini-3.1-flash-image", "gemini-2.5-flash-image"]
API = "https://generativelanguage.googleapis.com/v1beta"
PART = {"outer": "outerwear", "top": "top", "bottom": "pants", "shoes": "shoes", "acc": "accessory"}


def img_key(o):
    """build.py의 img_key와 같은 규칙: 코디 구성(옷 id + 사진 크기)이 바뀌면 달라진다."""
    def sig(i):
        f = ROOT / "closet" / "items" / f"{i}.jpg"
        return f"{i}:{f.stat().st_size if f.exists() else 0}"
    return hashlib.md5(",".join(sig(it["id"]) for it in o["items"]).encode()).hexdigest()[:8]


def char_path(date, idx, o):
    return OUT / f"{date}-{idx + 1}-{img_key(o)}.jpg"


def describe(o):
    lines = []
    for it in o["items"]:
        c = CLOSET[it["id"]]
        if c["cat"] == "acc" and c.get("sub") not in ("bag", "scarf"):  # 가방·머플러는 몸에 보이니 그린다
            continue
        t = c["name"] + " " + c.get("desc", "")
        hint = ""
        if c["cat"] == "bottom":
            hint = " (slim straight fit, NOT tight, full length: hem covers the ankle bone and rests on the shoe)" if "테이퍼드" in t else " (straight fit)" if "스트레이트" in t else " (relaxed wide fit, hem slightly covering the shoes)"
        if c["cat"] == "outer":
            hint = " (worn open)"
        detail = f"; details: {c['detail']}" if c.get("detail") else ""
        lines.append(f"- {PART[c['cat']]}: {c['name']}, color {c.get('color', '')}{hint}{detail}")
    return "\n".join(lines)


PROMPT = """Image 1 is my character reference: use it ONLY for identity (face shape, black hair, broad shoulders and solid build).
Image 2 is a collage of the clothes I will wear.
Art style (2026-12-06, user asked to follow the Korean fashion-reel illustration look): semi-realistic Korean fashion illustration,
tall but realistic proportions: just over 8 heads (about 8.1 heads, not an exaggerated 9-head fashion sketch), natural leg length, broad shoulders, cool calm expression with a slight closed-mouth smile,
black slightly wavy textured hair with a soft fringe falling over the forehead, sharp jawline, refined painterly shading on fabric
(visible folds, drape and material texture: leather sheen, knit texture, denim fade), soft gray floor shadow, no thick outlines.
Draw this character wearing exactly the clothes from image 2:
{items}
Rules: trousers are always FULL LENGTH - hems cover the ankle bones and rest on the shoes; never cropped, never showing ankles or socks (2026-12-24 user). Full body from head to shoes, relaxed standing or walking fashion pose (hands in pockets or holding a bag is fine),
plain pure white background, the character centered with a little margin.
Match each garment's color, material, length and fit to the photos, and copy its construction exactly
(collar type, quilting/seam pattern, pockets, zip, hem) - never replace it with a generic version of that garment.
Show the fit: boxy relaxed tops, wide trousers whose hems pile slightly on the shoes. Outerwear worn open, top untucked.
Only clothes listed above; no extra items. No text, letters, logos, signature or watermark."""


def b64img(path_or_img, fmt="JPEG"):
    im = path_or_img if isinstance(path_or_img, Image.Image) else Image.open(path_or_img)
    buf = io.BytesIO()
    im.convert("RGB").save(buf, fmt, quality=90)
    return base64.b64encode(buf.getvalue()).decode()


def post(url, body, key):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"x-goog-api-key": key, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.load(r)


def find_image(obj):
    """응답 JSON 어디에 있든 base64 이미지 데이터를 찾는다(Interactions/generateContent 형식 모두)."""
    if isinstance(obj, dict):
        oi = obj.get("output_image")
        if isinstance(oi, dict) and oi.get("data"):
            return oi["data"]
        for k in ("inlineData", "inline_data"):
            v = obj.get(k)
            if isinstance(v, dict) and v.get("data") and "image" in (v.get("mimeType") or v.get("mime_type") or "image"):
                return v["data"]
        if obj.get("type") == "image" and isinstance(obj.get("data"), str):
            return obj["data"]
        for v in obj.values():
            r = find_image(v)
            if r:
                return r
    elif isinstance(obj, list):
        for v in obj:
            r = find_image(v)
            if r:
                return r
    return None


def generate(key, ref_b64, collage_b64, text):
    errors = []
    for model in MODELS:
        attempts = [
            (f"{API}/interactions", {"model": model, "input": [
                {"type": "text", "text": text},
                {"type": "image", "mime_type": "image/jpeg", "data": ref_b64},
                {"type": "image", "mime_type": "image/jpeg", "data": collage_b64}],
                "response_format": {"type": "image", "aspect_ratio": "9:16", "image_size": "1K"}}),
            (f"{API}/models/{model}:generateContent", {"contents": [{"parts": [
                {"text": text},
                {"inline_data": {"mime_type": "image/jpeg", "data": ref_b64}},
                {"inline_data": {"mime_type": "image/jpeg", "data": collage_b64}}]}],
                "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "9:16"}}}),
        ]
        for url, body in attempts:
            try:
                data = find_image(post(url, body, key))
                if data:
                    print(f"  generated with {model} via {url.rsplit('/', 1)[-1].split(':')[-1]}")
                    return base64.b64decode(data)
                errors.append(f"{model} {url[-20:]}: no image in response")
            except urllib.error.HTTPError as e:
                errors.append(f"{model} {url[-20:]}: HTTP {e.code} {e.read()[:200]!r}")
            except Exception as e:  # noqa: BLE001
                errors.append(f"{model} {url[-20:]}: {e}")
    raise RuntimeError("; ".join(errors))


def finish(raw, dst):
    """흰 여백을 다듬고 세로 1000px JPEG로 저장."""
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    gray = im.convert("L").point(lambda v: 255 if v < 245 else 0)
    box = gray.getbbox()
    if box:
        pad = 24
        im = im.crop((max(0, box[0] - pad), max(0, box[1] - pad), min(im.width, box[2] + pad), min(im.height, box[3] + pad)))
    if im.height > 1000:
        im = im.resize((round(im.width * 1000 / im.height), 1000), Image.LANCZOS)
    dst.parent.mkdir(parents=True, exist_ok=True)
    im.save(dst, "JPEG", quality=88)


def main():
    key, ref = os.environ.get("GEMINI_API_KEY"), os.environ.get("CHARACTER_REF_B64")
    if not key or not ref:
        print("illustrate: GEMINI_API_KEY 또는 CHARACTER_REF_B64가 없어 건너뜀")
        return
    ref_b64 = b64img(Image.open(io.BytesIO(base64.b64decode(ref))))
    today = dt.datetime.now(ZoneInfo("Asia/Seoul")).date().isoformat()
    only = sys.argv[1:]  # 날짜를 지정하면 그 날짜만
    fav_file = ROOT / "favorites.json"
    fav_dates = {v["date"] for v in json.loads(fav_file.read_text(encoding="utf-8"))} if fav_file.exists() else set()
    # 오늘·내일 날짜를 먼저(지난 저장 코디 날짜는 뒤로)
    for f in sorted((ROOT / "days").glob("*/day.json"), key=lambda p: (p.parent.name < today, p.parent.name)):
        d = json.loads(f.read_text(encoding="utf-8"))
        # 지난 날짜도 저장한 코디가 있으면 캐릭터 그림을 그린다
        if (only and d["date"] not in only) or (not only and d["date"] < today and d["date"] not in fav_dates):
            continue
        # build.py와 같은 순서(추천 먼저)로 세고, 같은 구성 키의 코디 사진만 참고한다.
        # (예전에는 날짜-번호.jpg를 써서, 사진이 아직 옛 코디일 때 엉뚱한 옷을 그린 적이 있다)
        outs = sorted(d.get("outfits", []), key=lambda o: not o.get("pick"))
        for idx, o in enumerate(outs[:MAX_PER_DAY]):
            dst = char_path(d["date"], idx, o)
            collage = DOCS / "img" / f"{d['date']}-{idx + 1}-{img_key(o)}.jpg"
            if dst.exists() or not collage.exists():
                continue
            print(f"illustrate {dst.name}")
            try:
                text = PROMPT.format(items=describe(o))
                if o.get("draw"):  # 코디별 입는 법(넣어 입기·핏)이 기본 규칙과 다를 때
                    text = text.replace("Show the fit: boxy relaxed tops, wide trousers whose hems pile slightly on the shoes. Outerwear worn open, top untucked.", "Styling for this look (overrides defaults): " + o["draw"])
                raw = generate(key, ref_b64, b64img(collage), text)
                finish(raw, dst)
            except Exception as e:  # noqa: BLE001
                print(f"  failed: {e}")
            time.sleep(2)
    # 오늘·내일 코디를 먼저 그리고, 저장 코디 다시 그리기는 그 뒤에 한 번에 REDRAW_MAX장까지만(2026-12-24 사용자: 내일 것 먼저)
    if not only:
        redraw_saved(key, ref_b64)


def redraw_saved(key, ref_b64):
    """favorites_redraw.json에 적은 저장 코디(날짜-번호)를 지금 캐릭터로 다시 그린다.
    지난 날짜라 그림이 없거나 옛 화풍으로 그려진 저장 코디용. 한 번 그리면 표시 파일을 남겨 다시 안 그린다."""
    f = ROOT / "favorites_redraw.json"
    if not f.exists():
        return
    sys.path.insert(0, str(ROOT / "scripts"))
    import build as B  # 플랫레이(콜라주) 생성 함수를 그대로 쓴다
    fav_file = ROOT / "favorites.json"
    favs = {v["id"]: v for v in json.loads(fav_file.read_text(encoding="utf-8"))} if fav_file.exists() else {}
    budget = int(os.environ.get("REDRAW_MAX", "15"))
    for sid in json.loads(f.read_text(encoding="utf-8")):
        if budget <= 0:
            print("redraw: 이번 실행 한도에 닿아 나머지는 다음 실행에")
            break
        if sid[11:].isdigit():  # 날짜-번호: days/의 코디
            date, idx = sid[:10], int(sid[11:]) - 1
            day = ROOT / "days" / date / "day.json"
            if not day.exists():
                continue
            outs = sorted(json.loads(day.read_text(encoding="utf-8")).get("outfits", []), key=lambda o: not o.get("pick"))
            if idx >= len(outs):
                continue
            o = outs[idx]
            dst = char_path(date, idx, o)
            collage = DOCS / "img" / f"{date}-{idx + 1}-{img_key(o)}.jpg"
        elif sid in favs:  # favorites.json에만 있는 저장 코디(운동 코디 등)
            o = favs[sid]
            dst = OUT / f"fav-{sid}-{img_key(o)}.jpg"
            collage = DOCS / "img" / f"fav-{sid}-{img_key(o)}.jpg"
        else:
            continue
        mark = OUT / f".redrawn-{dst.stem}"
        if mark.exists():
            continue
        if not collage.exists():
            B.compose([it["id"] for it in o["items"]], collage)
        print(f"redraw saved {dst.name}")
        budget -= 1
        try:
            text = PROMPT.format(items=describe(o))
            if o.get("draw"):
                text = text.replace("Show the fit: boxy relaxed tops, wide trousers whose hems pile slightly on the shoes. Outerwear worn open, top untucked.", "Styling for this look (overrides defaults): " + o["draw"])
            finish(generate(key, ref_b64, b64img(collage), text), dst)
            mark.write_text("")
        except Exception as e:  # noqa: BLE001
            print(f"  failed: {e}")
        time.sleep(2)


if __name__ == "__main__":
    main()
