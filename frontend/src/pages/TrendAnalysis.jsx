
import { useEffect, useState } from "react";

import {
  Activity,
  TrendingUp,
  CalendarDays,
  Database,
  Download,
  ShieldCheck,
  Image,
  BookOpen,
  AlertTriangle,
  RefreshCw,
  BarChart3,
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

import api from "../services/api";

import "./TrendAnalysis.css";


const API = "/api/research/trends";

const YEARS = Array.from(
  { length: 16 },
  (_, index) => 2010 + index
);

const INDICATORS = {
  temperature: {
    name: "Nhiệt độ không khí",
    unit: "°C",
    color: "#dc2626",
  },
  rainfall: {
    name: "Lượng mưa",
    unit: "mm",
    color: "#2563eb",
  },
  soil_moisture: {
    name: "Độ ẩm đất",
    unit: "m³/m³",
    color: "#0891b2",
  },
  ndvi: {
    name: "Chỉ số NDVI",
    unit: "NDVI",
    color: "#16a34a",
  },
  lst: {
    name: "Nhiệt độ bề mặt đất",
    unit: "°C",
    color: "#ea580c",
  },
  tvdi: {
    name: "Chỉ số TVDI",
    unit: "TVDI",
    color: "#9333ea",
  },
};

const TABS = [
  {
    id: "monthly",
    name: "Theo tháng",
    icon: CalendarDays,
  },
  {
    id: "annual",
    name: "Theo năm",
    icon: TrendingUp,
  },
  {
    id: "seasonal",
    name: "Theo mùa",
    icon: BarChart3,
  },
  {
    id: "analysis",
    name: "Kiểm định xu hướng",
    icon: Activity,
  },
  {
    id: "quality",
    name: "Chất lượng dữ liệu",
    icon: ShieldCheck,
  },
  {
    id: "charts",
    name: "Thư viện biểu đồ",
    icon: Image,
  },
  {
    id: "methodology",
    name: "Phương pháp",
    icon: BookOpen,
  },
];

const STATUS_LABELS = {
  SUCCESS: "Thành công",
  SUCCESS_WITH_WARNING: "Có cảnh báo",
  INCOMPLETE: "Dữ liệu chưa đầy đủ",
  INSUFFICIENT_DATA: "Không đủ dữ liệu",
  NO_DATA: "Không có dữ liệu",
  LOW_COVERAGE: "Độ bao phủ thấp",
  NO_VALID_REFERENCE: "Thiếu cạnh tham chiếu",
  NO_VALID_PIXELS: "Không có pixel hợp lệ",
  NOT_EVALUATED: "Chưa kiểm định",
  INCREASING: "Tăng có ý nghĩa",
  DECREASING: "Giảm có ý nghĩa",
  NO_SIGNIFICANT_TREND: "Chưa có ý nghĩa thống kê",
  AUTOCORRELATION_WARNING: "Cảnh báo tự tương quan",
  AUTOCORRELATION_UNKNOWN: "Chưa xác định tự tương quan",
  SEASONAL_DEPENDENCE_WARNING: "Cảnh báo phụ thuộc mùa vụ",
  SIGNIFICANT_AFTER_FDR: "Có ý nghĩa sau FDR",
  NOT_SIGNIFICANT_AFTER_FDR: "Không có ý nghĩa sau FDR",
};

const PERIOD_LABELS = {
  ANNUAL: "Theo năm",
  SEASONAL: "Theo mùa",
  CALENDAR_MONTH: "Theo từng tháng",
  SEASONAL_MK: "Seasonal Mann–Kendall",
};

function formatNumber(value, digits = 3) {
  if (
    value === null ||
    value === undefined ||
    value === ""
  ) {
    return "—";
  }

  const number = Number(value);

  return Number.isFinite(number)
    ? number.toFixed(digits)
    : "—";
}

function isValid(value) {
  return (
    value === true ||
    value === 1 ||
    String(value).toLowerCase() === "true"
  );
}

function getLabel(value) {
  return STATUS_LABELS[value] || value || "—";
}

function getPeriodName(value) {
  if (value === "YEAR") return "Cả năm";
  if (value === "DRY") return "Mùa khô";
  if (value === "RAINY") return "Mùa mưa";

  if (value === "CALENDAR_MONTH_GROUPS") {
    return "Các nhóm tháng";
  }

  if (value?.startsWith("MONTH_")) {
    return `Tháng ${Number(value.split("_")[1])}`;
  }

  return value || "—";
}

function unwrap(response) {
  return response?.data ?? response;
}

function errorMessage(error) {
  return (
    error?.response?.data?.message ||
    error?.message ||
    "Không thể tải dữ liệu nghiên cứu."
  );
}

async function downloadFile(url, filename, params = {}) {
  const response = await api.get(url, {
    params,
    responseType: "blob",
  });

  const data = unwrap(response);

  const blob =
    data instanceof Blob
      ? data
      : new Blob([data]);

  const objectUrl = URL.createObjectURL(blob);

  const anchor = document.createElement("a");

  anchor.href = objectUrl;
  anchor.download = filename;

  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();

  setTimeout(() => {
    URL.revokeObjectURL(objectUrl);
  }, 1000);
}

function Status({ value }) {
  let type = "neutral";

  if (value === "SUCCESS") {
    type = "success";
  } else if (
    value?.includes("WARNING") ||
    value === "LOW_COVERAGE" ||
    value === "INCOMPLETE"
  ) {
    type = "warning";
  }

  return (
    <span className={`trend-status ${type}`}>
      {getLabel(value)}
    </span>
  );
}

function StatCard({ icon: Icon, title, value, note }) {
  return (
    <div className="trend-stat-card">
      <div className="trend-stat-icon">
        <Icon size={22} />
      </div>

      <div>
        <span>{title}</span>
        <strong>{value ?? "—"}</strong>
        {note && <small>{note}</small>}
      </div>
    </div>
  );
}

function ChartImage({ chart, onError }) {
  const [src, setSrc] = useState("");

  useEffect(() => {
    let active = true;
    let objectUrl = "";

    async function loadImage() {
      try {
        const response = await api.get(
          `${API}/charts/${encodeURIComponent(
            chart.filename
          )}`,
          {
            responseType: "blob",
          }
        );

        const data = unwrap(response);

        const blob =
          data instanceof Blob
            ? data
            : new Blob([data], {
                type: "image/png",
              });

        if (!active) return;

        objectUrl = URL.createObjectURL(blob);

        setSrc(objectUrl);
      } catch (error) {
        if (active) onError(errorMessage(error));
      }
    }

    loadImage();

    return () => {
      active = false;

      if (objectUrl) {
        URL.revokeObjectURL(objectUrl);
      }
    };
  }, [chart.filename, onError]);

  return (
    <article className="trend-image-card">
      {src ? (
        <img
          src={src}
          alt={chart.filename}
          loading="lazy"
        />
      ) : (
        <div className="trend-image-placeholder">
          Đang tải biểu đồ...
        </div>
      )}

      <div className="trend-image-footer">
        <span>{chart.filename}</span>

        <button
          type="button"
          className="trend-button secondary"
          onClick={async () => {
            try {
              await downloadFile(
                `${API}/charts/${encodeURIComponent(
                  chart.filename
                )}`,
                chart.filename
              );
            } catch (error) {
              onError(errorMessage(error));
            }
          }}
        >
          <Download size={16} />
          PNG
        </button>
      </div>
    </article>
  );
}

export default function TrendAnalysis() {
  const [summary, setSummary] = useState(null);

  const [tab, setTab] = useState("monthly");

  const [indicator, setIndicator] =
    useState("temperature");

  const [startYear, setStartYear] = useState(2010);

  const [endYear, setEndYear] = useState(2025);

  const [periodType, setPeriodType] = useState("");

  const [significantOnly, setSignificantOnly] =
    useState(false);

  const [records, setRecords] = useState([]);

  const [annualTrend, setAnnualTrend] =
    useState(null);

  const [methodology, setMethodology] =
    useState(null);

  const [loading, setLoading] = useState(true);

  const [error, setError] = useState("");

  const [refreshKey, setRefreshKey] = useState(0);

  const config = INDICATORS[indicator];

  useEffect(() => {
    let active = true;

    api
      .get(`${API}/summary`)
      .then((response) => {
        if (active) setSummary(unwrap(response));
      })
      .catch((err) => {
        if (active) setError(errorMessage(err));
      });

    return () => {
      active = false;
    };
  }, [refreshKey]);

  useEffect(() => {
    let active = true;

    async function loadData() {
      setLoading(true);
      setError("");
      setRecords([]);
      setAnnualTrend(null);

      try {
        const params = {
          indicator,
          start_year: startYear,
          end_year: endYear,
        };

        if (tab === "methodology") {
          const response = await api.get(
            `${API}/methodology`
          );

          if (active) {
            setMethodology(unwrap(response));
          }

          return;
        }

        if (tab === "analysis") {
          const analysisParams = {
            indicator,
            significant_only: significantOnly,
          };

          if (periodType) {
            analysisParams.period_type = periodType;
          }

          const response = await api.get(
            `${API}/analysis`,
            {
              params: analysisParams,
            }
          );

          if (active) {
            setRecords(
              unwrap(response).records || []
            );
          }

          return;
        }

        if (tab === "charts") {
          const response = await api.get(
            `${API}/charts`
          );

          if (active) {
            setRecords(
              unwrap(response).records || []
            );
          }

          return;
        }

        if (tab === "annual") {
          const [dataResponse, trendResponse] =
            await Promise.all([
              api.get(`${API}/annual`, {
                params,
              }),

              api.get(`${API}/analysis`, {
                params: {
                  indicator,
                  period_type: "ANNUAL",
                },
              }),
            ]);

          if (active) {
            setRecords(
              unwrap(dataResponse).records || []
            );

            setAnnualTrend(
              unwrap(trendResponse).records?.[0] ||
                null
            );
          }

          return;
        }

        const response = await api.get(
          `${API}/${tab}`,
          {
            params,
          }
        );

        if (active) {
          setRecords(
            unwrap(response).records || []
          );
        }
      } catch (err) {
        if (active) {
          setError(errorMessage(err));
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    }

    loadData();

    return () => {
      active = false;
    };
  }, [
    tab,
    indicator,
    startYear,
    endYear,
    periodType,
    significantOnly,
    refreshKey,
  ]);

  const annualChartData = records.map((row) => {
    let senLine = null;

    if (
      annualTrend?.sen_slope != null &&
      annualTrend?.intercept != null &&
      row.year >= annualTrend.start_year &&
      row.year <= annualTrend.end_year
    ) {
      senLine =
        annualTrend.intercept +
        annualTrend.sen_slope * row.year;
    }

    return {
      ...row,
      sen_line: senLine,
      incomplete_value:
        row.analysis_value == null
          ? row.observed_value
          : null,
    };
  });

  const seasonalChartData = YEARS.filter(
    (year) => year >= startYear && year <= endYear
  ).map((year) => {
    const dry = records.find(
      (row) =>
        row.year === year &&
        row.season === "DRY"
    );

    const rainy = records.find(
      (row) =>
        row.year === year &&
        row.season === "RAINY"
    );

    return {
      year,
      dry: dry?.analysis_value ?? null,
      rainy: rainy?.analysis_value ?? null,
      dry_partial:
        dry?.analysis_value == null
          ? dry?.observed_value ?? null
          : null,
      rainy_partial:
        rainy?.analysis_value == null
          ? rainy?.observed_value ?? null
          : null,
    };
  });

  async function exportData() {
    const dataset = [
      "monthly",
      "annual",
      "seasonal",
    ].includes(tab)
      ? tab
      : "analysis";

    try {
      await downloadFile(
        `${API}/download`,
        `${dataset}_2010_2025.csv`,
        { dataset }
      );
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  return (
    <main className="trend-page">
      <header className="trend-header">
        <div>
          <div className="trend-eyebrow">
            WEBGIS QUẢNG TRỊ
          </div>

          <h1>
            Phân tích xu hướng khí hậu và khô hạn
          </h1>

          <p>
            Giai đoạn 2010–2025 · Quảng Trị trước
            sáp nhập năm 2025
          </p>
        </div>

        <div className="trend-header-actions">
          <button
            className="trend-button secondary"
            onClick={() =>
              setRefreshKey((value) => value + 1)
            }
          >
            <RefreshCw size={17} />
            Làm mới
          </button>

          <button
            className="trend-button primary"
            onClick={exportData}
          >
            <Download size={17} />
            Xuất CSV
          </button>
        </div>
      </header>

      {error && (
        <div className="trend-alert error">
          <AlertTriangle size={20} />
          <span>{error}</span>
        </div>
      )}

      <section className="trend-stat-grid">
        <StatCard
          icon={Database}
          title="Dữ liệu theo tháng"
          value={summary?.monthly_records}
          note="Giai đoạn 2010–2025"
        />

        <StatCard
          icon={Activity}
          title="Kết quả phân tích"
          value={summary?.total_trends}
          note="Tất cả nhóm kiểm định"
        />

        <StatCard
          icon={ShieldCheck}
          title="Đã thực hiện kiểm định"
          value={summary?.evaluated_trends}
          note="Đủ điều kiện tối thiểu"
        />

        <StatCard
          icon={TrendingUp}
          title="Có ý nghĩa sau FDR"
          value={summary?.fdr_significant}
          note="Mức ý nghĩa 0,05"
        />
      </section>

      {summary && (
        <section className="trend-panel">
          <h2>Độ đầy đủ của dữ liệu nghiên cứu</h2>

          <div className="trend-coverage-grid">
            {summary.indicators?.map((item) => (
              <div
                className="trend-coverage-item"
                key={item.indicator}
              >
                <div className="trend-coverage-title">
                  <strong>{item.name}</strong>

                  <span>
                    {item.valid_months}/
                    {item.total_months}
                  </span>
                </div>

                <div className="trend-progress">
                  <div
                    style={{
                      width: `${item.valid_percent}%`,
                      background:
                        item.valid_percent === 100
                          ? "#16a34a"
                          : item.valid_percent >= 50
                          ? "#d97706"
                          : "#dc2626",
                    }}
                  />
                </div>

                <div className="trend-coverage-meta">
                  <span>{item.source}</span>

                  <span>
                    {formatNumber(
                      item.valid_percent,
                      2
                    )}
                    %
                  </span>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      <div className="trend-alert warning">
        <AlertTriangle size={20} />

        <div>
          <strong>Lưu ý nghiên cứu</strong>

          <p>
            Không có kết quả đạt ý nghĩa thống kê
            sau FDR không đồng nghĩa với không có
            biến đổi khí hậu. Hiện có{" "}
            {summary?.requires_statistical_review ??
              "—"}{" "}
            trường hợp cần xem xét thêm các giả định
            thống kê.
          </p>
        </div>
      </div>

      <nav className="trend-tabs">
        {TABS.map(({ id, name, icon: Icon }) => (
          <button
            key={id}
            className={tab === id ? "active" : ""}
            onClick={() => setTab(id)}
          >
            <Icon size={17} />
            {name}
          </button>
        ))}
      </nav>

      {[
        "monthly",
        "annual",
        "seasonal",
        "analysis",
        "quality",
      ].includes(tab) && (
        <section className="trend-filters">
          {tab !== "quality" && (
            <label>
              Chỉ tiêu nghiên cứu

              <select
                value={indicator}
                onChange={(event) =>
                  setIndicator(event.target.value)
                }
              >
                {Object.entries(INDICATORS).map(
                  ([key, item]) => (
                    <option key={key} value={key}>
                      {item.name}
                    </option>
                  )
                )}
              </select>
            </label>
          )}

          {tab !== "analysis" && (
            <>
              <label>
                Từ năm

                <select
                  value={startYear}
                  onChange={(event) => {
                    const year = Number(
                      event.target.value
                    );

                    setStartYear(year);

                    if (year > endYear) {
                      setEndYear(year);
                    }
                  }}
                >
                  {YEARS.map((year) => (
                    <option key={year}>
                      {year}
                    </option>
                  ))}
                </select>
              </label>

              <label>
                Đến năm

                <select
                  value={endYear}
                  onChange={(event) =>
                    setEndYear(
                      Number(event.target.value)
                    )
                  }
                >
                  {YEARS.filter(
                    (year) => year >= startYear
                  ).map((year) => (
                    <option key={year}>
                      {year}
                    </option>
                  ))}
                </select>
              </label>
            </>
          )}

          {tab === "analysis" && (
            <>
              <label>
                Nhóm kiểm định

                <select
                  value={periodType}
                  onChange={(event) =>
                    setPeriodType(event.target.value)
                  }
                >
                  <option value="">
                    Tất cả
                  </option>

                  {Object.entries(PERIOD_LABELS).map(
                    ([key, name]) => (
                      <option key={key} value={key}>
                        {name}
                      </option>
                    )
                  )}
                </select>
              </label>

              <label className="trend-checkbox">
                <input
                  type="checkbox"
                  checked={significantOnly}
                  onChange={(event) =>
                    setSignificantOnly(
                      event.target.checked
                    )
                  }
                />
                Chỉ hiện kết quả có ý nghĩa sau FDR
              </label>
            </>
          )}
        </section>
      )}

      {loading ? (
        <div className="trend-loading">
          <RefreshCw size={28} />
          Đang tải dữ liệu nghiên cứu...
        </div>
      ) : (
        <>
          {tab === "monthly" && (
            <section className="trend-panel">
              <h2>
                Chuỗi {config.name.toLowerCase()} theo
                tháng
              </h2>

              <p className="trend-muted">
                {startYear}–{endYear} ·{" "}
                {
                  records.filter((row) =>
                    isValid(row.valid)
                  ).length
                }
                /{records.length} tháng hợp lệ
              </p>

              <div className="trend-chart">
                <ResponsiveContainer
                  width="100%"
                  height="100%"
                >
                  {indicator === "rainfall" ? (
                    <BarChart data={records}>
                      <CartesianGrid
                        strokeDasharray="3 3"
                      />
                      <XAxis
                        dataKey="period"
                        minTickGap={30}
                      />
                      <YAxis />
                      <Tooltip />
                      <Legend />

                      <Bar
                        dataKey="value"
                        name="Lượng mưa hợp lệ (mm)"
                        fill={config.color}
                      />
                    </BarChart>
                  ) : (
                    <LineChart data={records}>
                      <CartesianGrid
                        strokeDasharray="3 3"
                      />

                      <XAxis
                        dataKey="period"
                        minTickGap={30}
                      />

                      <YAxis
                        domain={
                          indicator === "tvdi"
                            ? [0, 1]
                            : ["auto", "auto"]
                        }
                      />

                      <Tooltip />
                      <Legend />

                      <Line
                        type="linear"
                        dataKey="value"
                        name={`${config.name} (${config.unit})`}
                        stroke={config.color}
                        strokeWidth={2}
                        dot={false}
                        connectNulls={false}
                      />
                    </LineChart>
                  )}
                </ResponsiveContainer>
              </div>

              <div className="trend-table-wrap">
                <table className="trend-table">
                  <thead>
                    <tr>
                      <th>Thời gian</th>
                      <th>Giá trị quan sát</th>
                      <th>Giá trị phân tích</th>
                      <th>Chất lượng</th>
                    </tr>
                  </thead>

                  <tbody>
                    {records.map((row) => (
                      <tr key={row.period}>
                        <td>{row.period}</td>

                        <td>
                          {formatNumber(
                            row.raw_value
                          )}
                        </td>

                        <td>
                          {formatNumber(row.value)}
                        </td>

                        <td>
                          <Status
                            value={
                              isValid(row.valid)
                                ? "SUCCESS"
                                : row.tvdi_status ||
                                  row.ndvi_status ||
                                  row.lst_status ||
                                  "INCOMPLETE"
                            }
                          />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}

          {tab === "annual" && (
            <section className="trend-panel">
              <h2>
                Thống kê và xu hướng năm –{" "}
                {config.name}
              </h2>

              <p className="trend-muted">
                Đường Sen's Slope được tính cho toàn
                giai đoạn 2010–2025.
              </p>

              <div className="trend-chart">
                <ResponsiveContainer
                  width="100%"
                  height="100%"
                >
                  <LineChart data={annualChartData}>
                    <CartesianGrid
                      strokeDasharray="3 3"
                    />

                    <XAxis dataKey="year" />
                    <YAxis />
                    <Tooltip />
                    <Legend />

                    <Line
                      dataKey="analysis_value"
                      name="Năm đủ dữ liệu"
                      stroke={config.color}
                      strokeWidth={2}
                      connectNulls={false}
                    />

                    <Line
                      dataKey="incomplete_value"
                      name="Thống kê chưa đầy đủ"
                      stroke="#94a3b8"
                      strokeWidth={0}
                      dot={{ r: 4 }}
                      connectNulls={false}
                    />

                    <Line
                      dataKey="sen_line"
                      name="Sen's Slope"
                      stroke="#dc2626"
                      strokeDasharray="6 4"
                      dot={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>

              {annualTrend && (
                <div className="trend-metric-grid">
                  <div>
                    <span>Số năm hợp lệ</span>
                    <strong>
                      {annualTrend.observation_count}
                      /16
                    </strong>
                  </div>

                  <div>
                    <span>Sen's Slope / năm</span>
                    <strong>
                      {formatNumber(
                        annualTrend.sen_slope,
                        6
                      )}
                    </strong>
                  </div>

                  <div>
                    <span>P-value</span>
                    <strong>
                      {formatNumber(
                        annualTrend.p_value,
                        5
                      )}
                    </strong>
                  </div>

                  <div>
                    <span>P-value FDR</span>
                    <strong>
                      {formatNumber(
                        annualTrend.p_value_fdr,
                        5
                      )}
                    </strong>
                  </div>
                </div>
              )}

              {annualTrend && (
                <p className="trend-muted">
                  {getLabel(annualTrend.trend_fdr)}
                  {" · "}
                  {getLabel(
                    annualTrend.interpretation_status
                  )}
                </p>
              )}

              <div className="trend-table-wrap">
                <table className="trend-table">
                  <thead>
                    <tr>
                      <th>Năm</th>
                      <th>Tháng hợp lệ</th>
                      <th>Giá trị quan sát</th>
                      <th>Giá trị phân tích</th>
                      <th>Trạng thái</th>
                    </tr>
                  </thead>

                  <tbody>
                    {records.map((row) => (
                      <tr key={row.year}>
                        <td>{row.year}</td>

                        <td>
                          {row.valid_month_count}/
                          {row.expected_month_count}
                        </td>

                        <td>
                          {formatNumber(
                            row.observed_value
                          )}
                        </td>

                        <td>
                          {formatNumber(
                            row.analysis_value
                          )}
                        </td>

                        <td>
                          <Status value={row.status} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}

          {tab === "seasonal" && (
            <section className="trend-panel">
              <h2>
                So sánh mùa khô và mùa mưa –{" "}
                {config.name}
              </h2>

              <p className="trend-muted">
                Mùa khô: tháng 1–8. Mùa mưa: tháng
                9–12. Phân mùa sơ bộ.
              </p>

              <div className="trend-chart">
                <ResponsiveContainer
                  width="100%"
                  height="100%"
                >
                  <LineChart data={seasonalChartData}>
                    <CartesianGrid
                      strokeDasharray="3 3"
                    />

                    <XAxis dataKey="year" />
                    <YAxis />
                    <Tooltip />
                    <Legend />

                    <Line
                      dataKey="dry"
                      name="Mùa khô"
                      stroke="#ea580c"
                      strokeWidth={2}
                      connectNulls={false}
                    />

                    <Line
                      dataKey="rainy"
                      name="Mùa mưa"
                      stroke="#2563eb"
                      strokeWidth={2}
                      connectNulls={false}
                    />

                    <Line
                      dataKey="dry_partial"
                      name="Mùa khô chưa đầy đủ"
                      stroke="#fdba74"
                      strokeWidth={0}
                      dot={{ r: 4 }}
                    />

                    <Line
                      dataKey="rainy_partial"
                      name="Mùa mưa chưa đầy đủ"
                      stroke="#93c5fd"
                      strokeWidth={0}
                      dot={{ r: 4 }}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>

              <div className="trend-table-wrap">
                <table className="trend-table">
                  <thead>
                    <tr>
                      <th>Năm</th>
                      <th>Mùa</th>
                      <th>Tháng hợp lệ</th>
                      <th>Giá trị quan sát</th>
                      <th>Giá trị phân tích</th>
                      <th>Trạng thái</th>
                    </tr>
                  </thead>

                  <tbody>
                    {records.map((row) => (
                      <tr
                        key={`${row.year}-${row.season}`}
                      >
                        <td>{row.year}</td>

                        <td>
                          {row.season === "DRY"
                            ? "Mùa khô"
                            : "Mùa mưa"}
                        </td>

                        <td>
                          {row.valid_month_count}/
                          {row.expected_month_count}
                        </td>

                        <td>
                          {formatNumber(
                            row.observed_value
                          )}
                        </td>

                        <td>
                          {formatNumber(
                            row.analysis_value
                          )}
                        </td>

                        <td>
                          <Status value={row.status} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}

          {tab === "analysis" && (
            <section className="trend-panel">
              <h2>
                Mann–Kendall và Sen's Slope
              </h2>

              <p className="trend-muted">
                Kết quả toàn giai đoạn 2010–2025.
                Hiệu chỉnh Benjamini–Hochberg FDR,
                α = 0,05.
              </p>

              <div className="trend-metric-grid">
                <div>
                  <span>Trước FDR</span>
                  <strong>
                    {summary?.original_significant ??
                      "—"}
                  </strong>
                </div>

                <div>
                  <span>Sau FDR</span>
                  <strong>
                    {summary?.fdr_significant ?? "—"}
                  </strong>
                </div>

                <div>
                  <span>Chưa kiểm định</span>
                  <strong>
                    {summary?.not_evaluated_trends ??
                      "—"}
                  </strong>
                </div>

                <div>
                  <span>Cần xem xét</span>
                  <strong>
                    {summary?.requires_statistical_review ??
                      "—"}
                  </strong>
                </div>
              </div>

              {records.length === 0 ? (
                <div className="trend-empty">
                  Không có kết quả phù hợp với bộ
                  lọc hiện tại.
                </div>
              ) : (
                <div className="trend-table-wrap">
                  <table className="trend-table">
                    <thead>
                      <tr>
                        <th>Nhóm</th>
                        <th>Thời kỳ</th>
                        <th>Quan sát</th>
                        <th>Kendall Tau</th>
                        <th>Sen's Slope</th>
                        <th>P-value</th>
                        <th>P-FDR</th>
                        <th>Tự tương quan</th>
                        <th>Kết luận</th>
                        <th>Cảnh báo</th>
                      </tr>
                    </thead>

                    <tbody>
                      {records.map((row, index) => (
                        <tr key={index}>
                          <td>
                            {PERIOD_LABELS[
                              row.period_type
                            ]}
                          </td>

                          <td>
                            {getPeriodName(
                              row.period_name
                            )}
                          </td>

                          <td>
                            {row.observation_count}
                          </td>

                          <td>
                            {formatNumber(
                              row.kendall_tau
                            )}
                          </td>

                          <td>
                            {formatNumber(
                              row.sen_slope,
                              6
                            )}
                          </td>

                          <td>
                            {formatNumber(
                              row.p_value,
                              5
                            )}
                          </td>

                          <td>
                            {formatNumber(
                              row.p_value_fdr,
                              5
                            )}
                          </td>

                          <td>
                            {formatNumber(
                              row.lag1_autocorrelation
                            )}
                          </td>

                          <td>
                            {getLabel(row.trend_fdr)}
                          </td>

                          <td>
                            <Status
                              value={
                                row.interpretation_status
                              }
                            />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          )}

          {tab === "quality" && (
            <section className="trend-panel">
              <h2>Ma trận chất lượng dữ liệu</h2>

              <div className="trend-quality-legend">
                <span>
                  <i className="quality-valid" />
                  Hợp lệ
                </span>

                <span>
                  <i className="quality-invalid" />
                  Không đạt điều kiện
                </span>
              </div>

              {["ndvi", "lst", "tvdi"].map(
                (key) => (
                  <div
                    className="trend-heatmap-block"
                    key={key}
                  >
                    <h3>{INDICATORS[key].name}</h3>

                    <div className="trend-heatmap-scroll">
                      <div className="trend-heatmap">
                        <div>Năm</div>

                        {Array.from(
                          { length: 12 },
                          (_, index) => (
                            <div key={index}>
                              T{index + 1}
                            </div>
                          )
                        )}

                        {YEARS.filter(
                          (year) =>
                            year >= startYear &&
                            year <= endYear
                        ).map((year) => (
                          <div
                            className="trend-heatmap-row"
                            key={year}
                          >
                            <div>{year}</div>

                            {Array.from(
                              { length: 12 },
                              (_, index) => {
                                const month = index + 1;

                                const row = records.find(
                                  (item) =>
                                    item.year === year &&
                                    item.month === month
                                );

                                const valid = isValid(
                                  row?.[`${key}_valid`]
                                );

                                const coverage =
                                  row?.[
                                    `${key}_coverage_percent`
                                  ];

                                return (
                                  <div
                                    key={month}
                                    className={
                                      valid
                                        ? "quality-valid"
                                        : "quality-invalid"
                                    }
                                    title={`${year}-${month}: ${
                                      valid
                                        ? "Hợp lệ"
                                        : "Không hợp lệ"
                                    }; độ bao phủ: ${formatNumber(
                                      coverage,
                                      1
                                    )}%`}
                                  >
                                    {valid ? "✓" : "—"}
                                  </div>
                                );
                              }
                            )}
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                )
              )}
            </section>
          )}

          {tab === "charts" && (
            <section className="trend-panel">
              <h2>
                Thư viện biểu đồ nghiên cứu (
                {records.length})
              </h2>

              <p className="trend-muted">
                Biểu đồ xuất từ dữ liệu thực tế,
                độ phân giải 300 DPI.
              </p>

              <div className="trend-image-grid">
                {records.map((chart) => (
                  <ChartImage
                    key={chart.filename}
                    chart={chart}
                    onError={setError}
                  />
                ))}
              </div>
            </section>
          )}

          {tab === "methodology" && methodology && (
            <section className="trend-panel">
              <h2>Phương pháp nghiên cứu</h2>

              <div className="trend-method-grid">
                <article>
                  <h3>Phạm vi nghiên cứu</h3>
                  <p>
                    Thời gian:{" "}
                    {methodology.study_period}
                  </p>
                  <p>
                    Khu vực: {methodology.aoi}
                  </p>
                  <p>
                    Độ phân giải thời gian: theo
                    tháng.
                  </p>
                </article>

                <article>
                  <h3>Nguồn dữ liệu</h3>

                  {Object.values(
                    methodology.indicators || {}
                  ).map((item) => (
                    <p key={item.name}>
                      {item.name}: {item.source}
                    </p>
                  ))}
                </article>

                <article>
                  <h3>Kiểm soát chất lượng</h3>
                  <p>
                    Độ bao phủ tối thiểu:{" "}
                    {
                      methodology.quality_control
                        ?.minimum_coverage_percent
                    }
                    %
                  </p>
                  <p>
                    Số quan sát tối thiểu:{" "}
                    {
                      methodology.quality_control
                        ?.minimum_observations
                    }
                  </p>
                  <p>
                    Không nội suy dữ liệu thiếu.
                  </p>
                </article>

                <article>
                  <h3>Phương pháp TVDI</h3>
                  <p>
                    Cấu hình:{" "}
                    {methodology.tvdi?.configuration_id}
                  </p>
                  <p>
                    Số nhóm NDVI:{" "}
                    {methodology.tvdi?.ndvi_bins}
                  </p>
                  <p>
                    Cạnh ẩm P5, cạnh khô P95.
                  </p>
                  <p>
                    Độ phân giải:{" "}
                    {formatNumber(
                      methodology.tvdi?.native_scale_m,
                      2
                    )}{" "}
                    m
                  </p>
                </article>

                <article>
                  <h3>Phân tích xu hướng</h3>
                  <p>Mann–Kendall</p>
                  <p>Seasonal Mann–Kendall</p>
                  <p>Sen's Slope</p>
                  <p>Benjamini–Hochberg FDR</p>
                  <p>Mức ý nghĩa: 0,05</p>
                </article>

                <article>
                  <h3>Hạn chế nghiên cứu</h3>

                  {(methodology.limitations || []).map(
                    (item, index) => (
                      <p key={index}>• {item}</p>
                    )
                  )}
                </article>
              </div>
            </section>
          )}
        </>
      )}

      <footer className="trend-footer">
        WebGIS Quảng Trị · Phân tích xu hướng
        2010–2025 · ERA5-Land, CHIRPS và MODIS
      </footer>
    </main>
  );
}
