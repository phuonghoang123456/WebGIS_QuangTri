import { GeoJSON } from "react-leaflet";
import boundary from "./quangtriBoundary.json";
export default function LocalBoundary() {
  return <GeoJSON data={boundary} interactive={false} attribution="Ranh giới Quảng Trị (dữ liệu dự án)" style={{color:"#475569",weight:2,fill:false,opacity:0.9}} />;
}
