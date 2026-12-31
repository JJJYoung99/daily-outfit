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
from rules import combo_problems, strict_combo_problems  # noqa: E402
rules_combo = lambda c: combo_problems(c) + strict_combo_problems(c)  # noqa: E731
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
            "rain": int(d["precipitation_probability_max"][0] or 0), "summary": WMO.get(d["weather_code"][0], "흐림"),
            "snow": d["weather_code"][0] in (71, 73, 75, 77, 85, 86)}


def accents(items):
    return {i["color"] for i in items if i["color"] not in NEUTRAL}


BROWNS = {"brown", "darkbrown", "camel", "beige", "khaki", "taupe"}
LIGHTS = {"ivory", "cream", "white", "beige"}


def bad_combo(combo):
    """ROUTINE.md 색 규칙 중 코드로 확인할 수 있는 것(2026-12-26 사용자: 이런 코디가 다시 나오지 않게)."""
    outer = next((i for i in combo if i["cat"] == "outer"), None)
    bottom = next((i for i in combo if i["cat"] == "bottom"), None)
    tops = [i for i in combo if i["cat"] == "top"]
    if outer and bottom:
        if outer["color"] == "navy" and bottom["color"] in BROWNS:  # 네이비 아우터 + 브라운 하의 X(12/26)
            return True
        if outer["color"] == "navy" and bottom["color"] in LIGHTS:  # 네이비·아이보리 대비 X(사용자 공식)
            return True
        if outer["id"] == "outer-029" and bottom["color"] in {"black", "teal", "bluegreen"}:  # 브라운 무스탕 + 블랙·청록 하의 X
            return True
        if outer["color"] == "black" and any(t["color"] in LIGHTS for t in tops):  # 밝은 이너엔 블랙 말고 차콜·그레이 아우터
            return True
        if outer.get("thin_inner_only") and any(t.get("warmth", 2) >= 3 or t["sub"] in ("hoodie", "sweat") for t in tops):
            return True  # PRADA 경량 패딩처럼 카라에 힘 있는 아우터 안엔 얇은 니트·티만
    return False


def pick(w, weekday, seed, formal=None, avoid=(), bag=True):
    """avoid: top/outer/bottom ids to skip so extra picks look different (and recent days are not repeated)."""
    rnd = random.Random(seed)
    avg = (w["low"] + w["high"]) / 2
    rainy = w["rain"] >= 50 or w.get("snow", False)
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
    if avg < 8:  # 추운 날 셔츠·긴팔 티 한 장만 입는 코디 X(실내에서 아우터를 벗으면 춥다) → 니트·스웨트만
        tops = [i for i in tops if i["sub"] in ("knit", "sweat", "hoodie")] or tops
    bottoms = by("bottom", lambda i: (i["sub"] != "shorts" or avg >= 25) and (i.get("season") != "summer" or avg >= 20) and abs(i["formal"] - formal) <= 1 and i["id"] not in avoid)
    want_warm = 3 if avg < 8 else 2 if avg < 15 else 1
    outers = (by("outer", lambda i: i["warmth"] == want_warm and abs(i["formal"] - formal) <= 1 and i["id"] not in avoid)
              or by("outer", lambda i: i["warmth"] == want_warm and abs(i["formal"] - formal) <= 1)) if avg < 20 else []  # 추운 날 아우터가 빠지는 일 X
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
        if bad_combo(combo) or rules_combo(combo):
            continue
        tiers = {tier(i) for i in combo}
        if (len(accents(combo)) <= 1 and max(i["formal"] for i in combo) - min(i["formal"] for i in combo) <= 1
                and tiers & {"premium", "designer"} and tiers != {"basic"}):
            return combo + ([rnd.choice(bags)] if bag else [])
    return None  # 규칙을 다 지키는 조합이 없으면 억지로 내지 않는다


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
    # 20:40 예약이 몇 시간 늦게(자정 넘어) 도는 일이 있다(2026-12-26 02:58 실행 → 모레 날짜를 채움).
    # 정오 전 실행은 전날 밤 실행으로 보고 '오늘'을 대상으로 한다(이미 있으면 아무것도 안 한다).
    tmr = ((now - dt.timedelta(hours=12)) + dt.timedelta(days=1)).date()
    out = ROOT / "days" / tmr.isoformat() / "day.json"
    if out.exists():
        print("already exists", out)
        return
    import rules
    if tmr.isoformat() >= rules.GATE_FROM:
        # 백업은 일정(자리·나이대)과 레퍼런스를 확인할 수 없다 → 규칙 검사를 통과할 수 없으니 쓰지 않는다
        print("fallback: 일정·레퍼런스를 확인할 수 없어 자동 추천을 쓰지 않음(rules.py)")
        return
    w = weather(tmr.isoformat())
    known, kind = work_status(tmr)
    work = tmr.weekday() < 5 if known is None else known
    wd = 0 if work else 6  # pick()은 요일로 근무/휴일을 가르므로 근무일정에 맞춰 넘긴다
    label = ("근무 (늦게 끝나는 날)" if kind == "night" else "근무") if work else "휴일 외출"
    src = "근무 일정표를 보고 정했어요." if known is not None else "근무 일정표에 없는 날이라 요일로 추정했어요."
    # 6개 모두 day.json에 써서 illustrate.py가 전부 캐릭터로 그리게 한다(2026-12-25 사용자: 자동 조합의 옛 캐릭터 X)
    # 최근 3일 추천(pick)에 쓴 아우터·상의·하의는 다시 쓰지 않는다(ROUTINE.md 재탕 금지)
    recent = set()
    for back in (1, 2, 3):
        f = ROOT / "days" / (tmr - dt.timedelta(days=back)).isoformat() / "day.json"
        if f.exists():
            for o in json.loads(f.read_text(encoding="utf-8")).get("outfits", []):
                if o.get("pick"):
                    recent |= {it["id"] for it in o["items"] if not it["id"].startswith(("shoes", "acc"))}
    ev = ""
    ef = ROOT / "schedule" / "events.json"
    if ef.exists():
        ev = json.loads(ef.read_text(encoding="utf-8")).get("events", {}).get(tmr.isoformat(), "")
    bag = (not work) or any(k in ev for k in ("약속", "짐", "모임"))  # 근무일엔 가방 X, 퇴근 후 일정·짐이 있으면 O
    combos, avoid, seen = [], set(recent), set()
    for k in range(60):
        if len(combos) >= 6:
            break
        cb = pick(w, wd, tmr.toordinal() + 7 * k, avoid=avoid, bag=bag)
        if cb is None:
            continue
        key = frozenset(i["id"] for i in cb if i["cat"] != "acc")
        if key in seen:
            continue
        seen.add(key)
        combos.append(cb)
        avoid |= {i["id"] for i in cb if i["cat"] in ("top", "outer", "bottom")}  # 6개 안에서 하의도 겹치지 않게
    if not combos:
        print("fallback: 규칙을 지키는 조합이 없어 쓰지 않음")
        return
    w.pop("snow", None)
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
