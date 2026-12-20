import json
import urllib.request


def fetch_weather(timeout=6):
    try:
        req = urllib.request.Request("https://wttr.in/?format=j1", headers={"User-Agent": "curl/8.0"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
        cur = data["current_condition"][0]
        area = (data.get("nearest_area") or [{}])[0]
        return {
            "temp": cur.get("temp_C", "--"),
            "desc": cur.get("weatherDesc", [{}])[0].get("value", "未知"),
            "feels": cur.get("FeelsLikeC", "--"),
            "humidity": cur.get("humidity", "--"),
            "wind": cur.get("windspeedKmph", "--"),
            "place": (area.get("areaName") or [{}])[0].get("value", ""),
        }
    except Exception as e:
        return {"error": str(e)}
