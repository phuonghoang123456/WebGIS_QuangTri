import { useEffect, useMemo, useRef, useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ArrowLeftRight, CheckCircle2, Download, ExternalLink, GitCompareArrows, Info, LoaderCircle, Sparkles, TrendingUp, Upload } from "lucide-react";
import api from "../services/api";
import { downloadCsv } from "../utils/csv";
import "./Comparison.css";
import ForecastPanel from "./ForecastPanel";

const COLORS = { a: "#087d76", b: "#c8731d", observed: "#087d76", model: "#6b5bc2" };
const INITIAL_PERIODS = { a: { start_date: "2020-01-01", end_date: "2020-12-31" }, b: { start_date: "2025-01-01", end_date: "2025-12-31" } };
const MONTHLY_OPTIONS = {
  temperature_c: { label: "Nhiệt độ không khí 2 m", unit: "°C" },
  rainfall_mm: { label: "Tổng lượng mưa trong phần tháng", unit: "mm" },
  rainfall_mm_day: { label: "Lượng mưa trung bình ngày", unit: "mm/ngày" },
};

function yesterday() {
  const value = new Date();
  value.setDate(value.getDate() - 1);
  return `${value.getFullYear()}-${String(value.getMonth() + 1).padStart(2, "0")}-${String(value.getDate()).padStart(2, "0")}`;
}

function finite(value) {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function number(value, digits = 3) {
  return finite(value) === null ? "—" : value.toLocaleString("vi-VN", { maximumFractionDigits: digits });
}

function dateLabel(value) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value || "")) return value || "—";
  return value.split("-").reverse().join("/");
}

function periodLabel(period) {
  return `${dateLabel(period?.start_date)} – ${dateLabel(period?.end_date)}`;
}

function monthLabel(row) {
  if (!row) return "Không có kỳ tương ứng";
  return `${String(row.month).padStart(2, "0")}/${row.year}`;
}

function httpsUrl(value) {
  try {
    const url = new URL(value);
    return url.protocol === "https:" ? url.href : null;
  } catch { return null; }
}

function isCancelled(error) {
  return error?.name === "CanceledError" || error?.message === "canceled" || error?.code === "ERR_CANCELED";
}

function NoticeList({ items, title = "Lưu ý khi diễn giải", variant = "warning" }) {
  if (!items?.length) return null;
  return (
    <aside className={`comparison-notice comparison-notice-${variant}`}>
      <strong><Info size={17} aria-hidden="true" />{title}</strong>
      <ul>{[...new Set(items)].map((item, i) => <li key={i}>{item}</li>)}</ul>
    </aside>
  );
}

function SourceLinks({ ids, sources }) {
  if (!ids?.length) return null;
  return <span className="comparison-citations">{ids.map((id) => {
    const source = sources.find((item) => item.id === id);
    return source ? <a key={id} href={`#source-${source.id}`} title={source.title}>[{source.id}]</a> : null;
  })}</span>;
}

function MonthlyTooltip({ active, payload, metric }) {
  if (!active || !payload?.length) return null;
  const row = payload[0].payload;
  return <div className="comparison-tooltip"><strong>Tháng thứ {row.position}</strong>
    {["a", "b"].map((id) => <div key={id}>
      <span style={{ color: COLORS[id] }}>Kỳ {id.toUpperCase()}: {monthLabel(row[`row_${id}`])}</span>
      <b>{number(row[id])} {MONTHLY_OPTIONS[metric].unit}</b>
      {row[`row_${id}`] && <small>{periodLabel(row[`row_${id}`])}</small>}
    </div>)}
  </div>;
}

function ObservationValidation({ comparison, revision, onValidated, registerController }) {
  const [file, setFile] = useState(null);
  const [fields, setFields] = useState({ source_title: "", source_url: "", station_name: "", latitude: "", longitude: "" });
  const [attested, setAttested] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [validation, setValidation] = useState(null);
  const [submittedFields, setSubmittedFields] = useState(null);
  const [formChanged, setFormChanged] = useState(false);
  const [metric, setMetric] = useState("temperature");
  const localRequest = useRef(0);

  function updateField(key, value) {
    localRequest.current += 1;
    setFields((old) => ({ ...old, [key]: value }));
    setFormChanged(true);
    setError("");
    setBusy(false);
  }

  useEffect(() => () => { localRequest.current += 1; }, []);

  async function submit(event) {
    event.preventDefault();
    if (busy || !file || !attested) return;
    if (!file.name.toLowerCase().endsWith(".csv") || file.size > 256 * 1024) {
      setError("Chọn tệp CSV UTF-8 không quá 256 KB.");
      return;
    }
    if (fields.source_url && !httpsUrl(fields.source_url)) {
      setError("Đường dẫn nguồn cần bắt đầu bằng https:// hoặc để trống.");
      return;
    }
    const requestNumber = ++localRequest.current;
    const currentRevision = revision.current;
    const controller = new AbortController();
    registerController("reference", controller);
    setError("");
    setBusy(true);
    const snapshot = { ...fields };
    const body = new FormData();
    body.append("file", file);
    Object.entries(fields).forEach(([key, value]) => body.append(key, value.trim()));
    body.append("attested", "true");
    try {
      const { data } = await api.post(`/api/comparison/${comparison.comparison_id}/reference`, body, { signal: controller.signal, timeout: 300000 });
      if (revision.current !== currentRevision || localRequest.current !== requestNumber) return;
      setValidation(data);
      setSubmittedFields(snapshot);
      setFormChanged(false);
      onValidated(data);
    } catch (err) {
      if (revision.current === currentRevision && localRequest.current === requestNumber && !isCancelled(err)) setError(err.message);
    } finally {
      if (revision.current === currentRevision && localRequest.current === requestNumber) setBusy(false);
    }
  }

  return (
    <section className="panel comparison-section" aria-labelledby="observation-title">
      <div className="comparison-section-heading"><div><span className="comparison-kicker">ĐỐI CHIẾU QUAN TRẮC</span><h2 id="observation-title">So sánh với số liệu tại trạm</h2></div><Upload size={22} aria-hidden="true" /></div>
      <p>Dùng số đo bạn có quyền sử dụng để đối chiếu với ERA5-Land tại ô lưới chứa trạm. Số liệu này giúp kiểm tra mức độ phù hợp tại vị trí trạm; không đại diện tự động cho toàn tỉnh.</p>
      <details className="comparison-details">
        <summary>Chuẩn bị CSV và nguồn quan trắc</summary>
        <p>Tệp UTF-8, tối đa 74 dòng dữ liệu, có các cột <code>month,temperature_c,rainfall_mm</code>. Cột <code>month</code> theo YYYY-MM; nhiệt độ là trung bình tháng (°C), lượng mưa là tổng tháng (mm). Dùng dấu chấm thập phân, để trống ô thiếu số liệu. Mỗi tháng chỉ một dòng.</p>
        <p>Chỉ đối chiếu các tháng nằm trọn trong kỳ A hoặc kỳ B. Nhập đúng tọa độ WGS84 của trạm trong khu vực nghiên cứu. Hệ thống không cung cấp sẵn số đo trạm.</p>
        <button className="btn btn-ghost" type="button" onClick={() => downloadCsv("mau_quan_trac_quang_tri.csv", [["month", "temperature_c", "rainfall_mm"]])}><Download size={16} />Tải mẫu CSV trống</button>
      </details>
      <form onSubmit={submit} className="comparison-reference-form">
        <fieldset disabled={busy}>
          <div className="comparison-input-grid">
            <label className="comparison-field comparison-wide">Tên nguồn / tài liệu quan trắc<input value={fields.source_title} onChange={(e) => updateField("source_title", e.target.value)} required maxLength={240} placeholder="Tên báo cáo, cơ quan cung cấp, năm công bố" /></label>
            <label className="comparison-field">Tên trạm<input value={fields.station_name} onChange={(e) => updateField("station_name", e.target.value)} required maxLength={120} /></label>
            <label className="comparison-field">Đường dẫn nguồn (nếu có)<input type="url" value={fields.source_url} onChange={(e) => updateField("source_url", e.target.value)} maxLength={1000} placeholder="https://..." /></label>
            <label className="comparison-field">Vĩ độ WGS84<input type="number" step="any" min={-90} max={90} value={fields.latitude} onChange={(e) => updateField("latitude", e.target.value)} required /></label>
            <label className="comparison-field">Kinh độ WGS84<input type="number" step="any" min={-180} max={180} value={fields.longitude} onChange={(e) => updateField("longitude", e.target.value)} required /></label>
            <label className="comparison-field comparison-wide">Tệp số liệu CSV<input type="file" accept=".csv,text/csv" onChange={(e) => { localRequest.current += 1; setFile(e.target.files?.[0] || null); setFormChanged(true); setError(""); }} required /></label>
          </div>
          <label className="comparison-checkbox"><input type="checkbox" checked={attested} onChange={(e) => setAttested(e.target.checked)} required /><span>Tôi xác nhận đây là số liệu quan trắc có nguồn và tôi có quyền sử dụng dữ liệu này.</span></label>
        </fieldset>
        {error && <div className="notice notice-error" role="alert">{error}</div>}
        <button type="submit" className="btn btn-primary" disabled={busy || !file || !attested}>{busy ? <LoaderCircle size={17} className="comparison-spin" /> : <Upload size={17} />}{busy ? "Đang trích xuất ERA5-Land tại trạm..." : "Đối chiếu số liệu"}</button>
      </form>
      {validation && <div className="comparison-validation-result">
        {formChanged && <div className="notice">Bạn đã thay đổi thông tin nhập. Kết quả bên dưới và nhận xét Gemini vẫn dùng lần đối chiếu thành công gần nhất; bấm “Đối chiếu số liệu” để cập nhật.</div>}
        <div className="comparison-result-note"><CheckCircle2 size={18} />Đã đối chiếu dữ liệu: {validation.source?.source_title || validation.source?.title || submittedFields?.source_title}</div>
        <p>{validation.spatial_method}</p>
        <NoticeList items={validation.warnings} />
        <div className="table-wrapper"><table className="data-table"><caption>Sai số ERA5-Land so với quan trắc</caption><thead><tr><th>Đại lượng</th><th>Số cặp tháng</th><th>MAE</th><th>RMSE</th><th>Độ lệch TB</th><th>Đơn vị</th></tr></thead><tbody>{(validation.metrics || []).map((item) => <tr key={item.key}><td>{item.label || (item.key.includes("temp") ? "Nhiệt độ 2 m" : "Lượng mưa")}</td><td>{item.n}</td><td>{number(item.mae)}</td><td>{number(item.rmse)}</td><td>{number(item.bias)}</td><td>{item.unit}</td></tr>)}</tbody></table></div>
        <p className="comparison-small">MAE: sai số tuyệt đối trung bình; RMSE: căn sai số bình phương trung bình; độ lệch TB = ERA5-Land − quan trắc. Ô “—” là chưa đủ dữ liệu, không phải sai số bằng 0.</p>
        <label className="comparison-field comparison-chart-select">Biểu đồ đối chiếu<select value={metric} onChange={(e) => setMetric(e.target.value)}><option value="temperature">Nhiệt độ 2 m (°C)</option><option value="rainfall">Lượng mưa (mm)</option></select></label>
        <div className="comparison-chart" role="img" aria-label={`Biểu đồ ${metric === "temperature" ? "nhiệt độ" : "lượng mưa"} quan trắc và ERA5-Land theo tháng`}>
          <ResponsiveContainer width="100%" height="100%"><LineChart data={validation.pairs || []} margin={{ top: 20, right: 20, bottom: 12, left: 10 }}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="month" tick={{ fontSize: 11 }} /><YAxis unit={metric === "temperature" ? "°C" : " mm"} width={70} /><Tooltip formatter={(value, name) => [number(value), name]} /><Legend />
            <Line name="Quan trắc" dataKey={`${metric}_observed`} stroke={COLORS.observed} strokeWidth={2.5} dot={{ r: 3 }} connectNulls={false} isAnimationActive={false} />
            <Line name="ERA5-Land tại trạm" dataKey={`${metric}_model`} stroke={COLORS.model} strokeWidth={2.5} strokeDasharray="6 4" dot={{ r: 3 }} connectNulls={false} isAnimationActive={false} />
          </LineChart></ResponsiveContainer>
        </div>
        <details className="comparison-details"><summary>Xem từng cặp số liệu đối chiếu</summary><div className="table-wrapper"><table className="data-table"><thead><tr><th>Tháng</th><th>Quan trắc (°C)</th><th>ERA5-Land (°C)</th><th>Quan trắc (mm)</th><th>ERA5-Land (mm)</th></tr></thead><tbody>{(validation.pairs || []).map((row) => <tr key={row.month}><td>{row.month}</td><td>{number(row.temperature_observed)}</td><td>{number(row.temperature_model)}</td><td>{number(row.rainfall_observed)}</td><td>{number(row.rainfall_model)}</td></tr>)}</tbody></table></div></details>
        <button className="btn btn-ghost" type="button" onClick={() => downloadCsv(`doi_chieu_quan_trac_${comparison.periods.a.start_date}.csv`, [
          ["source", validation.source?.source_title || validation.source?.title || submittedFields?.source_title], ["station", submittedFields?.station_name], ["latitude", submittedFields?.latitude], ["longitude", submittedFields?.longitude], ["source_url", submittedFields?.source_url], ["comparison_id", comparison.comparison_id],
          ["month", "temperature_observed_c", "temperature_era5_c", "rainfall_observed_mm", "rainfall_era5_mm"],
          ...(validation.pairs || []).map((row) => [row.month, row.temperature_observed, row.temperature_model, row.rainfall_observed, row.rainfall_model]),
          [], ["metric", "n", "mae", "rmse", "bias", "unit"], ...(validation.metrics || []).map((item) => [item.key, item.n, item.mae, item.rmse, item.bias, item.unit]),
        ])}><Download size={16} />Xuất CSV đối chiếu</button>
      </div>}
    </section>
  );
}

export default function Comparison() {
  const [view, setView] = useState("comparison");
  const [periods, setPeriods] = useState(INITIAL_PERIODS);
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [selectedMetric, setSelectedMetric] = useState("temperature_c");
  const [monthlyMetric, setMonthlyMetric] = useState("temperature_c");
  const [assessment, setAssessment] = useState(null);
  const [aiBusy, setAiBusy] = useState(false);
  const [aiError, setAiError] = useState("");
  const [validated, setValidated] = useState(false);
  const revision = useRef(0);
  const aiRevision = useRef(0);
  const controllers = useRef({});
  const maxDate = "2025-12-31";

  function registerController(key, controller) {
    controllers.current[key]?.abort();
    controllers.current[key] = controller;
  }

  useEffect(() => () => {
    revision.current += 1;
    Object.values(controllers.current).forEach((controller) => controller?.abort());
  }, []);

  function invalidate() {
    revision.current += 1;
    aiRevision.current += 1;
    Object.values(controllers.current).forEach((controller) => controller?.abort());
    setResult(null); setAssessment(null); setError(""); setAiError(""); setBusy(false); setAiBusy(false); setValidated(false);
  }

  function updatePeriod(key, field, value) {
    invalidate();
    setPeriods((old) => ({ ...old, [key]: { ...old[key], [field]: value } }));
  }

  const inputError = useMemo(() => {
    for (const [id, period] of Object.entries(periods)) {
      const { start_date: start, end_date: end } = period;
      if (!start || !end) return `Nhập đủ hai ngày cho kỳ ${id.toUpperCase()}.`;
      if (start > end) return `Ngày bắt đầu của kỳ ${id.toUpperCase()} phải trước hoặc bằng ngày kết thúc.`;
      if (start < "2010-01-01" || end > maxDate) return `Kỳ ${id.toUpperCase()} phải từ 01/01/2010 đến ${dateLabel(maxDate)}.`;
      if ((Date.parse(end) - Date.parse(start)) / 86400000 + 1 > 1098) return `Mỗi kỳ so sánh tối đa 3 năm (1.098 ngày).`;
    }
    return "";
  }, [periods, maxDate]);

  async function compare(event) {
    event.preventDefault();
    if (busy || inputError) return;
    invalidate();
    const current = revision.current;
    const controller = new AbortController();
    registerController("compare", controller);
    setBusy(true);
    try {
      const { data } = await api.post("/api/comparison", { period_a: periods.a, period_b: periods.b }, { signal: controller.signal, timeout: 300000 });
      if (revision.current !== current) return;
      if (!data.comparison_id || !data.periods?.a || !data.periods?.b || !Array.isArray(data.metrics)) throw new Error("Phản hồi so sánh chưa đủ dữ liệu. Vui lòng thử lại.");
      setResult(data);
      setSelectedMetric(data.metrics.some((metric) => metric.key === "temperature_c") ? "temperature_c" : data.metrics[0]?.key || "temperature_c");
    } catch (err) {
      if (revision.current === current && !isCancelled(err)) setError(err.message);
    } finally {
      if (revision.current === current) setBusy(false);
    }
  }

  async function requestAssessment() {
    if (!result || aiBusy) return;
    const current = revision.current;
    const currentAi = ++aiRevision.current;
    const controller = new AbortController();
    registerController("ai", controller);
    setAiBusy(true); setAiError(""); setAssessment(null);
    try {
      const { data } = await api.post(`/api/comparison/${result.comparison_id}/assessment`, {}, { signal: controller.signal, timeout: 240000 });
      if (revision.current === current && aiRevision.current === currentAi) setAssessment(data);
    } catch (err) {
      if (revision.current === current && aiRevision.current === currentAi && !isCancelled(err)) setAiError(err.message);
    } finally {
      if (revision.current === current && aiRevision.current === currentAi) setAiBusy(false);
    }
  }

  function onValidated() {
    aiRevision.current += 1;
    controllers.current.ai?.abort();
    setAssessment(null); setAiBusy(false); setAiError(""); setValidated(true);
  }

  function exportComparison() {
    if (!result) return;
    const rows = [
      ["region", result.region || "Quảng Trị trước sáp nhập 2025"], ["comparison_id", result.comparison_id], ["retrieved_at", result.created_at],
      ["period", "start_date", "end_date", "days"], ["A", result.periods.a.start_date, result.periods.a.end_date, result.periods.a.days], ["B", result.periods.b.start_date, result.periods.b.end_date, result.periods.b.days], [],
      ["metric", "label", "unit", "A", "B", "delta_B_minus_A", "change_percent", "comparable", "note"],
      ...result.metrics.map((metric) => [metric.key, metric.label, metric.unit, metric.a, metric.b, metric.delta, metric.percent_change, String(metric.comparable), metric.note]), [],
      ["period", "year", "month", "start_date", "end_date", "days", "available_days", "temperature_c", "rainfall_mm", "rainfall_mm_day"],
      ...["a", "b"].flatMap((id) => (result.periods[id].monthly || []).map((row) => [id.toUpperCase(), row.year, row.month, row.start_date, row.end_date, row.days, row.available_days, row.temperature_c, row.rainfall_mm, row.rainfall_mm_day])), [],
      ["source_id", "source_title", "url", "type"], ...(result.sources || []).map((source) => [source.id, source.title, source.url, source.type]), [],
      ["warnings"], ...(result.warnings || []).map((warning) => [warning]), ["findings"], ...(result.findings || []).map((finding) => [finding]),
    ];
    const filename = `quangtri_so_sanh_${result.periods.a.start_date}_${result.periods.b.start_date}.csv`;
    const current = revision.current;
    downloadCsv(filename, rows);
    api.post("/api/usage/events", { kind: "csv_export", analysis_type: "comparison", details: filename })
      .catch(() => { if (revision.current === current) setError("Tệp CSV đã được tải xuống nhưng chưa ghi nhận được lịch sử xuất dữ liệu."); });
  }

  const metric = result?.metrics.find((item) => item.key === selectedMetric);
  const monthlyRows = useMemo(() => {
    const a = result?.periods.a.monthly || [];
    const b = result?.periods.b.monthly || [];
    return Array.from({ length: Math.max(a.length, b.length) }, (_, i) => ({ position: i + 1, a: finite(a[i]?.[monthlyMetric]), b: finite(b[i]?.[monthlyMetric]), row_a: a[i], row_b: b[i] }));
  }, [result, monthlyMetric]);
  const sources = result?.sources || [];

  return (
    <div className="page comparison-page">
      <header className="page-header comparison-header"><div><span className="comparison-kicker">QUẢNG TRỊ · RANH GIỚI TRƯỚC NĂM 2025</span><h1>So sánh & đánh giá</h1><p>Đối chiếu hai khoảng thời gian bằng số liệu khí hậu, viễn thám và nguồn tham khảo.</p></div><div className="comparison-header-icon"><GitCompareArrows size={32} aria-hidden="true" /></div></header>
      <nav className="comparison-mode-nav" aria-label="Chế độ phân tích">
        <button type="button" aria-pressed={view === "comparison"} onClick={() => setView("comparison")}><GitCompareArrows size={18} />So sánh và đánh giá</button>
        <button type="button" aria-pressed={view === "forecast"} onClick={() => setView("forecast")}><TrendingUp size={18} />Dự báo xu hướng</button>
      </nav>
      <div className="comparison-mode-content" hidden={view !== "comparison"}>
      <form className="panel comparison-period-form" onSubmit={compare}>
        <div className="comparison-periods">{["a", "b"].map((id) => <fieldset key={id} className={`comparison-period comparison-period-${id}`}><legend><span>{id.toUpperCase()}</span>{id === "a" ? "Khoảng thời gian tham chiếu" : "Khoảng thời gian đối chiếu"}</legend><div className="comparison-date-row">
          <label className="comparison-field" htmlFor={`period-${id}-start`}>Từ ngày<input id={`period-${id}-start`} type="date" min="2010-01-01" max={maxDate} required value={periods[id].start_date} onChange={(e) => updatePeriod(id, "start_date", e.target.value)} /></label>
          <label className="comparison-field" htmlFor={`period-${id}-end`}>Đến hết ngày<input id={`period-${id}-end`} type="date" min={periods[id].start_date || "2010-01-01"} max={maxDate} required value={periods[id].end_date} onChange={(e) => updatePeriod(id, "end_date", e.target.value)} /></label>
        </div></fieldset>)}</div>
        <div className="comparison-actions"><p>Nên chọn cùng mùa và thời lượng tương đương. Mỗi khoảng tối đa 3 năm; tính cả ngày kết thúc.</p><div><button className="btn btn-ghost" type="button" onClick={() => { invalidate(); setPeriods({ a: periods.b, b: periods.a }); }} aria-label="Hoán đổi kỳ A và kỳ B"><ArrowLeftRight size={17} />Đổi A ↔ B</button><button className="btn btn-primary" type="submit" disabled={busy || Boolean(inputError)}>{busy ? <LoaderCircle size={17} className="comparison-spin" /> : <GitCompareArrows size={17} />}{busy ? "Đang tính toán..." : "So sánh hai khoảng"}</button></div></div>
        {inputError && <p className="comparison-inline-error" role="alert">{inputError}</p>}
      </form>
      {busy && <div className="notice" role="status">Đang lấy số liệu ERA5-Land và xử lý MODIS trên Google Earth Engine. Dữ liệu có thể cần vài phút; kết quả sẽ ghi rõ phần nào thiếu dữ liệu.</div>}
      {error && <div className="notice notice-error" role="alert">{error}</div>}
      {!result && !busy && !error && <div className="comparison-empty"><GitCompareArrows size={40} /><h2>Hai khoảng thời gian, cùng một khu vực</h2><p>Chọn ngày và bấm so sánh để xem nhiệt độ không khí, lượng mưa, NDVI, nhiệt độ bề mặt và TVDI. Biểu đồ chỉ hiển thị khi lấy được dữ liệu.</p><span>ERA5-Land · MODIS · Google Earth Engine</span></div>}
      {result && <>
        <section className="comparison-results-meta" aria-label="Thông tin kết quả"><div><b>Kỳ A: {periodLabel(result.periods.a)}</b><span>{number(result.periods.a.days, 0)} ngày</span></div><div><b>Kỳ B: {periodLabel(result.periods.b)}</b><span>{number(result.periods.b.days, 0)} ngày</span></div><button className="btn btn-ghost" type="button" onClick={exportComparison}><Download size={16} />Xuất CSV</button></section>
        <NoticeList items={result.warnings} />
        <section className="panel comparison-section" aria-labelledby="summary-title">
          <div className="comparison-section-heading"><div><span className="comparison-kicker">CHÊNH LỆCH = KỲ B − KỲ A</span><h2 id="summary-title">Kết quả đối chiếu</h2></div></div>
          <div className="table-wrapper"><table className="data-table comparison-metrics"><thead><tr><th>Đại lượng</th><th>Đơn vị</th><th>Kỳ A</th><th>Kỳ B</th><th>Chênh lệch B − A</th><th>Thay đổi (%)</th></tr></thead><tbody>{result.metrics.map((item) => <tr key={item.key}><td><strong>{item.label}</strong>{item.note && <small>{item.note}</small>}{item.comparable === false && <span className="comparison-warning-label">Cần thận trọng khi so sánh</span>}</td><td>{item.unit || "Không đơn vị"}</td><td>{number(item.a)}</td><td>{number(item.b)}</td><td>{finite(item.delta) !== null && item.delta > 0 ? "+" : ""}{number(item.delta)}</td><td>{number(item.percent_change, 2)}{finite(item.percent_change) !== null ? "%" : ""}</td></tr>)}</tbody></table></div>
          <p className="comparison-small">“—” biểu thị không có dữ liệu hoặc phép tính không phù hợp. Nhiệt độ theo °C so sánh bằng độ chênh, không dùng phần trăm. LST là nhiệt độ bề mặt, khác nhiệt độ không khí 2 m.</p>
          <div className="comparison-chart-heading"><h3>So sánh theo đại lượng</h3><label className="comparison-field"><span className="comparison-sr-only">Chọn đại lượng</span><select value={selectedMetric} onChange={(e) => setSelectedMetric(e.target.value)}>{result.metrics.map((item) => <option key={item.key} value={item.key}>{item.label}{item.unit ? ` (${item.unit})` : ""}</option>)}</select></label></div>
          {metric && (finite(metric.a) !== null || finite(metric.b) !== null) ? <div className="comparison-chart comparison-bar-chart" role="img" aria-label={`Biểu đồ cột ${metric.label}, kỳ A ${number(metric.a)}, kỳ B ${number(metric.b)} ${metric.unit || ""}`}><ResponsiveContainer width="100%" height="100%"><BarChart data={[{ name: "Kỳ A", value: finite(metric.a) }, { name: "Kỳ B", value: finite(metric.b) }]} margin={{ top: 20, right: 35, left: 15, bottom: 10 }}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="name" /><YAxis width={80} tickFormatter={(value) => number(value, 2)} label={{ value: metric.unit || "Chỉ số", angle: -90, position: "insideLeft" }} /><Tooltip formatter={(value) => [`${number(value)} ${metric.unit || ""}`, metric.label]} /><Bar dataKey="value" name={metric.label} maxBarSize={130} radius={[8, 8, 0, 0]} isAnimationActive={false}><Cell fill={COLORS.a} /><Cell fill={COLORS.b} /></Bar></BarChart></ResponsiveContainer></div> : <p className="notice">Chưa có giá trị hợp lệ cho biểu đồ này.</p>}
          {metric?.note && <p className="comparison-small">{metric.note}</p>}
        </section>
        <section className="panel comparison-section" aria-labelledby="monthly-title"><div className="comparison-chart-heading"><div><span className="comparison-kicker">DIỄN BIẾN TRONG TỪNG KỲ</span><h2 id="monthly-title">Biểu đồ khí hậu theo tháng</h2></div><label className="comparison-field"><span className="comparison-sr-only">Chọn đại lượng theo tháng</span><select value={monthlyMetric} onChange={(e) => setMonthlyMetric(e.target.value)}>{Object.entries(MONTHLY_OPTIONS).map(([key, item]) => <option key={key} value={key}>{item.label} ({item.unit})</option>)}</select></label></div>
          <p className="comparison-small">Trục ngang là thứ tự tháng trong từng kỳ, không phải một dòng thời gian chung. Di chuột để xem tháng/năm và khoảng ngày thực tế của A và B. Các tháng đầu/cuối có thể không đủ tháng; không nối qua giá trị thiếu.</p>
          {monthlyRows.length ? <div className="comparison-chart" role="img" aria-label="Hai chuỗi khí hậu theo thứ tự tháng trong kỳ A và kỳ B"><ResponsiveContainer width="100%" height="100%"><LineChart data={monthlyRows} margin={{ top: 16, right: 24, bottom: 14, left: 15 }}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="position" label={{ value: "Thứ tự tháng trong kỳ", position: "insideBottom", offset: -10 }} /><YAxis width={76} tickFormatter={(value) => number(value, 1)} label={{ value: MONTHLY_OPTIONS[monthlyMetric].unit, angle: -90, position: "insideLeft" }} /><Tooltip content={<MonthlyTooltip metric={monthlyMetric} />} /><Legend verticalAlign="top" /><Line name="Kỳ A" dataKey="a" stroke={COLORS.a} strokeWidth={2.5} dot={{ r: 3 }} connectNulls={false} isAnimationActive={false} /><Line name="Kỳ B" dataKey="b" stroke={COLORS.b} strokeWidth={2.5} dot={{ r: 3 }} connectNulls={false} isAnimationActive={false} /></LineChart></ResponsiveContainer></div> : <p className="notice">Chưa có chuỗi khí hậu theo tháng.</p>}
          <details className="comparison-details"><summary>Xem số liệu và độ đầy đủ theo tháng</summary><div className="table-wrapper"><table className="data-table"><thead><tr><th>Kỳ</th><th>Tháng/năm</th><th>Khoảng ngày thực tế</th><th>Ngày có dữ liệu / yêu cầu</th><th>Nhiệt độ 2 m (°C)</th><th>Mưa (mm)</th><th>Mưa (mm/ngày)</th></tr></thead><tbody>{["a", "b"].flatMap((id) => (result.periods[id].monthly || []).map((row, i) => <tr key={`${id}-${i}`}><td>{id.toUpperCase()}</td><td>{monthLabel(row)}</td><td>{periodLabel(row)}</td><td>{number(row.available_days, 0)} / {number(row.days, 0)}</td><td>{number(row.temperature_c)}</td><td>{number(row.rainfall_mm)}</td><td>{number(row.rainfall_mm_day)}</td></tr>))}</tbody></table></div></details>
        </section>
        <NoticeList items={result.findings} title="Nhận xét trực tiếp từ phép tính" variant="info" />
        <section className="panel comparison-section comparison-ai" aria-labelledby="ai-title"><div className="comparison-section-heading"><div><span className="comparison-kicker">GEMINI · NHẬN XÉT THAM KHẢO</span><h2 id="ai-title">Đánh giá khí hậu & khô hạn</h2></div><Sparkles size={25} aria-hidden="true" /></div><p>Nhận xét dựa trên kết quả so sánh và danh mục nguồn bên dưới. Hai khoảng thời gian chỉ cho thấy sự khác biệt giữa các kỳ; cần chuỗi dài hạn và kiểm chứng để kết luận về biến đổi khí hậu hoặc nguyên nhân.</p>
          <p className="comparison-privacy">Khi bấm “Tạo nhận xét bằng Gemini”, các số liệu tổng hợp và nguồn tham khảo sẽ được gửi tới Google để xử lý. Thông tin tài khoản, tọa độ/tên trạm và tệp quan trắc không được gửi. {validated && "Các chỉ tiêu sai số tổng hợp từ lần đối chiếu quan trắc đã được bổ sung."}</p>
          <button type="button" className="btn btn-primary" onClick={requestAssessment} disabled={aiBusy}>{aiBusy ? <LoaderCircle size={17} className="comparison-spin" /> : <Sparkles size={17} />}{aiBusy ? "Gemini đang phân tích..." : "Tạo nhận xét bằng Gemini"}</button>
          {aiError && <div className="notice notice-error" role="alert">{aiError}</div>}
          {assessment?.assessment && <div className="comparison-ai-result"><div className="comparison-ai-meta">{assessment.model} · {assessment.generated_at ? new Date(assessment.generated_at).toLocaleString("vi-VN") : ""}</div><p className="comparison-ai-summary">{assessment.assessment.summary}</p><SourceLinks ids={assessment.assessment.source_ids} sources={sources} />
            {assessment.assessment.findings?.length > 0 && <><h3>Nhận xét từ số liệu</h3><ul>{assessment.assessment.findings.map((finding, i) => <li key={i}>{finding.text}<SourceLinks ids={finding.source_ids} sources={sources} /></li>)}</ul></>}
            <NoticeList items={assessment.assessment.limitations} title="Giới hạn và điều chưa thể kết luận" />
            {assessment.assessment.recommendations?.length > 0 && <><h3>Đề xuất theo dõi và kiểm chứng</h3><ul>{assessment.assessment.recommendations.map((item, i) => <li key={i}>{item}</li>)}</ul></>}
            {assessment.notice && <p className="comparison-small">{assessment.notice}</p>}
          </div>}
        </section>
        <ObservationValidation key={result.comparison_id} comparison={result} revision={revision} onValidated={onValidated} registerController={registerController} />
        <section className="panel comparison-section" aria-labelledby="sources-title"><div className="comparison-section-heading"><div><span className="comparison-kicker">NGUỒN & PHƯƠNG PHÁP</span><h2 id="sources-title">Cơ sở dữ liệu và tài liệu tham khảo</h2></div></div>
          <p>ERA5-Land là dữ liệu tái phân tích, MODIS là dữ liệu vệ tinh. Tài liệu hướng dẫn và kế hoạch địa phương cung cấp bối cảnh; không thay thế số đo tại trạm trong các kỳ đang chọn.</p>
          {Array.isArray(result.methodology?.notes) && <NoticeList items={result.methodology.notes} title="Phương pháp tính" variant="info" />}
          {finite(result.coverage?.common_valid_percent) !== null && <p>Diện tích có pixel hợp lệ chung cho hai kỳ: <strong>{number(result.coverage.common_valid_percent, 2)}%</strong> khu vực nghiên cứu.</p>}
          <ol className="comparison-sources">{sources.map((source) => <li id={`source-${source.id}`} key={source.id}><span className="comparison-source-id">{source.id}</span><div>{httpsUrl(source.url) ? <a href={httpsUrl(source.url)} target="_blank" rel="noopener noreferrer">{source.title}<ExternalLink size={13} aria-hidden="true" /></a> : <strong>{source.title}</strong>}{source.type && <small>{source.type}</small>}{source.description && <p>{source.description}</p>}</div></li>)}</ol>
          <p className="comparison-small">Kết quả tạo lúc {result.created_at ? new Date(result.created_at).toLocaleString("vi-VN") : "—"}. Khả năng lấy số liệu phụ thuộc thời gian cập nhật nguồn và pixel hợp lệ sau lọc mây.</p>
        </section>
      </>}
      </div>
      <div className="comparison-mode-content" hidden={view !== "forecast"}><ForecastPanel /></div>
    </div>
  );
}