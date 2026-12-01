#!/usr/bin/env python3
"""코디를 입은 내 캐릭터(전신 일러스트)를 SVG로 그린다.

closet.json의 옷 정보(종류·색·이름·설명)를 읽어 겉옷/상의/바지/신발/가방을 레이어로 겹친다.
선은 진한 갈색 잉크, 면은 플랫 컬러 + 한 단계 그림자로 웹툰 일러스트 느낌을 낸다.
"""
import colorsys, re

INK = "#2b2522"
SKIN, SKIN_SH = "#f2d5bf", "#e3b89c"
HAIR = "#26211f"
CX = 160  # 좌우 대칭 기준선

COL = {"black": "#232326", "white": "#f4f3ef", "gray": "#8f908e", "lightgray": "#cacbc8", "charcoal": "#424347",
       "ivory": "#ede7d8", "cream": "#ebe1ca", "beige": "#d6c6a8", "brown": "#7a5640", "darkbrown": "#4d3a2e",
       "camel": "#b98a5a", "taupe": "#8c7f72", "navy": "#283149", "khaki": "#9b9070", "olive": "#6c6a47",
       "darkgreen": "#33493c", "greengray": "#6f786f", "bluegray": "#6d7c8b", "lightblue": "#aac2da",
       "blue": "#56729c", "skyblue": "#93bfe0", "indigo": "#2f3c5b", "silver": "#c3c5c4", "red": "#a63a34"}
WORDS = [("오트밀", "#cdc1ad"), ("실버그레이", "#b8bab7"), ("그레이브라운", "#57483d"), ("딥그린", "#4c5a51"),
         ("멜란지", None), ("워시드 블랙", "#3a3a3d"), ("물 빠진 블랙", "#3a3a3d")]


# ---------- 작은 도구들 ----------
def hexrgb(h):
    h = h.lstrip("#")
    return [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]


def shade(h, k):
    """k<1 어둡게, k>1 밝게 (명도만 조절)."""
    r, g, b = hexrgb(h)
    hh, l, s = colorsys.rgb_to_hls(r, g, b)
    l = min(0.97, l * k) if k < 1 else min(0.97, l + (1 - l) * (k - 1))
    r, g, b = colorsys.hls_to_rgb(hh, l, s)
    return "#%02x%02x%02x" % tuple(round(v * 255) for v in (r, g, b))


def lum(h):
    r, g, b = hexrgb(h)
    return 0.3 * r + 0.59 * g + 0.11 * b


def mirror(d):
    """경로를 좌우 반전한다. 대문자(절대좌표)는 x→2·CX−x, 소문자(상대좌표)는 x→−x."""
    out, cmd = [], "M"
    for tok in re.findall(r"[A-Za-z]|-?\d+(?:\.\d+)?,-?\d+(?:\.\d+)?|-?\d+(?:\.\d+)?", d):
        if tok.isalpha():
            cmd = tok
            out.append(tok)
        elif "," in tok:
            x, y = tok.split(",")
            x = 2 * CX - float(x) if cmd.isupper() else -float(x)
            out.append(f"{x:g},{y}")
        else:
            out.append(tok)
    return " ".join(out)


def det(c, k=.6):
    """옷 위 주름·디테일 선 색: 밝은 옷은 진하게, 어두운 옷은 밝게."""
    return shade(c, k) if lum(c) > .28 else shade(c, 2.1)


def P(d, fill, sw=2.2, extra=""):
    return f'<path d="{d}" fill="{fill}" stroke="{INK}" stroke-width="{sw}" stroke-linejoin="round" stroke-linecap="round" {extra}/>'


def L(d, color=INK, sw=1.5, op=1.0):
    return f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round" opacity="{op}"/>'


def both(d, fill, **k):
    return P(d, fill, **k) + P(mirror(d), fill, **k)


def both_l(d, *a, **k):
    return L(d, *a, **k) + L(mirror(d), *a, **k)


def color_of(it):
    txt = it.get("name", "") + " " + it.get("desc", "")
    if it.get("hex"):
        return it["hex"]
    for w, h in WORDS:
        if w in txt and h:
            return h
    return COL.get(it.get("color"), "#8f908e")


def pattern_of(it):
    t = it.get("name", "") + " " + it.get("desc", "")
    for k, v in (("핀스트라이프", "pin"), ("글렌체크", "check"), ("깅엄", "check"), ("체크", "check"), ("헤링본", "herring"),
                 ("퀼팅", "quilt"), ("노르딕", "nordic"), ("스트라이프", "stripe"), ("케이블", "cable"), ("링거", "ringer")):
        if k in t:
            return v
    if any(k in t for k in ("그래픽", "로고", "레터링", "NYC")):
        return "graphic"
    return None


class Pen:
    """한 장의 SVG. defs(패턴·클립)는 uid로 구분해 한 페이지에 여러 장 넣어도 겹치지 않게 한다."""

    def __init__(self, uid):
        self.uid, self.defs, self.out = uid, [], []

    def pat(self, kind, base, vertical=True):
        pid = f"{self.uid}-{kind}-{len(self.defs)}"
        ln = "#ffffff" if lum(base) < 0.45 else "#000000"
        op = 0.28 if lum(base) < 0.45 else 0.16
        if kind == "pin":
            body = f'<line x1="4" y1="0" x2="4" y2="9" stroke="{ln}" stroke-opacity="{op + .1}" stroke-width=".8"/>'
            w, h = 9, 9
        elif kind == "stripe":
            body = (f'<rect x="0" y="0" width="{"3" if vertical else "10"}" height="{"10" if vertical else "3"}" fill="{ln}" fill-opacity="{op}"/>')
            w, h = (7, 10) if vertical else (10, 9)
        elif kind == "check":
            body = (f'<rect width="14" height="5" fill="{ln}" fill-opacity="{op * .8}"/><rect width="5" height="14" fill="{ln}" fill-opacity="{op * .8}"/>'
                    f'<line x1="0" y1="10" x2="14" y2="10" stroke="{ln}" stroke-opacity="{op}" stroke-width=".7"/>')
            w, h = 14, 14
        elif kind == "herring":
            body = f'<path d="M0,0 L4,4 L0,8 M4,0 L8,4 L4,8" fill="none" stroke="{ln}" stroke-opacity="{op}" stroke-width=".7"/>'
            w, h = 8, 8
        elif kind == "quilt":
            body = f'<path d="M0,10 L10,0 L20,10 L10,20Z" fill="none" stroke="{ln}" stroke-opacity="{op + .1}" stroke-width="1"/>'
            w, h = 20, 20
        elif kind == "rib":
            body = f'<line x1="2" y1="0" x2="2" y2="6" stroke="{ln}" stroke-opacity="{op * .8}" stroke-width="1"/>'
            w, h = 5, 6
        elif kind == "nordic":
            body = (f'<path d="M3,6 L6,3 L9,6 L6,9Z" fill="{ln}" fill-opacity="{op + .1}"/>'
                    f'<circle cx="0" cy="0" r="1.2" fill="{ln}" fill-opacity="{op + .1}"/>')
            w, h = 12, 12
        else:
            return None
        self.defs.append(f'<pattern id="{pid}" width="{w}" height="{h}" patternUnits="userSpaceOnUse">{body}</pattern>')
        return pid

    def clip(self, d):
        cid = f"{self.uid}-c{len(self.defs)}"
        self.defs.append(f'<clipPath id="{cid}"><path d="{d}"/></clipPath>')
        return cid

    def cloth(self, d, base, pattern=None, vertical=True, sw=2.2):
        """옷 면: 바탕색 → (무늬) → 테두리."""
        s = f'<path d="{d}" fill="{base}"/>'
        if pattern:
            pid = self.pat(pattern, base, vertical)
            if pid:
                s += f'<path d="{d}" fill="url(#{pid})"/>'
        s += f'<path d="{d}" fill="none" stroke="{INK}" stroke-width="{sw}" stroke-linejoin="round"/>'
        self.out.append(s)

    def shadow(self, clip_d, d, op=0.14, color="#000"):
        cid = self.clip(clip_d)
        self.out.append(f'<g clip-path="url(#{cid})"><path d="{d}" fill="{color}" opacity="{op}"/></g>')

    def add(self, *s):
        self.out.extend(s)


# ---------- 옷 분류 ----------
def top_spec(it):
    t = it["name"] + " " + it.get("desc", "")
    sub = it["sub"]
    neck = ("mock" if "모크넥" in t else "v" if "브이넥" in t else "halfzip" if "하프집" in t else
            "polo" if (sub == "polo" or "폴로" in t) else "shirt" if sub == "shirt" else "hood" if sub == "hoodie" else
            "henley" if "헨리" in t else "crew")
    short = it.get("sleeve") == "s" or "반팔" in t
    hem = {"shirt": 356, "tee": 338, "longsleeve": 340, "tank": 338}.get(sub, 346)
    return dict(neck=neck, short=short, hem=hem, sub=sub, rib=sub in ("knit", "sweat", "hoodie"),
                pattern=pattern_of(it), color=color_of(it), knit=sub == "knit")


def outer_spec(it):
    t = it["name"] + " " + it.get("desc", "")
    sub = it["sub"]
    kind = sub
    if sub == "jacket":
        kind = ("leather" if any(k in t for k in ("레더", "스웨이드", "라이더", "무스탕")) else
                "blouson" if any(k in t for k in ("블루종", "봄버", "스윙탑", "트러커", "트랙", "해링턴", "라이너")) else "shirtjk")
        if "무스탕" in t:
            kind = "shearling"
        if "노카라" in t:
            kind = "nocollar"
    if sub == "parka" and "롱" in t:
        kind = "longpad"
    hem = {"coat": 512, "longpad": 562, "parka": 432, "blazer": 376, "shirtjk": 368, "leather": 352, "shearling": 356,
           "blouson": 334, "puffer": 334, "cardigan": 368, "knitzip": 352, "hoodiezip": 352, "windbreaker": 356,
           "vest": 352, "nocollar": 362}.get(kind, 360)
    if kind == "coat" and "싱글" not in t and "롱" not in t and "발마칸" not in t and "더블" not in t:
        hem = 470
    return dict(kind=kind, hem=hem, color=color_of(it), pattern=pattern_of(it), closed=bool(it.get("no_inner")),
                hood=kind in ("parka", "longpad", "hoodiezip", "windbreaker") or "후드" in t,
                sheen="레더" in t and "스웨이드" not in t)


def bottom_spec(it):
    t = it["name"] + " " + it.get("desc", "")
    fit = ("tapered" if "테이퍼드" in t else "straight" if any(k in t for k in ("스트레이트", "커브드", "와이드 아님", "치노 슬랙스")) else "wide")
    if it["sub"] == "slacks" and fit == "wide" and not any(k in t for k in ("와이드", "투턱", "벌룬")):
        fit = "straight"
    return dict(fit=fit, short=it["sub"] == "shorts", denim=it["sub"] == "denim", slacks=it["sub"] == "slacks",
                tuck="투턱" in t, color=color_of(it), pattern=pattern_of(it), nylon="나일론" in t)


def shoe_spec(it):
    t = it["name"] + " " + it.get("desc", "")
    kind = it["sub"]
    if kind == "sneaker" and any(k in t for k in ("청키", "러닝")):
        kind = "chunky"
    if kind == "sneaker" and "슬립온" in t:
        kind = "slipon"
    return dict(kind=kind, color=color_of(it), suede="스웨이드" in t)


# ---------- 부위별 그리기 ----------
def draw_shoes(pen, s, lc, rc):
    c, k = s["color"], s["kind"]
    sole = "#efeeea" if k in ("chunky", "sneaker", "sport", "slipon") else shade(c, .55) if lum(c) > .3 else "#1a1a1c"
    if k in ("chunky",):
        up = "M-44,0 C-46,-22 -30,-34 -6,-34 C18,-34 38,-24 46,-6 L46,0Z"
        so = "M-48,-2 L50,-2 C54,8 50,20 40,22 L-40,22 C-50,20 -52,8 -48,-2Z"
        det = [L("M-30,-24 C-14,-30 10,-30 28,-18", shade(c, 1.35), 2.4), L("M-34,-12 L34,-14", shade(c, .75), 1.2),
               L("M-20,-30 L-8,-14 M-6,-32 L6,-14 M8,-30 L18,-14", INK, 1.2, .7), L("M-46,8 L48,8 M-44,15 L44,15", "#b9b8b2", 1.1)]
    elif k in ("sneaker", "sport", "slipon"):
        up = "M-38,0 C-40,-18 -26,-26 -4,-26 C18,-26 34,-18 40,-4 L40,0Z"
        so = "M-41,-1 L43,-1 C45,6 42,11 36,12 L-35,12 C-42,11 -44,6 -41,-1Z"
        det = [L("M-18,-24 L-10,-10 M-6,-25 L2,-10 M6,-24 L12,-11", INK, 1.2, .6)] if k != "slipon" else [L("M-24,-20 C-8,-24 10,-22 24,-14", shade(c, .7), 1.3)]
        if s["suede"]:
            det.append(L("M-30,-6 L36,-6", shade(c, .8), 1))
    elif k == "boots":
        up = "M-34,0 C-36,-18 -24,-26 -2,-26 C20,-26 34,-14 40,0Z"
        so = "M-36,-1 L42,-1 C44,5 42,8 36,9 L-32,9 C-38,8 -38,4 -36,-1Z"
        det = [L("M-20,-18 C-6,-22 10,-20 22,-12", shade(c, 1.6), 1.6, .7)]
    else:  # loafer, derby, oxford, sandal
        up = "M-34,0 C-36,-16 -22,-22 0,-22 C22,-22 36,-12 42,0Z"
        so = "M-36,-1 L44,-1 C45,4 43,6 38,7 L-32,7 C-37,6 -38,3 -36,-1Z"
        det = [L("M-20,-16 C-6,-20 12,-18 26,-10", shade(c, 1.6), 1.6, .6)]
        if k == "loafer":
            det.append(L("M-12,-14 L18,-12", INK, 1.3, .8))
        elif k in ("derby", "oxford"):
            det.append(L("M-8,-20 L-2,-10 M2,-20 L8,-10", INK, 1.2, .8))
    for cx, flip in ((lc, -1), (rc, 1)):
        g = f'<g transform="translate({cx},{622}) scale({flip * 1.12},1.12) rotate(6)">'
        g += P(up, c, 2) + P(so, sole, 2) + "".join(det) + "</g>"
        pen.add(g)


PANT_HEM = {"wide": (68, 152), "straight": (82, 151), "tapered": (98, 150)}


def draw_pants(pen, b, lift=0):
    lo, li = PANT_HEM[b["fit"]]
    hy = 470 if b["short"] else (596 if b["fit"] != "tapered" else 588) - lift
    if b["short"]:
        lo, li = 84, 150
    ro, ri = 2 * CX - lo, 2 * CX - li
    d = (f"M94,298 L226,298 C234,330 238,362 240,400 L{ro},{hy} Q{(ro + ri) / 2:g},{hy + 6} {ri},{hy} L164,396 Q160,388 156,396 "
         f"L{li},{hy} Q{(lo + li) / 2:g},{hy + 6} {lo},{hy} L80,400 C82,362 86,330 94,298Z")
    c = b["color"]
    pen.cloth(d, c, b["pattern"])
    if b["denim"]:  # 허벅지 워싱
        pen.shadow(d, "M100,380 C110,360 140,370 146,420 C146,470 120,480 104,450Z M220,380 C210,360 180,370 174,420 C174,470 200,480 216,450Z",
                   op=0.16 if lum(c) < .5 else .12, color="#fff")
    # 안쪽 다리·무릎 아래 그림자
    pen.shadow(d, f"M156,396 L{li},{hy + 8} L{li - 22},{hy + 8} L148,404Z M164,396 L{ri},{hy + 8} L{ri + 22},{hy + 8} L172,404Z", op=.16)
    pen.shadow(d, f"M{ro - 26},{hy + 8} L{ro},{hy + 8} L240,400 L232,400Z", op=.12)
    if b["slacks"] or b["tuck"]:
        mid_l, mid_r = (lo + li) / 2, (ro + ri) / 2
        pen.add(L(f"M120,350 L{mid_l:g},{hy - 2}", shade(c, 1.35) if lum(c) < .5 else shade(c, .8), 1.4, .9),
                L(f"M200,350 L{mid_r:g},{hy - 2}", shade(c, 1.35) if lum(c) < .5 else shade(c, .8), 1.4, .9))
    if b["denim"]:
        st = "#c9a36a" if lum(c) > .2 else "#6b6b6b"
        pen.add(L(f"M{lo + 3},{hy - 8} Q{(lo + li) / 2:g},{hy - 2} {li - 3},{hy - 8}", st, 1, .8),
                L(f"M{ro - 3},{hy - 8} Q{(ro + ri) / 2:g},{hy - 2} {ri + 3},{hy - 8}", st, 1, .8))
    if not b["short"]:  # 밑단 주름(브레이크)과 무릎 주름
        k = shade(c, .6) if lum(c) > .25 else shade(c, 1.8)
        pen.add(L(f"M{lo + 10},{hy - 26} q10,8 22,4", k, 1.4, .8), L(f"M{ro - 10},{hy - 30} q-10,8 -22,4", k, 1.4, .8),
                L(f"M{lo + 18},{hy - 10} q8,-6 18,-2", k, 1.2, .7), L(f"M{ro - 16},{hy - 12} q-8,-6 -18,-2", k, 1.2, .7),
                L("M108,480 q10,6 20,2", k, 1.2, .6), L("M212,486 q-10,6 -20,2", k, 1.2, .6))
    if b["nylon"]:
        pen.add(L("M104,420 q6,30 2,60 M216,420 q-6,30 -2,60", "#fff", 2, .25))
    if b["short"]:  # 반바지면 종아리
        pen.add(both("M92,470 L98,596 L130,596 L146,470Z", SKIN, sw=2))
    return lo, li, ro, ri, hy


SLEEVE_L = "M84,138 C70,148 62,196 60,250 L54,340 L84,344 L92,256 C96,214 100,190 104,180Z"
SLEEVE_S = "M84,138 C70,148 64,188 62,224 L94,228 L102,180Z"
ARM_SKIN = "M63,222 L57,340 L84,344 L93,226Z"


def torso(hem):
    return f"M82,136 Q112,120 146,116 L174,116 Q208,120 238,136 C241,200 240,262 238,{hem} Q160,{hem + 7} 82,{hem} C80,262 79,200 82,136Z"


def draw_top(pen, tp, sleeves=True):
    c, hem = tp["color"], tp["hem"]
    if sleeves:
        if tp["short"]:
            pen.add(both(ARM_SKIN, SKIN, sw=2))
            pen.add(both(SLEEVE_S, c))
        else:
            for d in (SLEEVE_L, mirror(SLEEVE_L)):
                pen.cloth(d, c, tp["pattern"] if tp["pattern"] in ("check", "stripe", "pin") else None, vertical=tp["sub"] == "shirt")
            if tp["rib"]:
                pen.add(both_l("M56,330 L84,334", INK, 1.4, .7))
            if tp["sub"] == "shirt":
                pen.add(both_l("M56,328 L85,333", INK, 1.3, .7))
    d = torso(hem)
    pt = tp["pattern"]
    pen.cloth(d, c, pt if pt in ("check", "stripe", "pin") else None, vertical=tp["sub"] == "shirt")
    if pt == "ringer":
        pen.add(L("M142,120 Q160,134 178,120", shade(c, .35), 4))
    if pt == "graphic":
        pen.add(f'<rect x="138" y="170" width="44" height="30" rx="3" fill="{shade(c, .55) if lum(c) > .5 else shade(c, 2.2)}" opacity=".55"/>')
    if pt == "cable" or tp["knit"]:
        if pt == "cable":
            for x in (122, 198):
                pen.add(L(f"M{x},140 " + " ".join(f"q6,7 0,14 q-6,7 0,14" for _ in range(7)), shade(c, 1.6) if lum(c) < .4 else shade(c, .75), 1.6, .8))
    if tp["rib"]:
        pen.add(L(f"M84,{hem - 11} Q160,{hem - 5} 236,{hem - 11}", INK, 1.3, .7))
        rid = pen.pat("rib", c)
        pen.add(f'<path d="M83,{hem - 11} Q160,{hem - 5} 237,{hem - 11} L238,{hem} Q160,{hem + 7} 82,{hem}Z" fill="url(#{rid})"/>')
    # 몸통 옆 그림자
    pen.shadow(d, f"M214,130 C226,200 230,280 226,{hem + 8} L246,{hem + 8} L246,130Z", op=.12)
    pen.shadow(d, "M100,150 Q160,176 220,150 L220,140 Q160,160 100,140Z", op=.06)
    n = tp["neck"]
    if n == "mock":
        pen.add(P("M143,98 L177,98 L179,124 Q160,130 141,124Z", c))
        rid = pen.pat("rib", c)
        pen.add(f'<path d="M143,98 L177,98 L179,124 Q160,130 141,124Z" fill="url(#{rid})"/>', L("M142,108 Q160,112 178,108", INK, 1, .5))
    elif n == "v":
        pen.add(P("M144,117 L160,170 L176,117 Q160,124 144,117Z", SKIN), L("M140,117 L160,176 L180,117", shade(c, .6) if lum(c) > .3 else shade(c, 1.8), 3, .9))
    elif n in ("polo", "shirt"):
        pen.add(P("M146,114 L134,146 L160,132Z", c), P(mirror("M146,114 L134,146 L160,132Z"), c))
        end = hem - 4 if n == "shirt" else 176
        pen.add(L(f"M160,132 L160,{end}", INK, 1.3, .7))
        for y in range(146, end, 30 if n == "shirt" else 22):
            pen.add(f'<circle cx="164" cy="{y}" r="2" fill="{shade(c, .6) if lum(c) > .4 else "#ddd"}" opacity=".9"/>')
    elif n == "halfzip":
        pen.add(P("M141,100 L179,100 L181,126 Q160,132 139,126Z", c), L("M160,100 L160,196", "#bbb", 2), L("M160,100 L160,196", INK, .8))
    elif n == "hood":
        pen.add(P("M126,130 Q160,154 194,130 Q198,112 180,108 Q160,126 140,108 Q122,112 126,130Z", shade(c, .9)),
                both_l("M152,140 L149,196", "#eee", 2, .9))
    elif n == "henley":
        pen.add(L("M142,118 Q160,130 178,118", INK, 2), L("M160,128 L160,170", INK, 1.2, .7))
    else:
        pen.add(P("M142,116 Q160,132 178,116 Q160,124 142,116Z", shade(c, .85) if lum(c) > .3 else shade(c, 1.4), sw=1.8))


OUT_SLEEVE = "M80,136 C64,150 56,200 54,256 L48,346 L88,352 L94,262 C98,222 102,196 106,182Z"
OUT_SLEEVE_BIG = "M78,134 C56,150 48,200 46,256 L42,348 L92,354 L98,262 C102,222 104,196 108,180Z"


def draw_outer(pen, o):
    c, k, hem = o["color"], o["kind"], o["hem"]
    pt = o["pattern"] if o["pattern"] in ("pin", "check", "herring", "quilt", "nordic") else None
    big = k in ("puffer", "parka", "longpad", "shearling")
    if k != "vest":
        sl = OUT_SLEEVE_BIG if big else OUT_SLEEVE
        for d in (sl, mirror(sl)):
            pen.cloth(d, c, pt)
            pen.shadow(d, "M84,180 L98,182 L92,352 L76,352Z" if d == sl else mirror("M84,180 L98,182 L92,352 L76,352Z"), op=.14)
        cuff = "M46,334 L90,340" if big else "M50,334 L88,339"
        pen.add(both_l(cuff, det(c), 1.4, .9), both_l("M58,250 q8,5 16,0", det(c), 1.3, .7), both_l("M62,268 q6,4 12,1", det(c), 1.2, .6))
        if big:
            pen.add(both_l("M52,200 q22,6 46,0 M48,250 q24,6 48,0 M46,300 q24,6 50,0", det(c), 1.3, .8))
    flare = {"coat": 66, "longpad": 64, "parka": 68, "blazer": 78, "puffer": 74, "shearling": 74}.get(k, 80)
    if o["closed"]:
        gx0 = gx1 = 160
    else:
        gx0, gx1 = (148, 140) if k not in ("puffer", "longpad", "parka") else (152, 146)
    left = (f"M80,134 Q108,118 146,114 L{gx0},150 L{gx1},{hem} Q{(gx1 + flare) / 2:g},{hem + 5} {flare},{hem} "
            f"C{flare + 4},{(hem + 200) / 2:g} 78,230 80,134Z")
    if big:
        left = (f"M76,132 Q106,116 146,112 L{gx0},150 L{gx1},{hem} Q{(gx1 + flare) / 2:g},{hem + 6} {flare - 4},{hem} "
                f"C{flare - 8},{(hem + 200) / 2:g} 70,230 76,132Z")
    for d in (left, mirror(left)):
        pen.cloth(d, c, pt)
    pen.shadow(mirror(left), f"M206,130 C222,220 226,300 224,{hem + 8} L250,{hem + 8} L250,130Z", op=.13)
    pen.shadow(left, f"M{gx0 - 14},150 L{gx0},150 L{gx1},{hem + 8} L{gx1 - 12},{hem + 8}Z", op=.12)
    if o["sheen"]:
        pen.add(both_l(f"M104,170 C100,220 100,270 104,{hem - 30}", "#fff", 3, .18), both_l("M66,200 C62,240 60,280 58,320", "#fff", 2.4, .16))
    # 칼라·라펠
    if k in ("blazer", "coat", "leather", "shearling"):
        end = 236 if k == "blazer" else 214 if k == "coat" else 190
        lap = f"M146,114 L{gx0},150 L{gx0 - 3},{end} L126,172 L134,150 L120,130Z"
        lc = shade(c, .82) if k != "shearling" else "#e9dcc4"
        pen.add(both(lap, lc), both_l("M134,150 L122,152", INK, 1.6))
        if k == "leather":
            pen.add(f'<circle cx="128" cy="160" r="2.3" fill="#9a9a9a"/>', f'<circle cx="192" cy="160" r="2.3" fill="#9a9a9a"/>')
    elif k in ("shirtjk", "blouson") and not o["hood"]:
        pen.add(both("M144,112 L126,150 L152,140Z", shade(c, .9)))
    elif k == "nocollar":
        pen.add(both_l("M146,114 L150,150", INK, 1.6))
    elif k in ("cardigan", "knitzip"):
        rid = pen.pat("rib", c)
        band = f"M146,114 L{gx0},150 L{gx1},{hem} L{gx1 - 10},{hem} L{gx0 - 10},152 L138,118Z"
        pen.add(both(band, c, sw=1.6), f'<path d="{band}" fill="url(#{rid})"/><path d="{mirror(band)}" fill="url(#{rid})"/>')
        if k == "cardigan":
            ys = range(176, hem - 10, 34)
            for y in ys:
                pen.add(f'<circle cx="{164 if o["closed"] else gx0 + 4 if False else 2 * CX - gx1 + 6}" cy="{y}" r="2.6" fill="{shade(c, .55) if lum(c) > .3 else "#bbb"}"/>')
        if k == "knitzip":
            pen.add(P("M134,108 L148,104 L150,132 L138,132Z", c, sw=1.6), P(mirror("M134,108 L148,104 L150,132 L138,132Z"), c, sw=1.6))
    if k in ("puffer", "longpad", "parka"):
        for y in range(176, hem - 10, 40):
            pen.add(L(f"M{flare},{y} Q{(flare + gx1) / 2:g},{y + 8} {gx1 + 4},{y}", det(c), 1.4, .85),
                    L(mirror(f"M{flare},{y} Q{(flare + gx1) / 2:g},{y + 8} {gx1 + 4},{y}"), det(c), 1.4, .85))
    if k in ("blouson", "puffer", "knitzip", "hoodiezip", "cardigan"):
        rid = pen.pat("rib", c)
        band = f"M{flare + 2},{hem - 13} L{gx1},{hem - 13} L{gx1},{hem} L{flare},{hem}Z"
        pen.add(both(band, shade(c, .92), sw=1.6), f'<path d="{band}" fill="url(#{rid})"/><path d="{mirror(band)}" fill="url(#{rid})"/>')
    if k in ("hoodiezip", "knitzip", "windbreaker", "parka", "longpad", "puffer", "leather", "blouson"):
        pen.add(both_l(f"M{gx0 - 3},154 L{gx1 - 3},{hem - 2}", "#9fa3a3", 1.6, .9))
    if k in ("coat", "blazer", "parka", "longpad", "shirtjk", "nocollar"):  # 주머니
        py = min(hem - 70, 420)
        pen.add(both_l(f"M94,{py} L132,{py + 3}", det(c, .5), 1.6, .9))
    if k == "shirtjk":
        pen.add(both_l("M100,176 L132,178 L132,206 L100,204Z", det(c, .5), 1.3, .8))
    if o["hood"] and k != "windbreaker":
        pen.add(P("M118,132 Q122,104 146,106 Q160,124 174,106 Q198,104 202,132 Q160,152 118,132Z", shade(c, .9)))
    elif o["hood"]:
        pen.add(P("M122,130 Q126,108 146,108 Q160,122 174,108 Q194,108 198,130 Q160,146 122,130Z", shade(c, .9)))


HAND = "M54,344 C46,360 50,384 64,388 C76,390 84,378 86,350Z"


def draw_bag(pen, it):
    t = it["name"] + " " + it.get("desc", "")
    c = color_of(it)
    if "백팩" in t:
        pen.add(both("M112,128 C104,180 100,240 102,300 L114,300 C114,240 116,180 124,130Z", shade(c, 1.15)),
                both("M100,292 L116,292 L116,304 L100,304Z", "#555", sw=1.4))
    elif any(k in t for k in ("크로스", "메신저")):
        pen.add(L("M222,128 L96,318", INK, 7), L("M222,128 L96,318", shade(c, 1.4), 4.2))
        pen.add(P("M70,312 L136,312 L138,366 Q104,372 70,366Z", c), P("M70,312 L136,312 L136,336 L70,336Z", shade(c, 1.12), sw=1.8),
                f'<rect x="98" y="328" width="12" height="4" rx="1" fill="#888"/>')
    else:  # 숄더·호보백
        pen.add(L("M224,130 C246,180 250,240 246,300", INK, 7), L("M224,130 C246,180 250,240 246,300", shade(c, 1.3), 4))
        pen.add(P("M218,298 C214,330 222,364 250,366 C282,366 286,330 280,298 Q250,290 218,298Z", c),
                L("M226,312 C230,340 240,352 256,354", shade(c, 1.8), 1.6, .5))


def draw_head(pen):
    pen.add(P("M147,92 L173,92 L175,122 Q160,130 145,122Z", SKIN, sw=2),
            f'<path d="M147,100 Q160,116 173,100 L173,110 Q160,124 147,110Z" fill="{SKIN_SH}"/>')


def draw_face(pen):
    pen.add('<g transform="translate(160,104) scale(1.13) translate(-160,-104)">')
    pen.add(both("M131,64 C120,58 118,80 132,84Z", SKIN, sw=2))
    pen.add(P("M130,58 C130,92 142,110 160,112 C178,110 190,92 190,58 C190,34 178,24 160,24 C142,24 130,34 130,58Z", SKIN))
    pen.add(f'<path d="M130,58 C132,54 150,58 160,54 C172,58 186,52 190,58 L190,66 C176,62 146,66 130,66Z" fill="{SKIN_SH}" opacity=".7"/>')
    pen.add(P("M124,68 C116,30 136,12 162,12 C190,12 206,30 198,68 C196,58 193,50 189,46 C184,58 172,60 160,58 "
              "C148,59 140,55 134,47 C130,53 127,60 124,68Z", HAIR))
    pen.add(L("M150,58 Q151,46 156,38 M172,58 Q170,48 166,40 M140,52 Q142,40 148,32", "#4a413d", 1.4, .9),
            L("M150,22 Q166,16 182,26", "#5a514c", 2, .6))
    pen.add(f'<ellipse cx="148" cy="76" rx="2.6" ry="3.6" fill="{INK}"/><ellipse cx="172" cy="76" rx="2.6" ry="3.6" fill="{INK}"/>',
            L("M141,66 q6,-2.5 12,-0.5 M167,65.5 q6,-2 12,0.5", INK, 1.9),
            L("M160,82 q2,5 -1.5,7", "#b98a72", 1.4), L("M154,98 q6,2.5 12,0", "#9a5f4e", 1.7),
            f'<ellipse cx="139" cy="88" rx="6" ry="3" fill="#f0a493" opacity=".25"/><ellipse cx="181" cy="88" rx="6" ry="3" fill="#f0a493" opacity=".25"/>', "</g>")


def svg(items, uid="a"):
    """items: closet.json 항목(dict) 목록."""
    pen = Pen(uid)
    by = {}
    for it in items:
        by.setdefault(it["cat"], []).append(it)
    tops = by.get("top", [])
    visible_top = None
    if tops:  # 겹쳐 입으면 바깥쪽(티셔츠가 아닌 옷)을 그린다
        visible_top = sorted(tops, key=lambda i: (i["sub"] in ("tee", "tank"), -i.get("warmth", 1)))[0]
    outer = by.get("outer", [None])[0]
    bags = [i for i in by.get("acc", []) if i.get("sub") == "bag"]
    pen.add('<ellipse cx="160" cy="642" rx="104" ry="9" fill="#000" opacity=".08"/>')
    o = outer_spec(outer) if outer else None
    if o and o["hood"]:
        pen.add(P("M116,140 Q108,96 160,92 Q212,96 204,140Z", shade(o["color"], .8)))
    b = bottom_spec(by["bottom"][0]) if by.get("bottom") else dict(fit="wide", short=False, denim=False, slacks=False, tuck=False,
                                                                       color="#333", pattern=None, nylon=False)
    lo, li = PANT_HEM[b["fit"]]
    lift = 0
    if by.get("shoes"):
        sh = shoe_spec(by["shoes"][0])
        lift = 10 if sh["kind"] == "chunky" else 0  # 볼륨 있는 신발은 밑단이 덜 덮게
        draw_shoes(pen, sh, (lo + li) / 2 - 2, 2 * CX - (lo + li) / 2 + 2)
    draw_pants(pen, b, lift)
    draw_head(pen)
    if visible_top:
        draw_top(pen, top_spec(visible_top), sleeves=not o or o["kind"] == "vest")
    elif o and not o["closed"]:
        draw_top(pen, dict(neck="crew", short=False, hem=340, sub="tee", rib=False, pattern=None, color="#f4f3ef", knit=False))
    if o:
        if o["closed"] and not visible_top:
            pen.add(P(torso(o["hem"]), o["color"]))
        draw_outer(pen, o)
        if o["closed"] and not visible_top:
            pen.add(P("M144,114 L160,176 L176,114 Q160,122 144,114Z", SKIN), L("M140,114 L160,182 L180,114", shade(o["color"], .8), 3))
    for hd in (HAND, mirror(HAND)):
        pen.add(P(hd, SKIN, sw=2))
    pen.add(both_l("M60,368 q6,4 14,2", "#c99a80", 1.2))
    for bg in bags[:1]:
        draw_bag(pen, bg)
    draw_face(pen)
    return (f'<svg viewBox="0 -16 320 676" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="코디를 입은 캐릭터">'
            f'<defs>{"".join(pen.defs)}</defs>{"".join(pen.out)}</svg>')


if __name__ == "__main__":
    import json, pathlib, sys
    root = pathlib.Path(__file__).resolve().parent.parent
    closet = {c["id"]: c for c in json.loads((root / "closet" / "closet.json").read_text(encoding="utf-8"))}
    ids = sys.argv[1:] or ["outer-028", "top-117", "bottom-013", "shoes-027", "acc-001"]
    print(svg([closet[i] for i in ids]))
