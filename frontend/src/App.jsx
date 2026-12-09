
import { useState } from "react";

import {
  BrowserRouter,
  NavLink,
  Navigate,
  Outlet,
  Route,
  Routes,
} from "react-router-dom";


import {
  Satellite,
  Users,
  FileDown,
  Activity,
  LogOut,
  ShieldCheck,
  Menu,
  X,
} from "lucide-react";


// ==========================================
// AUTHENTICATION
// ==========================================

import {
  AuthProvider,
  useAuth,
} from "./context/AuthContext";

import ProtectedRoute from "./components/auth/ProtectedRoute";


// ==========================================
// USER PAGES
// ==========================================

import HomePage from "./pages/HomePage";

import Dashboard from "./pages/Dashboard";

import WebGISMap from "./pages/WebGISMap";

import ClimateAnalysis from "./pages/ClimateAnalysis";

import DroughtMonitoring from "./pages/DroughtMonitoring";

import Statistics from "./pages/Statistics";

import Comparison from "./pages/Comparison";
import ResearchAnalysis from "./pages/ResearchAnalysis";
import DataQuality from "./pages/DataQuality";
import TVDIResearch from "./pages/TVDIResearch";
import FinalResearch from "./pages/FinalResearch";
import TrendAnalysis from "./pages/TrendAnalysis";



// ==========================================
// AUTHENTICATION PAGES
// ==========================================

import Login from "./pages/Login";

import Register from "./pages/Register";

import VerifyEmail from "./pages/VerifyEmail";

import ForgotPassword from "./pages/ForgotPassword";

import ResetPassword from "./pages/ResetPassword";


// ==========================================
// ADMIN PAGES
// ==========================================

import AdminDashboard from "./pages/admin/AdminDashboard";
import AdminSync from "./pages/admin/AdminSync";

import AdminUsers from "./pages/admin/AdminUsers";

import AdminAnalyses from "./pages/admin/AdminAnalyses";

import AdminExports from "./pages/admin/AdminExports";


// ==========================================
// CSS
// ==========================================

import "./HorizontalNav.css";
import UserLayout from "./layouts/UserLayout";


// ==========================================
// MENU NGƯỜI DÙNG
// ==========================================

// ==========================================
// MENU QUẢN TRỊ VIÊN
// ==========================================

const adminNav = [
  { path: "/admin/sync", label: "Đồng bộ dữ liệu", icon: Activity },
  {
    path: "/admin",
    label: "Dashboard quản trị",
    icon: ShieldCheck,
  },

  {
    path: "/admin/analyses",
    label: "Quản lý phân tích",
    icon: Activity,
  },

  {
    path: "/admin/exports",
    label: "Quản lý xuất CSV",
    icon: FileDown,
  },

  {
    path: "/admin/users",
    label: "Quản lý tài khoản",
    icon: Users,
  },
];


// ==========================================
// GIAO DIỆN USER - MENU NGANG
// ==========================================

// ==========================================
// GIAO DIỆN ADMIN - MENU DỌC
// ==========================================

function AdminLayout() {
  const { user, logout } = useAuth();

  const [sidebarOpen, setSidebarOpen] =
    useState(false);

  const initials = user?.username
    ? user.username.slice(0, 2).toUpperCase()
    : "AD";

  return (
    <div className="app-layout">

      {/* MOBILE SIDEBAR OVERLAY */}

      {sidebarOpen && (
        <div
          className="sidebar-overlay"
          onClick={() => setSidebarOpen(false)}
        />
      )}


      {/* ADMIN SIDEBAR */}

      <aside
        className={`sidebar ${
          sidebarOpen
            ? "sidebar-open"
            : ""
        }`}
      >

        {/* SIDEBAR BRAND */}

        <div className="sidebar-brand">

          <div className="sidebar-brand-icon">

            <Satellite
              size={22}
              color="#fff"
            />

          </div>

          <div>

            <strong>
              WebGIS Quảng Trị
            </strong>

            <small>
              Viễn thám & Khí hậu
            </small>

          </div>

        </div>


        <div className="sidebar-section-label">

          Quản trị hệ thống

        </div>


        {/* ADMIN NAVIGATION */}

        <nav
          className="sidebar-navigation"
          aria-label="Điều hướng quản trị"
        >

          {adminNav.map((item) => {
            const Icon = item.icon;

            return (
              <NavLink
                key={item.path}
                to={item.path}
                end={item.path === "/admin"}
                onClick={() => setSidebarOpen(false)}
                className={({ isActive }) =>
                  `navigation-link${
                    isActive
                      ? " active"
                      : ""
                  }`
                }
              >

                <span className="nav-icon-wrap">

                  <Icon size={18} />

                </span>

                <span>
                  {item.label}
                </span>

              </NavLink>
            );
          })}

        </nav>


        {/* SIDEBAR FOOTER */}

        <div className="sidebar-footer">

          <div className="sidebar-footer-title">

            Khu vực nghiên cứu

          </div>

          <div className="sidebar-footer-sub">

            Quảng Trị · Viễn thám & Khí hậu

          </div>

        </div>

      </aside>


      {/* ADMIN MAIN CONTENT */}

      <div className="app-main">

        {/* TOPBAR */}

        <header className="topbar">

          <div className="admin-topbar-left">

            <button
              type="button"
              className="admin-mobile-menu"
              onClick={() =>
                setSidebarOpen(!sidebarOpen)
              }
              aria-label="Mở menu quản trị"
              aria-expanded={sidebarOpen}
            >

              <Menu size={22} />

            </button>


            <div>

              <div className="topbar-title">

                QUẢN TRỊ HỆ THỐNG WEBGIS

              </div>

              <div className="topbar-subtitle">

                Quản lý tài khoản, phân tích và đánh giá môi trường

              </div>

            </div>

          </div>


          {/* ADMIN ACCOUNT */}

          <div className="topbar-right">

            <div className="topbar-user-chip">

              <div className="user-avatar">

                {initials}

              </div>

              <span className="user-name">

                {user?.username}

              </span>

              <span className="user-role admin">

                Admin

              </span>

            </div>


            {/* ADMIN LOGOUT */}

            <button
              type="button"
              className="logout-btn"
              onClick={logout}
            >

              <LogOut size={15} />

              Đăng xuất

            </button>

          </div>

        </header>


        {/* ADMIN PAGE CONTENT */}

        <main className="main-content">

          <Outlet />

        </main>

      </div>

    </div>
  );
}


// ==========================================
// ĐIỀU HƯỚNG MẶC ĐỊNH
// ==========================================

function HomeRedirect() {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="auth-loading">

        Đang tải...

      </div>
    );
  }

  // Chưa đăng nhập

  if (!user) {
    return (
      <Navigate
        to="/login"
        replace
      />
    );
  }

  // Tài khoản ADMIN

  if (user.role === "ADMIN") {
    return (
      <Navigate
        to="/admin"
        replace
      />
    );
  }

  // Tài khoản USER

  return (
    <Navigate
      to="/home"
      replace
    />
  );
}


// ==========================================
// ROUTES
// ==========================================

function AppRoutes() {
  return (
    <Routes>

      {/* =================================
          DEFAULT ROUTE
      ================================= */}

      <Route
        path="/"
        element={<HomeRedirect />}
      />


      {/* =================================
          PUBLIC AUTHENTICATION ROUTES
      ================================= */}


      {/* Đăng nhập */}

      <Route
        path="/login"
        element={<Login />}
      />


      {/* Đăng ký tài khoản bằng OTP */}

      <Route
        path="/register"
        element={<Register />}
      />


      {/* Xác minh Gmail tài khoản hiện có */}

      <Route
        path="/verify-email"
        element={<VerifyEmail />}
      />


      {/* Quên mật khẩu */}

      <Route
        path="/forgot-password"
        element={<ForgotPassword />}
      />


      {/* Đặt lại mật khẩu */}

      <Route
        path="/reset-password"
        element={<ResetPassword />}
      />


      {/* =================================
          PROTECTED USER ROUTES
      ================================= */}

      <Route
        element={
          <ProtectedRoute roles={["USER"]} />
        }
      >

        <Route element={<UserLayout />}>

          {/* Trang chủ */}

          <Route
            path="/home"
            element={<HomePage />}
          />


          {/* Tổng quan */}

          <Route
            path="/dashboard"
            element={<Dashboard />}
          />


          {/* Bản đồ WebGIS */}

          <Route
            path="/map"
            element={<WebGISMap />}
          />


          {/* Phân tích khí hậu */}

          <Route
            path="/climate"
            element={<ClimateAnalysis />}
          />


          {/* Giám sát hạn hán */}

          <Route
            path="/drought"
            element={<DroughtMonitoring />}
          />


          {/* Thống kê */}

          <Route
            path="/statistics"
            element={<Statistics />}
          />


          {/* So sánh và đánh giá */}

          <Route
            path="/comparison"
            element={<Comparison />}
          />
          <Route
  path="/research"
  element={<ResearchAnalysis />}
/>
<Route
  path="/data-quality"
  element={<DataQuality />}
/>
<Route
  path="/tvdi-research"
  element={<TVDIResearch />}
/>
<Route
  path="/trend-analysis"
  element={<TrendAnalysis />}
/>
<Route path="/final-research" element={<FinalResearch />} />

        </Route>

      </Route>


      {/* =================================
          PROTECTED ADMIN ROUTES
      ================================= */}

      <Route
        element={
          <ProtectedRoute roles={["ADMIN"]} />
        }
      >

        <Route element={<AdminLayout />}>

          {/* Dashboard quản trị */}

          <Route
            path="/admin"
            element={<AdminDashboard />}
          />


          {/* Quản lý tài khoản */}

          <Route
            path="/admin/users"
            element={<AdminUsers />}
          />


          {/* Quản lý phân tích */}

          <Route
            path="/admin/analyses"
            element={<AdminAnalyses />}
          />


          {/* Quản lý xuất CSV */}

          <Route
            path="/admin/exports"
            element={<AdminExports />}
          />
          <Route path="/admin/sync" element={<AdminSync />} />

        </Route>

      </Route>


      {/* =================================
          FALLBACK ROUTE
      ================================= */}

      <Route
        path="*"
        element={<HomeRedirect />}
      />

    </Routes>
  );
}


// ==========================================
// MAIN APPLICATION
// ==========================================

export default function App() {
  return (
    <BrowserRouter>

      <AuthProvider>

        <AppRoutes />

      </AuthProvider>

    </BrowserRouter>
  );
}
