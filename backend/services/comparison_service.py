"""Evidence-based comparison of two inclusive periods in pre-2025 Quang Tri.

No credential is read here and no synthetic observation is returned. All remote
values come from Earth Engine. Pure helpers below also make date handling,
missing-data rules and the shared TVDI calibration independently testable.
"""

import calendar
import logging
import math
import re
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

import ee

from backend.services.comparison_sources import get_comparison_sources
from backend.services.gee_service import get_quangtri_geometry, initialize_gee
from backend.services.satellite_service import paired_modis


LOGGER = logging.getLogger(__name__)
CLIMATE_COLLECTION = "ECMWF/ERA5_LAND/DAILY_AGGR"
CLIMATE_SCALE_M = 11132
SATELLITE_SCALE_M = 1000
TVDI_SCALE_M = 1000
SATELLITE_CRS = "EPSG:32648"
MAX_PERIOD_DAYS = 1098
SAMPLE_PIXELS_PER_PERIOD = 4000
MIN_BIN_SAMPLES = 20
MIN_VALID_BINS = 4
MIN_NDVI_SPAN = 0.15
MIN_EDGE_SEPARATION_C = 0.5
CLIMATE_MONTHS_PER_BATCH = 12
REGION_NAME = "Tỉnh Quảng Trị theo ranh giới trước sáp nhập năm 2025"


class ComparisonDataError(RuntimeError):
    """A valid request has no usable provider data or cannot reach the provider."""


def _number(value):
    if isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return result if math.isfinite(result) else None


def validate_period(period, *, today=None):
    """Validate YYYY-MM-DD strings and return a normalized inclusive period.

    The optional date is for deterministic tests. Production uses UTC today;
    data for yesterday can still be missing because providers publish later.
    """
    if not isinstance(period, dict):
        raise ValueError("Mỗi khoảng phải có ngày bắt đầu và ngày kết thúc.")
    values = []
    for key in ("start_date", "end_date"):
        raw = period.get(key)
        if not isinstance(raw, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
            raise ValueError("Ngày phải có định dạng YYYY-MM-DD.")
        try:
            values.append(date.fromisoformat(raw))
        except ValueError as exc:
            raise ValueError("Ngày không tồn tại trong lịch.") from exc
    start, end = values
    today = today or datetime.now(timezone.utc).date()
    if start < date(2010, 1, 1):
        raise ValueError("Khoảng so sánh phải bắt đầu từ năm 2010 trở đi.")
    if start > end:
        raise ValueError("Ngày bắt đầu không được sau ngày kết thúc.")
    if end > date(2025, 12, 31):
        raise ValueError("Khoang nghien cuu ket thuc ngay 31/12/2025.")
    if end >= today:
        raise ValueError("Chỉ chọn ngày đã kết thúc, tối đa đến ngày hôm qua.")
    days = (end - start).days + 1
    if days > MAX_PERIOD_DAYS:
        raise ValueError(f"Mỗi khoảng tối đa {MAX_PERIOD_DAYS} ngày để kiểm soát thời gian tính toán.")
    return {
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "end_date_exclusive": (end + timedelta(days=1)).isoformat(),
        "days": days,
    }


def _month_segments(period):
    start = date.fromisoformat(period["start_date"])
    end = date.fromisoformat(period["end_date"])
    cursor = start.replace(day=1)
    rows = []
    while cursor <= end:
        next_month = date(cursor.year + (cursor.month == 12), cursor.month % 12 + 1, 1)
        a, b = max(cursor, start), min(next_month - timedelta(days=1), end)
        rows.append({
            "year": a.year,
            "month": a.month,
            "start_date": a.isoformat(),
            "end_date": b.isoformat(),
            "end_date_exclusive": (b + timedelta(days=1)).isoformat(),
            "days": (b - a).days + 1,
        })
        cursor = next_month
    return rows


def _climate_bands(image):
    raw_rain = image.select("total_precipitation_sum")
    temperature = image.select("temperature_2m").subtract(273.15).rename("temperature_c")
    rainfall = raw_rain.max(0).multiply(1000).rename("rainfall_mm")
    corrected = raw_rain.lt(0).rename("negative_rain_days")
    valid = temperature.mask().And(raw_rain.mask())
    return temperature.addBands(rainfall).addBands(corrected).toFloat().updateMask(valid)


def _monthly_climate_feature(spec, geometry, *, point_sample=False):
    part = ee.ImageCollection(CLIMATE_COLLECTION).filterDate(
        spec["start_date"], spec["end_date_exclusive"]
    ).filterBounds(geometry)
    # A fully masked image preserves band names for an empty collection. It
    # contributes no observations, no values and no count to any result.
    empty = ee.Image.constant([0, 0, 0]).rename(
        ["temperature_c", "rainfall_mm", "negative_rain_days"]
    ).toFloat().updateMask(ee.Image.constant(0))
    data = ee.ImageCollection.fromImages([empty]).merge(part.map(_climate_bands))
    valid_days = data.select("temperature_c").count().rename("valid_days")
    summary = (
        data.select("temperature_c").sum().rename("temperature_sum")
        .addBands(data.select("rainfall_mm").sum().rename("rainfall_sum"))
        .addBands(valid_days)
        .addBands(data.select("negative_rain_days").sum().rename("negative_rain_days"))
        .updateMask(valid_days.gt(0))
    )
    # Summed temperature / valid count handles any varying masks. With the
    # native ERA5 grid, province means are cosine/area weighted, not an
    # unweighted average of latitude-dependent cells.
    area = ee.Image.pixelArea()
    weighted = summary.multiply(area).rename(
        ["temperature_sum_area", "rainfall_sum_area", "valid_days_area", "negative_rain_days_area"]
    ).addBands(area.updateMask(valid_days.gt(0)).rename("area"))
    projection = ee.ImageCollection(CLIMATE_COLLECTION).first().select("temperature_2m").projection()
    totals = weighted.reduceRegion(
        reducer=ee.Reducer.first() if point_sample else ee.Reducer.sum(),
        geometry=geometry, crs=projection,
        scale=CLIMATE_SCALE_M, maxPixels=1000000, tileScale=2,
    )
    counts = valid_days.updateMask(valid_days.gt(0)).reduceRegion(
        reducer=ee.Reducer.first() if point_sample else ee.Reducer.minMax(),
        geometry=geometry, crs=projection,
        scale=CLIMATE_SCALE_M, maxPixels=1000000, tileScale=2,
    )
    if point_sample:
        counts = ee.Dictionary({"valid_days_min": counts.get("valid_days"),
                                "valid_days_max": counts.get("valid_days")})
    return ee.Feature(None, ee.Dictionary(spec).combine(totals).combine(counts).set("image_days", part.size()))


def _clean_climate_row(raw):
    """Convert a provider summary to transparent, null-safe application values."""
    days = int(raw["days"])
    area = _number(raw.get("area"))
    count_area = _number(raw.get("valid_days_area"))
    temp_sum_area = _number(raw.get("temperature_sum_area"))
    rain_sum_area = _number(raw.get("rainfall_sum_area"))
    min_days = _number(raw.get("valid_days_min"))
    image_days = max(0, int(raw.get("image_days", 0)))
    effective_days = count_area / area if area and count_area else 0.0
    has_data = effective_days > 0
    available_days = min(image_days, days) if has_data else 0
    complete = bool(has_data and image_days == days and min_days is not None and min_days >= days)
    temperature = temp_sum_area / count_area if count_area and temp_sum_area is not None else None
    rain_available = rain_sum_area / area if area and rain_sum_area is not None and has_data else None
    rain_day = rain_sum_area / count_area if count_area and rain_sum_area is not None else None
    negative_area = _number(raw.get("negative_rain_days_area")) or 0.0
    return {
        "year": int(raw["year"]),
        "month": int(raw["month"]),
        "start_date": raw["start_date"],
        "end_date": raw["end_date"],
        "days": days,
        "available_days": available_days,
        "effective_days": effective_days,
        "valid_area_m2": area if has_data else None,
        "observation_area_days_m2": count_area if has_data else None,
        "minimum_valid_days": min_days,
        "complete": complete,
        "temperature_c": temperature,
        "rainfall_mm": rain_available if complete else None,
        "rainfall_available_mm": rain_available,
        "rainfall_mm_day": rain_day,
        "negative_rainfall_adjusted": negative_area > 0,
    }


def _fetch_climate_periods(periods, geometry):
    features = []
    for key, period in periods.items():
        for spec in _month_segments(period):
            features.append(_monthly_climate_feature({**spec, "period_key": key}, geometry))
    result = {key: [] for key in periods}
    # Bounded batches avoid a graph containing hundreds of concurrent
    # aggregations for three-year intervals. There is never one call per day.
    for offset in range(0, len(features), CLIMATE_MONTHS_PER_BATCH):
        payload = ee.FeatureCollection(features[offset:offset + CLIMATE_MONTHS_PER_BATCH]).getInfo()
        for feature in payload.get("features", []):
            raw = feature.get("properties", {})
            key = raw.get("period_key")
            if key in result:
                result[key].append(_clean_climate_row(raw))
    for rows in result.values():
        rows.sort(key=lambda row: row["start_date"])
    return result


def _empty_months(period):
    return [
        {**{k: v for k, v in row.items() if k != "end_date_exclusive"},
         "available_days": 0, "effective_days": 0.0, "minimum_valid_days": None,
         "valid_area_m2": None, "observation_area_days_m2": None,
         "complete": False, "temperature_c": None, "rainfall_mm": None,
         "rainfall_available_mm": None, "rainfall_mm_day": None,
         "negative_rainfall_adjusted": False}
        for row in _month_segments(period)
    ]


def summarize_climate(monthly, expected_days):
    """Weight by actual pixel-area × valid days; never invent missing totals."""
    temperature_numerator = 0.0
    temperature_days = 0.0
    rain_numerator = 0.0
    rain_days = 0.0
    for row in monthly:
        weight = _number(row.get("observation_area_days_m2"))
        if weight is None:
            # Allows explicitly supplied older/simple day-level summaries;
            # Earth Engine rows always carry their measured area-day weight.
            weight = _number(row.get("effective_days", row.get("available_days"))) or 0.0
        temperature = _number(row.get("temperature_c"))
        rain_rate = _number(row.get("rainfall_mm_day"))
        if temperature is not None and weight > 0:
            temperature_numerator += temperature * weight
            temperature_days += weight
        if rain_rate is not None and weight > 0:
            rain_numerator += rain_rate * weight
            rain_days += weight
    complete = bool(
        monthly and sum(int(row["days"]) for row in monthly) == expected_days
        and all(row.get("complete") and _number(row.get("rainfall_mm")) is not None for row in monthly)
    )
    return {
        "temperature_c": temperature_numerator / temperature_days if temperature_days else None,
        "rainfall_mm": sum(float(row["rainfall_mm"]) for row in monthly) if complete else None,
        "rainfall_mm_day": rain_numerator / rain_days if rain_days else None,
        "ndvi": None, "lst_c": None, "tvdi": None,
    }


def _percentile(values, probability):
    values = sorted(values)
    index = (len(values) - 1) * probability
    lower, upper = math.floor(index), math.ceil(index)
    return values[lower] + (values[upper] - values[lower]) * (index - lower)


def _linear_fit(points):
    x_mean = sum(x for x, _ in points) / len(points)
    y_mean = sum(y for _, y in points) / len(points)
    denominator = sum((x - x_mean) ** 2 for x, _ in points)
    if denominator <= 1e-12:
        raise ValueError("Khoảng NDVI quá hẹp để khớp biên TVDI.")
    slope = sum((x - x_mean) * (y - y_mean) for x, y in points) / denominator
    offset = y_mean - slope * x_mean
    residual = sum((y - (offset + slope * x)) ** 2 for x, y in points)
    spread = sum((y - y_mean) ** 2 for _, y in points)
    return {"slope": slope, "offset": offset, "r_squared": 1 - residual / spread if spread > 1e-12 else None}


def fit_shared_tvdi_edges(samples_a, samples_b):
    """Empirical 5/95-percentile edges from pooled, bounded A/B samples.

    This is an explicit implementation choice inspired by TVDI, not a claim
    that these exact thresholds were validated for Quang Tri by Sandholt et al.
    """
    bins = defaultdict(list)
    sample_counts = {}
    for key, samples in (("a", samples_a), ("b", samples_b)):
        valid_count = 0
        for sample in samples or []:
            if not isinstance(sample, (list, tuple)) or len(sample) != 2:
                continue
            ndvi, lst = _number(sample[0]), _number(sample[1])
            if ndvi is None or lst is None or not 0 <= ndvi <= 1:
                continue
            bins[min(int(ndvi * 20), 19)].append((ndvi, lst))
            valid_count += 1
        sample_counts[key] = valid_count
    if not all(sample_counts.values()):
        raise ValueError("Một khoảng không có mẫu NDVI–LST phù hợp để khớp chung TVDI.")
    edges = []
    fit_samples = []
    for index in sorted(bins):
        samples = bins[index]
        if len(samples) < MIN_BIN_SAMPLES:
            continue
        temperatures = [value[1] for value in samples]
        edges.append({
            "ndvi": sum(value[0] for value in samples) / len(samples),
            "wet_c": _percentile(temperatures, 0.05),
            "dry_c": _percentile(temperatures, 0.95),
            "sample_count": len(samples),
        })
        fit_samples.extend(samples)
    if len(edges) < MIN_VALID_BINS:
        raise ValueError("Không đủ ít nhất 4 nhóm NDVI có 20 mẫu để ước lượng chung biên TVDI.")
    lower = min(value[0] for value in fit_samples)
    upper = max(value[0] for value in fit_samples)
    if upper - lower < MIN_NDVI_SPAN:
        raise ValueError("Biên độ NDVI của mẫu chung quá hẹp; không công bố TVDI cho so sánh này.")
    wet = _linear_fit([(row["ndvi"], row["wet_c"]) for row in edges])
    dry = _linear_fit([(row["ndvi"], row["dry_c"]) for row in edges])
    if any(
        (dry["offset"] - wet["offset"]) + (dry["slope"] - wet["slope"]) * ndvi < MIN_EDGE_SEPARATION_C
        for ndvi in (lower, upper)
    ):
        raise ValueError("Hai biên TVDI giao nhau hoặc chênh lệch quá nhỏ; không thay bằng hệ số giả định.")
    return {
        "method": "pooled_A_B_NDVI_bins_linear_p05_p95",
        "wet": wet, "dry": dry, "ndvi_min": lower, "ndvi_max": upper,
        "bins": edges, "valid_bins": len(edges), "sample_counts": sample_counts,
        "sample_scale_m": TVDI_SCALE_M, "sample_seed": 19,
        "minimum_bin_samples": MIN_BIN_SAMPLES,
        "minimum_edge_separation_c": MIN_EDGE_SEPARATION_C,
    }


def _tvdi_image(image, fit):
    ndvi, lst = image.select("NDVI"), image.select("LST")
    wet = ndvi.multiply(fit["wet"]["slope"]).add(fit["wet"]["offset"])
    dry = ndvi.multiply(fit["dry"]["slope"]).add(fit["dry"]["offset"])
    denominator = dry.subtract(wet)
    valid = ndvi.gte(fit["ndvi_min"]).And(ndvi.lte(fit["ndvi_max"])).And(denominator.gte(MIN_EDGE_SEPARATION_C))
    raw = lst.subtract(wet).divide(denominator.where(valid.Not(), 1)).updateMask(valid)
    return raw.clamp(0, 1).rename("TVDI"), raw.lt(0).Or(raw.gt(1)).rename("clamped")


def _satellite_comparison(periods, geometry):
    pairs = {key: paired_modis(period["start_date"], period["end_date_exclusive"]) for key, period in periods.items()}
    composites = {key: pair[0] for key, pair in pairs.items()}
    counts = {key: sum(pair[1].values()) for key, pair in pairs.items()}
    masks = {key: image.mask().reduce(ee.Reducer.min()) for key, image in composites.items()}
    common = masks["a"].And(masks["b"])
    paired = {key: image.updateMask(common) for key, image in composites.items()}
    combined = paired["a"].rename(["ndvi_a", "lst_a"]).addBands(paired["b"].rename(["ndvi_b", "lst_b"]))
    statistics = combined.reduceRegion(
        reducer=ee.Reducer.mean(), geometry=geometry, crs=SATELLITE_CRS,
        scale=SATELLITE_SCALE_M, maxPixels=2000000, tileScale=4,
    )
    area = ee.Image.pixelArea()
    coverage = (
        area.rename("region_m2")
        .addBands(area.updateMask(masks["a"]).rename("a_m2"))
        .addBands(area.updateMask(masks["b"]).rename("b_m2"))
        .addBands(area.updateMask(common).rename("common_m2"))
    ).reduceRegion(
        reducer=ee.Reducer.sum(), geometry=geometry, crs=SATELLITE_CRS,
        scale=SATELLITE_SCALE_M, maxPixels=2000000, tileScale=4,
    )
    sample_lists = {}
    for key, image in paired.items():
        ndvi = image.select("NDVI")
        sample_lists[key] = image.updateMask(ndvi.gte(0).And(ndvi.lte(1))).sample(
            region=geometry, scale=TVDI_SCALE_M, projection=SATELLITE_CRS,
            numPixels=SAMPLE_PIXELS_PER_PERIOD, seed=19, dropNulls=True,
            tileScale=4, geometries=False,
        ).reduceColumns(ee.Reducer.toList(2), ["NDVI", "LST"]).get("list")
    # One response retrieves both sets of at most ~4,000 samples together with
    # counts/coverage/statistics; no request is made per pixel or NDVI bin.
    raw = ee.Dictionary({
        "statistics": statistics, "coverage": coverage,
        "scene_counts": counts,
        "samples": sample_lists,
    }).getInfo()
    area_values = raw.get("coverage") or {}
    region_area = _number(area_values.get("region_m2")) or 0.0
    common_area = _number(area_values.get("common_m2")) or 0.0
    result = {
        "a": {"ndvi": _number((raw.get("statistics") or {}).get("ndvi_a")),
              "lst_c": _number((raw.get("statistics") or {}).get("lst_a")), "tvdi": None},
        "b": {"ndvi": _number((raw.get("statistics") or {}).get("ndvi_b")),
              "lst_c": _number((raw.get("statistics") or {}).get("lst_b")), "tvdi": None},
        "coverage": {
            "scene_counts": raw.get("scene_counts") or {},
            "region_area_km2": region_area / 1e6,
            "common_valid_area_km2": common_area / 1e6,
            "common_valid_percent": 100 * common_area / region_area if region_area else None,
            "a_valid_percent": 100 * (_number(area_values.get("a_m2")) or 0.0) / region_area if region_area else None,
            "b_valid_percent": 100 * (_number(area_values.get("b_m2")) or 0.0) / region_area if region_area else None,
            "satellite_statistics_scale_m": SATELLITE_SCALE_M,
            "tvdi_statistics_scale_m": TVDI_SCALE_M,
        },
        "tvdi_fit": None, "warnings": [],
    }
    if not common_area:
        result["warnings"].append("Không có diện tích MODIS hợp lệ chung giữa A và B; không tính NDVI, LST hoặc TVDI thay thế.")
        return result
    try:
        samples = raw.get("samples") or {}
        fit = fit_shared_tvdi_edges(samples.get("a"), samples.get("b"))
    except ValueError as exc:
        result["warnings"].append(str(exc))
        return result
    a_tvdi, a_clamped = _tvdi_image(paired["a"], fit)
    b_tvdi, b_clamped = _tvdi_image(paired["b"], fit)
    tvdi_mask = a_tvdi.mask().And(b_tvdi.mask())
    tvdi = (
        a_tvdi.rename("tvdi_a").addBands(b_tvdi.rename("tvdi_b"))
        .addBands(a_clamped.rename("clamped_a")).addBands(b_clamped.rename("clamped_b"))
        .updateMask(tvdi_mask)
    )
    tvdi_stats = tvdi.reduceRegion(
        reducer=ee.Reducer.mean(), geometry=geometry, crs=SATELLITE_CRS,
        scale=TVDI_SCALE_M, maxPixels=1000000, tileScale=4,
    )
    tvdi_area = area.updateMask(tvdi_mask).rename("area_m2").reduceRegion(
        reducer=ee.Reducer.sum(), geometry=geometry, crs=SATELLITE_CRS,
        scale=TVDI_SCALE_M, maxPixels=1000000, tileScale=4,
    )
    try:
        tvdi_raw = ee.Dictionary({"stats": tvdi_stats, "area": tvdi_area}).getInfo()
    except Exception:
        LOGGER.warning("TVDI computation unavailable; provider error details are not exposed")
        result["warnings"].append("Không tải được thống kê TVDI; số liệu khí hậu, NDVI và LST vẫn được giữ lại.")
        return result
    stats = tvdi_raw.get("stats") or {}
    result["a"]["tvdi"] = _number(stats.get("tvdi_a"))
    result["b"]["tvdi"] = _number(stats.get("tvdi_b"))
    result["tvdi_fit"] = fit
    tvdi_area_m2 = _number((tvdi_raw.get("area") or {}).get("area_m2")) or 0.0
    result["coverage"].update({
        "tvdi_common_valid_area_km2": tvdi_area_m2 / 1e6,
        "tvdi_common_valid_percent": 100 * tvdi_area_m2 / region_area if region_area else None,
        "tvdi_clamped_percent": {
            key: 100 * value if (value := _number(stats.get(f"clamped_{key}"))) is not None else None
            for key in ("a", "b")
        },
    })
    if result["a"]["tvdi"] is None or result["b"]["tvdi"] is None:
        result["warnings"].append("Sau khi áp dụng biên chung, không đủ pixel TVDI hợp lệ ở cả hai khoảng.")
    return result


def _season_distribution(period):
    counts = [0] * 12
    for segment in _month_segments(period):
        counts[segment["month"] - 1] += segment["days"]
    return [count / period["days"] for count in counts]


def _comparison_metadata(a, b):
    warnings = []
    overlap = max(a["start_date"], b["start_date"]) <= min(a["end_date"], b["end_date"])
    distance = sum(abs(x - y) for x, y in zip(_season_distribution(a), _season_distribution(b))) / 2
    same_season = distance <= 0.1
    same_length = a["days"] == b["days"]
    if overlap:
        warnings.append("Hai khoảng có ngày trùng nhau nên kết quả không phải hai mẫu thời gian độc lập.")
    if not same_length:
        warnings.append("Hai khoảng có số ngày khác nhau. Ưu tiên mưa trung bình ngày; không diễn giải chênh lệch tổng mưa như thay đổi cường độ mưa.")
    if not same_season:
        warnings.append("Phân bố tháng/mùa giữa hai khoảng khác nhau; chênh lệch có thể do mùa vụ, chưa thể quy cho biến đổi khí hậu.")
    return {"overlap": overlap, "same_length": same_length, "same_season": same_season,
            "season_distribution_distance": distance}, warnings


METRIC_CONFIG = (
    ("temperature_c", "Nhiệt độ không khí 2 m", "°C"),
    ("rainfall_mm", "Tổng lượng mưa", "mm"),
    ("rainfall_mm_day", "Lượng mưa trung bình ngày", "mm/ngày"),
    ("ndvi", "NDVI", "chỉ số"),
    ("lst_c", "Nhiệt độ bề mặt LST", "°C"),
    ("tvdi", "TVDI với biên chung", "chỉ số"),
)


def build_metrics(a, b, comparability, coverage):
    result = []
    for key, label, unit in METRIC_CONFIG:
        va, vb = _number(a.get(key)), _number(b.get(key))
        delta = vb - va if va is not None and vb is not None else None
        comparable = delta is not None and comparability["same_season"]
        notes = []
        if delta is None:
            notes.append("Chưa đủ số liệu hợp lệ ở cả hai khoảng.")
        if not comparability["same_season"]:
            notes.append("Khác phân bố mùa/tháng; chỉ đối chiếu mô tả.")
        if key == "rainfall_mm" and not comparability["same_length"]:
            comparable = False
            notes.append("Số ngày khác nhau; cần xem thêm mm/ngày.")
        if key in {"ndvi", "lst_c", "tvdi"}:
            common_coverage = coverage.get("tvdi_common_valid_percent" if key == "tvdi" else "common_valid_percent")
            if common_coverage is not None and common_coverage < 50:
                comparable = False
                notes.append("Độ phủ chung dưới 50% diện tích tỉnh; không đại diện đầy đủ toàn tỉnh.")
        if key == "tvdi":
            notes.append("Chỉ số khô tương đối với cùng biên hiệu chỉnh A+B; chưa hiệu chuẩn bằng độ ẩm đất địa phương.")
        if key in {"temperature_c", "lst_c"}:
            notes.append("Dùng chênh lệch °C, không tính phần trăm trên thang Celsius.")
        percent = None
        if key in {"rainfall_mm", "rainfall_mm_day"} and delta is not None and va > 1e-9:
            percent = 100 * delta / va
        result.append({"key": key, "label": label, "unit": unit,
                       "a": va, "b": vb, "delta": delta, "percent_change": percent,
                       "comparable": bool(comparable), "note": " ".join(notes)})
    return result


def _findings(metrics):
    findings = []
    for metric in metrics:
        if metric["delta"] is None:
            continue
        delta = metric["delta"]
        direction = "tăng" if delta > 0 else "giảm" if delta < 0 else "không thay đổi"
        precision = 3 if metric["key"] in {"ndvi", "tvdi"} else 2
        text = (
            f"{metric['label']}: A = {metric['a']:.{precision}f}, B = {metric['b']:.{precision}f} "
            f"{metric['unit']}; {direction} {abs(delta):.{precision}f} {metric['unit']} (B − A)."
        )
        if not metric["comparable"]:
            text += " Cần đọc giới hạn so sánh trước khi diễn giải."
        findings.append(text)
    return findings


def compare_periods(period_a, period_b):
    periods = {"a": validate_period(period_a), "b": validate_period(period_b)}
    a, b = periods["a"], periods["b"]
    if a["start_date"] == b["start_date"] and a["end_date"] == b["end_date"]:
        raise ValueError("Hai khoảng phải khác nhau.")
    comparability, warnings = _comparison_metadata(a, b)
    try:
        initialize_gee()
        geometry = get_quangtri_geometry()
    except Exception as exc:
        raise ComparisonDataError("Không kết nối được Google Earth Engine hoặc ranh giới nghiên cứu. Vui lòng kiểm tra cấu hình máy chủ.") from exc
    try:
        climates = _fetch_climate_periods(periods, geometry)
    except Exception:
        LOGGER.warning("Climate comparison provider unavailable; details suppressed")
        climates = {key: _empty_months(period) for key, period in periods.items()}
        warnings.append("Không tải được số liệu ERA5-Land; các ô khí hậu để trống, không thay bằng số liệu mẫu.")
    coverage = {"common_valid_percent": None, "climate": {}}
    for key, period in periods.items():
        monthly = climates.get(key) or _empty_months(period)
        period["monthly"] = monthly
        period["summary"] = summarize_climate(monthly, period["days"])
        available = sum(row.get("available_days", 0) for row in monthly)
        complete = len(monthly) == len(_month_segments(period)) and all(row.get("complete") for row in monthly)
        monthly_areas = [area for row in monthly if (area := _number(row.get("valid_area_m2"))) is not None]
        coverage["climate"][key] = {"days": period["days"], "available_days": available,
                                    "complete": complete, "available_percent": 100 * available / period["days"],
                                    "minimum_valid_area_km2": min(monthly_areas) / 1e6 if monthly_areas else None,
                                    "maximum_valid_area_km2": max(monthly_areas) / 1e6 if monthly_areas else None}
        if not complete:
            warnings.append(f"Khoảng {key.upper()} chưa có đầy đủ khí hậu ({available}/{period['days']} ngày có dữ liệu). Tổng mưa toàn khoảng không được công bố; trung bình chỉ dùng dữ liệu sẵn có.")
        if any(row.get("negative_rainfall_adjusted") for row in monthly):
            warnings.append(f"Khoảng {key.upper()} có giá trị mưa âm của ERA5-Land được đưa về 0 theo quy tắc đã công bố; cần kiểm tra chất lượng nếu dùng cho nghiên cứu.")
        if monthly_areas and min(monthly_areas) < max(monthly_areas) * 0.99:
            warnings.append(f"Khoảng {key.upper()} có diện tích ô khí hậu hợp lệ thay đổi giữa các tháng; trung bình được trọng số theo diện tích × số ngày, nhưng cần thận trọng khi diễn giải toàn tỉnh.")
    fit = None
    try:
        satellite = _satellite_comparison(periods, geometry)
        for key in ("a", "b"):
            periods[key]["summary"].update(satellite[key])
        coverage.update(satellite["coverage"])
        warnings.extend(satellite["warnings"])
        fit = satellite["tvdi_fit"]
    except Exception:
        LOGGER.warning("Satellite comparison provider unavailable; details suppressed")
        warnings.append("Không tính được phần MODIS cho lần yêu cầu này; NDVI, LST, TVDI để trống. Có thể tiếp tục đọc các số liệu khí hậu đã tải được.")
    if not any(_number(value) is not None for period in periods.values() for value in period["summary"].values()):
        raise ComparisonDataError("Không có dữ liệu hợp lệ cho cả hai khoảng. Hãy chọn khoảng lịch sử khác hoặc kiểm tra quyền truy cập Earth Engine.")
    common_percent = _number(coverage.get("common_valid_percent"))
    if common_percent is not None and common_percent < 50:
        warnings.append("Diện tích MODIS hợp lệ chung dưới 50% tỉnh. Kết quả chỉ mô tả vùng còn dữ liệu sau lọc QA.")
    warnings.extend([
        "ERA5-Land là tái phân tích; MODIS là quan trắc viễn thám. Chưa có đối chiếu trạm thì không coi đây là dữ liệu đã kiểm định tại Quảng Trị.",
        "So sánh hai khoảng cho biết biến động trong các khoảng đã chọn; không tự chứng minh xu thế biến đổi khí hậu dài hạn hoặc nguyên nhân của hạn hán.",
        "LST là nhiệt độ bề mặt tại thời điểm vệ tinh quan trắc; không đồng nhất với nhiệt độ không khí 2 m.",
    ])
    metrics = build_metrics(a["summary"], b["summary"], comparability, coverage)
    if not all(coverage["climate"][key]["complete"] for key in ("a", "b")):
        for metric in metrics:
            if metric["key"] in {"temperature_c", "rainfall_mm", "rainfall_mm_day"}:
                metric["comparable"] = False
                metric["note"] += " Khí hậu chưa đủ ngày; trung bình tính trên các ngày có dữ liệu."
    return {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "region": REGION_NAME,
        "periods": periods,
        "metrics": metrics,
        "warnings": list(dict.fromkeys(warnings)),
        "findings": _findings(metrics),
        "sources": get_comparison_sources(),
        "coverage": coverage,
        "methodology": {
            "version": "comparison-1.0",
            "date_bounds": "inclusive; Earth Engine upper bound is next day",
            "climate_collection": CLIMATE_COLLECTION,
            "climate_scale_m": CLIMATE_SCALE_M,
            "satellite_scale_m": SATELLITE_SCALE_M,
            "tvdi_scale_m": TVDI_SCALE_M,
            "satellite_crs": SATELLITE_CRS,
            "comparability": comparability,
            "tvdi_shared_fit": fit,
            "notes": [
                "Giữ nguyên ranh giới tỉnh trước sáp nhập năm 2025 từ asset GEE của dự án.",
                "Nhiệt độ và mưa/ngày ERA5 trung bình theo diện tích ô × số ngày thực có dữ liệu, kể cả khi diện tích hợp lệ khác giữa các tháng; tổng mưa chỉ hiển thị khi đủ ngày. Mưa âm được đưa về 0 và gắn cảnh báo khi phát hiện.",
                "Khí hậu lấy trung bình diện tích ở lưới ERA5-Land khoảng 11,1 km; tăng độ phân giải hiển thị không tạo thêm chi tiết quan trắc.",
                "NDVI và LST lấy trung bình có trọng số thời gian các tổ hợp hợp lệ trong từng khoảng, sau đó tính trung bình trên cùng phần diện tích hợp lệ A∩B ở bước 1000 m; đây không phải trung bình mọi ngày.",
                "Dùng MOD13Q1 và MOD11A2, lọc QA, tổng hợp theo số ngày giao nhau và đồng bộ NDVI lên lưới LST.",
                "TVDI dùng chung hai đường biên khớp từ mẫu A+B, phân vị 5/95 theo 20 nhóm NDVI, tối đa khoảng 4.000 mẫu mỗi khoảng ở bước 1000 m. Không đủ nhóm hoặc biên không hợp lệ thì để trống TVDI.",
                "TVDI giới hạn 0–1, không ngoại suy ngoài miền NDVI đã khớp; tỷ lệ bị chặn được ghi trong độ phủ. Chưa gán cấp hạn chính thức hay hiệu chuẩn độ ẩm đất.",
                "Tài liệu Quảng Trị năm 2024 và kịch bản năm 2020 chỉ cung cấp bối cảnh; không nhập các dự báo/kịch bản ấy vào biểu đồ như quan trắc.",
            ],
        },
    }


def get_station_monthly(months, longitude, latitude):
    """Extract full calendar-month ERA5 data at one verified in-boundary point.

    Input months are unique YYYY-MM strings. The returned list uses the same
    string in ``month`` and preserves null rainfall when the provider is late.
    Station identifiers and uploaded values are deliberately not sent to GEE.
    """
    lon, lat = _number(longitude), _number(latitude)
    if lon is None or lat is None or not (-180 <= lon <= 180 and -90 <= lat <= 90):
        raise ValueError("Tọa độ trạm không hợp lệ.")
    if not isinstance(months, (list, tuple)) or not 1 <= len(months) <= 120:
        raise ValueError("Chọn từ 1 đến 120 tháng để đối chiếu trạm.")
    specs = []
    seen = set()
    for value in months:
        if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}", value):
            raise ValueError("Tháng đối chiếu phải có định dạng YYYY-MM.")
        if value in seen:
            raise ValueError("Danh sách tháng đối chiếu có tháng trùng lặp.")
        seen.add(value)
        try:
            start = date.fromisoformat(value + "-01")
            end = start.replace(day=calendar.monthrange(start.year, start.month)[1])
        except ValueError as exc:
            raise ValueError("Tháng đối chiếu không tồn tại.") from exc
        period = validate_period({"start_date": start.isoformat(), "end_date": end.isoformat()})
        specs.append({**_month_segments(period)[0], "month_key": value})
    initialize_gee()
    geometry = get_quangtri_geometry()
    point = ee.Geometry.Point([lon, lat])
    if not geometry.intersects(point, maxError=1).getInfo():
        raise ValueError("Trạm nằm ngoài ranh giới Quảng Trị trước sáp nhập năm 2025.")
    features = [_monthly_climate_feature(spec, point, point_sample=True) for spec in specs]
    result = []
    for offset in range(0, len(features), CLIMATE_MONTHS_PER_BATCH):
        payload = ee.FeatureCollection(features[offset:offset + CLIMATE_MONTHS_PER_BATCH]).getInfo()
        for feature in payload.get("features", []):
            raw = feature.get("properties", {})
            row = _clean_climate_row(raw)
            row["month"] = raw["month_key"]
            result.append(row)
    return sorted(result, key=lambda row: row["month"])