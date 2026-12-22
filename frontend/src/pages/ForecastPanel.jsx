import WeatherOutlook from "./WeatherOutlook";
import { useEffect, useMemo, useRef, useState } from "react";
import { Area, CartesianGrid, ComposedChart, Legend, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { CalendarDays, Download, Info, LoaderCircle, TrendingUp } from "lucide-react";
import api from "../services/api";
import { downloadCsv } from "../utils/csv";
import "./ForecastPanel.css";

const OPTIONS = {
  temperature: "Nhiệt độ không khí 2 m (°C)",
  rainfall: "Lượng mưa (mm)",
  soil_moisture: "Độ ẩm đất (m³/m³)",
  ndvi: "Chỉ số NDVI",
  lst: "Nhiệt độ bề mặt đất (°C)",
  tvdi: "Chỉ số TVDI tham chiếu",
};
const HORIZONS = [[1, "1 tháng"], [3, "3 tháng"], [6, "6 tháng"], [12, "12 tháng / 1 năm"], [24, "2 năm"], [36, "3 năm"], [48, "4 năm"], [60, "5 năm"]];
const STATUS = { ESTIMATED: "Ước tính", PRELIMINARY_MONTH: "Chưa kiểm tra riêng tháng", INSUFFICIENT_SEASON_DATA: "Thiếu mẫu theo mùa", NOT_EVALUATED: "Chưa đủ kiểm định" };
const CALENDAR = { ELAPSED: "Đã qua", CURRENT: "Tháng hiện tại", FUTURE: "Tương lai" };

function fmt(value, digits = 3) {
  return typeof value === "number" && Number.isFinite(value)
    ? value.toLocaleString("vi-VN", { maximumFractionDigits: digits }) : "—";
}
function month(value) {
  return value ? value.split("-").reverse().join("/") : "—";
}
function ordinal(value) {
  const [y, m] = value.split("-").map(Number);
  return y * 12 + m - 1;
}
function period(i) {
  return `${Math.floor(i / 12)}-${String(i % 12 + 1).padStart(2, "0")}`;
}

function ForecastTooltip({ active, payload, unit }) {
  if (!active || !payload?.length) return null;
  const r = payload[0].payload;
  return <div className="comparison-tooltip forecast-tooltip">
    <strong>{month(r.period)}</strong>
    {r.observed != null && <div><span>Dữ liệu hợp lệ</span><b>{fmt(r.observed)} {unit}</b></div>}
    {r.prediction != null && <div><span>Ngoại suy thống kê</span><b>{fmt(r.prediction)} {unit}</b></div>}
    {r.baseline != null && <div><span>Trung bình cùng tháng 2010–2025</span><b>{fmt(r.baseline)} {unit}</b></div>}
    {r.band && <div><span>Dải sai số tham khảo</span><b>{fmt(r.band[0])} – {fmt(r.band[1])} {unit}</b></div>}
    {r.status && <small>{STATUS[r.status]} · {CALENDAR[r.calendar_status]}</small>}
  </div>;
}

function exportResult(r) {
  const rows = [
    ["Khu vực", r.region], ["Chỉ số", r.label], ["Đơn vị", r.unit], ["Nguồn", r.source],
    ["Mốc dữ liệu", r.origin], ["Tháng hợp lệ cuối", r.last_valid], ["Tháng tính toán", r.as_of_month],
    ["Chế độ", r.start_mode], ["Khoảng trễ bỏ qua", r.gap_months], ["Mô hình", r.model_label],
    ["Giai đoạn kiểm tra", r.test_start, r.test_end], ["Số cặp kiểm tra", r.test_metrics.n],
    ["MAE", r.test_metrics.mae], ["RMSE", r.test_metrics.rmse], ["R2", r.test_metrics.r2],
    ["MAE mô hình lặp", r.test_baseline.mae], [],
    ["Tháng", "Giá trị dự báo", "Cận thấp tham khảo", "Cận cao tham khảo", "Trung bình cùng tháng 2010–2025", "Mẫu cùng tháng", "Số tháng từ mốc", "Trạng thái", "Thời gian", "Giới hạn miền"],
    ...r.forecast.map(p => [p.period, p.prediction, p.lower, p.upper, p.baseline, p.season_samples, p.lead_months, STATUS[p.status], CALENDAR[p.calendar_status], p.clipped ? "Có" : "Không"]),
    [], ["Mô hình", "Số cặp chọn mô hình", "MAE", "RMSE", "R2", "Đủ điều kiện"],
    ...r.selection.map(p => [p.label, p.n, p.mae, p.rmse, p.r2, p.eligible ? "Có" : "Không"]),
    [], ["Từ tháng", "Đến tháng", "Số tháng có ước tính", "Tổng mưa / trung bình tháng","Kỳ trước","Chênh lệch"], ...r.annual.map(p => [p.start, p.end, p.valid_months, p.prediction,p.previous,p.change]),
    [], ["Số cặp trong dải", r.diagnostics.covered, "Số cặp kiểm tra dải", r.diagnostics.assessed],
    ["Đúng vượt ngưỡng","Báo nhầm","Bỏ sót","Đúng không cảnh báo"],
    ["tp","fp","fn","tn"].map(k=>r.diagnostics.signals[k]),
    [], ["Mô hình kiểm tra","Số cặp","MAE","RMSE","R2"],
    ...r.comparison.filter(m=>m.comparable).map(m=>[m.label,m.n,m.mae,m.rmse,m.r2]),
    [], ["Tháng","Ngưỡng","Đạt mức theo dõi",...r.comparison.map(m=>m.label)],
    ...r.forecast.map(x=>[x.period,x.threshold,x.signal==null?null:x.signal?"Có":"Không",...r.comparison.map(m=>x.models[m.model])]),
    [], ["Lịch sử", "Giá trị đạt chất lượng"], ...r.history.map(p => [p.period, p.observed]),
    [], ["Lưu ý"], ...r.warnings.map(w => [w]),
  ];
  downloadCsv(`quangtri_du_bao_${r.indicator}_${r.forecast[0].period}_${r.horizon}thang.csv`, rows);
}

const PALETTE = ["#2d62ac","#a05221","#08766d","#7553b0","#8a6413"];
const RULES = {
  rainfall: ["Tổng mưa tháng cao", "Tổng mưa tháng vượt phân vị 90% của cùng tháng trong lịch sử. Không xác định được cường độ mưa từng ngày hay nguy cơ lũ từ tổng tháng."],
  soil_moisture: ["Độ ẩm đất thấp", "Độ ẩm thấp hơn phân vị 10% của cùng tháng trong lịch sử. Đây là dấu hiệu khô đất cần đối chiếu thêm."],
  tvdi: ["TVDI cao", "TVDI trung bình khu vực đạt ngưỡng khô hạn sơ bộ trong cấu hình dự án. Giá trị trung bình có thể che khuất khác biệt giữa các địa phương."],
};

function Review({ data }) {
  const [showLines, setShowLines] = useState(false);
  const { covered, assessed, signals } = data.diagnostics;
  const models = data.comparison.filter(m => m.comparable);
  const maxError = Math.max(...models.map(m => m.mae), .000001);
  const rule = RULES[data.indicator];
  const alarms = data.forecast.filter(r => r.signal && r.calendar_status !== "ELAPSED");
  const eligible = data.forecast.filter(r => r.signal != null && r.calendar_status !== "ELAPSED");
  const ratio = assessed ? covered / assessed * 100 : 0;
  return <>
    <section className="panel comparison-section fc-review">
      <h2>So sánh sai số trên tập kiểm tra</h2>
      <p>MAE càng thấp, dự báo càng gần dữ liệu giữ lại. Mô hình chính đã được chọn trước khi kiểm tra.</p>
      {models.map(m => <div className="fc-meter" key={m.model}>
        <span>{m.label}{m.model === data.model && <b> · Đã chọn</b>}</span>
        <div><i style={{width: (100*m.mae/maxError)+"%",background:m.model===data.model?"#08766d":"#99b3aa"}} /></div>
        <strong>{fmt(m.mae)} {data.unit}</strong>
      </div>)}
      {data.comparison.some(m=>!m.comparable) && <p className="comparison-small">Không đủ dữ liệu so sánh trên cùng các kỳ hoặc chuỗi có khoảng trống — {data.comparison.filter(m=>!m.comparable).map(m=>m.label).join(", ")}.</p>}
      <button className="btn btn-ghost" type="button" aria-expanded={showLines} onClick={()=>setShowLines(!showLines)}>{showLines?"Ẩn đồ thị các mô hình":"Xem dự báo của từng mô hình"}</button>
      {showLines && <div className="forecast-chart"><ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={data.forecast.map(r=>({period:r.period,...r.models}))}>
          <CartesianGrid vertical={false} strokeDasharray="3 3"/><XAxis dataKey="period" tickFormatter={month} minTickGap={28}/><YAxis domain={["auto","auto"]} width={58} tickFormatter={x=>fmt(x,2)}/>
          <Legend/><Tooltip labelFormatter={month} formatter={(v,n)=>[fmt(v)+" "+data.unit,n]}/>
          {models.map((m,i)=><Line key={m.model} dataKey={m.model} name={m.label} stroke={PALETTE[i]} strokeWidth={m.model===data.model?3:1.7} dot={{r:2.5}} isAnimationActive={false}/>)}
        </ComposedChart>
      </ResponsiveContainer></div>}
      <h3>Dải sai số có bao quát được dữ liệu kiểm tra?</h3>
      {assessed ? <><p><strong>{covered}/{assessed} giá trị ({fmt(ratio,1)}%)</strong> nằm trong dải khi kiểm tra trên dữ liệu đã giữ lại.</p>
        <div className="fc-coverage"><i style={{width:ratio+"%"}}/></div></> : <p>Chưa đủ cặp để đánh giá độ bao phủ của dải.</p>}
      <p>Dải dùng phân vị 80% của sai số tuyệt đối khi chọn mô hình, với ít nhất 8 cặp trong từng nhóm bước dự báo. Tỷ lệ trên chỉ mô tả quá khứ. Số cặp ít hoặc dữ liệu trễ làm tăng bất định.</p>
    </section>
    {rule && <section className="panel comparison-section fc-review">
      <h2>Theo dõi ngưỡng · {rule[0]}</h2>
      <p>{rule[1]} Các ngưỡng theo mùa cần ít nhất 10 năm có dữ liệu cùng tháng.</p>
      {signals.tp===0 && signals.fn>0 && <p role="status"><strong>Trong kiểm tra quá khứ, mô hình đã bỏ sót cả {signals.fn} lần đạt mức theo dõi. Không dùng kết quả này làm cảnh báo sớm.</strong></p>}
      {signals.tp+signals.fn===0 && <p>Chưa có trường hợp đạt mức theo dõi trong các cặp kiểm tra để đánh giá khả năng phát hiện.</p>}
      <div className="fc-alert">{!eligible.length ? "Chưa có tháng hiện tại hoặc tương lai đủ dữ liệu để đối chiếu ngưỡng." : alarms.length ?
        alarms.map(r=><div key={r.period}><strong>{month(r.period)}</strong> · {fmt(r.prediction)} {data.unit} (ngưỡng {fmt(r.threshold)} {data.unit})</div>) :
        "Chưa thấy giá trị dự báo vượt ngưỡng trong "+eligible.length+" tháng đánh giá được. Vẫn có thể xảy ra hiện tượng cực đoan."}</div>
      <p>Kiểm tra trên dữ liệu quá khứ · Phát hiện đúng <b>{signals.tp}</b> · Báo nhầm <b>{signals.fp}</b> · Bỏ sót <b>{signals.fn}</b> · Đúng khi không có tín hiệu <b>{signals.tn}</b>.</p>
      <p className="comparison-small">Ngưỡng thử nghiệm trên dữ liệu toàn tỉnh. Khi cần quyết định ứng phó, hãy theo dõi bản tin của cơ quan khí tượng thủy văn.</p>
    </section>}
  </>;
}

export default function ForecastPanel() {
  const [indicator, setIndicator] = useState("temperature");
  const [horizon, setHorizon] = useState(6);
  const [start, setStart] = useState("now");
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [allHistory, setAllHistory] = useState(false);
  const active = useRef(null);

  useEffect(() => () => { active.current?.abort(); active.current = null; }, []);

  function update(setter, value) {
    active.current?.abort();
    active.current = null;
    setter(value);
    setBusy(false);
    setResult(null);
    setError("");
  }

  async function run(e) {
    e.preventDefault();
    if (busy) return;
    const controller = new AbortController();
    active.current?.abort();
    active.current = controller;
    setBusy(true); setResult(null); setError("");
    try {
      const { data } = await api.get("/api/comparison/forecast", {
        params: { indicator, months: horizon, start }, signal: controller.signal, timeout: 60000,
      });
      if (active.current !== controller) return;
      if (!Array.isArray(data.forecast) || !data.forecast.length || !Array.isArray(data.history)) {
        throw new Error("Phản hồi dự báo chưa đủ dữ liệu.");
      }
      if (!data.diagnostics || !data.comparison) throw new Error("Hãy khởi động lại Flask để sử dụng bản dự báo mới.");
      setResult(data);
    } catch (err) {
      if (active.current === controller && !controller.signal.aborted) setError(err.message || "Không thể tạo dự báo.");
    } finally {
      if (active.current === controller) { setBusy(false); active.current = null; }
    }
  }

  const chartRows = useMemo(() => {
    if (!result) return [];
    const history = allHistory ? result.history : result.history.slice(-36);
    const origin = ordinal(result.origin);
    const first = ordinal(result.forecast[0].period);
    const gap = Array.from({ length: Math.max(0, first - origin - 1) }, (_, i) => ({
      period: period(origin + i + 1), observed: null, prediction: null,
    }));
    return [...history, ...gap, ...result.forecast.map(r => ({
      ...r, band: r.lower != null && r.upper != null ? [r.lower, r.upper] : null,
    }))];
  }, [result, allHistory]);

  const predicted = result?.forecast.filter(r => r.prediction != null).length || 0;
  const metrics = result?.test_metrics;
  const delta = result?.summary.delta;

  return <div className="forecast-panel">
    <section className="panel comparison-section forecast-controls" aria-labelledby="forecast-title">
      <div className="comparison-section-heading"><div><h2 id="forecast-title">Dự báo xu hướng khí hậu và khô hạn</h2>
        <p className="comparison-small">Sử dụng chuỗi tháng đã tính từ năm 2010 và dữ liệu đồng bộ đạt chất lượng, không chỉ dựa vào chênh lệch giữa kỳ A và B.</p></div><TrendingUp size={26} /></div>
      <form className="forecast-form" onSubmit={run}>
        <label className="comparison-field">Chỉ số cần dự báo<select value={indicator} onChange={e => update(setIndicator, e.target.value)}>{Object.entries(OPTIONS).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
        <label className="comparison-field">Khoảng thời gian<select value={horizon} onChange={e => update(setHorizon, Number(e.target.value))}>{HORIZONS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
        <label className="comparison-field">Bắt đầu dự báo<select value={start} onChange={e => update(setStart, e.target.value)}><option value="now">Từ tháng hiện tại</option><option value="origin">Ngay sau mốc dữ liệu (tái lập)</option></select></label>
        <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? <LoaderCircle className="comparison-spin" size={18} /> : <TrendingUp size={18} />}{busy ? "Đang tính..." : "Tính dự báo"}</button>
      </form>
      <div className="forecast-method-note"><Info size={17} /><span>Hệ thống chọn mô hình bằng MAE trên dữ liệu quá khứ, rồi kiểm tra trên giai đoạn giữ lại. Kết quả là ngoại suy thống kê tham khảo, không phải dự báo khí hậu theo kịch bản phát thải.</span></div>
      {busy && <p role="status" className="comparison-small">Đang kiểm tra chất lượng chuỗi tháng và đánh giá mô hình...</p>}
      {error && <div role="alert" className="notice notice-error">{error}</div>}
    </section>

    {result && <>
      <div className="forecast-kpis">
        <div className="panel forecast-kpi"><span><CalendarDays size={16} />Mốc dữ liệu</span><strong>{month(result.origin)}</strong><small>Tháng hợp lệ cuối: {month(result.last_valid)}</small></div>
        <div className="panel forecast-kpi"><span>Dữ liệu hợp lệ</span><strong>{result.valid_months}<small> / {result.total_months} tháng</small></strong><small>{result.historical_valid} lịch sử · {result.sync_valid} đồng bộ</small></div>
        <div className="panel forecast-kpi"><span>Tháng có dự báo</span><strong>{predicted}<small> / {result.horizon}</small></strong><small>{month(result.forecast[0].period)} – {month(result.forecast.at(-1).period)}</small></div>
        <div className="panel forecast-kpi"><span>Sai số kiểm tra MAE</span><strong>{fmt(metrics.mae)} <small>{result.unit}</small></strong><small>{metrics.n} cặp dự báo – dữ liệu</small></div>
      </div>
      <WeatherOutlook key={result.version} data={result}/>
      {result.status !== "SUCCESS" && <div className="comparison-notice" role="status"><strong><Info size={17} />Chưa đủ điều kiện dự báo</strong><p>Hãy chọn khoảng thời gian ngắn hơn, chọn chỉ số khác hoặc cập nhật dữ liệu qua chức năng đồng bộ. Không có giá trị hợp lệ sẽ được hiển thị bằng dấu “—”.</p></div>}
      <section className="panel comparison-section">
        <div className="comparison-section-heading forecast-chart-heading">
          <div><h2>Diễn biến và giá trị dự báo</h2><p className="comparison-small">{result.label} · {result.source} · {result.region}</p></div>
          <button type="button" className="btn btn-ghost" onClick={() => exportResult(result)}><Download size={17} />Xuất CSV</button>
        </div>
        <div className="forecast-chart-bar"><span>Mô hình: <b>{result.model_label || "Chưa đủ điều kiện"}</b></span><label><input type="checkbox" checked={allHistory} onChange={e => setAllHistory(e.target.checked)} /> Hiện toàn bộ lịch sử</label></div>
        <div className="forecast-chart" role="img" aria-label="Biểu đồ dữ liệu lịch sử, ngoại suy và dải sai số tham khảo theo tháng">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={chartRows} margin={{ top: 14, right: 18, left: 5, bottom: 8 }}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="period" minTickGap={33} tickFormatter={month} tick={{fontSize: 11}} />
              <YAxis width={72} tickFormatter={v => fmt(v, 2)} domain={indicator === "tvdi" || indicator === "soil_moisture" ? [0, 1] : ["auto", "auto"]} />
              <Tooltip content={<ForecastTooltip unit={result.unit} />} />
              <Legend verticalAlign="top" />
              <ReferenceLine x={result.origin} stroke="#657970" strokeDasharray="4 4" />
              <Area dataKey="band" name="Dải sai số tham khảo" stroke="none" fill="#c9bdf5" fillOpacity={0.45} connectNulls={false} isAnimationActive={false} />
              <Line type="linear" dataKey="observed" name="Lịch sử hợp lệ" stroke="#087d76" strokeWidth={2.2} dot={{r: 1.8}} connectNulls={false} isAnimationActive={false} />
              <Line type="linear" dataKey="baseline" name="Trung bình cùng tháng" stroke="#84918a" strokeDasharray="3 4" strokeWidth={1.5} dot={false} connectNulls={false} isAnimationActive={false} />
              <Line type="linear" dataKey="prediction" name="Ngoại suy" stroke="#7454bf" strokeWidth={2.6} strokeDasharray="7 4" dot={{r: 3}} connectNulls={false} isAnimationActive={false} />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
        <p className="comparison-small">Trục tung: {result.unit}. Đường mờ biểu thị trung bình lịch sử của cùng tháng trong năm. Khoảng trống là tháng chưa có giá trị hợp lệ; vùng tím là dải sai số tham khảo, không phải khoảng tin cậy xác suất.</p>
        {delta != null && <div className="forecast-insight">
          <TrendingUp size={22} /><div><strong>Nhận xét từ kết quả tính toán</strong><p>Trung bình {result.summary.matched_months} tháng có thể đối chiếu: dự báo {fmt(result.summary.forecast_mean)} {result.unit}, trung bình cùng tháng giai đoạn 2010–2025 là {fmt(result.summary.baseline_mean)} {result.unit}. Chênh lệch {delta > 0 ? "+" : ""}{fmt(delta)} {result.unit}. Đây là mức chênh so với nền lịch sử, không phải bằng chứng về xu thế có ý nghĩa thống kê.</p></div>
        </div>}
      </section>

      <section className="panel comparison-section">
        <h2>Kết quả đánh giá mô hình</h2>
        <p className="comparison-small">Chọn mô hình bằng MAE nhỏ nhất trên {result.selection_folds} lần đánh giá cuốn chiếu trước {month(result.test_start)}. Kiểm tra giữ lại: {month(result.test_start)} – {month(result.test_end)} ({result.test_folds} mốc, {result.test_target_months} tháng có cặp hợp lệ). Không dùng số liệu tương lai để huấn luyện tại mỗi mốc.</p>
        <div className="forecast-metrics-grid">
          <div><span>MAE</span><b>{fmt(metrics.mae)} {result.unit}</b></div>
          <div><span>RMSE</span><b>{fmt(metrics.rmse)} {result.unit}</b></div>
          <div><span>R²</span><b>{fmt(metrics.r2)}</b></div>
          <div><span>MAE lặp cùng tháng</span><b>{fmt(result.test_baseline.mae)} {result.unit}</b></div>
        </div>
        <details className="comparison-details"><summary>So sánh các mô hình trên tập chọn mô hình</summary>
          <div className="table-wrapper"><table className="data-table"><thead><tr><th>Phương pháp</th><th>Số cặp</th><th>MAE</th><th>RMSE</th><th>R²</th><th>Điều kiện</th></tr></thead><tbody>
            {result.selection.map(row => <tr key={row.model} className={row.model === result.model ? "forecast-selected-row" : ""}><td>{row.label}{row.model === result.model && <strong> · Đã chọn</strong>}</td><td>{row.n}</td><td>{fmt(row.mae)}</td><td>{fmt(row.rmse)}</td><td>{fmt(row.r2)}</td><td>{row.eligible ? "Đủ" : "Không đủ cặp chung"}</td></tr>)}
          </tbody></table></div>
        </details>
        <p className="comparison-small">MAE và RMSE càng nhỏ càng tốt. R² có thể âm nếu sai số lớn; R² bằng 1 là khớp hoàn toàn. SARIMA và Holt–Winters chỉ được sử dụng nếu chuỗi đầu vào đầy đủ. Các phương pháp theo mùa yêu cầu ít nhất 3 giá trị hợp lệ cùng tháng. Dự báo được kiểm tra theo cùng độ dài bước ngoại suy ({result.max_lead_months} tháng tối đa từ mốc dữ liệu).</p>
      </section>

      {result.status === "SUCCESS" && <Review data={result} key={result.version}/>}
      {result.annual.length > 0 && <section className="panel comparison-section">
        <h2>Xu hướng qua từng kỳ 12 tháng</h2><p className="comparison-small">{result.indicator === "rainfall" ? "Tổng lượng mưa của 12 tháng" : "Trung bình số học của 12 giá trị tháng"}. Chênh lệch tính so với 12 tháng liền trước. Kỳ đầu dùng dữ liệu lịch sử nếu đủ 12 tháng. Từ kỳ sau dùng dự báo của kỳ trước.</p>
        <div className="table-wrapper"><table className="data-table"><thead><tr><th>Khoảng thời gian</th><th>Số tháng có dự báo</th><th>Giá trị ({result.unit})</th><th>Kỳ trước</th><th>Thay đổi</th></tr></thead><tbody>{result.annual.map(row => <tr key={row.start}><td>{month(row.start)} – {month(row.end)}</td><td>{row.valid_months}/12</td><td>{fmt(row.prediction)}</td><td>{fmt(row.previous)}</td><td>{row.change == null ? "—" : Math.abs(row.change)<0.0005 ? "Ổn định (làm tròn)" : (row.change>0?"↑ Tăng ":"↓ Giảm ")+fmt(Math.abs(row.change))+" "+result.unit}</td></tr>)}</tbody></table></div>
      </section>}
      <section className="panel comparison-section">
        <h2>Chi tiết theo tháng</h2>
        <div className="table-wrapper forecast-table"><table className="data-table"><thead><tr><th>Tháng</th><th>Số tháng từ mốc</th><th>Dự báo ({result.unit})</th><th>Dải sai số thấp – cao</th><th>Nền lịch sử</th><th>Mẫu cùng tháng</th>{RULES[indicator] && <th>Ngưỡng tham khảo</th>}<th>Trạng thái</th></tr></thead><tbody>{result.forecast.map(row => <tr key={row.period}><td>{month(row.period)}<small>{CALENDAR[row.calendar_status]}</small></td><td>{row.lead_months}</td><td><b>{fmt(row.prediction)}</b></td><td>{row.lower == null ? "—" : `${fmt(row.lower)} – ${fmt(row.upper)}`}</td><td>{fmt(row.baseline)}</td><td>{row.season_samples}</td>{RULES[indicator] && <td>{fmt(row.threshold)}{row.signal && <small>Đạt mức theo dõi</small>}</td>}<td><span className={row.status === "ESTIMATED" ? "forecast-status-good" : "forecast-status-warning"}>{STATUS[row.status]}</span>{row.clipped && <small>Đã giới hạn miền</small>}</td></tr>)}</tbody></table></div>
      </section>
    </>}
  </div>;
}
