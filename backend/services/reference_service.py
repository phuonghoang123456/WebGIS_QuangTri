"""Pair user-supplied station measurements with the corresponding ERA5 grid cell."""
import calendar
import csv
import io
import math
import re
from datetime import date
from urllib.parse import urlsplit

from backend.services.comparison_service import get_station_monthly

MAX_CSV_BYTES = 262_144
MAX_ROWS = 74


def _text(value, field, maximum=200, required=True):
    if not isinstance(value, str):
        raise ValueError(f"{field} không hợp lệ.")
    value = value.strip()
    if (required and not value) or len(value) > maximum or any(ord(c) < 32 for c in value):
        raise ValueError(f"{field} không hợp lệ hoặc quá dài.")
    return value


def _number(value, field, minimum, maximum, optional=False):
    if optional and (value is None or str(value).strip() == ""):
        return None
    try:
        number = float(value)
    except (ValueError, TypeError, OverflowError):
        raise ValueError(f"{field} phải là số, dùng dấu chấm thập phân.") from None
    if not math.isfinite(number) or not minimum <= number <= maximum:
        raise ValueError(f"{field} phải nằm trong khoảng {minimum}–{maximum}.")
    return number


def full_months(result):
    months = set()
    for period in result["periods"].values():
        start, end = date.fromisoformat(period["start_date"]), date.fromisoformat(period["end_date"])
        cursor = start.replace(day=1)
        while cursor <= end:
            last = date(cursor.year, cursor.month, calendar.monthrange(cursor.year, cursor.month)[1])
            if start <= cursor and last <= end:
                months.add(cursor.strftime("%Y-%m"))
            cursor = date(cursor.year + (cursor.month == 12), cursor.month % 12 + 1, 1)
    return months


def parse_reference_csv(raw, allowed_months):
    if not isinstance(raw, bytes) or not raw or len(raw) > MAX_CSV_BYTES:
        raise ValueError("CSV phải có dữ liệu và không quá 256 KiB.")
    try:
        decoded = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError("Hãy lưu CSV dưới dạng UTF-8 (CSV UTF-8 trong Excel).") from None
    if "\x00" in decoded:
        raise ValueError("Tệp CSV có ký tự không hợp lệ.")
    reader = csv.DictReader(io.StringIO(decoded, newline=""), strict=True)
    try:
        if reader.fieldnames != ["month", "temperature_c", "rainfall_mm"]:
            raise ValueError("CSV cần đúng ba cột theo thứ tự: month,temperature_c,rainfall_mm.")
        rows, seen = [], set()
        for row in reader:
            if len(rows) >= MAX_ROWS:
                raise ValueError("CSV chỉ được có tối đa 74 tháng.")
            if None in row or any(value is None for value in row.values()):
                raise ValueError("Số cột CSV không khớp; dùng dấu phẩy ngăn cột.")
            month = row["month"].strip()
            if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month) or month not in allowed_months:
                raise ValueError("Mỗi month phải dạng YYYY-MM và là tháng trọn vẹn trong khoảng A hoặc B.")
            if month in seen:
                raise ValueError("CSV có tháng trùng lặp.")
            seen.add(month)
            temp = _number(row["temperature_c"], "Nhiệt độ không khí (°C)", -60, 60, optional=True)
            rain = _number(row["rainfall_mm"], "Tổng mưa tháng (mm)", 0, 10000, optional=True)
            if temp is None and rain is None:
                raise ValueError("Mỗi tháng cần ít nhất một giá trị nhiệt độ hoặc lượng mưa.")
            rows.append({"month": month, "temperature_c": temp, "rainfall_mm": rain})
    except csv.Error:
        raise ValueError("Không đọc được cấu trúc CSV.") from None
    if not rows:
        raise ValueError("CSV chỉ có tiêu đề. Hãy thêm số liệu quan trắc có nguồn.")
    return sorted(rows, key=lambda item: item["month"])


def paired_metrics(pairs, key, unit):
    differences = []
    for pair in pairs:
        observed, model = pair.get(f"{key}_observed"), pair.get(f"{key}_model")
        if observed is None or model is None:
            continue
        if not all(isinstance(n, (int, float)) and math.isfinite(n) for n in (observed, model)):
            continue
        differences.append(model - observed)
    count = len(differences)
    return {
        "key": key, "unit": unit, "n": count,
        "mae": sum(abs(d) for d in differences) / count if count else None,
        "rmse": math.sqrt(sum(d*d for d in differences) / count) if count else None,
        "bias": sum(differences) / count if count else None,
    }


def validate_reference(result, raw, form):
    if form.get("attested", form.get("consent")) != "true":
        raise ValueError("Cần xác nhận đây là số liệu quan trắc bạn có quyền sử dụng và đã ghi nguồn.")
    source_title = _text(form.get("source_title"), "Tên nguồn")
    station_name = _text(form.get("station_name"), "Tên trạm")
    source_url = _text(form.get("source_url", ""), "URL nguồn", maximum=500, required=False)
    if source_url:
        try:
            parsed = urlsplit(source_url)
            valid = (parsed.scheme == "https" and bool(parsed.hostname) and not parsed.username
                     and not parsed.password and parsed.port != 0)
        except ValueError:
            valid = False
        if not valid:
            raise ValueError("URL nguồn phải là https hợp lệ, không chứa thông tin đăng nhập.")
    latitude = _number(form.get("latitude"), "Vĩ độ", -90, 90)
    longitude = _number(form.get("longitude"), "Kinh độ", -180, 180)
    observations = parse_reference_csv(raw, full_months(result))
    # No fetch of the uploaded URL, no file path interpretation, no arbitrary EE asset.
    modeled = get_station_monthly([r["month"] for r in observations], longitude, latitude)
    by_month = {r["month"]: r for r in modeled}
    pairs = []
    for row in observations:
        modeled_row = by_month.get(row["month"], {})
        complete = (modeled_row.get("complete") is True
                    and modeled_row.get("available_days") == modeled_row.get("days")
                    and bool(modeled_row.get("days")))
        pairs.append({
            "month": row["month"],
            "temperature_observed": row["temperature_c"],
            "temperature_model": modeled_row.get("temperature_c") if complete else None,
            "rainfall_observed": row["rainfall_mm"],
            "rainfall_model": modeled_row.get("rainfall_mm") if complete else None,
        })
    metrics = [paired_metrics(pairs, "temperature", "°C"), paired_metrics(pairs, "rainfall", "mm/tháng")]
    warnings = [
        "Số liệu trạm do người dùng cung cấp; hệ thống chưa xác minh độc lập tài liệu gốc.",
        "Đối chiếu ô lưới ERA5-Land tại trạm; độ phân giải ô lưới và điểm đo vẫn khác nhau. Một trạm không đại diện toàn tỉnh.",
        "Chỉ ghép tháng đủ ngày, nhiệt độ không khí 2 m trung bình tháng và tổng mưa tháng. Không đối chiếu LST với nhiệt độ không khí.",
        "Bias = ERA5 − quan trắc; giá trị dương là ERA5 cao hơn quan trắc. Các chỉ tiêu này không xác nhận xu thế khí hậu.",
    ]
    if any(metric["n"] < 12 for metric in metrics):
        warnings.append("Có biến dưới 12 cặp tháng hợp lệ; mẫu nhỏ, không suy rộng độ chính xác theo mùa/nhiều năm.")
    if not any(metric["n"] for metric in metrics):
        warnings.append("Chưa có cặp quan trắc–ERA5 đầy đủ để tính sai số; không thay dữ liệu thiếu bằng 0.")
    return {
        "source": {"title": source_title, "url": source_url, "station_name": station_name,
                   "latitude": latitude, "longitude": longitude,
                   "type": "user_supplied_station_observations", "verified": False},
        "metrics": metrics, "pairs": pairs, "warnings": warnings,
        "spatial_method": "ERA5-Land tại ô lưới chứa tọa độ trạm trong Quảng Trị trước năm 2025; không dùng trung bình toàn tỉnh.",
    }