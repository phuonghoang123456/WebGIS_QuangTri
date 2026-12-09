"""Reviewed source registry. AI citations may refer only to these identifiers.

The local documents are historical context, never observations or validation
data. This module contains links and short original descriptions, not scraped
articles or a live web-search facility.
"""

from copy import deepcopy


SOURCES = [
    {
        "id": "era5_daily",
        "title": "ECMWF ERA5-Land Daily Aggregated — Google Earth Engine",
        "url": "https://developers.google.com/earth-engine/datasets/catalog/ECMWF_ERA5_LAND_DAILY_AGGR",
        "type": "dataset",
        "note": "Tái phân tích khí hậu; nhiệt độ không khí 2 m và tổng lượng mưa ngày. Không phải số đo độc lập tại trạm.",
    },
    {
        "id": "era5_paper",
        "title": "Muñoz-Sabater và cộng sự (2021), ERA5-Land",
        "url": "https://doi.org/10.5194/essd-13-4349-2021",
        "type": "methodology",
        "note": "Công bố khoa học mô tả phương pháp và đánh giá bộ dữ liệu ERA5-Land.",
    },
    {
        "id": "modis_ndvi",
        "title": "MODIS MOD13Q1 v061",
        "url": "https://developers.google.com/earth-engine/datasets/catalog/MODIS_061_MOD13Q1",
        "type": "dataset",
        "note": "NDVI 16 ngày, 250 m danh nghĩa, có cờ QA.",
    },
    {
        "id": "modis_lst",
        "title": "MODIS MOD11A2 v061",
        "url": "https://developers.google.com/earth-engine/datasets/catalog/MODIS_061_MOD11A2",
        "type": "dataset",
        "note": "LST ngày, tổ hợp 8 ngày, 1 km danh nghĩa, có cờ QA.",
    },
    {
        "id": "tvdi_method",
        "title": "Sandholt, Rasmussen & Andersen (2002), phương pháp TVDI",
        "url": "https://doi.org/10.1016/S0034-4257(01)00274-7",
        "type": "methodology",
        "note": "Cơ sở quan hệ nhiệt độ–thực vật; cách lấy phân vị và khớp chung hai biên trong ứng dụng là lựa chọn triển khai cần kiểm chứng tại địa phương.",
    },
    {
        "id": "wmo_normals",
        "title": "WMO — Climatological Standard Normals",
        "url": "https://community.wmo.int/site/knowledge-hub/programmes-and-initiatives/climate-services/wmo-climatological-normals",
        "type": "methodology",
        "note": "Chuẩn khí hậu dùng các giai đoạn 30 năm; hai khoảng ngắn không đủ để quy kết xu thế biến đổi khí hậu.",
    },
    {
        "id": "quangtri_directive_2024",
        "title": "Quảng Trị — Chỉ thị 03/CT-UBND ngày 06/05/2024 về phòng, chống hạn",
        "url": "https://www1.quangtri.gov.vn/chi-tiet-tin/-/view-article/1/13729062791727/1715068279122",
        "type": "historical_context",
        "note": "Tài liệu trước sáp nhập, công bố ngày 07/05/2024. Các dự báo trong văn bản không được dùng như số đo thực tế của khoảng đang chọn.",
    },
    {
        "id": "quangtri_plan_2024",
        "title": "Quảng Trị — Kế hoạch 114/KH-UBND ngày 27/05/2024 ứng phó hạn vụ Hè Thu",
        "url": "https://www1.quangtri.gov.vn/chi-tiet-tin/-/view-article/1/13729062791727/1716868297407",
        "type": "historical_context",
        "note": "Tài liệu quản lý địa phương cho vụ Hè Thu 2024; không thay thế dữ liệu đo kiểm chứng.",
    },
    {
        "id": "vietnam_scenarios_2020",
        "title": "IMHEN — Kịch bản biến đổi khí hậu, cập nhật năm 2020",
        "url": "https://imh.ac.vn/kich-ban-bien-doi-khi-hau-phien-ban-cap-nhat-nam-2020/",
        "type": "scenario_reference",
        "note": "Tài liệu kịch bản phục vụ tham khảo; số liệu dự tính không phải quan trắc của hai khoảng so sánh.",
    },
]


def get_comparison_sources():
    """Return independent dictionaries so callers cannot mutate the registry."""
    return deepcopy(SOURCES)


SOURCE_IDS = frozenset(source["id"] for source in SOURCES)