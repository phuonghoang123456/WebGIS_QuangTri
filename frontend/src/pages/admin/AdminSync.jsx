import { useCallback, useEffect, useRef, useState } from 'react';
import { RefreshCw, Calendar, CheckCircle, Clock, Activity } from 'lucide-react';
import api from '../../services/api';
import './AdminSync.css';

const labels={QUEUED:'Đang chờ',RUNNING:'Đang xử lý',SUCCESS:'Thành công',FAILED:'Thất bại',PROCESSED:'Đã xử lý',WAITING_DATA:'Chờ dữ liệu',LOW_COVERAGE:'Độ bao phủ thấp',NO_VALID_REFERENCE:'Thiếu cạnh tham chiếu',NO_VALID_PIXELS:'Không có pixel hợp lệ',NO_DATA:'Không có dữ liệu',INCOMPLETE:'Chưa đầy đủ'};
const activeStatus=s=>['QUEUED','RUNNING'].includes(s);
function Status({value}) {
 const tone=['SUCCESS','PROCESSED'].includes(value)?'good':value==='FAILED'?'bad':activeStatus(value)?'active':value?'warn':'neutral';
 return <span className={`as-status as-${tone}`}>{labels[value]||value||'Chưa tính'}</span>;
}
export default function AdminSync(){
 const [data,setData]=useState(null),[error,setError]=useState(''),[busy,setBusy]=useState(false),[loading,setLoading]=useState(false),[updated,setUpdated]=useState(null);
 const pending=useRef(false);
 const refresh=useCallback(async()=>{
  if(pending.current)return;
  pending.current=true;setLoading(true);
  try{const r=await api.get('/api/admin/sync');setData(r.data);setUpdated(new Date());setError('');}
  catch(e){setError(e.response?.data?.message||e.message);}
  finally{pending.current=false;setLoading(false);}
 },[]);
 useEffect(()=>{refresh();const t=setInterval(refresh,15000);return()=>clearInterval(t);},[refresh]);
 async function run(){setBusy(true);try{await api.post('/api/admin/sync');await refresh();}catch(e){setError(e.response?.data?.message||e.message);}finally{setBusy(false);}}
 const jobs=data?.jobs||[],months=data?.months||[];
 const active=jobs.some(j=>activeStatus(j.status));
 const metrics=[['Tháng đã ghi nhận',months.length,Calendar,'blue'],['Tác vụ thành công',jobs.filter(j=>j.status==='SUCCESS').length,CheckCircle,'green'],['Tác vụ đang chờ / chạy',jobs.filter(j=>activeStatus(j.status)).length,Activity,'amber'],['Chu kỳ kiểm tra','24 giờ',Clock,'teal']];
 return <section className="page as-page">
  <header className="as-header"><div><div className="as-kicker">QUẢN TRỊ DỮ LIỆU</div><h1>Quản lý đồng bộ dữ liệu</h1><p>Giám sát cập nhật dữ liệu khí hậu và viễn thám từ năm 2026.</p></div><div className="as-actions"><button type="button" className="as-button as-secondary" onClick={refresh} disabled={loading}><RefreshCw size={17} className={loading?'as-spin':''}/> Làm mới</button><button type="button" className="as-button as-primary" disabled={!data||busy||active||loading} onClick={run}><Activity size={17}/>{busy?'Đang gửi yêu cầu…':active?'Đang đồng bộ…':'Đồng bộ ngay'}</button></div></header>
  <div className="as-metrics">{metrics.map(([name,value,Icon,tone])=><div className="as-metric" key={name}><div className={`as-icon as-icon-${tone}`}><Icon size={22}/></div><div><span>{name}</span><strong>{data||tone==='teal'?value:'—'}</strong></div></div>)}</div>
  <div className="as-info"><Clock size={19}/><div>Kiểm tra mỗi 24 giờ khi Sync Worker đang chạy. Dữ liệu mới tách biệt với nghiên cứu 2010–2025.<small>{updated?`Cập nhật giao diện: ${updated.toLocaleString('vi-VN')} · Tự làm mới mỗi 15 giây`:'Đang chờ dữ liệu từ máy chủ'}</small></div></div>
  {error&&<div className="as-error" role="alert">{error}</div>}
  {active&&<div className="as-running" role="status"><RefreshCw size={17} className="as-spin"/> Có tác vụ đang chờ hoặc đang xử lý. Kết quả sẽ được cập nhật tự động.</div>}
  <div className="as-panel"><div className="as-panel-head"><div><h2>Nhật ký đồng bộ</h2><p>Theo dõi các yêu cầu và kết quả xử lý.</p></div><span>{jobs.length} tác vụ</span></div><div className="as-scroll"><table><thead><tr><th>Mã</th><th>Thời gian</th><th>Trạng thái</th><th>Chi tiết</th></tr></thead><tbody>{jobs.map(j=><tr key={j.id}><td className="as-id">#{j.id}</td><td>{j.created_at?new Date(j.created_at).toLocaleString('vi-VN'):'—'}</td><td><Status value={j.status}/></td><td>{j.detail||'—'}</td></tr>)}{!jobs.length&&<tr><td colSpan={4} className="as-empty">{!data?(error?'Không tải được dữ liệu':'Đang tải…'):'Chưa có tác vụ đồng bộ'}</td></tr>}</tbody></table></div></div>
  <div className="as-panel"><div className="as-panel-head"><div><h2>Chất lượng dữ liệu theo tháng</h2><p>Trạng thái xử lý từng nguồn dữ liệu và chỉ số.</p></div><span>{months.length} tháng</span></div><div className="as-scroll"><table><thead><tr>{['Tháng','Trạng thái','Khí hậu','NDVI','LST','TVDI'].map(x=><th key={x}>{x}</th>)}</tr></thead><tbody>{months.map(m=><tr key={m.period}><td className="as-id">{m.period}</td>{[m.status,m.payload?.climate?.status,m.payload?.modis?.ndvi_status,m.payload?.modis?.lst_status,m.payload?.tvdi?.status].map((s,i)=><td key={i}><Status value={s}/></td>)}</tr>)}{!months.length&&<tr><td colSpan={6} className="as-empty">{!data?(error?'Không tải được dữ liệu':'Đang tải…'):'Chưa có dữ liệu theo tháng'}</td></tr>}</tbody></table></div><div className="as-note">Trạng thái đã xử lý không đồng nghĩa tất cả chỉ số đều hợp lệ. Các hạn chế về độ bao phủ và cạnh tham chiếu được giữ nguyên.</div></div>
 </section>;
}
