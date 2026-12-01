#!/usr/bin/env python3
"""코디를 입은 내 캐릭터(전신 일러스트)를 SVG로 그린다.

데일리 패션 툰 느낌: 흰 바탕, 3/4 각도로 걷는 포즈, 가늘고 살짝 흔들리는 손그림 선,
플랫 컬러 + 옅은 그림자, 넉넉하게 떨어지는 옷과 밑단에 쌓이는 와이드 바지 주름.
closet.json의 옷 정보(종류·색·이름·설명)를 읽어 겉옷/상의/바지/신발/가방을 레이어로 겹친다.
"""
import colorsys

INK = "#2a2421"
SKIN, SKIN_SH = "#f6dcc8", "#e8bfa4"
HAIR = "#1f1b1a"
SW = 1.7  # 기본 선 굵기

COL = {"black": "#26262a", "white": "#f7f6f2", "gray": "#8f908e", "lightgray": "#cdcecb", "charcoal": "#45464a",
       "ivory": "#efe9db", "cream": "#ece2cb", "beige": "#d8c8aa", "brown": "#7c5842", "darkbrown": "#4f3c30",
       "camel": "#bb8c5c", "taupe": "#8e8174", "navy": "#2a334b", "khaki": "#9d9272", "olive": "#6e6c49",
       "darkgreen": "#354b3e", "greengray": "#717a71", "bluegray": "#6f7e8d", "lightblue": "#acc4dc",
       "blue": "#58749e", "skyblue": "#95c1e2", "indigo": "#313e5d", "silver": "#c5c7c6", "red": "#a83c36"}
WORDS = [("오트밀", "#cfc3af"), ("실버그레이", "#babcb9"), ("그레이브라운", "#594a3f"), ("딥그린", "#4e5c53"),
         ("워시드 블랙", "#3c3c3f"), ("물 빠진 블랙", "#3c3c3f")]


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


def det(c, k=.62):
    """옷 위 주름선 색: 밝은 옷은 진하게, 어두운 옷은 밝게."""
    return shade(c, k) if lum(c) > .28 else shade(c, 1.4)


def P(d, fill, sw=SW, extra=""):
    return f'<path d="{d}" fill="{fill}" stroke="{INK}" stroke-width="{sw}" stroke-linejoin="round" stroke-linecap="round" {extra}/>'


def L(d, color=INK, sw=1.3, op=1.0):
    return f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round" opacity="{op}"/>'


def color_of(it):
    txt = it.get("name", "") + " " + it.get("desc", "")
    if it.get("hex"):
        return it["hex"]
    for w, h in WORDS:
        if w in txt:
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
        op = 0.26 if lum(base) < 0.45 else 0.15
        if kind == "pin":
            body, w, h = f'<line x1="4" y1="0" x2="4" y2="9" stroke="{ln}" stroke-opacity="{op + .1}" stroke-width=".7"/>', 8, 9
        elif kind == "stripe":
            body = f'<rect x="0" y="0" width="{"3" if vertical else "10"}" height="{"10" if vertical else "3"}" fill="{ln}" fill-opacity="{op}"/>'
            w, h = (7, 10) if vertical else (10, 8)
        elif kind == "check":
            body = (f'<rect width="13" height="4" fill="{ln}" fill-opacity="{op * .8}"/><rect width="4" height="13" fill="{ln}" fill-opacity="{op * .8}"/>'
                    f'<line x1="0" y1="9" x2="13" y2="9" stroke="{ln}" stroke-opacity="{op}" stroke-width=".6"/>')
            w, h = 13, 13
        elif kind == "herring":
            body, w, h = f'<path d="M0,0 L4,4 L0,8 M4,0 L8,4 L4,8" fill="none" stroke="{ln}" stroke-opacity="{op}" stroke-width=".6"/>', 8, 8
        elif kind == "quilt":
            body, w, h = f'<path d="M0,9 L9,0 L18,9 L9,18Z" fill="none" stroke="{ln}" stroke-opacity="{op + .1}" stroke-width=".9"/>', 18, 18
        elif kind == "rib":
            body, w, h = f'<line x1="2" y1="0" x2="2" y2="6" stroke="{ln}" stroke-opacity="{op * .8}" stroke-width=".9"/>', 4.5, 6
        elif kind == "nordic":
            body = (f'<path d="M3,6 L6,3 L9,6 L6,9Z" fill="{ln}" fill-opacity="{op + .1}"/>'
                    f'<circle cx="0" cy="0" r="1.1" fill="{ln}" fill-opacity="{op + .1}"/>')
            w, h = 12, 12
        else:
            return None
        self.defs.append(f'<pattern id="{pid}" width="{w}" height="{h}" patternUnits="userSpaceOnUse">{body}</pattern>')
        return pid

    def clip(self, d):
        cid = f"{self.uid}-c{len(self.defs)}"
        self.defs.append(f'<clipPath id="{cid}"><path d="{d}"/></clipPath>')
        return cid

    def cloth(self, d, base, pattern=None, vertical=True, sw=SW):
        """옷 면: 바탕색 → (무늬) → 테두리."""
        s = f'<path d="{d}" fill="{base}"/>'
        if pattern:
            pid = self.pat(pattern, base, vertical)
            if pid:
                s += f'<path d="{d}" fill="url(#{pid})"/>'
        s += f'<path d="{d}" fill="none" stroke="{INK}" stroke-width="{sw}" stroke-linejoin="round"/>'
        self.out.append(s)

    def shadow(self, clip_d, d, op=0.13, color="#000"):
        cid = self.clip(clip_d)
        self.out.append(f'<g clip-path="url(#{cid})"><path d="{d}" fill="{color}" opacity="{op}"/></g>')

    def ribbed(self, d, c):
        rid = self.pat("rib", c)
        self.out.append(P(d, c, sw=1.4) + f'<path d="{d}" fill="url(#{rid})"/>')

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
    hem = {"shirt": 356, "tee": 340, "longsleeve": 342, "tank": 338}.get(sub, 348)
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
    hem = {"coat": 500, "longpad": 548, "parka": 430, "blazer": 378, "shirtjk": 370, "leather": 356, "shearling": 360,
           "blouson": 338, "puffer": 340, "cardigan": 370, "knitzip": 356, "hoodiezip": 356, "windbreaker": 360,
           "vest": 354, "nocollar": 366}.get(kind, 362)
    if kind == "coat" and "싱글" not in t and "롱" not in t and "발마칸" not in t and "더블" not in t:
        hem = 462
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


# ---------- 포즈(3/4 각도, 오른쪽으로 걷는 중) ----------
# 앞다리(화면 오른쪽, 먼 쪽)는 앞으로 디딘 발, 뒷다리(화면 왼쪽, 가까운 쪽)는 뒤꿈치를 든 발.
FAR_FOOT, NEAR_FOOT = (236, 606), (100, 594)


def draw_shoes(pen, s):
    c, k = s["color"], s["kind"]
    sole = "#f1f0ec" if k in ("chunky", "sneaker", "sport", "slipon") else shade(c, .5) if lum(c) > .3 else "#18181a"
    if k == "chunky":
        up = "M-34,-6 L-35,-27 C-26,-34 -10,-33 2,-28 C18,-23 34,-17 42,-7Z"
        so = "M-39,-9 L44,-9 C48,-1 46,9 38,11 L-35,11 C-41,9 -43,-1 -39,-9Z"
        dl = [L("M-26,-22 C-10,-27 10,-24 30,-13", shade(c, 1.35), 2.2), L("M-30,-14 C-6,-17 16,-14 36,-9", shade(c, .72), 1.1),
              L("M-10,-29 L-2,-16 M2,-27 L9,-15", INK, 1, .6), L("M-38,-1 L45,-1 M-36,5 L44,5", "#b8b7b1", 1)]
    elif k in ("sneaker", "sport", "slipon"):
        up = "M-32,-4 L-33,-21 C-24,-27 -10,-25 0,-21 C14,-17 28,-12 37,-4Z"
        so = "M-35,-6 L39,-6 C42,-1 40,4 35,5 L-32,5 C-37,4 -38,-1 -35,-6Z"
        dl = ([L("M-6,-22 L0,-12 M3,-20 L8,-11", INK, 1, .6), L("M-24,-12 C-6,-14 12,-11 28,-6", shade(c, .75), 1)]
              if k != "slipon" else [L("M-20,-16 C-4,-18 12,-14 26,-8", shade(c, .7), 1.1)])
    elif k == "boots":
        up = "M-30,-4 L-30,-34 L2,-34 L4,-20 C18,-17 32,-12 38,-4Z"
        so = "M-33,-6 L40,-6 C42,-1 41,3 36,4 L-31,4 C-35,3 -35,-1 -33,-6Z"
        dl = [L("M-8,-30 L-6,-10", shade(c, 1.5), 1.2, .7), L("M6,-18 C18,-15 28,-10 34,-6", shade(c, 1.6), 1.4, .6)]
    else:  # loafer, derby, oxford, sandal
        up = "M-31,-3 L-31,-16 C-20,-20 -2,-19 12,-15 C25,-12 33,-8 38,-3Z"
        so = "M-33,-4 L40,-4 C41,0 40,3 36,3 L-31,3 C-34,3 -34,0 -33,-4Z"
        dl = [L("M0,-17 C14,-14 26,-10 34,-6", shade(c, 1.6), 1.4, .55)]
        if k == "loafer":
            dl.append(L("M4,-15 C10,-12 16,-11 22,-11", INK, 1.1, .8))
        elif k in ("derby", "oxford"):
            dl.append(L("M0,-17 L6,-10 M5,-17 L11,-10", INK, 1, .8))
    for (x, y), rot in ((FAR_FOOT, 0), (NEAR_FOOT, 21)):
        pen.add(f'<g transform="translate({x},{y}) rotate({rot})">' + P(up, c) + P(so, sole) + "".join(dl) + "</g>")


# 바지: 핏별 밑단 폭(먼 다리 바깥·안쪽 x, 가까운 다리 바깥·안쪽 x)
PANT = {"wide": dict(fo=256, fi=200, no=64, ni=130), "straight": dict(fo=250, fi=208, no=72, ni=124),
        "tapered": dict(fo=246, fi=214, no=78, ni=118)}


def draw_pants(pen, b, lift=0):
    g = PANT[b["fit"]]
    c = b["color"]
    k = det(c)
    if b["short"]:  # 반바지: 무릎 위 + 다리
        pen.add(P("M188,420 C198,470 212,530 226,594 L246,594 C236,530 226,470 220,420Z", SKIN),
                P("M110,420 C104,480 98,530 92,584 L112,588 C120,530 128,480 136,420Z", SKIN))
        far = "M164,300 L214,296 C220,340 226,390 228,432 Q206,440 184,432 C182,400 176,370 166,346Z"
        near = "M104,298 L172,300 C172,330 166,370 154,404 L150,430 Q122,438 100,428 C100,380 100,340 104,298Z"
        for d in (far, near):
            pen.cloth(d, c, b["pattern"])
        pen.add(L("M190,404 q12,6 26,2", k, 1.1, .7), L("M112,402 q14,6 30,2", k, 1.1, .7))
        return
    fy, ny = 600 - lift, 586 - lift
    if b["fit"] == "tapered":
        fy, ny = fy - 8, ny - 8
    fo, fi, no, ni = g["fo"], g["fi"], g["no"], g["ni"]
    # 먼 다리(앞으로 디딘 다리)
    far = (f"M160,302 L214,296 C224,370 238,470 {fo},{fy - 4} Q{fo - 10},{fy + 4} {(fo + fi) / 2:g},{fy} "
           f"Q{fi + 8},{fy + 5} {fi},{fy - 2} C{fi - 6},{fy - 90} 184,420 168,360Z")
    # 가까운 다리(뒤로 뻗은 다리)
    near = (f"M104,296 L172,300 C174,346 164,392 152,430 C{ni + 12},{ny - 110} {ni + 2},{ny - 50} {ni},{ny} "
            f"Q{ni - 12},{ny + 6} {(no + ni) / 2:g},{ny + 1} Q{no + 10},{ny + 6} {no},{ny - 4} C{no + 6},{ny - 120} 92,390 104,296Z")
    pen.cloth(far, c, b["pattern"])
    pen.shadow(far, f"M150,300 L230,300 L{fo + 10},{fy + 10} L{fi - 10},{fy + 10}Z", op=.10)
    pen.shadow(far, f"M168,330 C184,420 {fi - 4},{fy - 90} {fi - 2},{fy + 8} L{fi + 14},{fy + 8} C{fi + 8},{fy - 90} 196,420 180,330Z", op=.12)
    pen.cloth(near, c, b["pattern"])
    pen.shadow(near, f"M150,300 L180,300 C176,360 162,410 {ni + 6},{ny - 40} L{ni + 8},{ny + 10} L{ni - 16},{ny + 10} C{ni - 6},{ny - 80} 150,380 150,300Z", op=.12)
    if b["denim"]:  # 허벅지 워싱
        wc = "#fff"
        pen.shadow(near, "M106,330 C120,316 142,330 140,380 C138,420 116,430 104,404Z", op=.09 if lum(c) < .5 else .07, color=wc)
        pen.shadow(far, "M196,340 C210,330 222,350 224,392 C224,430 208,436 198,410Z", op=.08 if lum(c) < .5 else .06, color=wc)
        st = "#c9a36a" if lum(c) > .2 else "#6b6b6b"
        pen.add(L(f"M{fi + 4},{fy - 9} Q{(fo + fi) / 2:g},{fy - 4} {fo - 4},{fy - 12}", st, .9, .8),
                L(f"M{no + 4},{ny - 12} Q{(no + ni) / 2:g},{ny - 5} {ni - 3},{ny - 8}", st, .9, .8))
    if b["slacks"] or b["tuck"]:  # 다림질 선
        cl = shade(c, 1.35) if lum(c) < .5 else shade(c, .8)
        pen.add(L(f"M194,320 C202,400 214,480 {(fo + fi) / 2 + 2:g},{fy - 4}", cl, 1.2, .9),
                L(f"M134,318 C126,400 112,480 {(no + ni) / 2 + 2:g},{ny - 3}", cl, 1.2, .9))
    if b["tuck"]:
        pen.add(L("M140,300 q2,10 0,18 M196,298 q2,10 0,18", k, 1.1, .8))
    # 주름: 무릎·사타구니 당김, 밑단에 쌓이는 주름(와이드일수록 많이)
    pen.add(L("M170,338 q-12,22 -10,44", k, 1.1, .7), L("M176,344 q16,18 22,40", k, 1.1, .6),
            L(f"M{fi + 6},{fy - 120} q12,8 26,2", k, 1.1, .7), L(f"M{ni + 4},{ny - 130} q-14,6 -30,0", k, 1.1, .7))
    if b["fit"] != "tapered":
        pen.add(L(f"M{fi + 2},{fy - 40} q10,10 22,2 q8,-6 18,4", k, 1.1, .8),
                L(f"M{fi + 6},{fy - 20} q12,-8 24,0", k, 1, .7),
                L(f"M{no + 4},{ny - 46} q12,10 24,2 q8,-6 20,2", k, 1.1, .8),
                L(f"M{no + 8},{ny - 22} q10,-8 22,0", k, 1, .7))
    if b["fit"] == "wide":
        pen.add(L(f"M{fi + 10},{fy - 72} q10,6 22,0", k, 1, .6), L(f"M{no + 14},{ny - 80} q10,6 24,-2", k, 1, .6))
    if b["nylon"]:
        pen.add(L("M200,360 q10,60 18,130 M118,350 q-8,60 -18,120", "#fff", 2, .22))


# 소매: 가까운 팔(화면 왼쪽, 몸 앞)과 먼 팔(화면 오른쪽, 몸 뒤)
NEAR_SL = "M100,142 C86,148 79,180 78,222 C77,262 74,302 70,338 L100,344 C103,304 107,264 111,228 C113,200 116,178 118,160Z"
FAR_SL = "M204,138 C220,144 228,178 230,222 C232,264 236,298 242,324 L216,330 C212,300 206,264 203,228Z"
NEAR_SS = "M100,142 C88,148 82,176 80,212 L109,218 C111,196 115,178 118,160Z"
FAR_SS = "M204,138 C218,144 224,170 228,206 L204,212 C204,190 203,170 202,156Z"
NEAR_ARM = "M82,210 C80,258 76,300 72,338 L98,342 C101,302 105,262 108,216Z"
FAR_ARM = "M206,206 C210,256 216,296 222,326 L240,322 C236,296 232,256 228,204Z"
NEAR_HAND = "M72,334 C64,350 68,368 84,371 C97,372 102,360 100,342Z"
FAR_HAND = "M218,320 C214,336 220,348 233,348 C243,346 246,334 242,318Z"
NEAR_OSL = "M96,140 C80,147 70,182 69,226 C67,268 64,306 60,346 L102,352 C105,308 109,268 113,230 C115,202 118,178 120,158Z"
FAR_OSL = "M206,136 C224,142 234,178 236,224 C238,266 242,300 248,330 L214,336 C210,304 204,266 201,228Z"
NEAR_OSL_BIG = "M94,138 C72,146 62,184 60,228 C58,270 56,308 54,350 L104,356 C107,310 111,270 115,232 C117,204 120,180 122,156Z"
FAR_OSL_BIG = "M206,134 C228,140 240,178 242,224 C244,266 248,300 254,332 L212,340 C208,306 202,268 200,228Z"


def body_path(hem, l=100, r=214, top=124):
    """3/4 각도 몸통(어깨가 넓은 체형). 가운데 앞선은 x≈168."""
    return (f"M{l},142 C{l + 16},{top + 6} 138,{top} 152,{top} L174,{top} C190,{top + 2} {r - 8},{top + 8} {r},140 "
            f"C{r + 6},200 {r + 6},260 {r + 2},{hem} Q{(l + r) / 2 + 10:g},{hem + 7} {l + 2},{hem} C{l - 4},260 {l - 4},200 {l},142Z")


def sleeve_folds(pen, c, near_d=True):
    k = det(c)
    pen.add(L("M84,226 q8,5 18,1 M82,244 q6,4 14,1", k, 1.1, .75), L("M212,224 q8,4 16,0 M214,242 q6,3 12,0", k, 1.1, .6))


def draw_top(pen, tp, sleeves=True):
    c, hem = tp["color"], tp["hem"]
    vertical_pat = tp["pattern"] if tp["pattern"] in ("check", "stripe", "pin") else None
    d = body_path(hem)
    pen.cloth(d, c, vertical_pat, vertical=tp["sub"] == "shirt")
    pen.shadow(d, f"M196,130 C210,200 214,280 210,{hem + 8} L230,{hem + 8} L230,130Z", op=.12)
    pen.shadow(d, "M100,150 Q150,170 214,150 L214,138 Q150,158 100,138Z", op=.06)
    pt = tp["pattern"]
    if pt == "ringer":
        pen.add(L("M150,126 Q164,138 178,126", shade(c, .35), 3.5))
    if pt == "graphic":
        pen.add(f'<rect x="150" y="176" width="40" height="28" rx="3" fill="{shade(c, .55) if lum(c) > .5 else shade(c, 2.2)}" opacity=".55" transform="skewY(-3)"/>')
    if pt == "cable":
        for x in (138, 192):
            pen.add(L(f"M{x},148 " + " ".join("q5,7 0,14 q-5,7 0,14" for _ in range(6)), shade(c, 1.6) if lum(c) < .4 else shade(c, .75), 1.4, .8))
    k = det(c)
    pen.add(L(f"M120,{hem - 30} q12,8 28,4", k, 1, .6), L(f"M182,{hem - 26} q10,6 22,2", k, 1, .55))
    if tp["rib"]:
        pen.ribbed(f"M101,{hem - 12} Q160,{hem - 5} 215,{hem - 12} L216,{hem} Q170,{hem + 7} 102,{hem}Z", c)
    if tp["sub"] == "shirt":  # 셔츠는 앞만 살짝 넣은 듯 밑단 곡선
        pen.add(L(f"M104,{hem - 2} Q140,{hem + 10} 170,{hem - 6}", INK, 1, .5))
    n = tp["neck"]
    if n == "mock":
        pen.ribbed("M148,104 L174,104 L177,128 Q162,134 147,128Z", c)
    elif n == "v":
        pen.add(P("M151,123 L170,168 L181,123 Q166,130 151,123Z", SKIN), L("M148,123 L170,174 L184,123", det(c, .7), 2.6, .9))
    elif n in ("polo", "shirt"):
        pen.add(P("M152,118 L142,146 L167,136Z", c), P("M180,118 L190,142 L167,136Z", c))
        end = hem - 4 if n == "shirt" else 178
        pen.add(L(f"M168,136 L171,{end}", INK, 1.1, .7))
        for y in range(150, end, 30 if n == "shirt" else 20):
            pen.add(f'<circle cx="{173 + (y - 150) * .012:.1f}" cy="{y}" r="1.8" fill="{shade(c, .6) if lum(c) > .4 else "#ddd"}"/>')
    elif n == "halfzip":
        pen.add(P("M147,104 L176,104 L179,128 Q162,134 145,128Z", c), L("M164,106 L168,198", "#b8b8b8", 1.8), L("M164,106 L168,198", INK, .7))
    elif n == "hood":
        pen.add(P("M130,134 Q150,156 194,138 Q200,118 184,112 Q166,130 148,114 Q128,118 130,134Z", shade(c, .9)),
                L("M160,144 L158,196 M176,142 L178,192", "#eee", 1.8, .9))
    elif n == "henley":
        pen.add(L("M150,124 Q163,136 178,124", INK, 1.8), L("M166,132 L168,170", INK, 1.1, .7))
    else:
        pen.add(P("M149,123 Q163,138 179,123 Q164,131 149,123Z", shade(c, .85) if lum(c) > .3 else shade(c, 1.4), sw=1.5))


def draw_top_sleeve(pen, tp, which):
    c = tp["color"]
    vp = tp["pattern"] if tp["pattern"] in ("check", "stripe", "pin") else None
    if tp["short"]:
        pen.add(P(NEAR_ARM if which == "near" else FAR_ARM, SKIN))
        pen.cloth(NEAR_SS if which == "near" else FAR_SS, c, vp, vertical=tp["sub"] == "shirt")
        return
    d = NEAR_SL if which == "near" else FAR_SL
    pen.cloth(d, c, vp, vertical=tp["sub"] == "shirt")
    k = det(c)
    if which == "near":
        pen.add(L("M84,226 q8,5 18,1 M82,246 q6,4 14,1", k, 1.1, .75))
        if tp["rib"] or tp["sub"] == "shirt":
            pen.add(L("M72,326 L101,331", INK, 1.1, .7))
    else:
        pen.add(L("M212,226 q8,4 16,0", k, 1.1, .6))
        if tp["rib"] or tp["sub"] == "shirt":
            pen.add(L("M216,316 L240,312", INK, 1.1, .6))


def outer_geom(o):
    k, hem = o["kind"], o["hem"]
    big = k in ("puffer", "parka", "longpad", "shearling")
    long_ = hem > 420
    nx = 78 if long_ else 90 if big else 94  # 가까운 쪽 밑단 x
    fx = 234 if long_ else 228 if big else 224  # 먼 쪽 밑단 x
    if o["closed"]:
        ox0 = ox1 = 168
    elif k in ("puffer", "longpad", "parka"):
        ox0, ox1 = 156, 182
    else:
        ox0, ox1 = 150, 186
    return big, nx, fx, ox0, ox1


def draw_outer_sleeve(pen, o, which):
    c, k = o["color"], o["kind"]
    if k == "vest":
        return
    big = k in ("puffer", "parka", "longpad", "shearling")
    pt = o["pattern"] if o["pattern"] in ("pin", "check", "herring", "quilt", "nordic") else None
    d = (NEAR_OSL_BIG if big else NEAR_OSL) if which == "near" else (FAR_OSL_BIG if big else FAR_OSL)
    pen.cloth(d, c, pt)
    kk = det(c)
    if which == "near":
        pen.shadow(d, "M104,170 L122,160 L104,360 L90,360Z", op=.12)
        pen.add(L("M66,336 L102,342" if not big else "M56,338 L104,344", kk, 1.2, .9),
                L("M76,228 q10,6 22,1 M74,250 q8,5 18,1", kk, 1.2, .8))
        if big:
            pen.add(L("M66,200 q22,8 50,2 M60,262 q24,8 52,2 M57,312 q24,7 50,2", kk, 1.2, .8))
    else:
        pen.add(L("M218,324 L246,318" if not big else "M214,330 L252,322", kk, 1.2, .8), L("M212,230 q10,4 20,0", kk, 1.1, .6))
        if big:
            pen.add(L("M204,196 q18,4 34,-2 M206,256 q18,4 36,-2 M210,306 q18,4 38,-2", kk, 1.2, .8))


def draw_outer(pen, o):
    c, k, hem = o["color"], o["kind"], o["hem"]
    pt = o["pattern"] if o["pattern"] in ("pin", "check", "herring", "quilt", "nordic") else None
    big, nx, fx, ox0, ox1 = outer_geom(o)
    sl, sr = (94, 220) if big else (96, 218)
    near = (f"M{sl},142 C{sl + 18},128 138,120 152,118 L{ox0},170 L{ox0 - 2},{hem} Q{(ox0 + nx) / 2:g},{hem + 6} {nx},{hem} "
            f"C{nx + 2},{(hem + 230) / 2:g} {sl - 5},230 {sl},142Z")
    far = (f"M174,118 C192,120 {sr - 8},128 {sr},140 C{sr + 6},220 {fx},{(hem + 260) / 2:g} {fx},{hem - 3} "
           f"Q{(fx + ox1) / 2:g},{hem + 4} {ox1 + 2},{hem} L{ox1 - 2},166Z")
    if o["closed"]:
        pen.cloth(body_path(hem, sl, sr, 118), c, pt)
    pen.cloth(far, c, pt)
    pen.shadow(far, f"M{sr - 14},130 C{sr - 4},220 {fx - 8},300 {fx - 8},{hem + 8} L260,{hem + 8} L260,130Z", op=.13)
    pen.cloth(near, c, pt)
    pen.shadow(near, f"M{ox0 - 14},150 L{ox0},150 L{ox0 - 2},{hem + 8} L{ox0 - 14},{hem + 8}Z", op=.1)
    kk = det(c)
    # 열어 입은 겉옷이 떨어지며 생기는 세로 주름
    pen.add(L(f"M{ox0 - 18},{hem - 60} q-4,30 -2,{min(56, hem - 300)}", kk, 1.1, .6),
            L(f"M{ox1 + 14},{hem - 70} q4,30 2,{min(64, hem - 300)}", kk, 1.1, .55))
    if o["sheen"]:
        pen.add(L(f"M116,176 C112,220 112,270 116,{hem - 30}", "#fff", 2.6, .18), L(f"M200,170 C206,220 208,270 208,{hem - 30}", "#fff", 2, .12))
    # 칼라·라펠
    if k in ("blazer", "coat", "leather", "shearling"):
        end = 238 if k == "blazer" else 214 if k == "coat" else 190
        lc = shade(c, .84) if k != "shearling" else "#ebdec6"
        pen.add(P(f"M152,118 L{ox0},170 L{ox0 - 1},{end} L134,182 L141,156 L128,138Z", lc),
                P(f"M174,118 L{ox1 - 2},164 L{ox1 - 1},{end - 8} L200,174 L194,152 L202,134Z", lc),
                L("M141,156 L130,160 M194,152 L203,154", INK, 1.3))
        if k == "leather":
            pen.add('<circle cx="136" cy="168" r="2" fill="#9a9a9a"/><circle cx="196" cy="166" r="2" fill="#9a9a9a"/>')
    elif k in ("shirtjk", "blouson") and not o["hood"]:
        pen.add(P("M150,116 L132,150 L156,142Z", shade(c, .9)), P("M176,116 L198,146 L180,140Z", shade(c, .9)))
    elif k == "nocollar":
        pen.add(L(f"M152,118 L{ox0},160 M174,118 L{ox1 - 2},158", INK, 1.4))
    elif k in ("cardigan", "knitzip"):
        if not o["closed"]:
            pen.ribbed(f"M152,118 L{ox0},170 L{ox0 - 2},{hem} L{ox0 - 11},{hem} L{ox0 - 9},172 L144,120Z", c)
            pen.ribbed(f"M174,118 L{ox1 - 2},166 L{ox1 + 2},{hem} L{ox1 + 11},{hem - 1} L{ox1 + 7},166 L182,120Z", c)
        if k == "cardigan":
            for y in range(178, hem - 10, 32):
                bx = 170 if o["closed"] else ox1 + 6
                pen.add(f'<circle cx="{bx}" cy="{y}" r="2.3" fill="{shade(c, .55) if lum(c) > .3 else "#bbb"}"/>')
        if k == "knitzip":
            pen.add(P("M142,108 L156,104 L158,132 L146,132Z", c, sw=1.4), P("M176,104 L190,108 L186,132 L176,132Z", c, sw=1.4))
    if o["closed"]:  # 단추 잠근 가디건: 브이넥 + 앞선
        pen.add(P("M152,118 L168,172 L180,118 Q166,126 152,118Z", SKIN), L("M148,118 L168,178 L184,118", shade(c, .8), 2.6),
                L(f"M168,178 L170,{hem}", INK, 1.1, .7))
    if k in ("puffer", "longpad", "parka"):
        for y in range(180, hem - 10, 40):
            pen.add(L(f"M{nx + 4},{y} Q{(nx + ox0) / 2:g},{y + 8} {ox0},{y + 2}", kk, 1.3, .85),
                    L(f"M{ox1},{y + 2} Q{(ox1 + fx) / 2:g},{y + 6} {fx - 6},{y - 2}", kk, 1.3, .85))
    if k in ("blouson", "puffer", "knitzip", "hoodiezip", "cardigan") and not o["closed"]:
        pen.ribbed(f"M{nx + 2},{hem - 13} L{ox0 - 2},{hem - 13} L{ox0 - 2},{hem} Q{(ox0 + nx) / 2:g},{hem + 6} {nx},{hem}Z", shade(c, .94))
        pen.ribbed(f"M{ox1 + 2},{hem - 13} L{fx - 1},{hem - 16} L{fx},{hem - 3} Q{(fx + ox1) / 2:g},{hem + 4} {ox1 + 2},{hem}Z", shade(c, .94))
    if k in ("hoodiezip", "knitzip", "windbreaker", "parka", "longpad", "puffer", "leather", "blouson") and not o["closed"]:
        pen.add(L(f"M{ox0 - 3},172 L{ox0 - 5},{hem - 2}", "#a3a6a6", 1.4, .9), L(f"M{ox1 + 1},168 L{ox1 + 3},{hem - 2}", "#a3a6a6", 1.4, .8))
    if k in ("coat", "blazer", "parka", "longpad", "shirtjk", "nocollar"):  # 주머니
        py = min(hem - 70, 420)
        pen.add(L(f"M102,{py} L{ox0 - 16},{py + 4}", det(c, .5), 1.4, .9), L(f"M{ox1 + 12},{py + 2} L{fx - 10},{py - 2}", det(c, .5), 1.4, .8))
    if k == "shirtjk":
        pen.add(L("M110,180 L140,183 L139,208 L110,206Z", det(c, .5), 1.2, .8), L("M192,180 L212,178 L213,202 L193,204Z", det(c, .5), 1.2, .7))
    if o["hood"]:
        pen.add(P("M124,136 Q122,108 144,104 Q164,128 188,106 Q208,110 206,138 Q166,154 124,136Z", shade(c, .9)))


def draw_bag(pen, it, stage):
    """stage='back': 몸 뒤(백팩 본체), 'front': 몸 앞(끈·가방)."""
    t = it["name"] + " " + it.get("desc", "")
    c = color_of(it)
    if "백팩" in t:
        if stage == "back":
            pen.add(P("M100,146 C72,156 64,220 70,286 C74,300 90,302 104,298Z", c), L("M78,200 C76,240 78,270 84,290", det(c), 1.1, .7))
        else:
            pen.add(P("M110,136 C104,180 102,236 106,292 L118,292 C116,236 118,180 124,134Z", shade(c, 1.15)),
                    P("M104,286 L120,286 L120,298 L104,298Z", "#555", sw=1.2))
    elif any(k in t for k in ("크로스", "메신저")):
        if stage == "front":
            pen.add(L("M206,132 L120,300", INK, 6), L("M206,132 L120,300", shade(c, 1.4), 3.6))
            pen.add(P("M96,296 L152,300 L150,346 Q122,352 96,342Z", c), P("M96,296 L152,300 L151,322 L96,318Z", shade(c, 1.12), sw=1.5),
                    '<rect x="118" y="312" width="11" height="3.5" rx="1" fill="#888"/>')
    elif stage == "front":  # 숄더·호보백 (가까운 어깨에)
        pen.add(L("M118,140 C102,190 96,240 96,288", INK, 6), L("M118,140 C102,190 96,240 96,288", shade(c, 1.3), 3.6))
        pen.add(P("M70,288 C64,320 74,352 102,354 C132,352 138,320 128,288 Q98,280 70,288Z", c),
                L("M78,304 C82,330 92,342 108,344", shade(c, 1.8), 1.4, .5))


def draw_neck(pen):
    pen.add(P("M150,100 L151,128 Q162,134 173,128 L172,104Z", SKIN),
            f'<path d="M151,104 Q164,122 172,106 L172,116 Q162,130 151,116Z" fill="{SKIN_SH}"/>')


def draw_head(pen):
    """3/4 각도로 오른쪽을 보는 얼굴: 검은 앞머리, 점 눈, 작은 입."""
    # 뒷머리(귀 뒤로 떨어지는 부분)
    pen.add(P("M133,92 C124,76 124,48 142,30 C150,24 158,22 166,22 L152,92Z", HAIR))
    # 얼굴
    pen.add(P("M132,72 C130,42 148,26 168,26 C190,27 202,44 200,70 C199,92 190,108 174,113 C158,117 140,108 134,92 C133,86 132,80 132,72Z", SKIN))
    pen.add(f'<path d="M134,84 C140,104 156,114 172,113 C160,112 146,104 140,88Z" fill="{SKIN_SH}" opacity=".6"/>')
    # 귀
    pen.add(P("M138,78 C126,72 124,96 138,98", SKIN), L("M135,84 q-5,3 -1,8", "#c99a80", 1.1))
    # 앞머리·윗머리
    # 가르마펌(쉼표머리): 왼쪽 가르마, 오른쪽으로 넘긴 앞머리 끝이 관자놀이에서 안쪽으로 말림
    # 가운데 가르마 + 양옆으로 흘러내린 커튼 앞머리(눈썹 끝을 살짝 덮음), 옆머리는 귀 윗부분까지
    pen.add(P("M134,88 C121,52 137,15 166,14 C193,13 211,32 209,58 C209,69 206,77 200,83 "
              "C199,76 196,70 191,66 C185,61 178,59 173,59 C172,63 171,67 169,71 "
              "C168,65 167,59 165,54 C161,58 155,62 150,66 C146,70 143,75 141,80 "
              "C140,76 138,75 136,78 C135,81 134,84 134,88Z", HAIR))
    pen.add(L("M165,18 C165,30 165,42 165,54", "#4d4542", 1.1, .6), L("M168,24 C182,28 196,40 202,62", "#4d4542", 1.3, .75),
            L("M171,38 C182,44 190,52 194,64", "#4d4542", 1.1, .65), L("M162,24 C150,30 142,42 140,60", "#4d4542", 1.3, .75),
            L("M160,38 C152,44 147,52 145,64", "#4d4542", 1.1, .65), L("M150,20 Q168,15 190,22", "#5a524e", 1.8, .5))
    # 눈·눈썹·코·입·볼
    pen.add(f'<ellipse cx="163" cy="82" rx="2.4" ry="3.6" fill="{INK}"/><ellipse cx="186" cy="81" rx="2.2" ry="3.4" fill="{INK}"/>',
            '<circle cx="163.8" cy="80.6" r=".8" fill="#fff"/><circle cx="186.7" cy="79.7" r=".7" fill="#fff"/>',
            L("M157,72 q6,-2 11,0 M181,71 q5,-1.5 9,.5", INK, 1.6),
            L("M178,85 C180,89 183,92 180,95 C178,96 176,96 174,95", "#a8735b", 1.5), L("M172,100 q6,3.2 13,-.4", "#9a5f4e", 1.5),
            '<ellipse cx="157" cy="94" rx="5.5" ry="2.6" fill="#f0a493" opacity=".3"/><ellipse cx="192" cy="93" rx="4.5" ry="2.4" fill="#f0a493" opacity=".3"/>')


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
    o = outer_spec(outer) if outer else None
    if o and o["kind"] == "vest":
        o["closed"] = False
    tp = top_spec(visible_top) if visible_top else (
        dict(neck="crew", short=False, hem=342, sub="tee", rib=False, pattern=None, color="#f4f3ef", knit=False) if not (o and o["closed"]) else None)
    sleeves_from_outer = bool(o and o["kind"] != "vest")
    bags = [i for i in by.get("acc", []) if i.get("sub") == "bag"]
    b = bottom_spec(by["bottom"][0]) if by.get("bottom") else dict(fit="wide", short=False, denim=False, slacks=False, tuck=False,
                                                                       color="#333", pattern=None, nylon=False)

    pen.add('<ellipse cx="166" cy="614" rx="100" ry="6" fill="#000" opacity=".07"/>',
            L("M92,616 q40,4 80,0 q30,-2 60,2", "#c9c4bc", 1.2, .8))
    for bg in bags[:1]:
        draw_bag(pen, bg, "back")
    if o and o["hood"]:
        pen.add(P("M128,140 Q118,100 164,96 Q210,100 202,140Z", shade(o["color"], .8)))
    # 먼 팔(몸 뒤)
    pen.add(P(FAR_HAND, SKIN))
    if sleeves_from_outer:
        draw_outer_sleeve(pen, o, "far")
    elif tp:
        draw_top_sleeve(pen, tp, "far")
    # 신발 → 바지
    lift = 0
    if by.get("shoes"):
        sh = shoe_spec(by["shoes"][0])
        lift = 8 if sh["kind"] == "chunky" else 0  # 볼륨 있는 신발은 밑단이 덜 덮게
        draw_shoes(pen, sh)
    draw_pants(pen, b, lift)
    draw_neck(pen)
    if tp:
        draw_top(pen, tp)
    if o:
        draw_outer(pen, o)
    # 가까운 팔(몸 앞)
    pen.add(P(NEAR_HAND, SKIN), L("M78,352 q5,3 12,1", "#c99a80", 1))
    if sleeves_from_outer:
        draw_outer_sleeve(pen, o, "near")
    elif tp:
        draw_top_sleeve(pen, tp, "near")
    elif o:  # 조끼만 입은 경우
        draw_top_sleeve(pen, dict(short=False, color=o["color"], pattern=None, sub="tee", rib=False), "near")
    for bg in bags[:1]:
        draw_bag(pen, bg, "front")
    draw_head(pen)
    filt = (f'<filter id="{uid}-hand" x="-5%" y="-5%" width="110%" height="110%"><feTurbulence type="fractalNoise" '
            f'baseFrequency="0.035" numOctaves="2" seed="7"/><feDisplacementMap in="SourceGraphic" scale="2.4"/></filter>')
    return (f'<svg viewBox="34 4 256 624" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="코디를 입은 캐릭터">'
            f'<defs>{filt}{"".join(pen.defs)}</defs><g filter="url(#{uid}-hand)">{"".join(pen.out)}</g></svg>')


if __name__ == "__main__":
    import json, pathlib, sys
    root = pathlib.Path(__file__).resolve().parent.parent
    closet = {c["id"]: c for c in json.loads((root / "closet" / "closet.json").read_text(encoding="utf-8"))}
    ids = sys.argv[1:] or ["outer-028", "top-117", "bottom-013", "shoes-027", "acc-001"]
    print(svg([closet[i] for i in ids]))
