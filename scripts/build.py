#!/usr/bin/env python3
"""Build the outfit pages from days/<YYYY-MM-DD>/day.json.

day.json outfits list item ids from closet/closet.json; this script composes each outfit
image from closet/items/<id>.jpg and writes docs/index.html + docs/archive/<date>.html.
"""
import hashlib
import datetime as dt, html, json, pathlib, sys
from PIL import Image, ImageChops, ImageDraw, ImageFilter

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from fallback_pick import pick as rule_pick  # noqa: E402
import avatar  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
DAYS, DOCS = ROOT / "days", ROOT / "docs"
ITEMS = ROOT / "closet" / "items"
CLOSET = {c["id"]: c for c in json.loads((ROOT / "closet" / "closet.json").read_text(encoding="utf-8"))}
PART = {"top": "상의", "bottom": "하의", "outer": "아우터", "shoes": "신발", "acc": "가방·액세서리"}
W, H = 800, 1300
COLLAGE_V = 5  # 콜라주 배치를 바꾸면 올린다(같은 파일 이름이라 브라우저 캐시를 피하려고)
TOTAL = 6  # 추천 + 대안 + 옷장 자동 조합을 합쳐 "다른 코디" 버튼으로 넘겨볼 개수
WEEK = "월화수목금토일"


def e(s):
    return html.escape(str(s or ""))


def paste_fit(canvas, img, box):
    x0, y0, x1, y1 = box
    k = min((x1 - x0) / img.width, (y1 - y0) / img.height)
    im = img.resize((max(1, int(img.width * k)), max(1, int(img.height * k))), Image.LANCZOS)
    canvas.paste(im, (x0 + (x1 - x0 - im.width) // 2, y0 + (y1 - y0 - im.height) // 2))


BG = (242, 239, 234)  # 플랫레이 배경(따뜻한 오프화이트)


def cutout(img, light=False):
    """흰 배경 제품 사진에서 배경을 투명하게 뺀다(가장자리에서 흰색을 채워 나가는 방식)."""
    rgb = img.convert("RGB")
    w, h = rgb.size
    big = Image.new("RGB", (w + 2, h + 2), rgb.getpixel((0, 0)))  # 사진 배경색(회색 배경 상품 사진 대응)
    big.paste(rgb, (1, 1))
    key = (255, 0, 255)
    ImageDraw.floodfill(big, (0, 0), key, thresh=16 if light else 60)  # 밝은 옷은 배경과 색이 가까워 좁게
    diff = ImageChops.difference(big, Image.new("RGB", big.size, key)).convert("L")
    mask = diff.point(lambda v: 255 if v > 0 else 0).crop((1, 1, w + 1, h + 1))
    if not light:  # 밝은 옷이 아니면 끈 사이처럼 갇힌 흰 배경도 뺀다
        r, g, b = rgb.split()
        nw = ImageChops.darker(ImageChops.darker(r, g), b).point(lambda v: 0 if v > 236 else 255)
        mask = ImageChops.darker(mask, nw)
    kept = mask.histogram()[255] / float(w * h)
    out = rgb.convert("RGBA")
    if kept < 0.12:  # 흰 옷처럼 거의 다 지워지면 배경을 빼지 않는다
        return out
    mask = mask.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.GaussianBlur(0.8))
    out.putalpha(mask)
    box = mask.getbbox()
    return out.crop(box) if box else out


_CUT = {}


def cut(iid):
    if iid not in _CUT:
        it = CLOSET[iid]
        _CUT[iid] = cutout(Image.open(it.get("_img") or ITEMS / f"{iid}.jpg"),
                           it.get("color") in ("white", "ivory", "cream", "lightgray", "silver", "beige"))
    return _CUT[iid]


def _fit(im, mw, mh):
    k = min(mw / im.width, mh / im.height)
    return max(1, int(im.width * k)), max(1, int(im.height * k))


def flat_layout(item_ids):
    """잡지 플랫레이처럼 옷을 겹치지 않게 나란히 놓는다.
    위: 아우터(왼쪽)·상의(오른쪽), 가운데 아래: 바지, 왼쪽 아래: 머플러·가방, 오른쪽 아래: 신발·액세서리.
    돌려주는 값: [(id, 이미지, x, y)] — 이미지 아래에 이름표를 단다."""
    by = {"top": [], "bottom": [], "outer": [], "shoes": [], "acc": []}
    for i in item_ids:
        by[CLOSET[i]["cat"]].append(i)
    outer = by["outer"][-1:]
    tops = (by["top"] + by["outer"][:-1])[-2:] if len(by["outer"]) > 1 else by["top"][:2]
    bags = [i for i in by["acc"] if CLOSET[i].get("sub") == "bag"][:1]
    scarves = [i for i in by["acc"] if CLOSET[i].get("sub") == "scarf"][:1]
    small = [i for i in by["acc"] if CLOSET[i].get("sub") not in ("bag", "scarf")][:2]
    boxes = []  # (id, x0, y0, x1, y1) 비율
    if outer and tops:
        boxes.append((outer[0], 0.03, 0.06, 0.50, 0.47))
        if len(tops) == 1:
            boxes.append((tops[0], 0.53, 0.08, 0.97, 0.45))
        else:
            boxes.append((tops[0], 0.55, 0.06, 0.95, 0.235))
            boxes.append((tops[1], 0.55, 0.285, 0.95, 0.46))
    elif outer:
        boxes.append((outer[0], 0.22, 0.06, 0.78, 0.47))
    elif len(tops) == 1:
        boxes.append((tops[0], 0.22, 0.06, 0.78, 0.47))
    elif tops:
        boxes.append((tops[0], 0.03, 0.08, 0.48, 0.45))
        boxes.append((tops[1], 0.52, 0.08, 0.97, 0.45))
    if by["bottom"]:
        boxes.append((by["bottom"][0], 0.30, 0.52, 0.70, 0.935))
    if scarves:
        boxes.append((scarves[0], 0.04, 0.53, 0.26, 0.71))
    if bags:
        y0 = 0.77 if scarves else 0.55
        boxes.append((bags[0], 0.04, y0, 0.26, y0 + 0.15))
    if by["shoes"]:
        boxes.append((by["shoes"][0], 0.74, 0.56, 0.97, 0.69))
    for n, j in enumerate(small):
        y0 = 0.76 + 0.10 * n
        boxes.append((j, 0.79, y0, 0.92, y0 + 0.055))
    out = []
    for iid, x0, y0, x1, y1 in boxes:
        im = cut(iid)
        iw, ih = _fit(im, W * (x1 - x0), H * (y1 - y0))
        im = im.resize((iw, ih), Image.LANCZOS)
        x = int(W * (x0 + x1) / 2 - iw / 2)
        y = int(H * y1 - ih)  # 칸 바닥에 맞춘다(이름표가 바로 아래 붙게)
        out.append((iid, im, x, y, x0, x1))
    return out


def compose(item_ids, out_path):
    """잡지 플랫레이처럼, 옷을 겹치지 않게 나란히 놓은 그림을 만든다."""
    c = Image.new("RGB", (W, H), BG)
    for iid, im, x, y, _, _ in flat_layout(item_ids):
        sh = Image.new("RGBA", im.size, (60, 50, 40, 0))  # 옅은 그림자
        sh.putalpha(im.getchannel("A").point(lambda v: int(v * 0.25)).filter(ImageFilter.GaussianBlur(6)))
        c.paste(sh, (x + 4, y + 6), sh)
        c.paste(im, (x, y), im)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    c.save(out_path, quality=88, optimize=True)


def flat_labels(item_ids):
    """각 옷 바로 아래 가운데에 브랜드·종류 이름표를 단다(칸이 서로 떨어져 있어 겹치지 않는다)."""
    tags = ""
    for iid, im, x, y, x0, x1 in flat_layout(item_ids):
        it = CLOSET[iid]
        top = (y + im.height) / H + 0.004
        if x1 - x0 < 0.22:  # 반지처럼 작은 칸은 이름표가 세로로 줄바꿈되지 않게 넓힌다(오른쪽 끝 넘지 않게)
            x1 = min(0.995, (x0 + x1) / 2 + 0.11)
            x0 = x1 - 0.22
        tags += (f'<span class="ftag" style="top:{top * 100:.1f}%;left:{x0 * 100:.1f}%;width:{(x1 - x0) * 100:.1f}%">'
                 f'<b>{e(it.get("brand") or "")}</b>{e(it.get("acloset_cat") or PART[it["cat"]])}</span>')
    return tags


COLOR_HEX = {"black": "#1d1d1f", "gray": "#8c8c8c", "white": "#f7f6f2", "charcoal": "#3c3d40", "navy": "#1f2a44",
             "brown": "#6b4a33", "beige": "#d9ccb6", "lightblue": "#b9cfe4", "lightgray": "#cfcfcf", "ivory": "#f1ece0",
             "blue": "#3d5f9c", "darkbrown": "#3e2c22", "bluegray": "#7d8a99", "olive": "#6b6a3f", "greengray": "#8a917f",
             "silver": "#c0c0c4", "skyblue": "#a8cbe8", "red": "#9b2f2f", "cream": "#efe6d2", "khaki": "#a89b72",
             "darkgreen": "#2f4a3a", "indigo": "#2c3560", "camel": "#b38a5a", "taupe": "#8b7d6f",
             "darkgray": "#4a4a4d", "pink": "#c99aa3", "teal": "#5f7f80"}
NEUTRAL = {"black", "gray", "white", "charcoal", "lightgray", "ivory", "silver", "cream", "beige", "navy"}


def cut_png(iid):
    """보드 오른쪽 칸에 쓸 누끼(배경 없는) PNG. 사진이 바뀌면 이름이 바뀌어 캐시를 피한다."""
    it = CLOSET[iid]
    src = pathlib.Path(it.get("_img") or ITEMS / f"{iid}.jpg")
    name = f"{iid}-{src.stat().st_size % 0xFFFFF:x}.png"
    out = DOCS / "cut" / name
    if not out.exists():
        im = cut(iid).copy()
        im.thumbnail((420, 420), Image.LANCZOS)
        out.parent.mkdir(parents=True, exist_ok=True)
        im.save(out, optimize=True)
    return f"cut/{name}"


def item_label(it):
    if it["cat"] == "acc":
        return {"bag": "bag", "jewelry": "jewelry", "scarf": "muffler"}.get(it.get("sub"), "acc")
    return {"outer": "outer", "top": "top", "bottom": "bottom", "shoes": "shoes"}[it["cat"]]


def board(d, o, idx, prefix, char):
    """잡지 룩북처럼: 왼쪽에 크게 입은 캐릭터, 오른쪽 세로 칸에 옷 하나씩(종류 · 누끼 · 짧은 설명)."""
    order = {"outer": 0, "top": 1, "bottom": 2, "shoes": 3, "acc": 4}
    its = sorted(o["items"], key=lambda x: (order[CLOSET[x["id"]]["cat"]], CLOSET[x["id"]].get("sub") == "jewelry"))
    main = [CLOSET[x["id"]] for x in its if CLOSET[x["id"]]["cat"] in ("outer", "top", "bottom")]
    colors = list(dict.fromkeys(c.get("color") for c in main if c.get("color") in COLOR_HEX))[:3]
    sw = "".join(f'<span class="swatch"><i style="background:{COLOR_HEX[c]}"></i><em>{c.capitalize()}</em></span>' for c in colors)
    formal = sum(c.get("formal", 2) for c in main) / max(1, len(main))
    kw = o.get("keywords") or (["SMART", "CLEAN", "CLASSIC"] if formal >= 3 else
                               ["SIMPLE", "CLEAN", "MONOTONE"] if set(colors) <= NEUTRAL else ["SIMPLE", "CLEAN", "MODERN"])
    n = len(its)
    notes = n <= 4  # 칸이 많으면 설명은 아래 목록에만 둔다(보드는 그림을 크게)
    imgh = max(10.0, 150 / n - (12 if notes else 7))  # 칸 수에 맞춰 옷 그림 높이(cqw)를 정해 캐릭터 키와 맞춘다
    cells = ""
    for x in its:
        c = CLOSET[x["id"]]
        small = c["cat"] == "acc" and c.get("sub") == "jewelry"
        cells += (f'<li{" class=small" if small else ""}><span class="bl">{item_label(c)}</span>'
                  f'<img src="{prefix}{cut_png(c["id"])}" alt="{e(c["name"])}" loading="lazy" style="max-height:{imgh * (0.45 if small else 1):.1f}cqw">'
                  f'<span class="bc">「{e((c.get("brand") or "") + " " + (c.get("acloset_cat") or PART[c["cat"]]))}」'
                  + (f'<small>{e(x["note"])}</small>' if notes and x.get("note") else "") + "</span></li>")
    return (f'<figure class="board"><div class="bhead"><div class="lk"><span class="lkn">LOOK{idx + 1}</span>'
            f'<span class="dash"></span><span class="kw">{"<br>".join(kw)}</span></div><div class="sws">{sw}</div></div>'
            f'<div class="bchar">{char}</div><ol class="bitems">{cells}</ol></figure>')


def load_days():
    out = []
    for d in sorted(DAYS.iterdir(), reverse=True):
        f = d / "day.json"
        if f.exists():
            out.append(json.loads(f.read_text(encoding="utf-8")))
    return out


def all_outfits(d):
    """Claude가 고른 코디(추천 먼저) 뒤에 같은 날씨·격식 기준의 자동 조합을 붙여 TOTAL개로 채운다."""
    outs = sorted(d["outfits"], key=lambda o: not o.get("pick"))
    # 자동 조합은 캐릭터 그림 없이 옛 SVG 캐릭터로 나와서 붙이지 않는다(2026-12-25 사용자).
    # 코디는 day.json에 6개를 직접 쓰고(루틴·백업 모두), illustrate.py가 전부 그린다. 되살리려면 day.json에 "auto": true.
    if d.get("no_auto") or not d.get("auto"):
        return outs
    pick_items = [CLOSET[it["id"]] for it in outs[0]["items"] if CLOSET[it["id"]]["cat"] != "acc"]
    formal = round(sum(i["formal"] for i in pick_items) / len(pick_items))
    seen = {frozenset(it["id"] for it in o["items"]) for o in outs}
    avoid = {it["id"] for o in outs for it in o["items"] if CLOSET[it["id"]]["cat"] in ("top", "outer")}
    # 근무/휴일은 요일이 아니라 tpo로 판단한다(주말 근무가 흔함): 근무면 0(평일 취급), 아니면 6
    wd = 0 if d.get("tpo", {}).get("label", "").startswith("근무") else 6
    seed = int(d["date"].replace("-", ""))
    tries = 0
    while len(outs) < TOTAL and tries < 30:
        tries += 1
        try:
            combo = rule_pick(d["weather"], wd, seed * 100 + tries, formal=formal, avoid=avoid)
        except (IndexError, ValueError):
            break
        key = frozenset(i["id"] for i in combo)
        if key in seen:
            continue
        seen.add(key)
        avoid |= {i["id"] for i in combo if i["cat"] in ("top", "outer")}
        main = [i for i in combo if i["cat"] in ("top", "outer")][:2]
        outs.append({"pick": False, "auto": True, "title": " + ".join(i["name"] for i in main),
                     "why": "같은 날씨와 격식 기준(무채색 위주, 포인트 컬러는 하나까지)으로 옷장에서 자동으로 고른 조합이에요.",
                     "items": [{"id": i["id"], "note": ""} for i in combo]})
    return outs


def fmt_date(iso, wd):
    _, m, d = iso.split("-")
    return f"{int(m)}월 {int(d)}일 ({wd})"


CSS = """
:root { --bg:#f3f4f2; --surface:#fff; --fg:#1d201f; --muted:#6a706d; --line:#dfe2df; --accent:#3d5a6c; --accent-soft:#e3eaee; --rain:#2f6f9f;
  --sans:"IBM Plex Sans KR","Apple SD Gothic Neo",system-ui,sans-serif; --mono:"IBM Plex Mono",ui-monospace,Menlo,monospace; color-scheme:light; }
@media (prefers-color-scheme: dark) { :root { --bg:#151817; --surface:#1e2221; --fg:#e8ebe9; --muted:#9aa19e; --line:#2e3432; --accent:#9cbccf; --accent-soft:#24313a; --rain:#7fb6e0; color-scheme:dark; } }
* { box-sizing:border-box; }
body { margin:0; background:var(--bg); color:var(--fg); font-family:var(--sans); font-size:15px; line-height:1.6;
  padding-left:max(16px, env(safe-area-inset-left, 0px)); padding-right:max(16px, env(safe-area-inset-right, 0px)); padding-block:28px 48px; }
a { color:inherit; }
.wrap { max-width:980px; margin:0 auto; display:flex; flex-direction:column; gap:28px; }
header { display:flex; flex-direction:column; gap:6px; }
.eyebrow { font-size:12px; letter-spacing:.08em; color:var(--muted); }
h1 { font-size:clamp(26px,5vw,36px); line-height:1.2; margin:0; text-wrap:balance; }
h2 { font-size:15px; margin:0; color:var(--muted); font-weight:500; letter-spacing:.04em; }
.ribbon { display:flex; flex-wrap:wrap; gap:8px; }
.chip { display:inline-flex; gap:6px; align-items:baseline; padding:6px 12px; border-radius:999px; background:var(--surface); border:1px solid var(--line); font-size:13px; }
.chip b { font-family:var(--mono); font-weight:500; font-variant-numeric:tabular-nums; }
.chip.rain b { color:var(--rain); }
.chip.tpo { background:var(--accent-soft); border-color:transparent; color:var(--accent); font-weight:500; }
.note { margin:0; color:var(--muted); max-width:65ch; }
.outfit { display:grid; grid-template-columns:minmax(0,1fr) minmax(0,1fr); gap:24px; align-items:start; }
.outfit.main { grid-template-columns:minmax(0,1fr); background:var(--surface); border:1px solid var(--line); border-radius:16px; padding:20px; }
.outfit.sub { grid-template-columns:minmax(0,220px) minmax(0,1fr); padding:0 4px; }
figure { margin:0; }
.outfit img { width:100%; aspect-ratio:800/1300; object-fit:contain; border-radius:12px; background:#fff; display:block; }
.desc { display:flex; flex-direction:column; gap:12px; min-width:0; }
.otitle { display:flex; align-items:center; gap:10px; flex-wrap:wrap; }
h3 { margin:0; font-size:20px; line-height:1.3; }
.sub h3 { font-size:17px; }
.badge { font-size:12px; font-weight:700; padding:2px 10px; border-radius:999px; background:var(--accent); color:var(--bg); }
.badge.alt { background:transparent; color:var(--muted); border:1px solid var(--line); }
.why { margin:0; }
.reftab { width:100%; border-collapse:collapse; font-size:12px; margin:8px 0; }
.reftab th, .reftab td { border-top:1px solid #e5e1da; padding:4px 3px; text-align:left; vertical-align:top; }
.reftab th { color:#888; font-weight:500; }
.items { list-style:none; margin:0; padding:0; display:flex; flex-direction:column; }
.items li { display:grid; grid-template-columns:76px minmax(0,1fr); gap:12px; padding:10px 0; border-top:1px solid var(--line); }
.items li p { margin:2px 0 0; color:var(--muted); font-size:14px; }
.items li:has(.thumb) { grid-template-columns:56px minmax(0,1fr); align-items:start; }
.thumb { width:56px; height:56px; object-fit:contain; background:#fff; border-radius:8px; border:1px solid var(--line); display:block; }
.items li .part { display:block; padding-top:0; }
.items li strong { display:block; line-height:1.4; }
.sub .thumb { width:40px; height:40px; }
.sub .items li:has(.thumb) { grid-template-columns:40px minmax(0,1fr); }
.part, .when { font-size:12px; letter-spacing:.04em; color:var(--muted); padding-top:2px; }
.when { color:var(--accent); font-weight:500; }
.sub .items li p { display:none; }
.sub .items li { padding:6px 0; }
section { display:flex; flex-direction:column; gap:10px; }
.refs ul { margin:0; padding:0; list-style:none; display:flex; flex-wrap:wrap; gap:8px; }
.refs a { display:inline-block; padding:6px 12px; border:1px solid var(--line); border-radius:999px; text-decoration:none; font-size:13px; background:var(--surface); }
.refs a:hover, .refs a:focus-visible { border-color:var(--accent); color:var(--accent); }
.strip { display:grid; grid-template-columns:repeat(auto-fill,minmax(120px,1fr)); gap:12px; }
.strip a { text-decoration:none; }
.strip img { width:100%; aspect-ratio:800/1300; object-fit:contain; border-radius:10px; background:#fff; display:block; }
.strip span { display:block; font-size:12px; color:var(--muted); margin-top:6px; line-height:1.4; }
.navlink { display:inline-flex; align-items:center; gap:6px; padding:10px 16px; border-radius:999px; background:var(--surface); border:1px solid var(--line); text-decoration:none; font-weight:500; width:fit-content; }
.navlink:hover, .navlink:focus-visible { border-color:var(--accent); color:var(--accent); }
.switch { display:flex; align-items:center; gap:10px; flex-wrap:wrap; margin:0 0 12px; }
.switch button { font:inherit; font-size:15px; font-weight:700; padding:12px 20px; border-radius:999px; border:0; background:var(--fg); color:var(--bg); cursor:pointer; min-height:44px; }
.switch button.ghost { background:transparent; color:var(--fg); border:1px solid var(--line); font-weight:500; padding:12px 16px; }
.switch button:disabled { opacity:.35; cursor:default; }
.switch button:focus-visible { outline:2px solid var(--accent); outline-offset:2px; }
.switch .count { font-family:var(--mono); font-size:13px; color:var(--muted); font-variant-numeric:tabular-nums; }
.save { font:inherit; font-size:14px; font-weight:500; padding:10px 16px; min-height:44px; border-radius:999px; border:1px solid var(--line); background:var(--surface); color:var(--fg); cursor:pointer; margin-top:12px; }
.save:hover, .save:focus-visible { border-color:var(--accent); color:var(--accent); }
.save[aria-pressed="true"] { background:var(--accent-soft); border-color:var(--accent); color:var(--accent); }
.daynav { background:var(--fg); color:var(--bg); border-color:var(--fg); font-weight:700; }
.daynav[hidden] { display:none; }
.js .outfit[hidden] { display:none; }
.badge.auto { background:transparent; color:var(--accent); border:1px solid var(--accent); }
footer { font-size:12px; color:var(--muted); }
.flat { position:relative; container-type:inline-size; border-radius:12px; overflow:hidden; }
.flat .lookno { position:absolute; top:2.2%; left:0; right:0; text-align:center; font-family:Georgia,"Times New Roman",serif; letter-spacing:.32em; font-size:max(9px,3.1cqw); color:#2b2723; }
.flat .ftag { position:absolute; display:flex; flex-direction:column; align-items:center; text-align:center; font-size:max(8px,2.2cqw); line-height:1.25; color:#6b635a; font-family:Georgia,"Times New Roman",serif; pointer-events:none; }
.flat .ftag b { font-weight:600; letter-spacing:.12em; text-transform:uppercase; color:#2b2723; font-size:max(8px,2.1cqw); }
.look { display:grid; grid-template-columns:minmax(0,375fr) minmax(0,615fr); gap:10px; align-items:start; }  /* 캐릭터(375:1000)와 플랫레이(800:1300)가 같은 높이가 되는 비율 */
.avatar { background:#fff; border-radius:12px; overflow:hidden; display:flex; align-items:center; }
.avatar svg { width:100%; height:auto; display:block; }
.avatar .charimg { width:100%; height:auto; aspect-ratio:375/1000; object-fit:contain; display:block; border-radius:0; }
/* 룩북 보드: 왼쪽 캐릭터 크게, 오른쪽 세로 칸에 옷(종류 · 누끼 · 설명) */
.board { margin:0; container-type:inline-size; display:grid; grid-template-columns:minmax(0,57fr) minmax(0,43fr); grid-template-rows:auto 1fr;
  background:#ecebe8; color:#2b2926; border-radius:12px; overflow:hidden; padding:4cqw 3cqw 3cqw 4cqw; column-gap:1cqw; }
.board .bhead { grid-column:1/-1; display:flex; justify-content:space-between; align-items:flex-start; margin-bottom:-6cqw; position:relative; z-index:1; }
.board .lk { display:flex; flex-direction:column; gap:1.2cqw; }
.board .lkn { font-family:"Helvetica Neue",Arial,sans-serif; font-weight:300; font-size:7cqw; letter-spacing:.04em; line-height:1; }
.board .dash { width:5cqw; height:1px; background:#2b2926; }
.board .kw { font-family:"Helvetica Neue",Arial,sans-serif; font-size:max(8px,1.7cqw); letter-spacing:.22em; line-height:2; }
.board .sws { display:flex; gap:1.6cqw; }
.board .swatch { display:flex; flex-direction:column; align-items:center; background:#fff; padding:.8cqw .8cqw .5cqw; box-shadow:0 1px 4px rgba(0,0,0,.12); }
.board .swatch i { display:block; width:9cqw; height:8cqw; }
.board .swatch em { font-style:normal; font-weight:700; font-size:max(8px,1.7cqw); padding-top:.4cqw; }
.board .bchar { align-self:end; padding-top:5cqw; }
.outfit .board .bchar img, .board .bchar svg { width:100%; height:auto; aspect-ratio:375/1000; object-fit:contain; display:block; background:transparent; border-radius:0; mix-blend-mode:multiply; }
.board .bitems { list-style:none; margin:0; padding:14cqw 0 0; display:flex; flex-direction:column; justify-content:space-around; gap:2cqw; }
.board .bitems li { display:flex; flex-direction:column; align-items:center; text-align:center; gap:.8cqw; }
.board .bl { font-family:"Courier New",ui-monospace,monospace; font-weight:700; font-size:max(10px,2.6cqw); }
.outfit .board .bitems img { width:auto; max-width:30cqw; aspect-ratio:auto; object-fit:contain; background:transparent; border-radius:0; filter:drop-shadow(0 .6cqw .8cqw rgba(40,30,20,.18)); }
.board .bc { font-size:max(10px,1.9cqw); line-height:1.5; font-weight:500; max-width:38cqw; }
.board .bc small { display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; font-size:max(9px,1.7cqw); font-weight:400; color:#5f5a54; }
@media (max-width:680px) { .outfit, .outfit.main, .outfit.sub { grid-template-columns:minmax(0,1fr); } .outfit.main { padding:10px; } .sub figure { max-width:260px; } }
"""

JS = """
(function(){
  var cards=[].slice.call(document.querySelectorAll('#outfits .outfit')), n=cards.length, i=0;
  var next=document.getElementById('next'), prev=document.getElementById('prev'), count=document.getElementById('count');
  document.documentElement.classList.add('js');
  if(n<2){ next.hidden=true; prev.hidden=true; count.hidden=true; return; }
  function show(k){
    i=(k+n)%n;
    cards.forEach(function(c,j){ c.hidden = j!==i; });
    count.textContent=(i+1)+' / '+n; prev.disabled = i===0;
  }
  next.addEventListener('click', function(){ show(i+1); });
  prev.addEventListener('click', function(){ if(i>0){ show(i-1); } });
})();
"""

SAVE_JS = r"""
(function(){
  // 같은 옷 구성(아이템 id 집합)은 한 번만 저장된다: 이미 저장된 구성이면 버튼을 막는다(2026-12-24 사용자)
  var KEY='savedOutfits', SV=window.SERVER_FAVS||[];
  function sig(v){ return v.items.map(function(x){ return x.id; }).sort().join(','); }
  function store(a){ try{ localStorage.setItem(KEY, JSON.stringify(a)); return true; }catch(e){ return false; } }
  function load(){ var a; try{ a=JSON.parse(localStorage.getItem(KEY))||[]; }catch(e){ a=[]; }
    var seen={}, out=a.filter(function(x){ var s=sig(x); if(seen[s]||SV.indexOf(s)>=0) return false; seen[s]=1; return true; });
    if(out.length!==a.length) store(out); return out; }
  function state(v){ var a=load(), s=sig(v);
    if(a.some(function(x){ return x.id===v.id; })) return 'on';
    if(SV.indexOf(s)>=0 || a.some(function(x){ return sig(x)===s; })) return 'dup';
    return 'off'; }
  function paint(b,st){ b.disabled=(st==='dup'); b.setAttribute('aria-pressed', st==='on'?'true':'false');
    b.textContent = st==='on'?'저장됨 · 누르면 취소':st==='dup'?'이미 저장된 코디예요':'이 코디 저장'; }
  var btns=[].slice.call(document.querySelectorAll('button.save'));
  function repaint(){ btns.forEach(function(b){ paint(b, state(JSON.parse(b.getAttribute('data-fav')))); }); }
  btns.forEach(function(b){
    b.addEventListener('click', function(){
      var v=JSON.parse(b.getAttribute('data-fav')), st=state(v), a=load();
      if(st==='dup') return;
      if(st==='on'){ a=a.filter(function(x){ return x.id!==v.id; }); } else { v.saved=Date.now(); a.push(v); }
      if(store(a)) repaint(); else b.textContent='이 브라우저에서는 저장할 수 없어요';
    });
  });
  repaint();
})();
"""

DAY_LIST = []
DAY_JS = r"""
(function(){
  var n=new Date(), p=function(x){ return (x<10?'0':'')+x; };
  var today=n.getFullYear()+'-'+p(n.getMonth()+1)+'-'+p(n.getDate());
  var t=new Date(n.getTime()+864e5), tom=t.getFullYear()+'-'+p(t.getMonth()+1)+'-'+p(t.getDate());
  var root=IS_INDEX?'':'../', latest=(function(){var f=DAYS.filter(function(d){return d>today;});return f.length?f[f.length-1]:DAYS[0];})(), nav=document.getElementById('daynav');
  function url(d){ return d===latest ? root+'?day=next' : root+'archive/'+d+'.html'; }
  function label(d){ return (+d.slice(5,7))+'월 '+(+d.slice(8,10))+'일'; }
  var has=function(d){ return DAYS.indexOf(d)>=0; };
  // 첫 화면: 저녁 6시 전에는 오늘 코디를 먼저 보여준다.
  if(IS_INDEX && location.search.indexOf('day=next')<0 && PAGE_DATE>today && has(today) && n.getHours()<18){ location.replace(root+'archive/'+today+'.html'); return; }
  var other = PAGE_DATE===today && has(tom) ? [tom,'내일('+label(tom)+') 코디 보기 →'] :
              PAGE_DATE!==today && has(today) ? [today,'← 오늘('+label(today)+') 코디 보기'] : null;
  if(other){ nav.href=url(other[0]); nav.textContent=other[1]; nav.hidden=false; }
  var h=document.querySelector('h1');
  if(PAGE_DATE===today) h.textContent='오늘 · '+h.textContent; else if(PAGE_DATE===tom) h.textContent='내일 · '+h.textContent;
})();
"""


def img_key(o):
    """코디 구성이 바뀌면 달라지는 짧은 키: 사진을 다시 그릴지 판단하고, 브라우저 캐시도 피한다."""
    def sig(i):  # 옷 사진이 바뀌어도 다시 그리게 사진 파일 크기를 함께 넣는다
        f = ROOT / "closet" / "items" / f"{i}.jpg"
        return f"{i}:{f.stat().st_size if f.exists() else 0}"
    return hashlib.md5(",".join(sig(it["id"]) for it in o["items"]).encode()).hexdigest()[:8]


def outfit_block(d, o, idx, prefix):
    rows = ""
    for it in o["items"]:
        c = CLOSET[it["id"]]
        rows += (f'<li><img class="thumb" src="{prefix}items/{c["id"]}.jpg" alt="" loading="lazy"><div>'
                 f'<span class="part">{e(c.get("acloset_cat") or PART[c["cat"]])}</span><strong>{e(c["name"])}</strong>')
        rows += (f'<p>{e(it.get("note"))}</p>' if it.get("note") else "") + "</div></li>"
    badge = ('<span class="badge">추천</span>' if o.get("pick") else
             '<span class="badge auto">옷장 자동 조합</span>' if o.get("auto") else '<span class="badge alt">대안</span>')
    hidden = " hidden" if idx else ""
    fav = json.dumps({"id": f'{d["date"]}-{idx + 1}', "when": fmt_date(d["date"], d["weekday"]), "title": o["title"], "why": o["why"],
                      "img": f'img/{d["date"]}-{idx + 1}-{img_key(o)}.jpg', "char": f'img/char/{d["date"]}-{idx + 1}-{img_key(o)}.jpg',
                      "items": [{"id": it["id"], "name": CLOSET[it["id"]]["name"],
                                 "part": CLOSET[it["id"]].get("acloset_cat") or PART[CLOSET[it["id"]]["cat"]]} for it in o["items"]]},
                     ensure_ascii=False)
    cimg = DOCS / "img" / "char" / f'{d["date"]}-{idx + 1}-{img_key(o)}.jpg'
    char = (f'<img class="charimg" src="{prefix}img/char/{cimg.name}" alt="코디를 입은 캐릭터 일러스트" loading="lazy">' if cimg.exists()
            else avatar.svg([CLOSET[it["id"]] for it in o["items"]], f'd{d["date"].replace("-", "")}o{idx}'))
    return (f'<article class="outfit main" data-i="{idx}"{hidden}>{board(d, o, idx, prefix, char)}'
            f'<div class="desc"><div class="otitle">{badge}<h3>{e(o["title"])}</h3></div><p class="why">{e(o["why"])}</p>{ref_table(o)}'
            f'<ul class="items">{rows}</ul><button type="button" class="save" data-fav="{e(fav)}">이 코디 저장</button></div></article>')


def render(d, history, prefix):
    w = d["weather"]
    outfits = all_outfits(d)
    blocks = "".join(outfit_block(d, o, i, prefix) for i, o in enumerate(outfits))
    switch = (f'<div class="switch"><button type="button" class="ghost" id="prev" disabled>이전 코디</button>'
              f'<button type="button" id="next">다른 코디 추천</button>'
              f'<span class="count" id="count">1 / {len(outfits)}</span></div>')
    refs = ""
    if d.get("refs"):
        refs = '<section class="refs"><h2>참고한 스타일</h2><ul>' + "".join(
            f'<li><a href="{e(r["url"])}" target="_blank" rel="noopener">{e(r["label"])}</a></li>' for r in d["refs"]) + "</ul></section>"
    hist = ""
    if history:
        hist = '<section><h2>지난 코디</h2><div class="strip">' + "".join(
            f'<a href="{prefix}archive/{h["date"]}.html"><img src="{prefix}img/{h["date"]}-1-{img_key(all_outfits(h)[0])}.jpg?v={COLLAGE_V}" alt="" loading="lazy">'
            f'<span>{e(fmt_date(h["date"], h["weekday"]))}<br>{e(next((o for o in h["outfits"] if o.get("pick")), h["outfits"][0])["title"])}</span></a>'
            for h in history) + "</div></section>"
    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>내일의 코디</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+KR:wght@400;500;700&family=IBM+Plex+Mono:wght@500&display=swap">
<style>{CSS}</style></head><body><div class="wrap">
<header><span class="eyebrow">ACLOSET 옷장 기반 · 매일 저녁 8시 업데이트</span><h1>{e(fmt_date(d['date'], d['weekday']))} 코디</h1></header>
<a class="navlink daynav" id="daynav" hidden></a>
<a class="navlink" href="{prefix}style.html">내 스타일 리포트 · 트렌드 · 쇼핑 리스트 →</a>
<a class="navlink" href="{prefix}favorites.html">저장한 코디 →</a>
<a class="navlink" href="{prefix}shop.html">살 만한 옷 · 그 옷으로 만든 코디 →</a>
<div class="ribbon"><span class="chip">{e(w['place'])} · {e(w['summary'])}</span><span class="chip">기온 <b>{w['low']}° / {w['high']}°</b></span>
<span class="chip rain">강수확률 <b>{w['rain']}%</b></span><span class="chip tpo">{e(d['tpo']['label'])}</span></div>
<p class="note">{e(w.get('note'))} {e(d['tpo'].get('source'))}</p>
{switch}<div id="outfits">{blocks}</div>{refs}{hist}
<footer>사진은 Acloset에 등록한 내 옷이에요. 캐릭터는 옷의 종류·색·핏 정보로 그린 일러스트예요.</footer></div>
<script>var SERVER_FAVS={json.dumps(server_fav_sets())}, PAGE_DATE="{d['date']}", IS_INDEX={"true" if not prefix else "false"}, DAYS={json.dumps(DAY_LIST)};{DAY_JS}</script><script>{JS}</script><script>{SAVE_JS}</script></body></html>"""


NEUTRAL = {"black", "white", "gray", "lightgray", "charcoal", "ivory", "silver"}
COLOR_KO = {"black": "블랙", "white": "화이트", "charcoal": "차콜", "gray": "그레이", "lightgray": "라이트그레이", "ivory": "아이보리",
            "navy": "네이비", "brown": "브라운", "beige": "베이지", "lightblue": "라이트블루", "blue": "블루", "silver": "실버"}
STYLE_CSS = """
.bars { display:flex; flex-direction:column; gap:8px; }
.bar { display:grid; grid-template-columns:92px minmax(0,1fr) 44px; gap:10px; align-items:center; font-size:13px; }
.bar .track { height:12px; background:var(--line); border-radius:999px; overflow:hidden; }
.bar .fill { height:100%; background:var(--fg); border-radius:999px; }
.bar .fill.accent { background:var(--accent); }
.bar b { font-family:var(--mono); font-weight:500; text-align:right; font-variant-numeric:tabular-nums; }
.stats { display:grid; grid-template-columns:repeat(auto-fit,minmax(140px,1fr)); gap:12px; }
.stat { background:var(--surface); border:1px solid var(--line); border-radius:14px; padding:14px; }
.stat b { display:block; font-family:var(--mono); font-size:26px; font-weight:500; font-variant-numeric:tabular-nums; }
.stat span { font-size:13px; color:var(--muted); }
.card { background:var(--surface); border:1px solid var(--line); border-radius:16px; padding:18px; display:flex; flex-direction:column; gap:10px; }
.card h3 { font-size:17px; }
.card p { margin:0; }
.grid2 { display:grid; grid-template-columns:repeat(auto-fit,minmax(280px,1fr)); gap:14px; }
.tag { display:inline-block; font-size:12px; padding:2px 10px; border-radius:999px; background:var(--accent-soft); color:var(--accent); font-weight:500; }
.mine { font-size:14px; border-left:3px solid var(--accent); padding-left:10px; color:var(--fg); }
.src { font-size:12px; color:var(--muted); display:flex; flex-wrap:wrap; gap:6px; }
.src a { color:var(--muted); }
.thumbs { display:flex; flex-wrap:wrap; gap:8px; }
.thumbs figure { width:84px; margin:0; }
.thumbs img { width:84px; height:84px; object-fit:contain; background:#fff; border:1px solid var(--line); border-radius:10px; display:block; }
.thumbs figcaption { font-size:11px; color:var(--muted); line-height:1.35; margin-top:4px; }
ul.plain { margin:0; padding-left:18px; display:flex; flex-direction:column; gap:6px; }
.navlink { display:inline-flex; align-items:center; gap:6px; padding:10px 16px; border-radius:999px; background:var(--surface); border:1px solid var(--line); text-decoration:none; font-weight:500; width:fit-content; }
.navlink:hover, .navlink:focus-visible { border-color:var(--accent); color:var(--accent); }
"""


def bar_rows(rows, total, accent=lambda k: False):
    return '<div class="bars">' + "".join(
        f'<div class="bar"><span>{e(k)}</span><div class="track"><div class="fill{" accent" if accent(k) else ""}" style="width:{v / total * 100:.1f}%"></div></div><b>{v}</b></div>'
        for k, v in rows) + "</div>"


def thumb(i, prefix):
    c = CLOSET[i]
    return f'<figure><img src="{prefix}items/{i}.jpg" alt="" loading="lazy"><figcaption>{e(c["name"])}</figcaption></figure>'


def render_style(r):
    import collections
    items = list(CLOSET.values())
    n = len(items)
    neutral = sum(i["color"] in NEUTRAL for i in items)
    black = sum(i["color"] == "black" for i in items)
    cats = collections.Counter(PART[i["cat"]] for i in items).most_common()
    colors = collections.Counter(i["color"] for i in items)
    top_colors = [(COLOR_KO.get(k, k), v) for k, v in colors.most_common(8)]
    other = n - sum(v for _, v in colors.most_common(8))
    if other:
        top_colors.append(("기타 컬러", other))
    neutral_ko = {COLOR_KO[k] for k in NEUTRAL if k in COLOR_KO}
    tops = [i for i in items if i["cat"] == "top"]
    casual = sum(i["formal"] == 1 for i in tops)
    d = r["diagnosis"]
    stats = (f'<div class="stats"><div class="stat"><b>{n}</b><span>Acloset 옷 전체</span></div>'
             f'<div class="stat"><b>{neutral / n * 100:.0f}%</b><span>무채색 비율</span></div>'
             f'<div class="stat"><b>{black / n * 100:.0f}%</b><span>블랙 비율</span></div>'
             f'<div class="stat"><b>{casual}/{len(tops)}</b><span>캐주얼 상의</span></div></div>')
    flav = "".join(f'<div class="card"><span class="tag">{e(f["share"])}</span><h3>{e(f["name"])}</h3><p>{e(f["desc"])}</p></div>' for f in d["flavors"])
    diag = (f'<section><h2>내 옷장 분석</h2>{stats}<div class="grid2"><div class="card"><h3>종류</h3>{bar_rows(cats, n)}</div>'
            f'<div class="card"><h3>색</h3>{bar_rows(top_colors, n, lambda k: k not in neutral_ko)}</div></div></section>'
            f'<section><h2>내 스타일</h2><div class="card"><span class="tag">진단</span><h3>{e(d["label"])}</h3><p>{e(d["summary"])}</p></div>'
            f'<div class="grid2">{flav}</div><div class="grid2"><div class="card"><h3>강점</h3><ul class="plain">'
            + "".join(f"<li>{e(x)}</li>" for x in d["strengths"]) + '</ul></div><div class="card"><h3>아쉬운 점</h3><ul class="plain">'
            + "".join(f"<li>{e(x)}</li>" for x in d["gaps"]) + "</ul></div></div></section>")
    f = r["fit"]
    fit = (f'<section><h2>{e(f["title"])}</h2><p class="note">{e(f["caveat"])}</p><div class="grid2">'
           + "".join(f'<div class="card"><h3>{e(x["h"])}</h3><p>{e(x["p"])}</p></div>' for x in f["points"]) + "</div></section>")
    src = r["sources"]
    trends = ('<section><h2>2026 가을·겨울 트렌드</h2><div class="grid2">' + "".join(
        f'<div class="card"><h3>{e(t["name"])}</h3><p>{e(t["desc"])}</p><p class="mine">내 옷장으로: {e(t["mine"])}</p><div class="src">'
        + " · ".join(f'<a href="{e(src[k]["url"])}" target="_blank" rel="noopener">{e(src[k]["label"])}</a>' for k in t["src"]) + "</div></div>"
        for t in r["trends"]) + "</div></section>")
    looks = ""
    for k, l in enumerate(r["looks"], 1):
        rows = "".join(f'<li><img class="thumb" src="items/{i}.jpg" alt="" loading="lazy"><div><span class="part">{e(CLOSET[i].get("acloset_cat") or PART[CLOSET[i]["cat"]])}</span><strong>{e(CLOSET[i]["name"])}</strong></div></li>' for i in l["items"])
        looks += (f'<article class="outfit main"><figure><img src="img/style-{k}.jpg" alt="{e(l["title"])} 코디" loading="lazy"></figure>'
                  f'<div class="desc"><div class="otitle"><span class="badge">트렌드 코디</span><h3>{e(l["title"])}</h3></div><p class="why">{e(l["why"])}</p><ul class="items">{rows}</ul></div></article>')
    looks = f'<section><h2>내 옷으로 따라 하는 트렌드 코디</h2>{looks}</section>'
    mood = ('<section class="refs"><h2>참고 룩북·무드보드</h2><p class="note">런웨이·핀터레스트 사진은 저작권 때문에 직접 싣지 않고 링크로 모았어요.</p><ul>'
            + "".join(f'<li><a href="{e(m["url"])}" target="_blank" rel="noopener">{e(m["label"])}</a></li>' for m in r["moodboards"]) + "</ul></section>")
    buy = ('<section><h2>있으면 좋은 옷</h2><div class="grid2">' + "".join(
        f'<div class="card"><h3>{e(b["what"])}</h3><p>{e(b["why"])}</p>'
        + ('<div class="src">' + " · ".join(f'<a href="{e(x["url"])}" target="_blank" rel="noopener">{e(x["label"])}</a>' for x in b["brands"]) + "</div>" if b["brands"] else "")
        + "</div>" for b in r["buy"]) + "</div></section>")
    clean = ('<section><h2>정리해도 좋을 옷</h2><p class="note">버리라는 뜻은 아니에요. 지금 취향과 잘 안 맞거나 겹치는 옷이라 코디 추천에서 잘 안 쓰이는 후보예요.</p>'
             + "".join(f'<div class="card"><h3>{e(g["group"])}</h3><p>{e(g["why"])}</p><div class="thumbs">' + "".join(thumb(i, "") for i in g["items"]) + "</div></div>" for g in r["clean"])
             + "</section>")
    refs = ('<section class="refs"><h2>출처</h2><ul>' + "".join(
        f'<li><a href="{e(x["url"])}" target="_blank" rel="noopener">{e(x["label"])}</a></li>' for x in src) + "</ul></section>")
    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>내 스타일 리포트</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+KR:wght@400;500;700&family=IBM+Plex+Mono:wght@500&display=swap">
<style>{CSS}{STYLE_CSS}</style></head><body><div class="wrap">
<a class="navlink" href="./">← 내일의 코디</a>
<header><span class="eyebrow">ACLOSET 옷장 {n}벌 분석 · {e(r["updated"])} 기준</span><h1>내 스타일 리포트</h1></header>
{diag}{fit}{trends}{looks}{mood}{buy}{clean}{refs}
<footer>트렌드와 추천은 위 출처를 바탕으로 정리했어요. 제품 가격·재고는 각 사이트에서 확인하세요.</footer></div></body></html>"""


def build_style():
    f = ROOT / "style" / "report.json"
    if not f.exists():
        return
    r = json.loads(f.read_text(encoding="utf-8"))
    used = set()
    for k, l in enumerate(r["looks"], 1):
        compose(l["items"], DOCS / "img" / f"style-{k}.jpg")
        used |= set(l["items"])
    for g in r["clean"]:
        used |= set(g["items"])
    for i in used:
        dst = DOCS / "items" / f"{i}.jpg"
        if not dst.exists():
            dst.write_bytes((ITEMS / f"{i}.jpg").read_bytes())
    (DOCS / "style.html").write_text(render_style(r), encoding="utf-8")

SHOP_CSS = """
.wish { display:grid; grid-template-columns:minmax(0,200px) minmax(0,1fr); gap:20px; align-items:start; }
.wish .prod { width:100%; border-radius:12px; background:#ececec; display:block; }
.wish .price { font-weight:700; font-size:1.05rem; }
.wish .buy { display:inline-block; margin-top:6px; padding:8px 14px; border-radius:999px; background:var(--fg); color:var(--bg); text-decoration:none; font-weight:500; }
.wishlooks { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:16px; margin-top:16px; }
.wishlooks article { background:var(--surface); border:1px solid var(--line); border-radius:16px; padding:14px; display:flex; flex-direction:column; gap:10px; }
.wishlooks .flat img { width:100%; aspect-ratio:800/1300; display:block; }
.wishlooks ul.items li { grid-template-columns:40px 1fr; }
.wishlooks .thumb { width:40px; height:40px; }
.refh { margin:20px 0 8px; font-size:1rem; }
.igrefs { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:16px; align-items:start; }
.igrefs figure { margin:0; } .igrefs figcaption { font-size:.85rem; color:var(--muted); margin-top:4px; }
.igrefs .instagram-media { min-width:0 !important; width:100% !important; margin:0 !important; }
@media (max-width:680px) { .igrefs { grid-template-columns:minmax(0,1fr); } }
.newtag { display:inline-block; font-size:.7rem; padding:1px 6px; border-radius:999px; background:var(--accent-soft); color:var(--accent); margin-right:4px; }
@media (max-width:680px) { .wish { grid-template-columns:minmax(0,120px) minmax(0,1fr); gap:12px; } .wishlooks { grid-template-columns:minmax(0,1fr); } }
"""


def build_shop():
    """살 만한 옷(shop/wishlist.json)마다 상품 사진·링크와, 그 옷 + 내 옷장 옷으로 만든 코디 그림을 보여준다."""
    f = ROOT / "shop" / "wishlist.json"
    if not f.exists():
        return
    wl = json.loads(f.read_text(encoding="utf-8"))
    (DOCS / "shop").mkdir(parents=True, exist_ok=True)
    (DOCS / "items").mkdir(parents=True, exist_ok=True)
    for w in wl:
        src = ROOT / "shop" / "items" / f'{w["id"]}.jpg'
        CLOSET[w["id"]] = dict(w, formal=2, _img=src, _wish=True)
        (DOCS / "shop" / f'{w["id"]}.jpg').write_bytes(src.read_bytes())
    bad = [(w["id"], i) for w in wl for l in w["looks"] for i in l["items"]
           if CLOSET.get(i, {}).get("season") == "summer" and dt.date.today().month not in (5, 6, 7, 8, 9)]
    if bad:
        raise SystemExit(f"쇼핑 코디에 여름 전용 옷이 들어 있어요: {bad}")
    sections = ""
    for w in wl:
        looks = ""
        for n, l in enumerate(w["looks"], 1):
            img = DOCS / "img" / f'shop-{w["id"]}-{n}.jpg'
            compose(l["items"], img)
            rows = ""
            for i in l["items"]:
                c = CLOSET[i]
                if c.get("_wish"):
                    pic, tag = f'shop/{i}.jpg', '<span class="newtag">살 옷</span>'
                else:
                    dst = DOCS / "items" / f"{i}.jpg"
                    if not dst.exists():
                        dst.write_bytes((ITEMS / f"{i}.jpg").read_bytes())
                    pic, tag = f"items/{i}.jpg", ""
                rows += (f'<li><img class="thumb" src="{pic}" alt="" loading="lazy"><div><span class="part">{tag}'
                         f'{e(c.get("acloset_cat") or PART[c["cat"]])}</span><strong>{e(c["name"])}</strong></div></li>')
            looks += (f'<article><div class="flat"><img src="img/{img.name}?v={COLLAGE_V}" alt="{e(l["title"])}" loading="lazy">'
                      f'<span class="lookno">LOOK {n:02d}</span>{flat_labels(l["items"])}</div>'
                      f'<h3>{e(l["title"])}</h3><p class="why">{e(l["why"])}</p><ul class="items">{rows}</ul></article>')
        sections += (f'<section><div class="wish"><img class="prod" src="shop/{w["id"]}.jpg" alt="{e(w["name"])}">'
                     f'<div><span class="eyebrow">{e(w["brand"])} · {e(w["shop"])}</span><h2>{e(w["name"])}</h2>'
                     f'<p class="price">{e(w["price"])}</p><p>{e(w["why"])}</p>'
                     f'<a class="buy" href="{e(w["url"])}" target="_blank" rel="noopener">상품 페이지 열기 →</a></div></div>'
                     + (f'<h3 class="refh">참고 계정에서 이렇게 입었어요</h3><div class="igrefs">' + "".join(
                         f'<figure><blockquote class="instagram-media" data-instgrm-permalink="{e(r["url"])}" data-instgrm-version="14">'
                         f'<a href="{e(r["url"])}" target="_blank" rel="noopener">{e(r["label"])}</a></blockquote>'
                         f'<figcaption>{e(r["label"])}</figcaption></figure>' for r in w.get("refs", [])) + "</div>" if w.get("refs") else "")
                     + '<h3 class="refh">내 옷장 옷과 섞으면</h3>'
                     + f'<div class="wishlooks">{looks}</div></section>')
    page = f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>살 만한 옷</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+KR:wght@400;500;700&family=IBM+Plex+Mono:wght@500&display=swap">
<style>{CSS}{STYLE_CSS}{SHOP_CSS}</style></head><body><div class="wrap">
<a class="navlink" href="./">← 내일의 코디</a>
<header><span class="eyebrow">참고 계정·레퍼런스에 자주 나오는데 옷장에 없는 것</span><h1>살 만한 옷 · 그 옷으로 만든 코디</h1>
<p class="note">각 옷마다 지금 옷장 옷과 섞은 코디 두 벌을 같이 보여줘요. 가격은 각 사이트 표시 기준이고 사이즈·재고는 사이트에서 확인하세요.</p></header>
{sections}
<footer>상품 사진은 각 브랜드 공식몰·판매처 사진이고, 참고 룩은 인스타그램 공식 임베드로 원 게시물을 보여줘요.</footer></div>
<script async src="https://www.instagram.com/embed.js"></script></body></html>"""
    (DOCS / "shop.html").write_text(page, encoding="utf-8")


FAV_JS = r"""
(function(){
  var KEY='savedOutfits', box=document.getElementById('mine'), SV=window.SERVER_FAVS||[];
  function sig(v){ return v.items.map(function(x){ return x.id; }).sort().join(','); }
  // 같은 옷 구성이 두 번 저장됐거나 '따로 보관한 코디'와 같으면 하나만 남긴다(2026-12-24 사용자)
  function load(){ var a; try{ a=JSON.parse(localStorage.getItem(KEY))||[]; }catch(e){ a=[]; }
    var seen={}, out=a.filter(function(x){ var s=sig(x); if(seen[s]||SV.indexOf(s)>=0) return false; seen[s]=1; return true; });
    if(out.length!==a.length){ try{ localStorage.setItem(KEY, JSON.stringify(out)); }catch(e){} } return out; }
  function el(t,c,txt){ var n=document.createElement(t); if(c) n.className=c; if(txt!=null) n.textContent=txt; return n; }
  function draw(){
    var a=load().slice().reverse(); box.textContent='';
    if(!a.length){ box.appendChild(el('p','note','코디 화면에서 "이 코디 저장"을 누르면 여기에 모여요.')); return; }
    a.forEach(function(v){
      var art=el('article','outfit main'), fig=el('figure'), img=el('img'); img.alt=v.title+' 코디'; img.loading='lazy';
      // 캐릭터 그림 → 플랫레이 → 옷 사진 묶음 순서로 보여준다(옛 그림 파일이 없어져도 깨지지 않게)
      var key=v.items.map(function(x){return x.id;}).join(','), m=window.CHARMAP||{id:{},items:{}};
      var srcs=[v.char, m.items[key], (m.saved||{})[sig(v)], v.img].filter(Boolean);  // 저장할 때 보던 그림이 먼저(2026-12-25 사용자: 다시 그린 그림으로 바뀌어 있었음), 없으면 지금 그림. 날짜-번호로만 찾으면 다른 코디 그림이 나와서 뺌
      img.onerror=function(){ var s=srcs.shift(); if(s){ img.src=s; return; } img.remove(); var g=el('div','favgrid');
        v.items.forEach(function(it){ var t=el('img'); t.src='items/'+it.id+'.jpg'; t.alt=''; g.appendChild(t); }); fig.appendChild(g); };
      img.src=srcs.shift(); fig.appendChild(img);
      var d=el('div','desc'), t=el('div','otitle'); t.appendChild(el('span','badge','저장')); t.appendChild(el('h3',null,v.title)); d.appendChild(t);
      d.appendChild(el('p','note',v.when)); d.appendChild(el('p','why',v.why));
      var ul=el('ul','items');
      v.items.forEach(function(it){ var li=el('li'), th=el('img','thumb'); th.src='items/'+it.id+'.jpg'; th.alt=''; th.loading='lazy';
        var w=el('div'); w.appendChild(el('span','part',it.part)); w.appendChild(el('strong',null,it.name)); li.appendChild(th); li.appendChild(w); ul.appendChild(li); });
      d.appendChild(ul);
      var b=el('button','save','저장 취소'); b.type='button';
      b.addEventListener('click', function(){ try{ localStorage.setItem(KEY, JSON.stringify(load().filter(function(x){ return x.id!==v.id; }))); }catch(e){} draw(); });
      d.appendChild(b); art.appendChild(fig); art.appendChild(d); box.appendChild(art);
    });
  }
  // 따로 보관한 코디도 저장 취소: 이 브라우저에서 숨긴다(2026-12-28 사용자: 저장 취소 버튼이 없음)
  var HK='hiddenFavs', hid; try{ hid=JSON.parse(localStorage.getItem(HK))||[]; }catch(e){ hid=[]; }
  document.querySelectorAll('[data-fav]').forEach(function(a){ if(hid.indexOf(a.getAttribute('data-fav'))>=0) a.remove(); });
  document.querySelectorAll('[data-unfav]').forEach(function(b){ b.addEventListener('click', function(){
    var id=b.getAttribute('data-unfav'); hid.push(id); try{ localStorage.setItem(HK, JSON.stringify(hid)); }catch(e){}
    var a=b.closest('[data-fav]'); if(a) a.remove(); }); });
  fetch('charmap.json',{cache:'no-store'}).then(function(r){return r.json();}).then(function(m){window.CHARMAP=m;}).catch(function(){}).then(draw);
})();
"""


def server_fav_sets():
    """따로 보관한 코디(favorites.json)의 옷 구성(정렬한 id 목록) — 같은 구성은 버튼으로 다시 저장하지 못하게."""
    f = ROOT / "favorites.json"
    favs = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
    return sorted({",".join(sorted(it["id"] for it in v["items"])) for v in favs})


def write_charmap():
    """저장한 코디(브라우저 저장)가 지금 있는 캐릭터 그림을 찾게: 날짜-번호와 옷 구성 → 그림 경로."""
    by_id, by_items = {}, {}
    for f in sorted((ROOT / "days").glob("*/day.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        for i, o in enumerate(all_outfits(d)):
            exact = DOCS / "img" / "char" / f'{d["date"]}-{i + 1}-{img_key(o)}.jpg'
            cands = [exact] if exact.exists() else sorted((DOCS / "img" / "char").glob(f'{d["date"]}-{i + 1}-*.jpg'), key=lambda x: x.stat().st_mtime)[-1:]
            if cands:
                rel = f"img/char/{cands[0].name}"
                by_id[f'{d["date"]}-{i + 1}'] = rel
                if exact.exists():
                    by_items[",".join(it["id"] for it in o["items"])] = rel
    # 옷 구성(정렬한 id)으로도 찾게: 저장한 코디만 따로 그린 그림(fav-*.jpg)과 순서만 다른 같은 구성
    saved = {}
    for k, rel in by_items.items():
        saved.setdefault(",".join(sorted(k.split(","))), rel)
    (DOCS / "charmap.json").write_text(json.dumps({"id": by_id, "items": by_items, "saved": saved}, ensure_ascii=False), encoding="utf-8")


def build_favorites():
    write_charmap()
    f = ROOT / "favorites.json"
    favs = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
    seen, uniq = set(), []
    for v in favs:  # 같은 옷 구성은 처음 저장한 것만
        k = ",".join(sorted(it["id"] for it in v["items"]))
        if k not in seen:
            seen.add(k)
            uniq.append(v)
    favs = uniq
    (DOCS / "fav").mkdir(parents=True, exist_ok=True)
    (DOCS / "items").mkdir(parents=True, exist_ok=True)
    cards = ""
    for v in reversed(favs):
        img = DOCS / "fav" / f"{v['id']}.jpg"
        # 저장한 코디는 캐릭터 그림을 우선 쓴다(같은 구성 키의 그림이 있으면 복사, 플랫레이를 덮어씀)
        chars = sorted((DOCS / "img" / "char").glob(f"*-{img_key(v)}.jpg"))
        if chars and (not img.exists() or img.stat().st_size != chars[0].stat().st_size) and not (DOCS / "fav" / f"{v['id']}.keep").exists():
            img.write_bytes(chars[0].read_bytes())
        if not img.exists():
            compose([it["id"] for it in v["items"]], img)
        rows = ""
        for it in v["items"]:
            c = CLOSET[it["id"]]
            dst = DOCS / "items" / f"{c['id']}.jpg"
            if not dst.exists():
                dst.write_bytes((ITEMS / f"{c['id']}.jpg").read_bytes())
            rows += (f'<li><img class="thumb" src="items/{c["id"]}.jpg" alt="" loading="lazy"><div>'
                     f'<span class="part">{e(c.get("acloset_cat") or PART[c["cat"]])}</span><strong>{e(c["name"])}</strong></div></li>')
        cards += (f'<article class="outfit main" data-fav="{e(v["id"])}"><figure><img src="fav/{v["id"]}.jpg" alt="{e(v["title"])} 코디" loading="lazy"></figure>'
                  f'<div class="desc"><div class="otitle"><span class="badge">저장</span><h3>{e(v["title"])}</h3></div>'
                  f'<p class="note">{e(fmt_date(v["date"], v["weekday"]))} · {e(v.get("weather"))} · {e(v.get("tpo"))}</p>'
                  f'<p class="why">{e(v["why"])}</p><ul class="items">{rows}</ul>'
                  f'<button class="save" type="button" data-unfav="{e(v["id"])}">저장 취소</button></div></article>')
    if not cards:
        cards = '<p class="note">아직 저장한 코디가 없어요.</p>'
    (DOCS / "favorites.html").write_text(f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>저장한 코디</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+KR:wght@400;500;700&family=IBM+Plex+Mono:wght@500&display=swap">
<style>{CSS}.favgrid{{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;padding:12px;background:#f1efeb}}.favgrid img{{width:100%;aspect-ratio:1;object-fit:contain;background:#fff;border-radius:8px}}</style></head><body><div class="wrap">
<header><span class="eyebrow">마음에 들어서 저장한 코디</span><h1>저장한 코디</h1></header>
<a class="navlink" href="./">← 내일의 코디</a>
<section><h2>버튼으로 저장한 코디</h2><p class="note">이 기기의 이 브라우저에만 저장돼요.</p><div id="mine"></div></section>
<section><h2>따로 보관한 코디</h2><div id="outfits">{cards}</div></section>
<footer>사진은 Acloset에 등록한 내 옷이에요.</footer></div><script>var SERVER_FAVS={json.dumps(server_fav_sets())};{FAV_JS}</script></body></html>""", encoding="utf-8")


def ref_table(o):
    """레퍼런스 대조표: 원본 옷 → 내 옷, 같음/바꿈을 카드에 그대로 보여 준다."""
    r = o.get("ref")
    if not r:
        return ""
    rows = "".join(
        f'<tr><td>{e(x.get("part"))}</td><td>{e(x.get("ref"))}</td>'
        f'<td>{e(CLOSET[x["mine"]]["name"]) if x.get("mine") in CLOSET else "—"}</td>'
        f'<td><b>{e(x.get("status"))}</b>{(" · " + e(x["why"])) if x.get("why") else ""}</td></tr>'
        for x in r.get("map", []))
    return (f'<p class="note">원본: {e(r.get("src"))}</p><table class="reftab"><tr><th>부위</th><th>원본</th><th>내 옷</th><th>대조</th></tr>{rows}</table>')


REF_CHECK_FROM = "2026-12-19"
REF_STATUS = {"같음", "바꿈", "없음", "확인 못 함"}


def check_refs(days):
    """근거 검사: 2026-12-19 이후 코디가 '레퍼런스'를 말하면 원본 출처(ref.src)와 옷별 대조표(ref.map)가 있어야 한다.
    아우터·상의·하의·신발 칸이 모두 있고, '바꿈'은 이유가 있어야 한다. 없으면 빌드를 멈춘다(근거 없는 출처 금지)."""
    bad = []
    for d in days:
        if d["date"] < REF_CHECK_FROM:
            continue
        for i, o in enumerate(d.get("outfits", [])):
            if "레퍼런스" not in (o.get("why") or "") and "ref" not in o:
                continue
            r, tag = o.get("ref") or {}, f'{d["date"]} #{i + 1} {o.get("title", "")[:30]}'
            m = r.get("map") or []
            parts = {x.get("part") for x in m}
            if not r.get("src"):
                bad.append(f"{tag}: ref.src(원본 출처) 없음")
            for need in ("상의", "하의", "신발") + (("아우터",) if any(it["id"].startswith("outer") for it in o["items"]) else ()):
                if need not in parts:
                    bad.append(f"{tag}: 대조표에 {need} 없음")
            for x in m:
                if x.get("status") not in REF_STATUS:
                    bad.append(f'{tag}: {x.get("part")} 상태값 "{x.get("status")}"')
                if x.get("status") == "바꿈" and not x.get("why"):
                    bad.append(f'{tag}: {x.get("part")} 바꾼 이유 없음')
    if bad:
        raise SystemExit("근거 검사 실패:\n" + "\n".join(bad))


def build():
    days = load_days()
    if not days:
        raise SystemExit("no days")
    check_refs(days)
    import rules; rules.check_days(days)  # 꼭 지킬 규칙: 일정·자리·나이대·레퍼런스·겹쳐 입기(어기면 빌드 중단)
    (DOCS / "archive").mkdir(parents=True, exist_ok=True)
    mf = DOCS / "img" / "manifest.json"
    manifest = json.loads(mf.read_text(encoding="utf-8")) if mf.exists() else {}
    for d in days[:30]:
        for i, o in enumerate(all_outfits(d)):
            # 파일 이름에 구성 키를 넣는다: 휴대폰에 남은 옛 페이지가 새 사진을 불러와 제목·그림과 어긋나는 일을 막는다
            key = img_key(o)
            p = DOCS / "img" / f"{d['date']}-{i + 1}-{key}.jpg"
            if True:  # 레이아웃을 바꿔도 예전 날짜까지 새 배치로 다시 그린다(키 = 파일 이름은 그대로)
                compose([it["id"] for it in o["items"]], p)
            manifest[f"{d['date']}-{i + 1}.jpg"] = key
    mf.write_text(json.dumps(manifest, indent=0, sort_keys=True), encoding="utf-8")
    (DOCS / "items").mkdir(parents=True, exist_ok=True)
    for d in days[:30]:
        for o in all_outfits(d):
            for it in o["items"]:
                src, dst = ITEMS / f"{it['id']}.jpg", DOCS / "items" / f"{it['id']}.jpg"
                if not dst.exists():
                    dst.write_bytes(src.read_bytes())
    DAY_LIST[:] = [d["date"] for d in days[:30]]
    for i, d in enumerate(days[:30]):
        (DOCS / "archive" / f"{d['date']}.html").write_text(render(d, [], "../"), encoding="utf-8")
    # 첫 화면: 오늘(KST) 이후 가장 가까운 날(내일 코디). 더 먼 날짜를 미리 넣어도 첫 화면이 밀리지 않게 한다.
    import datetime as _dt
    _today = (_dt.datetime.utcnow() + _dt.timedelta(hours=9)).strftime("%Y-%m-%d")
    _future = [d for d in days if d["date"] > _today]
    _front = _future[-1] if _future else days[0]
    # 18시 전에는 오늘 코디가 첫 화면(2026-12-29 사용자: 아침에 내일 코디가 떠서 "오늘 거 없다"고 봄)
    _now_h = (_dt.datetime.utcnow() + _dt.timedelta(hours=9)).hour
    _todays = [d for d in days if d["date"] == _today]
    if _todays and _now_h < 18:
        _front = _todays[0]
    (DOCS / "index.html").write_text(render(_front, [d for d in days if d is not _front][:12], ""), encoding="utf-8")
    build_style()
    build_favorites()
    build_shop()
    (DOCS / ".nojekyll").write_text("")
    print("built", days[0]["date"])


if __name__ == "__main__":
    build()
