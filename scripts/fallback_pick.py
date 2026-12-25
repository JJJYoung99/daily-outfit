#!/usr/bin/env python3
"""Backup picker: if Claude's nightly routine did not write tomorrow's day.json,
pick an outfit from the closet by weather + style rules so the page still updates.

Rules (user's taste): modern, achromatic first; at most ONE accent color per outfit.
"""
import datetime as dt, json, pathlib, random, urllib.request
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parent.parent
CLOSET = [i for i in json.loads((ROOT / "closet" / "closet.json").read_text(encoding="utf-8")) if not i.get("exclude")]
import sys; sys.path.insert(0, str(ROOT / "scripts"))
from usage import history, tier  # noqa: E402
USED, _ = history()
TIER_W = {"premium": 2.0, "designer": 1.8, "core": 1.4, "basic": 0.6}


def weighted(rnd, items, work=False):
    """좋아하는 브랜드·안 입은 옷일수록 잘 뽑히게: 브랜드 가중치 × 사용 횟수 역수."""
    ws = [TIER_W[tier(i)] * (3.0 if USED[i["id"]] == 0 else 1.0 / (1 + USED[i["id"]]))
          * (0.15 if i.get("comfort") == "low" else 1.0) * (0.15 if i.get("low_priority") else 1.0)
          * (0.15 if work and i.get("work_low") else 1.0) for i in items]
    return rnd.choices(items, weights=ws)[0]
NEUTRAL = {"black", "white", "gray", "lightgray", "charcoal", "ivory", "silver"}
WEEK = "월화수목금토일"
WMO = {0: "맑음", 1: "대체로 맑음", 2: "구름 조금", 3: "흐림", 45: "안개", 48: "안개", 51: "이슬비", 53: "이슬비", 55: "이슬비",
       61: "비", 63: "비", 65: "강한 비", 71: "눈", 73: "눈", 75: "많은 눈", 80: "소나기", 81: "소나기", 82: "강한 소나기", 95: "뇌우"}


def weather(day):
    url = ("https://api.open-meteo.com/v1/forecast?latitude=37.53&longitude=126.98&timezone=Asia%2FSeoul"
           f"&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code&start_date={day}&end_date={day}")
    with urllib.request.urlopen(url, timeout=20) as r:
        d = json.load(r)["daily"]
    return {"low": round(d["temperature_2m_min"][0]), "high": round(d["temperature_2m_max"][0]),
            "rain": int(d["precipitation_probability_max"][0] or 0), "summary": WMO.get(d["weather_code"][0], "흐림")}


def accents(items):
    return {i["color"] for i in items if i["color"] not in NEUTRAL}


def pick(w, weekday, seed, formal=None, avoid=()):
    """avoid: top/outer ids to skip so extra picks look different."""
    rnd = random.Random(seed)
    avg = (w["low"] + w["high"]) / 2
    rainy = w["rain"] >= 50
    if formal is None:
        formal = 2 if weekday < 5 else 1
    # 저가 니트(casual_only)는 아주 편한 휴일(formal 1)에만 쓴다.
    # no_work(근무일에 안 입는 옷)는 근무일(weekday < 5)에는 아예 빼고 고른다.
    by = lambda cat, f=lambda i: True: [i for i in CLOSET if i["cat"] == cat and f(i)
                                        and not (i.get("casual_only") and formal >= 2)
                                        and not (i.get("no_work") and weekday < 5)]
    sleeve = "s" if avg >= 22 else "l"
    tops = by("top", lambda i: i["sleeve"] == sleeve and i["sub"] not in ("tank",) and abs(i["formal"] - formal) <= 1 and i["id"] not in avoid)
    if avg < 15:
        tops = [i for i in tops if i["sub"] in ("knit", "shirt", "sweat", "hoodie", "longsleeve", "polo")]
    bottoms = by("bottom", lambda i: (i["sub"] != "shorts" or avg >= 25) and (i.get("season") != "summer" or avg >= 20) and abs(i["formal"] - formal) <= 1)
    want_warm = 3 if avg < 8 else 2 if avg < 15 else 1
    outers = by("outer", lambda i: i["warmth"] == want_warm and abs(i["formal"] - formal) <= 1 and i["id"] not in avoid) if avg < 20 else []
    shoes = by("shoes", lambda i: i["sub"] not in ("sport", "sandal") and (i["rain_ok"] or not rainy) and abs(i.get("formal", 2) - formal) <= 1)
    bags = by("acc", lambda i: i["sub"] == "bag" and abs(i.get("formal", 2) - formal) <= 1) or by("acc", lambda i: i["sub"] == "bag")
    for _ in range(400):
        combo = [weighted(rnd, tops), weighted(rnd, bottoms), weighted(rnd, shoes, work=weekday < 5)]
        if outers:
            combo.insert(1, weighted(rnd, outers))
            if combo[1].get("no_inner"):  # 안에 받쳐 입지 않는 가디건은 상의 없이 단독으로
                combo.pop(0)
        subs = {i["sub"] for i in combo}
        if "knit" in subs and subs & {"cardigan", "knitzip"}:  # 니트 이너 + 니트 가디건/집업 조합은 쓰지 않는다
            continue
        # 핏이 붙는 아우터(no_layer_inside) 안에는 얇은 티만: 니트·후드·맨투맨·셔츠를 넣지 않는다
        if outers and combo[1].get("no_layer_inside") and combo[0]["cat"] == "top" and combo[0]["sub"] in ("knit", "hoodie", "sweat", "shirt"):
            continue
        tiers = {tier(i) for i in combo}
        if (len(accents(combo)) <= 1 and max(i["formal"] for i in combo) - min(i["formal"] for i in combo) <= 1
                and tiers & {"premium", "designer"} and tiers != {"basic"}):
            return combo + [rnd.choice(bags)]
    return combo + [rnd.choice(bags)]


def work_status(day):
    """schedule/work.json 기준: True=근무, False=휴일, None=모름(일정표 밖)."""
    f = ROOT / "schedule" / "work.json"
    if not f.exists():
        return None, None
    sc = json.loads(f.read_text(encoding="utf-8"))
    d = day.isoformat()
    if d in sc.get("work", {}):
        return True, sc["work"][d]
    if any(c["from"] <= d <= c["to"] for c in sc.get("covered", [])):
        return False, None
    return None, None


def main():
    now = dt.datetime.now(ZoneInfo("Asia/Seoul"))
    tmr = (now + dt.timedelta(days=1)).date()
    out = ROOT / "days" / tmr.isoformat() / "day.json"
    if out.exists():
        print("already exists", out)
        return
    w = weather(tmr.isoformat())
    known, kind = work_status(tmr)
    work = tmr.weekday() < 5 if known is None else known
    wd = 0 if work else 6  # pick()은 요일로 근무/휴일을 가르므로 근무일정에 맞춰 넘긴다
    label = ("근무 (늦게 끝나는 날)" if kind == "night" else "근무") if work else "휴일 외출"
    src = "근무 일정표를 보고 정했어요." if known is not None else "근무 일정표에 없는 날이라 요일로 추정했어요."
    # 6개 모두 day.json에 써서 illustrate.py가 전부 캐릭터로 그리게 한다(2026-12-25 사용자: 자동 조합의 옛 캐릭터 X)
    combos, avoid, seen = [], set(), set()
    for k in range(40):
        if len(combos) >= 6:
            break
        cb = pick(w, wd, tmr.toordinal() + 7 * k, avoid=avoid)
        key = frozenset(i["id"] for i in cb if i["cat"] != "acc")
        if key in seen:
            continue
        seen.add(key)
        combos.append(cb)
        avoid |= {i["id"] for i in cb if i["cat"] in ("top", "outer")}
    a = combos[0]
    gap = w["high"] - w["low"]
    note = f"최저 {w['low']}°, 최고 {w['high']}°예요." + (" 일교차가 커서 겉옷을 챙기세요." if gap >= 8 else "") + (" 비 소식이 있어 가죽이나 고무 밑창 신발로 골랐어요." if w["rain"] >= 50 else "")
    mk = lambda combo: [{"id": i["id"], "note": ""} for i in combo]
    title = lambda combo: " + ".join(i["name"] for i in combo[:2])
    day = {"date": tmr.isoformat(), "weekday": WEEK[tmr.weekday()],
           "weather": {"place": "서울", **w, "note": note},
           "tpo": {"label": label, "source": "오늘은 자동 백업 추천이에요. " + src},
           "outfits": [{"pick": True, "title": title(a), "why": "무채색 위주에 포인트 컬러는 하나까지만 쓰는 기준으로 날씨에 맞춰 골랐어요.", "items": mk(a)}]
                      + [{"pick": False, "title": title(cb), "why": "같은 기준의 다른 조합이에요.", "items": mk(cb)} for cb in combos[1:]],
           "no_auto": True,
           "refs": []}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(day, ensure_ascii=False, indent=1), encoding="utf-8")
    print("fallback written", out)


if __name__ == "__main__":
    main()
