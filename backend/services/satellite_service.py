
from datetime import date, timedelta

import ee

from backend.services.gee_service import (
    initialize_gee,
    get_quangtri_geometry,
)

VALID = ("ndvi", "lst", "tvdi")

VIS = {
    "ndvi": {
        "min": -0.2,
        "max": 0.9,
        "palette": [
            "#8c510a",
            "#d8b365",
            "#f6e8c3",
            "#c7eae5",
            "#5ab4ac",
            "#01665e",
        ],
    },
    "lst": {
        "min": 15,
        "max": 45,
        "palette": [
            "#313695",
            "#74add1",
            "#ffffbf",
            "#fdae61",
            "#a50026",
        ],
    },
    "tvdi": {
        "min": 0,
        "max": 1,
        "palette": [
            "#2166ac",
            "#67a9cf",
            "#d1e5f0",
            "#fddbc7",
            "#ef8a62",
            "#b2182b",
        ],
    },
}


def normalize_period(
    year,
    start_date=None,
    end_date=None,
):
    year = int(year)

    if not 2010 <= year <= 2025:
        raise ValueError(
            "MODIS hỗ trợ giai đoạn 2010–2025."
        )

    if start_date is None:
        start_date = f"{year}-01-01"

    if end_date is None:
        end_date = f"{year + 1}-01-01"

    start = date.fromisoformat(start_date)
    end = date.fromisoformat(end_date)

    if start >= end:
        raise ValueError(
            "Ngày bắt đầu phải trước ngày kết thúc."
        )

    if start.year < 2010 or end > date(2026, 1, 1):
        raise ValueError(
            "Khoảng thời gian phải thuộc 2010–2025."
        )

    return start.isoformat(), end.isoformat()


def mask_scale(image):
    qa = image.select("QA_PIXEL")

    clear = (
        qa.bitwiseAnd(1).eq(0)
        .And(qa.bitwiseAnd(1 << 1).eq(0))
        .And(qa.bitwiseAnd(1 << 2).eq(0))
        .And(qa.bitwiseAnd(1 << 3).eq(0))
        .And(qa.bitwiseAnd(1 << 4).eq(0))
    )

    optical = (
        image.select(["SR_B4", "SR_B5"])
        .multiply(0.0000275)
        .add(-0.2)
    )

    thermal = (
        image.select("ST_B10")
        .multiply(0.00341802)
        .add(149.0)
        .subtract(273.15)
        .rename("LST")
    )

    return (
        image.addBands(
            optical,
            overwrite=True,
        )
        .addBands(
            thermal,
            overwrite=True,
        )
        .updateMask(clear)
        .updateMask(
            image.select("QA_RADSAT").eq(0)
        )
    )


def modis_composites(start_date, end_date, indices=("ndvi", "lst")):
    from backend.services.modis_service import prepare_ndvi, prepare_lst
    from backend.services.data_harmonization_service import get_weighted_composite
    initialize_gee()
    geom = get_quangtri_geometry()
    output, counts = {}, {}
    for key, dataset, raw_band, band, days, prepare in (
        ("ndvi", "MODIS/061/MOD13Q1", "NDVI", "NDVI", 16, prepare_ndvi),
        ("lst", "MODIS/061/MOD11A2", "LST_Day_1km", "LST", 8, prepare_lst),
    ):
        if key not in indices:
            continue
        search = (date.fromisoformat(start_date) - timedelta(days=days-1)).isoformat()
        raw = ee.ImageCollection(dataset).filterBounds(geom).filterDate(search, end_date)
        counts[key] = raw.size().getInfo()
        if not counts[key]:
            raise ValueError(f"Khong co anh MODIS {band} trong khoang da chon.")
        projection = ee.Image(raw.first()).select(raw_band).projection()
        output[key] = get_weighted_composite(raw.map(prepare), band, start_date, end_date, days, projection)
    return output, counts


def paired_modis(start_date, end_date):
    output, counts = modis_composites(start_date, end_date)
    ndvi, lst = output["ndvi"], output["lst"]
    projection = lst.projection()
    coverage = ndvi.mask().unmask(0, False).setDefaultProjection(ndvi.projection()).reduceResolution(ee.Reducer.mean(), maxPixels=1024).reproject(crs=projection)
    ndvi = ndvi.reduceResolution(ee.Reducer.mean(), maxPixels=1024).reproject(crs=projection).updateMask(coverage.gte(0.5))
    joint = ndvi.mask().And(lst.mask())
    return ndvi.addBands(lst).updateMask(joint).clip(get_quangtri_geometry()), counts


def calculate_tvdi(ndvi, lst):
    """
    Tính TVDI từ quan hệ NDVI-LST.

    Wet edge: phân vị 5% của LST
    Dry edge: phân vị 95% của LST

    Hồi quy tuyến tính theo nhóm NDVI.
    """
    geom = get_quangtri_geometry()

    # Chỉ xét vùng NDVI có giá trị hợp lý
    # cho phân tích quan hệ thực vật - nhiệt.
    valid_ndvi = ndvi.updateMask(
        ndvi.gte(0).And(ndvi.lte(1))
    )

    valid_lst = lst.updateMask(
        valid_ndvi.mask()
    )

    bins = ee.List.sequence(0, 19)

    def calculate_edges(index):
        index = ee.Number(index)

        lower = index.divide(20)
        upper = index.add(1).divide(20)

        bin_mask = (
            valid_ndvi.gte(lower)
            .And(valid_ndvi.lt(upper))
        )

        bin_lst = valid_lst.updateMask(
            bin_mask
        )

        values = bin_lst.reduceRegion(
            reducer=ee.Reducer.percentile(
                [5, 95]
            ),
            geometry=geom,
            scale=1000,
            bestEffort=True,
            maxPixels=1e10,
            tileScale=4,
        )

        return ee.Feature(
            None,
            {
                "x": lower.add(upper).divide(2),
                "wet": values.get("LST_p5"),
                "dry": values.get("LST_p95"),
            },
        )

    edges = ee.FeatureCollection(
        bins.map(calculate_edges)
    ).filter(
        ee.Filter.notNull(
            ["wet", "dry"]
        )
    )

    valid_bins = edges.size().getInfo()

    if valid_bins < 3:
        raise ValueError(
            "Không đủ nhóm NDVI hợp lệ "
            "để ước tính biên ẩm và biên khô. "
            "Hãy chọn khoảng thời gian dài hơn."
        )

    wet_fit = edges.reduceColumns(
        reducer=ee.Reducer.linearFit(),
        selectors=["x", "wet"],
    )

    dry_fit = edges.reduceColumns(
        reducer=ee.Reducer.linearFit(),
        selectors=["x", "dry"],
    )

    # Kiểm tra hệ số hồi quy trước khi
    # đưa vào công thức tính TVDI.
    wet_values = wet_fit.getInfo()
    dry_values = dry_fit.getInfo()

    required = ("scale", "offset")

    if any(
        wet_values.get(key) is None
        or dry_values.get(key) is None
        for key in required
    ):
        raise ValueError(
            "Không thể xác định đường biên "
            "ẩm/khô từ dữ liệu hiện tại."
        )

    wet_slope = ee.Number(
        wet_values["scale"]
    )

    wet_offset = ee.Number(
        wet_values["offset"]
    )

    dry_slope = ee.Number(
        dry_values["scale"]
    )

    dry_offset = ee.Number(
        dry_values["offset"]
    )

    wet_line = (
        ndvi.multiply(wet_slope)
        .add(wet_offset)
    )

    dry_line = (
        ndvi.multiply(dry_slope)
        .add(dry_offset)
    )

    denominator = dry_line.subtract(
        wet_line
    )

    # Chỉ tính tại những pixel có
    # biên khô lớn hơn biên ẩm.
    valid_denominator = denominator.gt(
        0.001
    )

    tvdi = (
        lst.subtract(wet_line)
        .divide(
            denominator.where(
                valid_denominator.Not(),
                1,
            )
        )
        .updateMask(valid_denominator)
        .updateMask(
            ndvi.gte(0).And(ndvi.lte(1))
        )
        .clamp(0, 1)
        .rename("TVDI")
    )

    return tvdi


def layer(
    index,
    year,
    start_date=None,
    end_date=None,
):
    index = str(index).lower()

    if index not in VALID:
        raise ValueError(
            "Chỉ số phải là ndvi, lst hoặc tvdi."
        )

    start_date, end_date = normalize_period(year, start_date, end_date)
    if index in ("ndvi", "lst"):
        output, _ = modis_composites(start_date, end_date, (index,))
        return output[index].clip(get_quangtri_geometry())
    image, _ = paired_modis(start_date, end_date)
    return calculate_tvdi(image.select("NDVI"), image.select("LST"))


def tiles(
    index,
    year,
    start_date=None,
    end_date=None,
):
    index = str(index).lower()

    if index not in VALID:
        raise ValueError(
            "Chỉ số không hợp lệ."
        )

    start_date, end_date = normalize_period(
        year,
        start_date,
        end_date,
    )

    image = layer(
        index,
        year,
        start_date,
        end_date,
    )

    visualization = VIS[index]

    map_info = image.getMapId(
        visualization
    )

    return {
        "index": index,
        "year": int(year),
        "start_date": start_date,
        "end_date_exclusive": end_date,
        "tile_url": map_info[
            "tile_fetcher"
        ].url_format,
        "visualization": visualization,
        "source": (
            "MODIS MOD13Q1 / MOD11A2, "
            "Google Earth Engine"
        ),
    }


def statistics(
    index,
    year,
    start_date=None,
    end_date=None,
):
    index = str(index).lower()

    if index not in VALID:
        raise ValueError(
            "Chỉ số không hợp lệ."
        )

    start_date, end_date = normalize_period(
        year,
        start_date,
        end_date,
    )

    image = layer(
        index,
        year,
        start_date,
        end_date,
    )

    band = {
        "ndvi": "NDVI",
        "lst": "LST",
        "tvdi": "TVDI",
    }[index]

    scale = 250 if index == "ndvi" else 1000

    result = image.reduceRegion(
        reducer=(
            ee.Reducer.mean().combine(
                ee.Reducer.minMax(),
                sharedInputs=True,
            )
        ),
        geometry=get_quangtri_geometry(),
        scale=scale,
        bestEffort=True,
        maxPixels=1e10,
        tileScale=4,
    ).getInfo()

    if not result:
        raise ValueError(
            "Không có pixel hợp lệ "
            "để tính thống kê."
        )

    mean = result.get(
        f"{band}_mean"
    )

    minimum = result.get(
        f"{band}_min"
    )

    maximum = result.get(
        f"{band}_max"
    )

    if (
        mean is None
        or minimum is None
        or maximum is None
    ):
        raise ValueError(
            "Không có đủ dữ liệu hợp lệ "
            f"để thống kê {index.upper()}."
        )

    return {
        "index": index,
        "year": int(year),
        "start_date": start_date,
        "end_date_exclusive": end_date,
        "mean": mean,
        "min": minimum,
        "max": maximum,
        "scale_m": scale,
    }