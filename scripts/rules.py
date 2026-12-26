#!/usr/bin/env python3
"""꼭 지킬 규칙 검사기(2026-12-26 사용자: "규칙을 지키지 않았어요"가 다시 나올 수 없게, 안 지키면 실행조차 안 되게).

build.py가 페이지를 만들기 전에 이 검사를 돌린다. GATE_FROM 이후 날짜에 하나라도 어긋나면
SystemExit로 빌드가 멈춰서 페이지가 올라가지 않는다. 백업 추천(fallback_pick.py)도 같은 규칙을 쓴다.

손으로 짜는 코디·채팅 추천도 먼저 돌려 본다:
  python3 scripts/rules.py days/2026-12-28/day.json      # 하루치 전체 검사
  python3 scripts/rules.py combo outer-038 top-020 bottom-042   # 조합 하나 검사(겹쳐 입기·색)

day.json에 있어야 하는 것(GATE_FROM 이후):
  tpo.checked  : 무엇을 언제 보고 일정을 확인했는지(예: "캘린더·근무표 확인 12/27 21:00")
  tpo.events   : [{time, kind, ages, dress}] 그날 가는 자리마다 하나씩
                 kind = 가는 자리 종류(근무, 운동, 식사 약속, 놀러 감, 모임, 데이트, 외출, 일정 없음 …)
                 ages = 오는 사람 나이대. 모르면 지어내지 말고 "확인 못 함"
                 dress = 그 자리 차림(실내·아우터 벗음·단정/편하게 …)
  outfits[].for: 이 코디가 어느 자리용인지(tpo.events의 kind, 여러 개면 목록, 하루 전체면 "전체")
  outfits[].ref: 어디서 뭘 보고 짰는지. src(유튜브·인스타그램·웹툰·룩북 등 출처) + map(옷별 대조표)
  schedule/events.json에 그 날짜 줄이 있어야 한다(일정을 확인해 적었다는 기록).
공개 저장소라 사람 이름·가게 이름·정확한 장소는 적지 않는다.
"""
import datetime as dt, json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
GATE_FROM = "2026-12-28"  # 이 날짜부터 모든 규칙을 강제한다(그 전 날짜는 이미 지난 코디라 그대로 둔다)

BROWNS = {"brown", "darkbrown", "camel", "beige", "khaki", "taupe"}
LIGHTS = {"ivory", "cream", "white", "beige"}
THIN_SUBS = {"tee", "longsleeve", "tank"}
CASUAL_INNER = {"hoodie", "sweat"}
REF_KINDS = ("유튜브", "youtube", "인스타", "instagram", "웹툰", "룩북", "lookbook", "핀터레스트", "pinterest",
             "블로그", "무신사", "29cm", "매거진", "http")
UNKNOWN_AGE = "확인 못 함"


def load_closet():
    return {i["id"]: i for i in json.loads((ROOT / "closet" / "closet.json").read_text(encoding="utf-8"))}


def load_events():
    f = ROOT / "schedule" / "events.json"
    return json.loads(f.read_text(encoding="utf-8")).get("events", {}) if f.exists() else {}


def combo_problems(items):
    """옷 조합 하나의 겹쳐 입기·색 규칙(ROUTINE.md). items = 옷장 항목 목록."""
    bad = []
    outers = [i for i in items if i["cat"] == "outer"]
    tops = [i for i in items if i["cat"] == "top"]
    bottom = next((i for i in items if i["cat"] == "bottom"), None)
    for o in outers:
        if o.get("no_layer_inside"):
            thick = [t["name"] for t in tops if t["sub"] not in THIN_SUBS]
            if thick:
                bad.append(f'{o["name"]}은 핏이 붙어 안에 얇은 티만 돼요(넣은 것: {", ".join(thick)})')
        if o.get("thin_inner_only"):
            thick = [t["name"] for t in tops if t.get("warmth", 2) >= 3 or t["sub"] in CASUAL_INNER]
            if thick:
                bad.append(f'{o["name"]} 안에는 얇은 이너만 돼요(넣은 것: {", ".join(thick)})')
        if o["sub"] == "coat" and not o.get("fits_hood_inner"):
            hood = [t["name"] for t in tops if t["sub"] in CASUAL_INNER]
            if hood:
                bad.append(f'후드·맨투맨 이너는 오버핏 코트(fits_hood_inner)와만 돼요: {o["name"]} + {", ".join(hood)}')
        if o.get("no_inner") and tops:
            bad.append(f'{o["name"]}은 안에 받쳐 입지 않아요')
        if bottom:
            if o["color"] == "navy" and bottom["color"] in BROWNS:
                bad.append(f'네이비 아우터 + 브라운 하의 X: {o["name"]} + {bottom["name"]}')
            if o["color"] == "navy" and bottom["color"] in LIGHTS:
                bad.append(f'네이비·아이보리 대비 X: {o["name"]} + {bottom["name"]}')
            if o["id"] == "outer-029" and bottom["color"] in {"black", "teal", "bluegreen"}:
                bad.append(f'브라운 무스탕 + 블랙·청록 하의 X: {bottom["name"]}')
        if o["color"] == "black" and any(t["color"] in LIGHTS for t in tops):
            bad.append(f'블랙 아우터 안에 밝은 이너 X(차콜·그레이 아우터로): {o["name"]}')
    for t in tops:
        if t.get("no_layer_inside") and len(tops) > 1:
            bad.append(f'{t["name"]}은 핏이 붙어 다른 상의와 겹쳐 입지 않아요')
    subs = {i["sub"] for i in items}
    if "knit" in subs and subs & {"cardigan", "knitzip"}:
        bad.append("니트 이너 + 니트 가디건·집업 X")
    return bad


def day_problems(d, closet=None, events=None, days_by_date=None):
    """하루치(day.json) 검사. 어긋난 것 목록을 돌려준다(빈 목록이면 통과)."""
    closet = closet or load_closet()
    events = load_events() if events is None else events
    date, bad = d["date"], []
    tpo = d.get("tpo") or {}
    # 1) 일정을 봤다는 기록
    if date not in events:
        bad.append("schedule/events.json에 이 날짜 일정이 없음(캘린더·근무표를 보고 먼저 적기)")
    if not str(tpo.get("checked", "")).strip():
        bad.append("tpo.checked 없음(무엇을 보고 일정을 확인했는지)")
    evs = tpo.get("events") or []
    if not evs:
        bad.append("tpo.events 없음(가는 자리마다 종류·나이대·차림)")
    kinds = set()
    for k, e in enumerate(evs, 1):
        for f in ("time", "kind", "ages", "dress"):
            if not str(e.get(f, "")).strip():
                bad.append(f"tpo.events #{k}: {f} 없음" + (f' (모르면 "{UNKNOWN_AGE}")' if f == "ages" else ""))
        kinds.add(e.get("kind"))
    # 2) 코디마다: 어느 자리용인지, 어디서 보고 짰는지, 옷장 규칙
    bottoms = {}
    for n, o in enumerate(d.get("outfits", []), 1):
        tag = f'#{n} {o.get("title", "")[:24]}'
        fr = o.get("for")
        fr = [fr] if isinstance(fr, str) else (fr or [])
        if not fr:
            bad.append(f"{tag}: for 없음(어느 자리용인지)")
        for x in fr:
            if x != "전체" and x not in kinds:
                bad.append(f'{tag}: for "{x}"가 tpo.events에 없는 자리')
        r = o.get("ref") or {}
        src = str(r.get("src", ""))
        if not src.strip():
            bad.append(f"{tag}: ref.src 없음(어디서 뭘 보고 짰는지)")
        elif not any(k in src.lower() for k in REF_KINDS):
            bad.append(f'{tag}: ref.src에 출처 종류(유튜브·인스타그램·웹툰·룩북·링크)가 없음: "{src[:30]}"')
        if not r.get("map"):
            bad.append(f"{tag}: ref.map(옷별 대조표) 없음")
        items = []
        for it in o.get("items", []):
            c = closet.get(it["id"])
            if not c:
                bad.append(f'{tag}: 옷장에 없는 옷 {it["id"]}')
            elif c.get("exclude"):
                bad.append(f'{tag}: 빼 둔 옷 {c["name"]}({c["exclude"]})')
            else:
                items.append(c)
        bad += [f"{tag}: {p}" for p in combo_problems(items)]
        for c in items:
            if c["cat"] == "bottom":
                if c["id"] in bottoms:
                    bad.append(f'{tag}: 하의 {c["name"]}가 #{bottoms[c["id"]]}와 겹침')
                bottoms.setdefault(c["id"], n)
        if all(e.get("kind") == "근무" for e in evs) and evs and any(c.get("sub") == "bag" for c in items):
            bad.append(f"{tag}: 근무만 있는 날엔 가방 X")
        # 3) 최근 3일 추천에 쓴 아우터·상의·하의 다시 쓰지 않기(추천 코디만)
        if o.get("pick") and days_by_date:
            base = dt.date.fromisoformat(date)
            for back in (1, 2, 3):
                p = days_by_date.get((base - dt.timedelta(days=back)).isoformat())
                for po in (p or {}).get("outfits", []):
                    if po.get("pick"):
                        again = {it["id"] for it in po["items"]} & {c["id"] for c in items if c["cat"] in ("outer", "top", "bottom")}
                        for a in sorted(again):
                            bad.append(f'{tag}: {closet[a]["name"]}를 {back}일 전 추천에도 씀')
    return bad


def check_days(days):
    """build.py가 부른다. GATE_FROM 이후 날짜가 하나라도 어긋나면 빌드를 멈춘다."""
    closet, events = load_closet(), load_events()
    by = {d["date"]: d for d in days}
    msgs = []
    for d in days:
        if d["date"] < GATE_FROM:
            continue
        msgs += [f'{d["date"]} {p}' for p in day_problems(d, closet, events, by)]
    if msgs:
        raise SystemExit("규칙 검사 실패(페이지를 만들지 않아요):\n" + "\n".join(msgs))


def _all_days():
    out = {}
    for f in (ROOT / "days").glob("*/day.json"):
        d = json.loads(f.read_text(encoding="utf-8"))
        out[d["date"]] = d
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "combo":
        cl = load_closet()
        probs = combo_problems([cl[x] for x in a[1:]])
    elif a:
        d = json.loads(pathlib.Path(a[0]).read_text(encoding="utf-8"))
        days = _all_days(); days[d["date"]] = d
        probs = day_problems(d, days_by_date=days)
    else:
        sys.exit(__doc__)
    print("\n".join(probs) if probs else "통과")
    sys.exit(1 if probs else 0)
