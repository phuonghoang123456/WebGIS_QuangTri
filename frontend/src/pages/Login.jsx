
import { useState } from "react";

import GoogleSignIn from "../components/auth/GoogleSignIn";

import {
  Link,
  Navigate,
  useLocation,
  useNavigate,
} from "react-router-dom";

import {
  ArrowRight,
  Eye,
  EyeOff,
  Leaf,
  LockKeyhole,
  Mail,
  ShieldCheck,
} from "lucide-react";

import { useAuth } from "../context/AuthContext";

import "./AuthPages.css";
import "./OtpPages.css";


export default function Login() {
  const navigate = useNavigate();

  const location = useLocation();

  const { user, login } = useAuth();

  const [email, setEmail] = useState("");

  const [password, setPassword] = useState("");

  const [showPassword, setShowPassword] = useState(false);

  const [error, setError] = useState("");

  const [busy, setBusy] = useState(false);

  const [needsVerification, setNeedsVerification] =
    useState(false);


  async function submit(event) {
    event.preventDefault();

    if (busy) return;

    setError("");

    setNeedsVerification(false);

    setBusy(true);

    try {
      const account = await login(
        email.trim(),
        password
      );

      navigate(
        account.role === "ADMIN"
          ? "/admin"
          : "/home",

        { replace: true }
      );

    } catch (err) {

      const code = err.response?.data?.code;

      const message =
        err.response?.data?.message ||
        err.message ||
        "Đăng nhập thất bại.";

      if (
        code === "EMAIL_NOT_VERIFIED" ||
        (
          err.status === 403 &&
          message.includes("xác minh Gmail")
        )
      ) {
        setNeedsVerification(true);
      }

      setError(message);

    } finally {
      setBusy(false);
    }
  }


  function goToVerification() {
    navigate("/verify-email", {
      state: {
        email: email.trim(),
      },
    });
  }


  if (user) {
    return (
      <Navigate
        to={user.role === "ADMIN" ? "/admin" : "/home"}
        replace
      />
    );
  }


  return (
    <main className="webgis-auth">

      <section className="webgis-auth-visual">

        <div className="webgis-auth-visual-content">

          <div className="webgis-auth-brand">

            <div className="webgis-auth-brand-icon">
              <Leaf size={27} />
            </div>

            <div>
              <strong>WebGIS Quảng Trị</strong>
              <span>Viễn thám & Biến đổi khí hậu</span>
            </div>

          </div>


          <div className="webgis-auth-hero">

            <span className="webgis-auth-eyebrow">
              HỆ THỐNG WEBGIS QUẢNG TRỊ
            </span>

            <h1>
              Khám phá dữ liệu.
              <br />
              Hiểu rõ biến đổi khí hậu.
            </h1>

            <p>
              Hệ thống hỗ trợ phân tích biến động khí hậu,
              giám sát khô hạn và trực quan hóa dữ liệu
              viễn thám trên địa bàn tỉnh Quảng Trị.
            </p>

            <div className="webgis-auth-tags">
              <span>NDVI</span>
              <span>LST</span>
              <span>TVDI</span>
              <span>Phân tích khí hậu</span>
            </div>

          </div>


          <div className="webgis-auth-visual-footer">
            <span>WebGIS Quảng Trị</span>
            <span>MODIS · ERA5-Land</span>
          </div>

        </div>

      </section>


      <section className="webgis-auth-panel">

        <div className="webgis-auth-panel-inner">

          <div className="webgis-auth-mobile-brand">
            <Leaf size={25} />
            <strong>WebGIS Quảng Trị</strong>
          </div>


          <div className="webgis-auth-form-heading">

            <div className="webgis-auth-welcome">
              <ShieldCheck size={16} />
              CHÀO MỪNG TRỞ LẠI
            </div>

            <h2>Đăng nhập</h2>

            <p>
              Đăng nhập để tiếp tục sử dụng
              hệ thống WebGIS Quảng Trị.
            </p>

          </div>


          <form
            className="webgis-auth-form"
            onSubmit={submit}
          >

            {location.state?.registered && (
              <div
                className="webgis-auth-alert success"
                role="status"
              >
                Đăng ký và xác minh Gmail thành công.
                Vui lòng đăng nhập.
              </div>
            )}

            {location.state?.verified && (
              <div
                className="webgis-auth-alert success"
                role="status"
              >
                Gmail đã được xác minh thành công.
                Bạn có thể đăng nhập ngay.
              </div>
            )}

            {location.state?.passwordReset && (
              <div
                className="webgis-auth-alert success"
                role="status"
              >
                Đặt lại mật khẩu thành công.
                Vui lòng đăng nhập bằng mật khẩu mới.
              </div>
            )}


            {error && (
              <div
                className="webgis-auth-alert error"
                role="alert"
              >
                {error}
              </div>
            )}


            {needsVerification && (
              <div className="webgis-otp-verification-notice">

                <ShieldCheck size={23} />

                <div>

                  <strong>
                    Tài khoản chưa xác minh Gmail
                  </strong>

                  <p>
                    Bạn cần xác minh Gmail để tiếp tục
                    sử dụng hệ thống.
                  </p>

                  <button
                    type="button"
                    onClick={goToVerification}
                    className="webgis-otp-verify-link"
                  >
                    Xác minh Gmail ngay
                    <ArrowRight size={16} />
                  </button>

                </div>

              </div>
            )}


            <div className="webgis-auth-field">

              <label htmlFor="login-email">
                Địa chỉ email
              </label>

              <div className="webgis-auth-input-wrap">

                <Mail size={19} />

                <input
                  id="login-email"
                  type="email"
                  autoComplete="email"
                  placeholder="Nhập địa chỉ email"
                  value={email}
                  onChange={(event) => {
                    setEmail(event.target.value);
                    setNeedsVerification(false);
                  }}
                  disabled={busy}
                  required
                />

              </div>

            </div>


            <div className="webgis-auth-field">

              <label htmlFor="login-password">
                Mật khẩu
              </label>

              <div className="webgis-auth-input-wrap">

                <LockKeyhole size={19} />

                <input
                  id="login-password"
                  type={
                    showPassword ? "text" : "password"
                  }
                  autoComplete="current-password"
                  placeholder="Nhập mật khẩu"
                  value={password}
                  maxLength={128}
                  onChange={(event) =>
                    setPassword(event.target.value)
                  }
                  disabled={busy}
                  required
                />

                <button
                  type="button"
                  className="webgis-auth-eye"
                  onClick={() =>
                    setShowPassword(!showPassword)
                  }
                  aria-label={
                    showPassword
                      ? "Ẩn mật khẩu"
                      : "Hiện mật khẩu"
                  }
                >

                  {showPassword
                    ? <EyeOff size={19} />
                    : <Eye size={19} />}

                </button>

              </div>

            </div>


            <Link
              to="/forgot-password"
              className="webgis-auth-forgot"
            >
              Quên mật khẩu?
            </Link>


            <button
              type="submit"
              className="webgis-auth-submit"
              disabled={busy}
            >

              {busy
                ? "Đang đăng nhập..."
                : "Đăng nhập"}

              {!busy && <ArrowRight size={19} />}

            </button>


            <div className="webgis-auth-switch">

              Chưa có tài khoản?{" "}

              <Link to="/register">
                Đăng ký ngay
              </Link>

            </div>

          </form>


          <GoogleSignIn />


          <div className="webgis-auth-switch">

            <Link to="/verify-email">
              Xác minh Gmail tài khoản hiện có
            </Link>

          </div>


          <div className="webgis-auth-bottom">

            <ShieldCheck size={16} />

            Hệ thống xác thực tài khoản an toàn

          </div>

        </div>

      </section>

    </main>
  );
}
