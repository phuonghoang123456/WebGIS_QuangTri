import LocalBoundary from "../components/LocalBoundary";

import { useEffect, useState } from "react";

import {
  MapContainer,
  TileLayer,
} from "react-leaflet";

import {
  ResponsiveContainer,
  ScatterChart,
  Scatter,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  BarChart,
  Bar,
  Cell,
} from "recharts";

import {
  Download,
  RefreshCw,
  AlertTriangle,
  Microscope,
} from "lucide-react";

import api from "../services/api";

import "leaflet/dist/leaflet.css";
import "./TVDIResearch.css";


const API = "/api/research/tvdi";
const YEARS = Array.from(
  { length: 16 },
  (_, i) => 2025 - i
);

const MONTHS = Array.from(
  { length: 12 },
  (_, i) => i + 1
);

const STATUS_LABELS = {
  SUCCESS: "Thành công",
  LOW_COVERAGE: "Độ bao phủ thấp",
  FIT_WARNING: "Cảnh báo hồi quy",
  INSUFFICIENT_SAMPLES: "Không đủ mẫu",
  INSUFFICIENT_BINS: "Không đủ nhóm NDVI",
  INVALID_EDGES: "Cạnh hồi quy không hợp lệ",
  NO_VALID_PIXELS: "Không có điểm ảnh hợp lệ",
};

const COLORS = [
  "#15803d",
  "#84cc16",
  "#eab308",
  "#f97316",
  "#dc2626",
];

function formatNumber(value, digits = 2) {
  if (
    value === null ||
    value === undefined ||
    !Number.isFinite(Number(value))
  ) {
    return "—";
  }

  return Number(value).toLocaleString(
    "vi-VN",
    {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
    }
  );
}

function Metric({ label, value, unit }) {
  return (
    <div className="tvdi-metric">
      <span>{label}</span>

      <strong>
        {value}
        {unit && <small> {unit}</small>}
      </strong>
    </div>
  );
}

function EdgeCard({ title, edge, color }) {
  if (!edge) return null;

  const sign = edge.slope >= 0 ? "+" : "−";

  return (
    <div
      className="tvdi-edge"
      style={{ borderLeftColor: color }}
    >
      <h3>{title}</h3>

      <div className="tvdi-equation">
        LST = {formatNumber(edge.intercept, 4)}
        {" "}{sign}{" "}
        {formatNumber(Math.abs(edge.slope), 4)}
        × NDVI
      </div>

      <div className="tvdi-edge-grid">
        <Metric
          label="R²"
          value={formatNumber(edge.r2, 4)}
        />

        <Metric
          label="RMSE"
          value={formatNumber(edge.rmse, 4)}
          unit="°C"
        />

        <Metric
          label="MAE"
          value={formatNumber(edge.mae, 4)}
          unit="°C"
        />

        <Metric
          label="Số điểm hồi quy"
          value={edge.point_count ?? "—"}
        />
      </div>
    </div>
  );
}

export default function TVDIResearch() {
  const [year, setYear] = useState(2010);
  const [month, setMonth] = useState(7);

  const [config, setConfig] = useState(null);
  const [analysis, setAnalysis] = useState(null);
  const [scatter, setScatter] = useState(null);
  const [tiles, setTiles] = useState(null);
  const [evaluation, setEvaluation] = useState(null);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [metadataError, setMetadataError] = useState("");

  const [tab, setTab] = useState("analysis");

  useEffect(() => {
    async function loadMetadata() {
      try {
        const [configResponse, evaluationResponse] =
          await Promise.all([
            api.get(`${API}/config`),
            api.get(`${API}/evaluation`),
          ]);

        setConfig(
          configResponse.data.configuration
        );

        setEvaluation(
          evaluationResponse.data
        );
      } catch (err) {
        setMetadataError(
          err.response?.data?.message ||
          "Không tải được cấu hình và kết quả thực nghiệm."
        );
      }
    }

    loadMetadata();
  }, []);

  async function runAnalysis() {
    if (loading) return;

    setLoading(true);
    setError("");

    setAnalysis(null);
    setScatter(null);
    setTiles(null);

    const params = {
      year: Number(year),
      month: Number(month),
    };

    try {
      // Run analysis first to populate backend cache.
      const analysisResponse = await api.get(
        `${API}/analysis`,
        {
          params,
          timeout: 300000,
        }
      );

      setAnalysis(analysisResponse.data);

      const results = await Promise.allSettled([
        api.get(`${API}/scatter`, {
          params,
          timeout: 300000,
        }),

        api.get(`${API}/tiles`, {
          params,
          timeout: 300000,
        }),
      ]);

      if (results[0].status === "fulfilled") {
        setScatter(results[0].value.data);
      }

      if (results[1].status === "fulfilled") {
        setTiles(results[1].value.data);
      }

      if (results.some(
        (item) => item.status === "rejected"
      )) {
        setError(
          "Đã tải thống kê nhưng chưa tải được đầy đủ bản đồ hoặc biểu đồ."
        );
      }
    } catch (err) {
      setError(
        err.response?.data?.message ||
        "Không thể phân tích TVDI. Hãy kiểm tra Backend và kết nối GEE."
      );
    } finally {
      setLoading(false);
    }
  }

  async function downloadCSV(dataset) {
    try {
      const response = await api.get(
        `${API}/download`,
        {
          params: { dataset },
          responseType: "blob",
        }
      );

      const url = URL.createObjectURL(
        response.data
      );

      const link = document.createElement("a");

      link.href = url;
      link.download = `${dataset}.csv`;

      document.body.appendChild(link);
      link.click();
      link.remove();

      setTimeout(
        () => URL.revokeObjectURL(url),
        1000
      );
    } catch {
      setError("Không thể tải tệp CSV.");
    }
  }

  const spatial = analysis?.spatial_statistics;

  const regression =
    scatter?.regression ||
    analysis?.regression;

  const sampling = analysis?.sampling;

  const samples = scatter?.samples || [];

  const bins = (
    regression?.bins || []
  ).filter((item) => item.valid);

  const lines =
    regression?.regression_lines || [];

  const wetPoints = bins.map((item) => ({
    ndvi: item.ndvi_center,
    lst: item.wet_lst,
  }));

  const dryPoints = bins.map((item) => ({
    ndvi: item.ndvi_center,
    lst: item.dry_lst,
  }));

  const wetLine = lines.map((item) => ({
    ndvi: item.ndvi,
    lst: item.wet_lst,
  }));

  const dryLine = lines.map((item) => ({
    ndvi: item.ndvi,
    lst: item.dry_lst,
  }));

  const classes = spatial?.classes || [];

  const parameterRows =
    evaluation?.parameter_evaluation?.records || [];

  const resolutionRows =
    evaluation?.resolution_evaluation?.records || [];

  const warnings = [
    ...new Set([
      ...(analysis?.warnings || []),
      ...(tiles?.warnings || []),
    ]),
  ];

  return (
    <div className="tvdi-page">

      <header className="tvdi-header">
        <div>
          <h1>
            <Microscope size={28} />
            Phân tích TVDI chuyên sâu
          </h1>

          <p>
            Nghiên cứu khô hạn từ dữ liệu MODIS
            tại Quảng Trị giai đoạn 2010–2025
          </p>
        </div>

        <span className="tvdi-config-badge">
          {config?.configuration_id || "C05_S01"}
        </span>
      </header>

      <div className="tvdi-notice">
        Phạm vi nghiên cứu: Quảng Trị trước sáp nhập.
        Phương pháp TVDI đang ở mức đánh giá sơ bộ,
        chưa được kiểm chứng độc lập.
      </div>

      {metadataError && (
        <div className="tvdi-error">
          {metadataError}
        </div>
      )}

      <div className="tvdi-tabs">
        {[
          ["analysis", "Phân tích TVDI"],
          ["sensitivity", "Độ nhạy tham số"],
          ["resolution", "Độ phân giải"],
          ["method", "Phương pháp"],
        ].map(([id, label]) => (
          <button
            key={id}
            className={
              tab === id ? "active" : ""
            }
            onClick={() => setTab(id)}
          >
            {label}
          </button>
        ))}
      </div>

      {error && (
        <div className="tvdi-error">
          {error}
        </div>
      )}

      {tab === "analysis" && (
        <>
          <section className="tvdi-panel">
            <h2>Thời gian nghiên cứu</h2>

            <div className="tvdi-controls">
              <label>
                Năm
                <select
                  value={year}
                  disabled={loading}
                  onChange={(e) =>
                    setYear(Number(e.target.value))
                  }
                >
                  {YEARS.map((item) => (
                    <option key={item} value={item}>
                      {item}
                    </option>
                  ))}
                </select>
              </label>

              <label>
                Tháng
                <select
                  value={month}
                  disabled={loading}
                  onChange={(e) =>
                    setMonth(Number(e.target.value))
                  }
                >
                  {MONTHS.map((item) => (
                    <option key={item} value={item}>
                      Tháng {item}
                    </option>
                  ))}
                </select>
              </label>

              <button
                className="tvdi-primary"
                onClick={runAnalysis}
                disabled={loading}
              >
                <RefreshCw
                  size={17}
                  className={
                    loading ? "tvdi-spin" : ""
                  }
                />

                {loading
                  ? "Đang xử lý GEE..."
                  : "Phân tích TVDI"}
              </button>
            </div>
          </section>

          {loading && (
            <div className="tvdi-loading">
              Đang truy vấn và xử lý dữ liệu vệ tinh.
              Vui lòng chờ, không tải lại trang.
            </div>
          )}

          {!analysis && !loading && (
            <div className="tvdi-empty">
              Chọn năm, tháng và nhấn Phân tích TVDI.
            </div>
          )}

          {analysis && (
            <>
              <section className="tvdi-panel">
                <h2>
                  Kết quả tháng {analysis.period}
                </h2>

                <p>
                  Trạng thái:{" "}
                  <strong>
                    {STATUS_LABELS[analysis.status] ||
                      analysis.status}
                  </strong>
                </p>

                <div className="tvdi-metrics-grid">
                  <Metric
                    label="TVDI trung bình"
                    value={formatNumber(spatial?.mean, 4)}
                  />

                  <Metric
                    label="TVDI nhỏ nhất"
                    value={formatNumber(spatial?.min, 4)}
                  />

                  <Metric
                    label="TVDI lớn nhất"
                    value={formatNumber(spatial?.max, 4)}
                  />

                  <Metric
                    label="Bao phủ TVDI"
                    value={formatNumber(
                      spatial?.coverage_percent
                    )}
                    unit="%"
                  />

                  <Metric
                    label="Diện tích hợp lệ"
                    value={formatNumber(
                      spatial?.valid_area_km2
                    )}
                    unit="km²"
                  />

                  <Metric
                    label="Số mẫu NDVI–LST"
                    value={sampling?.sample_count ?? "—"}
                  />

                  <Metric
                    label="Độ phân giải"
                    value={formatNumber(sampling?.scale_m)}
                    unit="m"
                  />

                  <Metric
                    label="Diện tích hạn nghiêm trọng"
                    value={formatNumber(
                      classes.find(
                        (item) => item.id === 5
                      )?.area_km2
                    )}
                    unit="km²"
                  />
                </div>
              </section>

              {warnings.length > 0 && (
                <section className="tvdi-warning">
                  <h3>
                    <AlertTriangle size={18} />
                    Cảnh báo chất lượng dữ liệu
                  </h3>

                  {warnings.map((item, index) => (
                    <p key={index}>{item}</p>
                  ))}
                </section>
              )}

              <div className="tvdi-two-columns">
                <section className="tvdi-panel">
                  <h2>Bản đồ phân cấp khô hạn</h2>

                  <MapContainer
                    center={[16.75, 106.95]}
                    zoom={9}
                    scrollWheelZoom={false}
                    className="tvdi-map"
                  >
                    <TileLayer
                      url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
                      attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
                      maxZoom={19}
                      zIndex={1}
                    />
                    <LocalBoundary />

                    {tiles?.tile_url && (
                      <TileLayer
                        key={tiles.tile_url}
                        url={tiles.tile_url}
                        opacity={0.85}
                        zIndex={2}
                        attribution="Google Earth Engine / MODIS"
                      />
                    )}
                  </MapContainer>

                  {!tiles?.tile_url && (
                    <p className="tvdi-muted">
                      Không có lớp TVDI hợp lệ để hiển thị.
                    </p>
                  )}

                  <div className="tvdi-legend">
                    {[
                      "Rất ẩm: 0–0,2",
                      "Ẩm: 0,2–0,4",
                      "Bình thường: 0,4–0,6",
                      "Khô hạn: 0,6–0,8",
                      "Hạn nghiêm trọng: 0,8–1",
                    ].map((label, index) => (
                      <div key={label}>
                        <span
                          style={{
                            background: COLORS[index],
                          }}
                        />
                        {label}
                      </div>
                    ))}
                  </div>
                </section>

                <section className="tvdi-panel">
                  <h2>Phân tán NDVI–LST</h2>

                  {samples.length > 0 ? (
                    <ResponsiveContainer
                      width="100%"
                      height={400}
                    >
                      <ScatterChart
                        margin={{
                          top: 15,
                          right: 20,
                          bottom: 25,
                          left: 5,
                        }}
                      >
                        <CartesianGrid
                          strokeDasharray="3 3"
                        />

                        <XAxis
                          type="number"
                          dataKey="ndvi"
                          domain={[0, 1]}
                          name="NDVI"
                          label={{
                            value: "NDVI",
                            position: "insideBottom",
                            offset: -15,
                          }}
                        />

                        <YAxis
                          type="number"
                          dataKey="lst"
                          name="LST"
                          unit="°C"
                          domain={["auto", "auto"]}
                        />

                        <Tooltip
                          formatter={(value) =>
                            formatNumber(value, 4)
                          }
                        />

                        <Legend
                          verticalAlign="top"
                        />

                        <Scatter
                          name="Mẫu thực tế"
                          data={samples}
                          fill="#94a3b8"
                          fillOpacity={0.45}
                          isAnimationActive={false}
                        />

                        <Scatter
                          name="Điểm cạnh khô"
                          data={dryPoints}
                          fill="#dc2626"
                        />

                        <Scatter
                          name="Điểm cạnh ướt"
                          data={wetPoints}
                          fill="#2563eb"
                        />

                        <Scatter
                          name="Hồi quy cạnh khô"
                          data={dryLine}
                          fill="#dc2626"
                          line={{
                            stroke: "#dc2626",
                            strokeWidth: 2,
                          }}
                          shape={() => null}
                        />

                        <Scatter
                          name="Hồi quy cạnh ướt"
                          data={wetLine}
                          fill="#2563eb"
                          line={{
                            stroke: "#2563eb",
                            strokeWidth: 2,
                          }}
                          shape={() => null}
                        />
                      </ScatterChart>
                    </ResponsiveContainer>
                  ) : (
                    <div className="tvdi-empty">
                      Không có mẫu NDVI–LST.
                    </div>
                  )}
                </section>
              </div>

              {regression?.dry_edge &&
                regression?.wet_edge && (
                  <section className="tvdi-panel">
                    <h2>Kết quả hồi quy tuyến tính</h2>

                    <p>
                      Số nhóm NDVI hợp lệ:{" "}
                      {regression.valid_bin_count}/
                      {regression.bin_count}
                    </p>

                    <div className="tvdi-two-columns">
                      <EdgeCard
                        title="Cạnh khô"
                        edge={regression.dry_edge}
                        color="#dc2626"
                      />

                      <EdgeCard
                        title="Cạnh ướt"
                        edge={regression.wet_edge}
                        color="#2563eb"
                      />
                    </div>

                    <p className="tvdi-muted">
                      R², RMSE và MAE đánh giá mức độ
                      phù hợp của đường hồi quy,
                      không phải độ chính xác hạn hán
                      được kiểm chứng độc lập.
                    </p>
                  </section>
                )}

              {classes.length > 0 && (
                <section className="tvdi-panel">
                  <h2>
                    Diện tích theo cấp độ khô hạn
                  </h2>

                  <ResponsiveContainer
                    width="100%"
                    height={300}
                  >
                    <BarChart data={classes}>
                      <CartesianGrid
                        strokeDasharray="3 3"
                      />

                      <XAxis dataKey="name" />

                      <YAxis unit=" km²" />

                      <Tooltip
                        formatter={(value) => [
                          `${formatNumber(value)} km²`,
                          "Diện tích",
                        ]}
                      />

                      <Bar dataKey="area_km2">
                        {classes.map((item, index) => (
                          <Cell
                            key={item.id}
                            fill={
                              item.color ||
                              COLORS[index]
                            }
                          />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>

                  <div className="tvdi-table-wrapper">
                    <table className="tvdi-table">
                      <thead>
                        <tr>
                          <th>Cấp hạn</th>
                          <th>Diện tích (km²)</th>
                          <th>% vùng hợp lệ</th>
                          <th>% toàn vùng</th>
                        </tr>
                      </thead>

                      <tbody>
                        {classes.map((item) => (
                          <tr key={item.id}>
                            <td>
                              <span
                                className="tvdi-color"
                                style={{
                                  background: item.color,
                                }}
                              />
                              {item.name}
                            </td>

                            <td>
                              {formatNumber(item.area_km2)}
                            </td>

                            <td>
                              {formatNumber(
                                item.percent_valid_area
                              )}%
                            </td>

                            <td>
                              {formatNumber(
                                item.percent_total_area
                              )}%
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </section>
              )}
            </>
          )}
        </>
      )}

      {tab === "sensitivity" && (
        <section className="tvdi-panel">
          <div className="tvdi-section-header">
            <h2>Đánh giá độ nhạy tham số</h2>

            <button
              className="tvdi-primary"
              onClick={() =>
                downloadCSV("sensitivity")
              }
            >
              <Download size={16} />
              Tải 48 lượt thực nghiệm
            </button>
          </div>

          <p>
            12 cấu hình tham số được đánh giá
            trên 4 tháng nghiên cứu.
          </p>

          <ResponsiveContainer
            width="100%"
            height={350}
          >
            <BarChart data={parameterRows}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="config_id" />
              <YAxis domain={[0, 1]} />
              <Tooltip />
              <Legend />

              <Bar
                dataKey="dry_r2"
                name="R² cạnh khô"
                fill="#dc2626"
              />

              <Bar
                dataKey="wet_r2"
                name="R² cạnh ướt"
                fill="#2563eb"
              />
            </BarChart>
          </ResponsiveContainer>

          <div className="tvdi-table-wrapper">
            <table className="tvdi-table">
              <thead>
                <tr>
                  <th>Mã</th>
                  <th>Số nhóm</th>
                  <th>Phân vị</th>
                  <th>Tháng hợp lệ</th>
                  <th>R² khô</th>
                  <th>R² ướt</th>
                  <th>RMSE khô</th>
                  <th>RMSE ướt</th>
                  <th>Mẫu hợp lệ (%)</th>
                  <th>Giới hạn (%)</th>
                </tr>
              </thead>

              <tbody>
                {parameterRows.map((row) => (
                  <tr
                    key={row.config_id}
                    className={
                      row.config_id === "C05"
                        ? "tvdi-selected-row"
                        : ""
                    }
                  >
                    <td>{row.config_id}</td>
                    <td>{row.bin_count}</td>

                    <td>
                      {row.wet_percentile}–
                      {row.dry_percentile}
                    </td>

                    <td>
                      {row.usable_periods}/
                      {row.tested_periods}
                    </td>

                    {[
                      "dry_r2",
                      "wet_r2",
                      "dry_rmse",
                      "wet_rmse",
                      "valid_sample_percent",
                      "clipped_percent",
                    ].map((key) => (
                      <td key={key}>
                        {formatNumber(row[key], 4)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <p className="tvdi-muted">
            C05 là cấu hình mặc định sơ bộ.
            Các chỉ số trung bình có thể được tính
            trên số tháng hợp lệ khác nhau.
          </p>
        </section>
      )}

      {tab === "resolution" && (
        <section className="tvdi-panel">
          <div className="tvdi-section-header">
            <h2>Độ nhạy độ phân giải không gian</h2>

            <button
              className="tvdi-primary"
              onClick={() =>
                downloadCSV("resolution")
              }
            >
              <Download size={16} />
              Tải 16 lượt thực nghiệm
            </button>
          </div>

          <ResponsiveContainer
            width="100%"
            height={350}
          >
            <BarChart data={resolutionRows}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="config_id" />
              <YAxis />
              <Tooltip />

              <Bar
                dataKey="mean_samples"
                name="Số mẫu trung bình"
                fill="#15803d"
              />
            </BarChart>
          </ResponsiveContainer>

          <div className="tvdi-table-wrapper">
            <table className="tvdi-table">
              <thead>
                <tr>
                  <th>Mã</th>
                  <th>Độ phân giải (m)</th>
                  <th>Tháng hợp lệ</th>
                  <th>Số mẫu TB</th>
                  <th>R² khô</th>
                  <th>R² ướt</th>
                  <th>TVDI TB</th>
                  <th>Bao phủ (%)</th>
                  <th>Hạn nghiêm trọng (km²)</th>
                </tr>
              </thead>

              <tbody>
                {resolutionRows.map((row) => (
                  <tr
                    key={row.config_id}
                    className={
                      row.config_id === "S01"
                        ? "tvdi-selected-row"
                        : ""
                    }
                  >
                    <td>{row.config_id}</td>

                    <td>
                      {formatNumber(row.scale_m)}
                    </td>

                    <td>
                      {row.usable_periods}/
                      {row.tested_periods}
                    </td>

                    {[
                      "mean_samples",
                      "dry_r2",
                      "wet_r2",
                      "mean_tvdi",
                      "tvdi_coverage",
                      "severe_area_km2",
                    ].map((key) => (
                      <td key={key}>
                        {formatNumber(row[key], 4)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <p className="tvdi-muted">
            S01 giữ nguyên lưới MODIS LST gốc.
            R² cao hơn ở lưới thô không đồng nghĩa
            với độ chính xác TVDI cao hơn.
          </p>
        </section>
      )}

      {tab === "method" && (
        <section className="tvdi-panel">
          <h2>Phương pháp tính TVDI</h2>

          <div className="tvdi-formula">
            TVDI = (LST − LSTwet) /
            (LSTdry − LSTwet)
          </div>

          <p>
            LSTwet và LSTdry được xác định
            từ các đường hồi quy cạnh ướt và
            cạnh khô trong không gian NDVI–LST.
          </p>

          <div className="tvdi-table-wrapper">
            <table className="tvdi-table">
              <thead>
                <tr>
                  <th>Thông số</th>
                  <th>Giá trị</th>
                </tr>
              </thead>

              <tbody>
                {[
                  ["Cấu hình", config?.configuration_id],
                  ["Nguồn NDVI", config?.ndvi_dataset],
                  ["Nguồn LST", config?.lst_dataset],
                  ["Số nhóm NDVI", config?.bin_count],
                  ["Phân vị ướt", config?.wet_percentile],
                  ["Phân vị khô", config?.dry_percentile],
                  [
                    "Độ phân giải (m)",
                    config?.nominal_scale_m,
                  ],
                  [
                    "Số mẫu tối thiểu",
                    config?.minimum_samples,
                  ],
                  [
                    "Số mẫu mỗi nhóm",
                    config?.minimum_samples_per_bin,
                  ],
                  [
                    "Số nhóm hợp lệ tối thiểu",
                    config?.minimum_valid_bins,
                  ],
                  [
                    "Ngưỡng bao phủ (%)",
                    config?.minimum_joint_coverage_percent,
                  ],
                  [
                    "Ngưỡng hạn nghiêm trọng",
                    config?.severe_drought_threshold,
                  ],
                  [
                    "Trạng thái kiểm chứng",
                    config?.validation_status,
                  ],
                ].map(([label, value]) => (
                  <tr key={label}>
                    <td>{label}</td>
                    <td>{value ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}
