
from flask import Blueprint, jsonify, request, current_app

from backend.routes.date_range import (
    parse_period,
    end_exclusive,
)

from backend.services.chirps_service import (
    get_chirps_statistics,
    get_chirps_monthly,
)

from backend.services.modis_service import (
    get_modis_ndvi_statistics,
    get_modis_lst_statistics,
)

from backend.services.soil_moisture_service import (
    get_soil_moisture_statistics,
)


research_bp = Blueprint(
    "research",
    __name__,
    url_prefix="/api/research",
)


DATA_SOURCES = [
    {
        "id": "chirps",
        "name": "CHIRPS Daily",
        "dataset": "UCSB-CHG/CHIRPS/DAILY",
        "indicator": "Rainfall",
        "scale_m": 5566,
        "unit": "mm",
        "start_year": 2010,
        "end_year": 2025,
    },
    {
        "id": "modis_ndvi",
        "name": "MODIS MOD13Q1",
        "dataset": "MODIS/061/MOD13Q1",
        "indicator": "NDVI",
        "scale_m": 250,
        "unit": "dimensionless",
        "start_year": 2010,
        "end_year": 2025,
    },
    {
        "id": "modis_lst",
        "name": "MODIS MOD11A2",
        "dataset": "MODIS/061/MOD11A2",
        "indicator": "LST",
        "scale_m": 1000,
        "unit": "Celsius",
        "start_year": 2010,
        "end_year": 2025,
    },
    {
        "id": "soil_moisture",
        "name": "ERA5-Land",
        "dataset": "ECMWF/ERA5_LAND/MONTHLY_AGGR",
        "indicator": "Soil moisture",
        "scale_m": 11132,
        "unit": "m3/m3",
        "start_year": 2010,
        "end_year": 2025,
    },
]


def get_period(monthly=False):
    start, end = parse_period(2010, 2025)

    if monthly:
        from datetime import timedelta

        if start.day != 1 or (
            end + timedelta(days=1)
        ).day != 1:
            raise ValueError(
                "Khoang thoi gian phai gom cac thang tron ven"
            )

    return start.isoformat(), end_exclusive(end)


def handle_statistics(function, monthly=False):
    try:
        start, end = get_period(monthly=monthly)

        result = function(start, end)

        return jsonify(result), 200

    except ValueError as error:
        return jsonify({
            "status": "ERROR",
            "error": str(error),
        }), 400

    except Exception:
        current_app.logger.exception(
            "Research data request failed"
        )

        return jsonify({
            "status": "ERROR",
            "error": "Khong the truy van du lieu GEE",
        }), 503


@research_bp.get("/sources")
def research_sources():
    return jsonify({
        "status": "SUCCESS",
        "sources": DATA_SOURCES,
    })


@research_bp.get("/chirps/statistics")
def chirps_statistics():
    return handle_statistics(
        get_chirps_statistics
    )


@research_bp.get("/chirps/monthly")
def chirps_monthly():
    try:
        year = int(
            request.args.get("year", "2020")
        )

        if not 2010 <= year <= 2025:
            raise ValueError(
                "Nam phai trong khoang 2010-2025"
            )

        result = get_chirps_monthly(year)

        return jsonify({
            "status": (
                "SUCCESS"
                if all(
                    item["status"] == "SUCCESS"
                    for item in result
                )
                else "INCOMPLETE"
            ),
            "source": "CHIRPS",
            "year": year,
            "data": result,
        })

    except ValueError as error:
        return jsonify({
            "status": "ERROR",
            "error": str(error),
        }), 400

    except Exception:
        current_app.logger.exception(
            "CHIRPS monthly request failed"
        )

        return jsonify({
            "status": "ERROR",
            "error": "Khong the truy van CHIRPS",
        }), 503


@research_bp.get("/modis/ndvi")
def modis_ndvi():
    return handle_statistics(
        get_modis_ndvi_statistics
    )


@research_bp.get("/modis/lst")
def modis_lst():
    return handle_statistics(
        get_modis_lst_statistics
    )


@research_bp.get("/soil-moisture")
def soil_moisture():
    return handle_statistics(
        get_soil_moisture_statistics,
        monthly=True,
    )


@research_bp.get("/summary")
def research_summary():
    try:
        start, end = get_period(monthly=True)

        results = {
            "rainfall": get_chirps_statistics(
                start, end
            ),
            "ndvi": get_modis_ndvi_statistics(
                start, end
            ),
            "lst": get_modis_lst_statistics(
                start, end
            ),
            "soil_moisture": (
                get_soil_moisture_statistics(
                    start, end
                )
            ),
        }

        complete = all(
            item["status"] == "SUCCESS"
            for item in results.values()
        )

        return jsonify({
            "status": (
                "SUCCESS"
                if complete
                else "INCOMPLETE"
            ),
            "start_date": start,
            "end_date_exclusive": end,
            "data": results,
        })

    except ValueError as error:
        return jsonify({
            "status": "ERROR",
            "error": str(error),
        }), 400

    except Exception:
        current_app.logger.exception(
            "Research summary request failed"
        )

        return jsonify({
            "status": "ERROR",
            "error": "Khong the tong hop du lieu",
        }), 503
