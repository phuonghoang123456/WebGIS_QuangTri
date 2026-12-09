
import math
import logging

from datetime import date, timedelta

from backend.services.statistics_service import (
    get_index_statistics,
)


logger = logging.getLogger(__name__)

INDEX_UNITS = {
    "ndvi": "index",
    "lst": "°C",
    "tvdi": "index",
}


def safe_number(value):
    if value is None:
        return None

    try:
        number = float(value)

        if not math.isfinite(number):
            return None

        return number

    except (TypeError, ValueError):
        return None


def next_month(current):
    if current.month == 12:
        return date(current.year + 1, 1, 1)

    return date(
        current.year,
        current.month + 1,
        1,
    )


def split_months(start, end):
    cursor = start.replace(day=1)

    while cursor <= end:
        following = next_month(cursor)

        month_start = max(start, cursor)

        month_end = min(
            end,
            following - timedelta(days=1),
        )

        yield month_start, month_end

        cursor = following


def get_monthly_statistics(index, start, end):
    index = str(index).strip().lower()

    if index not in INDEX_UNITS:
        raise ValueError(
            "Chỉ số phải là NDVI, LST hoặc TVDI."
        )

    if isinstance(start, str):
        start = date.fromisoformat(start)

    if isinstance(end, str):
        end = date.fromisoformat(end)

    if start > end:
        raise ValueError(
            "Khoảng thời gian không hợp lệ."
        )

    if start.year < 2010 or end.year > 2025:
        raise ValueError(
            "Khoảng thời gian hỗ trợ: 2010-2025."
        )

    periods = list(split_months(start, end))

    if len(periods) > 36:
        raise ValueError(
            "Mỗi lần phân tích tối đa 36 tháng."
        )

    monthly = []

    for month_start, month_end in periods:

        row = {
            "month": month_start.month,
            "year": month_start.year,
            "label": month_start.strftime("%Y-%m"),
            "start_date": month_start.isoformat(),
            "end_date": month_end.isoformat(),
            "days": (
                month_end - month_start
            ).days + 1,
            "partial_month": (
                month_start.day != 1
                or month_end != (
                    next_month(month_start)
                    - timedelta(days=1)
                )
            ),
            "min": None,
            "mean": None,
            "max": None,
            "status": "unavailable",
        }

        try:
            result = get_index_statistics(
                index=index,
                year=month_start.year,
                start_date=month_start.isoformat(),
                end_date=(
                    month_end + timedelta(days=1)
                ).isoformat(),
            )

            row["min"] = safe_number(
                result.get("min")
            )

            row["mean"] = safe_number(
                result.get("mean")
            )

            row["max"] = safe_number(
                result.get("max")
            )

            if row["mean"] is not None:
                row["status"] = "available"
            else:
                row["status"] = "no_data"

        except Exception as error:
            logger.warning(
                "Monthly statistics failed: "
                "index=%s month=%s error=%s",
                index,
                row["label"],
                type(error).__name__,
            )

            row["status"] = "error"

        monthly.append(row)

    valid = [
        item
        for item in monthly
        if item["mean"] is not None
    ]

    summary = {
        "available_months": len(valid),
        "total_months": len(monthly),
        "missing_months": (
            len(monthly) - len(valid)
        ),
        "highest_month": None,
        "lowest_month": None,
        "first_month": None,
        "last_month": None,
        "change": None,
        "amplitude": None,
        "direction": "insufficient_data",
    }

    if valid:
        highest = max(
            valid,
            key=lambda item: item["mean"],
        )

        lowest = min(
            valid,
            key=lambda item: item["mean"],
        )

        summary["highest_month"] = {
            "label": highest["label"],
            "value": highest["mean"],
        }

        summary["lowest_month"] = {
            "label": lowest["label"],
            "value": lowest["mean"],
        }

        summary["first_month"] = {
            "label": valid[0]["label"],
            "value": valid[0]["mean"],
        }

        summary["last_month"] = {
            "label": valid[-1]["label"],
            "value": valid[-1]["mean"],
        }

    if len(valid) >= 2:

        first_value = valid[0]["mean"]
        last_value = valid[-1]["mean"]

        change = last_value - first_value

        summary["change"] = change

        summary["amplitude"] = (
            highest["mean"] - lowest["mean"]
        )

        if math.isclose(
            change,
            0.0,
            abs_tol=1e-9,
        ):
            summary["direction"] = "unchanged"

        elif change > 0:
            summary["direction"] = "increase"

        else:
            summary["direction"] = "decrease"

    return {
        "index": index,
        "unit": INDEX_UNITS[index],
        "source": (
            "Google Earth Engine - "
            "existing WebGIS statistics service"
        ),
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "monthly": monthly,
        "summary": summary,
        "tvdi_note": (
            "TVDI từng tháng sử dụng phương pháp "
            "của service hiện tại. Nếu biên khô/ẩm "
            "được tính riêng cho từng tháng, "
            "không diễn giải chênh lệch như "
            "mức thay đổi độ ẩm tuyệt đối."
            if index == "tvdi"
            else None
        ),
    }
