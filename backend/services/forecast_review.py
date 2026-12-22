"""Diagnostics and optional narrative for regional monthly outlooks."""
import hashlib
import json
import math
import re
from statistics import quantiles
from backend.services.tvdi_config import get_tvdi_config


def seasonal_ar(values):
    """SARIMA(1,0,0)(0,1,0)12 without intercept, constrained conditional LS."""
    diffs = [a-b for a, b in zip(values[12:], values)]
    den = sum(x*x for x in diffs[:-1])
    phi = sum(a*b for a,b in zip(diffs, diffs[1:])) / den if den else 0
    phi = max(-.99, min(.99, phi))
    path = list(values)
    def predict(t):
        while len(path) <= t:
            path.append(path[-12] + phi * (path[-1] - path[-13]))
        return path[t]
    return predict


def threshold(indicator, past):
    if indicator == "tvdi":
        return get_tvdi_config()["severe_drought_threshold"]
    if indicator in ("rainfall", "soil_moisture") and len(past) >= 10:
        q = quantiles(past, n=10, method="inclusive")
        return q[8] if indicator == "rainfall" else q[0]
    return None


def crossed(indicator, value, limit):
    if limit is None or value is None:
        return None
    if indicator == "soil_moisture":
        return value < limit
    return value >= limit if indicator == "tvdi" else value > limit


def diagnostics(values, indicator, test, calibration, radius):
    hits = total = 0
    signals = dict(tp=0, fp=0, fn=0, tn=0)
    for o,t,y,p in test:
        if p is None:
            continue
        r = radius(calibration, t-o+1)
        if r is not None:
            total += 1
            hits += abs(p-y) <= r
        cut = threshold(indicator, [x for x in values[t%12:o:12] if x is not None])
        if cut is not None:
            obs, pred = crossed(indicator,y,cut), crossed(indicator,p,cut)
            signals[("tp" if obs else "fp") if pred else ("fn" if obs else "tn")] += 1
    return dict(covered=hits, assessed=total, signals=signals)


def yearly_changes(annual, values, indicator, first):
    for i,row in enumerate(annual):
        end = first + 12*i
        prev = values[end-12:end] if i == 0 else []
        base = annual[i-1]["prediction"] if i else None
        if len(prev)==12 and None not in prev:
            base = sum(prev) if indicator=="rainfall" else sum(prev)/12
        row["previous"] = base
        row["change"] = row["prediction"] - base if base is not None and row["prediction"] is not None else None


def fingerprint(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, allow_nan=False).encode()).hexdigest()


def narrative(data, config):
    import requests
    key, model = config.get("GEMINI_API_KEY"), config.get("GEMINI_MODEL")
    if not key or not isinstance(model,str) or not re.fullmatch(r"gemini-[a-zA-Z0-9._-]{1,90}", model):
        raise ValueError("Kiểm tra cấu hình GEMINI_API_KEY và GEMINI_MODEL trên máy chủ.")
    evidence = {k:data[k] for k in ("region","label","unit","source","origin","last_valid",
        "model_label","summary","test_metrics","test_baseline","diagnostics","annual","warnings")}
    evidence["months"] = [{k:r[k] for k in ("period","prediction","baseline","threshold","signal","status","calendar_status")}
                          for r in data["forecast"]]
    evidence["weather"]=data.get("weather")
    keys = ["weather","trend"] if evidence["weather"] else ["trend"]
    schema = {"type":"object","properties":{k:{"type":"string"} for k in keys},"required":keys}
    prompt = (
        "Viết tiếng Việt tự nhiên cho người dân Quảng Trị. Mỗi trường chỉ một hoặc hai câu ngắn. "
        "Chỉ diễn giải định tính, không dùng chữ số, không nhắc lại bảng, không tiêu đề. "
        "Các ngày, số đo và ngưỡng đã được hiển thị riêng. "
        "weather chỉ dùng dự báo tại điểm nếu được cung cấp, tóm tắt diễn biến nổi bật đầu, giữa hoặc cuối kỳ. "
        "Không tự phát cảnh báo, không suy diễn bão, lũ, thiệt hại, nguyên nhân hay mức an toàn. "
        "trend chỉ nhận định tháng hiện tại và tương lai của toàn vùng so với nền cùng tháng. "
        "Nêu giới hạn khi sai số lớn. Nếu không có tháng còn hiệu lực, chỉ nêu giới hạn tái lập. "
        "Không suy ra thời tiết ngày từ tháng, không diễn giải số thiếu là không mưa. "
        "Không kết luận biến đổi khí hậu từ một kỳ. Trả về JSON đúng lược đồ.\\n")
    try:
        with requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                headers={"x-goog-api-key":key}, allow_redirects=False, timeout=(5,55),stream=True,
                json={"contents":[{"role":"user","parts":[{"text":prompt+json.dumps(evidence,ensure_ascii=False)}]}],
                      "generationConfig":{"responseMimeType":"application/json","responseJsonSchema":schema,"temperature":0.15,"maxOutputTokens":2048}}) as response:
            if response.status_code != 200:
                raise ValueError
            buf=bytearray()
            for chunk in response.iter_content(8192):
                buf.extend(chunk)
                if len(buf)>131072:
                    raise ValueError
            candidate=json.loads(buf)["candidates"][0]
            text="".join(p.get("text","") for p in candidate["content"]["parts"] if not p.get("thought")).strip()
            if candidate.get("finishReason")!="STOP" or not text or len(text)>2400:
                raise ValueError
            sections=json.loads(text)
            if not isinstance(sections,dict) or set(sections)!=set(keys):
                raise ValueError
            for k in keys:
                part=sections[k]
                if not isinstance(part,str) or not part.strip() or len(part)>420 or re.search(r"\d|https?://",part):
                    raise ValueError
                sections[k]=" ".join(part.split())
            return {"sections":sections,"text":"\n\n".join(sections[k] for k in keys),"model":model}
    except (requests.RequestException, ValueError, KeyError, IndexError, TypeError, AttributeError):
        raise ValueError("Gemini chưa trả được nhận xét. Bạn vẫn có thể xem và xuất kết quả tính toán.") from None
