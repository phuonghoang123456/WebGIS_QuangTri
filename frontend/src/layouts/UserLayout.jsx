import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { House, LayoutDashboard, Map, CloudSun, Droplets, ChartColumn, GitCompareArrows, Database, ShieldCheck, Microscope, TrendingUp, Leaf, LogOut, Menu, X, ChevronDown, PanelLeftClose, PanelLeftOpen } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import "../styles/UserLayout.css";

const userNav = [
  {
    path: "/home",
    label: "Trang chủ",
    icon: House,
  },

  {
    path: "/dashboard",
    label: "Tổng quan",
    icon: LayoutDashboard,
  },

  {
    path: "/map",
    label: "Bản đồ WebGIS",
    icon: Map,
  },

  {
    path: "/climate",
    label: "Phân tích khí hậu",
    icon: CloudSun,
  },

  {
    path: "/drought",
    label: "Giám sát hạn hán",
    icon: Droplets,
  },

  {
    path: "/statistics",
    label: "Thống kê",
    icon: ChartColumn,
  },

  {
    path: "/comparison",
    label: "So sánh & đánh giá",
    icon: GitCompareArrows,
  },
  {
    path: "/research",
    label: "Nghiên cứu",
    icon: Database,
  },
  {
  path: "/data-quality",
  label: "Chất lượng dữ liệu",
  icon: ShieldCheck,
},
  {
  path: "/tvdi-research",
  label: "TVDI chuyên sâu",
  icon: Microscope,
},
  {
  path: "/trend-analysis",
  label: "Xu hướng",
  icon: TrendingUp,
},
];


userNav.push({path: "/final-research", label: "Đánh giá hạn hán", icon: ChartColumn});

const groups = [
  { name: "Tổng quan", items: userNav.slice(0, 3) },
  { name: "Giám sát môi trường", items: userNav.slice(3, 7) },
  { name: "Nghiên cứu chuyên sâu", items: userNav.slice(7) },
];
export default function UserLayout() {
  const { user, logout } = useAuth();
  const { pathname } = useLocation();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [closed, setClosed] = useState({});
  const current = userNav.find(item => item.path === pathname);
  useEffect(() => { setMobileOpen(false); }, [pathname]);
  useEffect(() => {
    if (!mobileOpen) return;
    const close = event => { if (event.key === "Escape") setMobileOpen(false); };
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [mobileOpen]);
  return (
    <div className={`qt-shell ${collapsed ? "qt-collapsed" : ""} ${mobileOpen ? "qt-mobile-open" : ""}`}>
      {mobileOpen && <button className="qt-overlay" aria-label="Đóng menu" onClick={() => setMobileOpen(false)} />}
      <aside className="qt-sidebar" id="qt-navigation">
        <NavLink to="/home" className="qt-brand" title="WebGIS Quảng Trị">
          <span className="qt-brand-icon"><Leaf size={25}/></span>
          <span className="qt-brand-text"><strong>WebGIS Quảng Trị</strong><small>GIS · KHÍ HẬU · VIỄN THÁM</small></span>
        </NavLink>
        <nav className="qt-nav" aria-label="Điều hướng người dùng">
          {groups.map(group => {
            const expanded = collapsed || !closed[group.name] || group.items.some(item => item.path === pathname);
            return <section key={group.name} className="qt-group">
              <button className="qt-group-title" aria-expanded={expanded} onClick={() => setClosed(old => ({...old, [group.name]: !old[group.name]}))}>{group.name}<ChevronDown size={14} style={{transform: expanded ? undefined : "rotate(-90deg)"}}/></button>
              {expanded && group.items.map(({path,label,icon: Icon}) => <NavLink end key={path} to={path} title={label} className={({isActive}) => `qt-link ${isActive ? "qt-active" : ""}`}><Icon size={19}/><span>{label}</span></NavLink>)}
            </section>;
          })}
        </nav>
        <div className="qt-sidebar-bottom"><span className="qt-region-dot"/><span>Quảng Trị · 2010–2025</span></div>
      </aside>
      <div className="qt-workspace">
        <header className="qt-topbar">
          <button className="qt-icon-button qt-desktop-toggle" title={collapsed ? "Mở rộng sidebar" : "Thu gọn sidebar"} aria-label={collapsed ? "Mở rộng sidebar" : "Thu gọn sidebar"} aria-expanded={!collapsed} onClick={() => setCollapsed(v => !v)}>{collapsed ? <PanelLeftOpen size={21}/> : <PanelLeftClose size={21}/>}</button>
          <button className="qt-icon-button qt-mobile-toggle" aria-label="Menu" aria-expanded={mobileOpen} onClick={() => setMobileOpen(v => !v)}>{mobileOpen ? <X size={22}/> : <Menu size={22}/>}</button>
          <div className="qt-breadcrumb"><small>Không gian nghiên cứu</small><strong>{current?.label || "WebGIS Quảng Trị"}</strong></div>
          <div className="qt-account"><span className="qt-avatar">{(user?.username || "U").slice(0,2).toUpperCase()}</span><span className="qt-account-name" title={user?.username}>{user?.username}</span><button className="qt-icon-button" onClick={logout} title="Đăng xuất" aria-label="Đăng xuất"><LogOut size={19}/></button></div>
        </header>
        <div className="qt-content"><Outlet/></div>
        <footer className="qt-footer">WebGIS Quảng Trị <span>Viễn thám · Google Earth Engine · GIS</span></footer>
      </div>
    </div>
  );
}
