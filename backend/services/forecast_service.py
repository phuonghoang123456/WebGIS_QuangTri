"""Exploratory monthly statistical projections, not climate-scenario forecasts.

Only quality-approved values are used. All models and error bands are evaluated
chronologically; the final holdout is excluded from model selection.
No third-party numerical packages are required.
"""
from __future__ import annotations

from backend.services.forecast_review import seasonal_ar, diagnostics, threshold, crossed, yearly_changes
import csv
import math
from collections import defaultdict
from datetime import datetime, timezone, timedelta
from pathlib import Path
from statistics import mean, median

DATA_PATH = (Path(__file__).resolve().parents[2] / "data" / "trends" /
             "monthly" / "monthly_timeseries_complete_2010_2025.csv")
START = 2010 * 12
HISTORICAL_END = 2025 * 12 + 11
HORIZONS = (1, 3, 6, 12, 24, 36, 48, 60)
MIN_SEASON = 3
MIN_TRAIN = 72
INDICATORS = {
    "temperature": ("Nhiệt độ không khí 2 m", "°C", "temperature_c", "ERA5-Land", None, None),
    "rainfall": ("Lượng mưa", "mm", "rainfall_mm", "CHIRPS", 0, None),
    "soil_moisture": ("Độ ẩm đất", "m³/m³", "soil_moisture", "ERA5-Land", 0, 1),
    "ndvi": ("Chỉ số NDVI", "NDVI", "ndvi_mean", "MODIS MOD13Q1", -1, 1),
    "lst": ("Nhiệt độ bề mặt đất", "°C", "lst_mean", "MODIS MOD11A2", None, None),
    "tvdi": ("Chỉ số TVDI tham chiếu", "TVDI", "tvdi_mean", "MODIS NDVI–LST", 0, 1),
}
MODELS = {
    "sarima": "SARIMA (1,0,0) × (0,1,0)₁₂",
    "seasonal_naive": "Lặp giá trị hợp lệ gần nhất cùng tháng",
    "seasonal_median": "Trung vị theo tháng trong năm",
    "seasonal_sen": "Xu thế Sen theo mùa",
    "holt_winters": "Holt–Winters cộng, xu thế giảm dần",
}


class ForecastDataError(Exception):
    """Missing or malformed source data."""


def period(i):
    return f"{i // 12:04d}-{i % 12 + 1:02d}"


def period_index(value):
    if not isinstance(value, str) or len(value) != 7 or value[4] != "-":
        raise ValueError("Invalid period")
    year, month = map(int, value.split("-"))
    if year < 2010 or not 1 <= month <= 12 or period(year * 12 + month - 1) != value:
        raise ValueError("Invalid period")
    return year * 12 + month - 1


def current_month_index():
    today = datetime.now(timezone(timedelta(hours=7)))
    return today.year * 12 + today.month - 1


def valid_number(value, indicator):
    try:
        if isinstance(value, bool):
            return None
        v = float(value)
    except (ValueError, TypeError, OverflowError):
        return None
    lo, hi = INDICATORS[indicator][-2:]
    return v if math.isfinite(v) and (lo is None or v >= lo) and (hi is None or v <= hi) else None


def load_history(indicator, path=None):
    path = Path(path) if path is not None else DATA_PATH
    column = INDICATORS[indicator][2] + "_analysis"
    flag = indicator + "_valid"
    data = {}
    try:
        with path.open(encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            if not {"period", column, flag}.issubset(reader.fieldnames or []):
                raise ForecastDataError("Tệp chuỗi tháng thiếu cột chất lượng hoặc giá trị phân tích.")
            for row in reader:
                idx = period_index(row["period"])
                if not START <= idx <= HISTORICAL_END or idx in data:
                    raise ForecastDataError("Tệp chuỗi tháng có kỳ trùng hoặc nằm ngoài 2010–2025.")
                data[idx] = (valid_number(row[column], indicator)
                             if str(row[flag]).strip().lower() in ("true", "1") else None)
    except (OSError, UnicodeError, csv.Error, ValueError) as exc:
        raise ForecastDataError("Không đọc được chuỗi tháng 2010–2025. Kiểm tra tệp CSV tổng hợp.") from exc
    if len(data) != HISTORICAL_END - START + 1:
        raise ForecastDataError("Chuỗi tháng lịch sử chưa đủ 192 kỳ; hãy kiểm tra dữ liệu tổng hợp.")
    return data


def synced_value(payload, indicator):
    if not isinstance(payload, dict):
        return None
    field = INDICATORS[indicator][2]
    if indicator in ("temperature", "rainfall", "soil_moisture"):
        group = payload.get("climate") or {}
        status = group.get("status") if isinstance(group, dict) else None
    elif indicator in ("ndvi", "lst"):
        group = payload.get("modis") or {}
        status = group.get(indicator + "_status") if isinstance(group, dict) else None
    else:
        group = payload.get("tvdi") or {}
        status = group.get("status") if isinstance(group, dict) else None
    return valid_number(group.get(field), indicator) if status == "SUCCESS" else None


def merge_synced(history, sync_rows, indicator, as_of):
    """Preserve missing months and immutable historical records; closed months only."""
    data = dict(history)
    count = 0
    for row in sync_rows:
        try:
            idx = period_index(row["period"])
        except (KeyError, TypeError, ValueError):
            continue
        if not HISTORICAL_END < idx < as_of:
            continue
        data[idx] = synced_value(row.get("payload"), indicator)
        count += data[idx] is not None
    last = max(data)
    # Keep the last recorded closed month as origin even when this indicator is missing.
    return [data.get(i) for i in range(START, last + 1)], count


def clipped(value, indicator):
    lo, hi = INDICATORS[indicator][-2:]
    if not math.isfinite(value):
        return None, False
    result = max(lo, value) if lo is not None else value
    if hi is not None:
        result = min(hi, result)
    return result, result != value


def fit_models(values):
    """Fit using observations strictly before the forecast origin."""
    groups = defaultdict(list)
    for t, value in enumerate(values):
        if value is not None:
            groups[t % 12].append((t, value))
    groups = {m: v for m, v in groups.items() if len(v) >= MIN_SEASON}
    slopes = [(b[1] - a[1]) / (b[0] - a[0])
              for rows in groups.values()
              for i, a in enumerate(rows) for b in rows[i + 1:]]
    slope = median(slopes) if slopes else 0.0
    origin = len(values)
    centers = {m: median(v - slope * (t - origin) for t, v in rows)
               for m, rows in groups.items()}
    medians = {m: median(v for _, v in rows) for m, rows in groups.items()}
    last = {m: rows[-1][1] for m, rows in groups.items()}
    fits = {
        "seasonal_naive": lambda t: last.get(t % 12),
        "seasonal_median": lambda t: medians.get(t % 12),
        "seasonal_sen": lambda t: (centers[t % 12] + slope * (t - origin)
                                   if t % 12 in centers else None),
    }
    # Fixed, documented smoothing constants. No imputation or tuning on test data.
    if len(values) >= 36 and all(v is not None for v in values):
        fits["sarima"] = seasonal_ar(values)
        alpha, beta, gamma, phi = .30, .05, .20, .98
        a, b = mean(values[:12]), mean(values[12:24])
        trend = (b - a) / 12
        level = b + trend * 5.5  # level at end of second year
        season = [mean([values[m] - a - trend * (m - 5.5),
                        values[12 + m] - b - trend * (m - 5.5)]) for m in range(12)]
        for t, actual in enumerate(values[24:], 24):
            old = level
            s = season[t % 12]
            level = alpha * (actual - s) + (1 - alpha) * (old + phi * trend)
            trend = beta * (level - old) + (1 - beta) * phi * trend
            season[t % 12] = gamma * (actual - level) + (1 - gamma) * s

        def hw(t):
            h = t - origin + 1
            return level + trend * phi * (1 - phi ** h) / (1 - phi) + season[t % 12]
        fits["holt_winters"] = hw
    return fits


def evaluate(values, indicator, origins, horizon, skip=0):
    """Candidates share identical observed target/origin pairs (baseline support)."""
    records = {name: [] for name in MODELS}
    for o in origins:
        fits = fit_models(values[:o])
        for t in range(o + skip, min(o + horizon, len(values))):
            y = values[t]
            if y is None or fits["seasonal_naive"](t) is None:
                continue
            for name in MODELS:
                f = fits.get(name)
                p = f(t) if f else None
                if p is not None:
                    p, _ = clipped(p, indicator)
                records[name].append((o, t, y, p))
    return records


def metrics(rows):
    valid = [(y, p) for _, _, y, p in rows if p is not None]
    if not valid:
        return {"n": 0, "mae": None, "rmse": None, "r2": None, "bias": None}
    errors = [p - y for y, p in valid]
    center = mean(y for y, _ in valid)
    sst = sum((y - center) ** 2 for y, _ in valid)
    sse = sum(e * e for e in errors)
    return {"n": len(valid), "mae": mean(abs(e) for e in errors),
            "rmse": math.sqrt(sse / len(errors)), "r2": 1 - sse / sst if sst > 0 else None,
            "bias": mean(errors)}


def lead_band(h):
    return 0 if h <= 3 else 1 if h <= 6 else 2 if h <= 12 else 3 if h <= 24 else 4 if h <= 36 else 5 if h <= 48 else 6 if h <= 60 else 7


def empirical_radius(rows, h):
    errors = sorted(abs(p - y) for o, t, y, p in rows
                    if p is not None and lead_band(t - o + 1) == lead_band(h))
    # Descriptive 80th percentile of |error|, not a probabilistic prediction interval.
    return errors[math.ceil(.8 * len(errors)) - 1] if len(errors) >= 8 else None


def aggregate_years(rows, indicator):
    if len(rows) < 12:
        return []
    result = []
    for i in range(0, len(rows), 12):
        part = rows[i:i+12]
        valid = [r["prediction"] for r in part if r["prediction"] is not None]
        value = (sum(valid) if indicator == "rainfall" else mean(valid)) if len(valid) == 12 else None
        result.append({"start": part[0]["period"], "end": part[-1]["period"],
                       "valid_months": len(valid), "prediction": value})
    return result


def forecast(indicator, horizon, *, sync_rows=(), sync_warning=None, path=None, as_of=None, start="now"):
    if indicator not in INDICATORS or type(horizon) is not int or horizon not in HORIZONS or start not in ("now", "origin"):
        raise ValueError("Chỉ số hoặc khoảng dự báo không hợp lệ.")
    as_of = current_month_index() if as_of is None else as_of
    historical = load_history(indicator, path)
    values, synced = merge_synced(historical, sync_rows, indicator, as_of)
    n = len(values)
    label, unit, _, source, *_ = INDICATORS[indicator]
    # Skip elapsed months when requesting an outlook from the current month.
    # Evaluate exactly the same lead window (including the data lag) in backtests.
    gap = max(0, as_of - (START + n)) if start == "now" else 0
    total_lead = horizon + gap
    # Freeze holdout before choosing a model. Origins within each block are rolling;
    # validation never uses observations after its own forecast origin.
    test_start = max(MIN_TRAIN, n - max(24, total_lead))
    step = max(1, min(horizon, 12))
    selection_origins = list(range(MIN_TRAIN, test_start - total_lead + 1, step))
    test_origins = list(range(test_start, n - total_lead + 1, step))
    selection = evaluate(values, indicator, selection_origins, total_lead, gap)
    fits = fit_models(values)
    selection_table = []
    baseline_n = len(selection["seasonal_naive"])
    for name, rows in selection.items():
        m = metrics(rows)
        eligible = name in fits and baseline_n >= 6 and m["n"] == baseline_n
        selection_table.append({"model": name, "label": MODELS[name], **m,
                                "eligible": eligible})
    chosen = min((item for item in selection_table if item["eligible"]),
                 key=lambda item: (item["mae"], item["rmse"]), default=None)
    test_rows = []
    test = metrics([])
    test_baseline = metrics([])
    test_results = {name: [] for name in MODELS}
    if chosen:
        test_results = evaluate(values, indicator, test_origins, total_lead, gap)
        test_rows = test_results[chosen["model"]]
        test = metrics(test_rows)
        comparable_pairs = {(o, t) for o, t, _, p in test_rows if p is not None}
        test_baseline = metrics([r for r in test_results["seasonal_naive"]
                                 if (r[0], r[1]) in comparable_pairs])
    usable = bool(chosen and test["n"] >= 3 and chosen["model"] in fits)
    calibration = selection[chosen["model"]] if usable else []
    review = diagnostics(values, indicator, test_rows, calibration, empirical_radius)
    comparison = []
    for item in selection_table:
        name = item["model"]
        score = metrics(test_results[name])
        comparable = usable and item["eligible"] and score["n"] == len(test_rows)
        comparison.append(dict(model=name, label=item["label"], comparable=comparable, **score))
    warnings = [
        "Kết quả là ngoại suy thống kê từ dữ liệu lịch sử, không phải dự báo thời tiết hoặc kịch bản khí hậu CMIP6.",
        "Chỉ dùng tháng đạt chất lượng; không nội suy giá trị thiếu. Khoảng sai số là phân vị thực nghiệm của sai số tuyệt đối trên tập chọn mô hình, không phải khoảng tin cậy 80%.",
        "So sánh với dữ liệu tái phân tích/vệ tinh giữ lại để kiểm tra, không phải kiểm chứng độc lập bằng trạm quan trắc.",
    ]
    if sync_warning:
        warnings.append(sync_warning)
    if START + n < as_of:
        warnings.append("Dữ liệu chưa cập nhật đến tháng đã kết thúc gần nhất. Độ trễ làm tăng khoảng ngoại suy và sai số; hãy đồng bộ dữ liệu mới để cập nhật mốc.")
    if test["mae"] is not None and test_baseline["mae"] is not None and test["mae"] > test_baseline["mae"]:
        warnings.append("Trên tập kiểm tra giữ lại, mô hình chọn trước có MAE cao hơn phương pháp lặp cùng tháng; cần thận trọng, không chọn lại mô hình bằng tập kiểm tra.")
    if gap:
        warnings.append(f"Đã bỏ qua {gap} tháng đã qua sau mốc dữ liệu; kiểm tra mô hình với cùng độ trễ này.")
    if start == "origin" and START + n < as_of:
        warnings.append("Chế độ tái lập từ mốc dữ liệu có thể hiển thị các tháng đã qua; đây không phải số liệu quan sát.")
    if total_lead >= 24:
        warnings.append("Ngoại suy nhiều năm có độ bất định cao; giả định cấu trúc mùa và xu thế lịch sử còn phù hợp. Không dùng để khẳng định biến đổi khí hậu.")
    if not usable:
        warnings.append("Không đủ cặp kiểm tra hoặc không có mô hình phù hợp; hệ thống không xuất giá trị dự báo.")
    history_groups = defaultdict(list)
    for t, v in enumerate(values):
        if v is not None:
            history_groups[t % 12].append(v)
    original_groups = defaultdict(list)
    for idx, v in historical.items():
        if v is not None:
            original_groups[idx % 12].append(v)
    test_months = {t % 12 for _, t, _, p in test_rows if p is not None}
    rows = []
    for h in range(gap + 1, total_lead + 1):
        t = n + h - 1
        p = None
        limited = False
        tested = t % 12 in test_months
        if usable and len(history_groups[t % 12]) >= MIN_SEASON:
            raw = fits[chosen["model"]](t)
            if raw is not None:
                p, limited = clipped(raw, indicator)
        radius = empirical_radius(calibration, h) if p is not None and tested else None
        low, high = (clipped(p - radius, indicator)[0], clipped(p + radius, indicator)[0]) if radius is not None else (None, None)
        past = original_groups[t % 12]
        baseline = mean(past) if len(past) >= MIN_SEASON else None
        status = ("INSUFFICIENT_SEASON_DATA" if len(history_groups[t % 12]) < MIN_SEASON
                  else "NOT_EVALUATED" if p is None else
                  "PRELIMINARY_MONTH" if not tested else "ESTIMATED")
        limit = threshold(indicator, history_groups[t % 12])
        alternatives = {}
        for item in comparison:
            if item["comparable"]:
                val = fits[item["model"]](t)
                alternatives[item["model"]] = clipped(val, indicator)[0] if val is not None else None
        rows.append({"threshold": limit, "signal": crossed(indicator,p,limit),
                     "models": alternatives, "period": period(START + t), "lead_months": h, "prediction": p,
                     "lower": low, "upper": high, "baseline": baseline,
                     "status": status, "season_samples": len(history_groups[t % 12]),
                     "clipped": limited, "calendar_status": "ELAPSED" if START+t < as_of else "CURRENT" if START+t == as_of else "FUTURE"})
    matched = [r for r in rows if r["prediction"] is not None and r["baseline"] is not None]
    summary = {"matched_months": len(matched), "baseline_mean": mean(r["baseline"] for r in matched) if matched else None,
               "forecast_mean": mean(r["prediction"] for r in matched) if matched else None,
               "delta": mean(r["prediction"] - r["baseline"] for r in matched) if matched else None}
    if any(r["prediction"] is None for r in rows):
        warnings.append("Có tháng không thể dự báo do thiếu mẫu theo mùa hoặc chưa đạt điều kiện đánh giá; không coi ô trống là 0.")
    if any(r["status"] == "PRELIMINARY_MONTH" for r in rows):
        warnings.append("Một số tháng trong năm chưa có cặp kiểm tra riêng; giá trị chỉ mang tính sơ bộ và không có dải sai số.")
    if any(r["clipped"] for r in rows):
        warnings.append("Một số giá trị được giới hạn vào miền hợp lệ của chỉ số (ví dụ mưa không âm, TVDI từ 0 đến 1).")
    annual = aggregate_years(rows, indicator)
    yearly_changes(annual, values, indicator, n+gap)
    last_valid = next((period(START+t) for t in range(n-1, -1, -1) if values[t] is not None), None)
    return {
        "status": "SUCCESS" if any(r["prediction"] is not None for r in rows) else "INSUFFICIENT_DATA",
        "indicator": indicator, "label": label, "unit": unit, "source": source,
        "region": "Quảng Trị trước sáp nhập năm 2025",
        "start_period": period(START), "origin": period(START+n-1), "last_valid": last_valid,
        "as_of_month": period(as_of), "horizon": horizon, "start_mode": start, "gap_months": gap, "max_lead_months": total_lead, "historical_valid": sum(v is not None for v in historical.values()),
        "sync_valid": synced, "valid_months": sum(v is not None for v in values), "total_months": n,
        "model": chosen["model"] if usable else None,
        "model_label": chosen["label"] if usable else None,
        "selection": selection_table, "selection_folds": len(selection_origins),
        "selection_end": period(START+test_start-1),
        "test_start": period(START+test_start), "test_end": period(START+n-1),
        "test_folds": len(test_origins), "test_metrics": test, "test_baseline": test_baseline,
        "test_target_months": len({t for _,t,_,p in test_rows if p is not None}),
        "history": [{"period": period(START+t), "observed": v} for t, v in enumerate(values)],
        "forecast": rows, "summary": summary, "annual": annual, "diagnostics": review, "comparison": comparison,
        "warnings": warnings,
    }
