export const fmt=(n,digits=2)=>Number.isFinite(n)?n.toLocaleString("vi-VN",{maximumFractionDigits:digits}):"—";
export const dateLabel=s=>s.split("-").reverse().join("/");
export function highlights(days){
  const alerts=[],tips=new Set();
  for(const d of days){
    const tags=[];
    if(d.rain>=50){tags.push("Mưa "+fmt(d.rain)+" mm");tips.add("Tránh đi qua đoạn đường ngập. Kiểm tra lại lộ trình trước khi đi.");}
    if(d.gust>=50){tags.push("Gió giật "+fmt(d.gust)+" km/h");tips.add("Khi gió mạnh, tránh đứng dưới cây hoặc gần đường dây điện.");}
    if(d.high>=35){tags.push("Nóng "+fmt(d.high)+" °C");tips.add("Sắp xếp việc ngoài trời vào lúc mát hơn và nghỉ ở nơi râm mát.");}
    if([95,96,99].includes(d.code)){tags.push("Có thể có dông");tips.add("Khi nghe sấm, vào trú trong công trình kiên cố.");}
    const level=tags.length?"threshold":"watch";
    if(d.prob>=80 && !(d.rain>=50)){
      tags.push("Khả năng mưa "+fmt(d.prob)+"%"+(d.rain==null?"":" · "+fmt(d.rain)+" mm"));
      tips.add("Chuẩn bị áo mưa và kiểm tra dự báo theo giờ trước khi ra ngoài.");
    }
    if(tags.length) alerts.push({date:d.date,level,tags});
  }
  return {alerts,tips:[...tips]};
}
export function monthly(data){
  const rows=data.forecast.filter(x=>x.calendar_status!=="ELAPSED"&&Number.isFinite(x.prediction));
  const best=rows.sort((a,b)=>b.prediction-a.prediction)[0];
  if(!best)return null;
  const delta=Number.isFinite(best.baseline)?best.prediction-best.baseline:null;
  const pct=data.indicator==="rainfall"&&best.baseline>0?100*delta/best.baseline:null;
  const mae=data.test_metrics.mae;
  return {best,delta,pct,mae,small:delta!=null&&Number.isFinite(mae)&&Math.abs(delta)<=mae};
}
