
import { useState } from "react";

import {
  Activity,
  Leaf,
  Thermometer,
  Droplets,
  MapPinned,
  CloudRain,
  RefreshCw,
  ChartNoAxesCombined,
} from "lucide-react";

import {
  ResponsiveContainer,
  LineChart,
  Line,
  BarChart,
  Bar,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
} from "recharts";

import { apiGet } from "../services/api";

import AnalysisInsights from "../components/AnalysisInsights";

import {
  safeNumber,
  buildDashboardInsights,
  buildMonthlyInsights,
  buildClimateInsights,
} from "../utils/analysisInsights";

/* ==========================================
   FORMAT DU LIEU
========================================== */

function formatNumber(value, digits = 2) {
  const number = safeNumber(value);

  if (number === null) {
    return "—";
  }

  return number.toLocaleString("vi-VN", {
    maximumFractionDigits: digits,
  });
}

function monthLabel(row) {
  if (row.label) {
    return row.label;
  }

  return `${row.year}-${String(
    row.month
  ).padStart(2, "0")}`;
}

function normalizeMonthly(rows) {
  if (!Array.isArray(rows)) {
    return [];
  }

  return rows
    .map((row) => ({
      ...row,
      label: monthLabel(row),
      min: safeNumber(row.min),
      mean: safeNumber(row.mean),
      max: safeNumber(row.max),
    }))
    .sort((a, b) =>
      a.label.localeCompare(b.label)
    );
}

function normalizeClimate(rows) {
  if (!Array.isArray(rows)) {
    return [];
  }

  return rows
    .map((row) => ({
      ...row,
      label: monthLabel(row),
      temperature_c: safeNumber(
        row.temperature_c
      ),
      rainfall_mm: safeNumber(
        row.rainfall_mm
      ),
    }))
    .sort((a, b) =>
      a.label.localeCompare(b.label)
    );
}

function countMonths(start, end) {
  const [startYear, startMonth] =
    start.split("-").map(Number);

  const [endYear, endMonth] =
    end.split("-").map(Number);

  return (
    (endYear - startYear) * 12 +
    endMonth -
    startMonth +
    1
  );
}

/* ==========================================
   THE THONG KE
========================================== */

function StatCard({
  title,
  value,
  unit,
  icon: Icon,
}) {
  return (
    <div className="stat-card">
      <div className="stat-card-icon">
        <Icon size={23} />
      </div>

      <div>
        <p>{title}</p>

        <h2>
          {value}
          {unit && <small> {unit}</small>}
        </h2>
      </div>
    </div>
  );
}

/* ==========================================
   COMPONENT BIEU DO DUNG CHUNG
========================================== */

function MonthlyChart({
  title,
  description,
  data = [],
  dataKey = "mean",
  color = "#059669",
  unit = "",
  type = "line",
  domain,
  digits = 3,
  loading = false,
  error = "",
}) {
  const validRows = data.filter(
    (row) =>
      safeNumber(row[dataKey]) !== null
  );

  const missingCount =
    data.length - validRows.length;

  return (
    <section
      className="panel"
      style={{
        minWidth: 0,
        margin: 0,
      }}
    >
      <div
        style={{
          display: "flex",
          alignItems: "flex-start",
          gap: "12px",
          marginBottom: "16px",
        }}
      >
        <div
          style={{
            width: "40px",
            height: "40px",
            borderRadius: "10px",
            background: `${color}15`,
            color,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            flexShrink: 0,
          }}
        >
          <ChartNoAxesCombined size={22} />
        </div>

        <div>
          <h2
            style={{
              fontSize: "17px",
              margin: 0,
            }}
          >
            {title}
          </h2>

          <p
            className="muted"
            style={{
              margin: "5px 0 0",
              fontSize: "13px",
            }}
          >
            {description}
          </p>
        </div>
      </div>

      {loading ? (
        <div
          className="notice"
          style={{
            minHeight: "200px",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
          }}
        >
          Đang tính toán dữ liệu theo tháng...
        </div>
      ) : error ? (
        <div className="notice notice-error">
          {error}
        </div>
      ) : validRows.length === 0 ? (
        <div
          style={{
            minHeight: "200px",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            color: "#64748b",
          }}
        >
          Chưa có dữ liệu hợp lệ để vẽ biểu đồ.
        </div>
      ) : (
        <>
          <div
            style={{
              width: "100%",
              height: "300px",
              minWidth: 0,
            }}
          >
            <ResponsiveContainer
              width="100%"
              height="100%"
            >
              {type === "bar" ? (
                <BarChart
                  data={data}
                  margin={{
                    top: 15,
                    right: 12,
                    left: 0,
                    bottom: 10,
                  }}
                >
                  <CartesianGrid
                    strokeDasharray="3 3"
                    stroke="#e2e8f0"
                    vertical={false}
                  />

                  <XAxis
                    dataKey="label"
                    tick={{ fontSize: 11 }}
                    minTickGap={15}
                  />

                  <YAxis
                    domain={domain}
                    tick={{ fontSize: 11 }}
                    unit={unit}
                    width={65}
                  />

                  <Tooltip
                    formatter={(value) => [
                      `${formatNumber(
                        value,
                        digits
                      )} ${unit}`,
                      title,
                    ]}
                  />

                  <Legend />

                  <Bar
                    dataKey={dataKey}
                    name={title}
                    fill={color}
                    radius={[5, 5, 0, 0]}
                    maxBarSize={45}
                  />
                </BarChart>
              ) : (
                <LineChart
                  data={data}
                  margin={{
                    top: 15,
                    right: 12,
                    left: 0,
                    bottom: 10,
                  }}
                >
                  <CartesianGrid
                    strokeDasharray="3 3"
                    stroke="#e2e8f0"
                    vertical={false}
                  />

                  <XAxis
                    dataKey="label"
                    tick={{ fontSize: 11 }}
                    minTickGap={15}
                  />

                  <YAxis
                    domain={domain}
                    tick={{ fontSize: 11 }}
                    unit={unit}
                    width={65}
                  />

                  <Tooltip
                    formatter={(value) => [
                      `${formatNumber(
                        value,
                        digits
                      )} ${unit}`,
                      title,
                    ]}
                  />

                  <Legend />

                  <Line
                    type="linear"
                    dataKey={dataKey}
                    name={title}
                    stroke={color}
                    strokeWidth={2.5}
                    connectNulls={false}
                    dot={{
                      r: 3.5,
                      fill: color,
                      stroke: "#ffffff",
                      strokeWidth: 1.5,
                    }}
                    activeDot={{ r: 6 }}
                  />
                </LineChart>
              )}
            </ResponsiveContainer>
          </div>

          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              flexWrap: "wrap",
              gap: "8px",
              borderTop: "1px solid #e2e8f0",
              paddingTop: "12px",
              fontSize: "12px",
              color: "#64748b",
            }}
          >
            <span>
              Số tháng có dữ liệu:{" "}
              {validRows.length}/{data.length}
            </span>

            {missingCount > 0 && (
              <span
                style={{ color: "#b45309" }}
              >
                Thiếu dữ liệu: {missingCount} tháng
              </span>
            )}
          </div>
        </>
      )}
    </section>
  );
}

/* ==========================================
   TRANG TONG QUAN
========================================== */

export default function Dashboard() {
  const [startDate, setStartDate] =
    useState("2020-01-01");

  const [endDate, setEndDate] =
    useState("2020-12-31");

  const [data, setData] = useState(null);

  const [analyzedPeriod, setAnalyzedPeriod] =
    useState(null);

  const [loading, setLoading] =
    useState(false);

  const [error, setError] =
    useState("");

  const [monthlyLoading, setMonthlyLoading] =
    useState(false);

  const [monthlyData, setMonthlyData] =
    useState({
      ndvi: [],
      lst: [],
      tvdi: [],
      climate: [],
    });

  const [monthlyErrors, setMonthlyErrors] =
    useState({});

  const invalidPeriod =
    !startDate ||
    !endDate ||
    startDate > endDate;

  const tooManyMonths =
    !invalidPeriod &&
    countMonths(startDate, endDate) > 36;

  /* ========================================
     TAI DU LIEU THEO THANG
  ======================================== */

  async function loadMonthlyData(start, end) {
    setMonthlyLoading(true);

    const params = {
      start_date: start,
      end_date: end,
    };

    const tasks = [
      {
        key: "climate",
        path: "/api/climate/monthly",
        params,
      },
      {
        key: "ndvi",
        path: "/api/statistics/monthly",
        params: {
          ...params,
          index: "ndvi",
        },
      },
      {
        key: "lst",
        path: "/api/statistics/monthly",
        params: {
          ...params,
          index: "lst",
        },
      },
      {
        key: "tvdi",
        path: "/api/statistics/monthly",
        params: {
          ...params,
          index: "tvdi",
        },
      },
    ];

    try {
      // Goi lan luot de han che qua tai GEE.
      for (const task of tasks) {
        try {
          const result = await apiGet(
            task.path,
            task.params
          );

          const rows =
            task.key === "climate"
              ? normalizeClimate(
                  result.monthly
                )
              : normalizeMonthly(
                  result.monthly
                );

          setMonthlyData((previous) => ({
            ...previous,
            [task.key]: rows,
          }));
        } catch (err) {
          setMonthlyErrors((previous) => ({
            ...previous,
            [task.key]:
              err.message ||
              "Không thể tải dữ liệu theo tháng.",
          }));
        }
      }
    } finally {
      setMonthlyLoading(false);
    }
  }

  /* ========================================
     PHAN TICH TONG QUAN
  ======================================== */

  async function handleAnalyze() {
    if (
      invalidPeriod ||
      loading ||
      monthlyLoading
    ) {
      return;
    }

    const start = startDate;
    const end = endDate;

    setLoading(true);
    setError("");
    setData(null);
    setAnalyzedPeriod(null);

    setMonthlyData({
      ndvi: [],
      lst: [],
      tvdi: [],
      climate: [],
    });

    setMonthlyErrors({});

    try {
      const result = await apiGet(
        "/api/statistics/dashboard",
        {
          start_date: start,
          end_date: end,
        }
      );

      setData(result);

      setAnalyzedPeriod({
        start,
        end,
      });

      if (countMonths(start, end) <= 36) {
        await loadMonthlyData(start, end);
      }
    } catch (err) {
      setError(
        err.message ||
          "Không thể phân tích dữ liệu tổng quan."
      );
    } finally {
      setLoading(false);
    }
  }

  /* ========================================
     TAO NHAN XET TU DONG
  ======================================== */

  const dashboardInsights = data
    ? buildDashboardInsights(data)
    : [];

  const temporalInsights = [
    ...(monthlyData.ndvi.length > 0
      ? buildMonthlyInsights(
          "ndvi",
          monthlyData.ndvi
        )
      : []),

    ...(monthlyData.lst.length > 0
      ? buildMonthlyInsights(
          "lst",
          monthlyData.lst
        )
      : []),

    ...(monthlyData.tvdi.length > 0
      ? buildMonthlyInsights(
          "tvdi",
          monthlyData.tvdi
        )
      : []),

    ...(monthlyData.climate.length > 0
      ? buildClimateInsights(
          monthlyData.climate
        )
      : []),
  ];

  const busy = loading || monthlyLoading;

  const analyzedTooLong =
    analyzedPeriod &&
    countMonths(
      analyzedPeriod.start,
      analyzedPeriod.end
    ) > 36;

  /* ========================================
     GIAO DIEN
  ======================================== */

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h1>
            Tổng quan WebGIS Quảng Trị
          </h1>

          <p>
            Giám sát thảm thực vật, nhiệt độ
            bề mặt, khô hạn và khí hậu
            theo khoảng thời gian.
          </p>
        </div>
      </div>

      {/* BO LOC THOI GIAN */}

      <section className="panel">
        <h2>
          Lựa chọn thời gian phân tích
        </h2>

        <div className="filter-row">
          <div className="control-group">
            <label htmlFor="dashboard-start">
              Từ ngày
            </label>

            <input
              id="dashboard-start"
              type="date"
              value={startDate}
              min="2010-01-01"
              max="2025-12-31"
              disabled={busy}
              onChange={(event) =>
                setStartDate(
                  event.target.value
                )
              }
            />
          </div>

          <div className="control-group">
            <label htmlFor="dashboard-end">
              Đến ngày
            </label>

            <input
              id="dashboard-end"
              type="date"
              value={endDate}
              min="2010-01-01"
              max="2025-12-31"
              disabled={busy}
              onChange={(event) =>
                setEndDate(
                  event.target.value
                )
              }
            />
          </div>

          <button
            type="button"
            className="primary-button"
            disabled={
              invalidPeriod || busy
            }
            onClick={handleAnalyze}
          >
            {busy
              ? "Đang phân tích..."
              : "Phân tích tổng quan"}
          </button>
        </div>

        {invalidPeriod && (
          <p className="notice notice-error">
            Vui lòng chọn khoảng thời gian
            hợp lệ. Ngày bắt đầu không được
            sau ngày kết thúc.
          </p>
        )}

        {tooManyMonths && (
          <p className="notice">
            Biểu đồ theo tháng hỗ trợ tối đa
            36 tháng mỗi lần phân tích.
            Các chỉ số tổng quan vẫn được
            yêu cầu tính toán bình thường.
          </p>
        )}

        <p className="muted">
          Dữ liệu chỉ được tính toán sau khi
          nhấn nút Phân tích tổng quan.
        </p>
      </section>

      {/* TRANG THAI TINH TOAN */}

      {loading && !data && (
        <div className="notice">
          <RefreshCw size={18} />

          Đang tổng hợp dữ liệu từ
          Google Earth Engine...
        </div>
      )}

      {monthlyLoading && (
        <div className="notice">
          <RefreshCw size={18} />

          Đang tính toán các biểu đồ
          biến động theo tháng.
          Quá trình này có thể mất
          vài phút.
        </div>
      )}

      {error && (
        <div className="notice notice-error">
          Không thể tải Dashboard: {error}
        </div>
      )}

      {analyzedPeriod && (
        <div className="notice">
          Kết quả phân tích từ{" "}
          <strong>
            {analyzedPeriod.start}
          </strong>
          {" "}đến{" "}
          <strong>
            {analyzedPeriod.end}
          </strong>
        </div>
      )}

      {/* 6 THE THONG KE */}

      <div className="stats-grid">
        <StatCard
          title="Diện tích nghiên cứu"
          value={formatNumber(
            data?.area_km2
          )}
          unit="km²"
          icon={MapPinned}
        />

        <StatCard
          title="NDVI trung bình"
          value={formatNumber(
            data?.ndvi?.mean,
            3
          )}
          icon={Leaf}
        />

        <StatCard
          title="LST trung bình"
          value={formatNumber(
            data?.lst?.mean
          )}
          unit="°C"
          icon={Thermometer}
        />

        <StatCard
          title="TVDI trung bình"
          value={formatNumber(
            data?.tvdi?.mean,
            3
          )}
          icon={Droplets}
        />

        <StatCard
          title="Nhiệt độ không khí"
          value={formatNumber(
            data?.climate?.mean_temperature_c
          )}
          unit="°C"
          icon={Activity}
        />

        <StatCard
          title="Tổng lượng mưa trong kỳ"
          value={formatNumber(
            data?.climate?.total_rainfall_mm
          )}
          unit="mm"
          icon={CloudRain}
        />
      </div>

      {/* BIEU DO BIEN DONG THEO THANG */}

      {data && !analyzedTooLong && (
        <>
          <div
            style={{
              marginTop: "25px",
              marginBottom: "15px",
            }}
          >
            <h2>
              Diễn biến môi trường theo tháng
            </h2>

            <p className="muted">
              Trực quan hóa dữ liệu viễn thám
              và khí hậu trong khoảng thời gian
              đã phân tích.
            </p>
          </div>

          <div
            style={{
              display: "grid",
              gridTemplateColumns:
                "repeat(auto-fit, minmax(min(100%, 420px), 1fr))",
              gap: "20px",
            }}
          >
            <MonthlyChart
              title="Biến động NDVI"
              description="Mức độ xanh của thảm thực vật"
              data={monthlyData.ndvi}
              color="#059669"
              domain={[-1, 1]}
              loading={
                monthlyLoading &&
                !monthlyData.ndvi.length &&
                !monthlyErrors.ndvi
              }
              error={monthlyErrors.ndvi}
            />

            <MonthlyChart
              title="Nhiệt độ bề mặt LST"
              description="Nhiệt độ bề mặt trung bình theo tháng"
              data={monthlyData.lst}
              color="#dc2626"
              unit="°C"
              digits={2}
              domain={["auto", "auto"]}
              loading={
                monthlyLoading &&
                !monthlyData.lst.length &&
                !monthlyErrors.lst
              }
              error={monthlyErrors.lst}
            />

            <MonthlyChart
              title="Biến động TVDI"
              description="Điều kiện khô ẩm tương đối"
              data={monthlyData.tvdi}
              color="#d97706"
              domain={[0, 1]}
              loading={
                monthlyLoading &&
                !monthlyData.tvdi.length &&
                !monthlyErrors.tvdi
              }
              error={monthlyErrors.tvdi}
            />

            <MonthlyChart
              title="Nhiệt độ không khí"
              description="Nhiệt độ trung bình tháng từ ERA5-Land"
              data={monthlyData.climate}
              dataKey="temperature_c"
              color="#ea580c"
              unit="°C"
              digits={2}
              domain={["auto", "auto"]}
              loading={
                monthlyLoading &&
                !monthlyData.climate.length &&
                !monthlyErrors.climate
              }
              error={monthlyErrors.climate}
            />

            <MonthlyChart
              title="Lượng mưa theo tháng"
              description="Tổng lượng mưa trong từng tháng hoặc phần tháng"
              data={monthlyData.climate}
              dataKey="rainfall_mm"
              type="bar"
              color="#0284c7"
              unit="mm"
              digits={2}
              domain={[0, "auto"]}
              loading={
                monthlyLoading &&
                !monthlyData.climate.length &&
                !monthlyErrors.climate
              }
              error={monthlyErrors.climate}
            />
          </div>
        </>
      )}

      {data && analyzedTooLong && (
        <div className="notice">
          Khoảng thời gian đã phân tích vượt
          quá 36 tháng. Hãy chọn khoảng ngắn
          hơn để xem biểu đồ theo tháng.
        </div>
      )}

      {/* NHAN XET TONG QUAN */}

      {data && (
        <AnalysisInsights
          title="Nhận xét tổng quan môi trường"
          subtitle="Đánh giá tự động dựa trên các chỉ số tổng hợp từ Google Earth Engine."
          insights={dashboardInsights}
        />
      )}

      {/* NHAN XET BIEN DONG */}

      {data && !analyzedTooLong && (
        <AnalysisInsights
          title="Nhận xét diễn biến theo thời gian"
          subtitle="Phân tích tháng cao nhất, thấp nhất, mức biến động và các cảnh báo tham khảo."
          insights={temporalInsights}
          loading={monthlyLoading}
        />
      )}

      {/* THONG TIN NGUON DU LIEU */}

      <section
        className="panel"
        style={{ marginTop: "24px" }}
      >
        <h2>Thông tin dữ liệu</h2>

        <p>
          <strong>Khu vực:</strong>{" "}
          Quảng Trị trước năm 2025
        </p>

        <p>
          <strong>Khoảng thời gian:</strong>{" "}
          {analyzedPeriod
            ? `${analyzedPeriod.start} đến ${analyzedPeriod.end}`
            : "Chưa thực hiện phân tích"}
        </p>

        <p>
          <strong>Dữ liệu viễn thám:</strong>{" "}
          MODIS MOD13Q1 / MOD11A2
        </p>

        <p>
          <strong>Dữ liệu khí hậu:</strong>{" "}
          ERA5-Land
        </p>

        <p>
          <strong>Phương pháp nhận xét:</strong>{" "}
          Phân tích thống kê và các ngưỡng
          đánh giá tham khảo.
        </p>

        <p>
          <strong>Lưu ý:</strong>{" "}
          Các tháng thiếu dữ liệu không
          được thay thế bằng giá trị 0.
          Các nhận xét không phải dự báo
          khí tượng hoặc cảnh báo thiên tai
          chính thức.
        </p>

        <p>
          <strong>Giới hạn TVDI:</strong>{" "}
          Nếu biên khô và biên ẩm được xác định
          riêng cho từng tháng, cần thận trọng
          khi so sánh TVDI giữa các tháng.
        </p>
      </section>
    </div>
  );
}
