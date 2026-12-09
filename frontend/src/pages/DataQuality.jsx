
import { useEffect, useState } from "react";

import {
  BarChart,
  Bar,
  LineChart,
  Line,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
  ReferenceLine,
} from "recharts";

import {
  Database,
  Download,
  Search,
  AlertTriangle,
  CheckCircle,
  CalendarDays,
  Layers,
  RefreshCw,
} from "lucide-react";

import api from "../services/api";
import "./DataQuality.css";

const PREFIX = "/api/research/quality";

const YEARS = Array.from(
  { length: 16 },
  (_, i) => 2010 + i
);

const MONTHS = Array.from(
  { length: 12 },
  (_, i) => i + 1
);

const QUALITY_CONFIG = {
  VERY_GOOD: {
    label: "Rất tốt",
    color: "#15803d",
  },
  GOOD: {
    label: "Tốt",
    color: "#65a30d",
  },
  MODERATE: {
    label: "Trung bình",
    color: "#eab308",
  },
  LOW: {
    label: "Thấp",
    color: "#f97316",
  },
  VERY_LOW: {
    label: "Rất thấp",
    color: "#dc2626",
  },
  UNKNOWN: {
    label: "Chưa xác định",
    color: "#94a3b8",
  },
};

const STATUS_LABELS = {
  SUCCESS: "Đạt ngưỡng",
  LOW_COVERAGE: "Bao phủ thấp",
  NO_VALID_PIXELS: "Không có điểm ảnh hợp lệ",
  NO_DATA: "Không có dữ liệu",
  ERROR: "Lỗi xử lý",
  INCOMPLETE: "Chưa đầy đủ",
};

function formatNumber(value, digits = 2) {
  if (value === null || value === undefined) {
    return "—";
  }

  return Number(value).toLocaleString("vi-VN", {
    maximumFractionDigits: digits,
    minimumFractionDigits: digits,
  });
}

function formatPercent(value) {
  if (value === null || value === undefined) {
    return "—";
  }

  return `${formatNumber(value)}%`;
}

function getQuality(row) {
  if (!row) {
    return QUALITY_CONFIG.UNKNOWN;
  }

  if (row.status === "NO_VALID_PIXELS") {
    return {
      label: "Không có dữ liệu hợp lệ",
      color: "#7f1d1d",
    };
  }

  return (
    QUALITY_CONFIG[row.quality_level] ||
    QUALITY_CONFIG.UNKNOWN
  );
}

function MetricCard({
  label,
  value,
  description,
  icon: Icon,
  color = "green",
}) {
  return (
    <div className={`dq-metric dq-${color}`}>
      <div className="dq-metric-icon">
        <Icon size={22} />
      </div>

      <div>
        <p>{label}</p>
        <h2>{value}</h2>
        <small>{description}</small>
      </div>
    </div>
  );
}

function QualityBadge({ row }) {
  const quality = getQuality(row);

  return (
    <span
      className="dq-badge"
      style={{
        color: quality.color,
        backgroundColor: `${quality.color}18`,
      }}
    >
      {quality.label}
    </span>
  );
}

function LiveQualityCard({ title, data }) {
  if (!data) return null;

  const isJoint =
    data.joint_valid_area_percent !== undefined;

  const coverage = isJoint
    ? data.joint_valid_area_percent
    : data.valid_area_ratio_percent;

  const validArea = isJoint
    ? data.joint_valid_area_km2
    : data.valid_area_km2;

  return (
    <div className="dq-live-card">
      <h3>{title}</h3>

      <p className="dq-live-value">
        {formatPercent(coverage)}
      </p>

      <div className="dq-progress">
        <div
          style={{
            width: `${Math.min(
              100,
              Math.max(0, coverage ?? 0)
            )}%`,
          }}
        />
      </div>

      <dl>
        <dt>Trạng thái</dt>
        <dd>
          {STATUS_LABELS[data.status] ||
            data.status}
        </dd>

        <dt>Độ phân giải</dt>
        <dd>
          {formatNumber(data.scale_m)} m
        </dd>

        <dt>Diện tích hợp lệ</dt>
        <dd>
          {formatNumber(validArea)} km²
        </dd>

        <dt>Diện tích thiếu</dt>
        <dd>
          {formatNumber(
            data.missing_area_km2
          )} km²
        </dd>

        {isJoint ? (
          <>
            <dt>Số cặp điểm ảnh</dt>
            <dd>
              {formatNumber(
                data.paired_pixel_count,
                0
              )}
            </dd>

            <dt>Ảnh NDVI ứng viên</dt>
            <dd>
              {data.ndvi_candidate_image_count}
            </dd>

            <dt>Ảnh LST ứng viên</dt>
            <dd>
              {data.lst_candidate_image_count}
            </dd>
          </>
        ) : (
          <>
            <dt>Số ảnh ban đầu</dt>
            <dd>{data.raw_image_count}</dd>

            <dt>Số ảnh hợp lệ</dt>
            <dd>{data.valid_image_count}</dd>

            <dt>Tỷ lệ quan sát hợp lệ</dt>
            <dd>
              {formatPercent(
                data.valid_observation_ratio_percent
              )}
            </dd>
          </>
        )}
      </dl>

      {data.quality_warning && (
        <div className="dq-warning">
          Độ bao phủ đồng thời thấp hơn
          ngưỡng kỹ thuật.
        </div>
      )}
    </div>
  );
}

export default function DataQuality() {
  const [startYear, setStartYear] =
    useState(2010);

  const [endYear, setEndYear] =
    useState(2025);

  const [summary, setSummary] =
    useState(null);

  const [yearly, setYearly] =
    useState([]);

  const [records, setRecords] =
    useState([]);

  const [loading, setLoading] =
    useState(false);

  const [error, setError] =
    useState("");

  const [qualityFilter, setQualityFilter] =
    useState("ALL");

  const [liveYear, setLiveYear] =
    useState(2025);

  const [liveMonth, setLiveMonth] =
    useState(6);

  const [liveResult, setLiveResult] =
    useState(null);

  const [liveLoading, setLiveLoading] =
    useState(false);

  const [liveError, setLiveError] =
    useState("");

  const [livePeriod, setLivePeriod] =
    useState("");

  const [downloading, setDownloading] =
    useState(false);

  async function loadQuality(
    from = startYear,
    to = endYear
  ) {
    if (Number(from) > Number(to)) {
      setError(
        "Năm bắt đầu phải nhỏ hơn hoặc bằng năm kết thúc."
      );
      return;
    }

    setLoading(true);
    setError("");

    try {
      const params = {
        start_year: Number(from),
        end_year: Number(to),
      };

      const [
        summaryResponse,
        recordsResponse,
      ] = await Promise.all([
        api.get(`${PREFIX}/summary`, {
          params,
        }),
        api.get(`${PREFIX}/completeness`, {
          params,
        }),
      ]);

      setSummary(
        summaryResponse.data.summary
      );

      setYearly(
        summaryResponse.data
          .yearly_statistics || []
      );

      setRecords(
        recordsResponse.data.data || []
      );

    } catch (err) {
      setError(
        err.response?.data?.message ||
          err.message ||
          "Không thể tải dữ liệu."
      );

    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadQuality(2010, 2025);
  }, []);

  async function handleLiveAnalysis() {
    setLiveLoading(true);
    setLiveError("");
    setLiveResult(null);

    const year = Number(liveYear);
    const month = Number(liveMonth);

    const monthText = String(month)
      .padStart(2, "0");

    const lastDay = new Date(
      year,
      month,
      0
    ).getDate();

    const params = {
      start_date:
        `${year}-${monthText}-01`,

      end_date:
        `${year}-${monthText}-${lastDay}`,
    };

    try {
      const [
        ndviResponse,
        lstResponse,
        jointResponse,
      ] = await Promise.all([
        api.get(`${PREFIX}/ndvi`, {
          params,
          timeout: 300000,
        }),

        api.get(`${PREFIX}/lst`, {
          params,
          timeout: 300000,
        }),

        api.get(`${PREFIX}/harmonization`, {
          params,
          timeout: 300000,
        }),
      ]);

      setLiveResult({
        ndvi: ndviResponse.data,
        lst: lstResponse.data,
        joint: jointResponse.data,
      });

      setLivePeriod(
        `${monthText}/${year}`
      );

    } catch (err) {
      setLiveError(
        err.response?.data?.message ||
          err.message ||
          "Không thể truy vấn GEE."
      );

    } finally {
      setLiveLoading(false);
    }
  }

  async function downloadCSV() {
    setDownloading(true);
    setError("");

    try {
      const response = await api.get(
        `${PREFIX}/download`,
        {
          responseType: "blob",
        }
      );

      const blob = new Blob(
        [response.data],
        { type: "text/csv;charset=utf-8" }
      );

      const url =
        window.URL.createObjectURL(blob);

      const link =
        document.createElement("a");

      link.href = url;

      link.download =
        "WebGIS_QuangTri_Data_Quality_2010_2025.csv";

      document.body.appendChild(link);
      link.click();
      link.remove();

      setTimeout(() => {
        window.URL.revokeObjectURL(url);
      }, 1000);

    } catch (err) {
      setError(
        err.message ||
          "Không thể tải xuống CSV."
      );

    } finally {
      setDownloading(false);
    }
  }

  const pieData = Object.entries(
    summary?.quality_distribution || {}
  ).map(([key, value]) => ({
    name:
      QUALITY_CONFIG[key]?.label || key,

    value,

    color:
      QUALITY_CONFIG[key]?.color ||
      "#94a3b8",
  }));

  const monthlyData = records.map(
    (row) => ({
      period: row.period,
      coverage: row.coverage_percent,
    })
  );

  const yearlyData = yearly.map(
    (row) => ({
      year: String(row.year),

      success: row.successful_months,

      low: row.low_coverage_months,

      missing: row.no_valid_pixel_months,

      error: row.error_months,

      coverage: row.mean_coverage_percent,
    })
  );

  const recordMap = new Map(
    records.map((row) => [
      row.period,
      row,
    ])
  );

  const visibleYears = yearly.map(
    (row) => row.year
  );

  const filteredRecords = records.filter(
    (row) =>
      qualityFilter === "ALL" ||
      row.status === qualityFilter
  );

  return (
    <div className="dq-page">

      <header className="dq-header">
        <div>
          <div className="dq-header-title">
            <Database size={30} />
            <h1>Chất lượng dữ liệu</h1>
          </div>

          <p>
            Đánh giá dữ liệu MODIS NDVI và LST
            giai đoạn 2010–2025
          </p>

          <small>
            Phạm vi: tỉnh Quảng Trị
            trước sáp nhập năm 2025
          </small>
        </div>

        <button
          className="dq-button dq-download"
          onClick={downloadCSV}
          disabled={downloading}
        >
          <Download size={18} />

          {downloading
            ? "Đang tải..."
            : "Tải CSV 2010–2025"}
        </button>
      </header>

      <section className="dq-panel">
        <h2>
          <CalendarDays size={20} />
          Khoảng thời gian đánh giá
        </h2>

        <div className="dq-controls">
          <label>
            Năm bắt đầu

            <select
              value={startYear}
              onChange={(e) =>
                setStartYear(
                  Number(e.target.value)
                )
              }
            >
              {YEARS.map((year) => (
                <option
                  key={year}
                  value={year}
                >
                  {year}
                </option>
              ))}
            </select>
          </label>

          <label>
            Năm kết thúc

            <select
              value={endYear}
              onChange={(e) =>
                setEndYear(
                  Number(e.target.value)
                )
              }
            >
              {YEARS.map((year) => (
                <option
                  key={year}
                  value={year}
                >
                  {year}
                </option>
              ))}
            </select>
          </label>

          <button
            className="dq-button"
            onClick={() => loadQuality()}
            disabled={loading}
          >
            <Search size={18} />

            {loading
              ? "Đang tải..."
              : "Xem thống kê"}
          </button>
        </div>
      </section>

      {error && (
        <div className="dq-error">
          <AlertTriangle size={20} />
          {error}
        </div>
      )}

      {loading && (
        <div className="dq-loading">
          Đang tải kết quả đánh giá...
        </div>
      )}

      {summary && (
        <>
          <div className="dq-metrics">

            <MetricCard
              label="Đã đánh giá"
              value={
                `${summary.evaluated_months}/${summary.expected_months}`
              }
              description={
                formatPercent(
                  summary.processing_completeness_percent
                ) + " hoàn thành"
              }
              icon={CheckCircle}
            />

            <MetricCard
              label="Bao phủ trung bình"
              value={formatPercent(
                summary.mean_coverage_percent
              )}
              description="NDVI–LST đồng thời hợp lệ"
              icon={Layers}
              color="blue"
            />

            <MetricCard
              label="Tháng đạt ngưỡng"
              value={summary.successful_months}
              description={formatPercent(
                summary.threshold_pass_percent
              )}
              icon={CheckCircle}
            />

            <MetricCard
              label="Bao phủ thấp"
              value={summary.low_coverage_months}
              description="Dưới ngưỡng 50%"
              icon={AlertTriangle}
              color="orange"
            />

            <MetricCard
              label="Không có điểm ảnh"
              value={summary.no_valid_pixel_months}
              description="Không thể tính TVDI"
              icon={Database}
              color="red"
            />

            <MetricCard
              label="Lỗi xử lý"
              value={summary.error_months}
              description="Lỗi truy vấn hoặc xử lý"
              icon={AlertTriangle}
              color="red"
            />

          </div>

          <div className="dq-chart-grid">

            <section className="dq-panel">
              <h2>
                Số tháng đạt ngưỡng theo năm
              </h2>

              <ResponsiveContainer
                width="100%"
                height={320}
              >
                <BarChart data={yearlyData}>
                  <CartesianGrid
                    strokeDasharray="3 3"
                  />

                  <XAxis dataKey="year" />

                  <YAxis
                    domain={[0, 12]}
                    allowDecimals={false}
                  />

                  <Tooltip />
                  <Legend />

                  <Bar
                    dataKey="success"
                    name="Đạt ngưỡng"
                    stackId="a"
                    fill="#16a34a"
                  />

                  <Bar
                    dataKey="low"
                    name="Bao phủ thấp"
                    stackId="a"
                    fill="#f59e0b"
                  />

                  <Bar
                    dataKey="missing"
                    name="Không có dữ liệu"
                    stackId="a"
                    fill="#dc2626"
                  />

                  <Bar
                    dataKey="error"
                    name="Lỗi"
                    stackId="a"
                    fill="#64748b"
                  />
                </BarChart>
              </ResponsiveContainer>
            </section>

            <section className="dq-panel">
              <h2>
                Phân bố chất lượng dữ liệu
              </h2>

              <ResponsiveContainer
                width="100%"
                height={320}
              >
                <PieChart>
                  <Pie
                    data={pieData}
                    dataKey="value"
                    nameKey="name"
                    innerRadius={55}
                    outerRadius={95}
                    paddingAngle={2}
                  >
                    {pieData.map((item) => (
                      <Cell
                        key={item.name}
                        fill={item.color}
                      />
                    ))}
                  </Pie>

                  <Tooltip />
                  <Legend />
                </PieChart>
              </ResponsiveContainer>
            </section>

          </div>

          <section className="dq-panel">
            <h2>
              Độ bao phủ trung bình theo năm
            </h2>

            <ResponsiveContainer
              width="100%"
              height={320}
            >
              <BarChart data={yearlyData}>
                <CartesianGrid
                  strokeDasharray="3 3"
                />

                <XAxis dataKey="year" />

                <YAxis
                  domain={[0, 100]}
                  unit="%"
                />

                <Tooltip
                  formatter={(value) =>
                    formatPercent(value)
                  }
                />

                <ReferenceLine
                  y={50}
                  stroke="#dc2626"
                  strokeDasharray="5 5"
                  label="Ngưỡng 50%"
                />

                <Bar
                  dataKey="coverage"
                  name="Bao phủ trung bình"
                  fill="#2563eb"
                  radius={[5, 5, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </section>

          <section className="dq-panel">
            <h2>
              Chuỗi độ bao phủ theo tháng
            </h2>

            <ResponsiveContainer
              width="100%"
              height={330}
            >
              <LineChart data={monthlyData}>
                <CartesianGrid
                  strokeDasharray="3 3"
                />

                <XAxis
                  dataKey="period"
                  minTickGap={40}
                />

                <YAxis
                  domain={[0, 100]}
                  unit="%"
                />

                <Tooltip
                  formatter={(value) =>
                    formatPercent(value)
                  }
                />

                <ReferenceLine
                  y={50}
                  stroke="#dc2626"
                  strokeDasharray="5 5"
                />

                <Line
                  type="linear"
                  dataKey="coverage"
                  name="Độ bao phủ"
                  stroke="#16a34a"
                  strokeWidth={2}
                  dot={false}
                  connectNulls={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </section>

          <section className="dq-panel">
            <h2>
              Ma trận chất lượng dữ liệu
            </h2>

            <div className="dq-table-scroll">
              <table className="dq-heatmap">
                <thead>
                  <tr>
                    <th>Năm</th>

                    {MONTHS.map((month) => (
                      <th key={month}>
                        T{month}
                      </th>
                    ))}
                  </tr>
                </thead>

                <tbody>
                  {visibleYears.map((year) => (
                    <tr key={year}>
                      <th>{year}</th>

                      {MONTHS.map((month) => {
                        const period =
                          `${year}-${String(month)
                            .padStart(2, "0")}`;

                        const row =
                          recordMap.get(period);

                        const quality =
                          getQuality(row);

                        return (
                          <td key={month}>
                            <button
                              type="button"
                              className="dq-heat-cell"
                              style={{
                                backgroundColor:
                                  quality.color,
                              }}
                              title={
                                `${period}: ${formatPercent(
                                  row?.coverage_percent
                                )} - ${quality.label}`
                              }
                              onClick={() => {
                                setLiveYear(year);
                                setLiveMonth(month);

                                document
                                  .getElementById(
                                    "dq-live-analysis"
                                  )
                                  ?.scrollIntoView({
                                    behavior: "smooth",
                                  });
                              }}
                            >
                              {row?.coverage_percent
                                == null
                                ? "—"
                                : Number(
                                    row.coverage_percent
                                  ).toFixed(0)}
                            </button>
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="dq-legend">
              {Object.entries(
                QUALITY_CONFIG
              ).map(([key, item]) => (
                <span key={key}>
                  <i
                    style={{
                      backgroundColor:
                        item.color,
                    }}
                  />
                  {item.label}
                </span>
              ))}

              <span>
                <i
                  style={{
                    backgroundColor: "#7f1d1d",
                  }}
                />
                Không có điểm ảnh
              </span>
            </div>

            <p className="dq-note">
              Số trong mỗi ô là tỷ lệ bao phủ
              làm tròn theo phần trăm.
              Nhấn vào ô để chọn tháng
              kiểm tra trực tiếp trên GEE.
            </p>
          </section>

          <section className="dq-panel">
            <h2>
              <AlertTriangle size={20} />
              Cảnh báo chất lượng
            </h2>

            <div className="dq-warning">
              Có {summary.low_coverage_months}
              {" "}tháng dưới ngưỡng bao phủ 50%.
              Không nên sử dụng trực tiếp để
              kết luận cho toàn tỉnh.
            </div>

            {summary.no_valid_pixel_periods
              ?.length > 0 && (
              <div className="dq-error">
                Không có cặp điểm ảnh hợp lệ:
                {" "}
                {summary.no_valid_pixel_periods
                  .join(", ")}.
                Không được gán TVDI bằng 0
                cho các tháng này.
              </div>
            )}

            <p className="dq-note">
              Ngưỡng 50% là ngưỡng cảnh báo
              kỹ thuật sơ bộ, chưa phải tiêu
              chuẩn khoa học được kiểm chứng.
            </p>
          </section>

          <section className="dq-panel">
            <div className="dq-table-header">
              <h2>
                Bảng thống kê chi tiết
              </h2>

              <select
                value={qualityFilter}
                onChange={(e) =>
                  setQualityFilter(
                    e.target.value
                  )
                }
              >
                <option value="ALL">
                  Tất cả trạng thái
                </option>

                <option value="SUCCESS">
                  Đạt ngưỡng
                </option>

                <option value="LOW_COVERAGE">
                  Bao phủ thấp
                </option>

                <option value="NO_VALID_PIXELS">
                  Không có điểm ảnh
                </option>

                <option value="ERROR">
                  Lỗi xử lý
                </option>
              </select>
            </div>

            <p className="dq-note">
              Hiển thị {filteredRecords.length}
              {" "}bản ghi.
            </p>

            <div className="dq-table-scroll dq-detail-scroll">
              <table className="dq-table">
                <thead>
                  <tr>
                    <th>Thời gian</th>
                    <th>Ảnh NDVI ứng viên</th>
                    <th>Ảnh LST ứng viên</th>
                    <th>Bao phủ (%)</th>
                    <th>Hợp lệ (km²)</th>
                    <th>Thiếu (km²)</th>
                    <th>Cặp điểm ảnh</th>
                    <th>NDVI TB</th>
                    <th>LST TB (°C)</th>
                    <th>Chất lượng</th>
                  </tr>
                </thead>

                <tbody>
                  {filteredRecords.map((row) => (
                    <tr key={row.period}>
                      <td>{row.period}</td>

                      <td>
                        {row.ndvi_image_count ?? "—"}
                      </td>

                      <td>
                        {row.lst_image_count ?? "—"}
                      </td>

                      <td>
                        {formatPercent(
                          row.coverage_percent
                        )}
                      </td>

                      <td>
                        {formatNumber(
                          row.valid_area_km2
                        )}
                      </td>

                      <td>
                        {formatNumber(
                          row.missing_area_km2
                        )}
                      </td>

                      <td>
                        {formatNumber(
                          row.paired_pixel_count,
                          0
                        )}
                      </td>

                      <td>
                        {formatNumber(
                          row.ndvi_mean,
                          4
                        )}
                      </td>

                      <td>
                        {formatNumber(
                          row.lst_mean
                        )}
                      </td>

                      <td>
                        <QualityBadge row={row} />
                      </td>
                    </tr>
                  ))}

                  {filteredRecords.length === 0 && (
                    <tr>
                      <td colSpan={10}>
                        Không có bản ghi phù hợp.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}

      <section
        className="dq-panel"
        id="dq-live-analysis"
      >
        <h2>
          <RefreshCw size={20} />
          Kiểm tra chất lượng trực tiếp trên GEE
        </h2>

        <div className="dq-controls">
          <label>
            Năm

            <select
              value={liveYear}
              onChange={(e) =>
                setLiveYear(
                  Number(e.target.value)
                )
              }
            >
              {YEARS.map((year) => (
                <option
                  key={year}
                  value={year}
                >
                  {year}
                </option>
              ))}
            </select>
          </label>

          <label>
            Tháng

            <select
              value={liveMonth}
              onChange={(e) =>
                setLiveMonth(
                  Number(e.target.value)
                )
              }
            >
              {MONTHS.map((month) => (
                <option
                  key={month}
                  value={month}
                >
                  Tháng {month}
                </option>
              ))}
            </select>
          </label>

          <button
            className="dq-button"
            disabled={liveLoading}
            onClick={handleLiveAnalysis}
          >
            <Search size={18} />

            {liveLoading
              ? "Đang truy vấn GEE..."
              : "Kiểm tra chất lượng"}
          </button>
        </div>

        {liveError && (
          <div className="dq-error">
            {liveError}
          </div>
        )}

        {liveResult && (
          <>
            <h3 className="dq-result-title">
              Kết quả tháng {livePeriod}
            </h3>

            <div className="dq-live-grid">
              <LiveQualityCard
                title="NDVI – MOD13Q1"
                data={liveResult.ndvi}
              />

              <LiveQualityCard
                title="LST – MOD11A2"
                data={liveResult.lst}
              />

              <LiveQualityCard
                title="NDVI–LST đồng bộ"
                data={liveResult.joint}
              />
            </div>
          </>
        )}
      </section>

      <section className="dq-panel">
        <h2>Phương pháp đánh giá</h2>

        <div className="dq-method">
          <p>
            <strong>NDVI:</strong>
            {" "}MODIS MOD13Q1, độ phân giải
            danh nghĩa 250 m, chu kỳ 16 ngày.
          </p>

          <p>
            <strong>LST:</strong>
            {" "}MODIS MOD11A2, độ phân giải
            danh nghĩa 1 km, chu kỳ 8 ngày.
          </p>

          <p>
            <strong>Đồng bộ không gian:</strong>
            {" "}Tổng hợp NDVI về lưới gốc LST,
            khoảng 926,63 m.
          </p>

          <p>
            <strong>Đồng bộ thời gian:</strong>
            {" "}Trung bình có trọng số theo
            số ngày giao nhau giữa kỳ tổng hợp
            và tháng nghiên cứu.
          </p>

          <p>
            <strong>Đánh giá chất lượng:</strong>
            {" "}Tỷ lệ diện tích có đồng thời
            NDVI và LST hợp lệ trên tổng
            diện tích phân tích.
          </p>


        </div>
      </section>

    </div>
  );
}
