
import { useState } from "react";

import {
  Download,
  TrendingUp,
  TrendingDown,
  Activity,
  CalendarDays,
  BarChart3,
  RefreshCw,
} from "lucide-react";

import {
  ResponsiveContainer,
  BarChart,
  Bar,
  LineChart,
  Line,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
  ReferenceLine,
  Cell,
} from "recharts";

import api, { apiGet } from "../services/api";

import { INDEX_CONFIG } from "../services/mapLayers";

import AnalysisInsights from "../components/AnalysisInsights";

import {
  safeNumber,
  buildIndexInsights,
  buildMonthlyInsights,
} from "../utils/analysisInsights";

/* ==========================================
   CAU HINH CAC CHI SO
========================================== */

const STAT_CONFIG = {
  ndvi: {
    label: "NDVI",
    name: "Chỉ số thực vật",
    color: "#059669",
    unit: "",
    domain: [-1, 1],
    description:
      "Phản ánh mức độ xanh của thảm thực vật.",
  },

  lst: {
    label: "LST",
    name: "Nhiệt độ bề mặt đất",
    color: "#ea580c",
    unit: "°C",
    domain: ["auto", "auto"],
    description:
      "Phản ánh nhiệt độ bề mặt đất quan sát từ vệ tinh.",
  },

  tvdi: {
    label: "TVDI",
    name: "Chỉ số khô hạn",
    color: "#b45309",
    unit: "",
    domain: [0, 1],
    description:
      "Phản ánh điều kiện khô ẩm tương đối của bề mặt.",
  },
};

/* ==========================================
   DINH DANG SO LIEU
========================================== */

function formatNumber(value, digits = 4) {
  const number = safeNumber(value);

  if (number === null) {
    return "—";
  }

  return number.toLocaleString("vi-VN", {
    maximumFractionDigits: digits,
  });
}

function formatMonth(item) {
  if (!item) return "—";

  return `Tháng ${item.month}/${item.year}`;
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
   KIEM TRA GIA TRI CHI SO
========================================== */

function normalizeValue(index, value) {
  const number = safeNumber(value);

  if (number === null) {
    return null;
  }

  if (
    index === "ndvi" &&
    (number < -1 || number > 1)
  ) {
    return null;
  }

  if (
    index === "tvdi" &&
    (number < 0 || number > 1)
  ) {
    return null;
  }

  return number;
}

/* ==========================================
   CHUAN HOA DU LIEU THEO THANG
========================================== */

function normalizeMonthly(
  rows,
  index,
  start,
  end
) {
  const lookup = new Map();

  if (Array.isArray(rows)) {
    for (const row of rows) {
      const label =
        row.label ||
        `${row.year}-${String(
          row.month
        ).padStart(2, "0")}`;

      lookup.set(label, row);
    }
  }

  const [startYear, startMonth] =
    start.split("-").map(Number);

  const [endYear, endMonth] =
    end.split("-").map(Number);

  let year = startYear;
  let month = startMonth;

  const result = [];

  while (
    year < endYear ||
    (
      year === endYear &&
      month <= endMonth
    )
  ) {
    const label =
      `${year}-${String(month).padStart(2, "0")}`;

    const existing = lookup.get(label);

    const daysInMonth = new Date(
      Date.UTC(year, month, 0)
    ).getUTCDate();

    const monthStart = `${label}-01`;

    const monthEnd =
      `${label}-${String(daysInMonth).padStart(2, "0")}`;

    const actualStart =
      start > monthStart
        ? start
        : monthStart;

    const actualEnd =
      end < monthEnd
        ? end
        : monthEnd;

    const partialMonth =
      actualStart !== monthStart ||
      actualEnd !== monthEnd;

    const min = normalizeValue(
      index,
      existing?.min
    );

    const mean = normalizeValue(
      index,
      existing?.mean
    );

    const max = normalizeValue(
      index,
      existing?.max
    );

    result.push({
      ...existing,

      year,
      month,
      label,

      chartLabel: `T${month}/${year}`,

      start_date:
        existing?.start_date ||
        actualStart,

      end_date:
        existing?.end_date ||
        actualEnd,

      min,
      mean,
      max,

      partial_month:
        existing?.partial_month ??
        partialMonth,

      status:
        mean !== null
          ? "available"
          : existing?.status === "error"
            ? "error"
            : "no_data",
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
   THONG KE CHUOI DU LIEU THEO THANG
========================================== */

function summarizeMonthly(monthly) {
  const valid = monthly.filter(
    (item) => item.mean !== null
  );

  const highest = valid.length
    ? valid.reduce(
        (best, item) =>
          item.mean > best.mean
            ? item
            : best
      )
    : null;

  const lowest = valid.length
    ? valid.reduce(
        (best, item) =>
          item.mean < best.mean
            ? item
            : best
      )
    : null;

  const first =
    valid.length > 0
      ? valid[0]
      : null;

  const last =
    valid.length > 0
      ? valid[valid.length - 1]
      : null;

  const change =
    valid.length >= 2
      ? last.mean - first.mean
      : null;

  const amplitude =
    valid.length >= 2
      ? highest.mean - lowest.mean
      : null;

  return {
    highest,
    lowest,
    first,
    last,
    change,
    amplitude,

    availableMonths: valid.length,

    missingMonths:
      monthly.length - valid.length,

    totalMonths: monthly.length,

    partialMonths: monthly.filter(
      (item) => item.partial_month
    ).length,
  };
}

/* ==========================================
   TAO FILE CSV
========================================== */

function downloadCSV(filename, rows) {
  const escapeCell = (value) => {
    if (
      value === null ||
      value === undefined
    ) {
      return "";
    }

    return `"${String(value).replace(
      /"/g,
      '""'
    )}"`;
  };

  const content = rows
    .map(
      (row) =>
        row.map(escapeCell).join(",")
    )
    .join("\r\n");

  const blob = new Blob(
    ["\uFEFF", content],
    {
      type: "text/csv;charset=utf-8;",
    }
  );

  const url =
    URL.createObjectURL(blob);

  const link =
    document.createElement("a");

  link.href = url;
  link.download = filename;

  document.body.appendChild(link);

  link.click();
  link.remove();

  setTimeout(() => {
    URL.revokeObjectURL(url);
  }, 1000);
}

/* ==========================================
   COMPONENT THE THONG KE
========================================== */

function StatisticsCard({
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
          <p
            style={{
              fontSize: "12px",
              color: "#64748b",
              marginTop: "6px",
            }}
          >
            {subtitle}
          </p>
        )}
      </div>
    </div>
  );
}

/* ==========================================
   TRANG THONG KE DU LIEU VIEN THAM
========================================== */

export default function Statistics() {
  const [start, setStart] =
    useState("2020-01-01");

  const [end, setEnd] =
    useState("2020-12-31");

  const [index, setIndex] =
    useState("ndvi");

  const [period, setPeriod] =
    useState(null);

  const [data, setData] =
    useState(null);

  const [monthly, setMonthly] =
    useState([]);

  const [loading, setLoading] =
    useState(false);

  const [monthlyLoading, setMonthlyLoading] =
    useState(false);

  const [error, setError] =
    useState("");

  const [monthlyError, setMonthlyError] =
    useState("");

  const [historyError, setHistoryError] =
    useState("");

  const [exportMessage, setExportMessage] =
    useState("");

  const [exporting, setExporting] =
    useState(false);

  const busy =
    loading || monthlyLoading;

  const invalidPeriod =
    !start ||
    !end ||
    start > end ||
    start < "2010-01-01" ||
    end > "2025-12-31";

  const tooManyMonths =
    !invalidPeriod &&
    countMonths(start, end) > 36;

  /* ========================================
     PHAN TICH THONG KE
  ======================================== */

  async function analyze() {
    if (busy) return;

    if (invalidPeriod) {
      setError(
        "Khoảng thời gian không hợp lệ."
      );

      return;
    }

    if (tooManyMonths) {
      setError(
        "Mỗi lần phân tích hỗ trợ tối đa 36 tháng."
      );

      return;
    }

    const analyzedStart = start;
    const analyzedEnd = end;
    const analyzedIndex = index;

    setLoading(true);

    setError("");
    setMonthlyError("");
    setHistoryError("");
    setExportMessage("");

    setData(null);
    setPeriod(null);
    setMonthly([]);

    const params = {
      start_date: analyzedStart,
      end_date: analyzedEnd,
      index: analyzedIndex,
    };

    try {
      /* THONG KE TOAN KY */

      const result = await apiGet(
        "/api/statistics/index",
        params
      );

      const normalized = {
        ...result,

        min: normalizeValue(
          analyzedIndex,
          result.min
        ),

        mean: normalizeValue(
          analyzedIndex,
          result.mean
        ),

        max: normalizeValue(
          analyzedIndex,
          result.max
        ),
      };

      setData(normalized);

      setPeriod({
        start: analyzedStart,
        end: analyzedEnd,
        index: analyzedIndex,
      });

      /* GHI NHAN LICH SU PHAN TICH */

      try {
        await api.post(
          "/api/usage/events",
          {
            kind: "analysis",

            analysis_type:
              analyzedIndex,

            details:
              `${analyzedStart} - ${analyzedEnd}`,
          }
        );
      } catch (logError) {
        console.warn(
          "Không thể ghi nhận lượt phân tích",
          logError
        );

        setHistoryError(
          "Đã phân tích thành công nhưng chưa ghi được lịch sử."
        );
      }

      /* THONG KE THEO THANG */

      setMonthlyLoading(true);

      try {
        const monthlyResponse =
          await api.get(
            "/api/statistics/monthly",
            {
              params,

              // API theo tháng có thể
              // cần nhiều thời gian xử lý GEE.
              timeout: 900000,
            }
          );

        const monthlyResult =
          monthlyResponse.data;

        setMonthly(
          normalizeMonthly(
            monthlyResult.monthly,
            analyzedIndex,
            analyzedStart,
            analyzedEnd
          )
        );

      } catch (monthlyErr) {
        const partialResult =
          monthlyErr.response?.data?.result;

        if (
          Array.isArray(
            partialResult?.monthly
          )
        ) {
          setMonthly(
            normalizeMonthly(
              partialResult.monthly,
              analyzedIndex,
              analyzedStart,
              analyzedEnd
            )
          );
        }

        setMonthlyError(
          monthlyErr.message ||
            "Không thể tính thống kê theo tháng."
        );

      } finally {
        setMonthlyLoading(false);
      }

    } catch (err) {
      setError(
        err.message ||
          "Không thể phân tích thống kê."
      );

    } finally {
      setLoading(false);
    }
  }

  /* ========================================
     DU LIEU HIEN THI
  ======================================== */

  const analyzedIndex =
    period?.index || index;

  const config =
    STAT_CONFIG[analyzedIndex];

  const summary =
    summarizeMonthly(monthly);

  const hasMonthlyData =
    summary.availableMonths > 0;

  const chartData = [
    {
      name: "Nhỏ nhất",
      value: safeNumber(data?.min),
      color: "#2563eb",
    },

    {
      name: "Trung bình",
      value: safeNumber(data?.mean),
      color: config.color,
    },

    {
      name: "Lớn nhất",
      value: safeNumber(data?.max),
      color: "#dc2626",
    },
  ].filter(
    (item) => item.value !== null
  );

  /* ========================================
     NHAN XET TU DONG
  ======================================== */

  const indexInsights = data
    ? buildIndexInsights(
        analyzedIndex,
        data
      )
    : [];

  const monthlyInsights =
    monthly.length > 0
      ? buildMonthlyInsights(
          analyzedIndex,
          { monthly }
        )
      : [];

  const additionalInsights = [];

  if (summary.partialMonths > 0) {
    additionalInsights.push({
      title:
        "Khoảng thời gian không đầy đủ tháng",

      text:
        `Có ${summary.partialMonths} tháng chỉ được phân tích một phần thời gian. ` +
        "Cần lưu ý sự khác biệt về số ngày và số ảnh vệ tinh khi so sánh.",

      level: "neutral",
    });
  }

  if (monthlyError) {
    additionalInsights.push({
      title:
        "Giới hạn dữ liệu theo tháng",

      text:
        "Quá trình tải dữ liệu theo tháng chưa hoàn tất thành công. " +
        "Các nhận xét chỉ dựa trên số liệu hợp lệ hiện có.",

      level: "warning",
    });
  }

  if (
    analyzedIndex === "tvdi" &&
    hasMonthlyData
  ) {
    additionalInsights.push({
      title:
        "Lưu ý khi so sánh TVDI",

      text:
        "Nếu biên khô và biên ẩm được xác định riêng cho từng tháng, " +
        "chênh lệch TVDI chỉ nên được diễn giải như sự thay đổi của chỉ số tương đối, " +
        "không phải mức thay đổi độ ẩm đất tuyệt đối.",

      level: "neutral",
    });
  }

  const allInsights = [
    ...indexInsights,
    ...monthlyInsights,
    ...additionalInsights,
  ];

  /* ========================================
     GHI NHAN LICH SU XUAT CSV
  ======================================== */

  async function logExport(type) {
    try {
      await api.post(
        "/api/usage/events",
        {
          kind: "export",

          analysis_type:
            period.index,

          details:
            `${type}: ${period.start} - ${period.end}`,
        }
      );
    } catch (err) {
      console.warn(
        "Không thể ghi lịch sử xuất CSV:",
        err
      );

      setExportMessage(
        "Đã tạo tệp CSV nhưng chưa ghi được lịch sử xuất dữ liệu."
      );
    }
  }

  /* ========================================
     XUAT CSV THONG KE TOAN KY
  ======================================== */

  async function exportSummaryCSV() {
    if (
      !data ||
      !period ||
      exporting ||
      chartData.length === 0
    ) {
      return;
    }

    setExporting(true);
    setExportMessage("");

    try {
      const rows = [
        [
          "Chỉ số",
          "Từ ngày",
          "Đến ngày",
          "Nhỏ nhất",
          "Trung bình",
          "Lớn nhất",
          "Đơn vị",
          "Nguồn dữ liệu",
        ],

        [
          period.index.toUpperCase(),
          period.start,
          period.end,
          data.min,
          data.mean,
          data.max,
          config.unit || "Không thứ nguyên",
          "Google Earth Engine",
        ],
      ];

      downloadCSV(
        `thong_ke_${period.index}_${period.start}_${period.end}.csv`,
        rows
      );

      setExportMessage(
        "Đã tạo tệp CSV thống kê toàn kỳ."
      );

      await logExport("CSV toàn kỳ");

    } catch (err) {
      setExportMessage(
        err.message ||
          "Không thể xuất CSV."
      );

    } finally {
      setExporting(false);
    }
  }

  /* ========================================
     XUAT CSV DU LIEU THEO THANG
  ======================================== */

  async function exportMonthlyCSV() {
    if (
      !period ||
      monthly.length === 0 ||
      exporting
    ) {
      return;
    }

    setExporting(true);
    setExportMessage("");

    try {
      const rows = [
        [
          "STT",
          "Chỉ số",
          "Năm",
          "Tháng",
          "Từ ngày",
          "Đến ngày",
          "Min",
          "Mean",
          "Max",
          "Đơn vị",
          "Tháng không đầy đủ",
          "Trạng thái",
          "Nguồn dữ liệu",
        ],

        ...monthly.map(
          (item, position) => [
            position + 1,

            period.index.toUpperCase(),

            item.year,
            item.month,

            item.start_date,
            item.end_date,

            item.min,
            item.mean,
            item.max,

            config.unit ||
              "Không thứ nguyên",

            item.partial_month
              ? "Có"
              : "Không",

            item.status === "error"
              ? "Lỗi tính toán"
              : item.mean === null
                ? "Thiếu dữ liệu"
                : "Có dữ liệu",

            "Google Earth Engine",
          ]
        ),
      ];

      downloadCSV(
        `thong_ke_theo_thang_${period.index}_${period.start}_${period.end}.csv`,
        rows
      );

      setExportMessage(
        "Đã tạo tệp CSV thống kê theo tháng."
      );

      await logExport("CSV theo tháng");

    } catch (err) {
      setExportMessage(
        err.message ||
          "Không thể xuất CSV theo tháng."
      );

    } finally {
      setExporting(false);
    }
  }

  /* ========================================
     GIAO DIEN TRANG THONG KE
  ======================================== */

  return (
    <div className="page">

      {/* TIEU DE TRANG */}

      <div className="page-header">
        <div>
          <h1>
            Thống kê dữ liệu viễn thám
          </h1>

          <p>
            Thống kê và đánh giá biến động
            NDVI, LST, TVDI theo khoảng
            thời gian tại Quảng Trị.
          </p>
        </div>
      </div>

      {/* BO LOC THONG KE */}

      <section className="panel">
        <h2>
          Lựa chọn dữ liệu thống kê
        </h2>

        <div
          className="filter-row"
          style={{
            marginBottom: "16px",
          }}
        >
          <div className="control-group">
            <label htmlFor="statistics-index">
              Chỉ số thống kê
            </label>

            <select
              id="statistics-index"
              value={index}
              disabled={busy}
              onChange={(event) =>
                setIndex(event.target.value)
              }
            >
              {Object.keys(STAT_CONFIG).map(
                (key) => (
                  <option
                    key={key}
                    value={key}
                  >
                    {INDEX_CONFIG[key]?.label ||
                      STAT_CONFIG[key].label}
                    {" - "}
                    {STAT_CONFIG[key].name}
                  </option>
                )
              )}
            </select>
          </div>

          <div className="control-group">
            <label htmlFor="statistics-start">
              Từ ngày
            </label>

            <input
              id="statistics-start"
              type="date"
              min="2010-01-01"
              max="2025-12-31"
              value={start}
              disabled={busy}
              onChange={(event) =>
                setStart(event.target.value)
              }
            />
          </div>

          <div className="control-group">
            <label htmlFor="statistics-end">
              Đến ngày
            </label>

            <input
              id="statistics-end"
              type="date"
              min="2010-01-01"
              max="2025-12-31"
              value={end}
              disabled={busy}
              onChange={(event) =>
                setEnd(event.target.value)
              }
            />
          </div>

          <button
            type="button"
            className="primary-button"
            onClick={analyze}
            disabled={
              busy ||
              invalidPeriod ||
              tooManyMonths
            }
          >
            {busy
              ? "Đang thống kê..."
              : "Thống kê"}
          </button>

        </div>

        {invalidPeriod && (
          <p className="notice notice-error">
            Vui lòng chọn khoảng thời gian
            hợp lệ từ năm 2010 đến năm 2025.
          </p>
        )}

        {tooManyMonths && (
          <p className="notice notice-error">
            Mỗi lần thống kê hỗ trợ
            tối đa 36 tháng.
          </p>
        )}

        <p className="muted">
          {STAT_CONFIG[index].description}
        </p>

        {/* NUT XUAT CSV */}

        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            gap: "12px",
            marginTop: "18px",
          }}
        >
          <button
            type="button"
            className="primary-button"
            onClick={exportSummaryCSV}
            disabled={
              !data ||
              busy ||
              exporting ||
              chartData.length === 0
            }
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: "8px",
            }}
          >
            <Download size={17} />

            Xuất CSV toàn kỳ
          </button>

          <button
            type="button"
            className="primary-button"
            onClick={exportMonthlyCSV}
            disabled={
              monthly.length === 0 ||
              busy ||
              exporting
            }
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: "8px",
            }}
          >
            <Download size={17} />

            Xuất CSV theo tháng
          </button>
        </div>

        {exportMessage && (
          <p
            className="notice"
            role="status"
            style={{
              marginTop: "12px",
            }}
          >
            {exportMessage}
          </p>
        )}

      </section>

      {/* THONG TIN KET QUA */}

      {period && (
        <div className="notice">
          Kết quả thống kê{" "}

          <strong>
            {period.index.toUpperCase()}
          </strong>

          {" "}từ{" "}

          <strong>
            {period.start}
          </strong>

          {" "}đến{" "}

          <strong>
            {period.end}
          </strong>
        </div>
      )}

      {loading && !data && (
        <div className="notice">
          <RefreshCw size={18} />

          Đang tính toán thống kê
          từ Google Earth Engine...
        </div>
      )}

      {monthlyLoading && (
        <div className="notice">
          <RefreshCw size={18} />

          Đang tổng hợp dữ liệu theo tháng.
          Quá trình này có thể mất vài phút.
        </div>
      )}

      {error && (
        <div className="notice notice-error">
          {error}
        </div>
      )}

      {monthlyError && (
        <div className="notice notice-error">
          Lỗi thống kê theo tháng:{" "}
          {monthlyError}
        </div>
      )}

      {historyError && (
        <div className="notice">
          {historyError}
        </div>
      )}

      {/* BA THE THONG KE CHINH */}

      <div className="stats-grid">

        <StatisticsCard
          title="Giá trị nhỏ nhất"
          value={formatNumber(data?.min)}
          unit={config.unit}
          icon={TrendingDown}
          color="#2563eb"
        />

        <StatisticsCard
          title="Giá trị trung bình"
          value={formatNumber(data?.mean)}
          unit={config.unit}
          icon={Activity}
          color={config.color}
        />

        <StatisticsCard
          title="Giá trị lớn nhất"
          value={formatNumber(data?.max)}
          unit={config.unit}
          icon={TrendingUp}
          color="#dc2626"
        />

      </div>

      {/* BIEU DO THONG KE TOAN KY */}

      <section
        className="panel chart-panel"
        style={{
          marginTop: "24px",
        }}
      >
        <h2>
          Biểu đồ thống kê {config.label}
          {" "}toàn kỳ
        </h2>

        <p className="muted">
          So sánh giá trị nhỏ nhất,
          trung bình và lớn nhất trong
          khoảng thời gian nghiên cứu.
        </p>

        {chartData.length > 0 ? (
          <div
            style={{
              width: "100%",
              height: "320px",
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
                  left: 10,
                  bottom: 10,
                }}
              >
                <CartesianGrid
                  strokeDasharray="3 3"
                  vertical={false}
                  stroke="#e2e8f0"
                />

                <XAxis dataKey="name" />

                <YAxis
                  domain={config.domain}
                  unit={config.unit}
                />

                <Tooltip
                  formatter={(value) => [
                    `${formatNumber(value)} ${config.unit}`,
                    config.label,
                  ]}
                />

                <ReferenceLine
                  y={0}
                  stroke="#94a3b8"
                />

                <Bar
                  dataKey="value"
                  name={config.label}
                  radius={[5, 5, 0, 0]}
                  maxBarSize={100}
                >
                  {chartData.map(
                    (item) => (
                      <Cell
                        key={item.name}
                        fill={item.color}
                      />
                    )
                  )}
                </Bar>

              </BarChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <p className="muted">
            Chưa có dữ liệu thống kê.
          </p>
        )}

      </section>

      {/* CAC GIA TRI NOI BAT THEO THANG */}

      {hasMonthlyData && (
        <>
          <div
            style={{
              marginTop: "24px",
              marginBottom: "14px",
            }}
          >
            <h2>
              Thống kê biến động theo tháng
            </h2>

            <p className="muted">
              Các giá trị nổi bật trong
              chuỗi dữ liệu {config.label}.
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

            <StatisticsCard
              title="Tháng có trung bình cao nhất"
              value={formatNumber(
                summary.highest?.mean
              )}
              unit={config.unit}
              subtitle={formatMonth(
                summary.highest
              )}
              icon={TrendingUp}
              color="#dc2626"
            />

            <StatisticsCard
              title="Tháng có trung bình thấp nhất"
              value={formatNumber(
                summary.lowest?.mean
              )}
              unit={config.unit}
              subtitle={formatMonth(
                summary.lowest
              )}
              icon={TrendingDown}
              color="#2563eb"
            />

            <StatisticsCard
              title="Biên độ biến động"
              value={formatNumber(
                summary.amplitude
              )}
              unit={config.unit}
              subtitle="Giữa trung bình tháng cao nhất và thấp nhất"
              icon={BarChart3}
              color="#d97706"
            />

            <StatisticsCard
              title="Số tháng có dữ liệu"
              value={
                `${summary.availableMonths}/${summary.totalMonths}`
              }
              icon={CalendarDays}
              color="#059669"
            />

          </div>
        </>
      )}

      {/* CANH BAO DU LIEU THIEU */}

      {summary.missingMonths > 0 && (
        <div
          className="notice"
          style={{
            background: "#fffbeb",
            color: "#92400e",
            border: "1px solid #fde68a",
          }}
        >
          Có {summary.missingMonths}/
          {summary.totalMonths} tháng
          chưa có dữ liệu trung bình hợp lệ.

          Các tháng thiếu dữ liệu không
          được thay thế bằng giá trị 0.
        </div>
      )}

      {/* BIEU DO GIA TRI TRUNG BINH THEO THANG */}

      {data && (
        <section
          className="panel chart-panel"
          style={{
            marginTop: "24px",
          }}
        >
          <h2>
            Diễn biến {config.label}
            {" "}trung bình theo tháng
          </h2>

          <p className="muted">
            Theo dõi mức biến động của
            {` ${config.name.toLowerCase()} `}
            theo từng tháng trong kỳ nghiên cứu.
          </p>

          {monthlyLoading ? (
            <p className="muted">
              Đang tải dữ liệu theo tháng...
            </p>
          ) : hasMonthlyData ? (
            <>
              <div
                style={{
                  width: "100%",
                  height: "360px",
                }}
              >
                <ResponsiveContainer
                  width="100%"
                  height="100%"
                >
                  <LineChart
                    data={monthly}
                    margin={{
                      top: 25,
                      right: 25,
                      left: 10,
                      bottom: 10,
                    }}
                  >

                    <CartesianGrid
                      strokeDasharray="3 3"
                      stroke="#e2e8f0"
                      vertical={false}
                    />

                    <XAxis
                      dataKey="chartLabel"
                      minTickGap={15}
                      tick={{
                        fontSize: 11,
                      }}
                    />

                    <YAxis
                      domain={config.domain}
                      unit={config.unit}
                    />

                    <Tooltip
                      formatter={(value) => [
                        `${formatNumber(value)} ${config.unit}`,
                        `${config.label} trung bình`,
                      ]}
                    />

                    <Legend />

                    {analyzedIndex === "tvdi" && (
                      <>
                        <ReferenceLine
                          y={0.6}
                          stroke="#d97706"
                          strokeDasharray="6 4"
                          label={{
                            value: "Mốc khô 0,6",
                            position:
                              "insideTopRight",
                            fill: "#b45309",
                            fontSize: 11,
                          }}
                        />

                        <ReferenceLine
                          y={0.8}
                          stroke="#dc2626"
                          strokeDasharray="6 4"
                          label={{
                            value: "Mốc rất khô 0,8",
                            position:
                              "insideTopRight",
                            fill: "#b91c1c",
                            fontSize: 11,
                          }}
                        />
                      </>
                    )}

                    {analyzedIndex === "ndvi" && (
                      <ReferenceLine
                        y={0}
                        stroke="#94a3b8"
                        strokeDasharray="4 4"
                      />
                    )}

                    <Line
                      type="linear"
                      dataKey="mean"
                      name={`${config.label} trung bình`}
                      stroke={config.color}
                      strokeWidth={3}
                      connectNulls={false}
                      dot={{
                        r: 4,
                        fill: config.color,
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

              <div
                style={{
                  borderTop:
                    "1px solid #e2e8f0",
                  paddingTop: "14px",
                  lineHeight: 1.8,
                  fontSize: "13px",
                  color: "#64748b",
                }}
              >
                <p>
                  Tháng có giá trị
                  trung bình cao nhất:{" "}

                  <strong>
                    {formatMonth(
                      summary.highest
                    )}
                    {" - "}
                    {formatNumber(
                      summary.highest?.mean
                    )}
                    {" "}
                    {config.unit}
                  </strong>
                </p>

                <p>
                  Tháng có giá trị
                  trung bình thấp nhất:{" "}

                  <strong>
                    {formatMonth(
                      summary.lowest
                    )}
                    {" - "}
                    {formatNumber(
                      summary.lowest?.mean
                    )}
                    {" "}
                    {config.unit}
                  </strong>
                </p>

                <p>
                  Chênh lệch giữa tháng đầu
                  và tháng cuối có dữ liệu:{" "}

                  <strong>
                    {summary.change !== null &&
                      summary.change > 0
                      ? "+"
                      : ""}

                    {formatNumber(
                      summary.change
                    )}
                    {" "}
                    {config.unit}
                  </strong>
                </p>
              </div>
            </>
          ) : (
            <p className="muted">
              Chưa có dữ liệu theo tháng
              hợp lệ để hiển thị biểu đồ.
            </p>
          )}

        </section>
      )}

      {/* BIEU DO MIN MEAN MAX THEO THANG */}

      {hasMonthlyData && (
        <section
          className="panel chart-panel"
          style={{
            marginTop: "24px",
          }}
        >
          <h2>
            Biến động Min – Mean – Max
            {" "}theo tháng
          </h2>

          <p className="muted">
            So sánh giá trị nhỏ nhất,
            trung bình và lớn nhất
            của {config.label} trong
            từng tháng.
          </p>

          <div
            style={{
              width: "100%",
              height: "380px",
            }}
          >
            <ResponsiveContainer
              width="100%"
              height="100%"
            >
              <LineChart
                data={monthly}
                margin={{
                  top: 20,
                  right: 20,
                  left: 10,
                  bottom: 10,
                }}
              >

                <CartesianGrid
                  strokeDasharray="3 3"
                  stroke="#e2e8f0"
                />

                <XAxis
                  dataKey="chartLabel"
                  minTickGap={15}
                  tick={{
                    fontSize: 11,
                  }}
                />

                <YAxis
                  domain={config.domain}
                  unit={config.unit}
                />

                <Tooltip
                  formatter={(value, name) => [
                    `${formatNumber(value)} ${config.unit}`,
                    name,
                  ]}
                />

                <Legend />

                <Line
                  type="linear"
                  dataKey="min"
                  name="Nhỏ nhất"
                  stroke="#2563eb"
                  strokeWidth={2}
                  connectNulls={false}
                  dot={{ r: 3 }}
                />

                <Line
                  type="linear"
                  dataKey="mean"
                  name="Trung bình"
                  stroke={config.color}
                  strokeWidth={3}
                  connectNulls={false}
                  dot={{ r: 4 }}
                />

                <Line
                  type="linear"
                  dataKey="max"
                  name="Lớn nhất"
                  stroke="#dc2626"
                  strokeWidth={2}
                  connectNulls={false}
                  dot={{ r: 3 }}
                />

              </LineChart>
            </ResponsiveContainer>
          </div>

          <p
            className="muted"
            style={{
              marginTop: "14px",
              lineHeight: 1.7,
            }}
          >
            Min và Max thể hiện cực trị
            không gian của mỗi tháng.
            Mean thể hiện giá trị trung bình
            của khu vực nghiên cứu.
            Các giá trị cực trị không phải
            là nhiệt độ hoặc chỉ số cực trị
            theo từng ngày.
          </p>

        </section>
      )}

      {/* NHAN XET TU DONG */}

      {data && (
        <AnalysisInsights
          title={`Nhận xét và đánh giá biến động ${config.label}`}
          subtitle={
            `Phân tích tự động kết quả thống kê ` +
            `từ ${period?.start} đến ${period?.end}.`
          }
          insights={allInsights}
          loading={monthlyLoading}
        />
      )}

      {/* BANG THONG KE THEO THANG */}

      <section
        className="panel"
        style={{
          marginTop: "24px",
        }}
      >
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            flexWrap: "wrap",
            gap: "12px",
            marginBottom: "16px",
          }}
        >
          <div>
            <h2>
              Bảng số liệu {config.label}
              {" "}theo tháng
            </h2>

            <p className="muted">
              Dữ liệu thống kê chi tiết
              từ Google Earth Engine.
            </p>
          </div>

          <button
            type="button"
            className="primary-button"
            disabled={
              monthly.length === 0 ||
              busy ||
              exporting
            }
            onClick={exportMonthlyCSV}
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: "8px",
            }}
          >
            <Download size={17} />

            Xuất CSV
          </button>
        </div>

        <div
          className="table-wrapper"
          style={{
            overflowX: "auto",
          }}
        >
          <table className="data-table">

            <thead>
              <tr>
                <th>STT</th>
                <th>Tháng</th>
                <th>Từ ngày</th>
                <th>Đến ngày</th>
                <th>Min {config.unit}</th>
                <th>Mean {config.unit}</th>
                <th>Max {config.unit}</th>
                <th>Trạng thái</th>
              </tr>
            </thead>

            <tbody>

              {monthly.map(
                (item, position) => (
                  <tr key={item.label}>

                    <td>
                      {position + 1}
                    </td>

                    <td>
                      {formatMonth(item)}
                    </td>

                    <td>
                      {item.start_date}
                    </td>

                    <td>
                      {item.end_date}
                    </td>

                    <td>
                      {formatNumber(
                        item.min
                      )}
                    </td>

                    <td>
                      <strong
                        style={{
                          color: config.color,
                        }}
                      >
                        {formatNumber(
                          item.mean
                        )}
                      </strong>
                    </td>

                    <td>
                      {formatNumber(
                        item.max
                      )}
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
                            item.mean === null
                              ? "#fef2f2"
                              : item.partial_month
                                ? "#fffbeb"
                                : "#f0fdf4",

                          color:
                            item.mean === null
                              ? "#b91c1c"
                              : item.partial_month
                                ? "#b45309"
                                : "#15803d",
                        }}
                      >
                        {item.status === "error"
                          ? "Lỗi tính toán"
                          : item.mean === null
                            ? "Thiếu dữ liệu"
                            : item.partial_month
                              ? "Một phần tháng"
                              : "Có dữ liệu"}
                      </span>
                    </td>

                  </tr>
                )
              )}

              {monthly.length === 0 && (
                <tr>
                  <td colSpan={8}>
                    {monthlyLoading
                      ? "Đang tải dữ liệu..."
                      : "Chưa có dữ liệu thống kê theo tháng."}
                  </td>
                </tr>
              )}

            </tbody>

          </table>
        </div>

      </section>

      {/* THONG TIN NGUON DU LIEU */}

      <section
        className="panel"
        style={{
          marginTop: "24px",
        }}
      >
        <h2>
          Thông tin dữ liệu và phương pháp
        </h2>

        <p>
          <strong>
            Khu vực nghiên cứu:
          </strong>{" "}

          Tỉnh Quảng Trị trước năm 2025.
        </p>

        <p>
          <strong>
            Nguồn dữ liệu:
          </strong>{" "}

          MODIS MOD13Q1 / MOD11A2
          thông qua Google Earth Engine.
        </p>

        <p>
          <strong>
            Các chỉ số thống kê:
          </strong>{" "}

          NDVI, LST và TVDI.
        </p>

        <p>
          <strong>
            Phương pháp thống kê:
          </strong>{" "}

          Tính giá trị nhỏ nhất,
          trung bình và lớn nhất
          trong khu vực nghiên cứu.
        </p>

        <p>
          <strong>
            Phương pháp phân tích thời gian:
          </strong>{" "}

          Chia khoảng thời gian nghiên cứu
          thành từng tháng và thực hiện
          thống kê cho từng khoảng.
        </p>

        <p>
          <strong>
            Xử lý dữ liệu thiếu:
          </strong>{" "}

          Giữ nguyên giá trị null,
          không nội suy và không
          thay thế bằng số 0.
        </p>

        <p>
          <strong>
            Định dạng xuất dữ liệu:
          </strong>{" "}

          CSV mã hóa UTF-8 có BOM,
          hỗ trợ tiếng Việt khi
          mở bằng Microsoft Excel.
        </p>

        <p>
          <strong>
            Giới hạn đánh giá:
          </strong>{" "}

          Nhận xét phản ánh sự biến động
          trong khoảng thời gian đã chọn,
          không đủ cơ sở để kết luận
          xu hướng biến đổi khí hậu
          hoặc hạn hán dài hạn.
        </p>

      </section>

    </div>
  );
}
