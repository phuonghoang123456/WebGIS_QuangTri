
import { useState } from "react";

import {
  Thermometer,
  CloudRain,
  CalendarDays,
  TrendingUp,
  TrendingDown,
  Droplets,
  RefreshCw,
} from "lucide-react";

import DateRangeFilter from "./DateRangeFilter";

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
  ReferenceLine,
} from "recharts";

import {
  getClimateMonthly,
  summarizeClimate,
  formatClimateNumber,
} from "../services/climateService";

import {
  recordAnalysis,
} from "../services/usageService";

import AnalysisInsights from "../components/AnalysisInsights";

import {
  safeNumber,
  buildClimateInsights,
} from "../utils/analysisInsights";

/* ==========================================
   DINH DANG DU LIEU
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

function formatMonth(item) {
  if (!item) {
    return "—";
  }

  return `Tháng ${item.month}/${item.year}`;
}

/* ==========================================
   CHUAN HOA DU LIEU KHI HAU
========================================== */

function normalizeClimateData(
  rows,
  start,
  end
) {
  if (!Array.isArray(rows)) {
    return [];
  }

  const [startYear, startMonth] =
    start.split("-").map(Number);

  const [endYear, endMonth] =
    end.split("-").map(Number);

  const lookup = new Map();

  for (const row of rows) {
    const year = Number(
      row.year ?? startYear
    );

    const month = Number(row.month);

    const label = `${year}-${String(
      month
    ).padStart(2, "0")}`;

    lookup.set(label, {
      ...row,
      year,
      month,
      label,
      temperature_c: safeNumber(
        row.temperature_c
      ),
      rainfall_mm: safeNumber(
        row.rainfall_mm
      ),
    });
  }

  const result = [];

  let year = startYear;
  let month = startMonth;

  while (
    year < endYear ||
    (year === endYear && month <= endMonth)
  ) {
    const label = `${year}-${String(
      month
    ).padStart(2, "0")}`;

    const daysInMonth = new Date(
      Date.UTC(year, month, 0)
    ).getUTCDate();

    const monthStart = `${label}-01`;

    const monthEnd = `${label}-${String(
      daysInMonth
    ).padStart(2, "0")}`;

    const actualStart =
      start > monthStart
        ? start
        : monthStart;

    const actualEnd =
      end < monthEnd
        ? end
        : monthEnd;

    const expectedDays =
      Math.round(
        (
          Date.parse(actualEnd) -
          Date.parse(actualStart)
        ) / 86400000
      ) + 1;

    const partialMonth =
      expectedDays < daysInMonth;

    const existing = lookup.get(label);

    result.push({
      ...existing,

      year,
      month,
      label,

      temperature_c:
        existing?.temperature_c ?? null,

      rainfall_mm:
        existing?.rainfall_mm ?? null,

      days:
        safeNumber(existing?.days),

      expected_days: expectedDays,

      partial_month: partialMonth,
    });

    month += 1;

    if (month > 12) {
      month = 1;
      year += 1;
    }
  }

  return result;
}

/* ==========================================
   TINH GIA TRI CUC TRI
========================================== */

function getClimateExtremes(monthly) {
  const temperatures = monthly.filter(
    (item) =>
      safeNumber(
        item.temperature_c
      ) !== null
  );

  const rainfalls = monthly.filter(
    (item) =>
      safeNumber(
        item.rainfall_mm
      ) !== null
  );

  const hottest = temperatures.length
    ? temperatures.reduce(
        (best, item) =>
          item.temperature_c >
          best.temperature_c
            ? item
            : best
      )
    : null;

  const coolest = temperatures.length
    ? temperatures.reduce(
        (best, item) =>
          item.temperature_c <
          best.temperature_c
            ? item
            : best
      )
    : null;

  const wettest = rainfalls.length
    ? rainfalls.reduce(
        (best, item) =>
          item.rainfall_mm >
          best.rainfall_mm
            ? item
            : best
      )
    : null;

  const driest = rainfalls.length
    ? rainfalls.reduce(
        (best, item) =>
          item.rainfall_mm <
          best.rainfall_mm
            ? item
            : best
      )
    : null;

  const temperatureRange =
    hottest && coolest
      ? hottest.temperature_c -
        coolest.temperature_c
      : null;

  return {
    hottest,
    coolest,
    wettest,
    driest,
    temperatureRange,

    availableTemperatureMonths:
      temperatures.length,

    availableRainfallMonths:
      rainfalls.length,
  };
}

/* ==========================================
   COMPONENT THE THONG KE
========================================== */

function ClimateStatCard({
  title,
  value,
  unit,
  subtitle,
  icon: Icon,
  color = "#087f70",
}) {
  return (
    <div className="stat-card">
      <div
        className="stat-card-icon"
        style={{
          color,
          background: `${color}15`,
        }}
      >
        <Icon size={23} />
      </div>

      <div style={{ minWidth: 0 }}>
        <p>{title}</p>

        <h2>
          {value}

          {unit && (
            <small> {unit}</small>
          )}
        </h2>

        {subtitle && (
          <div
            style={{
              fontSize: "12px",
              color: "#64748b",
              marginTop: "6px",
            }}
          >
            {subtitle}
          </div>
        )}
      </div>
    </div>
  );
}

/* ==========================================
   COMPONENT TRANG PHAN TICH KHI HAU
========================================== */

export default function ClimateAnalysis() {
  const [start, setStart] =
    useState("2020-01-01");

  const [end, setEnd] =
    useState("2020-12-31");

  const [period, setPeriod] =
    useState(null);

  const [data, setData] =
    useState(null);

  const [loading, setLoading] =
    useState(false);

  const [error, setError] =
    useState("");

  const [historyError, setHistoryError] =
    useState("");

  /* ========================================
     PHAN TICH KHI HAU
  ======================================== */

  async function analyze() {
    if (loading) return;

    if (!start || !end || start > end) {
      setError(
        "Khoảng ngày không hợp lệ."
      );

      return;
    }

    const analyzedStart = start;
    const analyzedEnd = end;

    setLoading(true);
    setError("");
    setHistoryError("");
    setData(null);
    setPeriod(null);

    try {
      const result =
        await getClimateMonthly({
          start_date: analyzedStart,
          end_date: analyzedEnd,
        });

      setData(result);

      setPeriod({
        start: analyzedStart,
        end: analyzedEnd,
      });

      /* ====================================
         GHI NHAN LICH SU PHAN TICH
      ==================================== */

      try {
        await recordAnalysis(
          "climate",

          `Phân tích khí hậu từ ${analyzedStart} đến ${analyzedEnd}`
        );
      } catch (historyErr) {
        console.error(
          "Không lưu được lịch sử phân tích:",
          historyErr
        );

        setHistoryError(
          `Đã phân tích thành công nhưng chưa lưu được lịch sử: ${
            historyErr.message ||
            "Lỗi không xác định"
          }`
        );
      }
    } catch (err) {
      setError(
        err.message ||
          "Không thể phân tích khí hậu."
      );
    } finally {
      setLoading(false);
    }
  }

  /* ========================================
     CHUAN HOA KET QUA
  ======================================== */

  const monthly =
    data && period
      ? normalizeClimateData(
          data.monthly,
          period.start,
          period.end
        )
      : [];

  const summary =
    summarizeClimate(monthly);

  const extremes =
    getClimateExtremes(monthly);

  const chartData = monthly.map(
    (item) => ({
      month: `T${item.month}/${item.year}`,

      temperature:
        item.temperature_c,

      rainfall:
        item.rainfall_mm,

      partial_month:
        item.partial_month,
    })
  );

  const hasTemperature =
    extremes.availableTemperatureMonths > 0;

  const hasRainfall =
    extremes.availableRainfallMonths > 0;

  const missingTemperatureMonths =
    monthly.length -
    extremes.availableTemperatureMonths;

  const missingRainfallMonths =
    monthly.length -
    extremes.availableRainfallMonths;

  const partialMonths =
    monthly.filter(
      (item) => item.partial_month
    );

  /* ========================================
     NHAN XET VA CANH BAO TU DONG
  ======================================== */

  const climateInsights = data
    ? buildClimateInsights({
        monthly,
      })
    : [];

  const additionalInsights = [];

  if (
    extremes.temperatureRange !== null &&
    extremes.availableTemperatureMonths >= 2
  ) {
    additionalInsights.push({
      title:
        "Biên độ nhiệt độ trong kỳ",

      text:
        `Chênh lệch giữa nhiệt độ trung bình tháng cao nhất và thấp nhất đạt ` +
        `${formatNumber(extremes.temperatureRange)}°C. ` +
        `Giá trị này phản ánh mức biến động nhiệt độ giữa các tháng có dữ liệu trong kỳ nghiên cứu.`,

      level: "info",
    });
  }

  if (
    missingTemperatureMonths > 0 ||
    missingRainfallMonths > 0
  ) {
    additionalInsights.push({
      title:
        "Mức độ đầy đủ của dữ liệu",

      text:
        `Thiếu dữ liệu nhiệt độ ở ${missingTemperatureMonths} tháng và thiếu dữ liệu lượng mưa ở ${missingRainfallMonths} tháng. ` +
        `Các nhận xét chỉ dựa trên những giá trị hợp lệ hiện có. ` +
        `Dữ liệu thiếu không được thay bằng giá trị 0.`,

      level: "warning",
    });
  }

  if (partialMonths.length > 0) {
    additionalInsights.push({
      title:
        "Lưu ý về tháng không đầy đủ",

      text:
        `Khoảng thời gian phân tích có ${partialMonths.length} tháng không đầy đủ số ngày. ` +
        `Tổng lượng mưa của các tháng này không nên được so sánh trực tiếp với tổng lượng mưa của tháng đầy đủ.`,

      level: "neutral",
    });
  }

  const allInsights = [
    ...climateInsights,
    ...additionalInsights,
  ];

  /* ========================================
     GIAO DIEN TRANG KHI HAU
  ======================================== */

  return (
    <div className="page">

      {/* TIEU DE TRANG */}

      <div className="page-header">
        <div>
          <h1>
            Phân tích khí hậu Quảng Trị
          </h1>

          <p>
            Phân tích nhiệt độ không khí,
            lượng mưa, diễn biến khí hậu
            và cảnh báo tham khảo
            từ dữ liệu ERA5-Land.
          </p>
        </div>
      </div>

      {/* BO LOC THOI GIAN */}

      <DateRangeFilter
        start={start}
        end={end}
        onStart={setStart}
        onEnd={setEnd}
        onAnalyze={analyze}
        loading={loading}
        label="Phân tích khí hậu"
      />

      {/* THONG TIN KHOANG THOI GIAN */}

      {period && (
        <div className="notice">
          Kết quả phân tích từ{" "}

          <strong>
            {period.start}
          </strong>

          {" "}đến{" "}

          <strong>
            {period.end}
          </strong>
        </div>
      )}

      {/* TRANG THAI DANG PHAN TICH */}

      {loading && (
        <div className="notice">
          <RefreshCw size={18} />

          Đang phân tích dữ liệu khí hậu
          từ Google Earth Engine...
        </div>
      )}

      {/* THONG BAO LOI */}

      {historyError && (
        <div
          className="notice notice-error"
          role="alert"
        >
          {historyError}
        </div>
      )}

      {error && (
        <div
          className="notice notice-error"
          role="alert"
        >
          {error}
        </div>
      )}

      {/* THONG KE TONG QUAN */}

      <div className="stats-grid">

        <ClimateStatCard
          title="Nhiệt độ trung bình kỳ"
          value={formatClimateNumber(
            summary.meanTemperature
          )}
          unit="°C"
          icon={Thermometer}
          color="#ea580c"
          subtitle={
            data
              ? `Có dữ liệu ${extremes.availableTemperatureMonths}/${monthly.length} tháng`
              : ""
          }
        />

        <ClimateStatCard
          title={
            missingRainfallMonths > 0
              ? "Tổng lượng mưa hiện có"
              : "Tổng lượng mưa trong kỳ"
          }
          value={formatClimateNumber(
            summary.totalRainfall
          )}
          unit="mm"
          icon={CloudRain}
          color="#0284c7"
          subtitle={
            data
              ? `Có dữ liệu ${extremes.availableRainfallMonths}/${monthly.length} tháng`
              : ""
          }
        />

        <ClimateStatCard
          title="Số tháng có dữ liệu nhiệt độ"
          value={
            data
              ? `${extremes.availableTemperatureMonths}/${monthly.length}`
              : "—"
          }
          icon={CalendarDays}
          color="#059669"
        />

      </div>

      {/* THONG KE CUC TRI */}

      {data && (
        <>
          <div
            style={{
              marginTop: "24px",
              marginBottom: "14px",
            }}
          >
            <h2>
              Các giá trị khí hậu nổi bật
            </h2>

            <p className="muted">
              Giá trị cao nhất và thấp nhất
              trong các tháng có dữ liệu.
            </p>
          </div>

          <div
            style={{
              display: "grid",
              gridTemplateColumns:
                "repeat(auto-fit, minmax(min(100%, 220px), 1fr))",
              gap: "16px",
              marginBottom: "24px",
            }}
          >

            <ClimateStatCard
              title="Tháng nóng nhất"
              value={formatNumber(
                extremes.hottest
                  ?.temperature_c
              )}
              unit="°C"
              subtitle={formatMonth(
                extremes.hottest
              )}
              icon={TrendingUp}
              color="#dc2626"
            />

            <ClimateStatCard
              title="Tháng mát nhất"
              value={formatNumber(
                extremes.coolest
                  ?.temperature_c
              )}
              unit="°C"
              subtitle={formatMonth(
                extremes.coolest
              )}
              icon={TrendingDown}
              color="#2563eb"
            />

            <ClimateStatCard
              title="Tháng mưa nhiều nhất"
              value={formatNumber(
                extremes.wettest
                  ?.rainfall_mm
              )}
              unit="mm"
              subtitle={
                formatMonth(
                  extremes.wettest
                ) +
                (
                  extremes.wettest
                    ?.partial_month
                    ? " (một phần tháng)"
                    : ""
                )
              }
              icon={CloudRain}
              color="#0284c7"
            />

            <ClimateStatCard
              title="Tháng mưa ít nhất"
              value={formatNumber(
                extremes.driest
                  ?.rainfall_mm
              )}
              unit="mm"
              subtitle={
                formatMonth(
                  extremes.driest
                ) +
                (
                  extremes.driest
                    ?.partial_month
                    ? " (một phần tháng)"
                    : ""
                )
              }
              icon={Droplets}
              color="#d97706"
            />

          </div>
        </>
      )}

      {/* THONG BAO CHAT LUONG DU LIEU */}

      {data &&
        (
          missingTemperatureMonths > 0 ||
          missingRainfallMonths > 0
        ) && (
          <div
            className="notice"
            style={{
              background: "#fffbeb",
              color: "#92400e",
              border: "1px solid #fde68a",
            }}
          >
            Dữ liệu chưa đầy đủ.

            Thiếu nhiệt độ ở{" "}
            {missingTemperatureMonths} tháng
            và thiếu lượng mưa ở{" "}
            {missingRainfallMonths} tháng.
          </div>
        )}

      {/* BIEU DO KHI HAU */}

      <div className="charts-grid">

        {/* BIEU DO NHIET DO */}

        <section
          className="panel chart-panel"
        >
          <h2>
            Nhiệt độ không khí theo tháng
          </h2>

          <p className="muted">
            Diễn biến nhiệt độ không khí
            trung bình trong kỳ nghiên cứu.
          </p>

          {hasTemperature ? (
            <div
              className="chart-container"
              style={{
                height: "320px",
                width: "100%",
              }}
            >
              <ResponsiveContainer
                width="100%"
                height="100%"
              >
                <LineChart
                  data={chartData}
                  margin={{
                    top: 20,
                    right: 20,
                    left: 5,
                    bottom: 10,
                  }}
                >

                  <CartesianGrid
                    strokeDasharray="3 3"
                    stroke="#e2e8f0"
                    vertical={false}
                  />

                  <XAxis
                    dataKey="month"
                    tick={{
                      fontSize: 11,
                    }}
                    minTickGap={15}
                  />

                  <YAxis
                    unit="°C"
                    domain={[
                      "auto",
                      "auto",
                    ]}
                    tick={{
                      fontSize: 11,
                    }}
                  />

                  <Tooltip
                    formatter={(value) => [
                      `${formatNumber(value)} °C`,
                      "Nhiệt độ",
                    ]}
                  />

                  <Legend />

                  <ReferenceLine
                    y={30}
                    stroke="#dc2626"
                    strokeDasharray="6 4"
                    label={{
                      value:
                        "Mốc tham khảo 30°C",
                      position: "insideTopRight",
                      fill: "#b91c1c",
                      fontSize: 11,
                    }}
                  />

                  <Line
                    type="linear"
                    dataKey="temperature"
                    name="Nhiệt độ (°C)"
                    stroke="#ef4444"
                    strokeWidth={2.5}
                    connectNulls={false}
                    dot={{
                      r: 4,
                      fill: "#ef4444",
                      stroke: "#ffffff",
                      strokeWidth: 1.5,
                    }}
                    activeDot={{
                      r: 7,
                    }}
                  />

                </LineChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <p className="muted">
              {loading
                ? "Đang tải dữ liệu nhiệt độ..."
                : "Chưa có dữ liệu nhiệt độ hợp lệ."}
            </p>
          )}

          {hasTemperature && (
            <div
              style={{
                paddingTop: "12px",
                borderTop:
                  "1px solid #e2e8f0",
                fontSize: "13px",
                color: "#64748b",
                lineHeight: 1.7,
              }}
            >
              Biên độ nhiệt độ giữa các
              tháng có dữ liệu:{" "}

              <strong>
                {formatNumber(
                  extremes.temperatureRange
                )}°C
              </strong>

              <br />

              Mốc 30°C chỉ dùng để
              nhận xét tham khảo, không
              phải ngưỡng cảnh báo
              nắng nóng chính thức.
            </div>
          )}

        </section>

        {/* BIEU DO LUONG MUA */}

        <section
          className="panel chart-panel"
        >
          <h2>
            Lượng mưa theo tháng
          </h2>

          <p className="muted">
            Tổng lượng mưa trong từng
            tháng hoặc phần tháng.
          </p>

          {hasRainfall ? (
            <div
              className="chart-container"
              style={{
                height: "320px",
                width: "100%",
              }}
            >
              <ResponsiveContainer
                width="100%"
                height="100%"
              >
                <BarChart
                  data={chartData}
                  margin={{
                    top: 20,
                    right: 20,
                    left: 5,
                    bottom: 10,
                  }}
                >

                  <CartesianGrid
                    strokeDasharray="3 3"
                    stroke="#e2e8f0"
                    vertical={false}
                  />

                  <XAxis
                    dataKey="month"
                    tick={{
                      fontSize: 11,
                    }}
                    minTickGap={15}
                  />

                  <YAxis
                    unit="mm"
                    domain={[
                      0,
                      "auto",
                    ]}
                    tick={{
                      fontSize: 11,
                    }}
                  />

                  <Tooltip
                    formatter={(value) => [
                      `${formatNumber(value)} mm`,
                      "Lượng mưa",
                    ]}
                  />

                  <Legend />

                  <ReferenceLine
                    y={300}
                    stroke="#d97706"
                    strokeDasharray="6 4"
                    label={{
                      value:
                        "Mốc tham khảo 300 mm",
                      position: "insideTopRight",
                      fill: "#b45309",
                      fontSize: 11,
                    }}
                  />

                  <Bar
                    dataKey="rainfall"
                    name="Lượng mưa (mm)"
                    fill="#0284c7"
                    radius={[
                      5,
                      5,
                      0,
                      0,
                    ]}
                    maxBarSize={50}
                  />

                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <p className="muted">
              {loading
                ? "Đang tải dữ liệu lượng mưa..."
                : "Chưa có dữ liệu lượng mưa hợp lệ."}
            </p>
          )}

          {hasRainfall && (
            <div
              style={{
                paddingTop: "12px",
                borderTop:
                  "1px solid #e2e8f0",
                fontSize: "13px",
                color: "#64748b",
                lineHeight: 1.7,
              }}
            >
              {missingRainfallMonths > 0
                ? "Tổng lượng mưa hiện có: "
                : "Tổng lượng mưa trong kỳ: "}

              <strong>
                {formatNumber(
                  summary.totalRainfall
                )} mm
              </strong>

              <br />

              Mốc 300 mm chỉ dùng để
              tham khảo lượng mưa tích lũy
              theo tháng, không phải
              ngưỡng cảnh báo lũ lụt.
            </div>
          )}

        </section>

      </div>

      {/* NHAN XET TU DONG */}

      {data && (
        <AnalysisInsights
          title="Nhận xét diễn biến khí hậu và cảnh báo"
          subtitle={
            `Phân tích tự động nhiệt độ và lượng mưa ` +
            `từ ${period?.start} đến ${period?.end}.`
          }
          insights={allInsights}
          loading={loading}
        />
      )}

      {/* BANG NGUONG THAM KHAO */}

      {data && (
        <section
          className="panel"
          style={{
            marginTop: "24px",
          }}
        >
          <h2>
            Ngưỡng đánh giá tham khảo
          </h2>

          <p className="muted">
            Các ngưỡng được sử dụng để
            hỗ trợ nhận xét tự động
            kết quả khí hậu.
          </p>

          <div className="table-wrapper">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Chỉ tiêu</th>
                  <th>Ngưỡng tham khảo</th>
                  <th>Ý nghĩa</th>
                </tr>
              </thead>

              <tbody>

                <tr>
                  <td>
                    Nhiệt độ trung bình tháng
                  </td>

                  <td>≥ 30°C</td>

                  <td>
                    Điều kiện nhiệt độ
                    trung bình tương đối cao,
                    cần theo dõi thêm.
                  </td>
                </tr>

                <tr>
                  <td>
                    Tổng lượng mưa tháng
                  </td>

                  <td>&lt; 30 mm</td>

                  <td>
                    Lượng mưa tích lũy thấp.
                    Chỉ áp dụng nhận xét
                    thiếu mưa cho tháng
                    có đủ số ngày dữ liệu.
                  </td>
                </tr>

                <tr>
                  <td>
                    Tổng lượng mưa tháng
                  </td>

                  <td>≥ 300 mm</td>

                  <td>
                    Lượng mưa tích lũy cao,
                    cần theo dõi thêm
                    điều kiện thủy văn.
                  </td>
                </tr>

              </tbody>
            </table>
          </div>

          <p
            className="muted"
            style={{
              marginTop: "14px",
              lineHeight: 1.7,
            }}
          >
            Lưu ý: Đây là các ngưỡng
            tham khảo của hệ thống,
            không phải tiêu chuẩn
            cảnh báo thiên tai chính thức.
            Cần hiệu chỉnh bằng dữ liệu
            khí hậu và quan trắc địa phương.
          </p>
        </section>
      )}

      {/* BANG SO LIEU KHI HAU */}

      <section
        className="panel"
        style={{
          marginTop: "24px",
        }}
      >
        <h2>Bảng số liệu khí hậu</h2>

        <div className="table-wrapper">
          <table className="data-table">

            <thead>
              <tr>
                <th>STT</th>
                <th>Tháng</th>
                <th>Nhiệt độ (°C)</th>
                <th>Lượng mưa (mm)</th>
                <th>Số ngày dữ liệu</th>
                <th>Trạng thái</th>
              </tr>
            </thead>

            <tbody>

              {monthly.map(
                (item, index) => {
                  const hasTemp =
                    item.temperature_c !== null;

                  const hasRain =
                    item.rainfall_mm !== null;

                  const complete =
                    hasTemp && hasRain;

                  return (
                    <tr key={item.label}>

                      <td>
                        {index + 1}
                      </td>

                      <td>
                        Tháng {item.month}/
                        {item.year}
                      </td>

                      <td>
                        {formatNumber(
                          item.temperature_c
                        )}
                      </td>

                      <td>
                        {formatNumber(
                          item.rainfall_mm
                        )}
                      </td>

                      <td>
                        {item.days ?? "—"}
                        {" / "}
                        {item.expected_days}
                      </td>

                      <td>
                        <span
                          style={{
                            display:
                              "inline-block",

                            padding:
                              "5px 9px",

                            borderRadius:
                              "6px",

                            fontSize:
                              "12px",

                            fontWeight: 600,

                            background:
                              !complete
                                ? "#fef2f2"
                                : item.partial_month
                                  ? "#fffbeb"
                                  : "#f0fdf4",

                            color:
                              !complete
                                ? "#b91c1c"
                                : item.partial_month
                                  ? "#b45309"
                                  : "#15803d",
                          }}
                        >
                          {!complete
                            ? "Thiếu dữ liệu"
                            : item.partial_month
                              ? "Một phần tháng"
                              : "Có số liệu"}
                        </span>
                      </td>

                    </tr>
                  );
                }
              )}

              {monthly.length === 0 && (
                <tr>
                  <td colSpan={6}>
                    Chưa có dữ liệu khí hậu.
                  </td>
                </tr>
              )}

            </tbody>

          </table>
        </div>
      </section>

      {/* THONG TIN PHUONG PHAP */}

      <section
        className="panel"
        style={{
          marginTop: "24px",
        }}
      >
        <h2>
          Thông tin nguồn dữ liệu
          và phương pháp
        </h2>

        <p>
          <strong>
            Khu vực nghiên cứu:
          </strong>{" "}

          Tỉnh Quảng Trị
          trước năm 2025.
        </p>

        <p>
          <strong>
            Nguồn dữ liệu:
          </strong>{" "}

          ERA5-Land thông qua
          Google Earth Engine.
        </p>

        <p>
          <strong>
            Thông số phân tích:
          </strong>{" "}

          Nhiệt độ không khí
          và lượng mưa.
        </p>

        <p>
          <strong>
            Đơn vị nhiệt độ:
          </strong>{" "}

          Độ C (°C).
        </p>

        <p>
          <strong>
            Đơn vị lượng mưa:
          </strong>{" "}

          Milimét (mm).
        </p>

        <p>
          <strong>
            Phương pháp nhận xét:
          </strong>{" "}

          Thống kê giá trị trung bình,
          cực trị, mức biến động
          và ngưỡng đánh giá tham khảo.
        </p>

        <p>
          <strong>
            Giới hạn nghiên cứu:
          </strong>{" "}

          Dữ liệu phản ánh điều kiện
          khí hậu trong khoảng thời gian
          đã chọn. Không thể kết luận
          xu hướng biến đổi khí hậu
          dài hạn chỉ từ một khoảng
          thời gian ngắn.
        </p>

        <p>
          <strong>
            Lưu ý:
          </strong>{" "}

          Các cảnh báo mang tính
          tham khảo từ dữ liệu lịch sử,
          không thay thế dự báo thời tiết
          hoặc cảnh báo thiên tai
          của cơ quan có thẩm quyền.
        </p>

      </section>

    </div>
  );
}
