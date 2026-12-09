
import { useState } from "react";

import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";

import {
  CloudRain,
  Leaf,
  Thermometer,
  Droplets,
  Database,
  Search,
} from "lucide-react";

import api from "../services/api";

import "./ResearchAnalysis.css";

const YEARS = Array.from(
  { length: 16 },
  (_, index) => 2010 + index
);

const MONTHS = Array.from(
  { length: 12 },
  (_, index) => index + 1
);

function formatNumber(value, digits = 2) {
  if (value === null || value === undefined) {
    return "Không có dữ liệu";
  }

  return Number(value).toLocaleString("vi-VN", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

function MetricCard({
  icon: Icon,
  title,
  value,
  unit,
  source,
  count,
  color,
}) {
  return (
    <div className="research-metric">
      <div
        className="research-metric-icon"
        style={{ color }}
      >
        <Icon size={26} />
      </div>

      <h3>{title}</h3>

      <div className="research-metric-value">
        {value} <small>{unit}</small>
      </div>

      <p>Nguồn: {source}</p>
      <p>Số lượng ảnh: {count ?? "—"}</p>
    </div>
  );
}

export default function ResearchAnalysis() {
  const [year, setYear] = useState(2025);
  const [month, setMonth] = useState(6);

  const [summary, setSummary] = useState(null);
  const [rainfall, setRainfall] = useState([]);
  const [sources, setSources] = useState([]);

  const [resultPeriod, setResultPeriod] =
    useState(null);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleAnalysis() {
    setLoading(true);
    setError("");
    setSummary(null);
    setRainfall([]);
    setResultPeriod(null);

    const selectedYear = Number(year);
    const selectedMonth = Number(month);

    const monthText = String(
      selectedMonth
    ).padStart(2, "0");

    const lastDay = new Date(
      selectedYear,
      selectedMonth,
      0
    ).getDate();

    const params = {
      start_date:
        `${selectedYear}-${monthText}-01`,
      end_date:
        `${selectedYear}-${monthText}-${lastDay}`,
    };

    try {
      const [summaryResponse, sourceResponse] =
        await Promise.all([
          api.get("/api/research/summary", {
            params,
            timeout: 300000,
          }),

          api.get("/api/research/sources"),
        ]);

      setSummary(summaryResponse.data);
      setSources(sourceResponse.data.sources || []);

      setResultPeriod({
        year: selectedYear,
        month: selectedMonth,
      });

      const monthlyResponse = await api.get(
        "/api/research/chirps/monthly",
        {
          params: { year: selectedYear },
          timeout: 300000,
        }
      );

      const chartData = (
        monthlyResponse.data.data || []
      ).map((item) => ({
        month: `T${item.month}`,
        rainfall: item.total_rainfall_mm,
        status: item.status,
      }));

      setRainfall(chartData);

    } catch (err) {
      setError(
        err.message ||
        "Không thể truy vấn dữ liệu."
      );
    } finally {
      setLoading(false);
    }
  }

  const data = summary?.data;

  return (
    <div className="research-page">

      <section className="research-header">
        <h1>Phân tích dữ liệu nghiên cứu</h1>

        <p>
          Khai thác dữ liệu viễn thám và khí hậu
          giai đoạn 2010–2025 thông qua
          Google Earth Engine.
        </p>

        <span>
          Phạm vi: Quảng Trị trước sáp nhập 2025
        </span>
      </section>

      <section className="research-panel">

        <h2>Thiết lập thời gian phân tích</h2>

        <div className="research-filters">

          <label>
            Năm nghiên cứu

            <select
              value={year}
              disabled={loading}
              onChange={(event) =>
                setYear(Number(event.target.value))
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
            Tháng nghiên cứu

            <select
              value={month}
              disabled={loading}
              onChange={(event) =>
                setMonth(Number(event.target.value))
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
            type="button"
            onClick={handleAnalysis}
            disabled={loading}
          >
            <Search size={18} />

            {loading
              ? "Đang xử lý..."
              : "Phân tích dữ liệu"}
          </button>

        </div>

      </section>

      {loading && (
        <div className="research-loading">
          Đang truy vấn Google Earth Engine.
          Vui lòng chờ hệ thống xử lý dữ liệu.
        </div>
      )}

      {error && (
        <div className="research-error">
          {error}
        </div>
      )}

      {data && (
        <>

          <h2 className="research-section-title">
            Kết quả tháng {resultPeriod?.month}/
            {resultPeriod?.year}
          </h2>

          {summary.status !== "SUCCESS" && (
            <div className="research-warning">
              Một số nguồn dữ liệu chưa đầy đủ.
              Cần kiểm tra trước khi sử dụng kết quả.
            </div>
          )}

          <div className="research-metrics">

            <MetricCard
              icon={CloudRain}
              title="Tổng lượng mưa"
              value={formatNumber(
                data.rainfall?.total_rainfall_mm
              )}
              unit="mm"
              source="CHIRPS"
              count={data.rainfall?.image_count}
              color="#2563eb"
            />

            <MetricCard
              icon={Leaf}
              title="NDVI trung bình"
              value={formatNumber(
                data.ndvi?.mean,
                4
              )}
              unit=""
              source="MODIS MOD13Q1"
              count={data.ndvi?.image_count}
              color="#16a34a"
            />

            <MetricCard
              icon={Thermometer}
              title="Nhiệt độ bề mặt"
              value={formatNumber(
                data.lst?.mean
              )}
              unit="°C"
              source="MODIS MOD11A2"
              count={data.lst?.image_count}
              color="#ea580c"
            />

            <MetricCard
              icon={Droplets}
              title="Độ ẩm đất"
              value={formatNumber(
                data.soil_moisture?.mean_percent
              )}
              unit="%"
              source="ERA5-Land"
              count={
                data.soil_moisture?.image_count
              }
              color="#0891b2"
            />

          </div>

          <section className="research-panel">

            <h2>Thống kê chi tiết</h2>

            <div className="research-table-wrap">
              <table className="research-table">

                <thead>
                  <tr>
                    <th>Chỉ tiêu</th>
                    <th>Giá trị</th>
                    <th>Đơn vị</th>
                  </tr>
                </thead>

                <tbody>

                  <tr>
                    <td>Lượng mưa trung bình ngày</td>
                    <td>
                      {formatNumber(
                        data.rainfall
                          ?.average_daily_rainfall_mm
                      )}
                    </td>
                    <td>mm/ngày</td>
                  </tr>

                  <tr>
                    <td>NDVI nhỏ nhất</td>
                    <td>
                      {formatNumber(data.ndvi?.min, 4)}
                    </td>
                    <td>Không thứ nguyên</td>
                  </tr>

                  <tr>
                    <td>NDVI lớn nhất</td>
                    <td>
                      {formatNumber(data.ndvi?.max, 4)}
                    </td>
                    <td>Không thứ nguyên</td>
                  </tr>

                  <tr>
                    <td>Độ lệch chuẩn NDVI</td>
                    <td>
                      {formatNumber(
                        data.ndvi?.std_dev, 4
                      )}
                    </td>
                    <td>Không thứ nguyên</td>
                  </tr>

                  <tr>
                    <td>LST nhỏ nhất</td>
                    <td>
                      {formatNumber(data.lst?.min)}
                    </td>
                    <td>°C</td>
                  </tr>

                  <tr>
                    <td>LST lớn nhất</td>
                    <td>
                      {formatNumber(data.lst?.max)}
                    </td>
                    <td>°C</td>
                  </tr>

                  <tr>
                    <td>Độ lệch chuẩn LST</td>
                    <td>
                      {formatNumber(data.lst?.std_dev)}
                    </td>
                    <td>°C</td>
                  </tr>

                  <tr>
                    <td>Độ ẩm đất tầng 0–7 cm</td>
                    <td>
                      {formatNumber(
                        data.soil_moisture?.mean, 4
                      )}
                    </td>
                    <td>m³/m³</td>
                  </tr>

                </tbody>

              </table>
            </div>

          </section>

        </>
      )}

      {rainfall.length > 0 && (

        <section className="research-panel">

          <h2>
            Biểu đồ lượng mưa năm
            {" "}{resultPeriod?.year}
          </h2>

          <p>
            Tổng lượng mưa từng tháng
            từ nguồn CHIRPS (mm).
          </p>

          {rainfall.some(
            (item) => item.status !== "SUCCESS"
          ) && (
            <div className="research-warning">
              Chuỗi lượng mưa có tháng thiếu dữ liệu.
            </div>
          )}

          <ResponsiveContainer
            width="100%"
            height={340}
          >

            <BarChart data={rainfall}>

              <CartesianGrid
                strokeDasharray="3 3"
              />

              <XAxis dataKey="month" />

              <YAxis unit=" mm" />

              <Tooltip
                formatter={(value) => [
                  `${formatNumber(value)} mm`,
                  "Lượng mưa",
                ]}
              />

              <Bar
                dataKey="rainfall"
                name="Lượng mưa"
                fill="#2563eb"
                radius={[5, 5, 0, 0]}
              />

            </BarChart>

          </ResponsiveContainer>

        </section>

      )}

      {sources.length > 0 && (

        <section className="research-panel">

          <h2>
            <Database size={21} />
            {" "}Nguồn dữ liệu nghiên cứu
          </h2>

          <div className="research-table-wrap">

            <table className="research-table">

              <thead>
                <tr>
                  <th>Nguồn dữ liệu</th>
                  <th>Chỉ số</th>
                  <th>Độ phân giải</th>
                  <th>Thời gian nghiên cứu</th>
                </tr>
              </thead>

              <tbody>

                {sources.map((source) => (

                  <tr key={source.id}>

                    <td>{source.name}</td>
                    <td>{source.indicator}</td>
                    <td>{source.scale_m} m</td>

                    <td>
                      {source.start_year}–
                      {source.end_year}
                    </td>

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
