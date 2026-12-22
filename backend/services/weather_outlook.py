"""Point forecasts for Quang Tri. Threshold flags are project-specific."""
from datetime import datetime, timedelta, timezone
import math
import requests

VN = timezone(timedelta(hours=7))
SITES = {"dongha": ("Đông Hà", 16.816, 107.101),
         "khesanh": ("Khe Sanh", 16.627, 106.738),
         "cuaviet": ("Cửa Việt", 16.903, 107.186)}
FIELDS = {
    "temperature_2m_min": ("low", "°C", -60, 65),
    "temperature_2m_max": ("high", "°C", -60, 65),
    "precipitation_sum": ("rain", "mm", 0, 3000),
    "precipitation_probability_max": ("prob", "%", 0, 100),
    "wind_gusts_10m_max": ("gust", "km/h", 0, 500),
    "weather_code": ("code", "wmo code", 0, 99),
}


def normalize(body, site, now):
    name,lat,lon = SITES[site]
    if body["utc_offset_seconds"] != 25200:
        raise ValueError
    data,units = body["daily"],body["daily_units"]
    dates=[(now.date()+timedelta(days=i)).isoformat() for i in range(7)]
    if data["time"] != dates:
        raise ValueError
    days=[]
    for i,date in enumerate(dates):
        day={"date":date}
        for field,(key,unit,lo,hi) in FIELDS.items():
            series=data.get(field)
            v=series[i] if isinstance(series,list) and len(series)==7 else None
            if (str(units.get(field)).lower()!=unit.lower() or type(v) not in (int,float)
                    or not math.isfinite(v) or not lo<=v<=hi):
                v=None
            day[key]=v
        if day["low"] is not None and day["high"] is not None and day["low"]>day["high"]:
            raise ValueError
        flags=[]
        if day["code"] in (95,96,99):
            flags.append("Khả năng có dông")
        if day["rain"] is not None and day["rain"]>=50:
            flags.append(f'Mưa {day["rain"]:g} mm/ngày')
        if day["high"] is not None and day["high"]>=35:
            flags.append(f'Nóng {day["high"]:g} °C')
        if day["gust"] is not None and day["gust"]>=50:
            flags.append(f'Gió giật {day["gust"]:g} km/h')
        day["missing"] = any(day[k] is None for k,*_ in FIELDS.values())
        day["flags"]=flags
        days.append(day)
    if not any(d["high"] is not None or d["rain"] is not None for d in days):
        raise ValueError
    return {"name":name,"site":site,"latitude":lat,"longitude":lon,
            "retrieved":now.isoformat(timespec="minutes"),"days":days}


def outlook(site):
    _,lat,lon=SITES[site]
    try:
        r=requests.get("https://api.open-meteo.com/v1/forecast",
            params={"latitude":lat,"longitude":lon,"timezone":"Asia/Ho_Chi_Minh",
                    "forecast_days":7,"daily":",".join(FIELDS),
                    "temperature_unit":"celsius","wind_speed_unit":"kmh","precipitation_unit":"mm"},
            allow_redirects=False,timeout=(4,12))
        if r.status_code!=200:
            raise ValueError
        return normalize(r.json(),site,datetime.now(VN))
    except (ValueError,TypeError,KeyError,AttributeError,requests.RequestException,OverflowError):
        raise ValueError("Chưa lấy được dự báo 7 ngày hợp lệ từ Open-Meteo. Hãy thử lại hoặc xem bản tin chính thức.") from None
