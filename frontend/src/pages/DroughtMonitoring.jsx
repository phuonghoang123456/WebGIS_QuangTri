
import { useEffect, useState } from "react";

import {
  Droplets,
  TrendingUp,
  TrendingDown,
  Activity,
  CalendarDays,
  RefreshCw,
  AlertTriangle,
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
  ReferenceLine,
  ReferenceArea,
  Cell,
} from "recharts";

import DateRangeFilter from "./DateRangeFilter";

import MapViewer from "../components/maps/MapViewer";

import AnalysisInsights from "../components/AnalysisInsights";

import { recordAnalysis } from "../services/usageService";

import { getBoundary } from "../services/geeApi";

import { apiGet } from "../services/api";

import {
  getDroughtTiles,
  getDroughtStatistics,
  classifyTVDI,
} from "../services/droughtService";

import {
  safeNumber,
  buildDroughtInsights,
} from "../utils/analysisInsights";

/* ==========================================
   THANG PHAN LOAI TVDI
========================================== */

const droughtLevels = [
  {
    min: 0,
    max: 0.2,
    range: "0,0 – <0,2",
    label: "Rất ẩm",
    color: "#2166ac",
    description:
      "Điều kiện bề mặt tương đối ẩm.",
  },

  {
    min: 0.2,
    max: 0.4,
    range: "0,2 – <0,4",
    label: "Ẩm",
    color: "#67a9cf",
    description:
      "Điều kiện khô ẩm ở mức tương đối thuận lợi.",
  },

  {
    min: 0.4,
    max: 0.6,
    range: "0,4 – <0,6",
    label: "Trung bình",
    color: "#fddbc7",
    description:
      "Điều kiện khô ẩm ở mức trung bình.",
  },

  {
    min: 0.6,
    max: 0.8,
    range: "0,6 – <0,8",
    label: "Khô",
    color: "#ef8a62",
    description:
      "Điều kiện bề mặt tương đối khô, cần theo dõi.",
  },

  {
    min: 0.8,
    max: 1,
    range: "0,8 – 1,0",
    label: "Rất khô",
    color: "#b2182b",
    description:
      "Điều kiện khô tương đối cao, cần đánh giá bổ sung.",
  },
];

/* ==========================================
   DINH DANG DU LIEU
========================================== */

function formatValue(value, digits = 3) {
  const number = safeNumber(value);

  if (number === null) {
    return "—";
  }

  return number.toLocaleString("vi-VN", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

function formatMonth(item) {
  if (!item) {
    return "—";
  }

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
   KIEM TRA GIA TRI TVDI
========================================== */

function validTVDI(value) {
  const number = safeNumber(value);

  if (
    number === null ||
    number < 0 ||
    number > 1
  ) {
    return null;
  }

  return number;
}

function getClassification(value) {
  const number = validTVDI(value);

  if (number === null) {
    return {
      label: "Không có dữ liệu hợp lệ",
      color: "#64748b",
    };
  }

  return classifyTVDI(number);
}

/* ==========================================
   CHUAN HOA DU LIEU THEO THANG
========================================== */

function normalizeMonthlyData(
  rows,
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

  const result = [];

  let year = startYear;
  let month = startMonth;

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

    const partialMonth =
      start > monthStart ||
      end < monthEnd;

    const min = validTVDI(
      existing?.min
    );

    const mean = validTVDI(
      existing?.mean
    );

    const max = validTVDI(
      existing?.max
    );

    result.push({
      ...existing,

      year,
      month,
      label,

      chartLabel: `T${month}/${year}`,

      min,
      mean,
      max,

      partial_month:
        existing?.partial_month ??
        partialMonth,

      status:
        mean !== null
          ? "available"
          : existing?.status ||
            "no_data",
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
   TINH TOAN DIEN BIEN TVDI
========================================== */

function summarizeDrought(monthly) {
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

  const dryMonths = valid.filter(
    (item) => item.mean >= 0.6
  );

  const veryDryMonths = valid.filter(
    (item) => item.mean >= 0.8
  );

  return {
    highest,
    lowest,
    first,
    last,
    change,
    amplitude,

    dryMonths,
    veryDryMonths,

    availableMonths: valid.length,

    missingMonths:
      monthly.length - valid.length,

    totalMonths: monthly.length,
  };
}

/* ==========================================
   COMPONENT THE THONG KE
========================================== */

function DroughtStatCard({
  title,
  value,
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

        <h2 style={{ color }}>
          {value}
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
   THANH HIEN THI MUC DO KHO HAN
========================================== */

function DroughtScale({ value }) {
  const number = validTVDI(value);

  const classification =
    getClassification(number);

  return (
    <section
      className="panel"
      style={{
        marginTop: "20px",
      }}
    >
      <h2>
        Mức độ khô ẩm tương đối
      </h2>

      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          flexWrap: "wrap",
          gap: "12px",
          marginBottom: "24px",
        }}
      >
        <div>
          <p className="muted">
            TVDI trung bình khu vực
          </p>

          <strong
            style={{
              fontSize: "30px",
              color: classification.color,
            }}
          >
            {formatValue(number)}
          </strong>
        </div>

        <div
          style={{
            padding: "10px 16px",
            borderRadius: "8px",
            background:
              `${classification.color}18`,
            color: classification.color,
            fontWeight: 700,
          }}
        >
          {classification.label}
        </div>
      </div>

      <div
        style={{
          position: "relative",
          margin: "25px 12px 12px",
        }}
      >
        <div
          style={{
            display: "flex",
            height: "25px",
            borderRadius: "6px",
            overflow: "hidden",
          }}
        >
          {droughtLevels.map((level) => (
            <div
              key={level.label}
              title={
                `${level.range}: ${level.label}`
              }
              style={{
                flex: 1,
                background: level.color,
              }}
            />
          ))}
        </div>

        {number !== null && (
          <div
            style={{
              position: "absolute",
              left: `${number * 100}%`,
              top: "-16px",
              transform:
                "translateX(-50%)",
              width: 0,
              height: 0,
              borderLeft:
                "8px solid transparent",
              borderRight:
                "8px solid transparent",
              borderTop:
                "12px solid #0f172a",
            }}
          />
        )}

        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            marginTop: "8px",
            color: "#64748b",
            fontSize: "12px",
          }}
        >
          <span>0,0</span>
          <span>0,2</span>
          <span>0,4</span>
          <span>0,6</span>
          <span>0,8</span>
          <span>1,0</span>
        </div>
      </div>

      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          color: "#64748b",
          fontSize: "13px",
          marginTop: "16px",
        }}
      >
        <span>Điều kiện ẩm hơn</span>

        <span>Điều kiện khô hơn</span>
      </div>

      <p
        className="muted"
        style={{
          marginTop: "16px",
          lineHeight: 1.7,
        }}
      >
        Thang đánh giá dựa trên TVDI trung bình
        của khu vực nghiên cứu. Không đại diện
        cho tỷ lệ diện tích của từng mức khô hạn.
      </p>
    </section>
  );
}

/* ==========================================
   TRANG GIAM SAT HAN HAN
========================================== */

export default function DroughtMonitoring() {
  const [start, setStart] =
    useState("2020-01-01");

  const [end, setEnd] =
    useState("2020-12-31");

  const [period, setPeriod] =
    useState(null);

  const [boundary, setBoundary] =
    useState(null);

  const [tileUrl, setTileUrl] =
    useState(null);

  const [stats, setStats] =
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

  const [boundaryError, setBoundaryError] =
    useState("");

  const [historyError, setHistoryError] =
    useState("");

  /* ========================================
     TAI RANH GIOI
  ======================================== */

  useEffect(() => {
    let active = true;

    getBoundary()
      .then((result) => {
        if (active) {
          setBoundary(result);
        }
      })
      .catch((err) => {
        if (active) {
          setBoundaryError(
            err.message
          );
        }
      });

    return () => {
      active = false;
    };
  }, []);

  /* ========================================
     TAI DU LIEU TVDI THEO THANG
  ======================================== */

  async function loadMonthlyTVDI(
    analyzedStart,
    analyzedEnd
  ) {
    if (
      countMonths(
        analyzedStart,
        analyzedEnd
      ) > 36
    ) {
      setMonthlyError(
        "Biểu đồ theo tháng hỗ trợ tối đa 36 tháng mỗi lần phân tích."
      );

      return;
    }

    setMonthlyLoading(true);
    setMonthlyError("");

    try {
      const result = await apiGet(
        "/api/statistics/monthly",
        {
          index: "tvdi",

          start_date:
            analyzedStart,

          end_date:
            analyzedEnd,
        }
      );

      const normalized =
        normalizeMonthlyData(
          result.monthly,
          analyzedStart,
          analyzedEnd
        );

      setMonthly(normalized);
    } catch (err) {
      setMonthlyError(
        err.message ||
          "Không thể tải TVDI theo tháng."
      );
    } finally {
      setMonthlyLoading(false);
    }
  }

  /* ========================================
     PHAN TICH HAN HAN
  ======================================== */

  async function analyze() {
    if (loading || monthlyLoading) {
      return;
    }

    if (!start || !end || start > end) {
      setError(
        "Khoảng thời gian không hợp lệ."
      );

      return;
    }

    const analyzedStart = start;
    const analyzedEnd = end;

    setLoading(true);
    setError("");
    setMonthlyError("");
    setHistoryError("");

    setTileUrl(null);
    setStats(null);
    setPeriod(null);
    setMonthly([]);

    try {
      const params = {
        start_date:
          analyzedStart,

        end_date:
          analyzedEnd,
      };

      const [tiles, statistics] =
        await Promise.all([
          getDroughtTiles(params),

          getDroughtStatistics(params),
        ]);

      if (!tiles?.tile_url) {
        throw new Error(
          "Không nhận được lớp bản đồ TVDI."
        );
      }

      setTileUrl(
        tiles.tile_url
      );

      setStats(statistics);

      setPeriod({
        start: analyzedStart,
        end: analyzedEnd,
      });

      /* GHI NHAN LICH SU */

      try {
        await recordAnalysis(
          "tvdi",

          `Giám sát hạn hán TVDI từ ${analyzedStart} đến ${analyzedEnd}`
        );
      } catch (historyErr) {
        console.error(
          "Không thể ghi lịch sử giám sát hạn hán:",
          historyErr
        );

        setHistoryError(
          "Đã phân tích thành công nhưng chưa ghi được lịch sử."
        );
      }

      /* TAI CHUOI DU LIEU THEO THANG */

      await loadMonthlyTVDI(
        analyzedStart,
        analyzedEnd
      );

    } catch (err) {
      setError(
        err.message ||
          "Không thể phân tích hạn hán."
      );
    } finally {
      setLoading(false);
    }
  }

  /* ========================================
     THONG KE VA NHAN XET
  ======================================== */

  const classification =
    getClassification(stats?.mean);

  const summary =
    summarizeDrought(monthly);

  const hasMonthlyData =
    summary.availableMonths > 0;

  const busy =
    loading || monthlyLoading;

  const chartData = monthly.map(
    (item) => ({
      ...item,

      classification:
        getClassification(item.mean),
    })
  );

  const periodChartData = [
    {
      name: "Nhỏ nhất",
      value: validTVDI(stats?.min),
    },

    {
      name: "Trung bình",
      value: validTVDI(stats?.mean),
    },

    {
      name: "Lớn nhất",
      value: validTVDI(stats?.max),
    },
  ].filter(
    (item) => item.value !== null
  );

  /* ========================================
     NHAN XET TU DONG
  ======================================== */

  const droughtInsights = stats
    ? buildDroughtInsights(
        stats,
        { monthly }
      )
    : [];

  const additionalInsights = [];

  if (summary.availableMonths >= 2) {
    const change = summary.change;

    let directionText =
      "TVDI đầu kỳ và cuối kỳ có mức chênh lệch nhỏ.";

    if (change >= 0.02) {
      directionText =
        "TVDI ở tháng cuối có dữ liệu cao hơn tháng đầu, thể hiện tín hiệu khô tương đối tăng giữa hai thời điểm.";
    } else if (change <= -0.02) {
      directionText =
        "TVDI ở tháng cuối có dữ liệu thấp hơn tháng đầu, thể hiện tín hiệu khô tương đối giảm giữa hai thời điểm.";
    }

    additionalInsights.push({
      title:
        "So sánh TVDI đầu kỳ và cuối kỳ",

      text:
        `TVDI trung bình ${formatMonth(summary.first)} đạt ` +
        `${formatValue(summary.first.mean)}, ` +
        `trong khi ${formatMonth(summary.last)} đạt ` +
        `${formatValue(summary.last.mean)}. ` +
        `Mức chênh lệch là ${change > 0 ? "+" : ""}${formatValue(change)}. ` +
        directionText +
        " Kết quả không đồng nghĩa với xu hướng hạn hán dài hạn.",

      level:
        change >= 0.02
          ? "warning"
          : "info",
    });
  }

  if (summary.dryMonths.length > 0) {
    additionalInsights.push({
      title:
        "Các tháng cần theo dõi khô hạn",

      text:
        `Có ${summary.dryMonths.length}/${summary.availableMonths} tháng có TVDI trung bình từ 0,6 trở lên. ` +
        `Các tháng cần theo dõi gồm: ` +
        summary.dryMonths
          .map(
            (item) =>
              `${formatMonth(item)} (${formatValue(item.mean)})`
          )
          .join("; ") +
        ". Cần đối chiếu thêm lượng mưa, độ ẩm đất và dữ liệu thực địa.",

      level: "warning",
    });
  }

  if (summary.veryDryMonths.length > 0) {
    additionalInsights.push({
      title:
        "Cảnh báo tham khảo mức rất khô",

      text:
        `Có ${summary.veryDryMonths.length} tháng có TVDI trung bình từ 0,8 trở lên. ` +
        "Đây là tín hiệu khô tương đối cao theo thang phân loại của hệ thống, không phải kết luận hạn hán khí tượng chính thức.",

      level: "danger",
    });
  }

  if (summary.missingMonths > 0) {
    additionalInsights.push({
      title:
        "Chất lượng dữ liệu TVDI",

      text:
        `Có ${summary.missingMonths}/${summary.totalMonths} tháng chưa có giá trị TVDI trung bình hợp lệ. ` +
        "Hệ thống không thay dữ liệu thiếu bằng số 0 và không nối đường biểu đồ qua các tháng bị thiếu.",

      level: "warning",
    });
  }

  if (monthlyError) {
    additionalInsights.push({
      title:
        "Giới hạn phân tích theo thời gian",

      text:
        "Chưa tải được chuỗi TVDI theo tháng. " +
        "Nhận xét hiện tại chỉ dựa trên thống kê của toàn bộ khoảng thời gian đã chọn.",

      level: "neutral",
    });
  }

  const allInsights = [
    ...droughtInsights,
    ...additionalInsights,
  ];

  /* ========================================
     GIAO DIEN
  ======================================== */

  return (
    <div className="page">

      {/* TIEU DE */}

      <div className="page-header">
        <div>
          <h1>
            Giám sát hạn hán bằng TVDI
          </h1>

          <p>
            Đánh giá mức độ khô hạn tương đối,
            phân bố không gian và diễn biến
            TVDI theo thời gian từ dữ liệu
            viễn thám.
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
        loading={busy}
        label="Phân tích hạn hán"
      />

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

      {loading && !stats && (
        <div className="notice">
          <RefreshCw size={18} />

          Đang tính toán TVDI từ
          Google Earth Engine...
        </div>
      )}

      {monthlyLoading && (
        <div className="notice">
          <RefreshCw size={18} />

          Đang tổng hợp TVDI theo tháng.
          Quá trình này có thể mất
          vài phút.
        </div>
      )}

      {error && (
        <div className="notice notice-error">
          {error}
        </div>
      )}

      {monthlyError && (
        <div className="notice notice-error">
          Lỗi dữ liệu theo tháng:{" "}
          {monthlyError}
        </div>
      )}

      {boundaryError && (
        <div className="notice notice-error">
          Không tải được ranh giới:{" "}
          {boundaryError}
        </div>
      )}

      {historyError && (
        <div className="notice">
          {historyError}
        </div>
      )}

      {/* 4 THE THONG KE CHINH */}

      <div className="stats-grid">

        <DroughtStatCard
          title="TVDI trung bình"
          value={formatValue(stats?.mean)}
          icon={Droplets}
          color="#d97706"
        />

        <DroughtStatCard
          title="TVDI nhỏ nhất"
          value={formatValue(stats?.min)}
          icon={TrendingDown}
          color="#2563eb"
        />

        <DroughtStatCard
          title="TVDI lớn nhất"
          value={formatValue(stats?.max)}
          icon={TrendingUp}
          color="#dc2626"
        />

        <DroughtStatCard
          title="Phân nhóm giá trị trung bình"
          value={classification.label}
          icon={Activity}
          color={classification.color}
        />

      </div>

      {/* BAN DO TVDI */}

      <section className="panel">
        <h2>
          Bản đồ phân bố chỉ số TVDI
        </h2>

        <p className="muted">
          Phân bố điều kiện khô ẩm tương đối
          trên khu vực nghiên cứu.
        </p>

        <MapViewer
          boundary={boundary}
          showBoundary={true}
          tileUrl={tileUrl}
          selectedIndex="tvdi"
          year={
            period
              ? Number(
                  period.start.slice(0, 4)
                )
              : 2020
          }
          height={560}
        />
      </section>

      {/* THANH PHAN LOAI TVDI */}

      {stats && (
        <DroughtScale
          value={stats.mean}
        />
      )}

      {/* CANH BAO THAM KHAO */}

      {validTVDI(stats?.mean) !== null &&
        Number(stats.mean) >= 0.6 && (
          <div
            className="notice"
            style={{
              marginTop: "20px",
              background: "#fffbeb",
              border: "1px solid #fde68a",
              color: "#92400e",
              display: "flex",
              alignItems: "flex-start",
              gap: "12px",
              lineHeight: 1.7,
            }}
          >
            <AlertTriangle size={22} />

            <div>
              <strong>
                Lưu ý điều kiện khô tương đối
              </strong>

              <p style={{ margin: "6px 0 0" }}>
                TVDI trung bình trong kỳ đạt{" "}
                {formatValue(stats.mean)}.

                Cần kết hợp dữ liệu lượng mưa,
                độ ẩm đất và quan trắc thực địa
                để đánh giá nguy cơ hạn hán.
              </p>
            </div>
          </div>
        )}

      {/* THONG KE NOI BAT THEO THANG */}

      {hasMonthlyData && (
        <>
          <div
            style={{
              marginTop: "24px",
              marginBottom: "14px",
            }}
          >
            <h2>
              Các giá trị TVDI nổi bật
            </h2>

            <p className="muted">
              Thống kê các tháng có dữ liệu
              trong khoảng thời gian nghiên cứu.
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

            <DroughtStatCard
              title="Tháng có TVDI cao nhất"
              value={formatValue(
                summary.highest?.mean
              )}
              subtitle={formatMonth(
                summary.highest
              )}
              icon={TrendingUp}
              color="#dc2626"
            />

            <DroughtStatCard
              title="Tháng có TVDI thấp nhất"
              value={formatValue(
                summary.lowest?.mean
              )}
              subtitle={formatMonth(
                summary.lowest
              )}
              icon={TrendingDown}
              color="#2563eb"
            />

            <DroughtStatCard
              title="Số tháng có TVDI ≥ 0,6"
              value={
                `${summary.dryMonths.length}/${summary.availableMonths}`
              }
              subtitle="Trong các tháng có dữ liệu"
              icon={AlertTriangle}
              color="#d97706"
            />

            <DroughtStatCard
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

      {/* BIEU DO BIEN DONG TVDI */}

      {stats && (
        <section
          className="panel chart-panel"
          style={{
            marginTop: "24px",
          }}
        >
          <h2>
            Diễn biến TVDI theo tháng
          </h2>

          <p className="muted">
            Theo dõi sự biến động của chỉ số
            khô ẩm tương đối trong khoảng
            thời gian nghiên cứu.
          </p>

          {monthlyLoading ? (
            <div className="notice">
              Đang tải dữ liệu TVDI theo tháng...
            </div>
          ) : hasMonthlyData ? (
            <>
              <div
                className="chart-container"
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
                    data={chartData}
                    margin={{
                      top: 25,
                      right: 25,
                      left: 5,
                      bottom: 15,
                    }}
                  >

                    {droughtLevels.map(
                      (level) => (
                        <ReferenceArea
                          key={level.label}
                          y1={level.min}
                          y2={level.max}
                          fill={level.color}
                          fillOpacity={0.1}
                          strokeOpacity={0}
                        />
                      )
                    )}

                    <CartesianGrid
                      strokeDasharray="3 3"
                      stroke="#cbd5e1"
                      vertical={false}
                    />

                    <XAxis
                      dataKey="chartLabel"
                      tick={{
                        fontSize: 11,
                      }}
                      minTickGap={15}
                    />

                    <YAxis
                      domain={[0, 1]}
                      ticks={[
                        0,
                        0.2,
                        0.4,
                        0.6,
                        0.8,
                        1,
                      ]}
                      tick={{
                        fontSize: 12,
                      }}
                    />

                    <Tooltip
                      formatter={(value) => [
                        formatValue(value),
                        "TVDI trung bình",
                      ]}
                    />

                    <Legend />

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
                      stroke="#b2182b"
                      strokeDasharray="6 4"
                      label={{
                        value: "Mốc rất khô 0,8",
                        position:
                          "insideTopRight",
                        fill: "#b2182b",
                        fontSize: 11,
                      }}
                    />

                    <Line
                      type="linear"
                      dataKey="mean"
                      name="TVDI trung bình"
                      stroke="#b45309"
                      strokeWidth={3}
                      connectNulls={false}
                      dot={{
                        r: 4,
                        fill: "#d97706",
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
                  fontSize: "13px",
                  color: "#64748b",
                  lineHeight: 1.8,
                }}
              >
                <p>
                  Số tháng có dữ liệu:{" "}

                  <strong>
                    {summary.availableMonths}/
                    {summary.totalMonths}
                  </strong>
                </p>

                <p>
                  Biên độ TVDI:{" "}

                  <strong>
                    {formatValue(
                      summary.amplitude
                    )}
                  </strong>
                </p>

                <p>
                  Chênh lệch TVDI giữa tháng
                  đầu và tháng cuối có dữ liệu:{" "}

                  <strong>
                    {summary.change !== null &&
                      summary.change > 0
                      ? "+"
                      : ""}

                    {formatValue(
                      summary.change
                    )}
                  </strong>
                </p>

                {summary.missingMonths > 0 && (
                  <p
                    style={{
                      color: "#b45309",
                    }}
                  >
                    Thiếu dữ liệu ở{" "}
                    {summary.missingMonths} tháng.
                  </p>
                )}
              </div>
            </>
          ) : (
            <p className="muted">
              Chưa có dữ liệu TVDI theo tháng
              hợp lệ để vẽ biểu đồ.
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
          </h2>

          <p className="muted">
            So sánh giá trị TVDI nhỏ nhất,
            trung bình và lớn nhất theo
            từng tháng.
          </p>

          <div
            className="chart-container"
            style={{
              width: "100%",
              height: "340px",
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
                />

                <XAxis
                  dataKey="chartLabel"
                  tick={{
                    fontSize: 11,
                  }}
                  minTickGap={15}
                />

                <YAxis
                  domain={[0, 1]}
                  ticks={[
                    0,
                    0.2,
                    0.4,
                    0.6,
                    0.8,
                    1,
                  ]}
                />

                <Tooltip
                  formatter={(value, name) => [
                    formatValue(value),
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
                  stroke="#d97706"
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
              marginTop: "12px",
              lineHeight: 1.7,
            }}
          >
            Giá trị Min và Max phản ánh
            cực trị không gian của từng kỳ.
            Không thể dùng riêng các cực trị
            để kết luận toàn bộ khu vực
            đang bị hạn hán.
          </p>
        </section>
      )}

      {/* BIEU DO THONG KE TOAN KY */}

      {periodChartData.length > 0 && (
        <section
          className="panel chart-panel"
          style={{
            marginTop: "24px",
          }}
        >
          <h2>
            Thống kê TVDI toàn kỳ
          </h2>

          <p className="muted">
            So sánh các giá trị thống kê
            của toàn bộ khoảng thời gian
            đã phân tích.
          </p>

          <div
            className="chart-container"
            style={{
              width: "100%",
              height: "300px",
            }}
          >
            <ResponsiveContainer
              width="100%"
              height="100%"
            >
              <BarChart
                data={periodChartData}
                margin={{
                  top: 20,
                  right: 20,
                  left: 5,
                  bottom: 10,
                }}
              >

                <CartesianGrid
                  strokeDasharray="3 3"
                  vertical={false}
                />

                <XAxis
                  dataKey="name"
                />

                <YAxis
                  domain={[0, 1]}
                  ticks={[
                    0,
                    0.2,
                    0.4,
                    0.6,
                    0.8,
                    1,
                  ]}
                />

                <Tooltip
                  formatter={(value) => [
                    formatValue(value),
                    "TVDI",
                  ]}
                />

                <Bar
                  dataKey="value"
                  name="TVDI"
                  radius={[6, 6, 0, 0]}
                  maxBarSize={80}
                >
                  {periodChartData.map(
                    (item) => (
                      <Cell
                        key={item.name}
                        fill={
                          getClassification(
                            item.value
                          ).color
                        }
                      />
                    )
                  )}
                </Bar>

              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>
      )}

      {/* NHAN XET TU DONG */}

      {stats && (
        <AnalysisInsights
          title="Nhận xét và đánh giá diễn biến hạn hán"
          subtitle={
            `Phân tích tự động kết quả TVDI ` +
            `từ ${period?.start} đến ${period?.end}.`
          }
          insights={allInsights}
          loading={monthlyLoading}
        />
      )}

      {/* BANG DU LIEU THEO THANG */}

      {monthly.length > 0 && (
        <section
          className="panel"
          style={{
            marginTop: "24px",
          }}
        >
          <h2>
            Bảng số liệu TVDI theo tháng
          </h2>

          <div className="table-wrapper">
            <table className="data-table">

              <thead>
                <tr>
                  <th>STT</th>
                  <th>Tháng</th>
                  <th>Min</th>
                  <th>Mean</th>
                  <th>Max</th>
                  <th>Mức độ</th>
                  <th>Trạng thái</th>
                </tr>
              </thead>

              <tbody>

                {monthly.map(
                  (item, index) => {
                    const level =
                      getClassification(
                        item.mean
                      );

                    return (
                      <tr key={item.label}>

                        <td>
                          {index + 1}
                        </td>

                        <td>
                          {formatMonth(item)}
                        </td>

                        <td>
                          {formatValue(
                            item.min
                          )}
                        </td>

                        <td>
                          <strong>
                            {formatValue(
                              item.mean
                            )}
                          </strong>
                        </td>

                        <td>
                          {formatValue(
                            item.max
                          )}
                        </td>

                        <td>
                          <span
                            style={{
                              display:
                                "inline-block",
                              padding:
                                "5px 10px",
                              borderRadius:
                                "6px",
                              background:
                                `${level.color}20`,
                              color:
                                level.color,
                              fontWeight: 700,
                              fontSize: "12px",
                            }}
                          >
                            {level.label}
                          </span>
                        </td>

                        <td>
                          {item.mean === null
                            ? "Thiếu dữ liệu"
                            : item.partial_month
                              ? "Một phần tháng"
                              : "Có số liệu"}
                        </td>

                      </tr>
                    );
                  }
                )}

              </tbody>

            </table>
          </div>
        </section>
      )}

      {/* BANG PHAN LOAI TVDI */}

      <section
        className="panel"
        style={{
          marginTop: "24px",
        }}
      >
        <h2>
          Thang phân loại TVDI tham khảo
        </h2>

        <div className="table-wrapper">
          <table className="data-table">

            <thead>
              <tr>
                <th>Khoảng giá trị</th>
                <th>Mức độ</th>
                <th>Màu biểu diễn</th>
                <th>Ý nghĩa</th>
              </tr>
            </thead>

            <tbody>

              {droughtLevels.map(
                (level) => (
                  <tr key={level.label}>

                    <td>
                      {level.range}
                    </td>

                    <td>
                      <strong>
                        {level.label}
                      </strong>
                    </td>

                    <td>
                      <span
                        className="color-swatch"
                        style={{
                          display:
                            "inline-block",
                          width: "30px",
                          height: "18px",
                          borderRadius:
                            "4px",
                          background:
                            level.color,
                        }}
                      />
                    </td>

                    <td>
                      {level.description}
                    </td>

                  </tr>
                )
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
          Thông tin phương pháp giám sát
          hạn hán
        </h2>

        <p>
          <strong>
            Khu vực nghiên cứu:
          </strong>{" "}

          Tỉnh Quảng Trị trước năm 2025.
        </p>

        <p>
          <strong>
            Chỉ số sử dụng:
          </strong>{" "}

          TVDI – Temperature Vegetation
          Dryness Index.
        </p>

        <p>
          <strong>
            Nguồn dữ liệu:
          </strong>{" "}

          MODIS MOD13Q1 / MOD11A2,
          xử lý thông qua Google Earth Engine.
        </p>

        <p>
          <strong>
            Phương pháp:
          </strong>{" "}

          Đánh giá điều kiện khô ẩm tương đối
          dựa trên mối quan hệ giữa NDVI
          và nhiệt độ bề mặt đất LST.
        </p>

        <p>
          <strong>
            Phạm vi giá trị:
          </strong>{" "}

          Từ 0 đến 1.
          Giá trị càng cao thể hiện
          tín hiệu khô tương đối càng lớn.
        </p>

        <p>
          <strong>
            Giới hạn so sánh:
          </strong>{" "}

          Nếu biên khô và biên ẩm được
          xác định riêng cho từng tháng,
          cần thận trọng khi so sánh
          giá trị TVDI giữa các thời điểm.
        </p>

   
      </section>

    </div>
  );
}
