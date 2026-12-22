import { fmt as num, dateLabel as day, highlights, monthly } from "./outlookFacts.mjs";
import { CloudRain, Thermometer, Wind, Printer, RefreshCw, Sparkles } from "lucide-react";
import { ComposedChart, Line, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts";
import { useEffect, useState, useRef } from "react";
import api from "../services/api";
import "./WeatherOutlook.css";

const places = {dongha:"Đông Hà",khesanh:"Khe Sanh",cuaviet:"Cửa Việt"};
function peak(rows,k) {
  return rows.filter(r=>r[k]!=null).sort((a,b)=>b[k]-a[k])[0];
}

export default function WeatherOutlook({data}) {
  const [site,select]=useState("dongha");
  const [reload,refresh]=useState(0);
  const [wx,save]=useState(null);
  const [error,fail]=useState("");
  const [ai,setAI]=useState(null);
  const [pending,wait]=useState(false);
  const [msg,note]=useState("");
  const loading=!wx&&!error;
  function reset() {
    save(null); fail(""); setAI(null); note("");
  }
  useEffect(()=>{
    const c=new AbortController();
    api.get("/api/comparison/forecast/weather",{params:{site},signal:c.signal,timeout:21000})
      .then(r=>{if (!c.signal.aborted) save(r.data);})
      .catch(e=>{if (!c.signal.aborted) fail(e.message);});
    return ()=>c.abort();
  },[site,reload]);
  useEffect(()=>{
    if(!wx) return;
    const id=setInterval(()=>{
      const age=Date.now()-Date.parse(wx.retrieved);
      const today=new Date(Date.now()+7*3600000).toISOString().slice(0,10);
      if(age>3600000 || wx.days[0].date!==today) {
        save(null); setAI(null); fail("Bản tin đã cũ. Bấm Cập nhật để lấy dự báo mới.");
      }
    },30000);
    return ()=>clearInterval(id);
  },[wx]);
  async function ask() {
    wait(true); note("");
    try {
      const payload={version:data.version};
      if(wx) Object.assign(payload,{site,weather_version:wx.version});
      const r=await api.post("/api/comparison/forecast/assessment",payload,
        {params:{indicator:data.indicator,months:data.horizon,start:data.start_mode},timeout:95000});
      setAI({...r.data,weatherVersion:wx?.version});
    } catch(e){note(e.message);} finally{wait(false);}
  }
  const days=wx?.days||[];
  const {alerts,tips}=highlights(days);
  const hot=peak(days,"high"),wet=peak(days,"rain"),wind=peak(days,"gust");
  const m=monthly(data);
  const sections=ai && ai.weatherVersion===wx?.version ? ai.sections:null;
  const digits=["tvdi","ndvi","soil_moisture"].includes(data.indicator)?3:2;
  const unit=v=>num(v,digits)+" "+data.unit;
  const signed=v=>(v>0?"+":"")+num(v,digits);
  const bulletin=useRef(null);
  function printReport(){
    const printCopy=bulletin.current.cloneNode(true);
    printCopy.classList.add("qt-print-copy");
    printCopy.querySelectorAll(".wx-actions,.wx-hide-print,.recharts-tooltip-wrapper").forEach(el=>el.remove());
    printCopy.querySelectorAll("details").forEach(el=>el.open=true);
    document.body.appendChild(printCopy);
    document.body.classList.add("qt-printing");
    function clean(){printCopy.remove();document.body.classList.remove("qt-printing");window.removeEventListener("afterprint",clean);}
    window.addEventListener("afterprint",clean);
    try{window.print();}finally{clean();}
  }
  return <section ref={bulletin} className="panel comparison-section qt-weather">
    <header className="wx-top">
      <div><span className="comparison-kicker">QUẢNG TRỊ · BẢN TIN 7 NGÀY</span>
        <h2>Thời tiết tại {places[site]}</h2>
        {wx&&<p>{day(days[0].date)} – {day(days.at(-1).date)} · Lấy lúc {wx.retrieved.slice(11,16)} ngày {day(wx.retrieved.slice(0,10))} (UTC+7)</p>}
      </div>
      <div className="wx-actions">
        <select aria-label="Điểm dự báo" value={site} disabled={pending} onChange={e=>{reset();select(e.target.value);}}>
          {Object.entries(places).map(([id,name])=><option key={id} value={id}>{name}</option>)}
        </select>
        <button className="btn btn-ghost" type="button" disabled={loading||pending} onClick={()=>{reset();refresh(n=>n+1);}}><RefreshCw size={16}/> Cập nhật</button>
        <button className="btn btn-primary" type="button" disabled={loading||pending} onClick={printReport}><Printer size={16}/> In / Lưu PDF</button>
      </div>
    </header>
    {loading&&<p role="status">Đang lấy dự báo tại {places[site]}…</p>}
    {error&&<p role="alert">Chưa có dữ liệu thời tiết tại điểm này. {error}</p>}
    {wx&&<>
      <div className="wx-values">
        {[[hot,"high","Nóng nhất","°C",Thermometer],[wet,"rain","Mưa nhiều nhất","mm",CloudRain],[wind,"gust","Gió giật mạnh nhất","km/h",Wind]].map(([row,key,label,u,Icon])=>
        <div key={key}><Icon size={21}/><span>{label}</span><strong>{num(row?.[key])} <small>{u}</small></strong>
        <small>{row?(key==="rain"&&!row.rain?"Không ghi nhận lượng mưa dự báo":day(row.date)):"Thiếu số liệu"}</small></div>)}
      </div>
      <p>Số liệu tại điểm {wx.latitude}°B, {wx.longitude}°Đ. Ngày hôm nay tính cả các giờ đã qua.</p>
      {sections?.weather&&<div className="wx-ai"><b>Gemini · Diễn biến trong tuần</b><p>{sections.weather}</p></div>}
      <h3>Những ngày cần lưu ý</h3>
      {alerts.length?alerts.map(x=><div key={x.date} className={"wx-flag wx-"+x.level}>
        <strong>{day(x.date)}</strong><b>{x.level==="threshold"?"Đạt ngưỡng theo dõi":"Chú ý mưa"}</b><span>{x.tags.join(" · ")}</span>
      </div>):<p>Chưa có tín hiệu đạt ngưỡng trong dữ liệu hiện có. Dự báo có thể thay đổi.</p>}
      {days.some(d=>d.missing)&&<p>Thiếu một số trường dữ liệu. Dấu “—” biểu thị giá trị chưa có.</p>}
      <p className="wx-foot">Ngưỡng thử nghiệm tại điểm dự báo gồm mưa ≥ 50 mm/ngày, nhiệt độ ≥ 35 °C, gió giật ≥ 50 km/h hoặc mã dông 95, 96, 99. Mức chú ý mưa dùng xác suất theo giờ cao nhất trong ngày từ 80%, không biểu thị cường độ mưa.</p>
      {tips.length>0&&<div className="wx-tips"><h3>Gợi ý chuẩn bị</h3><ul>{tips.map(t=><li key={t}>{t}</li>)}</ul></div>}
      <p><a href="https://nchmf.gov.vn/" target="_blank" rel="noreferrer">Xem cảnh báo chính thức của Trung tâm Dự báo KTTV quốc gia</a></p>
      <div className="wx-plot">
        <h3>Nhiệt độ và lượng mưa trong tuần</h3>
        <div className="wx-key"><span>● Cao nhất (°C)</span><span>● Thấp nhất (°C)</span><span>▮ Mưa (mm)</span></div>
        <div style={{height:240,width:"100%"}}>
          <ResponsiveContainer width="100%" height="100%"><ComposedChart data={days} margin={{top:14,right:0,left:0,bottom:4}}>
            <CartesianGrid vertical={false} strokeDasharray="3 4"/>
            <XAxis dataKey="date" tickFormatter={s=>day(s).slice(0,5)} tick={{fontSize:11}} minTickGap={2}/>
            <YAxis yAxisId="temp" width={40} domain={["auto","auto"]} tick={{fontSize:11}} tickFormatter={v=>num(v,1)}/>
            <YAxis yAxisId="rain" orientation="right" width={40} domain={[0,max=>Math.max(5,Math.ceil(max*1.15))]} tick={{fontSize:11}} tickFormatter={v=>num(v,1)}/>
            <Tooltip labelFormatter={s=>s?day(s):""} formatter={(v,n)=>[num(v)+(n==="Mưa"?" mm":" °C"),n]}/>
            <Bar dataKey="rain" name="Mưa" yAxisId="rain" fill="#acd5eb" radius={[5,5,0,0]} maxBarSize={40} isAnimationActive={false}/>
            <Line yAxisId="temp" name="Cao nhất" dataKey="high" stroke="#b44e20" strokeWidth={2.5} isAnimationActive={false}/>
            <Line yAxisId="temp" name="Thấp nhất" dataKey="low" stroke="#006e68" strokeWidth={2.5} isAnimationActive={false}/>
          </ComposedChart></ResponsiveContainer>
        </div>
      </div>
      <details><summary>Chi tiết từng ngày</summary>
      <div className="table-wrapper"><table className="data-table"><thead><tr>
        {["Ngày","Thấp nhất (°C)","Cao nhất (°C)","Mưa (mm)","Xác suất mưa cao nhất (%)","Gió giật (km/h)"].map(h=><th key={h}>{h}</th>)}
      </tr></thead><tbody>{days.map(d=><tr key={d.date}><td>{day(d.date)}</td>{["low","high","rain","prob","gust"].map(k=><td key={k}>{num(d[k])}</td>)}</tr>)}</tbody></table></div></details>
      <p className="wx-foot">Dữ liệu dự báo điểm từ <a href="https://open-meteo.com/" target="_blank" rel="noreferrer">Open-Meteo</a> · <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>. WebGIS tổng hợp và gắn nhãn theo ngưỡng thử nghiệm.</p>
    </>}
    <div className="wx-month">
      <span className="comparison-kicker">TOÀN VÙNG QUẢNG TRỊ TRƯỚC SÁP NHẬP</span>
      <h3>{data.label} theo tháng</h3>
      {m?<><p>Trong các tháng hiện tại và tương lai có dự báo, giá trị cao nhất vào <strong>{day(m.best.period)}</strong>, đạt <strong>{unit(m.best.prediction)}</strong>.</p>
        <div className="wx-stats"><div>Trung bình cùng tháng 2010–2025<b>{unit(m.best.baseline)}</b></div>
        <div>Chênh lệch<b>{m.delta==null?"—":signed(m.delta)+" "+data.unit}{m.pct!=null?" ("+signed(m.pct)+"%)":""}</b></div>
        <div>Sai số trung bình (MAE)<b>{unit(m.mae)}</b></div></div>
        <p>{m.small?"Chênh lệch không lớn hơn MAE trên tập kiểm tra. Cần thận trọng khi diễn giải chiều tăng hoặc giảm. ":""}{m.best.lower!=null?"Dải sai số tham khảo của tháng này từ "+num(m.best.lower,digits)+" đến "+unit(m.best.upper)+".":"Chưa đủ dữ liệu để hiển thị dải sai số tháng này."}</p>
        <p className="wx-foot">Nguồn {data.source} · {data.model_label} · {data.test_metrics.n} cặp kiểm tra. MAE đo sai số tuyệt đối trung bình trong quá khứ và không bảo đảm độ chính xác cho từng tháng.</p>
      </>:<p>Không có tháng hiện tại hoặc tương lai đủ dữ liệu để nhận xét.</p>}
      {sections?.trend&&<div className="wx-ai"><b>Gemini · Nhận định theo tháng</b><p>{sections.trend}</p></div>}
    </div>
    {data.status==="SUCCESS"&&<>
      {sections&&<p className="wx-foot">{ai.model} · Đối chiếu nhận xét AI với số liệu dự báo.</p>}
      <div className="wx-hide-print"><p className="wx-foot">Khi bạn bấm nút, số liệu tổng hợp và dự báo điểm nếu có được gửi tới Google để diễn giải.</p>
      <button type="button" className="btn btn-primary" disabled={pending||loading} onClick={ask}><Sparkles size={16}/>{pending?"Đang tạo bản tin…":wx?"Gemini tóm tắt thời tiết và xu hướng":"Gemini nhận xét riêng xu hướng tháng"}</button>
      {msg&&<p role="alert">{msg}</p>}</div>
    </>}
  </section>;
}
