#!/usr/bin/env python3
"""꼭 지킬 규칙 검사기(2026-12-26 사용자: "규칙을 지키지 않았어요"가 다시 나올 수 없게, 안 지키면 실행조차 안 되게).

build.py가 페이지를 만들기 전에 이 검사를 돌린다. GATE_FROM 이후 날짜에 하나라도 어긋나면
SystemExit로 빌드가 멈춰서 페이지가 올라가지 않는다. 백업 추천(fallback_pick.py)도 같은 규칙을 쓴다.

손으로 짜는 코디·채팅 추천도 먼저 돌려 본다:
  python3 scripts/rules.py days/2026-12-28/day.json      # 하루치 전체 검사
  python3 scripts/rules.py combo outer-038 top-020 bottom-042 shoes-005 \
      --event "놀러 감" --ages "20대 후반" --ref "인스타그램 ○○ 게시물" \
      --src "기상청 시간별 예보" --at "2026-12-27 20:00" --feels -2 --precip 60
      # 채팅 추천용. 자리·나이대·레퍼런스·날씨가 하나라도 빠지면 통과 못 함.
      # 이 컴퓨터에서 돌리면 코디 관련 메모리(체감온도·두께·옷 취향·일정)를 먼저 화면에 띄운다.

day.json에 있어야 하는 것(GATE_FROM 이후):
  tpo.checked  : 무엇을 언제 보고 일정을 확인했는지(예: "캘린더·근무표 확인 12/27 21:00")
  tpo.events   : [{time, kind, ages, dress, weather}] 그날 가는 자리마다 하나씩
                 weather = {src, at, feels, precip}: 어디 예보를(기상청 시간별 예보 등) 보고,
                 그 자리에 나가는 날짜·시각(at)의 체감온도(feels, 숫자)·강수확률(precip, 숫자)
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
# 나중에 생긴 사유(잃어버림·남 줌 등)는 지난 날짜 코디까지 막지 않는다.
AFTER_THE_FACT = {"lost", "given_away", "removed", "tight_fit", "banned", "fit"}
# 2026-12-31 사용자: "이 규칙들 항상 있잖아" — 말로만 하던 조합 규칙을 이 날짜부터 강제한다(지난 날짜는 그대로 둔다).
STRICT_FROM = "2026-12-31"
MAX_OUTFITS = 4          # 하루 코디는 3개 안팎(쌓지 말고 바꾼다)
MAX_SAME_PER_DAY = 2     # 같은 아우터·상의·하의·신발은 하루 코디 2개까지(compare 코디 제외)
SHOE_PICK_GAP = 2        # 추천 신발은 직전 2일 추천과 다르게
BAD_PAIRS = {  # 사용자가 직접 '안 어울린다'고 한 짝
    ("top-117", "outer-black/gray"): "오트밀 골지 모크넥 + 블랙·그레이 코트 X(12/19)",
}
TOP036_BAD_OUTERS = {"outer-021", "outer-004", "outer-039", "outer-025"}  # 블루그레이 셔츠와 안 어울림(12/21)


def _today():
    import datetime as _d
    return (_d.datetime.utcnow() + _d.timedelta(hours=9)).strftime("%Y-%m-%d")
# 웜·쿨 톤(2026-12-21·12-30 사용자: "웜톤 쿨톤 맞춰야지"). 블랙·화이트·그레이·차콜은 중립이라 어디에나 된다.
WARM = {"brown", "darkbrown", "camel", "beige", "khaki", "taupe", "ivory", "cream", "oatmeal", "olive", "red", "pink"}
COOL = {"navy", "blue", "lightblue", "skyblue", "bluegray", "near-black indigo", "muted teal blue", "teal", "darkgreen", "greengray"}
CASUAL_INNER = {"hoodie", "sweat"}
REF_KINDS = ("유튜브", "youtube", "인스타", "instagram", "웹툰", "룩북", "lookbook", "핀터레스트", "pinterest",
             "블로그", "무신사", "29cm", "매거진", "http")
UNKNOWN_AGE = "확인 못 함"
COLD_FEELS = 0      # 체감 0도 이하면 warmth 3 아우터 필수(기준값은 Claude가 정함, ROUTINE: 평균 8도 미만 warmth 3)
RAIN_PRECIP = 50    # 강수확률 50% 이상이면 rain_ok 신발만
MEMORY_DIR = next((m.parent for m in (pathlib.Path.home() / ".claude" / "projects").glob("*/memory/outfit-always-check-calendar.md")),
                  pathlib.Path("/nonexistent"))
MEMORY_FILES = ("outfit-always-check-calendar.md", "outfit-check-feels-like-temp.md", "prefers-thick-fabric.md",
                "acloset-outfit-preferences.md", "no-sloppy-answers-check-history.md")


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def weather_problems(w, items=None):
    """자리별 날씨 검사. w = {src, at, feels, precip}. items를 주면 옷이 그 날씨에 맞는지도 본다."""
    w, bad = w or {}, []
    for f, what in (("src", "어느 예보를 봤는지"), ("at", "그 자리에 나가는 날짜·시각")):
        if not str(w.get(f, "")).strip():
            bad.append(f"날씨 {f} 없음({what})")
    feels, precip = _num(w.get("feels")), _num(w.get("precip"))
    if feels is None:
        bad.append("날씨 feels(체감온도 숫자) 없음")
    if precip is None:
        bad.append("날씨 precip(강수확률 숫자) 없음")
    if items is not None:
        if feels is not None and feels <= COLD_FEELS and not any(i["cat"] == "outer" and i.get("warmth", 0) >= 3 for i in items):
            bad.append(f"체감 {feels:g}도인데 두꺼운 아우터(warmth 3)가 없음")
        if precip is not None and precip >= RAIN_PRECIP:
            wet = [i["name"] for i in items if i["cat"] == "shoes" and not i.get("rain_ok")]
            if wet:
                bad.append(f"강수확률 {precip:g}%인데 비·눈에 약한 신발: {', '.join(wet)}")
    return bad


def show_memory():
    """이 컴퓨터에서 돌리면 코디 메모리를 먼저 보여 준다(메모리를 안 보고 짜는 일 방지). 클라우드에선 없음."""
    if not MEMORY_DIR.exists():
        return
    print("=== 코디 메모리(먼저 읽기) ===")
    for f in MEMORY_FILES:
        p = MEMORY_DIR / f
        if p.exists():
            body = p.read_text(encoding="utf-8").split("---", 2)[-1].strip()
            print(f"--- {f}\n{body}\n")
    print("=== 메모리 끝 ===\n")


def load_closet():
    return {i["id"]: i for i in json.loads((ROOT / "closet" / "closet.json").read_text(encoding="utf-8"))}


def load_events():
    f = ROOT / "schedule" / "events.json"
    return json.loads(f.read_text(encoding="utf-8")).get("events", {}) if f.exists() else {}


def strict_combo_problems(items):
    """2026-12-31부터: 사용자가 말로 금지한 조합(메모리에만 있던 것)을 코드로."""
    bad = []
    outers = [i for i in items if i["cat"] == "outer"]
    tops = [i for i in items if i["cat"] == "top"]
    bottom = next((i for i in items if i["cat"] == "bottom"), None)
    body = outers + tops + ([bottom] if bottom else [])
    cols = {i["color"] for i in body}
    if cols and cols <= {"black", "white"} and "white" in cols:
        bad.append("모나미룩 X(블랙+화이트만): 그레이·차콜·브라운·네이비 중간 톤을 섞기(12/9)")
    inner = tops + ([bottom] if bottom else [])
    if inner and all(i["color"] == "black" for i in inner):
        bad.append("코트 벗으면 올블랙 X(실내): 상의나 하의 하나는 차콜·그레이 등으로(12/9)")
    # 브이넥 니트 안에 V 사이로만 보이는 흰 티는 레이어드로 치지 않는다(2027-01-01 사용자: "안에 흰 티는 어디갔어 넣어야지")
    vneck_peek = (len(tops) == 2 and any(t["sub"] == "knit" and "브이넥" in t["name"] for t in tops)
                  and any(t["sub"] in THIN_SUBS and t["color"] == "white" for t in tops))
    if len(tops) > 1 and not vneck_peek:  # 2026-12-31 사용자: "전부 레이어드네, 태하가 그렇게 입나?" → 상의는 한 장
        bad.append("레이어드 X: 상의는 한 장만(태하처럼 셔츠 한 장 또는 니트 한 장, 12/31)")
    if any(t["sub"] == "knit" and "브이넥" in t["name"] for t in tops) and any(t["sub"] == "shirt" for t in tops):
        bad.append("브이넥 + 셔츠 깃 레이어드 X(태하 룩 아님, 12/30)")
    if any(t["id"] == "top-117" for t in tops) and any(o["color"] in {"black", "gray", "charcoal", "darkgray"} for o in outers):
        bad.append("오트밀 골지 모크넥 + 블랙·그레이 아우터 X(12/19)")
    if any(t["id"] == "top-036" for t in tops) and any(o["id"] in TOP036_BAD_OUTERS for o in outers):
        bad.append("블루그레이 셔츠 + 네이비 퀼팅·그레이 코트·렉토 레더·블랙 싱글 X(12/21)")
    if any(t["color"] in {"cream", "ivory"} and t["sub"] == "knit" for t in tops) and any(o["color"] == "black" and o["sub"] in {"blazer", "jacket"} for o in outers):
        bad.append("크림·아이보리 니트 + 블랙 재킷 X(11/26)")
    return bad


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
        # 니트 안에 받쳐 V 사이로만 보이는 흰 티는 괜찮다(2026-12-28 사용자: "흰티는 그대로 둬야지")
        light = [t for t in tops if t["color"] in LIGHTS]
        peek = light and all(t["sub"] in THIN_SUBS for t in light) and any(t["color"] not in LIGHTS and t["sub"] == "knit" for t in tops)
        if o["color"] == "black" and light and not peek:
            bad.append(f'블랙 아우터 안에 밝은 이너 X(차콜·그레이 아우터로): {o["name"]}')
    body = tops + ([bottom] if bottom else [])
    warm = [i["name"] for i in body if i["color"] in WARM]
    cool = [i["name"] for i in body if i["color"] in COOL]
    if warm and cool:
        bad.append(f'웜·쿨 톤 섞임 X(상의·하의 톤을 맞춘다): 웜 {", ".join(warm)} + 쿨 {", ".join(cool)}')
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
        bad += [f"tpo.events #{k}: {p}" for p in weather_problems(e.get("weather"))]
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
            elif c.get("exclude") and not (c["exclude"] in AFTER_THE_FACT and d["date"] < _today()):
                bad.append(f'{tag}: 빼 둔 옷 {c["name"]}({c["exclude"]})')
            else:
                items.append(c)
        bad += [f"{tag}: {p}" for p in combo_problems(items)]
        if date >= STRICT_FROM:
            bad += [f"{tag}: {p}" for p in strict_combo_problems(items)]
            if any(c["sub"] == "shirt" for c in items if c["cat"] == "top") and "tuck" not in str(o.get("draw", "")).lower():
                bad.append(f"{tag}: 셔츠는 바지 안에 넣어 입기(draw에 tucked 명시, 12/19)")
            if date[5:7] in ("10", "11", "12", "01", "02", "03", "04"):
                bad += [f'{tag}: 얇은 여름 밴딩 바지 겨울 X: {c["name"]}' for c in items if c.get("summer_only")]
            if "근무" in fr:  # 2026-12-31 사용자: AMI 코트는 출근할 때 너무 커서 입기 힘듦
                bad += [f'{tag}: {c["name"]}은 출근용 X(no_commute)' for c in items if c.get("no_commute")]
            if evs and all(e.get("kind") == "근무" for e in evs):
                bad += [f'{tag}: 약속 없는 근무일엔 {c["name"]} X(no_work)' for c in items if c.get("no_work")]
        for e in evs:  # 이 코디가 가는 자리마다 그 시각 날씨로 옷을 검사
            if e.get("kind") in fr or "전체" in fr:
                # 사용자가 직접 요청한 얇은 아우터 코디는 cold_note(추위 대책)를 적으면 warmth 3 검사만 건너뛴다(2026-12-28 레더 재킷 요청)
                bad += [f'{tag} ({e.get("kind")}): {p}' for p in weather_problems(e.get("weather"), items)
                        if not p.startswith("날씨 ") and not (o.get("cold_note") and "warmth 3" in p)]
        for c in items:
            if c["cat"] == "bottom":
                # 사용자가 '아우터만 바꿔 보여 줘'처럼 비교를 요청한 코디(compare)는 같은 바지를 써도 된다(2026-12-28)
                if c["id"] in bottoms and not o.get("compare"):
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
                        # 아우터가 모자랄 때(긴 코트가 하나뿐 등) repeat_ok에 이유를 적으면 아우터만 다시 쓸 수 있다
                        cats = ("top", "bottom") if (o.get("repeat_ok") and date >= STRICT_FROM) else ("outer", "top", "bottom")
                        again = {it["id"] for it in po["items"]} & {c["id"] for c in items if c["cat"] in cats}
                        for a in sorted(again):
                            bad.append(f'{tag}: {closet[a]["name"]}를 {back}일 전 추천에도 씀')
    if date >= STRICT_FROM:
        bad += strict_day_problems(d, closet, days_by_date)
    return bad


def strict_day_problems(d, closet, days_by_date=None):
    """하루 단위 규칙(2026-12-31~): 개수, 니트만 X, 같은 옷 반복, 신발 돌려 쓰기."""
    bad, outs = [], d.get("outfits", [])
    if len(outs) > MAX_OUTFITS:
        bad.append(f"코디가 {len(outs)}개: 하루 {MAX_OUTFITS}개까지(쌓지 말고 바꾸기)")
    def tops_of(o):
        return [closet[i["id"]] for i in o.get("items", []) if i["id"] in closet and closet[i["id"]]["cat"] == "top"]
    knit_only = [o for o in outs if tops_of(o) and all(t["sub"] in {"knit", "polo"} for t in tops_of(o))]
    def shirt_or_v(o):  # 12/30 사용자: "셔츠 레이어드나 브이넥 활용"
        ts = tops_of(o)
        return any(t["sub"] == "shirt" or "브이넥" in t["name"] for t in ts)
    if outs and not any(shirt_or_v(o) for o in outs):
        bad.append("셔츠나 브이넥 코디가 하나도 없음(니트만 계속 X, 12/30)")
    if len(knit_only) * 2 > len(outs):
        bad.append(f"니트만 입은 코디가 {len(knit_only)}/{len(outs)}개: 절반 이하로(12/30)")
    from collections import Counter
    cnt = Counter(i["id"] for o in outs if not o.get("compare") for i in o.get("items", [])
                  if i["id"] in closet and closet[i["id"]]["cat"] in ("outer", "top", "bottom", "shoes"))
    bad += [f'{closet[x]["name"]}가 하루 코디 {n}개에 반복(최대 {MAX_SAME_PER_DAY})' for x, n in cnt.items() if n > MAX_SAME_PER_DAY]
    if days_by_date:
        base = dt.date.fromisoformat(d["date"])
        for o in outs:
            if not o.get("pick"):
                continue
            mine = {i["id"] for i in o["items"] if closet.get(i["id"], {}).get("cat") == "shoes"}
            for back in range(1, SHOE_PICK_GAP + 1):
                p = days_by_date.get((base - dt.timedelta(days=back)).isoformat()) or {}
                for po in p.get("outfits", []):
                    if po.get("pick"):
                        for x in mine & {i["id"] for i in po["items"]}:
                            bad.append(f'추천 신발 {closet[x]["name"]}를 {back}일 전 추천에도 씀')
    if outs and not any(o.get("pick") for o in outs):
        bad.append("추천(pick) 코디가 없음")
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
        import argparse
        ap = argparse.ArgumentParser(prog="rules.py combo")
        ap.add_argument("ids", nargs="+")
        for f in ("event", "ages", "ref", "src", "at", "feels", "precip"):
            ap.add_argument("--" + f, default="")
        o = ap.parse_args(a[1:])
        show_memory()
        cl = load_closet()
        miss = [x for x in o.ids if x not in cl]
        items = [cl[x] for x in o.ids if x in cl]
        probs = [f"옷장에 없는 옷 {x}" for x in miss] + [f'빼 둔 옷 {i["name"]}' for i in items if i.get("exclude")]
        probs += [f"--{f} 없음({w})" for f, w in (("event", "어느 자리용인지"), ("ages", '오는 사람 나이대, 모르면 "확인 못 함"'),
                                                 ("ref", "어디서 뭘 보고 짰는지")) if not getattr(o, f).strip()]
        if o.ref.strip() and not any(k in o.ref.lower() for k in REF_KINDS):
            probs.append("--ref에 출처 종류(유튜브·인스타그램·웹툰·룩북·링크)가 없음")
        probs += combo_problems(items) + strict_combo_problems(items)
        probs += weather_problems({"src": o.src, "at": o.at, "feels": o.feels, "precip": o.precip}, items)
    elif a:
        d = json.loads(pathlib.Path(a[0]).read_text(encoding="utf-8"))
        days = _all_days(); days[d["date"]] = d
        probs = day_problems(d, days_by_date=days)
    else:
        sys.exit(__doc__)
    print("\n".join(probs) if probs else "통과")
    sys.exit(1 if probs else 0)
