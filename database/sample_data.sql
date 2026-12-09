
-- =====================================================
-- WEBGIS QUANG TRI
-- DU LIEU MAU POSTGRESQL
-- =====================================================
-- Chay sau khi khoi tao database bang schema.sql
-- =====================================================

INSERT INTO public.webgis_layers (
    code,
    name,
    description,
    source,
    is_enabled,
    display_order,
    updated_at
)
VALUES
(
    'ndvi',
    'Chỉ số thực vật NDVI',
    'Chỉ số thực vật từ ảnh vệ tinh Landsat',
    'GEE',
    TRUE,
    1,
    CURRENT_TIMESTAMP
),
(
    'lst',
    'Nhiệt độ bề mặt LST',
    'Nhiệt độ bề mặt từ ảnh vệ tinh Landsat',
    'GEE',
    TRUE,
    2,
    CURRENT_TIMESTAMP
),
(
    'tvdi',
    'Chỉ số khô hạn TVDI',
    'Chỉ số khô hạn từ NDVI và LST',
    'GEE',
    TRUE,
    3,
    CURRENT_TIMESTAMP
)
ON CONFLICT (code) DO NOTHING;
