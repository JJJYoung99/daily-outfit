#!/usr/bin/env python3
"""오늘~모레 서울 시간별 예보를 schedule/weather.json에 저장한다.
클라우드 루틴 환경은 날씨 사이트가 막혀 있어서(2026-12-28 실패), 접속이 되는 GitHub Actions가 저녁에 미리 저장해 둔다."""
import datetime as dt, json, pathlib, urllib.request
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parent.parent
now = dt.datetime.now(ZoneInfo("Asia/Seoul"))
start, end = now.date(), now.date() + dt.timedelta(days=2)
url = ("https://api.open-meteo.com/v1/forecast?latitude=37.53&longitude=126.98&timezone=Asia%2FSeoul"
       "&hourly=temperature_2m,apparent_temperature,precipitation_probability,weather_code"
       "&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code"
       f"&start_date={start}&end_date={end}")
with urllib.request.urlopen(url, timeout=30) as r:
    d = json.load(r)
days = {}
for i, day in enumerate(d["daily"]["time"]):
    days[day] = {"low": round(d["daily"]["temperature_2m_min"][i]), "high": round(d["daily"]["temperature_2m_max"][i]),
                 "rain": int(d["daily"]["precipitation_probability_max"][i] or 0), "code": d["daily"]["weather_code"][i], "hours": {}}
h = d["hourly"]
for t, temp, feels, p, code in zip(h["time"], h["temperature_2m"], h["apparent_temperature"],
                                   h["precipitation_probability"], h["weather_code"]):
    days[t[:10]]["hours"][t[11:16]] = {"temp": round(temp, 1), "feels": round(feels, 1), "precip": int(p or 0), "code": code}
out = {"src": "Open-Meteo 시간별 예보(GitHub Actions 저장본)", "saved_at": now.strftime("%Y-%m-%d %H:%M KST"),
       "place": "서울(용산)",
       "note": "weather_code는 WMO 코드(0 맑음, 1-3 구름, 45/48 안개, 51-55 이슬비, 61-65 비, 71-77 눈, 80-82 소나기, 95 뇌우)",
       "days": days}
(ROOT / "schedule" / "weather.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print("saved", list(days))
